#!/usr/bin/env python3
"""deck_check.py — A new builder waits until its initiative has a flight deck the owner can see.

codex.py, claude_agent.py and agy.py call this before they start a new session that
writes. By hand: python deck_check.py <STATUS.md>   (exit 0: ready; exit 1: not yet, and why)

It reads three things from STATUS.md, in the form the flight-deck skill writes:
the line naming the initiative and its state, the owner's page, and whether the
file was left behind by the LOG.md beside it. It can't see the page itself.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

HELP = ("STATUS.md of the initiative this build belongs to, or 'none' for a single handoff. "
        "Required for a new session that writes")
INITIATIVE = re.compile(r"^\W*initiative\W*:\W*\S", re.IGNORECASE)
RUNNING = re.compile(r"\brunning\b", re.IGNORECASE)
SHIPPED = re.compile(r"\bshipped\b", re.IGNORECASE)
PAGE = re.compile(r"owner\S{0,2}\s+page\b.*https?://", re.IGNORECASE)
LAG_SECONDS = 3600
NEXT = ("Load the flight-deck skill and send the owner the page's link before this build starts. "
        "For a single handoff, such as one small fix, pass --deck none.")


def problem(value: str | None) -> str | None:
    """Why this build may not start yet, or None when it may."""
    if value == "none":
        return None
    if not value:
        return f"a new builder needs --deck <its initiative's STATUS.md>. {NEXT}"
    status = Path(value).expanduser()
    if status.is_dir():
        status = status / "STATUS.md"
    if not status.is_file():
        return f"--deck: no file at {status}. {NEXT}"
    text = status.read_text(encoding="utf-8", errors="replace")
    named = next((line.strip() for line in text.splitlines()[:15] if INITIATIVE.search(line)), None)
    if not named:
        return (f"--deck: nothing near the top of {status} says which initiative it is for. Add a line such as "
                f"'Initiative: phone sign-in · running · rewritten 2026-10-25 14:10'. {NEXT}")
    if SHIPPED.search(named) and not RUNNING.search(named):
        return f"--deck: {status} belongs to work that has shipped ({named}). Archive it and start a fresh one. {NEXT}"
    if not PAGE.search(text) and not status.with_name("OWNER.md").is_file():
        return (f"--deck: {status} gives no owner's page. Add a line 'Owner's page: <link>', or keep OWNER.md beside "
                f"it where there is no Artifact tool. {NEXT}")
    log = status.with_name("LOG.md")
    behind = log.stat().st_mtime - status.stat().st_mtime if log.is_file() else 0
    if behind > LAG_SECONDS:
        return (f"--deck: LOG.md was written {behind / 3600:.1f} hours after {status}. Rewrite the status and the "
                "owner's page to what is true now, then start the build.")
    return None


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(problem(sys.argv[1]))
