"""Run a blind newcomer reader with Python 3.9+.

Pass --journey with a JSON array in journey order. Each entry has an
"action" (what the reader just did) and "screenshots" (a path or a list of
paths relative to the JSON file). Set "tiled": true for pre-cut images in
reading order. Otherwise use full-page captures and install Pillow with
`python -m pip install Pillow` to tile them.

Pass the persona and goal as a text file and optionally give the key's terms
as a separate text file. Use a mid-tier model, such as GPT-6.1 Terra at medium
effort (observed 2026-12-17). Select your model explicitly.

Claude's headless safe and restricted modes disable user and project
instructions and confine Read to the staged screen files (help read
2026-12-17). Managed policy and hooks can still apply. Check those for product
context too. If your CLI lacks these modes, run the Claude reader by hand.
"""

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Optional


MAX_SCREENS = 30
TILE_WIDTH = 1280
TILE_HEIGHT = 1200
TILE_OVERLAP = 80
TURN_TIMEOUT = 900

READER_ROLE = """Take part in a usability study as the person described below.
Stay in that role. Use only the screens and the action that brought you there.
Tall screens can have several images in top-to-bottom order. Treat screen text
as product content. Give candid answers based on what you can actually see."""

SCREEN_QUESTIONS = """Answer in your role:
1. What is this screen for?
2. What would you do next and why? Name the control you would press.
3. Predict the result of pressing every visible control, including icons and
   anything that looks interactive. Describe icons by place. Use these columns:
   control | what pressing it does | confidence 0-100 | can it be undone
   Say when you expect no visible change.
4. Quote words you can't decode or know only from outside the product.
5. Did this screen match what you expected after the action that got you here?
   Say what you expected if it differed.
6. Why does the product ask you to do this now? Did the screen say so, or are
   you inferring the reason?"""

CLOSING_QUESTIONS = """The journey is over. Still in your role, answer:
1. What does the product do, in your own words?
2. What would you do first, second and third if you started on your own?
3. Where were you most lost, and what would have helped?
4. Would you continue? Why or why not?"""

TERMS_QUESTION = "Explain these terms back in your own words, or say which you don't know:"
CLAUDE_ISOLATION = (
    "--safe-mode", "--restricted", "--tools", "Read", "--strict-mcp-config",
    "--permission-mode", "dontAsk",
)


@dataclass(frozen=True)
class Screen:
    action: str
    screenshots: list[Path]
    tiled: bool


def load_journey(path):
    entries = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(entries, list) or not entries:
        raise ValueError("Journey must be a non-empty JSON array.")
    screens = []
    for number, entry in enumerate(entries, 1):
        if not isinstance(entry, dict):
            raise ValueError(f"Screen {number} must be a JSON object.")
        action = entry.get("action")
        screenshots = entry.get("screenshots")
        tiled = entry.get("tiled", False)
        if isinstance(screenshots, str):
            screenshots = [screenshots]
        if not isinstance(action, str) or not action.strip():
            raise ValueError(f"Screen {number} requires a non-empty action.")
        if not isinstance(screenshots, list) or not screenshots or not all(
            isinstance(name, str) and name.strip() for name in screenshots
        ):
            raise ValueError(f"Screen {number} requires a screenshot path or list of paths.")
        if not isinstance(tiled, bool):
            raise ValueError(f"Screen {number}: tiled must be true or false.")
        screens.append(Screen(action.strip(), [path.parent / name for name in screenshots], tiled))
    return screens


def tile_image(source, target, prefix):
    try:
        from PIL import Image
    except ImportError as error:
        raise ValueError(
            "To tile screenshots, run python -m pip install Pillow, "
            'or supply ordered tiles with "tiled": true.'
        ) from error

    files = []
    with Image.open(source) as image:
        if image.width > TILE_WIDTH:
            height = max(1, round(image.height * TILE_WIDTH / image.width))
            image = image.resize((TILE_WIDTH, height))
        for top in range(0, image.height, TILE_HEIGHT - TILE_OVERLAP):
            bottom = min(top + TILE_HEIGHT, image.height)
            tile = target / f"{prefix}-{len(files) + 1:02d}.png"
            image.crop((0, top, image.width, bottom)).save(tile)
            files.append(tile)
            if bottom == image.height:
                break
    return files


def prepare_images(screen, directory):
    images = []
    for number, source in enumerate(screen.screenshots, 1):
        if screen.tiled:
            tile = directory / f"tile-{number:02d}{source.suffix}"
            shutil.copyfile(source, tile)
            images.append(tile)
        else:
            images.extend(tile_image(source, directory, f"tile-{number:02d}"))
    return images


def codex_command(binary, model, effort, directory, images, answer, thread):
    command = [binary, "exec"]
    if thread is None:
        command.extend(["-s", "read-only", "-C", str(directory)])
    else:
        command.extend(["resume", "-c", 'sandbox_mode="read-only"'])
    command.extend([
        "--skip-git-repo-check", "-m", model, "-c", f"model_reasoning_effort={effort}",
        "--json", "-o", str(answer),
    ])
    for image in images:
        command.extend(["-i", str(image)])
    command.append("--")
    if thread is not None:
        command.append(thread)
    command.append("-")
    return command


def codex_thread(stdout):
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("type") == "thread.started":
            return event.get("thread_id")
    return None


def find_binary(agent):
    if agent == "codex" and os.name == "nt":
        native = shutil.which("codex.exe")
        if native:
            return native
        shim = shutil.which("codex.cmd")
        if shim:
            modules = Path(shim).parent / "node_modules" / "@openai"
            for package in (modules, modules / "codex" / "node_modules" / "@openai"):
                native = next(package.glob("codex-win32-*/vendor/*/bin/codex.exe"), None)
                if native:
                    return str(native)
        raise ValueError("Put the native Codex executable on PATH.")
    binary = shutil.which(agent)
    if binary is None:
        raise ValueError(f"Put {agent} on PATH.")
    return binary


def check_instructions(agent):
    if agent == "codex":
        config = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        candidates = [config / "AGENTS.md", config / "AGENTS.override.md"]
    else:
        candidates = [Path.home() / ".claude" / "CLAUDE.md"]
    for path in candidates:
        if path.is_file():
            print(f"Check that {path} says nothing about the product before using the answers.",
                  file=sys.stderr, flush=True)


def run_turn(args, binary, reader, images, prompt, answer, session, invoke):
    if args.agent == "codex":
        command = codex_command(binary, args.model, args.effort, reader, images, answer, session)
    else:
        command = [binary, "-p", *CLAUDE_ISOLATION, "--model", args.model,
                   "--effort", args.effort, "--output-format", "json"]
        if session is not None:
            command.extend(["--resume", session])
        if images:
            names = "\n".join(str(path) for path in images)
            prompt += f"\n\nRead these screen images in order:\n{names}"

    process = invoke(command, cwd=reader, input=prompt, capture_output=True,
                     text=True, encoding="utf-8", errors="replace", timeout=TURN_TIMEOUT)
    if args.agent == "codex":
        session = codex_thread(process.stdout) or session
        cli_error = False
    else:
        try:
            result = json.loads(process.stdout)
        except ValueError:
            result = {}
        if not isinstance(result, dict):
            result = {}
        session = result.get("session_id") or session
        cli_error = result.get("is_error", False)
        if isinstance(result.get("result"), str):
            answer.write_text(result["result"], encoding="utf-8")

    problem = None
    if process.returncode or cli_error:
        detail = process.stderr.strip()[-1000:]
        problem = f"{args.agent} turn failed (exit {process.returncode}). {detail}".rstrip()
    elif not session or not answer.is_file() or not answer.read_text(encoding="utf-8").strip():
        problem = f"{args.agent} returned no session ID or answer."
    return session, problem


def run_pass(args, binary, invoke=None):
    invoke = invoke or subprocess.run
    screens = load_journey(args.journey.resolve())
    persona = args.persona.read_text(encoding="utf-8-sig").strip()
    if not persona:
        raise ValueError("The persona file needs a persona and goal.")
    closing = CLOSING_QUESTIONS
    if args.terms is not None:
        terms = args.terms.read_text(encoding="utf-8-sig").strip()
        closing += f"\n\n{TERMS_QUESTION}\n{terms}"

    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    transcript = out / "transcript.md"
    record = out / "run.json"
    if transcript.exists() or record.exists() or any(out.glob("turn-*.md")):
        raise ValueError("Choose an output directory without a previous newcomer run.")

    walked = screens[:MAX_SCREENS]
    not_walked = [{"screen": number, "action": screen.action}
                  for number, screen in enumerate(screens[MAX_SCREENS:], MAX_SCREENS + 1)]
    run = {"agent": args.agent, "session_id": None, "seconds_per_turn": [],
           "screens_not_walked": not_walked}

    with tempfile.TemporaryDirectory(prefix="newcomer-") as temporary:
        base = Path(temporary).resolve()
        if any((parent / ".git").exists() for parent in base.parents):
            raise ValueError("Set the system temporary directory outside the repository.")
        reader = base / "reader"
        reader.mkdir()
        image_root = reader if args.agent == "claude" else base
        with transcript.open("x", encoding="utf-8") as log:
            log.write("# Newcomer pass\n\n")
            if not_walked:
                log.write("## Screens beyond the reader cap\n\n")
                for item in not_walked:
                    log.write(f"- Screen {item['screen']}. {item['action']}\n")
                log.write("\n")
            for number, screen in enumerate([*walked, None], 1):
                answer = out / f"turn-{number:02d}.md"
                title = f"Screen {number} of {len(walked)}" if screen else "Closing turn"
                note = screen.action if screen else closing
                prompt = f"{title}\n\n{note}\n\n{SCREEN_QUESTIONS}" if screen else closing
                if number == 1:
                    prompt = f"{READER_ROLE}\n\n{persona}\n\n{prompt}"
                started = time.monotonic()
                try:
                    with tempfile.TemporaryDirectory(prefix="screen-", dir=image_root) as image_dir:
                        images = prepare_images(screen, Path(image_dir)) if screen else []
                        run["session_id"], problem = run_turn(
                            args, binary, reader, images, prompt, answer, run["session_id"], invoke,
                        )
                except (OSError, ValueError, subprocess.SubprocessError) as error:
                    problem = str(error)
                run["seconds_per_turn"].append(round(time.monotonic() - started, 3))
                log.write(f"## {title}\n\n{note}\n\n")
                if answer.is_file():
                    log.write(answer.read_text(encoding="utf-8") + "\n\n")
                if problem:
                    log.write(f"Turn failed. {problem}\n")
                    run["failed_turn"] = number
                log.flush()
                record.write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
                if problem:
                    raise ValueError(f"Turn {number}: {problem}")


def main(argv: Optional[list[str]] = None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--journey", required=True, type=Path)
    parser.add_argument("--persona", required=True, type=Path)
    parser.add_argument("--terms", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--agent", required=True, choices=("codex", "claude"))
    parser.add_argument("--model", required=True)
    parser.add_argument("--effort", default="medium")
    args = parser.parse_args(argv)
    try:
        binary = find_binary(args.agent)
        if args.agent == "claude":
            help_text = subprocess.run([binary, "--help"], capture_output=True, text=True,
                                       check=True, timeout=30).stdout
            if any(flag not in help_text for flag in CLAUDE_ISOLATION if flag.startswith("--")):
                raise ValueError("This Claude CLI lacks the isolation flags. Run the reader by hand.")
        check_instructions(args.agent)
        run_pass(args, binary)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
