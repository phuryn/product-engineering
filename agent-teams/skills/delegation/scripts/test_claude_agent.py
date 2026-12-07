#!/usr/bin/env python3
"""Check Windows shim arguments without starting Claude Code."""
import contextlib
import io
import subprocess
from types import SimpleNamespace
import unittest
from unittest import mock

import claude_agent


class BatchShimTests(unittest.TestCase):
    def build(self, binary, *, schema=None, model=None):
        args = SimpleNamespace(mcp=False, budget=None, max_turns=None, schema_text=schema)
        with mock.patch.object(claude_agent, "IS_WINDOWS", True):
            return claude_agent.build_command(binary, "consult", model, "high", None, [], args)

    def test_batch_shims_refuse_json_schema(self):
        for binary in ("claude.cmd", "claude.BAT"):
            with self.subTest(binary=binary), contextlib.redirect_stderr(io.StringIO()) as err:
                with self.assertRaises(SystemExit) as failure:
                    self.build(binary, schema='{"type": "object"}')
                self.assertEqual(failure.exception.code, 1)
                self.assertIn("install the native claude binary", err.getvalue())
                self.assertIn("drop --schema", err.getvalue())

    def test_batch_shim_checks_other_arguments(self):
        for char in '\r\n"%!^&|<>':
            with self.subTest(char=char), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    self.build("claude.cmd", model=f"test{char}model")

    def test_batch_shim_version_probe_checks_binary_path(self):
        with mock.patch.object(claude_agent, "IS_WINDOWS", True), \
                mock.patch.object(subprocess, "run") as run, contextlib.redirect_stderr(io.StringIO()):
            run.return_value.stdout = "2.1.259"
            with self.assertRaises(SystemExit):
                claude_agent.claude_version("C:/100%/claude.cmd")
            run.assert_not_called()

    def test_native_schema_and_safe_batch_arguments_pass(self):
        schema = '{"type": "object"}'
        self.assertEqual(self.build("claude.exe", schema=schema)[-2:], ["--json-schema", schema])
        self.assertEqual(self.build("claude.cmd", model="sonnet")[-2:], ["--model", "sonnet"])


if __name__ == "__main__":
    unittest.main()
