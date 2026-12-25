#!/usr/bin/env python3
"""단위 작업의 기계적인 단계를 맡는다 (시작, 마감, 머지, 정리, 남은 브랜치 조회, main 직접 커밋 정정).

맡는 규칙: branch-strategy.md "작업 공간"과 "브랜치 네이밍 룰", unit-task-workflow.md의
진입과 종료 흐름, unit-task-workflow/merge-types.md의 브랜치 관리자 타입과 직접 커밋 정정,
worklog의 task-tree.md 노드 표기와 삭제 규칙.

사용법 (레포 안 어느 폴더에서나, finish는 작업 워크트리에서):
    unit_task.py start <type> <설명> --node "<노드 제목>" [--new [--parent "<노드 제목>"]]
        오늘(KST) 날짜로 <type>/YYMMDD-<설명> 브랜치와 워크트리를 만들고, 받지 않은 서브모듈을
        받고, 노드를 [/]와 브랜치 속성으로 등재한 시작점 커밋을 만들어 푸시한다. [ ]인 조상 노드도
        [/]로 바꾼다. 없는 노드는 --new로 만든다(--parent의 마지막 자식, 없으면 마지막 루트).
        워크트리 경로 한 줄을 낸다.
    unit_task.py finish [--pending]
        현재 브랜치를 속성에 적은 노드의 완료 마크 커밋과 노드 삭제 커밋을 만든다.
        --pending은 머지 뒤에야 확인할 수 있는 노드를 [/]로 두고 브랜치 속성만 지운다.
        바뀐 파일 수와 남은 노드를 낸다. 푸시하지 않는다.
    unit_task.py merge <브랜치> --summary "<요약>" [--body-file <파일>]
        주 워크트리의 main에 --no-ff로 머지하고 푸시한 뒤 cleanup을 한다. 브랜치 끝 커밋의 의미
        감사 trailer를 머지 커밋에 잇는다. 사용자가 머지를 결정했는지는 부르는 쪽이 확인한다.
    unit_task.py cleanup <브랜치>
        main에 머지된 브랜치의 워크트리, 로컬 브랜치, origin 브랜치를 지운다. 폴더가 잠겨 워크트리
        삭제가 멈췄던 것이면, 다시 실행할 때 남은 빈 폴더부터 지운다.
    unit_task.py leftovers
        현재 폴더가 속한 레포에서 작업이 끝났는데 남은 브랜치를 한 줄에 하나씩
        `<종류><탭><브랜치><탭><워크트리 경로>`로 낸다. 종류는 merged(머지됐다)와 gone(머지되지
        않았는데 상류 브랜치가 원격에서 사라졌다)이다. 읽기만 하고 fetch하지 않는다.
    unit_task.py fix-main <type> <설명> [--summary "<요약>"]
        main 끝에 이어진 직접 커밋을 정정한다. 푸시하지 않은 것은 작업 브랜치로 옮기고 로컬 main을
        되돌린다(origin/main이 있으면 거기에 맞춘다). 푸시한 것은 정정 머지 커밋을 만들어 두고
        사용자 결정을 기다리며 멈춘다. 등록된 예외 커밋은 건드리지 않는다.

경계:
    - 도중에 실패하면 같은 명령을 다시 실행해 이어 간다. start와 fix-main은 브랜치 이름에 날짜가
      들므로 같은 날 안에서만 이어진다.
    - origin 원격이 없으면 받기와 푸시만 빼고 돈다. 다른 이름의 원격은 보지 않는다.
    - 워크트리는 미커밋, 미추적, 푸시하지 않은 커밋이 없을 때만 지운다. git이 무시하는 파일은
      git worktree remove처럼 확인 없이 함께 지워진다.

종료 코드:
    0  완료. start, finish, leftovers 밖에서는 아무것도 출력하지 않는다
    1  멈춤. 이유와 다음에 칠 명령을 표준 오류로 낸다
    2  사용법 오류
"""

import argparse
import os
import re
import stat
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _audit_core import nfc  # noqa: E402
from _setup_core import submodule_paths, toplevel  # noqa: E402
from check_semantic_audit import KST, parse_condition  # noqa: E402
from git_checks import changes, commits, direct_commit_allowed, load_config, rev  # noqa: E402
from session_brief import (  # noqa: E402
    GIT_ENV, LOCAL_MAIN, ORIGIN_MAIN, TASK_TREE_REL, git, leftovers, origin_main_state,
)

BRANCH_TYPES = ("feature", "fix", "docs", "style", "refactor", "perf", "test", "build", "ci",
                "chore", "revert", "research", "data")
SLUG_RE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
NODE_RE = re.compile(r"^( *)- \[([ /x-])\] (.*?)\s*$")
# 노드처럼 보이나 규범의 형식이 아닌 줄(탭 들여쓰기, 다른 불릿, 다른 표시 문자).
LOOSE_NODE_RE = re.compile(r"^\s*[-*+]\s*\[.?\](?!\()")
ATTR_RE = re.compile(r"^( *)- (.*?)\s*$")
BRANCH_ATTR_RE = re.compile(r"^브랜치\s*:\s*`?([^\s`]+)")
MAX_LISTED = 20
# hooks/pre-commit이 형식 감사나 main 머지 검사에 걸린 머지를 막을 때 내는 문구.
AUDIT_BLOCK = "main 머지 커밋을 막는다"


class Stop(Exception):
    """이유와 다음 명령을 담아 멈춘다."""


def act(cwd: Path, *args: str, stdin: str = "") -> str:
    """git을 제한 시간 없이 돌려 stdout을 낸다. 훅의 알림은 그대로 흘리고, 실패하면 Stop."""
    try:
        proc = subprocess.run(
            ["git", "-c", "core.quotePath=false", *args], cwd=cwd, input=stdin.encode("utf-8"),
            capture_output=True, env=GIT_ENV,
        )
    except OSError as exc:
        raise Stop(f"git을 실행하지 못했다 - {exc}")
    out, err = (data.decode("utf-8", "replace") for data in (proc.stdout, proc.stderr))
    if proc.returncode != 0:
        detail = (err + out).strip()
        raise Stop(f"git {args[0]} 명령이 실패했다. 원인을 고친 뒤 같은 명령을 다시 실행한다.\n{detail}")
    sys.stderr.write(err)
    return out


def is_ancestor(cwd: Path, old: str, new: str) -> bool:
    return git(cwd, "merge-base", "--is-ancestor", old, new)[0] == 0


def has_origin(cwd: Path) -> bool:
    return git(cwd, "remote", "get-url", "origin")[0] == 0


# 작업 트리 -----------------------------------------------------------------

class Tree:
    """TASK_TREE의 줄과 작업 노드. 줄 끝의 CR은 줄에 남겨 원래 바이트를 지킨다."""

    def __init__(self, data: bytes):
        try:
            self.lines = data.decode("utf-8").split("\n")
        except UnicodeDecodeError:
            raise Stop(f"{TASK_TREE_REL}이 UTF-8이 아니다. 인코딩을 고친 뒤 다시 실행한다.")
        self.nodes = []  # (줄 번호, 들여쓰기, 상태, 제목)
        self.opaque = set()  # 코드 펜스 안의 줄 번호
        fenced = False
        for i, line in enumerate(self.lines):
            fence = line.lstrip().startswith(("```", "~~~"))
            if fenced:
                self.opaque.add(i)
            elif not fence and not line.lstrip().startswith(">"):
                match = NODE_RE.match(line)
                if match:
                    self.nodes.append((i, len(match[1]), match[2], match[3]))
                elif LOOSE_NODE_RE.match(line):
                    raise Stop(f"{TASK_TREE_REL}:{i + 1}의 노드 형식이 규범과 다르다. "
                               "`- [ ] 제목` 형식(공백 들여쓰기)으로 고친 뒤 다시 실행한다.")
            fenced ^= fence
        if fenced:
            raise Stop(f"{TASK_TREE_REL}의 코드 펜스가 닫히지 않았다. 닫은 뒤 다시 실행한다.")

    def data(self) -> bytes:
        return "\n".join(self.lines).encode("utf-8")

    def titled(self, title: str) -> list:
        return [n for n in self.nodes if nfc(n[3]) == nfc(title.strip())]

    def end(self, start: int, indent: int) -> int:
        """start 줄에서 시작한 항목의 하위 줄이 끝나는 다음 줄 번호. 뒤따르는 빈 줄은 뺀다."""
        last = start
        for i in range(start + 1, len(self.lines)):
            line = self.lines[i]
            if i in self.opaque:
                last = i
            elif line.strip():
                if len(line) - len(line.lstrip(" ")) <= indent:
                    break
                last = i
        return last + 1

    def children(self, node) -> list:
        return [n for n in self.nodes if node[0] < n[0] < self.end(node[0], node[1])]

    def branch_attr(self, node) -> "tuple[int, int, str] | None":
        """노드가 직접 가진 브랜치 속성의 (첫 줄, 끝 다음 줄, 브랜치 이름)."""
        for i in range(node[0] + 1, self.end(node[0], node[1])):
            match = ATTR_RE.match(self.lines[i])
            attr = BRANCH_ATTR_RE.match(match[2]) if match and i not in self.opaque else None
            if attr:
                indent = len(match[1])
                if [n for n in self.nodes if n[0] < i and n[1] < indent][-1] == node:
                    return i, self.end(i, indent), attr[1]
        return None

    def mark(self, node, state: str) -> None:
        i, indent = node[:2]
        self.lines[i] = f"{self.lines[i][:indent + 3]}{state}{self.lines[i][indent + 4:]}"

    def owner(self, branch: str):
        """브랜치 속성이 branch인 노드 하나. 없으면 None, 둘 이상이면 Stop."""
        found = [n for n in self.nodes if (self.branch_attr(n) or (0, 0, ""))[2] == branch]
        if len(found) > 1:
            raise Stop(f"{branch}를 브랜치 속성에 적은 노드가 {len(found)}개다. "
                       f"{TASK_TREE_REL}에서 하나만 남기고 커밋한 뒤 다시 실행한다.")
        return found[0] if found else None


def one_open(tree: Tree, title: str):
    found = tree.titled(title)
    if len(found) != 1:
        raise Stop(f'제목이 "{title}"인 노드가 {len(found)}개라 대상을 정하지 못했다. {TASK_TREE_REL}의 제목을 '
                   "그대로 적거나, 없는 노드면 --new를 붙여 다시 실행한다.")
    if found[0][2] in "x-":
        raise Stop(f'"{title}"은 이미 닫힌 노드다. 열린 노드의 제목으로 다시 실행한다.')
    return found[0]


def register(data: bytes, args, branch: str, where: str) -> bytes:
    """노드를 진행 중으로 바꾸고 브랜치 속성을 단 내용. 이미 이 브랜치로 등재됐으면 그대로 낸다."""
    tree = Tree(data)
    owner = tree.owner(branch)
    if owner:
        if nfc(owner[3]) != nfc(args.node.strip()) or owner[2] != "/":
            raise Stop(f'{branch}는 "{owner[3]}" 노드([{owner[2]}])에 이미 등재됐다. 그 노드로 이어 가거나 다른 <설명>으로 다시 실행한다.')
        return data
    if args.new:
        if tree.titled(args.node):
            raise Stop(f'"{args.node}" 노드가 이미 있다. --new를 빼고 다시 실행한다.')
        parent = one_open(tree, args.parent) if args.parent else None
        siblings = [n for n in (tree.children(parent) if parent else tree.nodes)]
        indent = siblings[0][1] if siblings else parent[1] + 2 if parent else 0
        if parent or siblings:
            last = parent or [n for n in siblings if n[1] == indent][-1]
            at = tree.end(last[0], last[1])
            lines = []
        else:
            at = next((i + 1 for i in reversed(range(len(tree.lines))) if tree.lines[i].strip()), 0)
            lines = [""]
        cr = "\r" if tree.lines[max(at - 1, 0)].endswith("\r") else ""
        lines.append(f"{' ' * indent}- [ ] {args.node.strip()}")
        tree.lines[at:at] = [line + cr for line in lines]
        tree = Tree(tree.data())
    node = one_open(tree, args.node)
    attr = tree.branch_attr(node)
    if attr:
        raise Stop(f'"{args.node}"은 {attr[2]}에서 진행 중이다. 그 브랜치에서 이어 가거나 다른 노드로 다시 실행한다.')
    level = node[1]
    for above in reversed([n for n in tree.nodes if n[0] < node[0]]):
        if above[1] < level:
            level = above[1]
            if above[2] in "x-":
                raise Stop(f'상위 노드 "{above[3]}"이 이미 닫혔다. {TASK_TREE_REL}을 바로잡은 뒤 다시 실행한다.')
            tree.mark(above, "/")
    tree.mark(node, "/")
    end = tree.end(node[0], node[1])
    children = tree.children(node)
    first = ATTR_RE.match(tree.lines[node[0] + 1]) if node[0] + 1 < end else None
    indent = len(first[1]) if first else node[1] + 2
    cr = "\r" if tree.lines[node[0]].endswith("\r") else ""
    tree.lines.insert(children[0][0] if children else end,
                      f"{' ' * indent}- 브랜치: {branch} (워크트리: {where}){cr}")
    return tree.data()


def commit_tree(worktree: Path, data: bytes, message: str) -> None:
    """작업 트리 문서를 커밋한다. 훅이 막으면 문서를 되돌려 같은 명령을 다시 실행할 수 있게 한다."""
    (worktree / TASK_TREE_REL).write_bytes(data)
    try:
        act(worktree, "add", "--", TASK_TREE_REL)
        act(worktree, "commit", "-q", "--allow-empty", "-m", message)
    except Stop:
        git(worktree, "checkout", "-q", "HEAD", "--", TASK_TREE_REL)
        raise


def tree_bytes(worktree: Path) -> bytes:
    path = worktree / TASK_TREE_REL
    if not path.is_file():
        raise Stop(f"{TASK_TREE_REL}이 없다. 작업 트리 문서를 main에 둔 뒤 다시 실행한다.")
    return path.read_bytes()


# 브랜치와 워크트리 ---------------------------------------------------------

def worktrees(cwd: Path) -> "list[tuple[Path, str]]":
    """(경로, 전체 브랜치 이름이나 빈 문자열) 목록. 첫 항목이 주 워크트리다."""
    result = []
    for block in act(cwd, "worktree", "list", "--porcelain").split("\n\n"):
        fields = dict(line.partition(" ")[::2] for line in block.splitlines())
        if "worktree" in fields:
            result.append((Path(fields["worktree"]), fields.get("branch", "")))
    return result


def main_root() -> Path:
    """main을 체크아웃한 주 워크트리."""
    first = worktrees(Path.cwd())[0][0]
    # 서브모듈의 첫 항목은 작업 폴더가 아니라 .git/modules/<이름>이라 최상위를 다시 묻는다.
    root = toplevel(first)
    if root is None:
        raise Stop("작업 파일이 있는 주 워크트리가 없다. 일반 클론에서 실행한다.")
    if git(root, "symbolic-ref", "-q", "HEAD")[1].strip() != LOCAL_MAIN:
        raise Stop(f'주 워크트리가 main이 아니다. 다음을 실행한다: git -C "{root.as_posix()}" switch main')
    return root


def worktree_of(main: Path, branch: str) -> "Path | None":
    for path, ref in worktrees(main):
        if ref == f"refs/heads/{branch}":
            if not path.is_dir():
                raise Stop(f"{branch}의 워크트리 폴더 {path.as_posix()}가 없다. 옮겼거나 지운 것이 맞으면 "
                           f'다음을 실행한다: git -C "{main.as_posix()}" worktree prune')
            return path
    return None


def new_branch_name(args) -> str:
    if not SLUG_RE.fullmatch(args.slug):
        raise Stop("브랜치 설명은 영문 소문자와 숫자의 케밥 케이스로 적는다. 예: event-queue")
    return f"{args.type}/{datetime.now(KST):%y%m%d}-{args.slug}"


def worktree_path(main: Path, branch: str) -> Path:
    folder = load_config(main)["worktree_dir"] or f"../{main.name}.worktrees"
    return Path(os.path.normpath(main / folder / branch.replace("/", "-")))


def open_worktree(main: Path, branch: str, start: str) -> Path:
    """브랜치의 워크트리를 찾거나 만든다. 브랜치가 없으면 start에서 만든다. 빈 서브모듈을 받는다."""
    path = worktree_of(main, branch)
    if path is None:
        path = worktree_path(main, branch)
        if rev(main, f"refs/heads/{branch}"):
            act(main, "worktree", "add", "-q", str(path), branch)
        else:
            act(main, "worktree", "add", "-q", "--no-track", "-b", branch, str(path), start)
    # 이미 받은 서브모듈은 그 안의 작업 위치를 옮기지 않도록 두고 빈 것만 받는다.
    empty = [sub for sub in submodule_paths(path) if not (path / sub / ".git").exists()]
    if empty:
        act(path, "submodule", "--quiet", "update", "--init", "--", *empty)
    return path


def unsaved(worktree: Path) -> "list[str]":
    """지우면 잃는 것: 미커밋과 미추적 파일, 서브모듈의 푸시하지 않은 커밋(스태시 포함)."""
    items = [entry for entry in act(
        worktree, "status", "--porcelain", "-z", "--untracked-files=all", "--ignore-submodules=none",
    ).split("\0") if entry]
    for sub in submodule_paths(worktree):
        inner = worktree / sub
        if (inner / ".git").exists():
            items += [f"{sub}: {item}" for item in unsaved(inner)]
            # 워크트리의 서브모듈은 전용 저장소라 워크트리와 함께 사라진다.
            # 원격이 준 태그의 커밋은 브랜치에 없을 수 있어 뺀다.
            count = len(act(inner, "rev-list", "--exclude=refs/tags/*", "--all", "HEAD",
                            "--not", "--remotes").split())
            if count:
                items.append(f"{sub}: 푸시하지 않은 커밋 {count}개")
    return items


def require_saved(worktree: Path) -> None:
    items = unsaved(worktree)
    if items:
        more = [f"... 외 {len(items) - MAX_LISTED}건"] if len(items) > MAX_LISTED else []
        raise Stop("커밋하거나 푸시하지 않은 것이 남아 있다. 처리한 뒤 다시 실행한다: "
                   f'git -C "{worktree.as_posix()}" status\n' + "\n".join(items[:MAX_LISTED] + more))


def require_outside(worktree: Path, main: Path) -> None:
    # 윈도우는 실행 중인 폴더를 지우지 못한다.
    if Path.cwd().resolve().is_relative_to(worktree.resolve()):
        raise Stop("지금 폴더가 지울 워크트리 안이다. 주 워크트리로 옮긴 뒤 같은 명령을 다시 실행한다: "
                   f'cd "{main.as_posix()}"')


# main 직접 커밋 -------------------------------------------------------------

def is_exempt(main: Path, commit: str, exceptions: "list[dict]") -> bool:
    _, author, message = commits(main, "-1", commit)[0]
    return direct_commit_allowed(
        exceptions, author, message, changes(main, "diff-tree", "--no-renames", f"{commit}^", commit))


def direct_run(main: Path, tip: str, stop: "str | None", exceptions: "list[dict]") -> "list[str]":
    """tip에서 첫 부모로 거슬러 이어진 직접 커밋(최신순). 머지, 예외, 첫 커밋, stop에서 끝난다."""
    run = []
    revs = [tip] + ([f"^{stop}"] if stop else [])
    for line in act(main, "rev-list", "--first-parent", "--parents", *revs).splitlines():
        ids = line.split()
        if len(ids) != 2 or is_exempt(main, ids[0], exceptions):
            break
        run.append(ids[0])
    return run


def direct_commits(main: Path, remote: str, exceptions: "list[dict]") -> "list[str]":
    """푸시하지 않은 main 이력 전체의 직접 커밋."""
    out = act(main, "rev-list", "--first-parent", "--no-merges", LOCAL_MAIN, f"^{remote}")
    return [c for c in out.split() if not is_exempt(main, c, exceptions)]


# 명령 ----------------------------------------------------------------------

def start(args) -> None:
    main = main_root()
    branch = new_branch_name(args)
    tip = rev(main, f"refs/heads/{branch}")
    if tip and is_ancestor(main, tip, LOCAL_MAIN) and \
            tip not in act(main, "rev-list", "--first-parent", LOCAL_MAIN).split():
        raise Stop(f"{branch}는 이미 머지된 브랜치다. 다음을 실행한다: unit_task.py cleanup {branch}")
    path = worktree_of(main, branch) or worktree_path(main, branch)
    try:
        where = Path(os.path.relpath(path, main)).as_posix()
    except ValueError:  # 윈도우에서 드라이브가 다르면 상대 경로가 없다.
        where = path.as_posix()
    # 노드를 정하지 못하면 브랜치와 워크트리를 만들기 전에 멈춘다.
    source = act(main, "show", f"{tip or LOCAL_MAIN}:{TASK_TREE_REL}").encode("utf-8")
    register(source, args, branch, where)
    path = open_worktree(main, branch, LOCAL_MAIN)
    data = tree_bytes(path)
    new = register(data, args, branch, where)
    if act(path, "rev-list", "--max-count=1", "HEAD", f"^{LOCAL_MAIN}"):
        if new != data:
            raise Stop(f"{branch}에 등재 없이 만든 커밋이 있다. 다른 <설명>으로 다시 실행한다.")
    else:
        # 커밋이 막혀 다시 실행한 워크트리의 손 변경을 덮거나 착수 커밋에 담지 않는다.
        if act(path, "status", "--porcelain", "-z", "--untracked-files=all"):
            raise Stop("등재하기 전인 워크트리에 미커밋 변경이 있다. 워크트리 밖으로 옮겨 비운 뒤 다시 실행한다: "
                       f'git -C "{path.as_posix()}" status')
        commit_tree(path, new, f"작업 착수: {args.node.strip()}")
    if has_origin(main):
        act(main, "push", "-q", "-u", "origin", branch)
    print(f"워크트리: {path.as_posix()}")


def marked_node(worktree: Path, branch: str) -> "tuple[int, str] | None":
    """이 브랜치에서 브랜치 속성을 지운 커밋이 다룬 노드의 (줄 번호, 제목). finish를 이어 갈 때 쓴다.

    그 커밋 뒤에 작업 트리가 바뀌었으면(이미 지운 것 포함) 자리를 알 수 없어 줄 번호가 -1이다.
    """
    log = act(worktree, "log", "--format=%H", f"{LOCAL_MAIN}..HEAD", "--", TASK_TREE_REL).split()
    for i, commit in enumerate(log):
        code, text = git(worktree, "show", f"{commit}^:{TASK_TREE_REL}")
        owner = Tree(text.encode("utf-8")).owner(branch) if code == 0 else None
        if owner:
            return -1 if i else owner[0], owner[3]
    return None


def finish(args) -> None:
    worktree = toplevel(Path.cwd())
    ref = git(Path.cwd(), "symbolic-ref", "-q", "HEAD")[1].strip()
    if worktree is None or not ref or ref == LOCAL_MAIN:
        raise Stop("작업 브랜치의 워크트리가 아니다. 그 워크트리로 옮긴 뒤 다시 실행한다: git worktree list")
    branch = ref[len("refs/heads/"):]
    if act(worktree, "status", "--porcelain", "-z", "--untracked-files=all"):
        raise Stop("미커밋 변경이 있다. 커밋한 뒤 다시 실행한다: git status")
    tree = Tree(tree_bytes(worktree))
    node = tree.owner(branch)
    target = (node[0], node[3]) if node else marked_node(worktree, branch)
    if target is None:
        raise Stop(f"{branch}를 브랜치 속성에 적은 노드가 없어 닫을 노드를 정하지 못했다. "
                   f"{TASK_TREE_REL}에 속성을 적고 커밋한 뒤 다시 실행한다. "
                   "노드 여럿을 닫거나, 이미 마크된 노드를 지우거나, 상태 상세만 고친 브랜치면 finish를 쓰지 않는다.")
    line, title = target
    if node:
        still_open = [n[3] for n in tree.children(node) if n[2] in " /"]
        if still_open and not args.pending:
            raise Stop(f'"{title}" 아래에 열린 노드가 있다. 닫거나 밖으로 옮겨 커밋한 뒤 다시 실행한다.\n'
                       + "\n".join(still_open))
        first, end, _ = tree.branch_attr(node)
        del tree.lines[first:end]
        if not args.pending:
            tree.mark(node, "x")
        commit_tree(worktree, tree.data(), f"작업 {'확인 대기' if args.pending else '완료'} 표시: {title}")
    tree = Tree(tree_bytes(worktree))
    # 제목이 같은 다른 완료 노드를 지우지 않도록 자리로 고른다. --pending 노드는 [/]라 걸리지 않는다.
    done = [n for n in tree.titled(title) if n[0] == line and n[2] == "x"]
    if done:
        del tree.lines[done[0][0]:tree.end(done[0][0], done[0][1])]
        commit_tree(worktree, tree.data(), f"작업 트리 정리: {title}")
        tree = Tree(tree.data())
    changed = act(worktree, "diff", "--name-only", "-z", f"{LOCAL_MAIN}...HEAD").count("\0")
    print(f"{branch}: 바뀐 파일 {changed}개")
    print(f"남은 노드: 대기 {sum(n[2] == ' ' for n in tree.nodes)}개")
    for _, _, state, name in tree.nodes:
        if state != " ":
            print(f"- [{state}] {name}")


def merge_message(main: Path, args) -> str:
    message = f"Merge {args.branch}: {args.summary.strip()}\n"
    if args.body_file:
        try:
            message += "\n" + Path(args.body_file).read_text(encoding="utf-8").strip() + "\n"
        except (OSError, UnicodeDecodeError) as exc:
            raise Stop(f"본문 파일을 읽지 못했다. UTF-8 파일의 경로로 다시 실행한다 - {exc}")
    try:
        trailer = parse_condition(main)[1]
    except ValueError:  # 의미 감사 행을 두지 않은 레포
        return message
    if trailer in act(main, "log", "-1", "--format=%B", f"refs/heads/{args.branch}").splitlines():
        message = act(main, "interpret-trailers", "--if-exists", "addIfDifferent", "--trailer", trailer, stdin=message)
    return message


def merge(args) -> None:
    main = main_root()
    ref = f"refs/heads/{args.branch}"
    again = "그 뒤 같은 명령을 다시 실행한다"
    at_main = f'git -C "{main.as_posix()}"'
    undo = (f"{at_main} merge --abort로 머지를 거두고 작업 브랜치에서 고쳐 커밋한다. {again}. "
            "거두면 손으로 푼 충돌 내용도 사라진다. 충돌을 풀었으면 거두기 전에 그 파일을 레포 밖에 복사해 두고, "
            "작업 브랜치에 main을 머지해 거기서 푼다.")
    if not args.summary.strip() or "\n" in args.summary:
        raise Stop("--summary는 비지 않은 한 줄로 적는다.")
    if ref == LOCAL_MAIN or not rev(main, ref):
        raise Stop(f"머지할 작업 브랜치 {args.branch}가 없다. 이름을 확인한다: git branch --no-merged main")
    # 머지한 뒤 정리에서 멈추지 않도록 정리의 조건을 먼저 본다.
    path = worktree_of(main, args.branch)
    if path:
        require_outside(path, main)
        require_saved(path)
    if rev(main, "MERGE_HEAD"):
        if act(main, "diff", "--name-only", "--diff-filter=U"):
            raise Stop(f"main에 끝나지 않은 머지가 있다. 충돌을 풀고 다음을 실행한다. {again}: {at_main} commit --no-edit")
        raise Stop(f"main에 끝나지 않은 머지가 있다. 형식 감사나 main 머지 검사에 걸렸던 것이면 {undo}\n"
                   f"충돌을 다 풀었거나 색인이 낡아 멈췄던 것이면 다음을 실행한다. {again}: {at_main} commit --no-edit")
    origin = has_origin(main)
    if origin:
        act(main, "fetch", "-q", "origin")
        remote, behind = origin_main_state(main)
        if behind is None:
            raise Stop("origin/main과 비교하지 못했다. 같은 명령을 다시 실행한다.")
        if behind:
            raise Stop(f"로컬 main이 origin/main보다 {behind}커밋 뒤다. 다음을 실행한다. {again}: {at_main} pull --no-rebase origin main")
        if remote and direct_commits(main, remote, load_config(main)["main_commit_exceptions"]):
            raise Stop(f"푸시하지 않은 main에 직접 커밋이 있다. 다음을 실행한다. {again}: unit_task.py fix-main <type> <설명>")
        theirs = rev(main, f"refs/remotes/origin/{args.branch}")
        if theirs and not is_ancestor(main, theirs, ref):
            raise Stop(f"origin의 {args.branch}에 로컬에 없는 커밋이 있다. 다음을 실행한다. {again}: "
                       f'git -C "{(path or main).as_posix()}" pull --no-rebase origin {args.branch}')
    if not is_ancestor(main, ref, LOCAL_MAIN):
        message = merge_message(main, args)
        GIT_ENV["UNIT_TASK_MERGING"] = args.branch  # 곧 지울 브랜치를 post-merge가 알리지 않게 한다
        try:
            act(main, "merge", "-q", "--no-ff", "--no-edit", "-m", message, ref)
        except Stop as exc:
            if AUDIT_BLOCK in str(exc):
                # git은 막힌 머지에 git commit으로 마치라고 덧붙이지만 그 커밋도 같은 감사에 막힌다.
                kept = [line for line in str(exc).splitlines()[1:] if "'git commit'" not in line]
                raise Stop("\n".join(["형식 감사나 main 머지 검사가 머지를 막았다.", *kept, undo]))
            raise Stop(f"{exc}\n머지를 마치려면 {at_main} commit --no-edit, 거두려면 {at_main} merge --abort를 실행한다. {again}.")
    if origin:
        act(main, "push", "-q", "origin", f"{LOCAL_MAIN}:{LOCAL_MAIN}")
    cleanup(args)


def is_link(path: Path) -> bool:
    """심볼릭 링크나 윈도우 정션인가. 3.12 전의 Python은 정션을 폴더로만 본다."""
    info = os.lstat(path)
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def empty_folders(folder: Path) -> "list[Path] | None":
    """폴더와 그 아래 폴더를 깊은 것부터 낸다. 파일이나 링크가 하나라도 있으면 None."""
    if is_link(folder) or not folder.is_dir():
        return None
    found = []
    for child in folder.iterdir():
        inner = empty_folders(child)
        if inner is None:
            return None
        found += inner
    return [*found, folder]


def orphan_folder(main: Path, branch: str) -> "Path | None":
    """git의 워크트리 목록에서는 빠졌는데 남은 이 브랜치의 워크트리 폴더."""
    if git(main, "check-ref-format", f"refs/heads/{branch}")[0] != 0:
        raise Stop(f"{branch}는 브랜치 이름이 될 수 없다. 이름을 확인한다: git branch -a")
    path = worktree_path(main, branch)
    if not os.path.lexists(path) or any(path.resolve() == p.resolve() for p, _ in worktrees(main)):
        return None
    return path


def remove_orphan(path: Path, main: Path) -> None:
    require_outside(path, main)
    try:
        folders = empty_folders(path)
        if folders is None:
            raise Stop(f"워크트리 목록에서 빠진 폴더에 파일이나 링크가 남아 있다. 필요 없는 것이면 직접 지운 뒤 같은 명령을 다시 실행한다: {path.as_posix()}")
        for folder in folders:
            folder.rmdir()
    except OSError as exc:
        raise Stop(f"남은 폴더를 지우지 못했다. 폴더를 연 프로그램을 닫고 같은 명령을 다시 실행한다: {path.as_posix()}\n{exc}")


def show_leftovers(args) -> None:
    root = toplevel(Path.cwd())
    found = leftovers(root) if root else None
    if found is None:
        raise Stop("남은 브랜치를 판정하지 못했다. main이나 origin/main이 있는 레포 안인지 확인한다: git branch -a")
    for item in found:
        print(item.kind, item.branch, item.worktree, sep="\t")


def cleanup(args) -> None:
    main = main_root()
    branch = args.branch
    ref = f"refs/heads/{branch}"
    if ref == LOCAL_MAIN:
        raise Stop("main은 지우지 않는다. 작업 브랜치 이름으로 다시 실행한다.")
    origin = has_origin(main)
    remote_tip = act(main, "ls-remote", "origin", ref).partition("\t")[0] if origin else ""
    tip = rev(main, ref)
    orphan = orphan_folder(main, branch)
    if not tip and not remote_tip and not orphan:
        raise Stop(f"{branch}가 로컬에도 origin에도 없다. 이름을 확인한다: git branch -a")
    pull = f'원격에서 머지했으면 main을 받고 다시 실행한다: git -C "{main.as_posix()}" pull --no-rebase origin main'
    for name, commit in ((branch, tip), (f"origin의 {branch}", remote_tip)):
        if commit and not is_ancestor(main, commit, LOCAL_MAIN):
            raise Stop(f"{name}에 main에 머지되지 않은 커밋이 있다. {pull}")
    if tip:
        if origin and act(main, "rev-list", "--max-count=1", tip, "--not", "--remotes=origin"):
            raise Stop(f'{branch}의 커밋이 origin에 없다. 다음을 실행한 뒤 다시 실행한다: git -C "{main.as_posix()}" push origin main')
        path = worktree_of(main, branch)
        if path:
            require_outside(path, main)
            require_saved(path)
            # 받은 서브모듈이 있으면 git이 강제 없이 지우지 않는다. 위에서 남은 것이 없음을 확인했다.
            force = ["--force"] if any((path / s / ".git").exists() for s in submodule_paths(path)) else []
            try:
                act(main, "worktree", "remove", *force, str(path))
            except Stop as exc:
                raise Stop(f"{exc}\n폴더를 연 프로그램을 닫고 다음을 실행한다: unit_task.py cleanup {branch}\n"
                           f"그 뒤에도 폴더가 남으면 직접 지운다: {path.as_posix()}")
    if orphan:
        remove_orphan(orphan, main)
    if tip:
        # -d는 main이 아니라 상류 브랜치와 비교한다. main에 머지됐음은 위에서 확인했다.
        act(main, "branch", "-q", "-D", branch)
    if remote_tip:
        # 확인한 커밋에서 원격 브랜치가 더 나아갔으면 지우지 않는다.
        act(main, "push", "-q", f"--force-with-lease={ref}:{remote_tip}", "origin", f":{ref}")


def fix_main(args) -> None:
    main = main_root()
    branch = new_branch_name(args)
    ref = f"refs/heads/{branch}"
    exceptions = load_config(main)["main_commit_exceptions"]
    if has_origin(main):
        act(main, "fetch", "-q", "origin")
    remote = rev(main, ORIGIN_MAIN)
    run = direct_run(main, LOCAL_MAIN, remote, exceptions)
    if remote and len(direct_commits(main, remote, exceptions)) > len(run):
        raise Stop("직접 커밋이 머지나 예외 커밋 앞에 섞여 있어 자동으로 옮기지 않는다. 이력을 보고 사용자와 정한다: "
                   f'git -C "{main.as_posix()}" log --first-parent --oneline origin/main..main')
    pushed = not run
    if pushed:
        run = direct_run(main, remote, None, exceptions) if remote else []
        if not run:
            return
        if not is_ancestor(main, LOCAL_MAIN, remote):
            raise Stop("이미 푸시한 직접 커밋 위에 푸시하지 않은 커밋이 있어 정정 머지를 넣을 수 없다. 이력을 보고 사용자와 정한다: "
                       f'git -C "{main.as_posix()}" log --first-parent --oneline -20 main')
    tip, base = run[0], rev(main, f"{run[-1]}^")
    if rev(main, ref) not in (None, tip):
        raise Stop(f"{branch}가 이미 다른 커밋을 가리킨다. 다른 <설명>으로 다시 실행한다.")
    if not pushed:
        path = open_worktree(main, branch, tip)
        target = remote if remote and is_ancestor(main, base, remote) else base
        # --keep은 커밋하지 않은 변경을 지키고, 겹치면 옮기지 않고 실패한다.
        act(main, "reset", "-q", "--keep", target)
        print(f"워크트리: {path.as_posix()}")
        return
    if not rev(main, ref):
        act(main, "branch", "--no-track", branch, tip)
    summary = args.summary or act(main, "log", "-1", "--format=%s", tip).strip()
    commit = act(main, "commit-tree", f"{tip}^{{tree}}", "-p", base, "-p", tip,
                 "-m", f"Merge {branch}: main 직접 커밋 정정 - {summary}").strip()
    at_main = f'git -C "{main.as_posix()}"'
    raise Stop(f"이미 푸시한 직접 커밋 {len(run)}개를 묶을 정정 머지 {commit[:12]}를 준비했다. 사용자가 머지를 결정하면 다음을 실행한다: "
               f"{at_main} merge --ff-only {commit} && {at_main} push origin main && unit_task.py cleanup {branch}\n"
               + act(main, "log", "--first-parent", "--format=%h %an %s", f"{base}..{tip}").strip())


def main(argv: "list[str] | None" = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace", newline="\n")
    parser = argparse.ArgumentParser(description="단위 작업의 기계적인 단계를 맡는다.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, func in (("start", start), ("fix-main", fix_main)):
        sub = commands.add_parser(name)
        sub.add_argument("type", choices=BRANCH_TYPES)
        sub.add_argument("slug", metavar="설명")
        sub.set_defaults(func=func)
        if func is start:
            sub.add_argument("--node", required=True)
            sub.add_argument("--new", action="store_true")
            sub.add_argument("--parent")
        else:
            sub.add_argument("--summary")
    sub = commands.add_parser("finish")
    sub.add_argument("--pending", action="store_true")
    sub.set_defaults(func=finish)
    for name, func in (("merge", merge), ("cleanup", cleanup)):
        sub = commands.add_parser(name)
        sub.add_argument("branch", metavar="브랜치")
        sub.set_defaults(func=func)
        if func is merge:
            sub.add_argument("--summary", required=True)
            sub.add_argument("--body-file")
    commands.add_parser("leftovers").set_defaults(func=show_leftovers)
    args = parser.parse_args(argv)
    if args.command == "start" and (not args.node.strip() or "\n" in args.node or args.parent and not args.new):
        parser.error("--node는 비지 않은 한 줄로 적고, --parent는 --new와 함께 쓴다.")
    try:
        args.func(args)
    except (Stop, RuntimeError, ValueError) as exc:  # 뒤의 둘은 git_checks의 git 조회와 설정 형식 오류
        print(f"unit_task {args.command}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
