"""Regression tests for the checks on dates and stories in skill files."""

import unittest

from validate import DATED, reference_stories


class DatePatternTest(unittest.TestCase):
    def test_dates_and_months(self):
        for text in ("2026-12-13", "2026-10", "_2026-12-13_", "_2026-12_", "`2026-12`", "2026/12/13"):
            with self.subTest(text=text):
                self.assertRegex(text, DATED)

    def test_versions_and_non_dates(self):
        for text in ("2.1.310", "0.169.0", "v12026-12", "20261213abc", "v2026-12", "2026-123", "2000/10s"):
            with self.subTest(text=text):
                self.assertNotRegex(text, DATED)


class ReferenceStoryTest(unittest.TestCase):
    TAIL = "x" * 110

    def test_a_long_story_is_found_on_its_line(self):
        for text in (f"(`2026-09-16`, a review round found {self.TAIL})", f"(2026-09-16: an owner (away) {self.TAIL})",
                     f"(`2026-09-16`, it failed (before calling `save()`) {self.TAIL})"):
            with self.subTest(text=text):
                self.assertEqual(reference_stories(f"**A rule.** One.\n**Another.** {text} More."), [(2, text)])

    def test_a_wrapped_story_is_found_and_a_blank_line_ends_it(self):
        half = "x" * 60
        self.assertEqual(reference_stories(f"One.\n(`2026-09-16`, {half}\n{half})"), [(2, f"(`2026-09-16`, {half}\n{half})")])
        self.assertEqual(reference_stories(f"(`2026-09-16`, {half}\n\n{half})"), [])
        self.assertEqual(reference_stories(f"(2026-09-16, ( {half}\n\n{half} ))"), [])

    def test_facts_and_short_notes_pass(self):
        for text in (f"(observed `2026-09-16`: {self.TAIL})", "(`2026-09-16`, seen once)", f"(`2026-09-16`) {self.TAIL}"):
            with self.subTest(text=text):
                self.assertEqual(reference_stories(text), [])


if __name__ == "__main__":
    unittest.main()
