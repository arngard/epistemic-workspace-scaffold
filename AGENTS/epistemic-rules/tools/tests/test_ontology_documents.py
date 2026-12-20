"""온톨로지 문서의 형식 검사(항목 34), 네 구성 요소 골격 폴더, 헤딩 추출(headings_of) 시험."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from _audit_core import WARNING, headings_of  # noqa: E402
from audit_links import check_section_refs  # noqa: E402
from audit_content import check_ontology_documents  # noqa: E402
from audit_structure import (  # noqa: E402
    check_empty_folders, check_name_collision, check_parent_documents,
)

FM = "---\ndate created: 2026-01-01\ndate modified: 2026-01-01\ntags:\n  - test\n---\n"
O = "epistemic-structure/ontology"
COMPONENTS = ("entity", "relation", "abstract", "function")


class OntologyDocumentsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()
        # 샘플을 지운 출고 골격: 부모 문서, 디스크립터, CLAUDE.md, 규범만 있다.
        self.write("epistemic-structure.md", FM)
        self.write("epistemic-structure/AGENTS.md", FM)
        self.write("epistemic-structure/CLAUDE.md", "@AGENTS.md\n")
        self.write(O + ".md", FM)
        self.write(O + "/AGENTS.md", FM)
        self.write(O + "/CLAUDE.md", "@AGENTS.md\n")
        self.write(O + "/AGENTS/epistemic-rules.md", FM + "# 규범\n")
        for c in COMPONENTS:
            self.write(f"{O}/{c}.md", FM)
            self.write(f"{O}/{c}/AGENTS.md", FM)
            self.write(f"{O}/{c}/CLAUDE.md", "@AGENTS.md\n")
            self.write(f"{O}/{c}/AGENTS/epistemic-rules.md", FM + "# 규범\n")

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def found(self):
        return {(f.path, f.message.split(" (ref:")[0]) for f in check_ontology_documents(self.root)}

    def test_skeleton_without_samples_is_clean(self):
        self.assertEqual(check_ontology_documents(self.root), [])
        for check in (check_empty_folders, check_name_collision, check_parent_documents):
            paths = [f.path for f in check(self.root) if O in f.path.replace("\\", "/")]
            self.assertEqual(paths, [], check.__name__)

    def test_complete_documents_pass(self):
        self.write(O + "/entity/a.md", FM + "# A\n\n## 정의\n\nx\n\n## 근거 자료\n\nx\n")
        self.write(O + "/relation/r.md", FM + "## 관계\n\n## 근거 자료\n")
        self.write(O + "/abstract/b.md", FM + "## 공통 성질\n## 하위 분류\n## 묶는 이유\n## 근거 자료\n")
        self.write(O + "/function/f.md", FM + "## 주체\n## 내용\n## 조건과 결과\n## 근거 자료\n")
        self.assertEqual(check_ontology_documents(self.root), [])

    def test_missing_sections_warn(self):
        self.write(O + "/entity/a.md", FM + "## 정의\n")
        self.write(O + "/abstract/b.md", FM + "## 공통 성질\n## 근거 자료\n")
        found = check_ontology_documents(self.root)
        self.assertEqual({f.severity for f in found}, {WARNING})
        self.assertEqual(self.found(), {
            (O + "/entity/a.md", "entity 문서의 필수 절 누락 - 근거 자료"),
            (O + "/abstract/b.md", "abstract 문서의 필수 절 누락 - 하위 분류, 묶는 이유"),
        })

    def test_heading_in_code_fence_does_not_count(self):
        self.write(O + "/function/f.md", FM + "```\n## 주체\n## 내용\n## 조건과 결과\n## 근거 자료\n```\n")
        self.assertEqual(len(check_ontology_documents(self.root)), 1)

    def test_subdocument_folder_is_checked(self):
        # 하위 문서 폴더의 부모 문서와 하위 문서 모두 그 구성 요소의 절을 둔다.
        self.write(O + "/entity/a.md", FM + "## 정의\n## 근거 자료\n")
        self.write(O + "/entity/a/AGENTS.md", FM)
        self.write(O + "/entity/a/b.md", FM + "## 정의\n")
        self.assertEqual({p for p, _ in self.found()}, {O + "/entity/a/b.md"})

    def test_direct_concept_document_warns(self):
        self.write(O + "/term.md", FM + "## 정의\n## 근거 자료\n")
        self.write(O + "/domain.md", FM)
        self.write(O + "/domain/AGENTS.md", FM)
        self.assertEqual({p for p, _ in self.found()}, {O + "/term.md", O + "/domain.md", O + "/domain/"})

    def test_norms_descriptor_and_index_skipped(self):
        self.write(O + "/entity/AGENTS/epistemic-rules/detail.md", FM)
        self.write(O + "/entity/INDEX.md", "<!-- 생성 -->\n")
        self.assertEqual(check_ontology_documents(self.root), [])

    def test_other_folder_warns_once_without_section_check(self):
        # 네 구성 요소 밖 폴더는 폴더마다 한 번 내고, 그 아래 문서의 절은 보지 않는다.
        self.write(O + "/domain/AGENTS.md", FM)
        self.write(O + "/domain/x.md", FM)
        self.write(O + "/domain/sub/y.md", FM)
        found = check_ontology_documents(self.root)
        self.assertEqual([f.path for f in found], [O + "/domain/"])
        self.assertEqual(found[0].severity, WARNING)

    def test_other_folder_gets_no_parent_doc_advice(self):
        # 부모 문서를 권하면 옮기라는 항목 34 안내와 어긋난다.
        self.write(O + "/domain/AGENTS.md", FM)
        self.write(O + "/domain/x.md", FM)
        self.write(O + "/entity/a/AGENTS.md", FM)
        self.write(O + "/entity/a/b.md", FM)
        paths = [f.path for f in check_parent_documents(self.root)]
        self.assertEqual(paths, [O + "/entity/a"])


class HeadingsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()

    def heads(self, body):
        p = self.root / "d.md"
        p.write_text(FM + body, encoding="utf-8")
        return headings_of(p)

    def test_closing_hashes_removed(self):
        self.assertEqual(self.heads("## 정의 ##\n### 근거 자료 #\n"), {"정의", "근거 자료"})

    def test_hash_without_space_kept(self):
        self.assertEqual(self.heads("## C#\n## 정의#\n"), {"C#", "정의#"})

    def test_tilde_fence_and_html_comment_excluded(self):
        body = "~~~\n## 펜스\n~~~\n<!--\n## 주석\n-->\n```\n## 백틱\n```\n## 본문\n"
        self.assertEqual(self.heads(body), {"본문"})

    def test_section_ref_matches_heading_with_closing_hashes(self):
        (self.root / "t.md").write_text(FM + "## 정의 ##\n", encoding="utf-8")
        (self.root / "s.md").write_text(FM + '[t.md](t.md) "정의"\n[t.md](t.md) "없음"\n', encoding="utf-8")
        msgs = [f.message for f in check_section_refs(self.root)]
        self.assertEqual(len(msgs), 1)
        self.assertIn("없음", msgs[0])


if __name__ == "__main__":
    unittest.main()
