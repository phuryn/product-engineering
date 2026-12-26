#!/usr/bin/env python3
"""deck_check.py — A new builder waits until its initiative has a flight deck the owner can see.

codex.py, claude_agent.py and agy.py call this before they start a new session that
writes. By hand: python deck_check.py <STATUS.md>   (exit 0: ready; exit 1: not yet, and why)

It reads three things, in the form the flight-deck skill writes them: the line
in STATUS.md naming the initiative and its state, the line naming the owner's
page, and whether LOG.md beside it has left the status behind. It can't see the
page itself.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import unquote

HELP = ("STATUS.md of the initiative this build belongs to, or 'none' for a single handoff. "
        "Required for a new session that writes")
INITIATIVE = re.compile(r"^\W*initiative\W*:\W*(\w.*)", re.IGNORECASE)
BETWEEN = (re.compile(r"\s+[·•|]\s+"), re.compile(r"\s+[–—-]\s+"))  # a dash separates only where no dot or bar does
PAGE = re.compile(r"^\W*owner\S{0,2}\s+page(?:\s*\([^)]*\))?\W*?:(.*)", re.IGNORECASE)
LINK = re.compile(r"https?://\w[\w-]*(\.[\w-]+)+", re.IGNORECASE)
LOCAL = re.compile(r"\]\(<?([^)>]*OWNER\.md)|([^<>()\[\]`*\"']*OWNER\.md)")  # a Markdown link's target, else the path as written
LAG_SECONDS = 3600
NEXT = ("Load the flight-deck skill and send the owner the page's link before this build starts. "
        "For a single handoff, such as one small fix, pass --deck none.")


def has_page(lines: list[str], status: Path) -> bool:
    """The owner's page is a link on its own line, or an OWNER.md: the one that line names, else beside the status."""
    for line in lines:
        named = PAGE.search(line)
        if named and LINK.search(named[1]):
            return True
        path = named and LOCAL.search(named[1])
        if path:
            return (status.parent / unquote(path[1] or path[2]).strip()).is_file()
    return status.with_name("OWNER.md").is_file()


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
    lines = status.read_text(encoding="utf-8", errors="replace").splitlines()
    example = "'Initiative: phone sign-in | running | rewritten 2026-10-25 14:10'"  # ASCII: a Windows console garbles a dot
    named = next((found[1].strip() for found in map(INITIATIVE.search, lines[:15]) if found), None)
    if not named:
        return (f"--deck: nothing near the top of {status} says which initiative it is for. "
                f"Add a line such as {example}. {NEXT}")
    between = next((mark for mark in BETWEEN if mark.search(named)), BETWEEN[0])
    states = [re.match(r"\W*(running|shipped)\b", part, re.IGNORECASE) for part in between.split(named)[1:]]
    state = next((found[1].lower() for found in states if found), None)
    if state == "shipped":
        return f"--deck: {status} belongs to work that has shipped ({named}). Archive it and start a fresh one. {NEXT}"
    if not state:
        return f"--deck: {status} doesn't say its initiative is running ({named}). Write it as {example}. {NEXT}"
    if not has_page(lines, status):
        return (f"--deck: {status} gives no owner's page. Add a line 'Owner's page: <link>'; where there is no "
                f"Artifact tool, name its OWNER.md there. {NEXT}")
    log = status.with_name("LOG.md")
    if not log.is_file():
        return f"--deck: no LOG.md beside {status}. A flight deck is the pair and the owner's page. {NEXT}"
    behind = log.stat().st_mtime - status.stat().st_mtime
    if behind > LAG_SECONDS:
        return (f"--deck: LOG.md was written {behind / 3600:.1f} hours after {status}. Rewrite the status and the "
                "owner's page to what is true now, then start the build.")
    return None


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(problem(sys.argv[1]))
