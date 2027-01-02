#!/usr/bin/env python3
"""validate.py — the checks every commit to this collection passes.

- Every plugin in .claude-plugin/marketplace.json has a manifest whose name matches, and neither the manifest nor
  the entry pins a version.
- Every skill: SKILL.md with frontmatter; `name` equals its folder; `description`
  present and at most 1024 characters (the Agent Skills limit).
- No plugin commands: Codex doesn't load them, so a workflow the user starts is a user-invoked skill.
- Every skill says how to tell it worked (`## How you can tell it worked`), and every file its
  SKILL.md names under references/, scripts/ and the like exists in its own folder (or in the
  skill named on the same line): a skill works from its folder alone.
- A user-invoked skill carries both flags: `disable-model-invocation: true` in SKILL.md (Claude
  Code) and `agents/openai.yaml` with `allow_implicit_invocation: false` (Codex). Either alone
  leaves the description in the other agent's context.
- The descriptions of the skills an agent can load on its own total at most MAX_LISTED characters,
  each at most MAX_LISTED_EACH: those are always in context, and both agents cut them to a budget.
- The SKILL.md files total at most MAX_SKILL_BYTES_TOTAL bytes, and none exceeds MAX_SKILL_BYTES_EACH.
- Every "the `x` skill" names a skill in the collection, and none names a user-invoked one: an
  agent cannot load those, so other skills name their command instead.
- A count of the skills stated in README.md or the marketplace's description is the count: the
  description opens with it, and nothing else moves it when a skill is added.
- Code two skills share stays the same in both: a whole file (COPIES) or a marked block (SHARED_BLOCKS).
- No generated clutter (__pycache__, .pyc) in the tree.
- The shared planning prompt in start-here and WALKTHROUGH stays identical from "Create a plan." on.
- The wrappers' regression tests pass, and so does
  tools/test_discover_mcp.mjs, which runs the MCP discovery scripts from outside the app.
- Every script a skill carries parses as Python 3.9, and one that writes `X | Y` in an annotation
  imports `annotations` from __future__: macOS ships Python 3.9 as python3.
- No leaks into any tracked file: local paths, the author's names outside their allowed places, and
  the private product and repository names listed in tools/leaks.local.txt (untracked: the public
  repository must not carry the list itself).
- No reference a reader cannot resolve: "the template", `AGENTS.md § <n>`, name-mapping notes.
- `claude plugin validate .` passes, when the Claude Code CLI is installed.
- With VALIDATE_STRICT set (the hosted Tests run), a missing PyYAML or Claude Code CLI is an error,
  not a fallback: a green run then means what a strict local one does, the private names apart.

    python tools/validate.py
"""
import ast
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_DESCRIPTION = 1024
# Always-loaded descriptions (AGENTS.md, rule 7). 6,600 characters, names included, is about 2,900 tokens.
MAX_LISTED = 6600
MAX_LISTED_EACH = 300
# SKILL.md bodies (AGENTS.md, rule 10): a skill loads its whole body when it starts, so the files only grow by a
# cut elsewhere or the owner's raise. Today's sizes, 2026-11-18, rounded up to the next thousand bytes.
MAX_SKILL_BYTES_TOTAL = 629_000
MAX_SKILL_BYTES_EACH = 38_000

# Names that must never reach the repository outside their allowed places (AGENTS.md, rule 1).
# Matched case-insensitively. Private names are not listed here: this file is public, so they
# live in tools/leaks.local.txt (untracked), one regular expression a line.
LEAKS = [r"\bStaygreen\b", r"\bAskOne\b", r"\bAFK[ -]?Pilot\b", r"productcompass\.pm",
         r"[A-Za-z]:[\\/](GitHub|Users)[\\/]", r"\bTPC\b"]
LOCAL_LEAKS = ROOT / "tools" / "leaks.local.txt"
STRICT = bool(os.environ.get("VALIDATE_STRICT"))
if LOCAL_LEAKS.exists():
    LEAKS += [s.strip() for s in LOCAL_LEAKS.read_text(encoding="utf-8").splitlines()
              if s.strip() and not s.lstrip().startswith("#")]
# A leak pattern allowed in named places only, each with the owner's decision (AGENTS.md, rule 1).
# The places are regular expressions matched against the whole repository-relative path.
LEAK_EXCEPTIONS = {
    # The author's public monitoring product, the collection's default monitor, named with a
    # disclosure in its skill, in app-lifecycle's default choices and in the READMEs' monitoring
    # lines, and in the rule that allows it (owner, 2026-10-27, widened 2026-11-02).
    r"\bStaygreen\b": (r"app-stack/skills/uptime-monitoring/.*", r"app-stack/skills/app-lifecycle/SKILL\.md",
                        r"app-stack/skills/app-lifecycle/references/(?:default-choices|capabilities|stages)\.md",
                        r"app-stack/README\.md", r"README\.md", r"CASE-STUDIES\.md", r"AGENTS\.md"),
    # The author's live products, named with their sites in the root README and CASE-STUDIES.md as
    # the products the skills' cases come from (owner, 2026-11-03; the fourth, 2026-12-08).
    r"\bAskOne\b": (r"README\.md", r"CASE-STUDIES\.md", r"AGENTS\.md"),
    r"\binwitness": (r"README\.md", r"CASE-STUDIES\.md", r"AGENTS\.md"),
    r"\bAFK[ -]?Pilot\b": (r"README\.md", r"CASE-STUDIES\.md", r"AGENTS\.md"),
    # The author's newsletter: linked from the root and pack READMEs; the author's address in the manifests.
    r"productcompass\.pm": (r"(?:[^/]+/)?README\.md", r"(?:[^/]+/)?\.claude-plugin/[^/]+\.json"),
}
# References a reader can't resolve, because they don't have the template these skills came
# from (AGENTS.md, rule 4). Matched case-insensitively.
UNRESOLVED = [r"\bthe template\b", r"\btemplate's\b", r"AGENTS\.md\s*§\s*\d", r"names in these files"]

errors, warnings = [], []
# A file a skill carries so a skill or example works on its own (AGENTS.md, rule 5), and the one it copies.
COPIES = {
    "ai-shipping/skills/ship-check/scripts/review.py": "ai-shipping/skills/independent-review/scripts/review.py",
    # Each runtime's example can be copied as a directory. Only the knowledge agent's instructions differ.
    "app-stack/skills/embedded-agents/examples/agent-sdk/knowledge-agent/knowledge/jtbd.md":
        "app-stack/skills/embedded-agents/examples/messages-api/knowledge-agent/knowledge/jtbd.md",
    "app-stack/skills/embedded-agents/examples/agent-sdk/knowledge-agent/knowledge/llms.md":
        "app-stack/skills/embedded-agents/examples/messages-api/knowledge-agent/knowledge/llms.md",
    "app-stack/skills/embedded-agents/examples/agent-sdk/knowledge-agent/knowledge/okrs.md":
        "app-stack/skills/embedded-agents/examples/messages-api/knowledge-agent/knowledge/okrs.md",
    "app-stack/skills/embedded-agents/examples/agent-sdk/knowledge-agent/knowledge/product-strategy.md":
        "app-stack/skills/embedded-agents/examples/messages-api/knowledge-agent/knowledge/product-strategy.md",
    "app-stack/skills/embedded-agents/examples/agent-sdk/knowledge-agent/knowledge/product-vision.md":
        "app-stack/skills/embedded-agents/examples/messages-api/knowledge-agent/knowledge/product-vision.md",
    "app-stack/skills/embedded-agents/examples/agent-sdk/knowledge-agent.live.test.ts":
        "app-stack/skills/embedded-agents/examples/messages-api/knowledge-agent.live.test.ts",
    "app-stack/skills/embedded-agents/examples/agent-sdk/research-agent/.mcp.json":
        "app-stack/skills/embedded-agents/examples/messages-api/research-agent/.mcp.json",
    "app-stack/skills/embedded-agents/examples/agent-sdk/research-agent/AGENTS.md":
        "app-stack/skills/embedded-agents/examples/messages-api/research-agent/AGENTS.md",
    "app-stack/skills/embedded-agents/examples/agent-sdk/research-agent.live.test.ts":
        "app-stack/skills/embedded-agents/examples/messages-api/research-agent.live.test.ts",
}
# A block two files share, from the line holding the first marker to the line before the second: (copy, source,
# first, second). The file tools decide what an agent may read, so a fix in one wrapper must reach the other.
SHARED_BLOCKS = [("app-stack/skills/embedded-agents/templates/managed/agent.ts",
                  "app-stack/skills/embedded-agents/templates/messages-api/agent.ts",
                  "// ── Files the agent may read", "// ── The request and the run"),
                 ("app-stack/skills/embedded-agents/templates/agent-sdk/agent.ts",
                  "app-stack/skills/embedded-agents/templates/messages-api/agent.ts",
                  "/** One counter per message, shared by all of the lead's consult tools. */",
                  "/** A caller tool spec for the lead. Wrap it with agentTool like any other spec. */"),
                 ("app-stack/skills/embedded-agents/templates/managed/agent.ts",
                  "app-stack/skills/embedded-agents/templates/messages-api/agent.ts",
                  "/** One counter per message, shared by all of the lead's consult tools. */",
                  "/** A caller tool spec for the lead. Wrap it with agentTool like any other spec. */")]


def frontmatter(text):
    """Parse a skill's frontmatter: with PyYAML when installed (what agents' loaders do),
    else a flat key: value reader that handles block scalars."""
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return None
    try:
        import yaml
        data = yaml.safe_load(text[3:end])
        if not isinstance(data, dict):
            return None
        return {k: (v.strip() if isinstance(v, str) else v) for k, v in data.items()}
    except ImportError:
        pass
    except Exception as e:  # invalid YAML is what an agent's loader would choke on
        errors.append(f"frontmatter is not valid YAML: {e}")
        return None
    lines, out, key, block = text[3:end].strip("\n").splitlines(), {}, None, []
    for line in lines:
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if m and not line.startswith(" "):
            if key and block:
                out[key] = " ".join(s.strip() for s in block).strip()
            key, value, block = m.group(1), m.group(2).strip(), []
            if value in ("|", ">", "|-", ">-"):
                continue
            value = value.strip('"').strip("'") if value[:1] in "\"'" else value
            out[key] = {"true": True, "false": False}.get(value, value)
            key = None
        elif key is not None:
            block.append(line)
    if key and block:
        out[key] = " ".join(s.strip() for s in block).strip()
    return out


def check_plugins():
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    for plugin in market["plugins"]:
        base = ROOT / plugin["source"]
        manifest = base / ".claude-plugin" / "plugin.json"
        if not manifest.exists():
            errors.append(f"{plugin['name']}: no {manifest.relative_to(ROOT)}")
            continue
        data = json.loads(manifest.read_text(encoding="utf-8"))
        # A pinned version keeps every install on its cached copy until the string changes, however many commits
        # land (Claude Code's plugin docs, read 2026-10-29); without one, the commit is the version.
        if "version" in data or "version" in plugin:
            where = manifest.relative_to(ROOT) if "version" in data else f".claude-plugin/marketplace.json ({plugin['name']})"
            errors.append(f"{where}: pins a version, so installs never receive new commits")
        if data.get("name") != plugin["name"]:
            errors.append(f"{manifest.relative_to(ROOT)}: name {data.get('name')!r} != {plugin['name']!r}")
        readme = base / "README.md"
        pack_text = readme.read_text(encoding="utf-8") if readme.exists() else ""
        if not pack_text:
            errors.append(f"{plugin['name']}: no README.md")
        root_text = (ROOT / "README.md").read_text(encoding="utf-8")
        for skill_md in sorted(base.glob("skills/*/SKILL.md")):
            check_skill(skill_md)
            name = skill_md.parent.name
            for where, text in ((f"{plugin['name']}/README.md", pack_text), ("README.md", root_text)):
                if text and f"`{name}`" not in text and f"**{name}**" not in text:
                    errors.append(f"{where}: skill {name!r} is not listed")
        for cmd in sorted(base.glob("commands/*.md")):
            errors.append(f"{cmd.relative_to(ROOT)}: Codex doesn't load plugin commands; make it a skill "
                          "the user starts (AGENTS.md, rule 7)")


skills = {}  # name -> {"rel": path, "listed": bool, "description": str}


def implicit_policy(skill_dir):
    """The Codex policy in agents/openai.yaml: False, True, or None when there is no file."""
    f = skill_dir / "agents" / "openai.yaml"
    if not f.exists():
        return None
    try:
        import yaml
        data = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        value = (data.get("policy") or {}).get("allow_implicit_invocation", True)
    except ImportError:
        m = re.search(r"allow_implicit_invocation:\s*(\w+)", f.read_text(encoding="utf-8"))
        value = m.group(1) if m else True
    except Exception as e:
        errors.append(f"{f.relative_to(ROOT)}: not valid YAML: {e}")
        return None
    return {"true": True, "false": False}.get(value, value) if isinstance(value, str) else value


def check_skill(skill_md):
    rel = skill_md.relative_to(ROOT)
    text = skill_md.read_text(encoding="utf-8")
    fm = frontmatter(text)
    if fm is None:
        errors.append(f"{rel}: no frontmatter")
        return
    folder = skill_md.parent.name
    if fm.get("name") != folder:
        errors.append(f"{rel}: name {fm.get('name')!r} != folder {folder!r}")
    desc = fm.get("description", "")
    if not desc:
        errors.append(f"{rel}: no description")
    elif len(desc) > MAX_DESCRIPTION:
        errors.append(f"{rel}: description is {len(desc)} characters (max {MAX_DESCRIPTION})")
    flag = fm.get("disable-model-invocation", False)
    if not isinstance(flag, bool):
        errors.append(f"{rel}: disable-model-invocation must be true or false, not {flag!r}")
    user_only, policy = flag is True, implicit_policy(skill_md.parent)
    if user_only and policy is not False:
        errors.append(f"{rel}: user-invoked in Claude Code but not in Codex: add agents/openai.yaml "
                      "with policy: allow_implicit_invocation: false")
    if policy is False and not user_only:
        errors.append(f"{rel}: user-invoked in Codex but not in Claude Code: add disable-model-invocation: true")
    skills[folder] = {"rel": rel, "listed": not user_only, "description": desc, "dir": skill_md.parent}
    if "\n## How you can tell it worked\n" not in text:
        errors.append(f"{rel}: no '## How you can tell it worked' section (AGENTS.md, rule 9)")
    if not user_only and len(desc) > MAX_LISTED_EACH:
        errors.append(f"{rel}: an agent can load it, so its description is always in context: "
                      f"{len(desc)} characters (max {MAX_LISTED_EACH})")
    check_receipts(rel, text, skill_md.parent / "receipts.md")
    check_reference_stories(skill_md.parent)


DATED = re.compile(r"(?<![\dA-Za-z])(?:19|20)\d\d[-/](?:0[1-9]|1[0-2])(?![\dA-Za-z])")   # a date or a month: 2026-11-07, 2026-10
WORKED = "\n## How you can tell it worked\n"


def check_receipts(rel, text, receipts):
    """AGENTS.md rules 2 and 3. A SKILL.md carries no date or month at all: a story ("(`2026-09-16`, a review
    round found ...)"), an owner's preference ("(author preference, `2026-10-22`, ...)") and the evidence for a
    platform fact ("observed `2026-11-07`", "read on `2026-10-29`", "Known on `2026-12-07`:") all belong in
    the skill's receipts.md, under the rule they support. A file under references/ keeps the date of a platform
    fact, and a story there moves too (check_reference_stories). Where a receipts.md exists, every heading there is a rule the skill states in bold, in SKILL.md or in a file under
    its references, and the last line before '## How you can tell it worked' names the file."""
    for m in DATED.finditer(text):
        line = text.count("\n", 0, m.start()) + 1
        start = max(0, m.start() - 30)
        errors.append(f"{rel}:{line}: {text[start:m.end() + 10]!r} carries a date; it belongs in the skill's "
                      "receipts.md, under the rule it supports (AGENTS.md, rules 2 and 3)")
    if not receipts.exists():
        return
    # A rule moved from SKILL.md into the skill's own references keeps its story here, so a heading may name either.
    texts = [text] + [p.read_text(encoding="utf-8") for d in ("references", "reference")
                      for p in sorted((receipts.parent / d).rglob("*.md"))]
    leads = {m.group(1).strip() for t in texts for m in re.finditer(r"\*\*(.+?)\*\*", t)}
    for heading in re.findall(r"(?m)^## (.+)$", receipts.read_text(encoding="utf-8")):
        if heading.strip() not in leads:
            errors.append(f"{receipts.relative_to(ROOT)}: heading {heading!r} is not a bold rule in SKILL.md "
                          "or its references (AGENTS.md, rule 2)")
    if WORKED in text:
        before = [l for l in text.split(WORKED, 1)[0].splitlines() if l.strip()]
        if not before or "`receipts.md`" not in before[-1]:
            errors.append(f"{rel}: the line before '## How you can tell it worked' does not point to "
                          "`receipts.md` (AGENTS.md, rule 2)")


# A long parenthesis that opens with its date: "(`2026-09-16`, a review round found ...)". A fact opens with how it
# is known: "(observed `2026-09-16`: ...)", "(measured ...)", "(read ...)".
STORY_START = re.compile(r"\(`?20\d\d-\d\d-\d\d")
MAX_STORY = 110


def reference_stories(text):
    """(line number, story) for each long dated story in a reference file's text. A story may wrap over lines and
    hold parentheses of its own; it ends with its paragraph."""
    stories = []
    for start in STORY_START.finditer(text):
        blank = re.compile(r"\n[ \t]*\r?\n").search(text, start.start())
        depth = 0
        for i in range(start.start(), blank.start() if blank else len(text)):
            depth += (text[i] == "(") - (text[i] == ")")
            if depth == 0:
                if i + 1 - start.start() > MAX_STORY:
                    stories.append((text.count("\n", 0, start.start()) + 1, text[start.start():i + 1]))
                break
    return stories


def check_reference_stories(skill_dir):
    """AGENTS.md rule 2: a story in a reference file belongs in the skill's receipts.md."""
    for d in ("references", "reference"):
        for p in sorted((skill_dir / d).rglob("*.md")):
            for n, story in reference_stories(p.read_text(encoding="utf-8")):
                errors.append(f"{p.relative_to(ROOT).as_posix()}:{n}: {story[:60]!r} is a dated story; move it to the "
                              "skill's receipts.md, or open a fact with how it is known: observed, measured, read "
                              "(AGENTS.md, rule 2)")


def check_listing():
    listed = sum(len(s["description"]) for s in skills.values() if s["listed"])
    if listed > MAX_LISTED:
        errors.append(f"always-loaded descriptions total {listed} characters (max {MAX_LISTED})")
    # A bare path in backticks, or one after `<skill dir>/` inside a command line.
    own_file = re.compile(r"(?:`|<skill dir>/)((?:references|reference|scripts|assets|templates|examples)/[A-Za-z0-9_./-]*[A-Za-z0-9_-])")
    for name, s in skills.items():
        # A merged skill's procedures live under its references, so their paths are held too (round 205).
        # ui-design's collections.md quotes other collections' own files, which this skill doesn't carry.
        docs = [s["dir"] / "SKILL.md"] + sorted(p for d in ("references", "reference")
                                                 for p in (s["dir"] / d).glob("*.md")
                                                 if p.relative_to(ROOT).as_posix()
                                                 != "app-stack/skills/ui-design/references/collections.md")
        for doc in docs:
            for n, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):
                for f in own_file.findall(line):
                    f = f.rstrip(".")
                    if not (s["dir"] / f).exists() and not any(
                            o in line and (t["dir"] / f).exists() for o, t in skills.items()):
                        errors.append(f"{doc.relative_to(ROOT).as_posix()}:{n}: names {f}, "
                                      "which is not in the skill's folder")
    sizes = {s["rel"]: len((s["dir"] / "SKILL.md").read_bytes().replace(b"\r\n", b"\n")) for s in skills.values()}
    if sum(sizes.values()) > MAX_SKILL_BYTES_TOTAL:
        errors.append(f"SKILL.md files total {sum(sizes.values())} bytes (max {MAX_SKILL_BYTES_TOTAL}): "
                      "cut before adding, or ask the owner to raise it")
    for rel, size in sizes.items():
        if size > MAX_SKILL_BYTES_EACH:
            errors.append(f"{rel}: {size} bytes (max {MAX_SKILL_BYTES_EACH} for one SKILL.md)")
    named = re.compile(r"the `([a-z0-9-]+)` skill")
    for p in ROOT.glob("*/skills/*/**/*.md"):
        own = p.relative_to(ROOT).parts[2]
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            for name in named.findall(line):
                where = f"{p.relative_to(ROOT)}:{n}"
                if name not in skills:
                    errors.append(f"{where}: names a skill the collection doesn't have: {name!r}")
                elif not skills[name]["listed"] and name != own:
                    errors.append(f"{where}: {name!r} is user-invoked, so an agent can't load it; "
                                  "name its command instead")
    return listed


def check_counts():
    """The public description states how many skills there are; a new skill must move the number."""
    total, own = len(skills), sum(s["listed"] for s in skills.values())
    stated = re.compile(r"\b(\d+) agent skills\b|\bof the (\d+) skills\b( that start themselves)?")
    for rel in ("README.md", ".claude-plugin/marketplace.json"):
        for n, line in enumerate((ROOT / rel).read_text(encoding="utf-8").splitlines(), 1):
            for m in stated.finditer(line):
                want, kind = (own, " that load on their own") if m.group(3) else (total, "")
                if int(m.group(1) or m.group(2)) != want:
                    errors.append(f"{rel}:{n}: says {m.group(1) or m.group(2)} skills; the collection has {want}{kind}")


RETIRED = ("codex-agents", "claude-agents", "grok-agents", "gemini-agents", "chatgpt-plugin",
           "security-audit-static", "performance-audit-static",
           "embedded-agents-design", "embedded-agents-messages-api", "embedded-agents-agent-sdk",
           "embedded-agents-managed")


def check_retired():
    """A skill merged into another is named by its new home, never its old name (2026-11-26: seven skills
    became references of `delegation`, `mcp-server` and `static-audit`). Receipts keep their history."""
    old = re.compile(r"\b(" + "|".join(RETIRED) + r")\b(?!\.md)")
    places = [*ROOT.glob("*/skills/**/*"), *ROOT.glob("*/README.md"), *ROOT.glob("*/.claude-plugin/plugin.json"),
              *(ROOT / f for f in ("README.md", "AGENTS.md", "WALKTHROUGH.md", "CASE-STUDIES.md",
                                   ".claude-plugin/marketplace.json"))]
    for p in places:
        if not p.is_file() or p.name == "receipts.md" or p.suffix not in (".md", ".py", ".json", ".yaml", ".yml"):
            continue
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if m := old.search(line):
                errors.append(f"{p.relative_to(ROOT).as_posix()}:{n}: names {m.group(1)!r}, a skill that was merged "
                              "into another; name its new home (AGENTS.md, rule 4)")


def check_tree():
    for p in ROOT.rglob("*"):
        if ".git" in p.parts:
            continue
        if p.name == "__pycache__" or p.suffix == ".pyc":
            errors.append(f"generated file in tree: {p.relative_to(ROOT)}")
    unresolved = re.compile("|".join(UNRESOLVED), re.IGNORECASE)
    # Every tracked file is public, so the leak check reads all of them (2026-10-28: going public,
    # sources.json and the validator's own name list carried private repository names that a check
    # reading only the skills and READMEs never saw). New files count before they are added; ignored
    # files (the local lists) don't. Outside git, every file in the tree.
    ls = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--cached", "--others", "--exclude-standard"],
                        capture_output=True, text=True, encoding="utf-8")
    files = [ROOT / f for f in ls.stdout.splitlines()] if ls.returncode == 0 else [
        f for f in ROOT.rglob("*") if ".git" not in f.parts]
    for p in files:
        rel = p.relative_to(ROOT).as_posix()
        readme = re.fullmatch(r"[^/]+/README\.md", rel) is not None
        if not p.is_file() or p.suffix not in (".md", ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".sql", ".json", ".sh",
                                               ".ps1", ".txt", ".html", ".yaml", ".yml"):
            continue
        allowed = [pat for pat, places in LEAK_EXCEPTIONS.items()
                   if any(re.fullmatch(pl, rel) for pl in places)]
        leak = re.compile("|".join(pat for pat in LEAKS if pat not in allowed), re.IGNORECASE)
        skill_text = "skills" in p.parts or readme
        body = p.read_text(encoding="utf-8", errors="replace")
        if rel not in ("tools/validate.py", "tools/test_validate.py"):   # they hold the words they look for
            errors.extend(f"{rel}:{n}: British spelling {word!r}; use the American one" for n, word in british(body))
        for n, line in enumerate(body.splitlines(), 1):
            if m := leak.search(line):
                errors.append(f"{rel}:{n}: leak {m.group(0)!r}")
            if skill_text and (m := unresolved.search(line)):
                errors.append(f"{rel}:{n}: assumes the reader has the template: {m.group(0)!r}")


def check_copies():
    for copy, source in COPIES.items():
        if not (ROOT / source).is_file():
            errors.append(f"{source}: missing, and {copy} is its copy")
        elif not (ROOT / copy).is_file() or (ROOT / copy).read_bytes() != (ROOT / source).read_bytes():
            errors.append(f"{copy}: not the same as {source}; copy it again")
    for copy, source, first, second in SHARED_BLOCKS:
        blocks = []
        for rel in (copy, source):
            text = (ROOT / rel).read_text(encoding="utf-8") if (ROOT / rel).is_file() else ""
            if text.count(first) != 1 or text.count(second) != 1 or text.index(first) > text.index(second):
                errors.append(f"{rel}: the block from {first!r} to {second!r} is not there once")
            else:
                blocks.append(text[text.index(first):text.index(second)])
        if len(blocks) == 2 and blocks[0] != blocks[1]:
            errors.append(f"{copy}: its block from {first!r} differs from {source}; copy it again")


def check_review_tests():
    """The scripts' regression tests run wherever the validator does, the hosted run included. They share nothing, so
    they run side by side, four at a time."""
    commands = [(test, sys.executable, "-B") for test in (
        "tools/test_review.py", "tools/test_codex.py", "tools/test_check_budgets.py", "tools/test_validate.py",
        "product/skills/newcomer-check/scripts/test_newcomer_check.py",
        "agent-teams/skills/delegation/scripts/test_claude_agent.py")]
    node = shutil.which("node")
    if node:
        commands += [(test, node) for test in ("tools/test_discover_mcp.mjs", "tools/test_owner_headline.cjs")]
    else:
        (errors if STRICT else warnings).append("node not found; skipped the tests that need it")

    def run(command):
        test, *program = command
        return test, subprocess.run([*program, str(ROOT / test)], capture_output=True, text=True, encoding="utf-8",
                                    errors="replace", cwd=ROOT)

    with ThreadPoolExecutor(max_workers=4) as pool:
        for test, done in pool.map(run, commands):
            if done.returncode != 0:
                errors.append(f"{test} failed: " + (done.stdout + done.stderr)[-2000:])


def check_plan_prompt_copies():
    """The two entry points must give the owner the same planning prompt."""
    paths = ("product/skills/start-here/SKILL.md", "WALKTHROUGH.md")
    prompts = []
    for path in paths:
        text = (ROOT / path).read_text(encoding="utf-8")
        matches = re.findall(r"(?m)^(?:<the change, in your words>|The first version of the product in the accepted proposal)\. (Create a plan\..+)$", text)
        if len(matches) != 1:
            errors.append(f"{path}: expected one shared planning prompt; found {len(matches)}")
            return
        prompts.append(matches[0])
    if prompts[0] != prompts[1]:
        errors.append("WALKTHROUGH.md: planning prompt differs from product/skills/start-here/SKILL.md; copy it again")


def check_python_floor():
    """Every script a skill carries runs on Python 3.9, macOS's stock python3 (2026-10-31: three
    scripts' `str | None` annotations raised TypeError there before anything ran)."""
    for p in sorted(ROOT.glob("*/skills/**/*.py")):
        rel = p.relative_to(ROOT).as_posix()
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"), filename=rel, feature_version=(3, 9))
        except SyntaxError as e:
            errors.append(f"{rel}:{e.lineno}: syntax Python 3.9 can't parse: {e.msg}")
            continue
        if any(isinstance(n, ast.ImportFrom) and n.module == "__future__"
               and any(a.name == "annotations" for a in n.names) for n in tree.body):
            continue
        for n in ast.walk(tree):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                a = n.args
                anns = [x.annotation for x in [*a.posonlyargs, *a.args, *a.kwonlyargs, a.vararg, a.kwarg]
                        if x is not None and x.annotation is not None] + ([n.returns] if n.returns else [])
            elif isinstance(n, ast.AnnAssign):
                anns = [n.annotation]
            else:
                continue
            for ann in anns:
                if any(isinstance(x, ast.BinOp) and isinstance(x.op, ast.BitOr) for x in ast.walk(ann)):
                    errors.append(f"{rel}:{ann.lineno}: an `X | Y` annotation fails on Python 3.9 "
                                  "without `from __future__ import annotations`")
                    break


# American spelling, in text and code alike (owner, 2026-12-29). Common British forms only, so a word missing here can
# slip by. SPELLING_KEPT holds other people's words and a provider's value, which stay as they were written.
BRITISH = re.compile(
    r"\b(?:\w*(?:behaviour|colour|favour|honour|neighbour|labour)\w*|\w*judgements?|acknowledgements?|(?:un|mis)?labell(?:ed|ing)"
    r"|licences?|cent(?:res?|red|ring)|greys?|greyed|analys(?:ers?|ed|ing)|cancell(?:ed|ing)|catalogues?|artefacts?|whilst|learnt"
    r"|(?:\w*(?:organ|recogn|normal|summar|serial|author|synchron|initial|apolog|custom|priorit|minim|maxim|standard|categor"
    r"|util|visual|token|random|memor|sanit|personal|parameter|neutral|parallel))is(?:e|ed|es|ing|ation|ations|er|ers|able))\b",
    re.IGNORECASE)
SPELLING_KEPT = ("according to your judgement", "a coloured rail or header")
SPELLING_VALUE = re.compile(r"""(["'`])cancelled\1""")   # a provider's or a product's status value, quoted as code


def british(text):
    """(line, word) for each British spelling outside the kept phrases."""
    found = []
    for n, line in enumerate(text.splitlines(), 1):
        for kept in SPELLING_KEPT:
            line = line.replace(kept, "")
        line = SPELLING_VALUE.sub("", line)
        found += [(n, m.group(0)) for m in BRITISH.finditer(line)]
    return found


def check_cli():
    claude = shutil.which("claude")
    if not claude:
        (errors if STRICT else warnings).append("claude CLI not found; skipped `claude plugin validate`")
        return
    p = subprocess.run([claude, "plugin", "validate", str(ROOT)], capture_output=True, text=True, encoding="utf-8")
    if p.returncode:
        errors.append("claude plugin validate failed:\n" + (p.stdout + p.stderr).strip())


def main():
    sys.stdout.reconfigure(errors="backslashreplace")
    if STRICT:
        try:
            import yaml  # noqa: F401
        except ImportError:
            errors.append("PyYAML not installed; frontmatter would be read by the flat fallback, not as agents read it")
    check_plugins()
    listed = check_listing()
    check_counts()
    check_retired()
    check_tree()
    check_copies()
    check_plan_prompt_copies()
    check_review_tests()
    check_python_floor()
    check_cli()
    for w in warnings:
        print(f"warning: {w}")
    for e in errors:
        print(f"error: {e}")
    n = sum(s["listed"] for s in skills.values())
    print(f"{n} of {len(skills)} skills load on their own; their descriptions total {listed} characters")
    if errors:
        print(f"{len(errors)} error(s)")
    elif LOCAL_LEAKS.exists():
        print("ok")
    else:
        print("ok, except that private names were not checked: no tools/leaks.local.txt here")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
