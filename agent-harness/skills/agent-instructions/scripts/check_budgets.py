#!/usr/bin/env python3
"""check_budgets.py - word budgets and review dates for an agent's instruction files.

Reads budgets.json at the repository root: {"AGENTS.md": 3000, "docs/payments.md": 1000}. A key is a path or a
glob, relative to the root; a file matched by several keys takes the first. For each file it

  a. counts words (like `wc -w`) and fails when the count is over the budget, or when a key matches no file;
  b. lists every "(review YYYY-MM)" whose month has passed, so the rule is earned again or deleted.

Exit 0 when every file is within its budget, 1 otherwise (past review dates are listed but do not fail, so a pass
can read them in one go). Copy it into the repository and run that copy in the gate and a
pre-commit hook, where --root names a checkout of the staged files.

In a Git work tree, count only files in the index under --root, including new files staged with git add.
Count all matching files outside Git or in an ignored directory with no tracked files, so a hook can put
its staged checkout there. An empty object leaves nothing to check and passes.

    python check_budgets.py [--root DIR] [--today YYYY-MM]
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REVIEW = re.compile(r"\(review (\d{4})-(\d{2})\)")


def tracked_files(root):
    """Look up the index from root, even when a hook exported another repository's settings."""
    env = os.environ.copy()
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        env.pop(key, None)
    env["LC_ALL"] = "C"  # the message tested below, in English
    try:
        files = subprocess.run(["git", "ls-files", "-z"], cwd=root, env=env, capture_output=True)
        if files.returncode:
            if b"not a git repository" in files.stderr:
                return None
            sys.exit("git could not list the tracked files: " + os.fsdecode(files.stderr).strip())
        if not files.stdout and subprocess.run(["git", "check-ignore", "-q", "."], cwd=root, env=env,
                                               capture_output=True).returncode == 0:
            return None
    except FileNotFoundError:
        return None
    return {root / os.fsdecode(name) for name in files.stdout.split(b"\0") if name}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".", help="repository root holding budgets.json")
    ap.add_argument("--today", help="YYYY-MM to check review dates against (default: this month)")
    args = ap.parse_args()
    root = Path(args.root).resolve()
    cfg = root / "budgets.json"
    if not cfg.exists():
        print(f"no budgets.json in {root}", file=sys.stderr)
        return 1
    budgets = json.loads(cfg.read_text(encoding="utf-8"))
    if budgets == {}:
        print("budgets.json is empty, nothing to check")
        return 0
    tracked = tracked_files(root)
    month = args.today or dt.date.today().strftime("%Y-%m")

    seen, over = {}, 0
    for key, limit in budgets.items():
        matched = [p for p in sorted(root.glob(key)) if (tracked is None or p in tracked) and p.is_file()]
        if not matched:
            hint = ", only files git doesn't track" if any(p.is_file() for p in root.glob(key)) else ""
            print(f"NONE  no {'tracked ' if hint else ''}file matches {key}{hint}")
            over += 1
        for path in matched:
            if path not in seen:
                seen[path] = (key, int(limit))
    if not seen:
        print("budgets.json matches no file", file=sys.stderr)
        return 1

    for path, (key, limit) in seen.items():
        text = path.read_text(encoding="utf-8")
        words = len(text.split())
        rel = path.relative_to(root).as_posix()
        mark = "OVER" if words > limit else "ok"
        over += words > limit
        print(f"{mark:4}  {words:6} / {limit:<6} {rel}")
        for n, line in enumerate(text.splitlines(), 1):
            for y, m in REVIEW.findall(line):
                if f"{y}-{m}" < month:
                    print(f"      past review {y}-{m}: {rel}:{n}")
    print(f"result: {'ok' if not over else f'{over} file(s) over budget or unmatched'}")
    return 1 if over else 0


if __name__ == "__main__":
    sys.exit(main())
