"""감사 한 번의 실행 동안 순회 결과와 폴더 목록을 기억하는 run_cache 시험.

블록 안에서는 처음 읽은 결과를 재사용하고, 블록을 나오면 다시 디스크를 읽어야 한다.
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _audit_core as core  # noqa: E402


class RunCacheTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / "a.md").write_text("x\n", encoding="utf-8")

    def test_walk_reused_inside_and_fresh_outside(self):
        with core.run_cache():
            first = core.walk_paths(self.root)
            (self.root / "b.md").write_text("x\n", encoding="utf-8")
            self.assertEqual(core.walk_paths(self.root), first)
        self.assertIn(self.root / "b.md", core.walk_paths(self.root))

    def test_walk_kept_apart_by_skip_dot(self):
        (self.root / ".hidden").mkdir()
        with core.run_cache():
            self.assertNotIn(self.root / ".hidden", core.walk_paths(self.root))
            self.assertIn(self.root / ".hidden", core.walk_paths(self.root, skip_dot=False))

    def test_returned_walk_is_a_copy(self):
        with core.run_cache():
            core.walk_paths(self.root).clear()
            self.assertEqual(core.walk_paths(self.root), [self.root / "a.md"])

    def test_link_target_reused_inside_and_fresh_outside(self):
        target = Path(os.path.abspath(self.root)) / "c.md"
        with core.run_cache():
            self.assertEqual(core.classify_target(self.root, target), "missing")
            target.write_text("x\n", encoding="utf-8")
            self.assertEqual(core.classify_target(self.root, target), "missing")
        self.assertEqual(core.classify_target(self.root, target), "exact")

    def test_run_audit_same_findings_as_uncached(self):
        import audit
        fm = "---\ndate created: 2026-01-01\ndate modified: 2026-01-01\ntags: [x]\n---\n"
        (self.root / "Docs").mkdir()
        (self.root / "Docs" / "Target.md").write_text(fm + "\n# 절\n", encoding="utf-8")
        (self.root / "a.md").write_text(
            fm + "\n[없음](missing.md) [대소문자](docs/target.md) [정상](Docs/Target.md)\n",
            encoding="utf-8")
        cached = [f.format() for f in audit.run_audit(self.root)]
        uncached = [f.format() for f in audit._run_checks(self.root)]
        self.assertEqual(cached, uncached)
        self.assertTrue(any("missing.md" in line for line in cached))
        self.assertTrue(any("docs/target.md" in line for line in cached))

    def test_cache_off_after_block_and_nested_keeps_outer(self):
        with core.run_cache():
            outer = core._run_cache
            with core.run_cache():
                self.assertIs(core._run_cache, outer)
            self.assertIs(core._run_cache, outer)
        self.assertIsNone(core._run_cache)


if __name__ == "__main__":
    unittest.main()
