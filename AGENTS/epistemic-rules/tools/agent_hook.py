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

입력: 표준 입력의 JSON. cwd를 읽는다.
사용법: agent_hook.py stop [--continue]

종료 코드: 늘 0. 입력 오류나 사용법 오류에도 0이다. 응답 종료 훅에서 2는 응답을 막는 뜻이다.
"""

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from session_brief import git  # noqa: E402

NOTICE_NAME = "epistemic-stop-notice"
USAGE = "사용법: agent_hook.py stop [--continue]"
USES = (["stop"], ["stop", "--continue"])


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


def main(argv: "list[str]") -> int:
    try:
        if argv not in USES:
            raise ValueError(USAGE)
        text = stop(json.loads(sys.stdin.buffer.read().decode("utf-8")))
        if text and "--continue" in argv:
            print(json.dumps({"decision": "block", "reason": f"{text} 할 것이 없으면 이미 낸 답을 되풀이하지 말고 한 줄로 끝낸다."}))
        elif text:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "Stop", "additionalContext": text}}))
    except Exception as exc:  # noqa: BLE001 - 훅의 오류가 응답을 막거나 화면을 어지럽히지 않게 한다
        if argv not in USES:
            print(exc, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
