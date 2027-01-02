"""Regression checks for check_budgets.py. Run with python -B tools/test_check_budgets.py."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "agent-harness/skills/agent-instructions/scripts/check_budgets.py"


class BudgetTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env["GIT_CEILING_DIRECTORIES"] = str(self.root.parent)

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, env=self.env, check=True, capture_output=True)

    def check(self, root, budgets, code=0, **env):
        (root / "budgets.json").write_text(json.dumps(budgets), encoding="utf-8")
        proc = subprocess.run([sys.executable, "-B", str(SCRIPT), "--root", str(root)], cwd=self.root,
                              env={**self.env, **env}, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
        return proc.stdout

    def test_only_indexed_files_count_even_in_a_subfolder(self):
        self.git("init")
        docs = self.root / "docs"
        docs.mkdir()
        (self.root / ".gitignore").write_text("CLAUDE.local.md\n")
        (docs / "CLAUDE.md").write_text("two words")
        self.git("add", "docs/CLAUDE.md")
        for name in ("CLAUDE.local.md", "CLAUDE.extra.md"):
            (docs / name).write_text("over the limit")
        self.assertIn("docs/CLAUDE.md", self.check(self.root, {"docs/CLAUDE*.md": 2}))
        out = self.check(docs, {"CLAUDE*.md": 1}, 1, GIT_DIR=str(self.root / ".git"),
                         GIT_INDEX_FILE=str(self.root / "other-index"))
        self.assertIn("OVER", out)
        self.assertNotIn("local", out)
        self.assertNotIn("extra", out)
        self.assertIn("git doesn't track", self.check(docs, {"CLAUDE.extra.md": 9}, 1))

    def test_a_git_failure_is_reported_not_ignored(self):
        self.git("init")
        (self.root / "AGENTS.md").write_text("one")
        (self.root / ".git/index").write_text("broken")
        self.check(self.root, {"*.md": 1}, 1)

    def test_staged_checkout_in_an_ignored_directory(self):
        self.git("init")
        (self.root / ".gitignore").write_text("staged/\n")
        staged = self.root / "staged"
        staged.mkdir()
        (staged / "AGENTS.md").write_text("one")
        self.assertIn("AGENTS.md", self.check(staged, {"*.md": 1}, GIT_DIR=str(self.root / ".git"),
                                             GIT_INDEX_FILE=str(self.root / ".git/index")))

    def test_empty_config_passes_but_unmatched_keys_fail(self):
        self.assertIn("nothing to check", self.check(self.root, {}))
        (self.root / "AGENTS.md").write_text("one")
        self.assertIn("AGENTS.md", self.check(self.root, {"*.md": 1}))
        self.assertIn("no file matches", self.check(self.root, {"*.md": 1, "other.md": 1}, 1))
        self.git("init")
        self.assertIn("no tracked file matches", self.check(self.root, {"*.md": 1}, 1))


if __name__ == "__main__":
    unittest.main()
