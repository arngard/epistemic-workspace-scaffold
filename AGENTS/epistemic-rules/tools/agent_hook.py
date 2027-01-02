#!/usr/bin/env python3
"""에이전트 훅의 처리 (git 의존).

stop: 응답이 끝날 때, 현재 브랜치가 main이 아니고 커밋하지 않은 변경이나 원격에 없는 커밋이
있으면 모델 문맥에 한 줄을 넣는다(hookSpecificOutput.additionalContext). 응답을 막지 않는다.
--continue를 주면 decision: block으로 내어 응답을 한 번 잇게 한다. 문맥에만 넣는 길이 없는 Codex용이다.
맡는 규칙: 의미가 나뉘는 작업이 끝날 때마다 작업 브랜치에 커밋하고 푸시한다
(AGENTS/epistemic-rules/workflow.md "단위 작업").

- 마지막으로 알린 상태(브랜치, HEAD, 바뀐 파일 목록, 원격에 없는 커밋 수)의 지문을 그 워크트리의
  git 폴더 NOTICE_NAME에 두고, 같은 상태로는 다시 알리지 않는다. 지문을 쓰지 못하면 되풀이를
  막을 수 없으므로 알리지 않는다.
- 원격에 없는 커밋은 어느 원격 추적 브랜치에도 없는 커밋이다. 원격 추적 브랜치가 하나도 없으면
  세지 않는다.
- 서브에이전트(agent_id가 있음), 훅이 이어 준 응답(stop_hook_active), git 밖, main, 분리된
  HEAD에서는 아무것도 내지 않는다.

commit: 에이전트가 셸로 `git commit`을 부르려 할 때 한 번 멈추고(permissionDecision: deny), 알게 되거나
정한 것을 문서에 반영했는지 확인하게 한다. 확인한 뒤 같은 명령을 다시 실행하면 지나간다.
맡는 규칙: 알게 된 사실과 정한 것을 같은 작업에서 적는다(AGENTS/epistemic-rules/ingest-workflow.md "기록하는 때").

- 같은 세션, 작업 트리, HEAD에는 한 번만 묻는다. 물은 기록은 그 작업 트리의 git 폴더 CHECK_NAME에 둔다.
- 작업 트리는 명령 안의 cd와 `git -C`로 찾는다. 한 명령이 여러 작업 트리에 커밋하면 모두
  본다. 폴더를 풀지 못하면 세션의 현재 폴더로 보고 풀지 못한 글자를 기록에 더한다.
- 머지, 리베이스, 체리픽, 되돌리기를 마무리하는 커밋과 커밋을 만들지 않는 옵션(--dry-run, --short, --help 등)은 묻지 않는다.
- 서브에이전트의 커밋도 묻는다. 다른 프로그램이 안에서 하는 커밋과 사람이 직접 하는 커밋은 여기 오지 않는다.
- 처리에 실패하면 커밋을 막지 않고 systemMessage로 알린다.

입력: 표준 입력의 JSON. cwd를 읽는다. commit은 session_id와 tool_input.command도 읽는다.
사용법: agent_hook.py stop [--continue] | agent_hook.py commit

종료 코드: 늘 0. 입력 오류나 사용법 오류에도 0이다. 두 훅에서 2는 응답이나 명령을 막는 뜻이다.
"""

import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from session_brief import git  # noqa: E402

NOTICE_NAME = "epistemic-stop-notice"
CHECK_NAME = "epistemic-commit-check"
USAGE = "사용법: agent_hook.py stop [--continue] | agent_hook.py commit"
USES = (["stop"], ["stop", "--continue"], ["commit"])
# 셸 명령의 주석, 낱말, 명령 구분자. 따옴표로 묶은 부분은 한 낱말에 든다.
# shortcut: 셸 문법을 다 풀지 않는다(별칭, eval, bash -c, timeout 안의 커밋, PowerShell의 `\"`로 끝나는 문자열
# 뒤의 커밋은 못 찾는다). 놓치는 일이 잦으면 그 꼴을 더한다.
WORD_RE = re.compile(r"""(?<![^\s;&|()])\#[^\n]*|(?:'[^']*'|"(?:[^"\\]|\\.)*"|\\['"]|\$\{\w+\}|[^\s;&|(){}'"])+|[;&|(){}\n]""", re.DOTALL)
HEREDOC_RE = re.compile(r"(?<!<)<<-?[ \t]*(['\"]?)([\w.-]+)\1")
HERE_STRING_RE = re.compile(r"@(['\"])\r?\n.*?\n\1@", re.DOTALL)  # PowerShell 여기 문자열
ASSIGN_RE = re.compile(r"(\w+)=(.*)", re.DOTALL)
SKIP_WORDS = {"!", "command", "do", "elif", "else", "env", "exec", "if", "then", "time", "until", "while"}
PUSH_WORDS = {"pushd", "push-location"}
CD_WORDS = {"cd", "chdir", "set-location", "sl"} | PUSH_WORDS
NO_COMMIT_OPTIONS = {"--dry-run", "--help", "-h", "--porcelain", "--short"}
GIT_VALUE_OPTIONS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}
IN_PROGRESS = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply")


def stop(event: dict) -> "str | None":
    """모델에 넣을 한 줄. 알릴 것이 없으면 None."""
    if event.get("agent_id") or event.get("stop_hook_active"):
        return None
    cwd = Path(event["cwd"])
    _, out = git(cwd, "symbolic-ref", "--short", "-q", "HEAD")
    branch = out.strip()
    if branch in ("", "main"):
        return None
    # 훅이 다른 git 명령의 색인 잠금과 부딪히지 않게 한다.
    code, status = git(cwd, "--no-optional-locks", "status", "--porcelain", "-z", "--no-renames")
    if code != 0:
        return None
    unpushed = 0
    if git(cwd, "for-each-ref", "--count=1", "refs/remotes")[1]:
        unpushed = int(git(cwd, "rev-list", "--count", "HEAD", "--not", "--remotes")[1] or 0)
    changed = status.count("\0")
    if not changed and not unpushed:
        return None
    head = git(cwd, "rev-parse", "-q", "--verify", "HEAD")[1]
    mark = hashlib.sha256(f"{branch}\n{head}{unpushed}\n{status}".encode("utf-8")).hexdigest()
    notice = cwd / git(cwd, "rev-parse", "--git-path", NOTICE_NAME)[1].strip()
    if notice.is_file() and notice.read_text(encoding="utf-8") == mark:
        return None
    notice.write_text(mark, encoding="utf-8")
    counts = [f"커밋하지 않은 파일 {changed}개"] * bool(changed) + [f"원격에 없는 커밋 {unpushed}개"] * bool(unpushed)
    return (f"작업 브랜치 {branch}에 {', '.join(counts)}가 있다. 의미가 나뉘는 작업이 끝났으면 이 작업의 변경만 "
            f"커밋하고 `git push -u origin {branch}`로 푸시한다. 아직 진행 중이면 그대로 둔다.")


def move(base: "Path | str", target: str) -> "Path | str":
    """base에서 target으로 옮긴 폴더. 없는 폴더거나 풀지 못한 변수가 있으면 그 글자."""
    if os.name == "nt":
        target = re.sub(r"^/([A-Za-z])(?=/|$)", r"\1:/", target)  # Git Bash의 드라이브 표기
    path = os.path.join(base, os.path.expanduser(target))
    known = isinstance(base, Path) or os.path.isabs(os.path.expanduser(target))
    return Path(path) if known and os.path.isdir(path) else path


def drop_heredocs(command: str) -> str:
    """여기 문서(heredoc)의 본문을 뺀 명령."""
    kept, pos, endless = [], 0, set()
    for m in HEREDOC_RE.finditer(command):
        line_end = command.find("\n", m.end())
        if m.start() < pos or line_end < 0 or m.group(2) in endless:
            continue
        end = re.compile(rf"^[ \t]*{re.escape(m.group(2))}[ \t]*\r?$", re.MULTILINE).search(command, line_end + 1)
        if not end:
            endless.add(m.group(2))
            continue
        kept += [command[pos:m.start()], command[m.end():line_end]]
        pos = end.end()
    return "".join([*kept, command[pos:]])


def commit_folders(command: str, cwd: Path) -> "list[Path | str]":
    """명령이 커밋을 만드는 폴더들. 풀지 못한 폴더는 명령에 적힌 글자로 낸다."""
    found: "list[Path | str]" = []
    if "commit" not in command:
        return found
    command = HERE_STRING_RE.sub("''", drop_heredocs(command))
    command = re.sub(r"[\\`]\r?\n", " ", command)  # 줄 잇기
    names: "dict[str, str]" = {}
    folder: "Path | str" = cwd
    outer: "list[Path | str]" = []
    pushed: "list[Path | str]" = []
    words: "list[str]" = []
    for raw in [*WORD_RE.findall(command), ";"]:
        if raw.startswith("#"):
            continue
        if raw not in ";&|(){}\n":
            text = raw.replace("'", "").replace('"', "")
            if not raw.startswith("'"):
                text = re.sub(r"\$\{?(\w+)\}?", lambda m: names.get(m.group(1), m.group(0)), text)
            words.append(text)
            continue
        while words and (words[0] in SKIP_WORDS or ASSIGN_RE.fullmatch(words[0])):
            m = ASSIGN_RE.fullmatch(words.pop(0))
            if m:
                names[m.group(1)] = m.group(2)
        name = re.split(r"[\\/]", words[0])[-1].lower() if words else ""
        if name in CD_WORDS:
            if name in PUSH_WORDS:
                pushed.append(folder)
            targets = [w for w in words[1:] if not re.fullmatch(r"-[A-Za-z]+|--", w)]
            folder = move(folder, targets[0] if targets else "~")
        elif name in ("popd", "pop-location") and pushed:
            folder = pushed.pop()
        elif name in ("git", "git.exe"):
            at, rest = folder, words[1:]
            while rest and rest[0].startswith("-"):
                option = rest.pop(0)
                value = rest.pop(0) if option in GIT_VALUE_OPTIONS and rest else ""
                if option == "-C":
                    at = move(at, value)
            if rest and rest[0] == "commit" and not NO_COMMIT_OPTIONS & set(rest):
                found.append(at)
        words = []
        if raw == "(":
            outer.append(folder)
        elif raw == ")" and outer:
            folder = outer.pop()
    return found


def unasked(folder: "Path | str", cwd: Path, session: "str | None") -> bool:
    """이 폴더의 커밋을 아직 묻지 않았는가. 묻지 않았으면 물은 것으로 적는다."""
    key = ""
    if isinstance(folder, str):
        folder, key = cwd, folder
    code, top = git(folder, "rev-parse", "--show-toplevel")
    if code != 0 and not key:
        return False  # git 폴더가 아니면 커밋도 실패한다
    if code == 0:
        paths = [folder / p for p in git(folder, "rev-parse", *(
            a for n in (*IN_PROGRESS, CHECK_NAME) for a in ("--git-path", n)))[1].splitlines()]
        if not key and any(p.exists() for p in paths[:-1]):
            return False
        record = paths[-1]
    else:
        record = Path(tempfile.gettempdir()) / CHECK_NAME
    head = git(folder, "rev-parse", "-q", "--verify", "HEAD")[1]
    mark = hashlib.sha256(f"{session}\n{top}{head}{key}".encode("utf-8")).hexdigest()
    asked = record.read_text(encoding="ascii").split() if record.is_file() else []
    if mark in asked:
        return False
    # 먼저 적는다. 적지 못하면 오류로 끝나 커밋을 막지 않는다. 막기부터 하면 같은 물음이 되풀이된다.
    record.write_text("\n".join([*asked[-49:], mark]), encoding="ascii")
    return True


def commit(event: dict) -> "str | None":
    """커밋을 멈추고 보일 말. 멈추지 않으면 None."""
    cwd = Path(event["cwd"])
    folders = commit_folders(event["tool_input"]["command"], cwd)
    if not any([unasked(folder, cwd, event.get("session_id")) for folder in folders]):
        return None
    return ("커밋 전 확인(커밋마다 한 번). 이 작업에서 알게 된 사실, 정한 것과 그 이유, 시험과 조사의 결과 가운데 문서에 "
            f"적지 않은 것이 있는지 {Path(__file__).resolve().parent.parent / 'ingest-workflow.md'}의 \"기록하는 때\"로 본다. "
            "있으면 알맞은 범주의 문서에 반영해 이 커밋에 넣는다. 문서의 진술을 바뀐 내용으로 고쳤으면 달라진 점을 커밋 "
            "메시지에 적는다. 빠진 것이 없으면 같은 명령을 그대로 다시 실행한다.")


def main(argv: "list[str]") -> int:
    try:
        if argv not in USES:
            raise ValueError(USAGE)
        event = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        if argv == ["commit"]:
            text = commit(event)
            if text:
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                         "permissionDecisionReason": text}}))
            return 0
        text = stop(event)
        if text and "--continue" in argv:
            print(json.dumps({"decision": "block", "reason": f"{text} 할 것이 없으면 이미 낸 답을 되풀이하지 말고 한 줄로 끝낸다."}))
        elif text:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "Stop", "additionalContext": text}}))
    except Exception as exc:  # noqa: BLE001 - 훅의 오류가 응답을 막거나 화면을 어지럽히지 않게 한다
        if argv not in USES:
            print(exc, file=sys.stderr)
        elif argv == ["commit"]:
            print(json.dumps({"systemMessage": f"커밋 전 확인 훅이 실패해 확인 없이 지나갔다: {type(exc).__name__}: {exc}"}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
