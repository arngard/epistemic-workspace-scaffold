"""단위 작업 도구 시험 (시작, 마감, 머지, 정리, 직접 커밋 정정). 임시 폴더의 실제 git 레포에서 돌린다."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)

from check_semantic_audit import KST, RULE_REL  # noqa: E402

TREE = "worklog/TASK_TREE.md"
TREE_TEXT = """# 작업 트리

> 안내

```
- [/] 예시 노드
```

- [ ] 큰 작업
  - 설명: 배경
  - [ ] 한글 작업
    - 설명: 할 일
    - 이어지는 줄
  - [ ] 다음 작업
- [ ] 같은 제목
- [ ] 묶음
  - [ ] 같은 제목
"""


class Base(unittest.TestCase):
    remote = True

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True) if sys.version_info >= (3, 10) \
            else tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        home = self.tmp / "home"
        home.mkdir()
        # git이 훅에 넘긴 GIT_ 변수를 지워, 훅 안에서 시험을 돌려도 작업 폴더의 레포를 건드리지 않는다.
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(HOME=str(home), USERPROFILE=str(home), GIT_CONFIG_NOSYSTEM="1",
                        GIT_CONFIG_GLOBAL=str(home / ".gitconfig"))
        for key, value in (("user.name", "t"), ("user.email", "t@example.com"), ("core.autocrlf", "false"),
                           ("protocol.file.allow", "always"), ("init.defaultBranch", "main")):
            self.git(self.tmp, "config", "--global", key, value)
        self.root = self.tmp / "레포"
        self.git(self.tmp, "init", "-q", str(self.root))
        self.write(TREE, TREE_TEXT)
        self.write(RULE_REL, "| 이름 | 주기 |\n|---|---|\n| 의미 감사 | 47시간 `Semantic-Audit: clean` |\n")
        self.commit("첫 커밋")
        if self.remote:
            self.git(self.tmp, "init", "-q", "--bare", "origin.git")
            self.git(self.root, "remote", "add", "origin", str(self.tmp / "origin.git"))
            self.git(self.root, "push", "-q", "-u", "origin", "main")

    def git(self, cwd, *args):
        r = subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=cwd, env=self.env, capture_output=True,
                           encoding="utf-8", stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        return r.stdout.strip()

    def write(self, rel, text, root=None):
        path = (root or self.root) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def commit(self, message, root=None):
        self.git(root or self.root, "add", "-A")
        self.git(root or self.root, "commit", "-q", "-m", message)
        return self.git(root or self.root, "rev-parse", "HEAD")

    def run_tool(self, *args, cwd=None, code=0):
        r = subprocess.run([sys.executable, "-B", os.path.join(TOOLS, "unit_task.py"), *args],
                           cwd=cwd or self.root, env=self.env, capture_output=True, encoding="utf-8",
                           stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, code, r.stderr + r.stdout)
        self.assertNotIn("Traceback", r.stderr)
        self.err = r.stderr
        return r.stdout if code == 0 else r.stderr

    def branch(self, slug="work", kind="docs"):
        return f"{kind}/{datetime.now(KST):%y%m%d}-{slug}"

    def path(self, branch):
        return self.tmp / "레포.worktrees" / branch.replace("/", "-")

    def start(self, slug="work", node="한글 작업", *more):
        self.run_tool("start", "docs", slug, "--node", node, *more)
        return self.branch(slug), self.path(self.branch(slug))

    def finished(self, slug="work"):
        branch, path = self.start(slug)
        self.write("새 문서.md", "본문\n", path)
        self.commit("문서를 더한다", path)
        self.run_tool("finish", cwd=path)
        return branch, path

    def branches(self, cwd=None):
        return self.git(cwd or self.root, "branch", "--format=%(refname:short)").splitlines()

    def hook(self, name, text):
        path = self.root / ".git" / "hooks" / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(("#!/bin/sh\n" + text).encode("utf-8"))
        path.chmod(0o755)
        return path


class StartTest(Base):
    def test_start(self):
        out = self.run_tool("start", "docs", "work", "--node", "한글 작업")
        branch, path = self.branch(), self.path(self.branch())
        self.assertEqual(out, f"워크트리: {path.as_posix()}\n")
        expected = TREE_TEXT.replace("- [ ] 큰 작업", "- [/] 큰 작업").replace("- [ ] 한글 작업", "- [/] 한글 작업").replace(
            "    - 이어지는 줄\n",
            f"    - 이어지는 줄\n    - 브랜치: {branch} (워크트리: ../레포.worktrees/{branch.replace('/', '-')})\n")
        self.assertEqual((path / TREE).read_bytes().decode("utf-8"), expected)
        self.assertEqual(self.git(path, "diff", "--name-only", "main", "HEAD"), TREE)
        self.assertEqual(self.git(path, "rev-parse", "HEAD"), self.git(self.root, "rev-parse", f"origin/{branch}"))
        self.assertEqual(self.git(self.root, "status", "--porcelain"), "")
        head = self.git(path, "rev-parse", "HEAD")
        self.run_tool("start", "docs", "work", "--node", "한글 작업")  # 다시 실행해도 커밋을 더하지 않는다
        self.assertEqual(self.git(path, "rev-parse", "HEAD"), head)

    def test_undecided_node_changes_nothing(self):
        for node in ("같은 제목", "없는 노드", "예시 노드"):
            self.run_tool("start", "docs", "work", "--node", node, code=1)
        self.assertEqual(self.branches(), ["main"])
        self.assertFalse(self.path(self.branch()).exists())

    def test_bad_format_stops(self):
        self.write(TREE, TREE_TEXT + "\t- [ ] 탭 노드\n")
        self.commit("탭")
        self.assertIn("형식이 규범과 다르다", self.run_tool("start", "docs", "work", "--node", "한글 작업", code=1))
        self.assertEqual(self.branches(), ["main"])

    def test_bad_name(self):
        self.run_tool("start", "docs", "Bad_Name", "--node", "한글 작업", code=1)
        self.run_tool("start", "feat", "work", "--node", "한글 작업", code=2)

    def test_new_nodes(self):
        _, path = self.start("child", "새 자식", "--new", "--parent", "큰 작업")
        text = (path / TREE).read_text(encoding="utf-8")
        self.assertIn("  - [ ] 다음 작업\n  - [/] 새 자식\n    - 브랜치: ", text)
        self.assertIn("- [/] 큰 작업", text)
        _, path = self.start("root", "새 루트", "--new")
        text = (path / TREE).read_text(encoding="utf-8")
        self.assertIn("  - [ ] 같은 제목\n- [/] 새 루트\n  - 브랜치: ", text)
        self.run_tool("start", "docs", "dup", "--node", "다음 작업", "--new", code=1)

    def test_crlf_kept(self):
        self.write(TREE, TREE_TEXT.replace("\n", "\r\n"))
        self.commit("crlf")
        _, path = self.start()
        self.assertNotRegex((path / TREE).read_bytes(), rb"(?<!\r)\n")

    def test_node_of_other_branch(self):
        self.write(TREE, "- [/] 남의 작업\n  - 브랜치: docs/261201-other (워크트리: ../x)\n")
        self.commit("남의 작업")
        self.assertIn("docs/261201-other", self.run_tool("start", "docs", "work", "--node", "남의 작업", code=1))

    def test_resume_after_blocked_commit(self):
        hook = self.hook("pre-commit", "exit 1\n")
        self.run_tool("start", "docs", "work", "--node", "한글 작업", code=1)
        hook.unlink()
        _, path = self.start()
        self.assertEqual(self.git(path, "rev-list", "--count", "main..HEAD"), "1")

    def test_uncommitted_change_kept(self):
        hook = self.hook("commit-msg", "exit 1\n")
        self.run_tool("start", "docs", "work", "--node", "한글 작업", code=1)
        hook.unlink()
        path = self.path(self.branch())
        self.assertEqual(self.git(path, "status", "--porcelain"), "")
        edited = TREE_TEXT + "- [ ] 손으로 더한 노드\n"
        self.write(TREE, edited, path)
        self.assertIn("미커밋", self.run_tool("start", "docs", "work", "--node", "한글 작업", code=1))
        self.assertEqual((path / TREE).read_text(encoding="utf-8"), edited)
        self.git(path, "checkout", "-q", "--", TREE)
        self.write("stray.txt", "x", path)
        self.git(path, "add", "stray.txt")
        self.assertIn("미커밋", self.run_tool("start", "docs", "work", "--node", "한글 작업", code=1))
        self.assertEqual(self.git(path, "rev-list", "--count", "main..HEAD"), "0")

    def test_worktree_dir_setting(self):
        self.write("AGENTS/git-checks.json", json.dumps({"worktree_dir": "../wt"}))
        self.commit("설정")
        self.run_tool("start", "docs", "work", "--node", "한글 작업")
        self.assertTrue((self.tmp / "wt" / self.branch().replace("/", "-") / TREE).is_file())


class FinishTest(Base):
    def test_mark_then_delete(self):
        branch, path = self.start()
        self.write("새 문서.md", "본문\n", path)
        self.assertIn("미커밋", self.run_tool("finish", cwd=path, code=1))
        self.commit("문서를 더한다", path)
        out = self.run_tool("finish", cwd=path)
        self.assertIn("바뀐 파일 2개", out)
        self.assertIn("- [/] 큰 작업", out)
        marked = self.git(path, "show", f"HEAD~1:{TREE}")
        self.assertIn("- [x] 한글 작업", marked)
        self.assertNotIn("브랜치:", marked)
        self.assertEqual((path / TREE).read_text(encoding="utf-8"), TREE_TEXT.replace("- [ ] 큰 작업", "- [/] 큰 작업").replace(
            "  - [ ] 한글 작업\n    - 설명: 할 일\n    - 이어지는 줄\n", ""))
        self.assertEqual(self.run_tool("finish", cwd=path), out)
        self.assertEqual(self.git(path, "rev-list", "--count", "main..HEAD"), "4")

    def test_resume_between_commits(self):
        _, path = self.start()
        hook = self.hook("commit-msg", "grep -q 정리 \"$1\" && exit 1\nexit 0\n")
        self.run_tool("finish", cwd=path, code=1)
        self.assertIn("- [x] 한글 작업", (path / TREE).read_text(encoding="utf-8"))
        hook.unlink()
        self.run_tool("finish", cwd=path)
        self.assertNotIn("한글 작업", (path / TREE).read_text(encoding="utf-8"))

    def test_open_children_stop(self):
        _, path = self.start(node="큰 작업")
        before = (path / TREE).read_bytes()
        self.assertIn("다음 작업", self.run_tool("finish", cwd=path, code=1))
        self.assertEqual((path / TREE).read_bytes(), before)

    def test_pending(self):
        _, path = self.start(node="큰 작업")
        self.run_tool("finish", "--pending", cwd=path)
        self.run_tool("finish", "--pending", cwd=path)
        self.assertEqual((path / TREE).read_text(encoding="utf-8"), TREE_TEXT.replace("- [ ] 큰 작업", "- [/] 큰 작업"))
        self.assertEqual(self.git(path, "rev-list", "--count", "main..HEAD"), "2")

    def test_other_done_node_kept(self):
        """제목이 같은 다른 완료 노드는 어느 실행에서도 지우지 않는다."""
        other = "- [x] 한글 작업\n  - 설명: 다른 노드\n"
        for slug, args in (("pending", ["--pending"]), ("done", [])):
            with self.subTest(slug):
                _, path = self.start(slug)
                self.write(TREE, (path / TREE).read_text(encoding="utf-8") + other, path)
                self.commit("다른 완료 노드", path)
                self.run_tool("finish", *args, cwd=path)
                text = (path / TREE).read_text(encoding="utf-8")
                self.assertTrue(text.endswith(other))
                self.assertEqual("- [/] 한글 작업" in text, bool(args))
                self.assertEqual(text.count("한글 작업"), 2 if args else 1)
                self.run_tool("finish", cwd=path)
                self.assertEqual((path / TREE).read_text(encoding="utf-8"), text)

    def test_not_on_work_branch(self):
        self.run_tool("finish", code=1)


class MergeTest(Base):
    def test_merge_and_clean(self):
        branch, path = self.finished()
        self.git(path, "commit", "-q", "--allow-empty", "-m", "감사\n\nSemantic-Audit: clean")
        self.write("body.txt", "무엇을 왜 바꿨다.\n\nCo-Authored-By: a <a@example.com>\n", self.tmp)
        self.run_tool("merge", branch, "--summary", "문서를 더한다", "--body-file", str(self.tmp / "body.txt"))
        self.assertEqual(self.git(self.root, "log", "-1", "--format=%B"),
                         f"Merge {branch}: 문서를 더한다\n\n무엇을 왜 바꿨다.\n\n"
                         "Co-Authored-By: a <a@example.com>\nSemantic-Audit: clean")
        self.assertEqual(len(self.git(self.root, "log", "-1", "--format=%P").split()), 2)
        self.assertEqual(self.branches(), ["main"])
        self.assertFalse(path.exists())
        self.assertEqual(self.branches(self.tmp / "origin.git"), ["main"])
        self.assertEqual(self.git(self.root, "rev-parse", "main"), self.git(self.root, "rev-parse", "origin/main"))

    def test_whole_flow_with_shipped_hooks(self):
        rel = "AGENTS/epistemic-rules/tools"
        shutil.copytree(TOOLS, str(self.root / rel), ignore=shutil.ignore_patterns("__pycache__", "tests"))
        for name in ("AGENTS.md", "worklog/AGENTS.md", "worklog.md", TREE):
            self.write(name, "---\ndate created: 2026-01-01\ndate modified: 2026-01-01\ntags: [규칙]\n"
                       "description: 설명\n---\n\n" + (TREE_TEXT if name == TREE else "# 문서\n"))
        self.write(RULE_REL, "---\ndate created: 2026-01-01\ndate modified: 2026-01-01\n"
                   "tags: [epistemic-rules]\n---\n\n" + (self.root / RULE_REL).read_text(encoding="utf-8"))
        for name in ("CLAUDE.md", "worklog/CLAUDE.md"):
            self.write(name, "@AGENTS.md\n")
        for option in ([], ["--bundle-manifest"]):
            subprocess.run([sys.executable, "-B", str(self.root / rel / "build_index.py"), str(self.root), *option],
                           env=self.env, check=True, stdout=subprocess.PIPE)
        self.commit("도구")
        self.git(self.root, "push", "-q", "origin", "main")
        self.git(self.root, "branch", "남은-것", "HEAD")
        self.git(self.root, "config", "core.hooksPath", rel + "/hooks")
        branch, path = self.start()
        self.write("자료.txt", "본문\n", path)
        self.commit("자료를 더한다", path)
        self.run_tool("finish", cwd=path)
        self.run_tool("merge", branch, "--summary", "요약")
        self.assertIn("감사 완료", self.err)  # 훅이 실제로 돌았다
        self.assertNotIn("알림", self.err)
        self.assertEqual(self.branches(), ["main", "남은-것"])
        # 감사에 걸린 머지는 거두고 고치라고만 안내한다.
        branch, path = self.start("bad", "다음 작업")
        self.write("위반.md", "front matter가 없다\n", path)
        self.commit("위반", path)
        self.run_tool("finish", cwd=path)
        err = self.run_tool("merge", branch, "--summary", "요약", code=1)
        self.assertIn("merge --abort로 머지를 거두고", err)
        self.assertIn("손으로 푼 충돌 내용도 사라진다", err)
        self.assertNotIn("git commit", err)
        self.assertNotIn("commit --no-edit", err)
        self.assertIn("형식 감사나 main 머지 검사", self.run_tool("merge", branch, "--summary", "요약", code=1))
        self.git(self.root, "merge", "--abort")
        self.assertEqual(self.git(self.root, "status", "--porcelain"), "")

    def test_inside_worktree_stops_first(self):
        branch, path = self.finished()
        before = self.git(self.root, "rev-parse", "main")
        self.assertIn("cd ", self.run_tool("merge", branch, "--summary", "요약", cwd=path / "worklog", code=1))
        self.assertEqual(self.git(self.root, "rev-parse", "main"), before)

    def test_unsaved_stops_first(self):
        branch, path = self.finished()
        self.write("새 폴더/남은 것.md", "x", path)
        self.assertIn("새 폴더/남은 것.md", self.run_tool("merge", branch, "--summary", "요약", code=1))
        self.assertEqual(self.git(self.root, "log", "--merges", "--format=%H"), "")

    def test_behind_remote_stops(self):
        branch, _ = self.finished()
        self.git(self.tmp, "clone", "-q", "origin.git", "other")
        self.write("다른 것.md", "x", self.tmp / "other")
        self.commit("다른 곳의 커밋", self.tmp / "other")
        self.git(self.tmp / "other", "push", "-q", "origin", "main")
        self.assertIn("1커밋 뒤", self.run_tool("merge", branch, "--summary", "요약", code=1))

    def test_direct_commit_stops(self):
        branch, _ = self.finished()
        self.write("직접.md", "x")
        self.commit("직접")
        self.assertIn("fix-main", self.run_tool("merge", branch, "--summary", "요약", code=1))

    def test_resume_after_blocked_push(self):
        branch, path = self.finished()
        hook = self.hook("pre-push", "exit 1\n")
        self.run_tool("merge", branch, "--summary", "요약", code=1)
        self.assertTrue(path.exists())
        hook.unlink()
        self.run_tool("merge", branch, "--summary", "요약")
        self.assertEqual(self.git(self.root, "rev-list", "--count", "--merges", "main"), "1")
        self.assertEqual(self.branches(), ["main"])

    def test_resume_after_conflict(self):
        branch, path = self.start()
        self.write("충돌.md", "가\n", path)
        self.commit("가", path)
        self.run_tool("finish", cwd=path)
        other, other_path = self.start("other", "다음 작업")
        self.write("충돌.md", "나\n", other_path)
        self.commit("나", other_path)
        self.run_tool("merge", other, "--summary", "나")
        self.assertIn("충돌.md", self.run_tool("merge", branch, "--summary", "요약", code=1))
        self.assertIn("끝나지 않은 머지", self.run_tool("merge", branch, "--summary", "요약", code=1))
        self.write("충돌.md", "가나\n")
        self.write(TREE, "# 작업 트리\n")
        self.git(self.root, "add", "-A")
        self.git(self.root, "commit", "-q", "--no-edit")
        self.run_tool("merge", branch, "--summary", "요약")
        self.assertEqual(self.git(self.root, "log", "-1", "--format=%s"), f"Merge {branch}: 요약")
        self.assertEqual(self.branches(), ["main"])


class CleanupTest(Base):
    def test_unmerged_stops(self):
        branch, path = self.finished()
        self.assertIn("머지되지 않은", self.run_tool("cleanup", branch, code=1))
        self.assertTrue(path.exists())
        self.run_tool("cleanup", "docs/261201-none", code=1)
        self.run_tool("cleanup", "main", code=1)

    def test_remote_ahead_is_kept(self):
        branch, path = self.finished()
        self.git(path, "push", "-q")
        self.git(self.root, "merge", "-q", "--no-ff", "-m", "m", branch)
        self.git(self.root, "push", "-q", "origin", "main")
        self.git(self.tmp, "clone", "-q", "-b", branch, "origin.git", "other")
        self.git(self.tmp / "other", "commit", "-q", "--allow-empty", "-m", "다른 머신")
        self.git(self.tmp / "other", "push", "-q")
        self.run_tool("cleanup", branch, code=1)
        self.assertIn(branch, self.branches(self.tmp / "origin.git"))
        self.assertTrue(path.exists())

    def orphan(self):
        """머지됐고 워크트리는 git 목록에서 빠졌는데 빈 폴더만 남은 상태."""
        branch, path = self.finished()
        self.git(self.root, "merge", "-q", "--no-ff", "-m", "m", branch)
        self.git(self.root, "push", "-q", "origin", "main")
        self.git(self.root, "worktree", "remove", str(path))
        (path / "하위" / "빈").mkdir(parents=True)
        return branch, path

    def test_orphan_folder(self):
        branch, path = self.orphan()
        self.run_tool("cleanup", branch, cwd=path / "하위", code=1)
        kept = path / "하위" / "남음.txt"
        kept.write_bytes(b"x")
        self.assertIn("남아 있다", self.run_tool("cleanup", branch, code=1))
        self.assertTrue(kept.exists())
        self.assertIn(branch, self.branches())
        kept.unlink()
        self.run_tool("cleanup", branch)
        self.assertFalse(path.exists())
        self.assertEqual(self.branches(), ["main"])
        # 브랜치가 이미 없어도 빈 폴더를 지우고, 폴더도 없으면 잘못된 이름으로 본다.
        path.mkdir()
        self.run_tool("cleanup", branch)
        self.assertFalse(path.exists())
        self.run_tool("cleanup", branch, code=1)
        self.run_tool("cleanup", "..\\x", code=1)

    def test_orphan_with_link(self):
        branch, path = self.orphan()
        target = self.tmp / "밖"
        (target / "빈").mkdir(parents=True)
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(path / "링크"), str(target)], check=True, capture_output=True)
        else:
            os.symlink(target, path / "링크")
        self.run_tool("cleanup", branch, code=1)
        self.assertTrue((target / "빈").is_dir())

    @unittest.skipUnless(os.name == "nt", "쓰고 있는 폴더를 지우지 못하는 것은 윈도우뿐이다")
    def test_locked_folder_resumes(self):
        branch, path = self.finished()
        holder = subprocess.Popen([sys.executable, "-c", "input()"], cwd=path, stdin=subprocess.PIPE)
        try:
            self.assertIn("cleanup " + branch, self.run_tool("merge", branch, "--summary", "요약", code=1))
            self.run_tool("cleanup", branch, code=1)
            self.assertIn(branch, self.branches())
        finally:
            holder.communicate(b"\n")
        self.run_tool("cleanup", branch)
        self.assertFalse(path.exists())
        self.assertEqual(self.branches(), ["main"])

    def test_folder_used_by_other_branch(self):
        branch, path = self.finished()
        self.git(self.root, "merge", "-q", "--no-ff", "-m", "m", branch)
        self.git(self.root, "push", "-q", "origin", "main")
        self.git(path, "switch", "-q", "-c", "other")
        self.run_tool("cleanup", branch)
        self.assertTrue((path / TREE).is_file())
        self.assertEqual(self.branches(), ["main", "other"])

    def test_leftovers(self):
        self.assertEqual(self.run_tool("leftovers"), "")
        branch, path = self.finished()
        self.assertEqual(self.run_tool("leftovers", cwd=path), "")
        self.git(self.root, "merge", "-q", "--no-ff", "-m", "m", branch)
        self.assertEqual(self.run_tool("leftovers", cwd=path), "merged\t%s\t%s\n" % (branch, path.as_posix()))
        raw = subprocess.run([sys.executable, "-B", os.path.join(TOOLS, "unit_task.py"), "leftovers"],
                             cwd=self.root, env=self.env, capture_output=True).stdout
        self.assertNotIn(b"\r", raw)
        self.git(self.root, "switch", "-q", "--detach")
        self.assertIn(branch, self.run_tool("leftovers"))
        self.run_tool("leftovers", cwd=self.tmp, code=1)

    def test_submodule(self):
        self.git(self.tmp, "init", "-q", "src")
        self.write("a.txt", "a", self.tmp / "src")
        self.commit("a", self.tmp / "src")
        self.git(self.tmp, "clone", "-q", "--bare", "src", "sub.git")
        self.git(self.root, "submodule", "--quiet", "add", str(self.tmp / "sub.git"), "모듈")
        self.commit("서브모듈")
        self.git(self.root, "push", "-q", "origin", "main")
        branch, path = self.start()
        sub = path / "모듈"
        self.assertTrue((sub / "a.txt").is_file())
        # 작업 브랜치로 옮긴 서브모듈의 위치를 다시 실행이 되돌리지 않는다.
        self.git(sub, "switch", "-q", "-c", "topic")
        made = self.commit_empty(sub)
        self.start()
        self.assertEqual(self.git(sub, "rev-parse", "HEAD"), made)
        self.git(sub, "switch", "-q", "main")
        self.run_tool("finish", cwd=path)
        self.assertIn("모듈: 푸시하지 않은 커밋 1개", self.run_tool("merge", branch, "--summary", "요약", code=1))
        self.git(sub, "push", "-q", "origin", "topic")
        self.write("남음.txt", "x", sub)
        self.assertIn("남음.txt", self.run_tool("merge", branch, "--summary", "요약", code=1))
        (sub / "남음.txt").unlink()
        self.run_tool("merge", branch, "--summary", "요약")
        self.assertFalse(path.exists())

    def commit_empty(self, root):
        self.git(root, "commit", "-q", "--allow-empty", "-m", "빈 커밋")
        return self.git(root, "rev-parse", "HEAD")


class FixMainTest(Base):
    def test_nothing(self):
        self.assertEqual(self.run_tool("fix-main", "fix", "direct"), "")
        self.assertEqual(self.branches(), ["main"])

    def test_unpushed_moves(self):
        base = self.git(self.root, "rev-parse", "main")
        for name in ("하나.md", "둘.md"):
            self.write(name, "x")
            tip = self.commit(name)
        self.write(TREE, "미커밋 변경\n")
        self.run_tool("fix-main", "fix", "direct")
        self.assertEqual(self.git(self.root, "rev-parse", "main"), base)
        self.assertEqual((self.root / TREE).read_text(encoding="utf-8"), "미커밋 변경\n")
        branch = self.branch("direct", "fix")
        self.assertEqual(self.git(self.path(branch), "rev-parse", "HEAD"), tip)

    def test_registered_exception_stays(self):
        self.write("AGENTS/git-checks.json", json.dumps({"main_commit_exceptions": [
            {"author": "t", "message": "자료: .+", "paths": ["data"]}]}))
        self.git(self.root, "switch", "-q", "-c", "config")
        self.commit("설정")
        self.git(self.root, "switch", "-q", "main")
        self.git(self.root, "merge", "-q", "--no-ff", "-m", "설정 머지", "config")
        self.git(self.root, "branch", "-q", "-d", "config")
        self.git(self.root, "push", "-q", "origin", "main")
        self.write("data/a.txt", "x")
        allowed = self.commit("자료: a")
        self.assertEqual(self.run_tool("fix-main", "fix", "direct"), "")
        self.write("직접.md", "x")
        self.commit("직접")
        self.run_tool("fix-main", "fix", "direct")
        self.assertEqual(self.git(self.root, "rev-parse", "main"), allowed)
        self.write("직접.md", "x")
        self.commit("직접")
        self.write("data/b.txt", "x")
        mixed = self.commit("자료: b")
        self.assertIn("섞여", self.run_tool("fix-main", "fix", "mixed", code=1))
        self.assertEqual(self.git(self.root, "rev-parse", "main"), mixed)

    def test_pushed_prepares_and_waits(self):
        base = self.git(self.root, "rev-parse", "main")
        self.write("직접.md", "x")
        direct = self.commit("직접")
        self.git(self.root, "push", "-q", "origin", "main")
        err = self.run_tool("fix-main", "fix", "direct", "--summary", "직접 문서", code=1)
        self.assertEqual(self.git(self.root, "rev-parse", "main"), direct)
        commit = err.split("--ff-only ")[1].split()[0]
        branch = self.branch("direct", "fix")
        self.assertEqual(self.git(self.root, "log", "-1", "--format=%P%n%s", commit),
                         f"{base} {direct}\nMerge {branch}: main 직접 커밋 정정 - 직접 문서")
        self.git(self.root, "merge", "-q", "--ff-only", commit)
        self.git(self.root, "push", "-q", "origin", "main")
        self.run_tool("cleanup", branch)
        self.assertEqual(self.branches(), ["main"])


class NoRemoteTest(Base):
    remote = False

    def test_whole_flow(self):
        branch, path = self.finished()
        self.run_tool("merge", branch, "--summary", "요약")
        self.assertEqual(self.branches(), ["main"])
        self.assertFalse(path.exists())
        merged = self.git(self.root, "rev-parse", "main")
        self.write("직접.md", "x")
        self.commit("직접")
        self.run_tool("fix-main", "fix", "direct")
        self.assertEqual(self.git(self.root, "rev-parse", "main"), merged)


if __name__ == "__main__":
    unittest.main()
