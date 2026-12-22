#!/usr/bin/env python3
"""git 훅의 판정 (git 의존). 훅 파일은 Python을 찾아 이것을 부르기만 한다.

사용법: python3 git_checks.py <이벤트> [git이 훅에 넘긴 인자]
    작업 폴더는 git이 훅을 돌리는 자리(작업 트리의 루트)다. 손으로 부르지 않는다.

맡는 규칙:
    prepare-commit-msg  main에 머지가 아닌 커밋을 막는다. MERGE_HEAD가 있으면 머지다.
        부모 없는 첫 커밋, 서브모듈 포인터만 바꾼 커밋, 등록한 예외 커밋, 머지 커밋이나
        첫 커밋의 amend는 통과한다.
    commit-msg  reference/ 원본의 수정, 삭제, 이동을 막는다. 새 자료의 추가, 폴더 색인,
        AGENTS.md, CLAUDE.md, AGENTS/, reference/AGENTS.md가 등재한 진척 기록 폴더는
        통과한다. 메시지에 "Reference-Change: <사유>" 줄이 있으면 통과한다. 머지는 모든
        부모와 다른 것만 본다.
    pre-push  표준 입력의 참조마다 본다. 원격 main의 삭제와 강제 푸시, 등록한 예외가
        아닌 main 직접 커밋이 든 푸시를 막는다(원격에 main이 처음 생기는 푸시와, 다른 원격의
        main에 이미 있는 커밋은 뺀다).
        클론의 로컬 git 설정 epistemic.denylist가 가리키는 목록(UTF-8, 한 줄에 문자열
        하나, 빈 줄과 #으로 시작하는 줄은 건너뜀)의 문자열이 새로 나갈 커밋의 더한 줄,
        파일 경로, 커밋 메시지, 주석 태그의 메시지나 브랜치와 태그 이름에 있으면 막는다. 대소문자는 가리지
        않고, 걸린 문자열은 내지 않는다. 설정한 목록 파일이 없으면 막는다. 공개 레포인데
        설정이 없으면 알린다.
    pre-commit  바뀐 문서의 date modified를 KST 오늘로 올리고, .claude/skills의 SKILL.md를
        .agents/skills에 맞춰 스테이지에 더한다. 새로 더한 문서, 태그나 date modified만
        바뀐 문서, reference/, 동결 문서(date closed), 상류 묶음, 출고 상태의 TASK_TREE.md와
        STATUS.md(STATUS에 수행 시각이 하나도 없음), 스테이지와 작업 트리가 다른 파일은 고치지
        않는다. 경로를 지정한 커밋(git commit -- <경로>)은 훅이 더한
        것이 본 색인에 남지 않아 고치지 않고 알린다. 머지 커밋과 첫 커밋에서는 돌지
        않는다. 동결 문서의 변경과 완료 마크 없이 지운 작업 노드를 알린다.
    pre-merge-commit, pre-commit  main에 머지하는 브랜치의 첫 커밋이 작업 트리를 바꾸지
        않았으면 착수 등재가 없다고 알린다. 원격 main을 받는 머지는 뺀다.
    post-merge  main에서, 이미 머지된 브랜치와 그 워크트리를 알린다. unit_task.py merge가
        스스로 지울 브랜치(환경 변수 UNIT_TASK_MERGING)는 뺀다.

    상류 묶음은 상류 레포에서도 고치지 않는다. 상류와 자손을 가릴 표시가 없고, 훅이
    날짜를 바꾸면 손으로 다시 만든 출고 목록이 어긋난다.

자손 설정 AGENTS/git-checks.json (모두 선택):
    {"main_commit_exceptions": [{"author": "<작성자 이름>",
                                 "message": "<첫 줄 전체에 맞는 정규식>",
                                 "paths": ["<파일이나 폴더의 루트 상대 경로>"]}],
     "public": false, "worktree_dir": "<워크트리를 둘 자리>"}
    예외는 셋이 다 맞을 때만(경로는 바뀐 파일 전부) 통과한다.

종료 코드:
    0  통과. 알릴 것이 있으면 표준 오류에 낸다
    1  막음. 이유와 다음에 칠 명령을 표준 오류에 낸다
    2  막는 점검이나 자동 수정이 오류로 끝남(막는다), 사용법 오류.
       알림 점검의 오류는 한 줄만 알리고 통과시킨다
"""

import json
import os
import re
import shlex
import sys
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

from _audit_core import (
    DESCRIPTOR_NAME, FRONT_MATTER_RE, NORMS_DIR_NAME, REFERENCE_DIR,
    field_key_pattern, in_progress_dir, is_bundle_path, is_index_file, nfc,
    registered_progress_dirs)
from _tags_core import TagFormatError, find_tags_block
from audit_structure import CLAUDE_SKILLS, CODEX_SKILLS, SKILL_FILE
from build_index import _git
from check_semantic_audit import KST, STATUS_REL, TIMESTAMP_RE
from retag import _under, _write_atomic
from session_brief import TASK_TREE_REL, task_nodes

CONFIG_REL = "AGENTS/git-checks.json"
MAIN_REF = "refs/heads/main"
TOOLS_DIR = Path(__file__).resolve().parent
MAX_LINES = 15
_ENC = ("utf-8", "surrogateescape")

DATE_RE = re.compile(field_key_pattern("date modified") + r"[ \t]*(\d{4}-\d{2}-\d{2})", re.M)
CLOSED_RE = re.compile(field_key_pattern("date closed") + r"[ \t]*\S", re.M)
REFERENCE_TRAILER_RE = re.compile(r"^Reference-Change:[ \t]*\S", re.M)
HUNK_RE = re.compile(rb"^(@@+) .*?\+(\d+)")


class Blocked(Exception):
    """커밋이나 푸시를 막는다. command는 다음에 칠 명령이다."""

    def __init__(self, reason: str, command: str):
        super().__init__(reason)
        self.command = command


class Change(NamedTuple):
    """git --raw 출력의 한 항목. old_path는 이동이 아니면 path와 같다."""

    old_mode: str
    new_mode: str
    old_sha: str
    new_sha: str
    status: str
    path: str
    old_path: str


# --- 설정 ---

def load_config(root: Path) -> dict:
    """AGENTS/git-checks.json을 읽는다. 파일이 없으면 기본값, 형식이 틀리면 ValueError.

    반환은 {"main_commit_exceptions": [{"author", "message", "paths"}], "public": bool,
    "worktree_dir": str 또는 None}이다. paths는 끝 슬래시를 뗀 NFC 경로다.
    """
    config = {"main_commit_exceptions": [], "public": False, "worktree_dir": None}
    path = root / CONFIG_REL
    if not path.exists():
        return config

    def need(ok: bool, message: str) -> None:
        if not ok:
            raise ValueError("%s: %s" % (CONFIG_REL, message))

    def text(value) -> bool:
        return isinstance(value, str) and bool(value.strip())

    try:
        data = json.loads(path.read_bytes().decode("utf-8"))
    except ValueError as e:
        raise ValueError("%s: JSON으로 읽을 수 없다 - %s" % (CONFIG_REL, e)) from None
    need(isinstance(data, dict), "최상위가 객체가 아니다")
    unknown = sorted(set(data) - set(config))
    need(not unknown, "모르는 키 - %s" % ", ".join(unknown))
    config.update(data)
    need(isinstance(config["public"], bool), "public이 true나 false가 아니다")
    need(config["worktree_dir"] is None or text(config["worktree_dir"]),
         "worktree_dir이 비지 않은 문자열이 아니다")
    items = config["main_commit_exceptions"]
    need(isinstance(items, list), "main_commit_exceptions가 목록이 아니다")
    exceptions = []
    for i, item in enumerate(items, 1):
        where = "main_commit_exceptions %d번째" % i
        need(isinstance(item, dict) and set(item) == {"author", "message", "paths"},
             where + "의 키가 author, message, paths 셋이 아니다")
        need(text(item["author"]) and text(item["message"]),
             where + "의 author나 message가 비지 않은 문자열이 아니다")
        try:
            re.compile(item["message"])
        except re.error as e:
            need(False, "%s의 message가 정규식이 아니다 - %s" % (where, e))
        paths = item["paths"]
        need(isinstance(paths, list) and bool(paths)
             and all(text(p) and p.strip("/") for p in paths),
             where + "의 paths가 비지 않은 경로 목록이 아니다")
        exceptions.append(dict(item, paths=[nfc(p).rstrip("/") for p in paths]))
    config["main_commit_exceptions"] = exceptions
    return config


# --- git 조회 ---

def git(root: Path, *args: str, stdin: "bytes | None" = None, ok=(0,)) -> "bytes | None":
    """git의 표준 출력. 종료 코드가 0이 아니면서 ok에 있으면 None, 없으면 RuntimeError."""
    r = _git(root, ["-c", "core.quotePath=false", *args], stdin)
    if r.returncode not in ok:
        raise RuntimeError("git %s 실패 - %s" % (args[0], r.stderr.decode(*_ENC).strip()))
    return r.stdout if r.returncode == 0 else None


def rev(root: Path, name: str) -> "str | None":
    """커밋 해시. 없으면 None."""
    out = git(root, "rev-parse", "-q", "--verify", name + "^{commit}", ok=(0, 1, 128))
    return out.decode().strip() if out else None


def on_main(root: Path) -> bool:
    return git(root, "symbolic-ref", "-q", "HEAD", ok=(0, 1)) == (MAIN_REF + "\n").encode()


def merge_heads(root: Path) -> "list[str]":
    """진행 중인 머지의 상대 커밋들. 머지가 아니면 빈 목록."""
    path = root / git(root, "rev-parse", "--git-path", "MERGE_HEAD").decode(*_ENC).rstrip("\n")
    return path.read_text(encoding="ascii").split() if path.is_file() else []


def changes(root: Path, command: str, *args: str) -> "list[Change]":
    """diff-index나 diff-tree가 낸 바뀐 항목들."""
    out = git(root, command, "-r", "--raw", "-z", "--no-abbrev", "--ignore-submodules=none", *args)
    fields = iter(out.decode(*_ENC).split("\0")[:-1])
    found = []
    for head in fields:
        old_mode, new_mode, old_sha, new_sha, status = head[1:].split(" ")
        old_path = next(fields)
        path = next(fields) if status[0] in "RC" else old_path
        found.append(Change(old_mode, new_mode, old_sha, new_sha, status[0], path, old_path))
    return found


def staged_changes(root: Path, base: str = "HEAD", *args: str) -> "list[Change]":
    return changes(root, "diff-index", "--cached", *args, base)


def blobs(root: Path, shas: "list[str]") -> "list[str]":
    """해시마다 blob 내용. 없는 쪽(0으로만 된 해시)은 빈 문자열이다."""
    out = git(root, "cat-file", "--batch", stdin="".join(s + "\n" for s in shas).encode())
    found = []
    pos = 0
    for _ in shas:
        end = out.index(b"\n", pos)
        header = out[pos:end].split(b" ")
        pos = end + 1
        if header[-1] == b"missing":
            found.append("")
            continue
        size = int(header[2])
        found.append(out[pos:pos + size].decode(*_ENC))
        pos += size + 1
    return found


def commits(root: Path, *revs: str) -> "list[tuple[str, str, str]]":
    """범위의 커밋마다 (해시, 작성자 이름, 메시지)."""
    out = git(root, "log", "--no-show-signature", "--encoding=UTF-8",
              "--format=%H%x00%an%x00%B%x00", *revs, "--")
    f = out.decode("utf-8", "replace").split("\0")
    return [(f[i].strip(), f[i + 1], f[i + 2]) for i in range(0, len(f) - 1, 3)]


def tool_command(root: Path, args: str) -> str:
    """안내에 적을 unit_task.py 명령."""
    path = TOOLS_DIR / "unit_task.py"
    try:
        shown = path.relative_to(root.resolve())
    except ValueError:
        shown = path
    return "%s -B %s %s" % (Path(sys.executable).stem, shlex.quote(shown.as_posix()), args)


def listed(lines: "list[str]") -> str:
    """안내 아래에 붙일 목록. MAX_LINES줄까지만 낸다."""
    more = ["외 %d건" % (len(lines) - MAX_LINES)] if len(lines) > MAX_LINES else []
    return "".join("\n  " + line for line in [*lines[:MAX_LINES], *more])


def notice(event: str, text: str, lines: "list[str]" = ()) -> None:
    print("%s: 알림 - %s%s" % (event, text, listed(lines)), file=sys.stderr)


# --- main 직접 커밋 ---

def direct_commit_allowed(
    exceptions: "list[dict]", author: str, message: str, changed: "list[Change]",
) -> bool:
    """머지가 아닌 커밋이 main에 있어도 되는가: 포인터만 바꿨거나 등록한 예외다."""
    if not changed:
        return False
    if all(c.old_mode == c.new_mode == "160000" for c in changed):
        return True
    subject = next((s.strip() for s in message.splitlines()
                    if s.strip() and not s.startswith("#")), "")
    paths = [nfc(p) for c in changed for p in (c.path, c.old_path)]
    return any(
        nfc(author) == nfc(e["author"]) and re.fullmatch(e["message"], subject)
        and all(any(_under(p, s) for s in e["paths"]) for p in paths)
        for e in exceptions)


def check_main_commit(event: str, root: Path, args: "list[str]") -> None:
    if not on_main(root) or merge_heads(root) or rev(root, "HEAD") is None:
        return
    changed = staged_changes(root)
    parents = len(git(root, "rev-list", "--parents", "-n", "1", "HEAD").split()) - 1
    # git은 --amend에 "commit HEAD"를 넘기지만 -m을 함께 주면 "message"만 넘긴다. 그때는
    # 바뀐 것이 없는 커밋을 메시지만 고치는 amend로 본다. 틀려도 푸시 점검이 다시 본다.
    # -C HEAD와 -c HEAD에도 "commit HEAD"를 넘겨 amend와 가를 수 없다. HEAD가 머지이면 이렇게
    # 만든 직접 커밋이 통과하고, 푸시 점검이 막는다.
    amend = args[1:3] == ["commit", "HEAD"]
    if parents != 1 and (amend or not changed):
        return
    if amend:
        changed = staged_changes(root, "HEAD^")
    author = git(root, "var", "GIT_AUTHOR_IDENT").decode("utf-8", "replace").rsplit(" <", 1)[0]
    message = Path(args[0]).read_text(encoding="utf-8", errors="replace")
    if not direct_commit_allowed(
            load_config(root)["main_commit_exceptions"], author, message, changed):
        raise Blocked("main에는 머지 커밋만 만든다. 작업 브랜치에서 커밋한 뒤 머지한다. 작업 트리에 없는 노드면 "
                      "--new를 붙이고, 지금의 변경은 git-hooks.md \"막혔을 때\"의 명령으로 새 워크트리에 옮긴다.",
                      tool_command(root, 'start <type> <설명> --node "<노드 제목>"'))


def check_main_push(root: Path, local: str, remote: str, exceptions: "list[dict]") -> None:
    if not local.strip("0"):
        raise Blocked("원격 main을 지우는 푸시다.", "git branch -r")
    if not remote.strip("0"):
        return  # 원격에 main이 처음 생긴다. 견줄 원격 이력이 없다.
    if rev(root, remote) is None:
        raise Blocked("원격 main의 커밋이 이 클론에 없어 견줄 수 없다. 받은 뒤 다시 푸시한다.",
                      "git fetch")
    if git(root, "merge-base", "--is-ancestor", remote, local, ok=(0, 1)) is None:
        raise Blocked("원격 main의 이력을 버리는 강제 푸시다. 원격 main을 머지한 뒤 푸시한다.",
                      "git log --oneline %s..%s" % (local[:12], remote[:12]))
    found = [
        "%s %s" % (sha[:12], message.split("\n", 1)[0])
        for sha, author, message in commits(
            root, "--first-parent", "--min-parents=1", "--max-parents=1", remote + ".." + local,
            "--not", "--remotes=*/main")  # 다른 원격의 main에 이미 있는 커밋은 새것이 아니다
        if not direct_commit_allowed(
            exceptions, author, message,
            changes(root, "diff-tree", "--no-renames", sha + "^", sha))]
    if found:
        raise Blocked("main에 머지를 거치지 않은 커밋이 있다." + listed(found),
                      tool_command(root, "fix-main <type> <설명>"))


# --- 공개 경계 ---

def load_denylist(root: Path) -> "list[str] | None":
    """금지 문자열(접은 형태). 클론에 설정이 없으면 None, 설정한 파일이 없으면 Blocked."""
    out = git(root, "config", "--local", "--type=path", "--get", "epistemic.denylist", ok=(0, 1))
    if out is None:
        return None
    path = root / out.decode(*_ENC).rstrip("\n")
    if not path.is_file():
        raise Blocked("epistemic.denylist가 가리키는 금지 문자열 목록이 없다. 설정을 고친다.",
                      "git config --local epistemic.denylist <목록 파일>")
    # 메모장이 붙인 BOM이 첫 문자열에 섞이면 조용히 안 걸리므로 떼고 읽는다.
    lines = [s.strip() for s in path.read_text(encoding="utf-8-sig").splitlines()]
    return [nfc(s).casefold() for s in lines if s and not s.startswith("#")]


def denied_added(root: Path, shas: "list[str]", denied) -> "list[str]":
    """커밋들이 더한 줄과 더한 파일의 경로에서 걸린 위치. 머지는 모든 부모와 다른 줄만 본다."""
    out = git(root, "diff-tree", "--stdin", "-r", "-p", "-c", "--root", "--text", "-U0",
              "--no-renames", "--no-color", "--no-ext-diff", "--no-textconv",
              stdin="".join(s + "\n" for s in shas).encode())
    found = []
    sha = path = b""
    in_hunk = False
    width = number = 0
    for line in out.split(b"\n"):
        if re.fullmatch(rb"[0-9a-f]{40,64}", line):
            sha = line
        elif line.startswith(b"diff --"):
            in_hunk = False
            path = line.split(b" ", 2)[2]
            if line.startswith(b"diff --git "):
                path = path[len(path) // 2 + 1:].strip(b'"')[2:]  # a/<경로> b/<경로>
        elif line.startswith(b"new file mode") and denied(path):
            found.append("%s 파일 경로" % sha[:12].decode())
        elif line.startswith(b"@@"):
            m = HUNK_RE.match(line)
            in_hunk, width, number = True, len(m.group(1)) - 1, int(m.group(2))
        elif in_hunk and b"-" not in line[:width] and not line.startswith(b"\\"):
            if line[:width] == b"+" * width and denied(line[width:]):
                # 경로 자체가 걸렸으면 그 이름도 내지 않는다.
                name = "(이름이 걸린 파일)" if denied(path) else path.decode("utf-8", "replace")
                found.append("%s %s:%d" % (sha[:12].decode(), name, number))
            number += 1
    return found


def check_denylist(root: Path, remote_name: str, refs: "list[list[str]]", words: "list[str]") -> None:
    def denied(data) -> bool:
        text = data.decode("utf-8", "replace") if isinstance(data, bytes) else data
        text = nfc(text).casefold()
        return any(w in text for w in words)

    if any(denied(r[2]) for r in refs):
        raise Blocked("푸시하는 브랜치나 태그의 이름에 금지 문자열이 있다. 이름을 바꾼다.",
                      "git branch -m <새 이름>")
    # 커밋으로 풀었을 때 해시가 달라지는 것이 태그 객체다. 머리(대상, 이름, 작성자) 뒤가 메시지다.
    tags = [r for r in refs if rev(root, r[1]) != r[1]]
    found = [r[2] for r, text in zip(tags, blobs(root, [r[1] for r in tags]))
             if denied(text.partition("\n\n")[2])]
    if found:
        raise Blocked("주석 태그의 메시지에 금지 문자열이 있다. 태그를 지우고 다시 만든다."
                      + listed(found), "git tag -d <태그>")
    known = [r[3] for r in refs if r[3].strip("0") and rev(root, r[3])]
    new = commits(root, *[r[1] for r in refs], "--not", "--remotes=" + remote_name, *known)
    if not new:
        return
    found = ["%s 커밋 메시지" % sha[:12] for sha, _, message in new if denied(message)]
    found += denied_added(root, [sha for sha, _, _ in new], denied)
    if found:
        raise Blocked("금지 문자열이 공개된다. 아직 푸시하지 않은 이 커밋들을 고쳐 쓴다."
                      + listed(found), "git show " + found[0].split(" ")[0])


def check_push(event: str, root: Path, args: "list[str]") -> None:
    refs = [line.split(" ") for line in sys.stdin.buffer.read().decode(*_ENC).splitlines()]
    if not refs:
        return
    config = load_config(root)
    for _, local, remote_ref, remote in refs:
        if remote_ref == MAIN_REF:
            check_main_push(root, local, remote, config["main_commit_exceptions"])
    words = load_denylist(root)
    if words is None:
        if config["public"]:
            notice(event, "공개 레포인데 이 클론에 금지 문자열 목록이 없어 공개 경계를 보지 않았다. "
                   "git config --local epistemic.denylist <목록 파일>로 설정한다.")
        return
    refs = [r for r in refs if r[1].strip("0")]
    if refs and words:
        check_denylist(root, args[0], refs, words)


# --- reference/ 원본 ---

def check_reference(event: str, root: Path, args: "list[str]") -> None:
    if rev(root, "HEAD") is None:
        return
    progress = registered_progress_dirs(root)

    def original(path: str) -> bool:
        parts = nfc(path).split("/")
        if parts[0] != REFERENCE_DIR or len(parts) < 2 or parts[1] == NORMS_DIR_NAME:
            return False
        if len(parts) == 2 and (parts[1] in (DESCRIPTOR_NAME, "CLAUDE.md") or is_index_file(parts[1])):
            return False
        return not in_progress_dir(path, progress)

    sides = [{c.path: c.status for c in staged_changes(root, base, "--no-renames")}
             for base in ["HEAD", *merge_heads(root)]]
    found = sorted(p for p in set.intersection(*map(set, sides))
                   if original(p) and any(s[p] != "A" for s in sides))
    message = Path(args[0]).read_text(encoding="utf-8", errors="replace")
    if found and not REFERENCE_TRAILER_RE.search(message):
        raise Blocked(
            "reference/ 원본은 고치거나 지우거나 옮기지 않는다." + listed(found)
            + "\n사용자가 정한 변경이면 메시지에 'Reference-Change: <사유>' 줄을 넣는다. "
            "아니면 스테이지에서 뺀다.", "git restore --staged -- reference/")


# --- 커밋 전 수정과 알림 ---

def front_matter(text: str) -> str:
    m = FRONT_MATTER_RE.match(text)
    return m.group(1) if m else ""


def content_key(text: str) -> str:
    """태그와 date modified를 뺀 내용. 둘만 바뀐 문서는 내용이 바뀐 것으로 보지 않는다."""
    text = text.replace("\r\n", "\n")
    front = front_matter(text)
    if not front:
        return text
    rest = text[FRONT_MATTER_RE.match(text).end(1):]
    try:
        block = find_tags_block(front)
    except TagFormatError:
        block = None
    if block:
        front = front[:block.start] + front[block.end:]
    return DATE_RE.sub("", front) + rest


def changed_docs(root: Path) -> "list[tuple[Change, str, str]]":
    """내용이 바뀌거나 지워지거나 옮기며 바뀐 .md 문서의 (항목, 앞 내용, 뒤 내용). reference/는 뺀다."""
    found = [c for c in staged_changes(root, "HEAD", "-M")
             if c.status in "MDR" and c.path.endswith(".md") and c.old_mode.startswith("100")
             and not c.path.startswith(REFERENCE_DIR + "/")]
    texts = blobs(root, [c.old_sha for c in found] + [c.new_sha for c in found])
    return [(c, old, new) for c, old, new in zip(found, texts, texts[len(found):])
            if content_key(old) != content_key(new)]


def raise_dates(root: Path, fixable) -> "tuple[list[str], list[str]]":
    """date modified를 오늘로 올린다. (고친 경로, 올려야 하나 고치지 못한 경로)."""
    today = datetime.now(KST).date().isoformat()
    fixed, left = [], []
    # 출고 상태에서 날짜를 바꾸면 자손이 상류를 받을 때마다 충돌한다.
    status = git(root, "cat-file", "blob", ":" + STATUS_REL.as_posix(), ok=(0, 128))
    shipped = ((TASK_TREE_REL, STATUS_REL.as_posix())
               if status and not TIMESTAMP_RE.search(status.decode(*_ENC)) else ())
    for c, old, new in changed_docs(root):
        m = DATE_RE.search(front_matter(new))
        if not m or m.group(1) >= today or is_bundle_path(root, root / c.path) or c.path in shipped:
            continue
        if CLOSED_RE.search(front_matter(old)) or CLOSED_RE.search(front_matter(new)):
            continue
        if not fixable(c.path):
            left.append(c.path)
            continue
        path = root / c.path
        text = path.read_bytes().decode(*_ENC)  # 줄바꿈을 지키려고 작업 트리의 바이트를 고친다
        front = FRONT_MATTER_RE.match(text)
        at = front.start(1) + DATE_RE.search(front.group(1)).start(1)
        _write_atomic(path, (text[:at] + today + text[at + len(today):]).encode(*_ENC))
        fixed.append(c.path)
    return fixed, left


def mirror_skills(root: Path, fixable) -> "tuple[list[str], list[str]]":
    """이번 커밋이 바꾼 SKILL.md의 사본을 맞춘다. (바꾼 사본, 맞추지 못한 사본).

    사본은 HEAD와 같을 때만 덮거나 지운다. 사본에만 있는 편집을 잃지 않으려는 것이다.
    """
    done, left = [], []
    names = {parts[2] for c in staged_changes(root, "HEAD", "--no-renames")
             for parts in [tuple(c.path.split("/"))]
             if len(parts) == 4 and parts[:2] in (CLAUDE_SKILLS, CODEX_SKILLS)
             and parts[3] == SKILL_FILE}
    for name in sorted(names):
        source = "/".join((*CLAUDE_SKILLS, name, SKILL_FILE))
        copy = "/".join((*CODEX_SKILLS, name, SKILL_FILE))
        lf = [p.read_bytes().replace(b"\r\n", b"\n") if p.is_file() else None
              for p in (root / source, root / copy)]
        old = [out and out.replace(b"\r\n", b"\n") for out in
               (git(root, "cat-file", "blob", "HEAD:" + p, ok=(0, 128)) for p in (source, copy))]
        if lf[0] == lf[1] or (lf[0] is None and (old[0] is None or lf[1] != old[0])):
            continue  # 이미 같거나, 사본 쪽에만 있는 스킬이다
        if not fixable(source) or not fixable(copy) or lf[1] not in (None, old[1]):
            left.append(copy)
        elif lf[0] is None:
            (root / copy).unlink()
            done.append(copy)
        else:
            (root / copy).parent.mkdir(parents=True, exist_ok=True)
            (root / copy).write_bytes((root / source).read_bytes())
            done.append(copy)
    return done, left


def fix_staged(event: str, root: Path, args: "list[str]") -> None:
    if merge_heads(root) or rev(root, "HEAD") is None:
        return
    # 경로를 지정한 커밋의 임시 색인. 여기에 더한 것은 본 색인에 남지 않아, 다음 커밋이 되돌린다.
    partial = os.path.basename(os.environ.get("GIT_INDEX_FILE", "")).startswith("next-index-")
    dirty = set(git(root, "diff", "--name-only", "-z").decode(*_ENC).split("\0"))

    def fixable(path: str) -> bool:
        return not partial and path not in dirty

    dates, dates_left = raise_dates(root, fixable)
    skills, skills_left = mirror_skills(root, fixable)
    fixed = dates + skills
    if fixed:
        try:
            git(root, "update-index", "--add", "--remove", "-z", "--stdin",
                stdin="".join(p + "\0" for p in fixed).encode(*_ENC))
        except RuntimeError as e:
            raise Blocked("훅이 고친 파일을 스테이지에 더하지 못했다. %s" % e,
                          "git add -- " + shlex.join(fixed)) from None
    if dates_left:
        notice(event, "경로를 지정한 커밋이거나 스테이지와 작업 트리가 달라 date modified를 "
               "올리지 않았다. 직접 올린다.", dates_left)
    if skills_left:
        notice(event, "스킬 사본을 맞추지 않았다. 원본은 .claude/skills/이다. "
               "사본에만 있는 편집을 원본으로 옮기고 같은 내용으로 둔다.", skills_left)


def notice_docs(event: str, root: Path, args: "list[str]") -> None:
    if merge_heads(root) or rev(root, "HEAD") is None:
        return
    docs = changed_docs(root)
    frozen = [c.old_path for c, old, _ in docs if CLOSED_RE.search(front_matter(old))]
    if frozen:
        notice(event, "동결 문서(date closed)를 바꿨다. 의미 내용을 바꾸는 변경이면 거두고 "
               "새 날짜의 새 문서로 쓴다. 허용된 편집은 document-temporality.md "
               "\"날짜 프리픽스의 의미와 종결 신호\"에 있다.", frozen)
    for c, old, new in docs:
        if c.old_path != TASK_TREE_REL:
            continue
        kept = {nfc(n.title) for n in task_nodes(new)}
        lost = [n.title for n in task_nodes(old) if n.state in " /" and nfc(n.title) not in kept]
        if lost:
            notice(event, "완료 마크 없이 지운 작업 노드가 있다. 끝난 작업이면 마크를 먼저 "
                   "커밋한 뒤 지운다.", lost)


# --- 머지 ---

def notice_start(event: str, root: Path, args: "list[str]") -> None:
    if not on_main(root):
        return
    # 자동 머지의 머지 커밋 전 훅 시점에는 MERGE_HEAD가 없고 GITHEAD_<해시> 환경 변수만 있다.
    heads = merge_heads(root) or [k[8:] for k in os.environ if k.startswith("GITHEAD_")]
    for head in heads:
        if git(root, "for-each-ref", "--contains", head, "refs/remotes/*/main"):
            continue  # 원격 main을 받는 머지
        line = git(root, "rev-list", "--reverse", "--first-parent", "HEAD.." + head).decode().split()
        if not line or git(root, "cat-file", "-e", head + ":" + TASK_TREE_REL, ok=(0, 1, 128)) is None:
            continue
        if not git(root, "diff-tree", "-r", "--name-only", line[0] + "^", line[0], "--", TASK_TREE_REL):
            notice(event, "머지하는 브랜치의 첫 커밋 %s이 작업 트리 착수 등재가 아니다." % line[0][:12])


def notice_leftovers(event: str, root: Path, args: "list[str]") -> None:
    if not on_main(root):
        return
    # main의 첫 부모 이력에 끝이 있는 브랜치는 아직 커밋이 없는 새 작업일 수 있어 뺀다.
    line = set(git(root, "rev-list", "--first-parent", "HEAD").decode().split())
    found = []
    out = git(root, "for-each-ref", "--merged", "HEAD",
              "--format=%(objectname)%00%(refname:lstrip=2)%00%(worktreepath)", "refs/heads")
    for ref in out.decode("utf-8", "replace").splitlines():
        sha, name, worktree = ref.split("\0")
        if sha not in line and name != os.environ.get("UNIT_TASK_MERGING"):
            found.append(name + (" (워크트리 %s)" % worktree if worktree else ""))
    if found:
        notice(event, "이미 머지된 브랜치가 남아 있다. 이 작업의 것이면 "
               + tool_command(root, "cleanup <브랜치>") + " 로 지운다.", found)


# 이벤트마다 (막거나 고치는 점검, 알림 점검)
EVENTS = {
    "pre-commit": ((fix_staged,), (notice_docs, notice_start)),
    "pre-merge-commit": ((), (notice_start,)),
    "prepare-commit-msg": ((check_main_commit,), ()),
    "commit-msg": ((check_reference,), ()),
    "pre-push": ((check_push,), ()),
    "post-merge": ((), (notice_leftovers,)),
}


def main(argv: "list[str]") -> int:
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace", newline="\n")
    if not argv or argv[0] not in EVENTS:
        print("Error: usage. git_checks.py <%s>" % "|".join(EVENTS), file=sys.stderr)
        return 2
    event, args = argv[0], argv[1:]
    checks, notices = EVENTS[event]
    try:
        root = Path(git(Path.cwd(), "rev-parse", "--show-toplevel").decode(*_ENC).rstrip("\n"))
        for check in checks:
            check(event, root, args)
    except Blocked as e:
        print("%s: 막음 - %s\n다음 명령: %s" % (event, e, e.command), file=sys.stderr)
        return 1
    except Exception as e:  # 조용히 통과하면 보호가 있다고 잘못 믿는다
        print("%s: 점검이 오류로 끝나 막는다 - %s: %s\n다음 명령: git status"
              % (event, type(e).__name__, e), file=sys.stderr)
        return 2
    for check in notices:
        try:
            check(event, root, args)
        except Exception as e:
            print("%s: 알림 점검 %s 실패, 통과시킨다 - %s: %s"
                  % (event, check.__name__, type(e).__name__, str(e).split("\n")[0]), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
