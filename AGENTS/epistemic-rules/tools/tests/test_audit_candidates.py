"""의미 감사 후보 추출기 시험 (규칙별 걸림과 거름, git 이력의 범위, 출력, 마감)."""

import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import audit_candidates  # noqa: E402
from audit_candidates import candidates, main  # noqa: E402
from check_semantic_audit import parse_last_run  # noqa: E402

TREE = "worklog/TASK_TREE.md"
STATUS = "worklog/STATUS.md"
RULE = "worklog/AGENTS/epistemic-rules/status-registry.md"
ES = "epistemic-structure/"
HEAD = "---\ndate created: 2026-01-01\ndate modified: 2026-01-01\n---\n\n"
CLOSED = "---\ndate created: 2026-01-01\ndate closed: 2026-01-02\n---\n\n"


def status(stamp):
    return ("# 상태\r\n\r\n| 이름 | 마지막 수행 |\r\n|---|---|\r\n| 링크 점검 | 2999-01-01 00:00:00 |\r\n"
            f"| 에피스테믹 의미 감사 | {stamp} |\r\n")


class CandidatesTest(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        patcher = mock.patch.dict(os.environ, {
            "HOME": home.name, "USERPROFILE": home.name, "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.path.join(home.name, ".gitconfig")})
        patcher.start()
        self.addCleanup(patcher.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.git("config", "core.autocrlf", "false")
        self.write(RULE, "| 이름 | 주기 |\n|---|---|\n| 의미 감사 | 47시간 초과 시 (`Semantic-Audit: clean`) |\n")
        self.write(STATUS, status("(아직 없음)"))
        self.write(TREE, "# 작업 트리\n")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True).stdout.decode("utf-8")

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def commit(self, message="work"):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)

    def found(self, name):
        """이름이 name으로 시작하는 규칙의 후보."""
        return next(lines for rule, lines in candidates(self.root) if rule.startswith(name))

    def run_main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def assert_lines(self, name, *expected):
        self.assertEqual([l.split(" ", 1)[0] for l in self.found(name)], list(expected))

    def test_history_in_current_documents_only(self):
        body = HEAD + ("# 제목\n\n이름으로 가리킨다(`@이름` 결정, 2026-02-03).\n"
                       "이 값은 외부 자료에서 읽었다 (ref: [자료](https://example.com), 2026-02-03 확인, @이름 2026-02-03 확인).\n"
                       "[2026-02-03 조사 결정.md](2026-02-03%20조사%20결정.md)를 따른다.\n"
                       "```\n2026-02-03 결정\n```\n처음에는 번호를 붙였다.\n9778a7a 흡수로 늘었다.\n\n"
                       "## 근거 자료\n\n- 2026-02-03 결정 기록\n")
        self.write(ES + "strategy/이름 규칙.md", body)
        self.write(ES + "strategy/2026-02-03 조사 결정.md", body)
        self.write(ES + "knowledge/fact.md", body)
        self.commit()
        path = ES + "strategy/이름 규칙.md"
        self.assertEqual([l[len(path):].split(" ", 1)[0] for l in self.found("현재적 문서에")], [":8", ":14", ":15"])

    def test_task_tree_done_nodes_and_missing_branch(self):
        self.write(TREE, "# 작업 트리\n\n- [/] 가\n  - 브랜치: docs/gone (워크트리: ../x)\n  - [x] 나\n"
                         "- [ ] 다\n  - 브랜치: main\n```\n- [x] 예시\n```\n")
        self.commit()
        self.assertEqual(self.found("남아 있는"), [f"{TREE}:5 [x] 나"])
        self.assertEqual(self.found("없는 브랜치"), [f"{TREE}:3 docs/gone"])

    def test_missing_file_name_but_not_link_or_glob_hit(self):
        self.write(TREE, "- [ ] 가\n  - 설명: `sample-*.md`를 지운다.\n  - 설명: `gone.md`를 `TASK_TREE.md`와 맞춘다.\n")
        self.write(ES + "specification/example.md", HEAD + "`any.md` 같은 예시 경로다.\n")
        self.commit()
        self.assert_lines("없는 파일", f"{TREE}:2", f"{TREE}:3")
        self.write(ES + "ontology/sample-term.md", "# 표본\n")
        self.commit()
        self.assert_lines("없는 파일", f"{TREE}:3")

    def test_status_rows(self):
        self.write(STATUS, status("2001-01-01 00:00:00"))
        self.commit()
        self.assert_lines("기준 시각보다", f"{STATUS}:6")
        self.write(STATUS, status("2999-01-01 00:00:00"))
        self.assertEqual(self.found("기준 시각보다"), [])

    def test_unfilled_sample_only_after_real_item(self):
        sample = "<!-- 예시 포맷 (삭제 후 교체):\n1. {이름}\n-->\n"
        self.write(ES + "specification/a.md", HEAD + "# 제약\n\n" + sample + "\n1. 실제 제약\n")
        self.write(ES + "specification/b.md", HEAD + "# 제약\n\n" + sample)
        self.commit()
        self.assert_lines("채우지 않은", ES + "specification/a.md:8")

    def test_category_words(self):
        self.write(ES + "knowledge/k.md", HEAD + "함의: 나눈다.\n\n## 출처\n\n- 채택 기록\n")
        self.write(ES + "ontology/entity/o.md", HEAD + "# 볼트\n\n예를 들어 이렇다.\n")
        self.write(ES + "strategy/s.md", HEAD + "이 묶음을 그룹이라 부르고 볼트를 쓴다.\n")
        self.write(ES + "specification/p.md", HEAD + "시험 레포에 돌려 보니 맞았다.\n")
        self.write(ES + "specification/linked.md", HEAD + "[볼트](../ontology/entity/o.md)를 쓴다.\n")
        self.commit()
        self.assert_lines("지식 문서의 판단", ES + "knowledge/k.md:6")
        self.assert_lines("온톨로지 문서의", ES + "ontology/entity/o.md:8")
        self.assert_lines("온톨로지 밖의", ES + "strategy/s.md:6")
        self.assert_lines("명세에 있는", ES + "specification/p.md:6")
        terms = self.found("용어 링크")
        self.assertEqual(len(terms), 1)
        self.assertIn(f"1편: {ES}strategy/s.md", terms[0])

    def test_structure_rules(self):
        self.write(ES + "knowledge/fact.md", HEAD + "# 사실\n")
        self.write(ES + "strategy/s.md", HEAD + "미결이다. 구현 2단계에서 한다.\n결정이다.md](x.md)를 따른다.\n\n"
                                                "## 참고\n\n- [a](s.md)\n- ref: [b](s.md)\n")
        self.write(ES + "strategy/plan.md", HEAD + "## 1단계\n\n2단계로 간다.\n")
        self.commit()
        self.assertEqual(self.found("출처 표기가"), [ES + "knowledge/fact.md"])
        self.assert_lines("미결이라는", ES + "strategy/s.md:6")
        self.assert_lines("다른 문서에 옮겨", ES + "strategy/s.md:6")
        self.assert_lines("깨진 링크", ES + "strategy/s.md:7")
        self.assertEqual(self.found("참고 절의"), [f"{ES}strategy/s.md:11 표지 없는 항목 1개"])

    def test_closed_document_skipped_except_sources(self):
        self.write(ES + "knowledge/2026-01-01 옛 조사.md", CLOSED + "함의: 미결이다.\n")
        self.commit()
        self.assertEqual(self.found("지식 문서의 판단"), [])
        self.assertEqual(self.found("미결이라는"), [])
        self.assertEqual(self.found("출처 표기가"), [ES + "knowledge/2026-01-01 옛 조사.md"])

    def test_document_with_source_is_not_candidate(self):
        for name, body in {
                "절": "## 출처, 참고\n\n- 사람의 발언\n",
                "참조 줄": "- ref: [원문](../../evidence/reference/자료/원문.md)\n",
                "글로 적은 참조": "값은 3이다 (ref: 제조사 문의 답변 2026-01-01).\n",
                "인라인 링크": "값은 [공식 문서](https://example.com)에 있다.\n",
                "문장": "수치의 출처는 제조사 설명서다.\n",
                "굵은 문장": "**출처**: 제조사 설명서\n",
                "굵은 표 머리": "| 값 | **출처** |\n|---|---|\n| 3 | 제조사 설명서 |\n",
                "표": "| 값 | 출처 |\n|---|---|\n| 3 | 제조사 설명서 |\n",
                "실험 기록의 자료 링크": "[원문](../reference/자료/원문.md)에서 읽었다.\n",
                "see 뒤의 링크": "(see: [옆](표.md))를 [원문](../../evidence/reference/자료/원문.md)에서 읽었다.\n"}.items():
            self.write(f"{ES}knowledge/{name}.md", HEAD + body)
        self.commit()
        self.assertEqual(self.found("출처 표기가"), [])

    def test_document_without_source_is_candidate(self):
        bodies = [
            "- see: [옆](a.md), [자료](../../evidence/reference/자료/원문.md)", "- ref: [개념](../ontology/entity/개념.md)",
            "`https://example.com`을 부른다.", "## 출처 없음", "# 데이터 출처 관리 기능",
            '값은 3이다 (ref: "측정" 절).', "값은 3이다 (ref: 이 문서의 측정 절).", "값은 3이다 (ref: 아래).",
            "값은 3이다 (ref: 위 측정값).", "- ref: 측정 섹션.", '- ref: `a.md` "절"', "- ref: `a.md`, `b.md`",
            "출처: 미확인", "출처: 확인 필요", "출처는 모른다.", "수치의 출처는 확인되지 않는다."]
        for number, body in enumerate(bodies, 10):
            self.write(f"{ES}knowledge/{number}.md", HEAD + body + "\n")
        self.commit()
        found = self.found("출처 표기가")
        for number, body in enumerate(bodies, 10):
            with self.subTest(body=body):
                self.assertIn(f"{ES}knowledge/{number}.md", found)

    def test_source_in_parent_or_child_document(self):
        source = HEAD + "## 출처\n\n- 자료\n"
        self.write(ES + "knowledge/가 나.md", source)
        self.write(ES + "knowledge/가 나/세부.md", HEAD + "사실이다.\n")
        self.write(ES + "knowledge/가 나/2026-01-01 관찰.md", HEAD + "사실이다.\n")
        self.write(ES + "knowledge/다 라.md", HEAD + "[하위](묶음/다%20라/)에 나눈다.\n")
        self.write(ES + "knowledge/묶음/다 라/하나.md", source)
        self.write(ES + "knowledge/묶음/다 라/둘.md", HEAD + "사실이다.\n")
        self.write(ES + "knowledge/마.md", HEAD + "[하위](마/하나.md)에 나눈다.\n")
        self.write(ES + "knowledge/마/하나.md", HEAD + "사실이다.\n")
        self.commit()
        self.assertEqual(sorted(self.found("출처 표기가")), sorted(ES + "knowledge/" + name for name in (
            "가 나/2026-01-01 관찰.md", "묶음/다 라/둘.md", "마.md", "마/하나.md")))

    def test_scope_after_clean_commit(self):
        self.write("evidence/reference/자료/원본.txt", "가\n")
        self.write("evidence/reference/자료/그대로.txt", "가\n")
        self.write(ES + "strategy/2026-01-01 끝남.md", CLOSED + "가\n")
        self.write(ES + "strategy/2026-01-01 열림.md", HEAD + "가\n")
        others = [ES + "strategy/" + name for name in ("2026-01-01 묶음/하위.md", "2026-01-01 묶음/AGENTS.md", "현재.md")]
        for rel in others:
            self.write(rel, CLOSED + "가\n")
        self.commit("감사\n\nSemantic-Audit: clean")
        self.write("evidence/reference/자료/원본.txt", "나\n")
        self.write("evidence/reference/INDEX.yaml", "x\n")
        self.write(ES + "strategy/2026-01-01 끝남.md", CLOSED + "나\n")
        self.write(ES + "strategy/2026-01-01 열림.md", HEAD + "나\n")
        for rel in others:
            self.write(rel, CLOSED + "나\n")
        self.write("AGENTS/norm.md", "# 규범\n")
        self.write("implementation/app/README.md", "# 앱\n")
        self.commit()
        self.assertEqual(self.found("reference 원본"), ["evidence/reference/자료/원본.txt"])
        self.assertEqual(self.found("동결 문서의"), [ES + "strategy/2026-01-01 끝남.md", others[0]])
        self.assertEqual(self.found("범위에서 바뀐 문서"),
                         [ES + "strategy/2026-01-01 끝남.md", others[0], ES + "strategy/2026-01-01 열림.md", others[2]])
        self.assertEqual(self.found("범위에서 바뀐 규범"), ["AGENTS/norm.md", others[1]])

    def test_unchanged_documents_after_clean_commit_have_no_candidates(self):
        self.write(ES + "strategy/old.md", HEAD + "미결이다.\n")
        self.write(ES + "strategy/changed.md", HEAD + "가\n")
        self.write(ES + "knowledge/old.md", HEAD + "# 사실\n")
        self.write(TREE, "- [x] 남은 노드\n")
        self.commit()
        self.assert_lines("미결이라는", ES + "strategy/old.md:6")
        self.commit("감사\n\nSemantic-Audit: clean")
        self.write(ES + "strategy/changed.md", HEAD + "미결이다.\n")
        self.commit()
        self.assert_lines("미결이라는", ES + "strategy/changed.md:6")
        self.assertEqual(self.found("출처 표기가"), [])
        self.assertEqual(len(self.found("남아 있는")), 1)
        self.assert_lines("기준 시각보다", f"{STATUS}:6")

    def test_documents_under_dated_folder_are_history(self):
        body = HEAD + "2026-02-03 결정으로 `gone.md`를 지웠다.\n"
        self.write(ES + "strategy/2026-02-03 조사/표본.md", body)
        self.write(ES + "strategy/s.md", body)
        self.commit()
        self.assert_lines("현재적 문서에", ES + "strategy/s.md:6")
        self.assert_lines("없는 파일", ES + "strategy/s.md:6")

    def test_norms_inside_materials_and_projects_are_out_of_scope(self):
        self.commit("감사\n\nSemantic-Audit: clean")
        for rel in ("evidence/reference/자료/AGENTS/a.md", "evidence/reference/자료/AGENTS.md", "implementation/app/AGENTS.md",
                    "evidence/reference/AGENTS.md"):
            self.write(rel, "# 규범\n")
        self.commit()
        self.assertEqual(self.found("범위에서 바뀐 규범"), ["evidence/reference/AGENTS.md"])

    def test_audited_branch_tip_is_base_of_clean_merge(self):
        self.write("evidence/reference/자료/원본.txt", "가\n")
        self.commit()
        self.git("checkout", "-q", "-b", "audit")
        self.git("checkout", "-q", "-b", "other", "main")
        self.write(ES + "strategy/other.md", HEAD + "미결이다.\n")
        self.write("AGENTS/other.md", "# 규범\n")
        self.write("evidence/reference/자료/원본.txt", "나\n")
        self.commit()
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "Merge other", "other")
        self.git("checkout", "-q", "audit")
        self.write(ES + "strategy/audited.md", HEAD + "미결이다.\n")
        self.commit("감사\n\nSemantic-Audit: clean")
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "Merge audit\n\nSemantic-Audit: clean", "audit")
        self.assert_lines("미결이라는", ES + "strategy/other.md:6")
        self.assertEqual(self.found("범위에서 바뀐 문서"), [ES + "strategy/other.md"])
        self.assertEqual(self.found("범위에서 바뀐 규범"), ["AGENTS/other.md"])
        self.assertEqual(self.found("reference 원본"), ["evidence/reference/자료/원본.txt"])
        self.assertIn("Merge other", " ".join(self.found("머지 목록")))

    def test_untracked_document_in_scope(self):
        self.commit("감사\n\nSemantic-Audit: clean")
        self.write(".gitignore", "ignored.md\n")
        self.write(ES + "strategy/new.md", HEAD + "미결이다.\n")
        self.write(ES + "strategy/ignored.md", HEAD + "미결이다.\n")
        self.assert_lines("미결이라는", ES + "strategy/new.md:6")
        self.assertEqual(self.found("범위에서 바뀐 문서"), [ES + "strategy/new.md"])

    def test_step_number_defined_in_own_list(self):
        self.write(ES + "strategy/s.md", HEAD + "1. 가\n2. 2단계는 여기 있다.\n\n2단계와 7단계를 한다.\n12단계로 간다.\n")
        self.commit()
        self.assert_lines("다른 문서에 옮겨", ES + "strategy/s.md:9", ES + "strategy/s.md:10")

    def test_bundle_manifest_changed_outside_upstream(self):
        self.commit()
        self.git("update-ref", "refs/remotes/upstream/main", "HEAD")
        self.write("AGENTS/epistemic-rules/tools/bundle-manifest.sha256", "x\n")
        self.commit("목록을 바꾼다")
        self.assertEqual([l.split(" ", 1)[1] for l in self.found("상류 머지 밖")], ["목록을 바꾼다"])

    def test_collect_writes_report_in_git_folder_and_prints_counts(self):
        self.write(ES + "strategy/s.md", HEAD + "미결이다.\n" * 3)
        self.commit()
        with mock.patch.object(audit_candidates, "MAX_PER_RULE", 2):
            code, out, _ = self.run_main("collect", str(self.root))
        self.assertEqual(code, 0)
        self.assertIn("    3  미결이라는 서술\n", out)
        self.assertNotIn("strategy/s.md", out)
        report = (self.root / ".git" / audit_candidates.REPORT_NAME).read_text(encoding="utf-8")
        self.assertIn("## 미결이라는 서술: 3\n", report)
        self.assertIn("나머지 1개는 싣지 않았다", report)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_close_updates_only_audit_row_keeping_bytes(self):
        self.commit()
        before = (self.root / STATUS).read_bytes()
        code, out, _ = self.run_main("close", str(self.root))
        self.assertEqual(code, 0)
        self.assertTrue(out.endswith("\n\nSemantic-Audit: clean\n"))
        after = (self.root / STATUS).read_bytes()
        self.assertEqual(before.splitlines()[:-1], after.splitlines()[:-1])
        self.assertEqual(before.count(b"\r\n"), after.count(b"\r\n"))
        self.assertIsNotNone(parse_last_run(self.root))

    def test_errors_change_nothing(self):
        text = status("(아직 없음)")
        self.write(STATUS, text + "| 에피스테믹 의미 감사 | (아직 없음) |\r\n")
        self.commit()
        code, out, err = self.run_main("close", str(self.root))
        self.assertEqual((code, out), (2, ""))
        self.assertIn("2개", err)
        self.assertEqual(self.git("status", "--porcelain"), "")
        with tempfile.TemporaryDirectory() as plain:
            self.assertEqual(self.run_main("collect", plain)[0], 2)

    def test_git_failure_is_not_reported_as_empty(self):
        self.commit()
        real = audit_candidates.git

        def broken(root, *args, **kw):
            return (-1, "") if args[0] == "ls-files" else real(root, *args, **kw)
        with mock.patch.object(audit_candidates, "git", broken):
            self.assertEqual(self.run_main("collect", str(self.root))[0], 2)


if __name__ == "__main__":
    unittest.main()
