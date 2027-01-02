"""근거 링크의 범주 순서 검사(항목 33)와 전략 문서와 지향 문서의 속성 검사(항목 18) 시험."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from _audit_core import VIOLATION  # noqa: E402
from audit import run_audit  # noqa: E402
from audit_frontmatter import check_strategy_fields  # noqa: E402
from audit_links import check_category_order, check_reference_markers  # noqa: E402

FM = "---\ndate created: 2026-01-01\ndate modified: 2026-01-01\ntags: [t]\n---\n\n"
RESP_FM = (
    "---\ndate created: 2026-01-01\ndate modified: 2026-01-01\ntags: [t]\n"
    "importance: 중\nurgency: 중\n---\n\n"
)
E = "epistemic-structure"
KNOW = E + "/knowledge/k.md"


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()
        for rel in (E + "/specification/s.md", E + "/ontology/o.md",
                    E + "/direction/d.md", "evidence/reference/r.md"):
            self.write(rel, FM)
        self.write(E + "/strategy/p.md", RESP_FM)

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")


class CategoryOrderTest(Base):
    def found(self):
        return [(f.severity, f.path, f.message) for f in check_category_order(self.root)]

    def know(self, body):
        self.write(KNOW, FM + body)

    def test_backward_ref_violates(self):
        self.know("- ref: [s.md](../specification/s.md)\n")
        got = self.found()
        self.assertEqual(len(got), 1, got)
        self.assertEqual(got[0][:2], (VIOLATION, KNOW))
        self.assertIn("(knowledge -> specification)", got[0][2])

    def test_backward_sub_in_paren_violates(self):
        self.know("근거다 (sub: [p.md](../strategy/p.md)).\n")
        self.assertEqual(len(self.found()), 1)

    def test_forward_ref_clean(self):
        self.write(E + "/specification/s.md", FM + "ref: [k.md](../knowledge/k.md)\n")
        self.know("")
        self.assertEqual(self.found(), [])

    def test_knowledge_to_direction_violates(self):
        self.know("ref: [d.md](../direction/d.md)\n")
        got = self.found()
        self.assertEqual(len(got), 1, got)
        self.assertIn("(knowledge -> direction)", got[0][2])

    def test_direction_to_strategy_violates(self):
        self.write(E + "/direction/d.md", FM + "ref: [p.md](../strategy/p.md)\n")
        got = self.found()
        self.assertEqual(len(got), 1, got)
        self.assertIn("(direction -> strategy)", got[0][2])

    def test_direction_to_knowledge_clean(self):
        self.know("")
        self.write(E + "/direction/d.md", FM + "ref: [k.md](../knowledge/k.md)\n")
        self.assertEqual(self.found(), [])

    def test_category_folder_link_out_of_order(self):
        # 범주 폴더 자체를 가리키는 링크는 범주 부모 문서처럼 순서 밖이다.
        self.write(E + "/direction/d.md", FM + "ref: [direction/](./)\nref: [up](../direction/)\n")
        self.know("ref: [s/](../specification/)\n")
        self.assertEqual(self.found(), [])

    def test_strategy_rank(self):
        # 전략 문서는 지향을 가리키면 순서에 맞고 명세를 가리키면 거스른다. 하위 폴더도 같은 자리다.
        self.write(E + "/strategy/sub/q.md",
                   FM + "ref: [d.md](../../direction/d.md)\nref: [s.md](../../specification/s.md)\n")
        got = self.found()
        self.assertEqual(len(got), 1, got)
        self.assertIn("(strategy -> specification)", got[0][2])

    def test_ontology_target_exempt(self):
        self.know("ref: [o.md](../ontology/o.md)\n")
        self.assertEqual(self.found(), [])

    def test_reference_target_exempt(self):
        self.write(E + "/ontology/o.md", FM + "ref: [r.md](../../evidence/reference/r.md)\n")
        self.assertEqual(self.found(), [])

    def test_experiments_come_first(self):
        self.write("evidence/experiments/2026-01-01 x.md", FM + "ref: [k.md](../../epistemic-structure/knowledge/k.md)\n"
                   "용어 (ref: [o.md](../../epistemic-structure/ontology/o.md))\n"
                   "## 출처\n\nref: [s.md](../../epistemic-structure/specification/s.md)\n")
        self.know("ref: [x](../../evidence/experiments/2026-01-01%20x.md)\n")
        got = self.found()
        self.assertEqual(len(got), 1, got)
        self.assertIn("(experiments -> knowledge)", got[0][2])

    def test_see_exempt(self):
        self.know("see: [s.md](../specification/s.md)\n(see: [s.md](../specification/s.md))\n")
        self.assertEqual(self.found(), [])

    def test_semicolon_marker_takes_over_in_paren(self):
        self.know("근거다 (ref: [o.md](../ontology/o.md); see: [s.md](../specification/s.md)).\n")
        self.assertEqual(self.found(), [])
        self.know("안내다 ([o.md](../ontology/o.md); ref: [s.md](../specification/s.md)).\n")
        self.assertEqual(len(self.found()), 1)
        self.know("안내다 (see: [o.md](../ontology/o.md); ref: [s.md](../specification/s.md)).\n")
        self.assertEqual(len(self.found()), 1)

    def test_semicolon_marker_after_head_marker(self):
        self.know("ref: [o.md](../ontology/o.md); see: [s.md](../specification/s.md)\n")
        self.assertEqual(self.found(), [])
        self.know("see: [o.md](../ontology/o.md); ref: [s.md](../specification/s.md)\n")
        self.assertEqual(len(self.found()), 1)
        self.know("산문 [o.md](../ontology/o.md); ref: [s.md](../specification/s.md)\n")
        self.assertEqual(self.found(), [])

    def test_semicolon_marker_form_checked(self):
        self.know("근거다 (ref: [o.md](../ontology/o.md);see:[s.md](../specification/s.md)).\n"
                  "산문; see:아무 말.\n")
        got = [f for f in check_reference_markers(self.root) if f.path == KNOW]
        self.assertEqual(len(got), 1, got)

    def test_spec_to_implementation_violates(self):
        self.write("implementation/app/main.py", "")
        self.write("implementation/AGENTS/epistemic-rules.md", FM)
        self.write(E + "/specification/s.md", FM
                   + "구현은 [main.py](../../implementation/app/main.py)에 있다.\n"
                   + "규범은 [규범](../../implementation/AGENTS/epistemic-rules.md)에 있다.\n"
                   + "안내는 [d](../../implementation/app/AGENTS.md), [i](../../implementation/app/INDEX.md)\n"
                   + "\n## 출처\n\n- [main.py](../../implementation/app/main.py)\n")
        self.write(E + "/strategy/p.md", RESP_FM + "진단 대상 [main.py](../../implementation/app/main.py)\n")
        got = self.found()
        self.assertEqual(len(got), 1, got)
        self.assertIn("명세가 구현을 가리킨다", got[0][2])
        self.assertEqual(got[0][0], VIOLATION)

    def test_unmarked_after_closed_paren_exempt(self):
        self.know("(ref: [k.md](k.md)) 그리고 [s.md](../specification/s.md)\n")
        self.assertEqual(self.found(), [])

    def test_comma_list_all_marked(self):
        self.know("ref: [d.md](../direction/d.md), [s.md](../specification/s.md)\n")
        self.assertEqual(len(self.found()), 2)

    def test_source_section_exempt_until_same_level_heading(self):
        self.know(
            "## 출처\n\n- ref: [s.md](../specification/s.md)\n"
            "### 근거 자료\n\nref: [s.md](../specification/s.md)\n"
            "## 다음\n\nref: [s.md](../specification/s.md)\n"
        )
        self.assertEqual(len(self.found()), 1)

    def test_code_excluded(self):
        self.know("```\nref: [s.md](../specification/s.md)\n```\n"
                  "`ref: [s.md](../specification/s.md)`\n")
        self.assertEqual(self.found(), [])

    def test_parent_and_out_of_order_sources_exempt(self):
        link = "ref: [s.md](specification/s.md)\n"
        self.write(E + "/knowledge.md", FM + link)
        self.write(E + "/direction.md", FM + link)
        self.write(E + "/strategy.md", FM + link)
        self.write(E + "/knowledge/AGENTS.md", FM + "ref: [s.md](../specification/s.md)\n")
        self.write(E + "/knowledge/AGENTS/epistemic-rules.md",
                   FM + "ref: [s.md](../../specification/s.md)\n")
        self.assertEqual(self.found(), [])

    def test_norm_target_exempt(self):
        self.write(E + "/specification/AGENTS/epistemic-rules.md", FM)
        self.know("ref: [r](../specification/AGENTS/epistemic-rules.md)\n")
        self.assertEqual(self.found(), [])

    def test_wired_into_run_audit(self):
        self.know("ref: [s.md](../specification/s.md)\n")
        cats = [f.category for f in run_audit(self.root)]
        self.assertIn("category-order", cats)


class StrategyFieldsTest(Base):
    def found(self):
        return [(f.path, f.message) for f in check_strategy_fields(self.root)]

    def test_clean_layout(self):
        for name in ("AGENTS.md", "CLAUDE.md", "INDEX.md"):
            self.write(E + "/strategy/" + name, FM)
        self.write(E + "/strategy/sub/x.md", FM)  # 하위 폴더 문서는 강제하지 않는다
        self.write(E + "/direction.md", RESP_FM)  # 범주 부모 문서는 지향 문서가 아니다
        self.assertEqual(self.found(), [])

    def test_direction_attributes_warn(self):
        self.write(E + "/direction/d.md", RESP_FM)
        self.write(E + "/direction/sub/x.md", FM + "")
        self.write(E + "/direction/AGENTS/epistemic-rules.md", RESP_FM)
        self.write(E + "/direction/AGENTS.md", RESP_FM)
        got = self.found()
        self.assertEqual(sorted({p for p, _ in got}), [E + "/direction/d.md"])
        self.assertEqual(len(got), 2)
        self.assertIn("direction/AGENTS/epistemic-rules.md", got[0][1])

    def test_strategy_attributes_required(self):
        self.write(E + "/strategy/q.md", FM)
        self.write(E + "/strategy/INDEX.md", "x\n")
        got = self.found()
        self.assertEqual([p for p, _ in got], [E + "/strategy/q.md"] * 2)
        self.assertIn("strategy/AGENTS/epistemic-rules.md", got[0][1])


if __name__ == "__main__":
    unittest.main()
