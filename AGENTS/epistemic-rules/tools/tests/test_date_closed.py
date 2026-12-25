"""히스토리 문서의 판정과 그것을 쓰는 검사(항목 2, 3, 4)의 시험."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from audit_content import check_size, check_temporality_mix  # noqa: E402
from audit_frontmatter import check_front_matter  # noqa: E402

FM = "---\ndate created: 2026-01-01\ndate modified: 2026-01-01\n{closed}tags: [x]\n---\n\n# t\n"


class DateClosedTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def closed_findings(self, rel, closed=True):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(FM.format(closed="date closed: 2026-01-02\n" if closed else ""), encoding="utf-8")
        return [f for f in check_front_matter(self.root)
                if f.path == rel and "date closed" in f.message and "종결 개념" in f.message]

    def test_dated_file(self):
        self.assertEqual(self.closed_findings("s/2026-01-01 사안.md"), [])

    def test_child_of_dated_folder(self):
        # 날짜 프리픽스 문서를 나눈 하위 문서는 날짜 폴더 아래 프리픽스 없이 둔다.
        self.assertEqual(self.closed_findings("s/2026-01-01 사안/세부.md"), [])
        self.assertEqual(self.closed_findings("s/2026-01-01 사안/a/세부.md"), [])

    def test_current_document_violation(self):
        self.assertEqual(len(self.closed_findings("s/현재.md")), 1)
        self.assertEqual(len(self.closed_findings("s/폴더/현재.md")), 1)

    def test_descriptor_in_dated_folder_violation(self):
        self.assertEqual(len(self.closed_findings("s/2026-01-01 사안/AGENTS.md")), 1)


class HistoryLimitTest(unittest.TestCase):
    """분량(항목 2)과 시간성 혼합(항목 3) 경고가 날짜 폴더의 하위 문서에 나지 않는지 본다."""

    BODY = FM.format(closed="") + "- 2026-01-01 기록\n" * 6 + "가" * 6000 + "\n"

    def warned(self, rel, root="ws"):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / root
            path = base / rel
            path.parent.mkdir(parents=True)
            path.write_text(self.BODY, encoding="utf-8")
            return [f.category for f in check_size(base) + check_temporality_mix(base)]

    def test_history_documents_pass(self):
        for rel in ("s/2026-01-01 사안.md", "s/2026-01-01 사안/세부.md", "s/2026-01-01 사안/a/세부.md"):
            with self.subTest(rel):
                self.assertEqual(self.warned(rel), [])

    def test_current_documents_warned(self):
        for rel in ("s/현재.md", "s/2026-01-01 사안/AGENTS.md", "s/2026-01-01 사안/AGENTS/규칙.md"):
            with self.subTest(rel):
                self.assertEqual(self.warned(rel), ["size", "temporality"])

    def test_folders_above_root_ignored(self):
        self.assertEqual(self.warned("s/현재.md", "2026-01-01 작업/ws"), ["size", "temporality"])


if __name__ == "__main__":
    unittest.main()
