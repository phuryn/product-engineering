#!/usr/bin/env python3
"""Regression checks for the delegation skill's Codex wrapper and its flight-deck check, without starting Codex.

Run with `python -B tools/test_codex.py`.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "agent-teams/skills/delegation/scripts/codex.py"
sys.path.insert(0, str(SCRIPT.parent))  # the wrapper imports deck_check from its own folder
spec = importlib.util.spec_from_file_location("codex_wrapper", SCRIPT)
codex = importlib.util.module_from_spec(spec)
spec.loader.exec_module(codex)

import deck_check  # noqa: E402  (found through the path above)
import slow_start  # noqa: E402


def fake_codex(cmd, work_dir):
    """Answer as Codex CLI 0.169.0 did on 2026-11-17: `-s` sets a new session's sandbox,
    `-c sandbox_mode=...` a resume's, and a resume without either runs read-only."""
    sandbox = "read-only"
    if "-s" in cmd:
        sandbox = cmd[cmd.index("-s") + 1]
    for arg in cmd:
        if arg.startswith("sandbox_mode="):
            sandbox = arg.split("=", 1)[1].strip('"')
    shown = sandbox + (" [workdir, /tmp, $TMPDIR]" if sandbox == "workspace-write" else "")
    header = (f"OpenAI Codex v0.169.0\n--------\nworkdir: {work_dir}\nmodel: gpt-6.1-sol\n"
              f"sandbox: {shown}\nsession id: s-1\n--------\n")
    return subprocess.CompletedProcess(cmd, 0, stdout="ok\n", stderr=header)


class RunTests(unittest.TestCase):
    HEADER = "--------\nsession id: s-1\n--------\n"
    FAKE = r'''
import json, sys, time
from datetime import datetime, timezone
from pathlib import Path

mode, dash = sys.argv[1:]
assert dash == "-"
header = sys.stdout if mode == "header" else sys.stderr
header.write("--------\nsession id: s-1\n--------\n")
header.flush()
if mode == "normal":
    sys.stdout.buffer.write(b"x" * 200000 + b"\r\n\xff")
    sys.stdout.flush()
    sys.stdout.buffer.write(sys.stdin.buffer.read())
    sys.exit(0)
sys.stdin.read()
if mode == "fail":
    sys.stderr.write("failed\n")
    sys.exit(7)
if mode != "missing":
    path = Path("sessions/2026/01/01/rollout-s-1.jsonl")
    path.parent.mkdir(parents=True)
    def event(kind):
        stamp = "2000-01-01T00:00:00Z" if mode == "old" else datetime.now(timezone.utc).isoformat()
        return json.dumps({"timestamp": stamp.replace("+00:00", "Z"), "type": "event_msg",
                           "payload": {"type": kind, "last_agent_message": None if mode in ("error", "silent") else "answer",
                                       **({"error": "usage limit"} if mode == "error" else {})}}) + "\n"
    with path.open("w", encoding="utf-8") as log:
        line = event("task_complete")
        if mode == "stuck":
            log.write(line[:20])
            log.flush()
            time.sleep(0.15)
            line = line[20:]
        log.write(line)
        log.flush()
        if mode == "follow":
            time.sleep(0.1)
            line = event("task_started")
            log.write(line[:20])
            log.flush()
            time.sleep(0.3)
            log.write(line[20:])
if mode in ("inherited", "logging"):
    import subprocess
    log = "import sys, time\nfor _ in range(%d): %s; time.sleep(0.1)"
    write = "sys.stderr.write(chr(46)); sys.stderr.flush()" if mode == "logging" else "0"
    subprocess.Popen([sys.executable, "-c", log % (150 if mode == "logging" else 90, write)],
                     cwd=Path(sys.executable).parent)
    print("normal exit")
    sys.exit(0)
if mode in ("stuck", "partial", "header", "error", "silent"):
    if mode in ("error", "silent"):
        print("watcher ready", flush=True)
    if mode == "partial":
        print("actual output", end="", flush=True)
    time.sleep(3)
time.sleep(0.5)
print("normal exit")
'''

    def run_fake(self, mode, prompt="go"):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"CODEX_HOME": home}), \
                mock.patch.object(codex, "_list_leftovers"), contextlib.redirect_stderr(io.StringIO()) as err:
            cmd = [sys.executable, "-B", "-c", self.FAKE, mode]
            result = codex._run(cmd, Path(home), prompt, grace=0.25)
            self.note = err.getvalue()
            return result

    def test_normal_exit_drains_output_while_writing_the_prompt(self):
        prompt = "large\n" + "é" * 100000
        proc = self.run_fake("normal", prompt)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, "x" * 200000 + "\n\ufffd" + prompt)
        self.assertEqual(proc.stderr, self.HEADER)
        self.assertEqual(self.note, "")

    def test_stops_only_after_completion_and_returns_the_recorded_answer(self):
        for mode, answer in (("stuck", "answer"), ("partial", "answer"), ("header", "answer")):
            with self.subTest(mode=mode):
                start = time.monotonic()
                proc = self.run_fake(mode)
                self.assertTrue(0.25 <= time.monotonic() - start < 2)
                self.assertEqual(proc.returncode, 0)
                self.assertEqual(codex.strip_header(proc.stdout), answer)
                self.assertEqual(codex.reported_session(proc), "s-1")
                self.assertRegex(self.note, r"turn ended at \d\d:\d\d:\d\dZ")
                self.assertIn("Stopped only codex", self.note)

    def test_waits_for_follow_up_old_completion_or_missing_rollout(self):
        for mode in ("follow", "old", "missing"):
            with self.subTest(mode=mode):
                proc = self.run_fake(mode)
                self.assertEqual(proc.returncode, 0)
                self.assertEqual(proc.stdout, "normal exit\n")
                self.assertEqual(self.note, "")

    def test_a_turn_that_ended_in_an_error_fails_and_keeps_the_reason(self):
        for mode, reason in (("error", "usage limit"), ("silent", "without an answer")):
            with self.subTest(mode=mode):
                proc = self.run_fake(mode)
                self.assertEqual(proc.returncode, 1)
                self.assertIn(reason, proc.stderr)

    def test_a_leftover_holding_the_pipes_does_not_hold_the_wrapper(self):
        for mode, limit in (("inherited", 7), ("logging", 13)):
            with self.subTest(mode=mode):
                start = time.monotonic()
                proc = self.run_fake(mode)
                self.assertLess(time.monotonic() - start, limit)
                self.assertEqual((proc.returncode, proc.stdout), (0, "normal exit\n"))

    def test_nonzero_exit_keeps_the_error(self):
        proc = self.run_fake("fail")
        self.assertEqual(proc.returncode, 7)
        self.assertEqual(proc.stderr, self.HEADER + "failed\n")


class ResumeSandboxTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.marker = Path(tmp.name) / "marker"
        for patch in (mock.patch.object(codex, "ACTIVE_MARKER", self.marker),
                      mock.patch.object(codex, "find_codex_bin", return_value="codex")):
            patch.start()
            self.addCleanup(patch.stop)
        self.calls = []
        self.probes = []
        self.probe_result = subprocess.CompletedProcess([], 0, "ok\n", "")

    def run_wrapper(self, *args, prompt="go"):
        def record(cmd, *, cwd, **kwargs):
            if cmd[1] == "sandbox":
                self.assertEqual(cmd[1:], ["sandbox", "--", "/bin/echo", "ok"])
                self.assertEqual(kwargs["timeout"], 30)
                self.probes.append(cmd)
                if isinstance(self.probe_result, Exception):
                    raise self.probe_result
                return self.probe_result
            self.calls.append(cmd)
            result = fake_codex(cmd, cwd)
            proc = mock.MagicMock(args=cmd, returncode=0)
            proc.stdin.write.side_effect = lambda prompt: setattr(self, "stdin", prompt)
            proc.stdout = io.TextIOWrapper(io.BytesIO(result.stdout.encode()))
            proc.stderr = io.TextIOWrapper(io.BytesIO(result.stderr.encode()))
            return proc
        err = io.StringIO()
        self.errors = err
        with mock.patch.object(codex.subprocess, "run", side_effect=record), \
                mock.patch.object(codex.subprocess, "Popen", side_effect=record), \
                mock.patch.object(sys, "argv", ["codex.py", "--cwd", str(ROOT), *args, prompt]), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            codex.main()
        return self.calls[-1], err.getvalue()

    @mock.patch.object(codex.platform, "system", return_value="Linux")
    def test_check_uses_the_effective_sandbox(self, _system):
        for mode, count in (("read-only", 1), ("workspace-write", 1), ("danger-full-access", 0)):
            with self.subTest(mode=mode):
                self.probes.clear()
                self.run_wrapper("--new", "--deck", "none", "--sandbox", mode)
                self.run_wrapper()
                self.run_wrapper("--session", "s-1")
                self.assertEqual(len(self.probes), 3 * count)
        self.run_wrapper("--sandbox", "read-only")
        self.assertEqual(len(self.probes), 1)
        self.run_wrapper("--session", "s-other")  # no recorded sandbox, so check the config default
        self.assertEqual(len(self.probes), 2)

    @mock.patch.object(codex.platform, "system", return_value="Linux")
    def test_failed_check_never_opens_a_session_or_replaces_the_marker(self, _system):
        codex.mark_active(ROOT, None, "previous", "workspace-write")
        original = self.marker.read_bytes()
        for args, result, detail in (
            (("--new",), subprocess.CompletedProcess([], 1, "ok", "denied"), "denied"),
            ((), subprocess.CompletedProcess([], 0, "wrong", "ok"), "stdout"),
            (("--session", "previous"), subprocess.TimeoutExpired("sandbox", 30), "30"),
            (("--new", "--sandbox", "workspace-write", "--deck", "none"), OSError("no binary"), "no binary"),
        ):
            with self.subTest(args=args):
                self.probe_result = result
                with self.assertRaises(SystemExit) as stopped:
                    self.run_wrapper(*args)
                self.assertEqual(stopped.exception.code, 1)
                for phrase in (detail, "bwrap-userns-restrict", "AppArmor", "container", "danger-full-access"):
                    self.assertIn(phrase, self.errors.getvalue())
                self.assertEqual(self.calls, [])
                self.assertEqual(self.marker.read_bytes(), original)

    def test_sandbox_reason_skips_warnings_unless_alone(self):
        for detail, expected in (("warning: config\ndenied", "denied"), ("WARNING: config", "WARNING: config")):
            with mock.patch.object(codex.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "", detail)):
                self.assertEqual(codex.sandbox_problem("codex", ROOT), "exit 1 " + expected)

    def test_no_check_outside_linux(self):
        for system in ("Windows", "Darwin"):
            with mock.patch.object(codex.platform, "system", return_value=system):
                self.run_wrapper("--new")
                self.run_wrapper()
        self.assertEqual(self.probes, [])

    def test_new_prompt_goes_only_to_stdin(self):
        prompt = 'Review "quoted" text & 100% of the notes.\nSecond line.'
        with mock.patch.object(codex, "find_codex_bin", return_value="codex.cmd"):
            cmd, _ = self.run_wrapper("--new", prompt=prompt)
        self.assertEqual(cmd, ["codex.cmd", "exec", "--skip-git-repo-check", "-s", "read-only",
                               "-c", "model_reasoning_effort=xhigh", "-"])
        self.assertEqual(self.stdin, prompt)

    def test_resume_prompt_goes_only_to_stdin(self):
        prompt = 'Review "quoted" text & 100% of the notes.\nSecond line.'
        with mock.patch.object(codex, "find_codex_bin", return_value="codex.cmd"):
            cmd, _ = self.run_wrapper("--session", "s-1", prompt=prompt)
        self.assertEqual(cmd[:4], ["codex.cmd", "exec", "resume", "s-1"])
        self.assertEqual(cmd[-1], "-")
        self.assertNotIn(prompt, cmd)
        self.assertEqual(self.stdin, prompt)

    def test_resume_resends_the_sessions_sandbox(self):
        self.run_wrapper("--new", "--deck", "none", "--sandbox", "danger-full-access")
        cmd, err = self.run_wrapper()
        self.assertEqual(cmd[1:3], ["exec", "resume"])
        self.assertIn('sandbox_mode="danger-full-access"', cmd)
        self.assertIn("sandbox: danger-full-access", err)
        self.assertNotIn("warning: requested", err)

    def test_a_sandbox_with_writable_roots_reads_as_its_first_word(self):
        _, err = self.run_wrapper("--new", "--deck", "none", "--sandbox", "workspace-write")
        self.assertIn("sandbox: workspace-write\n", err)
        self.assertNotIn("warning: requested", err)

    def test_new_session_defaults_to_read_only(self):
        cmd, _ = self.run_wrapper("--new")
        self.assertEqual(cmd[cmd.index("-s") + 1], "read-only")
        self.assertEqual(json.loads(self.marker.read_text())["sandbox"], "read-only")

    def test_sandbox_on_a_resume_wins_and_is_recorded(self):
        self.run_wrapper("--new", "--sandbox", "read-only")
        cmd, _ = self.run_wrapper("--sandbox", "workspace-write")
        self.assertIn('sandbox_mode="workspace-write"', cmd)
        cmd, _ = self.run_wrapper()
        self.assertIn('sandbox_mode="workspace-write"', cmd)

    def test_session_id_takes_the_markers_sandbox_only_for_its_own_session(self):
        self.run_wrapper("--new", "--deck", "none", "--sandbox", "workspace-write")
        cmd, _ = self.run_wrapper("--session", "s-1")
        self.assertIn('sandbox_mode="workspace-write"', cmd)
        cmd, err = self.run_wrapper("--session", "s-other")
        self.assertFalse(any(a.startswith("sandbox_mode=") for a in cmd))
        self.assertIn("config default", err)

    def test_incomplete_marker_requires_an_explicit_session_choice(self):
        for missing in ("session", "sandbox"):
            with self.subTest(missing=missing):
                marker = {"cwd": str(ROOT), "session": "s-1", "sandbox": "workspace-write"}
                del marker[missing]
                original = json.dumps(marker)
                self.marker.write_text(original, encoding="utf-8")
                with self.assertRaises(SystemExit) as failure:
                    self.run_wrapper("--sandbox", "workspace-write")
                self.assertIn(f"missing {missing}", str(failure.exception))
                self.assertIn("--session <id>", str(failure.exception))
                self.assertIn("--new", str(failure.exception))
                self.assertEqual(self.calls, [])
                self.assertEqual(self.marker.read_text(encoding="utf-8"), original)

    def test_incomplete_marker_allows_explicit_recovery(self):
        self.marker.write_text(json.dumps({"cwd": str(ROOT), "session": "s-1"}), encoding="utf-8")
        cmd, _ = self.run_wrapper("--session", "s-1", "--sandbox", "workspace-write")
        self.assertEqual(cmd[1:4], ["exec", "resume", "s-1"])
        self.assertIn('sandbox_mode="workspace-write"', cmd)

        self.marker.write_text(json.dumps({"cwd": str(ROOT), "sandbox": "workspace-write"}), encoding="utf-8")
        cmd, _ = self.run_wrapper("--new")
        self.assertEqual(cmd[1], "exec")
        self.assertNotIn("resume", cmd)

    def test_a_narrower_reported_sandbox_warns(self):
        self.run_wrapper("--new", "--deck", "none", "--sandbox", "workspace-write")
        with mock.patch.object(codex, "_sandbox_args", return_value=[]):
            _, err = self.run_wrapper()
        self.assertIn("warning: requested sandbox workspace-write but codex ran under read-only", err)

    def test_a_new_builder_waits_for_its_flight_deck(self):
        for args in (("--new",), ()):
            with self.subTest(args=args), self.assertRaises(SystemExit) as failure:
                self.run_wrapper(*args, "--sandbox", "danger-full-access")
            self.assertIn("needs --deck", str(failure.exception))
            self.assertEqual(self.calls, [])

    def test_a_peer_and_a_builders_next_turn_need_no_flight_deck(self):
        self.run_wrapper("--new")
        self.run_wrapper("--new", "--deck", "none", "--sandbox", "workspace-write")
        self.run_wrapper()
        self.run_wrapper("--session", "s-1", "--sandbox", "workspace-write")
        self.assertEqual(len(self.calls), 4)

    def test_a_builder_whose_old_session_is_gone_is_new_again(self):
        gone = mock.Mock(returncode=1, stdout="", stderr="no rollout found")
        for deck, starts in (((), 0), (("--deck", "missing.md"), 0), (("--deck", "none"), 1)):
            self.marker.write_text(json.dumps({"cwd": str(ROOT), "session": "s-1", "sandbox": "workspace-write"}),
                                   encoding="utf-8")
            with self.subTest(deck=deck), mock.patch.object(codex, "run_codex_resume", return_value=gone):
                before = len(self.calls)
                if starts:
                    self.run_wrapper(*deck)
                else:
                    with self.assertRaises(SystemExit) as failure:
                        self.run_wrapper(*deck)
                    self.assertIn("--deck", str(failure.exception))
                self.assertEqual(len(self.calls) - before, starts)


class DeckCheckTests(unittest.TestCase):
    READY = ("# Status\n\nInitiative: phone sign-in · running · rewritten 2026-10-25 14:10\n"
             "Owner's page: https://example.com/page\n\n## RESUME\n")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.status = Path(tmp.name) / "STATUS.md"
        self.status.with_name("LOG.md").write_text("a decision\n", encoding="utf-8")

    def check(self, text):
        self.status.write_text(text, encoding="utf-8")
        return deck_check.problem(str(self.status))

    def test_a_current_pair_with_the_owners_page_is_ready(self):
        self.assertIsNone(self.check(self.READY))
        self.assertIsNone(deck_check.problem(str(self.status.parent)))
        self.assertIsNone(self.check(self.READY.replace("Initiative:", "**Initiative:**").replace("Owner's", "- Owner\u2019s")))
        self.assertIsNone(self.check(self.READY.replace("running ·", "**running** (sign-up shipped 20 Oct) ·")))
        self.assertIsNone(self.check(self.READY.replace("https://example.com/page", "[status](<https://example.com/page>)")))
        self.assertIsNone(self.check(self.READY.replace("Owner's page:", "- **Owner's page (mobile tab)**:")))

    def test_the_state_is_read_apart_from_the_name(self):
        for line, state in (("Reports - shipped orders · running · rewritten 2026-12-26", "running"),
                            ("Reports - running totals - shipped - rewritten 2026-12-26", "shipped"),
                            ("Billing | API - running - rewritten 2026-12-26", "running"),
                            ("Docs - rewritten guides · running · rewritten 2026-12-26", "running"),
                            ("Sign-in · **running** (sign-up shipped 20 Oct), rewritten 2026-12-26 - shipped part one", "running"),
                            ("Reports | shipped (API - (still) running in production) | rewritten 2026-12-26 10:30", "shipped"),
                            ("Long-running jobs · shipped", "shipped"), ("Sign-in — running", "running"),
                            ("Running shoes shop", None), ("Sign-in · running-in period", "running"), ("Sign-in", None)):
            with self.subTest(line=line):
                self.assertEqual(deck_check.state_of(line), state)

    def test_the_line_it_suggests_passes(self):
        reason = self.check(self.READY.replace("Initiative: phone sign-in · running", "Phone sign-in"))
        suggested = re.search(r"'(Initiative: [^']+)'", reason)[1]
        self.assertTrue(suggested.isascii())
        self.assertIsNone(self.check(suggested + "\nOwner's page: https://example.com/page\n"))

    def test_a_single_handoff_says_none(self):
        self.assertIsNone(deck_check.problem("none"))

    def test_what_is_missing_is_named(self):
        for text, reason in ((self.READY.replace("running", "shipped"), "has shipped"),
                             (self.READY.replace("phone sign-in · running", "Long-running jobs · shipped"), "has shipped"),
                             (self.READY.replace(" · running · rewritten 2026-10-25 14:10", ""), "doesn't say"),
                             (self.READY.replace("phone sign-in · running", "running late"), "doesn't say"),
                             (self.READY.replace("https://example.com/page", "https://"), "no owner's page"),
                             (self.READY.replace("https://example.com/page", "to do")
                              + "Update the owner's page after deploying https://example.com/app\n", "no owner's page"),
                             ("# Status\nOwner's page: https://example.com/page\n", "which initiative"),
                             (self.READY.replace("https://example.com/page", "to do"), "no owner's page")):
            with self.subTest(reason=reason):
                self.assertIn(reason, self.check(text))
        self.assertIn("no file at", deck_check.problem(str(self.status.with_name("missing.md"))))
        self.status.with_name("LOG.md").unlink()
        self.assertIn("no LOG.md", self.check(self.READY))

    def test_owner_md_stands_in_for_the_page(self):
        text = self.READY.replace("https://example.com/page", "OWNER.md")
        self.assertIn("no owner's page", self.check(text))
        self.status.with_name("OWNER.md").write_text("# What I need from you\n", encoding="utf-8")
        self.assertIsNone(self.check(text))

    def test_a_status_the_log_left_behind_waits(self):
        log = self.status.with_name("LOG.md")
        self.assertIsNone(self.check(self.READY))
        written = self.status.stat().st_mtime
        os.utime(log, (written + 5 * 3600, written + 5 * 3600))
        self.assertIn("5.0 hours after", deck_check.problem(str(self.status)))


class SlowStart(unittest.TestCase):
    """A delegate inherits its parent's priority on Windows, so the wrappers say when it is low."""

    def warning(self, value):
        original, slow_start.priority_class = slow_start.priority_class, lambda: value
        err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err):
                slow_start.warn("[codex.py]")
        finally:
            slow_start.priority_class = original
        return err.getvalue()

    def test_only_a_low_priority_warns(self):
        self.assertIn("below normal", self.warning(0x4000))
        self.assertIn("idle", self.warning(0x40))
        for value in (0, 0x20, 0x8000):
            self.assertEqual(self.warning(value), "")

    def test_every_wrapper_checks_before_a_run(self):
        for name in ("codex.py", "claude_agent.py", "agy.py"):
            self.assertIn("slow_start.warn(", SCRIPT.with_name(name).read_text(encoding="utf-8"), name)

    @unittest.skipUnless(sys.platform == "win32", "Windows priority classes")
    def test_it_reads_a_low_priority_from_windows(self):
        run = subprocess.run([sys.executable, "-B", "-c", "import slow_start; slow_start.warn('[t]')"],
                             cwd=str(SCRIPT.parent), capture_output=True, text=True,
                             creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        self.assertIn("below normal", run.stderr)


if __name__ == "__main__":
    unittest.main()
