"""에이전트 훅 시험 (응답 종료의 알림 조건과 재알림 억제, 커밋 전 확인의 명령 판정과 한 번만 묻기)."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "agent_hook.py"
sys.path.insert(0, str(HOOK.parent))


class HookTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.env = dict(os.environ, HOME=str(self.base), USERPROFILE=str(self.base), GIT_CONFIG_NOSYSTEM="1",
                        GIT_CONFIG_GLOBAL=str(self.base / ".gitconfig"))
        self.root = self.base / "레포"
        self.root.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.git("commit", "-q", "--allow-empty", "-m", "init")
        self.git("checkout", "-q", "-b", "docs/x")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, env=self.env, check=True, capture_output=True)

    def add_remote(self):
        subprocess.run(["git", "init", "-q", "--bare", str(self.base / "origin.git")], env=self.env, check=True)
        self.git("remote", "add", "origin", str(self.base / "origin.git"))
        self.git("push", "-q", "-u", "origin", "main", "docs/x")

    def run_hook(self, data=None, args=("stop",), **event):
        if data is None:
            data = json.dumps({"cwd": str(self.root), **event}).encode("utf-8")
        proc = subprocess.run([sys.executable, "-B", str(HOOK), *args], input=data, env=self.env,
                              cwd=self.base, capture_output=True)
        self.assertEqual(proc.returncode, 0)
        return proc.stdout.decode("ascii"), proc.stderr


class StopTest(HookTest):
    def notice(self, **event):
        out, err = self.run_hook(**event)
        self.assertEqual(err, b"")
        if not out:
            return None
        body = json.loads(out)["hookSpecificOutput"]
        self.assertEqual(body["hookEventName"], "Stop")
        return body["additionalContext"]

    def test_uncommitted_reported_once_per_state(self):
        self.assertIsNone(self.notice())
        (self.root / "새 문서.md").write_text("가", encoding="utf-8")
        self.assertIn("커밋하지 않은 파일 1개", self.notice())
        self.assertIsNone(self.notice())
        (self.root / "둘째.md").write_text("나", encoding="utf-8")
        self.assertIn("커밋하지 않은 파일 2개", self.notice())

    def test_unpushed_counted_only_with_remote(self):
        self.git("commit", "-q", "--allow-empty", "-m", "a")
        self.assertIsNone(self.notice())
        self.add_remote()
        self.assertIsNone(self.notice())
        self.git("commit", "-q", "--allow-empty", "-m", "b")
        self.assertIn("원격에 없는 커밋 1개", self.notice())
        self.git("push", "-q")
        self.assertIsNone(self.notice())

    def test_branch_never_pushed_is_reported(self):
        self.add_remote()
        self.git("checkout", "-q", "-b", "docs/new")
        self.git("commit", "-q", "--allow-empty", "-m", "c")
        self.assertIn("`git push -u origin docs/new`", self.notice())

    def test_each_worktree_keeps_its_own_mark(self):
        tree = self.base / "wt"
        self.git("worktree", "add", "-q", "-b", "docs/y", str(tree))
        for folder in (self.root, tree):
            (folder / "a.md").write_text("가", encoding="utf-8")
            self.assertIsNotNone(self.notice(cwd=str(folder)))
        self.assertIsNone(self.notice())
        sub = tree / "sub"
        sub.mkdir()
        self.assertIsNone(self.notice(cwd=str(sub)))

    def test_silent_cases(self):
        (self.root / "a.md").write_text("가", encoding="utf-8")
        self.assertIsNone(self.notice(agent_id="a1"))
        self.assertIsNone(self.notice(stop_hook_active=True))
        self.assertIsNone(self.notice(cwd=str(self.base)))
        self.assertIsNone(self.notice(cwd=str(self.base / "없는 폴더")))
        for data in (b"", b"{", b"[]", b"{}", b"\xff"):
            self.assertEqual(self.run_hook(data), ("", b""))
        self.git("checkout", "-q", "--detach")
        self.assertIsNone(self.notice())
        self.git("checkout", "-q", "main")
        self.assertIsNone(self.notice())

    def test_usage_error_still_exits_zero(self):
        out, err = self.run_hook(b"", args=())
        self.assertEqual(out, "")
        self.assertIn(b"agent_hook.py stop", err)

    def test_shipped_stop_command(self):
        """출고 .claude/settings.json의 Stop 명령: 입력이 스크립트까지 닿고, 스크립트나 Python이 없으면 조용하다."""
        bash = shutil.which("bash")
        if not bash or bash.lower().endswith("system32\\bash.exe"):
            self.skipTest("Git Bash가 필요하다")
        settings = json.loads((HOOK.parents[3] / ".claude/settings.json").read_text(encoding="utf-8"))
        command = settings["hooks"]["Stop"][0]["hooks"][0]["command"]
        tools = {os.path.dirname(shutil.which(n)) for n in ("bash", "git")}
        (self.root / "a.md").write_text("가", encoding="utf-8")

        def run(*path):
            env = dict(self.env, CLAUDE_PROJECT_DIR=str(self.root), PATH=os.pathsep.join([*path, *sorted(tools)]))
            proc = subprocess.run([bash, "-c", command], input=json.dumps({"cwd": str(self.root)}).encode("utf-8"),
                                  env=env, cwd=self.base, capture_output=True)
            self.assertEqual((proc.returncode, proc.stderr), (0, b""))
            return proc.stdout

        python = os.path.dirname(sys.executable)
        self.assertEqual(run(python), b"")
        shutil.copytree(HOOK.parent, self.root / "AGENTS/epistemic-rules/tools",
                        ignore=shutil.ignore_patterns("__pycache__", "tests"))
        if not any(shutil.which(n, path=os.pathsep.join(tools)) for n in ("python3", "python", "py")):
            self.assertEqual(run(), b"")
        self.assertEqual(json.loads(run(python))["hookSpecificOutput"]["hookEventName"], "Stop")

    def test_continue_blocks_once(self):
        (self.root / "a.md").write_text("가", encoding="utf-8")
        event = {"cwd": str(self.root)}
        body = json.loads(self.run_hook(json.dumps(event).encode(), ("stop", "--continue"))[0])
        self.assertEqual(body["decision"], "block")
        self.assertIn("커밋하지 않은 파일 1개", body["reason"])
        self.assertEqual(self.run_hook(json.dumps(event).encode(), ("stop", "--continue")), ("", b""))

    def test_shipped_codex_commands(self):
        """출고 .codex/hooks.json: 하위 폴더에서 열어도 레포의 스크립트를 부르고, 스크립트나 Python이 없어도 0으로 끝난다.

        Codex는 종료 코드 2를 답을 이어 가라는 뜻으로 읽어, 0이 아니면 응답이 끝없이 되풀이될 수 있다.
        """
        bash = shutil.which("bash")
        shells = [] if not bash or bash.lower().endswith("system32\\bash.exe") else [([bash, "-c"], "command")]
        if os.name == "nt":
            shells += [([p, "-NoProfile", "-Command"], "commandWindows")
                       for p in map(shutil.which, ("powershell", "pwsh")) if p]
        config = json.loads((HOOK.parents[3] / ".codex/hooks.json").read_text(encoding="utf-8"))["hooks"]
        handlers = [group["hooks"][0] for group in config["SessionStart"] + config["Stop"]]
        self.assertEqual(len(handlers), 3)
        # PowerShell 5.1은 대괄호가 든 폴더에서 시작 위치를 옮긴다. Git Bash는 그런 경로를 Windows 경로로 바꾸지 못해 뺀다.
        sub = self.root / "하위 [a]"
        plain = self.root / "하위"
        plain.mkdir()
        sub.mkdir()
        # 앞선 후보가 실행되지 않거나, 출력을 내고 실패해도 다음 후보로 넘어가야 한다.
        broken = [self.base / "깨진1", self.base / "깨진2"]
        for folder in broken:
            folder.mkdir()
        (broken[0] / "python3").write_text("not a program", encoding="utf-8")
        (broken[1] / "python3.bat").write_text("@echo shim message\r\n@exit /b 1\r\n", encoding="utf-8")
        (self.root / "a.md").write_text("가", encoding="utf-8")
        event = json.dumps({"cwd": str(sub)}).encode("utf-8")
        tools = sorted({os.path.dirname(shutil.which(n)) for n in ("bash", "git") if shutil.which(n)})

        def run(shell, command, *path):
            proc = subprocess.run([*shell, command], input=event, cwd=plain if shell[0] == bash else sub, capture_output=True,
                                  env=dict(self.env, PATH=os.pathsep.join([*path, *tools])))
            self.assertEqual((proc.returncode, proc.stderr), (0, b""), (shell, command))
            return proc.stdout.decode("utf-8", "replace")

        python = os.path.dirname(sys.executable)
        for shell, key in shells:
            outs = [run(shell, h[key], python) for h in handlers]
            self.assertTrue(all("script not found" in out for out in outs[:2]), outs)
            self.assertEqual(outs[2], "")
        shutil.copytree(HOOK.parent, self.root / "AGENTS/epistemic-rules/tools",
                        ignore=shutil.ignore_patterns("__pycache__", "tests"))
        bare = not any(shutil.which(n, path=os.pathsep.join(tools)) for n in ("python3", "python", "py"))
        for number, (shell, key) in enumerate(shells):
            if bare:
                outs = [run(shell, h[key]) for h in handlers]
                self.assertTrue(all("Python 3.9+ not found" in out for out in outs[:2]), outs)
                self.assertEqual(outs[2], "")
            for index, folder in enumerate(broken):
                if index == 0 and shell[0] != bash:
                    continue  # PowerShell은 확장자 없는 파일을 Windows에 넘겨 "연결 프로그램" 창을 띄운다
                (self.root / f"{number}-{index}.md").write_text("가", encoding="utf-8")  # 새 상태여야 다시 알린다
                self.assertEqual(json.loads(run(shell, handlers[2][key], str(folder), python))["decision"], "block")
            (self.root / f"{number}.md").write_text("가", encoding="utf-8")
            start, compact, stop = (json.loads(run(shell, h[key], python)) for h in handlers)
            for out in (start, compact):
                self.assertIn("세션 시작 요약: 레포", out["hookSpecificOutput"]["additionalContext"])
            self.assertEqual(stop["decision"], "block")


class CommitTest(HookTest):
    def ask(self, command, session="s1", **event):
        out, err = self.run_hook(args=("commit",), session_id=session, tool_input={"command": command}, **event)
        self.assertEqual(err, b"")
        if not out:
            return None
        body = json.loads(out)["hookSpecificOutput"]
        self.assertEqual((body["hookEventName"], body["permissionDecision"]), ("PreToolUse", "deny"))
        return body["permissionDecisionReason"]

    def test_asks_once_per_session_and_head(self):
        self.assertIn("기록하는 때", self.ask("git add -A && git commit -m a"))
        self.assertIsNone(self.ask("git commit -m 고친-메시지"))
        self.assertIsNotNone(self.ask("git commit -m a", session="s2"))
        self.assertIsNone(self.ask("git commit -m a"))
        self.git("commit", "-q", "--allow-empty", "-m", "a")
        self.assertIsNotNone(self.ask("git commit -m b"))

    def test_commands(self):
        import agent_hook
        for command in ("git commit", "git.exe commit -m x", "/usr/bin/git -c a.b=c commit", "X=1 git commit",
                        "git status; git commit", "git add . &&\n  git commit", "(git commit)", "if git commit; then :; fi",
                        "git add \\\n a && git commit", "& git commit", "git commit -m \"$(cat <<'EOF'\n글\nEOF\n)\"",
                        "cat > m <<'EOF'\ndon't\nEOF\ngit commit -F m", "# don't\ngit commit",
                        "git add . # don't\ngit commit -m 'x'", "echo 'it'\\''s' && git commit -m 'x'",
                        "echo \"a\n# b\" && git commit", "cat <<< foo\ngit commit\nfoo", "while ! git commit; do :; done"):
            self.assertEqual(agent_hook.commit_folders(command, self.root), [self.root], command)
        for command in ("git log --grep commit", "echo 'git commit'", 'echo "a; git commit"', "git commit --dry-run",
                        "git commit-tree x", "grep -n git commit", "cat <<EOF\ngit commit\nEOF", "# git commit",
                        "$m = @'\ngit commit\n'@", "python unit_task.py finish", "git commit --short",
                        "cat <<'END-MSG'\ngit commit\nEND-MSG", "cat <<EOF\nEOF is\ngit commit\nEOF"):
            self.assertEqual(agent_hook.commit_folders(command, self.root), [], command)

    def test_folder_follows_cd_and_dash_c(self):
        import agent_hook
        sub = self.root / "하위 폴더"
        (sub / "안").mkdir(parents=True)
        for command, want in (("cd '하위 폴더' && git commit", sub), ("git -C '하위 폴더' commit", sub),
                              ("cd '하위 폴더' && git -C 안 commit", sub / "안"),
                              ("(cd '하위 폴더' && git status); git commit", self.root),
                              ("W='하위 폴더'; cd \"$W\" && git -C \"${W}\" status; git commit", sub),
                              ("Set-Location -LiteralPath '하위 폴더'; git commit", sub),
                              ("Push-Location '하위 폴더'; git commit", sub), ("pushd '하위 폴더'; popd; git commit", self.root)):
            self.assertEqual(agent_hook.commit_folders(command, self.root), [want], command)

    def test_long_commands_are_fast(self):
        import agent_hook
        for text in ('\\"' * 50000, '"' + '\\"' * 50000, "<<EOF\n" * 20000, "x = 1 << value\n" * 7000):
            started = time.monotonic()
            agent_hook.commit_folders(text + " commit", self.root)
            self.assertLess(time.monotonic() - started, 2, text[:10])

    def test_each_worktree_is_asked(self):
        tree = self.base / "wt"
        self.git("worktree", "add", "-q", "-b", "docs/y", str(tree))
        self.assertIsNotNone(self.ask("git commit"))
        command = f'git -C "{tree.as_posix()}" commit'
        self.assertIsNotNone(self.ask(command))
        self.assertIsNone(self.ask(command))
        self.assertIsNone(self.ask("git commit"))
        self.assertIsNotNone(self.ask(f"git commit && {command}", session="s2"))
        self.assertIsNone(self.ask(command, session="s2"))

    def test_unresolved_folder_is_asked_once(self):
        command = f'git -C "$UNKNOWN_{self.base.name}" commit'
        for cwd in (self.root, self.base):
            self.assertIsNotNone(self.ask(command, cwd=str(cwd)))
            self.assertIsNone(self.ask(f"{command} -m 고친-메시지", cwd=str(cwd)))

    def test_finishing_a_merge_is_not_asked(self):
        self.git("checkout", "-q", "main")
        self.git("commit", "-q", "--allow-empty", "-m", "m")
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.root, env=self.env, check=True, capture_output=True)
        (self.root / ".git/MERGE_HEAD").write_bytes(head.stdout)
        self.assertIsNone(self.ask("git commit --no-edit"))

    def test_failure_lets_the_commit_through(self):
        for data in (b"", b"{}", b"[]"):
            out, _ = self.run_hook(data, ("commit",))
            self.assertEqual(list(json.loads(out)), ["systemMessage"])

    def test_shipped_settings(self):
        """출고 설정의 PreToolUse 명령이 스크립트까지 닿고 0으로 끝난다."""
        shutil.copytree(HOOK.parent, self.root / "AGENTS/epistemic-rules/tools",
                        ignore=shutil.ignore_patterns("__pycache__", "tests"))
        bash = shutil.which("bash")
        runs = []
        claude = json.loads((HOOK.parents[3] / ".claude/settings.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"][0]
        codex = json.loads((HOOK.parents[3] / ".codex/hooks.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"][0]
        self.assertEqual((claude["matcher"], codex["matcher"]), ("Bash|PowerShell", "Bash"))
        if bash and not bash.lower().endswith("system32\\bash.exe"):
            runs += [([bash, "-c"], claude["hooks"][0]["command"]), ([bash, "-c"], codex["hooks"][0]["command"])]
        if os.name == "nt":
            runs.append(([shutil.which("powershell"), "-NoProfile", "-Command"], codex["hooks"][0]["commandWindows"]))
        for number, (shell, command) in enumerate(runs):
            event = {"cwd": str(self.root), "session_id": str(number), "tool_input": {"command": "git commit"}}
            proc = subprocess.run([*shell, command], input=json.dumps(event).encode(), cwd=self.root, capture_output=True,
                                  env=dict(self.env, CLAUDE_PROJECT_DIR=str(self.root),
                                           PATH=os.path.dirname(sys.executable) + os.pathsep + os.environ["PATH"]))
            self.assertEqual((proc.returncode, proc.stderr), (0, b""), command)
            self.assertEqual(json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")


if __name__ == "__main__":
    unittest.main()
