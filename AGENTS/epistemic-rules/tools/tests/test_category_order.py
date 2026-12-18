"""근거 링크의 범주 순서 검사(항목 33)와 전략 문서의 자리, 속성 검사(항목 18) 시험."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from _audit_core import WARNING  # noqa: E402
from audit import run_audit  # noqa: E402
from audit_frontmatter import check_strategy_fields  # noqa: E402
from audit_links import check_category_order  # noqa: E402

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
                    E + "/strategy/direction/d.md", "reference/r.md"):
            self.write(rel, FM)
        self.write(E + "/strategy/response/p.md", RESP_FM)

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")


class CategoryOrderTest(Base):
    def found(self):
        return [(f.severity, f.path, f.message) for f in check_category_order(self.root)]

    def know(self, body):
        self.write(KNOW, FM + body)

    def test_backward_ref_warns(self):
        self.know("- ref: [s.md](../specification/s.md)\n")
        got = self.found()
        self.assertEqual(len(got), 1, got)
        self.assertEqual(got[0][:2], (WARNING, KNOW))
        self.assertIn("(knowledge -> specification)", got[0][2])

    def test_backward_sub_in_paren_warns(self):
        self.know("근거다 (sub: [p.md](../strategy/response/p.md)).\n")
        self.assertEqual(len(self.found()), 1)

    def test_forward_ref_clean(self):
        self.write(E + "/specification/s.md", FM + "ref: [k.md](../knowledge/k.md)\n")
        self.know("")
        self.assertEqual(self.found(), [])

    def test_direction_to_response_warns(self):
        self.write(E + "/strategy/direction/d.md",
                   FM + "ref: [p.md](../response/p.md)\n")
        got = self.found()
        self.assertEqual(len(got), 1, got)
        self.assertIn("(strategy/direction -> strategy/response)", got[0][2])

    def test_direction_folder_link_is_direction_rank(self):
        # 끝 슬래시가 떨어진 지향 폴더 경로도 지향 자리라 같은 자리 안의 링크다.
        self.write(E + "/strategy/direction/d.md", FM + "ref: [direction/](./)\nref: [up](../direction/)\n")
        self.assertEqual(self.found(), [])

    def test_strategy_direct_doc_is_response_rank(self):
        # 직속 문서는 대응안 자리라 지향을 가리키면 순서에 맞고 명세를 가리키면 거스른다.
        self.write(E + "/strategy/old.md",
                   FM + "ref: [d.md](direction/d.md)\nref: [s.md](../specification/s.md)\n")
        got = self.found()
        self.assertEqual(len(got), 1, got)
        self.assertIn("(strategy/response -> specification)", got[0][2])

    def test_ontology_target_exempt(self):
        self.know("ref: [o.md](../ontology/o.md)\n")
        self.assertEqual(self.found(), [])

    def test_reference_target_exempt(self):
        self.write(E + "/ontology/o.md", FM + "ref: [r.md](../../reference/r.md)\n")
        self.assertEqual(self.found(), [])

    def test_see_exempt(self):
        self.know("see: [s.md](../specification/s.md)\n(see: [s.md](../specification/s.md))\n")
        self.assertEqual(self.found(), [])

    def test_unmarked_after_closed_paren_exempt(self):
        self.know("(ref: [k.md](k.md)) 그리고 [s.md](../specification/s.md)\n")
        self.assertEqual(self.found(), [])

    def test_comma_list_all_marked(self):
        self.know("ref: [d.md](../strategy/direction/d.md), [s.md](../specification/s.md)\n")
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
        self.write(E + "/strategy/direction.md", FM + "ref: [s.md](../specification/s.md)\n")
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


class StrategyPlacementTest(Base):
    def found(self):
        return [(f.path, f.message) for f in check_strategy_fields(self.root)]

    def test_clean_layout(self):
        for name in ("direction.md", "response.md", "AGENTS.md", "CLAUDE.md", "INDEX.md"):
            self.write(E + "/strategy/" + name, FM)
        self.assertEqual(self.found(), [])

    def test_direct_decision_doc_warns(self):
        self.write(E + "/strategy/old.md", RESP_FM)
        got = self.found()
        self.assertEqual([p for p, _ in got], [E + "/strategy/old.md"])
        self.assertIn("direction/", got[0][1])

    def test_direction_attributes_warn(self):
        self.write(E + "/strategy/direction/d.md", RESP_FM)
        self.write(E + "/strategy/direction/sub/x.md", FM + "")
        self.write(E + "/strategy/direction/AGENTS/epistemic-rules.md", RESP_FM)
        self.write(E + "/strategy/direction/AGENTS.md", RESP_FM)
        got = self.found()
        self.assertEqual(sorted({p for p, _ in got}), [E + "/strategy/direction/d.md"])
        self.assertEqual(len(got), 2)

    def test_response_attributes_required(self):
        self.write(E + "/strategy/response/q.md", FM)
        self.write(E + "/strategy/response/INDEX.md", "x\n")
        self.write(E + "/strategy/response/AGENTS.md", FM)
        got = self.found()
        self.assertEqual([p for p, _ in got], [E + "/strategy/response/q.md"] * 2)


if __name__ == "__main__":
    unittest.main()
