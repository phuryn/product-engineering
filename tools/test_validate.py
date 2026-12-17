"""Regression tests for the date check in SKILL.md files."""

import unittest

from validate import DATED


class DatePatternTest(unittest.TestCase):
    def test_dates_and_months(self):
        for text in ("2026-12-13", "2026-10", "_2026-12-13_", "_2026-12_", "`2026-12`", "2026/12/13"):
            with self.subTest(text=text):
                self.assertRegex(text, DATED)

    def test_versions_and_non_dates(self):
        for text in ("2.1.310", "0.169.0", "v12026-12", "20261213abc", "v2026-12", "2026-123", "2000/10s"):
            with self.subTest(text=text):
                self.assertNotRegex(text, DATED)


if __name__ == "__main__":
    unittest.main()
