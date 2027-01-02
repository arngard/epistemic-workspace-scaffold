"""git_checks.py와 git 훅 시험. 임시 레포에서 실제 git으로 훅을 돌린다."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

TOOLS = Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, str(TOOLS))

from check_semantic_audit import KST  # noqa: E402
from git_checks import load_config  # noqa: E402

HOOKS = ("commit-msg", "post-merge", "pre-commit", "pre-merge-commit", "pre-push",
         "prepare-commit-msg")
TOOLS_REL = "AGENTS/epistemic-rules/tools"
DOC = ("---\ndate created: 2026-01-01\ndate modified: 2026-01-01\n{extra}tags: [규칙]\n"
       "description: 문서 설명\n---\n\n# 문서\n\n본문\n")
FM = DOC.format(extra="")
CLOSED = DOC.format(extra="date closed: 2026-01-02\n")
TREE = FM + "\n- [ ] 첫 작업\n  - 설명: 하나\n- [/] 둘째 작업\n- [x] 끝난 작업\n"
SKILL = "---\nname: s\ndescription: 시험\n---\n\n본문\n"
IDENT = ("-c", "user.name=t", "-c", "user.email=t@example.com")


def clean_env(home: Path) -> "dict[str, str]":
    """머신의 git 설정과, 훅 안에서 시험을 돌릴 때 물려받는 GIT_ 변수를 뺀 환경."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(HOME=str(home), USERPROFILE=str(home), XDG_CONFIG_HOME=str(home),
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
               GIT_EDITOR="true")
    return env


class ConfigTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "AGENTS").mkdir()

    def load(self, data):
        text = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
        (self.root / "AGENTS/git-checks.json").write_text(text, encoding="utf-8")
        return load_config(self.root)

    def test_missing_file_defaults(self):
        self.assertEqual(load_config(self.root), {
            "main_commit_exceptions": [], "public": False, "worktree_dir": None})

    def test_full(self):
        item = {"author": "봇", "message": "자료: .+", "paths": ["evidence/reference/자료/"]}
        self.assertEqual(
            self.load({"main_commit_exceptions": [item], "public": True, "worktree_dir": "../w"}),
            {"main_commit_exceptions": [dict(item, paths=["evidence/reference/자료"])], "public": True,
             "worktree_dir": "../w"})

    def test_bad_formats(self):
        ok = {"author": "a", "message": "m", "paths": ["p"]}
        for data in ("{", [], {"publik": True}, {"public": "yes"}, {"worktree_dir": ""},
                     {"main_commit_exceptions": {}},
                     {"main_commit_exceptions": [{"author": "a", "message": "m"}]},
                     {"main_commit_exceptions": [dict(ok, author="")]},
                     {"main_commit_exceptions": [dict(ok, message="(")]},
                     {"main_commit_exceptions": [dict(ok, paths=[])]},
                     {"main_commit_exceptions": [dict(ok, paths=["/"])]},
                     {"main_commit_exceptions": [dict(ok, paths="p")]}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.load(data)


@unittest.skipIf(shutil.which("git") is None, "git 없음")
class RepoTest(unittest.TestCase):
    """origin을 둔 임시 레포. 훅을 거쳐 첫 커밋까지 만든 틀을 시험마다 복사한다."""

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        self = cls("setUp")
        self.use(Path(tmp.name).resolve() / "t")
        cls.template = self.tmp
        self.root.mkdir(parents=True)
        self.git("init", "-q")
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        self.git("config", "user.name", "t")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.autocrlf", "false")
        shutil.copytree(str(TOOLS), str(self.root / TOOLS_REL),
                        ignore=shutil.ignore_patterns("__pycache__", "tests"))
        for name in HOOKS:
            os.chmod(str(self.root / TOOLS_REL / "hooks" / name), 0o755)
        self.git("config", "core.hooksPath", TOOLS_REL + "/hooks")
        self.write("AGENTS.md", FM)
        self.write("CLAUDE.md", "@AGENTS.md\n")
        self.write("a.md", FM)
        self.write("worklog/AGENTS.md", FM)
        self.write("worklog/CLAUDE.md", "@AGENTS.md\n")
        self.write("worklog/TASK_TREE.md", TREE)
        self.write("worklog.md", FM)
        self.write("evidence/reference/AGENTS.md", FM + "\n`evidence/reference/자료/AGENTS/`\n")
        self.write("evidence/reference/CLAUDE.md", "@AGENTS.md\n")
        self.write("reference.md", FM)
        self.write("evidence/AGENTS.md", FM)
        self.write("evidence/CLAUDE.md", "@AGENTS.md\n")
        self.write("evidence/reference/원본.txt", "원본\n")
        self.write("evidence/reference/INDEX.yaml",
                   '"원본.txt":\n  description: 원본\n  status: 처리됨\n'
                   '"자료/":\n  description: 자료\n  status: 처리됨\n')
        self.write("evidence/reference/자료/본문.txt", "본문\n")
        self.write("evidence/reference/자료/AGENTS/진척.md", FM)
        self.write("2026-01-01 사안.md", CLOSED)
        self.write(".claude/skills/s/SKILL.md", SKILL)
        self.write(".agents/skills/s/SKILL.md", SKILL)
        # 복사한 도구만 있는 레포에 맞게 출고 목록을 다시 만든다. 그대로면 감사가 머지를 막는다.
        subprocess.run([sys.executable, "-B", str(self.root / TOOLS_REL / "build_index.py"),
                        str(self.root), "--bundle-manifest"], env=self.env, check=True,
                       stdout=subprocess.PIPE)
        self.commit("첫 커밋")
        self.git("init", "-q", "--bare", "../origin.git")
        self.git("symbolic-ref", "HEAD", "refs/heads/main", cwd=self.tmp / "origin.git")
        self.git("remote", "add", "origin", "../origin.git")
        self.git("push", "-q", "origin", "main")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.use(Path(tmp.name).resolve() / "t")
        shutil.copytree(str(self.template), str(self.tmp))

    def use(self, tmp):
        self.tmp, self.root = tmp, tmp / "레포"
        self.env = clean_env(tmp)
        self.err = ""

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def read(self, rel):
        return (self.root / rel).read_bytes().decode("utf-8")

    def run_git(self, *args, cwd=None, **env):
        r = subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=str(cwd or self.root),
                           env=dict(self.env, **env), stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.err = r.stderr.decode("utf-8", "replace")
        self.out = r.stdout.decode("utf-8", "replace")
        return r.returncode

    def git(self, *args, cwd=None, **env):
        self.assertEqual(self.run_git(*args, cwd=cwd, **env), 0, "git %s\n%s" % (args, self.err))
        return self.out

    def blocked(self, *args, text, cwd=None):
        self.assertNotEqual(self.run_git(*args, cwd=cwd), 0, "막히지 않음: git %s" % (args,))
        self.assertIn(text, self.err)
        self.assertIn("다음 명령: ", self.err)

    def commit(self, message="t", *args):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message, *args)

    def quiet(self):
        """마지막 명령에서 훅이 아무것도 내지 않았다."""
        self.assertEqual(self.err, "")

    def branch(self, name="work"):
        self.git("switch", "-q", "-c", name)

    def start_node(self):
        self.write("worklog/TASK_TREE.md", self.read("worklog/TASK_TREE.md").replace(
            "- [ ] 첫 작업", "- [/] 첫 작업"))

    def show(self, rel, commit="HEAD"):
        return self.git("show", "%s:%s" % (commit, rel))

    def config(self, **data):
        self.write("AGENTS/git-checks.json", json.dumps(data, ensure_ascii=False))

    def today(self):
        return "date modified: " + datetime.now(KST).date().isoformat()

    def clean(self):
        self.assertEqual(self.git("status", "--porcelain"), "")


class HookFileTest(unittest.TestCase):
    def test_modes(self):
        # 실행 비트가 없으면 macOS에서 훅이 조용히 돌지 않는다.
        repo = TOOLS.parents[2]
        if not (repo / ".git").exists():
            self.skipTest("git 작업 트리 밖")
        out = subprocess.run(["git", "ls-files", "-s", "--", TOOLS_REL + "/hooks"], cwd=str(repo),
                             stdout=subprocess.PIPE, check=True).stdout.decode("utf-8")
        modes = {line.rsplit("/", 1)[1]: line[:6] for line in out.splitlines()}
        self.assertEqual({n: modes.get(n) for n in HOOKS}, dict.fromkeys(HOOKS, "100755"))


MAIN_BLOCK = "main에는 머지 커밋만"


class MainCommitTest(RepoTest):
    def test_direct_commit_blocked(self):
        self.write("b.txt", "x\n")
        self.git("add", "-A")
        self.blocked("commit", "-m", "t", text=MAIN_BLOCK)
        self.assertIn("unit_task.py start", self.err)
        self.blocked("commit", "--no-verify", "-m", "t", text=MAIN_BLOCK)

    def test_cherry_pick_and_revert_blocked(self):
        self.branch()
        self.write("b.txt", "x\n")
        self.commit()
        self.git("switch", "-q", "main")
        self.blocked("cherry-pick", "work", text=MAIN_BLOCK)
        self.git("reset", "-q", "--hard")
        self.git("merge", "--no-ff", "--no-verify", "-m", "m", "work")
        self.blocked("revert", "--no-edit", "-m", "1", "HEAD", text=MAIN_BLOCK)

    def test_first_commit_and_its_amend(self):
        self.git("symbolic-ref", "HEAD", "refs/heads/fresh")
        self.git("branch", "-D", "main")
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        self.commit("첫 커밋")
        self.quiet()
        self.write("b.txt", "x\n")
        self.git("add", "-A")
        self.git("commit", "-q", "--amend", "--no-edit")
        self.git("commit", "-q", "--amend", "-m", "고친 첫 커밋")
        self.write("b.txt", "y\n")
        self.git("add", "-A")
        self.blocked("commit", "-m", "둘째", text=MAIN_BLOCK)

    def test_merge_and_its_amend(self):
        self.branch()
        self.start_node()
        self.commit("시작")
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "m", "work")
        self.assertNotIn("착수 등재", self.err)
        self.git("commit", "-q", "--amend", "--no-edit")
        self.git("commit", "-q", "--amend", "-m", "고친 메시지")
        self.git("push", "-q", "origin", "main")
        self.quiet()

    def test_conflict_merge(self):
        for name in ("work", "other"):
            self.git("switch", "-q", "-c", name, "main")
            self.start_node()
            self.write("a.md", FM + name + "\n")
            self.commit("시작")
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "m", "other")
        self.assertNotEqual(self.run_git("merge", "--no-ff", "-m", "m", "work"), 0)
        self.write("a.md", FM + "합친 내용\n")
        self.git("add", "a.md")
        self.git("commit", "-q", "-m", "충돌을 푼 머지")
        self.assertEqual(len(self.git("log", "-1", "--format=%P").split()), 2)
        # 머지 커밋은 날짜를 새로 찍지 않는다.
        self.assertEqual(self.show("a.md"), FM + "합친 내용\n")
        self.git("push", "-q", "origin", "main")

    def test_pointer_commit(self):
        self.branch()
        old, new = self.git("rev-list", "-n", "1", "HEAD").strip(), "1" * 40
        self.git("update-index", "--add", "--cacheinfo", "160000,%s,.sub" % old)
        self.git("commit", "-q", "-m", "서브모듈")
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "m", "work")
        self.git("update-index", "--cacheinfo", "160000,%s,.sub" % new)
        self.git("commit", "-q", "-m", "포인터를 올린다")
        self.quiet()
        self.git("push", "-q", "origin", "main")
        self.git("update-index", "--cacheinfo", "160000,%s,.sub" % old)
        self.write("b.txt", "x\n")
        self.git("add", "b.txt")
        self.blocked("commit", "-m", "포인터와 다른 변경", text=MAIN_BLOCK)

    def exception_repo(self):
        self.branch()
        self.start_node()
        self.config(main_commit_exceptions=[
            {"author": "배포 봇", "message": r"자료: \d+건", "paths": ["evidence/reference/자동/"]}])
        self.write("evidence/reference/자동/x.txt", "x\n")
        self.commit("예외 등록")
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "m", "work")

    def test_exception_commit_and_push(self):
        self.exception_repo()
        self.write("evidence/reference/자동/새 자료.txt", "x\n")
        self.commit("자료: 3건", "--author=배포 봇 <b@example.com>")
        self.git("commit", "-q", "--amend", "--no-edit")
        self.git("push", "-q", "origin", "main")
        self.quiet()

    def test_exception_needs_all_three(self):
        self.exception_repo()
        bot = "--author=배포 봇 <b@example.com>"
        self.write("evidence/reference/자동/y.txt", "x\n")
        self.git("add", "-A")
        self.blocked("commit", "-m", "자료: 3건", text=MAIN_BLOCK)
        self.blocked("commit", "-m", "자료: 3건 외", bot, text=MAIN_BLOCK)
        self.write("b.txt", "x\n")
        self.git("add", "-A")
        self.blocked("commit", "-m", "자료: 3건", bot, text=MAIN_BLOCK)

    def test_bad_config_blocks(self):
        self.write("AGENTS/git-checks.json", "{")
        self.git("add", "-A")
        self.blocked("commit", "-m", "t", text="JSON으로 읽을 수 없다")
        self.branch()
        self.git("commit", "-q", "-m", "작업 브랜치에서는 커밋해 고칠 수 있다")
        self.blocked("push", "origin", "work", text="JSON으로 읽을 수 없다")

    def test_worktree_commit(self):
        wt = self.tmp / "wt"
        self.git("worktree", "add", "-q", "-b", "work", str(wt), "main")
        (wt / "a.md").write_bytes((FM + "더함\n").encode("utf-8"))
        self.git("commit", "-q", "-a", "-m", "t", cwd=wt)
        self.quiet()
        self.assertIn(self.today(), self.show("a.md", "work"))
        self.git("switch", "-q", "-c", "park")
        self.git("switch", "-q", "main", cwd=wt)
        (wt / "b.txt").write_bytes(b"x\n")
        self.git("add", "-A", cwd=wt)
        self.blocked("commit", "-m", "t", text=MAIN_BLOCK, cwd=wt)

    def test_commit_inside_submodule(self):
        self.branch()
        self.git("-c", "protocol.file.allow=always", "submodule", "add", "-q", "../origin.git",
                 "sub")
        sub = self.root / "sub"
        self.git("config", "core.hooksPath", TOOLS_REL + "/hooks", cwd=sub)
        (sub / "a.md").write_bytes((FM + "더함\n").encode("utf-8"))
        self.blocked(*IDENT, "commit", "-am", "t", text=MAIN_BLOCK, cwd=sub)
        self.git("switch", "-q", "-c", "work", cwd=sub)
        self.git(*IDENT, "commit", "-q", "-am", "t", cwd=sub)
        self.assertIn(self.today(), self.git("show", "HEAD:a.md", cwd=sub))


class PushTest(RepoTest):
    def direct(self):
        """훅을 거치지 않은 main 직접 커밋."""
        self.write("b.txt", "x\n")
        self.git("add", "-A")
        self.git("-c", "core.hooksPath=none", "commit", "-q", "-m", "직접 커밋")

    def test_direct_commit_blocked_until_corrected(self):
        base = self.git("rev-parse", "HEAD").strip()
        self.direct()
        self.blocked("push", "origin", "main", text=" 직접 커밋\n")
        self.assertIn("unit_task.py fix-main", self.err)
        # 정정 머지는 직접 커밋이 둘째 부모 쪽에 있어 통과한다.
        self.git("branch", "work")
        self.git("reset", "-q", "--hard", base)
        self.git("merge", "-q", "--no-ff", "--no-verify", "-m", "m", "work")
        self.git("push", "-q", "origin", "main")

    def test_other_source_blocked(self):
        self.branch()
        self.write("b.txt", "x\n")
        self.commit()
        self.blocked("push", "origin", "work:main", text="머지를 거치지 않은")

    def test_force_and_delete_blocked(self):
        self.branch()
        self.write("b.txt", "x\n")
        self.commit()
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", "--no-verify", "-m", "m", "work")
        self.git("push", "-q", "origin", "main")
        self.git("reset", "-q", "--hard", "HEAD^")
        self.blocked("push", "--force", "origin", "main", text="강제 푸시")
        self.blocked("push", "origin", ":main", text="지우는 푸시")

    def test_unknown_remote_commit_blocked(self):
        other = self.tmp / "other"
        self.git("clone", "-q", "../origin.git", str(other))
        self.git(*IDENT, "commit", "-q", "--allow-empty", "-m", "다른 곳", cwd=other)
        self.git("push", "-q", "origin", "main", cwd=other)
        self.blocked("push", "--force", "origin", "main", text="이 클론에 없어")
        self.assertIn("git fetch", self.err)

    def test_new_branch_tag_and_delete_pass(self):
        self.branch()
        self.write("b.txt", "x\n")
        self.commit()
        self.git("push", "-q", "origin", "work")
        self.quiet()
        self.git("tag", "-a", "v1", "-m", "v1")
        self.git("tag", "v2")
        self.git("push", "-q", "origin", "v1", "v2")
        self.quiet()
        self.git("commit", "-q", "--amend", "-m", "고친 메시지")
        self.git("push", "-q", "--force", "origin", "work")
        self.git("push", "-q", "origin", ":work")
        self.quiet()

    def test_commit_already_on_other_remote_main_passes(self):
        self.git("init", "-q", "--bare", "../backup.git")
        self.git("remote", "add", "backup", "../backup.git")
        self.git("push", "-q", "backup", "main")
        other = self.tmp / "other"
        self.git("clone", "-q", "../origin.git", str(other))
        self.git(*IDENT, "commit", "-q", "--allow-empty", "-m", "PR squash (#3)", cwd=other)
        self.git("push", "-q", "origin", "main", cwd=other)
        self.git("pull", "-q", "--ff-only", "origin", "main")
        self.git("push", "-q", "backup", "main")
        self.quiet()
        self.direct()
        self.blocked("push", "backup", "main", text="머지를 거치지 않은")
        self.assertNotIn("squash", self.err)

    def test_first_push_to_new_remote(self):
        self.direct()
        self.git("init", "-q", "--bare", "../새 원격.git")
        self.git("push", "-q", "../새 원격.git", "main")


class DenylistTest(RepoTest):
    def setUp(self):
        super().setUp()
        self.list = self.tmp / "목록.txt"
        self.list.write_text("\ufeff비밀Project\n\n# 설명\n", encoding="utf-8")
        self.git("config", "epistemic.denylist", self.list.as_posix())
        self.branch()

    def push_blocked(self, text, ref="work"):
        self.blocked("push", "origin", ref, text=text)
        hook_lines = [s for s in self.err.splitlines() if not s.startswith("error: ")]
        self.assertNotIn("비밀project", "\n".join(hook_lines).casefold())

    def test_added_line(self):
        self.write("b.txt", "하나\n둘 비밀PROJECT 셋\n")
        self.commit()
        self.push_blocked("b.txt:2")
        # 다음 커밋이 지워도 앞 커밋이 공개된다.
        self.write("b.txt", "하나\n")
        self.commit()
        self.push_blocked("b.txt:2")

    def test_message(self):
        self.write("b.txt", "x\n")
        self.commit("비밀project를 고친다")
        self.push_blocked("커밋 메시지")

    def test_path(self):
        self.write("비밀Project/b.txt", "비밀Project\n")
        self.commit()
        self.push_blocked("파일 경로")
        self.assertIn("(이름이 걸린 파일):1", self.err)

    def test_branch_and_tag_name(self):
        self.push_blocked("이름에", "work:refs/heads/x-비밀project")
        self.push_blocked("이름에", "work:refs/tags/비밀project")

    def test_tag_message(self):
        self.git("tag", "-a", "v1", "-m", "비밀project 배포")
        self.push_blocked("refs/tags/v1", "v1")
        self.git("tag", "-f", "-a", "v1", "-m", "배포")
        self.git("push", "-q", "origin", "v1")

    def test_merge_resolution(self):
        self.write("a.md", FM + "작업\n")
        self.commit()
        self.git("switch", "-q", "-c", "other", "main")
        self.write("a.md", FM + "다른 작업\n")
        self.commit()
        self.assertNotEqual(self.run_git("merge", "work"), 0)
        self.write("a.md", FM + "비밀Project\n")
        self.commit()
        line = (FM + "비밀Project\n").count("\n")
        self.push_blocked("a.md:%d\n" % line, "other")

    def test_clean_and_published_pass(self):
        self.write("비밀Project.txt", "비밀Project\n")
        self.commit()
        self.git("push", "-q", "--no-verify", "origin", "work")
        # 이미 공개된 커밋, 지운 줄, 지운 파일은 걸리지 않는다.
        self.write("비밀Project.txt", "-- 고침\n")
        self.commit()
        self.git("push", "-q", "origin", "work")
        self.quiet()
        self.git("switch", "-q", "-c", "next")
        (self.root / "비밀Project.txt").unlink()
        self.commit()
        self.git("push", "-q", "origin", "next", "next:refs/tags/v1")
        self.quiet()

    def test_missing_list_blocks(self):
        self.list.unlink()
        self.push_blocked("목록이 없다")

    def test_public_without_list_notices(self):
        self.git("config", "--unset", "epistemic.denylist")
        self.config(public=True)
        self.commit()
        # 전역 설정은 읽지 않는다.
        (self.tmp / "gc").write_text("[epistemic]\n\tdenylist = none\n", encoding="utf-8")
        self.git("push", "-q", "origin", "work", GIT_CONFIG_GLOBAL=str(self.tmp / "gc"))
        self.assertIn("공개 레포인데", self.err)


class ReferenceTest(RepoTest):
    BLOCK = "evidence/reference/ 원본은"

    def setUp(self):
        super().setUp()
        self.branch()

    def test_modify_delete_move_blocked(self):
        for change in (lambda: self.write("evidence/reference/원본.txt", "고침\n"),
                       lambda: (self.root / "evidence/reference/자료/본문.txt").unlink(),
                       lambda: self.git("mv", "evidence/reference/원본.txt", "evidence/reference/자료/원본.txt")):
            change()
            self.git("add", "-A")
            self.blocked("commit", "-m", "t", text=self.BLOCK)
            self.git("reset", "-q", "--hard")

    def test_trailer_passes(self):
        self.write("evidence/reference/원본.txt", "고침\n")
        self.git("add", "-A")
        self.blocked("commit", "-m", "t\n\nReference-Change:", text=self.BLOCK)
        self.git("commit", "-q", "-m", "t\n\nReference-Change: 사용자가 정한 변경")

    def test_operating_files_and_new_material_pass(self):
        self.write("evidence/reference/새 자료.txt", "x\n")
        self.write("evidence/reference/자료/AGENTS.md", "들여온 사본\n")
        self.write("evidence/reference/INDEX.yaml", self.read("evidence/reference/INDEX.yaml")
                   + '"새 자료.txt":\n  description: 새 자료\n  status: 처리 대기\n')
        self.write("evidence/reference/AGENTS.md", self.read("evidence/reference/AGENTS.md") + "더함\n")
        self.write("evidence/reference/자료/AGENTS/진척.md", FM + "진척\n")
        self.commit()
        self.quiet()
        self.assertIn("새 자료.txt", self.show("evidence/reference/INDEX.md"))
        # 들여온 자료 안의 AGENTS.md는 원본이다.
        self.write("evidence/reference/자료/AGENTS.md", "고침\n")
        self.git("add", "-A")
        self.blocked("commit", "-m", "t", text="evidence/reference/자료/AGENTS.md")

    def test_merge_checks_only_its_own_change(self):
        self.write("evidence/reference/원본.txt", "고침\n")
        self.commit("t\n\nReference-Change: 정한 변경")
        self.git("switch", "-q", "-c", "other", "main")
        self.write("b.txt", "x\n")
        self.commit()
        self.git("merge", "-q", "--no-ff", "--no-verify", "--no-commit", "work")
        self.write("evidence/reference/원본.txt", "머지에서 또 고침\n")
        self.git("add", "-A")
        self.blocked("commit", "-m", "m", text=self.BLOCK)
        self.write("evidence/reference/원본.txt", "고침\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "m")


class FixTest(RepoTest):
    def setUp(self):
        super().setUp()
        self.branch()

    def test_date_raised_and_index_last(self):
        text = FM.replace("문서 설명", "새 설명").replace("\n", "\r\n")
        self.write("a.md", text)
        self.commit()
        self.quiet()
        self.assertEqual(self.read("a.md"), text.replace("date modified: 2026-01-01", self.today()))
        self.assertIn("새 설명", self.show("INDEX.md"))
        self.clean()

    def test_commit_all_flag(self):
        self.write("a.md", FM + "더함\n")
        self.git("commit", "-q", "-a", "-m", "t")
        self.assertIn(self.today(), self.show("a.md"))
        self.clean()

    def test_commit_with_path(self):
        # 본 색인에 옛 판이 남아 다음 커밋이 날짜를 되돌리므로 고치지 않고 알린다.
        self.write("a.md", FM + "더함\n")
        self.git("commit", "-q", "-m", "t", "--", "a.md")
        self.assertIn("date modified를 올리지 않았다", self.err)
        self.assertEqual(self.show("a.md"), FM + "더함\n")
        self.clean()

    def test_partial_staging(self):
        self.write("a.md", FM + "더함\n")
        self.git("add", "a.md")
        self.write("a.md", FM + "더함\n아직\n")
        self.git("commit", "-q", "-m", "t")
        self.assertIn("date modified를 올리지 않았다", self.err)
        self.assertEqual(self.show("a.md"), FM + "더함\n")
        self.assertEqual(self.read("a.md"), FM + "더함\n아직\n")

    def test_kept_dates(self):
        rule = "AGENTS/epistemic-rules/new.md"
        same = {
            "a.md": FM.replace("[규칙]", "[규약, 규칙]"),
            "worklog.md": FM.replace("modified: 2026-01-01", "modified: 2026-01-05"),
            "2026-01-01 사안.md": CLOSED + "링크\n",
            "evidence/reference/AGENTS.md": self.read("evidence/reference/AGENTS.md") + "더함\n",
            rule: FM,
        }
        for rel, text in same.items():
            self.write(rel, text)
        self.git("mv", "reference.md", "옮긴 문서.md")
        self.commit()
        for rel, text in same.items():
            self.assertEqual(self.show(rel), text, rel)
        self.assertEqual(self.show("옮긴 문서.md"), FM)
        self.write(rule, FM + "더함\n")
        self.commit()
        self.assertEqual(self.show(rule), FM + "더함\n")

    def test_shipped_worklog_dates(self):
        tree, status = "worklog/TASK_TREE.md", "worklog/STATUS.md"
        self.write(status, FM + "| 링크 점검 | (아직 없음) |\n")
        self.write(tree, FM + "출고본\n")
        self.commit()
        self.assertEqual(self.show(tree), FM + "출고본\n")
        self.write(status, FM + "| 링크 점검 | 2026-01-02 03:04:05 |\n")
        self.write(tree, FM + "작업\n")
        self.commit()
        for rel in (tree, status):
            self.assertNotIn("modified: 2026-01-01", self.show(rel), rel)

    def test_amend_and_rebase(self):
        self.write("a.md", FM + "작업\n")
        self.commit()
        self.git("commit", "-q", "--amend", "-m", "고친 메시지")
        self.quiet()
        self.git("switch", "-q", "-c", "other", "main")
        self.write("a.md", FM + "다른 작업\n")
        self.commit()
        self.assertNotEqual(self.run_git("rebase", "work"), 0)
        self.write("a.md", self.show("a.md", "work") + "다른 작업\n")
        self.git("add", "a.md")
        self.git("rebase", "--continue")
        self.assertEqual(self.git("rev-list", "--count", "main..other").strip(), "2")

    def test_skill_mirror(self):
        source, copy = ".claude/skills/%s/SKILL.md", ".agents/skills/%s/SKILL.md"
        self.write(source % "s", SKILL + "고침\n")
        self.write(source % "n", SKILL)
        self.commit()
        self.quiet()
        self.assertEqual(self.show(copy % "s"), SKILL + "고침\n")
        self.assertEqual(self.show(copy % "n"), SKILL)
        (self.root / (source % "n")).unlink()
        self.commit()
        self.assertFalse((self.root / (copy % "n")).exists())
        self.clean()

    def test_skill_copy_edit_kept(self):
        copy = ".agents/skills/s/SKILL.md"
        self.write(copy, SKILL + "사본에만 있는 편집\n")
        self.commit()
        self.assertIn("스킬 사본을 맞추지 않았다", self.err)
        self.assertEqual(self.read(copy), SKILL + "사본에만 있는 편집\n")

    def test_blocked_commit_can_be_repeated(self):
        self.write("a.md", FM + "더함\n")
        self.write("evidence/reference/원본.txt", "고침\n")
        self.blocked("commit", "-am", "t", text="evidence/reference/ 원본은")
        self.git("checkout", "-q", "--", "evidence/reference")
        self.git("commit", "-q", "-am", "t")
        self.assertIn(self.today(), self.show("a.md"))
        self.clean()


class NoticeTest(RepoTest):
    START = "알림 - 머지하는 브랜치의 첫 커밋"

    def test_frozen_document(self):
        self.branch()
        self.write("2026-01-01 사안.md", CLOSED + "더함\n")
        self.commit()
        self.assertIn("동결 문서", self.err)
        self.assertIn("2026-01-01 사안.md", self.err)

    def test_frozen_document_deleted(self):
        self.branch()
        (self.root / "2026-01-01 사안.md").unlink()
        self.commit()
        self.assertIn("동결 문서(date closed)를 바꾸거나 지웠다", self.err)
        self.assertIn("2026-01-01 사안.md", self.err)

    def test_lost_nodes(self):
        self.branch()
        # 상태를 바꾸고 자리를 옮기고 끝난 노드를 지운 것은 걸리지 않는다.
        self.write("worklog/TASK_TREE.md",
                   FM + "\n- [x] 둘째 작업\n- [/] 첫 작업\n  - 설명: 하나\n")
        self.commit()
        self.quiet()
        self.write("worklog/TASK_TREE.md", FM + "\n본문\n")
        self.commit()
        self.assertIn("완료 마크 없이 지운", self.err)
        self.assertIn("첫 작업", self.err)
        self.assertNotIn("둘째 작업", self.err)

    def test_start_commit_missing_conflict_merge(self):
        self.branch()
        self.write("a.md", FM + "작업\n")
        self.commit()
        self.git("switch", "-q", "-c", "other", "main")
        self.start_node()
        self.write("a.md", FM + "다른 작업\n")
        self.commit()
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "m", "other")
        self.assertNotIn(self.START, self.err)
        self.assertNotEqual(self.run_git("merge", "--no-ff", "-m", "m", "work"), 0)
        self.write("a.md", FM + "합침\n")
        self.git("add", "a.md")
        self.git("commit", "-q", "--no-edit")
        self.assertIn("pre-commit: " + self.START, self.err)

    def test_start_commit_missing_auto_merge(self):
        self.branch()
        self.write("b.txt", "x\n")
        self.commit()
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "m", "work")
        self.assertIn("pre-merge-commit: " + self.START, self.err)
        # 원격 main을 받는 머지는 보지 않는다.
        self.git("push", "-q", "origin", "main")
        self.git("reset", "-q", "--hard", "HEAD^")
        self.git("merge", "-q", "--no-ff", "-m", "m", "origin/main")
        self.assertNotIn(self.START, self.err)

    def test_leftover_branches(self):
        self.git("branch", "새-작업")
        wt = self.tmp / "wt"
        self.git("worktree", "add", "-q", "-b", "work", str(wt), "main")
        (wt / "b.txt").write_bytes(b"x\n")
        self.git("add", "-A", cwd=wt)
        self.git("commit", "-q", "-m", "t", cwd=wt)
        self.git("merge", "-q", "--no-ff", "-m", "m", "work")
        self.assertIn("이미 머지된 브랜치", self.err)
        self.assertIn("work (워크트리 ", self.err)
        self.assertNotIn("새-작업", self.err)

    def test_check_errors(self):
        self.branch()
        checks = self.root / TOOLS_REL / "git_checks.py"
        text = checks.read_bytes().decode("utf-8")
        for line, passes, message in (
                ("    docs = changed_docs(root)\n", True, "알림 점검 notice_docs 실패, 통과시킨다"),
                ("    progress = registered_progress_dirs(root)\n", False, "오류로 끝나 막는다")):
            self.assertIn(line, text)
            checks.write_bytes(text.replace(line, "    raise KeyError('x')\n").encode("utf-8"))
            self.assertEqual(self.run_git("commit", "--allow-empty", "-m", "t") == 0, passes)
            self.assertIn(message, self.err)


if __name__ == "__main__":
    unittest.main()
