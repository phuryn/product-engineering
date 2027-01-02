#!/usr/bin/env python3
"""Regression checks for review.py, without starting a reviewer.

Run with `python -B tools/test_review.py`.
"""

from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "ai-shipping/skills/independent-review/scripts/review.py"
spec = importlib.util.spec_from_file_location("review", SCRIPT)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


class ReviewerSelectionTests(unittest.TestCase):
    def test_auto_picks_the_first_installed_reviewer(self):
        for codex, claude, grok, expected in (
            ("codex-bin", "claude-bin", "grok-bin", ("codex", "codex-bin")),
            (None, "claude-bin", "grok-bin", ("claude", "claude-bin")),
            (None, None, "grok-bin", ("grok", "grok-bin")),
        ):
            with self.subTest(expected=expected), \
                    mock.patch.object(review, "find_codex_bin", return_value=codex), \
                    mock.patch.object(review, "find_claude_bin", return_value=claude), \
                    mock.patch.object(review, "find_grok_bin", return_value=grok):
                self.assertEqual(review.pick_reviewer("auto"), expected)

    def test_claude_out_of_usage_suggests_grok_so_codex_and_claude_never_loop(self):
        with mock.patch.object(sys, "argv", [str(SCRIPT), "--reviewer", "claude"]), \
                mock.patch.object(review, "find_codex_bin", return_value="codex-bin"), \
                mock.patch.object(review, "find_grok_bin", return_value="grok-bin"), \
                contextlib.redirect_stderr(io.StringIO()) as errors:
            with self.assertRaises(SystemExit) as failure:
                review.out_of_usage("claude", "usage balance exhausted")
            self.assertEqual(failure.exception.code, 3)
            self.assertIn("next installed reviewer, grok", errors.getvalue())
            self.assertIn("--reviewer grok", errors.getvalue())


class EffortCeilingTests(unittest.TestCase):
    def test_a_claude_round_takes_the_requested_effort_and_defaults_to_xhigh(self):
        with tempfile.TemporaryDirectory() as folder:
            brief = Path(folder) / "brief.md"
            brief.write_text("Review the synthetic subject.", encoding="utf-8")
            for extra, expected in (([], "xhigh"), (["--effort", "high"], "high")):
                argv = [str(SCRIPT), "--reviewer", "claude", "--cwd", folder, "--brief", str(brief), "--dry-run", *extra]
                with self.subTest(expected=expected), mock.patch.object(sys, "argv", argv), \
                        mock.patch.object(review, "pick_reviewer", return_value=("claude", "claude-bin")), \
                        mock.patch.object(review, "require_flags"), \
                        mock.patch.object(review, "git_dir", return_value=Path(folder)), \
                        contextlib.redirect_stderr(io.StringIO()), \
                        contextlib.redirect_stdout(io.StringIO()) as output:
                    review.main()
                    self.assertIn(f"--effort {expected} ", output.getvalue())

    def test_a_claude_round_that_would_bill_an_api_key_says_so(self):
        with tempfile.TemporaryDirectory() as folder:
            brief = Path(folder) / "brief.md"
            brief.write_text("Review the synthetic subject.", encoding="utf-8")
            argv = [str(SCRIPT), "--reviewer", "claude", "--cwd", folder, "--brief", str(brief), "--dry-run"]
            for key in ("", "synthetic-key"):
                with self.subTest(key=key), mock.patch.object(sys, "argv", argv), \
                        mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": key}), \
                        mock.patch.object(review, "pick_reviewer", return_value=("claude", "claude-bin")), \
                        mock.patch.object(review, "require_flags"), \
                        mock.patch.object(review, "git_dir", return_value=Path(folder)), \
                        contextlib.redirect_stderr(io.StringIO()) as errors, \
                        contextlib.redirect_stdout(io.StringIO()):
                    review.main()
                    self.assertEqual("bills that key per token" in errors.getvalue(), bool(key))
                    self.assertNotIn("synthetic-key", errors.getvalue())

    def test_max_is_refused(self):
        with mock.patch.object(sys, "argv", [str(SCRIPT), "--effort", "max", "--check"]), \
                contextlib.redirect_stderr(io.StringIO()) as errors:
            with self.assertRaises(SystemExit) as failure:
                review.main()
            self.assertEqual(failure.exception.code, 2)
            self.assertIn("invalid choice: 'max'", errors.getvalue())


class ClaudeEventTests(unittest.TestCase):
    ANSWER = {"type": "assistant", "message": {"model": "model-a", "content": []}}
    RESULT = {"type": "result", "subtype": "success", "stop_reason": "end_turn", "result": "A long report. " * 80}

    def round(self, *events, exit_code=0, extra=()):
        with tempfile.TemporaryDirectory() as folder:
            brief, out = Path(folder) / "brief.md", Path(folder) / "report.md"
            brief.write_text("Review the synthetic subject.", encoding="utf-8")
            argv = [str(SCRIPT), "--reviewer", "claude", "--cwd", folder, "--brief", str(brief), "--out", str(out), *extra]
            top = subprocess.CompletedProcess(["git"], 0, stdout="", stderr="")
            answer = subprocess.CompletedProcess(["claude-bin"], exit_code,
                                                 stdout="\n".join(json.dumps(e) for e in events), stderr="")
            with mock.patch.object(sys, "argv", argv), \
                    mock.patch.object(review, "pick_reviewer", return_value=("claude", "claude-bin")), \
                    mock.patch.object(review, "require_flags"), \
                    mock.patch.object(review, "git_dir", return_value=Path(folder)), \
                    mock.patch.object(review.subprocess, "run", side_effect=[top, answer]), \
                    contextlib.redirect_stderr(io.StringIO()) as errors, \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                try:
                    review.main()
                    code = 0
                except SystemExit as stop:
                    code = stop.code
            return code, output.getvalue(), errors.getvalue(), out.read_text(encoding="utf-8")

    def test_the_report_is_the_result_text_and_the_model_is_named(self):
        code, output, errors, saved = self.round(self.ANSWER, self.RESULT)
        self.assertEqual(code, 0)
        self.assertEqual(saved, self.RESULT["result"])
        self.assertNotIn('"type"', output)
        self.assertIn("answered by model-a\n", errors)

    def test_a_round_moved_to_another_model_says_so(self):
        code, _, errors, _ = self.round(
            self.ANSWER, {"type": "system", "subtype": "model_refusal_fallback", "original_model": "model-a",
                          "fallback_model": "model-b"},
            {"type": "assistant", "message": {"model": "model-b", "content": []}}, self.RESULT)
        self.assertEqual(code, 0)
        self.assertIn("answered by model-a, then model-b", errors)
        self.assertIn("moved the round to model-b", errors)

    def test_a_refused_round_fails_however_long_its_text(self):
        for events in ((self.ANSWER, {**self.RESULT, "stop_reason": "refusal"}),
                       ({"type": "system", "subtype": "model_refusal_no_fallback", "original_model": "model-a"}, self.RESULT),
                       (self.ANSWER, {"type": "user", "message": {"content": "x" * 2000}})):
            with self.subTest(events=events[-1]["type"]):
                code, _, errors, _ = self.round(*events)
                self.assertEqual(code, 2)
                self.assertIn("FAILED ROUND", errors)

    def test_a_round_without_a_result_never_shows_what_the_reviewer_read(self):
        read = {"type": "user", "message": {"content": "SYNTHETIC-SECRET " * 100}}
        for events, exit_code, want in (((self.ANSWER, read), 0, 2), ((self.ANSWER, read), 1, 1), ((), 0, 2)):
            with self.subTest(events=len(events), exit_code=exit_code):
                code, output, errors, saved = self.round(*events, exit_code=exit_code, extra=("--allow-short",))
                self.assertEqual(code, want)
                self.assertNotIn("SYNTHETIC-SECRET", output + errors + saved)
                self.assertIn("sent no result", errors)

    def test_an_error_result_fails_however_long_its_text(self):
        for result in ({**self.RESULT, "is_error": True},
                       {"type": "result", "subtype": "error_during_execution", "errors": ["detail " * 300]}):
            with self.subTest(subtype=result["subtype"]):
                code, _, errors, _ = self.round(self.ANSWER, result, extra=("--allow-short",))
                self.assertEqual(code, 2)
                self.assertIn("FAILED ROUND", errors)

    def test_an_empty_report_fails_even_when_short_is_allowed(self):
        code, _, errors, _ = self.round(self.ANSWER, {**self.RESULT, "result": " \n"}, extra=("--allow-short",))
        self.assertEqual(code, 2)
        self.assertIn("empty report", errors)

    def test_a_short_finding_that_quotes_a_limit_is_not_out_of_usage(self):
        for text in ("app.py:3 shows You've hit your upload limit.", "app.py:3 shows You've hit your session limit."):
            with self.subTest(text=text):
                code, _, _, _ = self.round(self.ANSWER, {**self.RESULT, "result": text}, extra=("--allow-short",))
                self.assertEqual(code, 0)

    def test_a_limit_without_a_result_still_offers_the_next_reviewer(self):
        limit = {"type": "assistant", "error": "rate_limit", "message": {
            "model": "<synthetic>", "content": [{"type": "text", "text": "You've hit your weekly limit"}]}}
        with mock.patch.object(review, "find_codex_bin", return_value=None), \
                mock.patch.object(review, "find_grok_bin", return_value=None):
            result = {"type": "result", "subtype": "error_during_execution",
                      "is_error": True, "errors": ["request failed"]}
            generic = {"type": "assistant", "error": "unknown", "message": {
                "model": "<synthetic>", "content": [{"type": "text", "text": "API Error: request failed"}]}}
            for events in ((limit,), (limit, result), (limit, generic, result)):
                with self.subTest(events=len(events)):
                    code, _, errors, _ = self.round(*events, exit_code=1)
                    self.assertEqual(code, 3)
                    self.assertIn("out of usage", errors)

    def test_out_of_usage_still_reads_the_result_text(self):
        for exit_code in (0, 1):
            with self.subTest(exit_code=exit_code), \
                    mock.patch.object(review, "find_codex_bin", return_value=None), \
                    mock.patch.object(review, "find_grok_bin", return_value=None):
                code, _, errors, _ = self.round({"type": "result", "subtype": "success", "is_error": True, "result":
                                                 "You've hit your session limit · resets 3:45pm"}, exit_code=exit_code)
                self.assertEqual(code, 3)
                self.assertIn("out of usage", errors)


class GrokIsolationTests(unittest.TestCase):
    def run_with_inspection(self, inspection, refused=None):
        with tempfile.TemporaryDirectory() as folder:
            brief = Path(folder) / "brief.md"
            brief.write_text("Review the synthetic subject.", encoding="utf-8")
            argv = [str(SCRIPT), "--reviewer", "grok", "--cwd", folder, "--brief", str(brief), "--allow-short"]
            top = subprocess.CompletedProcess(["git"], 0, stdout="", stderr="")
            answer = subprocess.CompletedProcess(["grok-bin"], 0, stdout="Synthetic report.", stderr="")
            with mock.patch.object(sys, "argv", argv), \
                    mock.patch.object(review, "pick_reviewer", return_value=("grok", "grok-bin")), \
                    mock.patch.object(review, "require_flags"), \
                    mock.patch.object(review, "git_dir", return_value=Path(folder)), \
                    mock.patch.object(review.subprocess, "run", side_effect=[top, inspection, answer]) as run, \
                    contextlib.redirect_stderr(io.StringIO()) as errors, \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                if refused:
                    with self.assertRaises(SystemExit) as failure:
                        review.main()
                    self.assertTrue(failure.exception.code)
                    self.assertIn(refused, str(failure.exception.code))
                    self.assertNotIn("secret", str(failure.exception.code))
                    self.assertEqual(run.call_count, 2)
                else:
                    review.main()
                    self.assertEqual(run.call_count, 3)
                    self.assertIn("Synthetic report.", output.getvalue())
                    self.assertIn("hooks: none; plugins: none", errors.getvalue())
                self.assertEqual(run.call_args_list[1].args[0], ["grok-bin", "inspect", "--json"])
                for call in run.call_args_list[1:]:  # an empty home, where Grok finds no installed plugin
                    env = call.kwargs["env"]
                    self.assertEqual(env["HOME"], env["USERPROFILE"])
                    self.assertEqual(list(Path(env["HOME"]).iterdir()), [])
                    self.assertEqual(env["GROK_HOME"], os.environ.get("GROK_HOME") or str(Path.home() / ".grok"))

    def test_grok_refuses_active_or_unverified_hooks_and_plugins(self):
        for document, exit_code, refused in (
            ({"hooks": [{"event": "SessionStart"}], "plugins": []}, 0, "hooks"),
            ({"hooks": [], "plugins": [{"name": "example", "compatibilityStatus": "enabled"}]}, 0, "plugins"),
            ({"hooks": [], "plugins": []}, 1, "grok inspect"),
            ([], 0, "grok inspect"),
            ({}, 0, "grok inspect"),
        ):
            with self.subTest(document=document, exit_code=exit_code):
                result = subprocess.CompletedProcess(["grok-bin", "inspect"], exit_code,
                                                     stdout=json.dumps(document), stderr="")
                self.run_with_inspection(result, refused)

    # As Grok 1.0.116 lists them: a hook carries no "disabled" mark even when its compatibility cell is off.
    @staticmethod
    def listed(folder, kind="project", enabled=False, plugins=()):
        cells = [{"vendor": vendor, "surface": "hooks", "enabled": enabled} for vendor in ("claude", "cursor")]
        source = {"type": kind, "path": folder, **({"plugin_name": "example"} if kind == "plugin" else {})}
        return {"hooks": [{"event": "session_start", "target": "run --token secret", "source": source}],
                "plugins": list(plugins), "externalCompat": {"cells": cells}}

    def test_grok_refuses_listed_hooks_that_would_run(self):
        for document, named in (
            (self.listed("C:\\repo\\.grok\\hooks"), "C:\\repo\\.grok\\hooks"),
            (self.listed("/repo/.claude", enabled=True), "/repo/.claude"),
            (self.listed("/home/me/.claude", kind="plugin"), "example"),
            ({"hooks": [], "plugins": [{"name": "example", "enabled": True}]}, "example"),
        ):
            with self.subTest(document=document):
                result = subprocess.CompletedProcess(["grok-bin"], 0, stdout=json.dumps(document), stderr="")
                self.run_with_inspection(result, named)

    def test_grok_runs_when_listed_hooks_are_switched_off(self):
        for folder, kind in (("C:\\repo\\.claude", "project"), ("/repo/packages/app/.cursor/", "project"),
                             ("/home/me/.claude", "user")):
            with self.subTest(folder=folder):
                document = self.listed(folder, kind, plugins=[{"name": "example", "enabled": False}])
                self.run_with_inspection(
                    subprocess.CompletedProcess(["grok-bin"], 0, stdout=json.dumps(document), stderr=""))

    def test_grok_runs_when_inspection_confirms_hooks_and_plugins_are_disabled(self):
        disabled = {"compatibilityStatus": "disabled"}
        result = subprocess.CompletedProcess(["grok-bin", "inspect"], 0,
                                             stdout=json.dumps({"hooks": [disabled], "plugins": [disabled]}), stderr="")
        self.run_with_inspection(result)


class WindowsSandboxTests(unittest.TestCase):
    def setUp(self):
        # Supply config bytes without touching the user's files or starting a CLI.
        env = mock.patch.dict(os.environ, {"CODEX_HOME": str(ROOT / "review-test-config")})
        env.start()
        self.addCleanup(env.stop)
        config = mock.patch.object(review.Path, "read_text", side_effect=FileNotFoundError("test config"))
        self.read_config = config.start()
        self.addCleanup(config.stop)
        windows = mock.patch.object(review.platform, "system", return_value="Windows")
        windows.start()
        self.addCleanup(windows.stop)

    def set_config(self, contents):
        self.read_config.side_effect = FileNotFoundError("test config") if contents is None else None
        self.read_config.return_value = contents

    def command(self, override=None):
        return review.build_codex_command("codex", argparse.Namespace(
            windows_sandbox=override, model="test-model", effort="xhigh", cwd_resolved=ROOT))

    def test_default_uses_config_and_keeps_read_only(self):
        for mode in ("elevated", "unelevated"):
            with self.subTest(mode=mode):
                self.set_config(f'[windows]\nsandbox = "{mode}"\n')
                command = self.command()
                self.assertIn(f'windows.sandbox="{mode}"', command)
                self.assertEqual(command[command.index("-s") + 1], "read-only")

    def test_override_wins_over_config_in_both_directions(self):
        for configured, override in (("elevated", "unelevated"), ("unelevated", "elevated")):
            with self.subTest(override=override):
                self.set_config(f'[windows]\nsandbox = "{configured}"\n')
                command = self.command(override)
                self.assertIn(f'windows.sandbox="{override}"', command)
                self.assertNotIn(f'windows.sandbox="{configured}"', command)

    def test_override_does_not_need_readable_or_valid_config(self):
        for contents in (None, '[windows]\nsandbox = "unsupported"\n'):
            with self.subTest(contents=contents):
                self.set_config(contents)
                self.assertIn('windows.sandbox="unelevated"', self.command("unelevated"))
                self.read_config.assert_not_called()

    def test_missing_or_ambiguous_config_still_fails_without_override(self):
        for contents in (None, '[windows]\nsandbox = "unsupported"\n',
                         '[windows]\nsandbox = "elevated"\nsandbox = "unelevated"\n'):
            with self.subTest(contents=contents):
                self.set_config(contents)
                with self.assertRaises(SystemExit):
                    self.command()

    def test_invalid_flag_fails_before_looking_for_a_reviewer(self):
        with mock.patch.object(sys, "argv", [str(SCRIPT), "--check", "--windows-sandbox", "unsafe"]), \
                mock.patch.object(review, "pick_reviewer") as pick, \
                contextlib.redirect_stderr(io.StringIO()) as errors:
            with self.assertRaises(SystemExit) as failure:
                review.main()
            self.assertEqual(failure.exception.code, 2)
            self.assertIn("invalid choice", errors.getvalue())
            pick.assert_not_called()

    def test_check_prints_the_selected_mode_and_its_source(self):
        self.set_config('[windows]\nsandbox = "elevated"\n')
        flags = {"--json", "--disable", "--ephemeral", "--ignore-user-config", "--ignore-rules",
                 "--sandbox", "--model", "--config", "--cd"}
        for extra, mode, source in (([], "elevated", "restored from user config"),
                                    (["--windows-sandbox", "unelevated"], "unelevated", "from --windows-sandbox")):
            with self.subTest(extra=extra), \
                    mock.patch.object(sys, "argv", [str(SCRIPT), "--check", *extra]), \
                    mock.patch.object(review, "pick_reviewer", return_value=("codex", "codex")), \
                    mock.patch.object(review, "supported_flags", return_value=flags), \
                    mock.patch.object(review, "warn_codex_administrator_files"), \
                    mock.patch.object(review, "missing_codex_features", return_value=[]), \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                review.main()
                self.assertIn(f"Windows sandbox mode {source}: {mode}", output.getvalue())
                self.assertIn(f'windows.sandbox=', output.getvalue())

    def test_non_windows_command_does_not_read_windows_config(self):
        with mock.patch.object(review.platform, "system", return_value="Linux"), \
                mock.patch.object(review, "windows_sandbox_mode") as mode:
            command = self.command("unelevated")
            mode.assert_not_called()
            self.assertFalse(any("windows.sandbox" in arg for arg in command))


class GitRepo(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cwd = Path(temp.name).resolve()
        self.git("init", "-q")
        self.commit("baseline")

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                               "-c", "commit.gpgsign=false", *args], cwd=self.cwd, check=True,
                              capture_output=True, text=True, encoding="utf-8").stdout

    def write(self, name, content):
        path = self.cwd / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content + "\n", encoding="utf-8")

    def commit(self, message):
        self.git("add", ".")
        self.git("commit", "-q", "--allow-empty", "-m", message)

    def subject(self, rng, **options):
        path, _ = review.write_subject(self.cwd, rng, **options)
        return path, path.read_text(encoding="utf-8")


class LinuxSandboxTests(GitRepo):
    FLAG = "--codex-without-sandbox"
    REPORT = "I read the subject and checked the changes. " * 25
    EVENTS = "\n".join(json.dumps(e) for e in (
        {"type": "item.completed", "item": {"type": "command_execution", "status": "completed", "exit_code": 0}},
        {"type": "item.completed", "item": {"type": "agent_message", "text": REPORT}},
        {"type": "turn.completed"},
    ))

    def run_review(self, *extra, probe=None, system="Linux", reviewer="codex", change=None, exit_code=0, stderr=""):
        self.write("brief.md", "Review the changes.")
        self.out = self.cwd / "report.md"
        argv = [str(SCRIPT), "--brief", str(self.cwd / "brief.md"), "--cwd", str(self.cwd),
                "--out", str(self.out), "--reviewer", reviewer, "--model=test-model", *extra]
        self.probes, self.commands = [], []
        real_run = subprocess.run

        def run(cmd, **kwargs):
            if cmd[0] == "git":
                return real_run(cmd, **kwargs)
            if cmd[1] == "sandbox":
                self.assertEqual(cmd, ["codex-bin", "sandbox", "--", "/bin/echo", "ok"])
                self.assertEqual(kwargs["timeout"], 30)
                self.probes.append(cmd)
                if isinstance(probe, Exception):
                    raise probe
                return probe or subprocess.CompletedProcess(cmd, 1, "", "Command denied by sandbox")
            self.commands.append(cmd)
            self.prompt = kwargs["input"]
            if change:
                change()
            if exit_code == "timeout":
                raise subprocess.TimeoutExpired(cmd, 60, output=self.EVENTS.encode())
            return subprocess.CompletedProcess(cmd, exit_code, self.EVENTS, stderr)

        with mock.patch.object(sys, "argv", argv), \
                mock.patch.object(review.platform, "system", return_value=system), \
                mock.patch.object(review, "pick_reviewer", return_value=(reviewer, reviewer + "-bin")), \
                mock.patch.object(review, "find_claude_bin", return_value="claude-bin"), \
                mock.patch.object(review, "supported_flags", return_value=mock.MagicMock(__contains__=lambda *a: True)), \
                mock.patch.object(review, "warn_codex_administrator_files"), \
                mock.patch.object(review, "missing_codex_features", return_value=[]), \
                mock.patch.object(review.subprocess, "run", side_effect=run), \
                contextlib.redirect_stderr(io.StringIO()) as errors, contextlib.redirect_stdout(io.StringIO()) as output:
            try:
                review.main()
                code = 0
            except SystemExit as stop:
                code = stop.code
        self.stdout, self.stderr = output.getvalue(), errors.getvalue()
        return code

    def test_failure_stops_before_writing_the_subject_and_gives_the_usage_rerun(self):
        for probe, reason in ((subprocess.CompletedProcess([], 1, "ok", "denied"), "denied"),
                              (subprocess.CompletedProcess([], 0, "not ok", "ok"), "stdout"),
                              (subprocess.TimeoutExpired("sandbox", 30), "30"), (OSError("cannot start"), "cannot start")):
            with self.subTest(reason=reason):
                self.assertEqual(self.run_review("--subject", "HEAD", probe=probe), 3)
                self.assertEqual(self.commands, [])
                self.assertFalse(list((self.cwd / ".git").glob("review-*")))
                for phrase in (reason, "did not run", "not a clean round", "bwrap-userns-restrict", "AppArmor",
                               "container", self.FLAG, "next installed reviewer, claude", "--reviewer claude"):
                    self.assertIn(phrase, self.stderr)
                self.assertNotIn("--model=test-model", self.stderr)

    def test_sandbox_reason_skips_warnings(self):
        probe = subprocess.CompletedProcess([], 1, "", "WARNING: config\ndenied\nWarning: config")
        self.assertEqual(self.run_review(probe=probe), 3)
        self.assertIn("exit 1 denied", self.stderr)
        self.assertNotIn("Warning: config", self.stderr)

    def test_usage_and_sandbox_failures_print_the_same_rerun_without_codex_options(self):
        self.assertEqual(self.run_review(), 3)
        rerun = self.stderr[self.stderr.index("  Rerun the round"):]
        self.assertEqual(self.run_review(self.FLAG, exit_code=1, stderr="usage balance exhausted"), 3)
        self.assertIn("codex answered that its account is out of usage", self.stderr)
        self.assertTrue(self.stderr.endswith(rerun))
        self.assertNotIn(self.FLAG, rerun)

    def test_working_sandbox_stays_read_only_even_with_flag(self):
        for flags in ((), (self.FLAG,)):
            self.assertEqual(self.run_review(*flags, probe=subprocess.CompletedProcess([], 0, "ok\n", "")), 0)
            self.assertEqual(len(self.probes), 1)
            self.assertIn("-s read-only", " ".join(self.commands[0]))
            self.assertIn("You have read-only tools", self.prompt)
            self.assertEqual(self.stdout, self.REPORT + "\n")
            if flags:
                self.assertIn("needed", self.stderr)

    def test_check_reports_the_actual_mode(self):
        self.assertEqual(self.run_review("--check"), 3)
        self.assertIn("failed", self.stdout)
        self.assertEqual(self.run_review("--check", self.FLAG), 0)
        self.assertIn("failed", self.stdout)
        self.assertIn("-s danger-full-access", self.stdout)
        self.assertNotIn("read-only shell", self.stdout)
        self.assertEqual(self.run_review("--check", probe=subprocess.CompletedProcess([], 0, "ok\n", "")), 0)
        self.assertIn("sandbox check found no problem", self.stdout)
        self.assertIn("-s read-only", self.stdout)
        self.assertEqual(self.commands, [])

    def test_no_check_and_no_override_for_other_systems_or_reviewers(self):
        for system, reviewer in (("Windows", "codex"), ("Darwin", "codex"), ("Linux", "claude")):
            with self.subTest(system=system, reviewer=reviewer):
                args = ["--check", "--windows-sandbox", "elevated"]
                self.assertEqual(self.run_review(*args, system=system, reviewer=reviewer), 0)
                self.assertEqual(self.probes, [])
                self.assertEqual(self.run_review(*args, self.FLAG, system=system, reviewer=reviewer), 1)
                self.assertEqual(self.probes, [])

    def test_only_the_full_flag_allows_an_unsandboxed_round(self):
        self.assertEqual(self.run_review("--codex-without"), 1)
        self.assertEqual(self.commands, [])

    def test_notice_does_not_count_toward_the_report_floor(self):
        self.assertEqual(self.run_review(self.FLAG, "--min-chars", str(len(self.REPORT) + 1)), 2)
        self.assertIn("below --min-chars", self.stderr)

    def test_without_sandbox_compares_before_writing_report_and_skips_ignored_files(self):
        self.write(".gitignore", "ignored")
        self.assertEqual(self.run_review(self.FLAG, "--subject", "HEAD", change=lambda: self.write("ignored", "x")), 0)
        self.assertEqual(len(self.probes), 1)
        cmd = self.commands[0]
        expected = review.CODEX_REVIEW_FLAGS.copy()
        expected[expected.index("-s") + 1] = "danger-full-access"
        self.assertEqual(cmd[1:1 + len(expected)], expected)
        self.assertNotIn("read-only", cmd)
        self.assertIn("Command denied by sandbox", self.stderr)
        self.assertNotIn("read-only tools", self.prompt)
        self.assertNotIn("read-only shell", self.stderr)
        line, report = self.out.read_text(encoding="utf-8").split("\n", 1)
        for phrase in ("without Codex's sandbox", "read-only", "before and after"):
            self.assertIn(phrase, line)
        self.assertEqual(report, self.REPORT)
        self.assertEqual(self.stdout, line + "\n" + report + "\n")

    def test_changed_files_fail_even_when_git_status_stays_the_same(self):
        self.write("tracked", "first")
        self.commit("add tracked file")
        self.write("tracked", "dirty")
        for i, name in enumerate(("tracked", "sub/new file", "sub/new file")):
            with self.subTest(name=name):
                self.assertEqual(self.run_review(self.FLAG, change=lambda: self.write(name, str(i))), 2)
                self.assertIn("changed during the round", self.stderr)
                self.assertIn(name, self.stderr)

    def test_line_endings_alone_fail_though_git_calls_the_file_clean(self):
        self.write(".gitattributes", "*.sh text eol=lf\n")
        (self.cwd / "run.sh").write_bytes(b"one\ntwo\n")
        self.commit("add script")
        self.assertEqual(self.run_review(self.FLAG, change=lambda: (self.cwd / "run.sh").write_bytes(b"one\r\ntwo\r\n")), 2)
        self.assertIn("run.sh", self.stderr)

    def test_a_cli_with_other_sandbox_arguments_is_not_a_failed_sandbox(self):
        usage = subprocess.CompletedProcess([], 2, "", "error: unrecognized subcommand\n\nUsage: codex sandbox <COMMAND>")
        self.assertEqual(self.run_review(probe=usage), 0)
        self.assertIn("wasn't checked", self.stderr)
        self.assertIn("-s read-only", " ".join(self.commands[0]))

    def test_the_subject_only_rerun_is_complete_after_a_bare_check(self):
        with mock.patch.object(sys, "argv", ["review.py", "--check"]), mock.patch.object(review, "find_claude_bin", return_value=None), \
                mock.patch.object(review, "find_grok_bin", return_value=None), contextlib.redirect_stderr(io.StringIO()) as errors, \
                self.assertRaises(SystemExit):
            review.suggest_rerun("codex")
        self.assertIn("review.py --subject-only --brief BRIEF.md --cwd REPO --subject RANGE", errors.getvalue())

    def test_moved_ref_and_branch_switch_fail_even_at_the_same_commit(self):
        self.git("branch", "other")
        self.commit("second")
        self.assertEqual(self.run_review(self.FLAG, change=lambda: self.git("branch", "-f", "other", "HEAD")), 2)
        self.assertIn("refs/heads/other", self.stderr)
        self.assertEqual(self.run_review(self.FLAG, change=lambda: self.git("checkout", "-q", "other")), 2)
        self.assertIn("HEAD", self.stderr)

    def test_index_change_fails_with_the_same_status_and_worktree(self):
        self.write("file", "first")
        self.git("add", "file")
        self.write("file", "working")

        def restage():
            self.write("file", "second")
            self.git("add", "file")
            self.write("file", "working")

        self.assertEqual(self.run_review(self.FLAG, change=restage), 2)
        self.assertIn("index", self.stderr)

    def test_failed_process_still_compares_and_reports_changes(self):
        for result, detail in (("timeout", "timeout"), (7, "exited 7")):
            with self.subTest(result=result):
                self.assertEqual(self.run_review(self.FLAG, exit_code=result, change=lambda: self.write("x", str(result))), 2)
                self.assertIn(detail, self.stderr)
                self.assertIn("changed during the round", self.stderr)

    def test_unchanged_repository_preserves_a_failed_exit(self):
        self.assertEqual(self.run_review(self.FLAG, exit_code=7), 7)
        self.assertIn("no changes found", self.stderr)


class SubjectTests(GitRepo):
    def test_net_keeps_the_commit_list_and_drops_intermediate_patches(self):
        self.write("src/main.txt", "intermediate")
        self.commit("first change")
        self.write("src/main.txt", "final")
        self.commit("second change")
        _, body = self.subject("HEAD~2..HEAD", net=True)
        self.assertIn("first change", body)
        self.assertIn("second change", body)
        self.assertIn("+final", body)
        self.assertNotIn("+intermediate", body)
        self.assertIn("-intermediate", body)  # a line added and removed inside the range still ships
        _, ordinary = self.subject("HEAD~2..HEAD")
        self.assertIn("+intermediate", ordinary)

    def test_an_untracked_link_is_named_never_followed(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        secret = Path(outside.name) / "credentials.txt"
        secret.write_text("operator secret\n", encoding="utf-8")
        try:
            (self.cwd / "linked.txt").symlink_to(secret)
        except (OSError, NotImplementedError):
            self.skipTest("this platform cannot create a symlink here")
        _, body = self.subject("HEAD")
        self.assertNotIn("operator secret", body)
        self.assertIn("# Untracked link: linked.txt (not followed; its target is not part of the subject, do not open it)", body)
        self.assertNotIn("linked.txt (not a regular file; open it by path)", body)

    def test_net_refuses_a_bare_ref(self):
        with self.assertRaises(SystemExit):
            self.subject("HEAD", net=True)

    def test_exclude_leaves_paths_out_of_commits_and_the_working_tree(self):
        self.write("src/main.txt", "kept")
        self.write("notes/round.md", "committed note")
        self.commit("change")
        self.write("notes/draft.md", "untracked note")
        self.write("src/main.txt", "kept, edited")
        for net in (False, True):
            _, body = self.subject("HEAD~1..HEAD", net=net, exclude=("notes/**",))
            self.assertIn("+kept", body)
            self.assertNotIn("committed note", body)
            self.assertNotIn("untracked note", body)
            self.assertIn("Left out by --exclude: notes/**", body)


class ShortRoundMessageTests(unittest.TestCase):
    """The failure message quotes the skill's acceptance sentence; a paraphrase drew findings in rounds 161 to 164."""

    def test_codex_short_round_message_quotes_the_skill(self):
        skill = (ROOT / "ai-shipping/skills/independent-review/SKILL.md").read_text(encoding="utf-8")
        start = skill.index("Accept a shorter round by hand only when")
        sentence = " ".join(skill[start:skill.index(".", skill.index("names what it read", start)) + 1].replace("`", "").split())
        raw = "\n".join(json.dumps(e) for e in (
            {"type": "item.completed", "item": {"type": "command_execution", "status": "completed", "exit_code": 0,
                                                "command": "cat README.md"}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": "Nothing found."}},
            {"type": "turn.completed"},
        ))
        args = argparse.Namespace(out=None, min_chars=review.DEFAULT_MIN_CHARS, allow_short=False, timeout=60)
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()), \
                self.assertRaises(SystemExit) as failed:
            review.finish_codex_round(raw, "", args, 1.0, 0)
        self.assertEqual(failed.exception.code, 2)
        self.assertIn(sentence, " ".join(err.getvalue().split()))

    def test_a_blank_codex_report_fails_even_when_short_is_allowed(self):
        raw = "\n".join(json.dumps(e) for e in (
            {"type": "item.completed", "item": {"type": "command_execution", "status": "completed", "exit_code": 0,
                                                "command": "cat README.md"}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": " \n"}},
            {"type": "turn.completed"},
        ))
        args = argparse.Namespace(out=None, min_chars=0, allow_short=True, timeout=60)
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()), \
                self.assertRaises(SystemExit) as failed:
            review.finish_codex_round(raw, "", args, 1.0, 0)
        self.assertEqual(failed.exception.code, 2)
        self.assertIn("agent_message is empty", err.getvalue())

    def test_the_skills_state_the_wrappers_floor(self):
        """The floor moved from 1,500 to 800 on 2026-11-30; every sentence that states it moves with it."""
        for rel in ("ai-shipping/skills/independent-review/SKILL.md",
                    "ai-shipping/skills/ship-check/SKILL.md",
                    "agent-teams/skills/delegation/references/codex-manual-review.md"):
            stated = re.findall(r"(?:under|fewer than) ([\d,]+) characters", (ROOT / rel).read_text(encoding="utf-8"))
            self.assertTrue(stated, rel)
            self.assertEqual({int(n.replace(",", "")) for n in stated}, {review.DEFAULT_MIN_CHARS}, rel)


if __name__ == "__main__":
    unittest.main()
