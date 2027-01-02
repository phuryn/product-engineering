[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=flat-square)](https://github.com/phuryn/product-engineering/blob/main/LICENSE.md)
[![Tests](https://github.com/phuryn/product-engineering/actions/workflows/tests.yml/badge.svg)](https://github.com/phuryn/product-engineering/actions/workflows/tests.yml)
[![Companion: pm-skills](https://img.shields.io/badge/companion-pm--skills-blue)](https://github.com/phuryn/pm-skills)

# Product Engineering

39 agent skills from shipping four live products: decide what to build, build it with Claude Code or Codex, have a second model review it, release it.

**Lost at any point?** Type `/product:start-here` (Codex: `$product:start-here`) and say what you have. It tells you where the work stands and what's next. [Install](#install) first.

The skills work in Claude Code, Codex, Cursor, Gemini CLI, OpenCode, GitHub Copilot and any other agent that reads `SKILL.md` folders. Free, under the MIT License (two skills adapt third-party work, with its notice in their `NOTICE.md`), from [The Product Compass](https://www.productcompass.pm).

## Who it's for

- **Product managers, founders and designers who ship with coding agents.** No coding needed: you make the decisions and check the product, not every line of the code.
- **Engineers who build a product, not only the code.** That means deciding what to build, and running it in production with real users and real payments.
- **Anyone working with more than one agent**, where one session coordinates, another builds and a third reviews.

## What you get

- **Decisions backed by evidence, not hunches.** The agent reads what you shared and researches what's missing: alternatives, the market, what people say. It proposes informed hypotheses, each with its source, and asks only what the evidence can't decide.
- **You decide on what you can see, never the code.** One artifact holds research, high-fidelity key screens and open decisions; the build reads what you accepted. While agents work, what waits on you is on one page, each item with a recommendation. Once it's built and reviewed, you click through it. Before a release, you pick which optional checks of the docs, tests and code run.
- **Real users in days, not a spec in weeks.** Building is cheap now, and use beats intent. Build the first version with payment in days, put it in front of real users, and go round again with what they did. What people see comes first, because it's cheap: the landing, pricing and legal pages with the first screens, hard logic once the product is worth it.
- **All the way to paying users.** Nobody pays until payment works in production. The release gate, environments, authorization, billing, email and monitoring are in the collection, not left for later.
- **A second agent checks every change.** The session that wrote the code never clears it; only a change confined to wording, labels or links, or to a public page without app logic, may skip the check, and only with your agreement. At each phase's end, before every push that deploys and again before a release, a fresh reviewer that never saw the build reads the change, round after round, until nothing new is above low severity and nothing high or critical remains. By default that's the first installed of Codex, Claude Code and Grok; your agent instructions can name another.
- **Small work stays small.** A change you can check in a minute goes straight to the build and its check. Only a complex change gets a plan, and the agent writes it.

The process is the one in the [Product Engineering for PMs](https://www.productcompass.pm/p/product-engineering-for-pms) series, which builds a real SaaS app with it, step by step.

## From the first idea to paying users

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/lifecycle-dark.png">
  <img src="assets/lifecycle-light.png" width="800" alt="The process in eight steps around /product:start-here, which at any point says where the work stands and the next step. 1 Start: say what you have. 2 Proposal: check the key assumptions and screens, then decide, going round until it's right. 3 Plan, for complex changes only: question the assumptions, decide, and say “build it”, going round until it's right or back to the proposal. 4 Build, in phases: set up accounts and keys when asked. 5 Review, by a fresh agent that never saw the build, round after round until clean: you don't read the code. 6 Click-through, recommended: click through the key flows on a link; what you find goes into the next phase. 7 Release, when one is due: look over the evidence (the review, the tests, the security, performance and legal audits, the key flows) and say go. 8 Real users: bring what people did, and the next round starts again at step 1.">
</picture>

A change you can check in a minute skips to step 4. Each step with an example, from the first prompt to the next round: [WALKTHROUGH.md](WALKTHROUGH.md).

<details>
<summary>Each step in detail</summary>

| Step | You | Agents | Skills |
|---|---|---|---|
| **1. Start** | Say what you have: an idea, evidence from users, an agreed change, a bug or a release. | Read the request and the repository, and name the next step. | `start-here` |
| **2. Proposal** | Click through the key journeys first. Then read the research and key assumptions, make the open decisions, and accept or say what to change. It goes round until you accept. | Research what you didn't share: the alternatives people use and, while it's open, the segment. Propose a direction with every claim's source, the jobs map, high-fidelity screens on sample data, clickable key journeys, and the open decisions with recommendations. | `propose`, with `competitor-analysis`, `market-segments`, `beachhead-segment`, `value-proposition`, `value-curve`, `growth-loops`; `ui-design` for the screens |
| **3. Plan**, complex changes only | Review its key assumptions (how it read your ask, where it disagrees with you, what it needs you to decide) and the clickable journeys and open choices in the artifact. Question the ones that look wrong, decide, and say "build it"; it goes round until you do, or back to the proposal when the plan shows the proposal was wrong. | Open with the key assumptions, then plan whatever the build needs: phases and releases, a rough size in builder hours, the files and modules to change, how to test it, the acceptance criteria. Offer simpler versions where the plan adds a mechanism. For a new app, offer guided account setup now or later. Key journeys that change and choices left open go in the artifact. | `start-here` carries the prompt; `app-lifecycle` for a SaaS |
| **4. Build** | Pick when a stage offers options, such as a design direction. Create accounts and approve logins one at a time. The agent sets up development resources and keys. Keep keys out of chat. Production setup waits for go-live. | One session coordinates and another builds; no session reviews its own work. Tests and docs land with the change, and every fix with a test that failed before it. Before the first stranger is asked for anything, the legal pages are drafted from the code for you to approve. | `delegation` (with Codex, Claude Code and Grok as partners), `test-harness`, `code-review`, `ui-design`, `legal-pages` |
| **5. Review** | You don't review the code line by line. The low-severity findings the reviewer lists come to you. You can agree to skip the round for eligible wording, label or link changes. | Run a fresh review after the full gate, applicable visual checks, a newcomer check for new or materially changed journeys, and docs check. Review before deploying pushes, subject to the wording exception. Repeat after each fix until no introduced finding above Low and no High or Critical of any age remains. Use the reviewer your instructions name. By default the wrapper starts a fresh session with the first installed of Codex, Claude Code and Grok. | `independent-review`, `release-gate` § Stage and phase close; `ui-design` for the visual checks; `newcomer-check` |
| **6. Click-through** | When a phase changed what you see, click through its key user flows on a link. Allow 15 to 20 minutes for a mid-size app. Agree once to early previews on the test site. The agent suggests stopping to use the product once it does its key job. | When screens run and tests pass, update the test site unless someone is testing. Send the link, version, changes, actions, expected results and pending review. After phase close and any closing deploy, name the cleared state in the closing preview. Record unbuilt work. Fold feedback in before review when it arrives in time, and make later feedback stages of the phase in flight. Coding continues while you look. | `start-here`, `release-gate` § The owner's preview |
| **7. Release**, where the plan put one, not after every phase | On the first release the security, performance and legal audits run; after it, pick which deeper checks run, if any. Decide where a doc, the coverage map and the code disagree, because a doc rewritten to match faulty code blesses the bug. Check what the stage promised. Explore changed screens and shared surfaces, with a full sweep at go-live and for broad UI changes, then say go. Silence is not go. | On the first release, run the three audits once the review is clean, then review their fixes. Propose the deeper checks: the docs and the legal pages against the code, the coverage map, and on later releases the audits. Run the ones you pick. Review everything unreleased again until a round finds nothing introduced above Low and nothing High or Critical of any age; public-page work alone takes a shorter path you agreed to. Collect the evidence for every precondition, promote and verify that the reviewed build is serving. | `release-gate`, `static-audit`; when you pick them, `document-app` and `derive-tests` in check mode, `intended-vs-implemented` |
| **8. Real users** | Bring what people did: analytics, payments, support notes. | Run production: data, sign-in, payments, email, monitoring, and analytics that read back what people did without cookies. Weigh the new evidence against each hypothesis and propose the next round. | `product-analytics`, `environments`, `supabase-production`, `clerk-production`, `saas-authorization`, `transactional-email`, `uptime-monitoring`; `propose` |

</details>

## Built with it

Four live products by the author, built with coding agents from the first prototype to production. The skills' dated cases come from them.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/built-with-dark.png">
  <img src="assets/built-with-light.png" width="800" alt="Four live products built with these skills: AFK Pilot, AskOne, Staygreen and Inwitness, each with a screen from the product">
</picture>

[AFK Pilot](https://afkpilot.com) · [AskOne](https://askone.org) · [Staygreen](https://staygreen.io) · [Inwitness](https://inwitness.app)

What each one runs on, what's in it, and what the skills learned from it: [CASE-STUDIES.md](CASE-STUDIES.md).

## What's inside

Most start themselves when the work matches what they're for. You start four, marked below: `/<pack>:<skill>` in Claude Code (`/product:start-here`), `$<pack>:<skill>` in Codex, `/<skill>` (Codex: `$<skill>`) from a folder copied into a repository.

**product**: Deciding what to build

- `start-here` (you start it): Where the work stands, and the next step
- `propose`: Research, key screens and decisions in one artifact
- `competitor-analysis`: Up to five direct competitors, substitutes, and where to differ
- `market-segments`: Three to five segments, their jobs and pains
- `beachhead-segment`: The first segment to win
- `value-curve`: You against the alternatives, need by need
- `value-proposition`: The 6-part value proposition
- `newcomer-check`: Blind readers as your personas: do they get the page, and get their job done?
- `growth-loops`: Growth loops that compound

**ai-shipping**: Shipping an AI-built app you would sign

- `ship-check` (you start it): An app without docs, to a packet you sign
- `code-review`: Correctness, plus security and performance
- `independent-review`: A fresh reviewer, round after round
- `intended-vs-implemented`: Where the code differs from what it should do
- `shipping-artifacts`: The docs that make an app reviewable
- `release-gate`: Preview, go or no-go, promote, verify
- `test-harness`: Tests where green means something
- `document-app`: System docs written from the code
- `derive-tests`: The docs turned into a test-coverage map
- `static-audit`: Security risks, performance bottlenecks and legal claims checked against evidence

**agent-teams**: Other agents as partners

- `delegation`: The brief, what never delegates, and Codex, Claude Code or Grok as a peer, builder or reviewer; Gemini, through Google's Antigravity CLI, or Muse Code as a peer, builder or second opinion; Mistral Vibe or DeepSeek Harness as a peer, builder or stand-in reviewer

**agent-harness**: A reliable agent setup, with you in the loop

- `handover` (you start it): The note the next session starts from
- `retro` (you start it): A session's learnings, built into your setup
- `agent-instructions`: The AGENTS.md or CLAUDE.md every session reads
- `guardrail-hooks`: Rules turned into hooks
- `flight-deck`: A status board that survives compaction
- `windows-agent-shell`: The Windows traps that break agents

**app-stack**: A SaaS on Next.js, Supabase, Clerk and Netlify. Its `ui-design` also draws `propose`'s key screens, so install it beside `product`.

- `app-lifecycle`: Idea to production, stage by stage
- `saas-authorization`: Who may do what, per workspace
- `supabase-production`: The production database
- `clerk-production`: Sign-in, organizations and billing
- `environments`: Development and production kept apart
- `ui-design`: Every screen from a user's job, then designed, built and judged
- `transactional-email`: Email with receipts and one-click unsubscribe
- `legal-pages`: Terms, privacy policy and consent that match the code
- `product-analytics`: Cookieless recordings and heatmaps your agents read back
- `uptime-monitoring`: Knowing it's down before users do; Staygreen, made by the author, by default
- `mcp-server`: A remote MCP server, right the first time, and a ChatGPT plugin through OpenAI's review
- `embedded-agents`: Claude agents in your app, with an agent card, confirmation for irreversible actions and a reference for each runtime

**work-humanizer**: Work writing that reads like you wrote it, and still says what you said

- `work-humanizer`: Rewrites AI-sounding text from its facts rather than swapping words. Every number, name, commitment and caveat stays, with the hedges you chose ("about", "could"); nothing is invented, and the result is checked against your draft. Or it interviews you and builds the piece from your answers. How it was tested, against other humanizers: [phuryn/work-humanizer](https://github.com/phuryn/work-humanizer#what-the-test-found)

Each pack's `README.md` says more about every skill.

<details>
<summary>What the skills cost your agent</summary>

Your agent always carries the descriptions of the 35 skills that start themselves, about 2,500 tokens in Claude Code. A skill's full text loads only when it runs.

</details>

## Install

**The quickest way:** open your agent in the project's folder and ask in the chat:

```
Please install skills from phuryn/product-engineering on GitHub in this project only. Enable auto updates.
```

In Claude Code or the Claude desktop app, that turns the six packs on for this project only, updating in the background. Commit `.claude/settings.json` to share them with everyone on the repository, or ask for local scope to keep them to yourself. Then type `/product:start-here` and say what you have (in a terminal, run `/reload-plugins` first if it isn't found).

In Codex, plugins install for your user, in every project: run the Codex commands below, start a new session, then type `$product:start-here`. If your agent can't install from a prompt, use the commands below.

**Your first prompt**, by what you have (in Codex, `$` instead of `/`):

| You have | Type |
|---|---|
| An idea | `/product:start-here I have an idea for a booking tool tutors pay for monthly` |
| An app already built, without docs | `/ai-shipping:ship-check` |
| A bug | `/product:start-here sign-in fails on Safari` |
| No idea where things stand | `/product:start-here` |

One idea through every step, with what you'd see at each: [WALKTHROUGH.md](WALKTHROUGH.md).

**More than one agent?** Install in each one you work in, since Claude Code and Codex read skills from different places. A builder needs `app-stack` for screens and an MCP server; a reviewer starts without skills on purpose.

After installing, ask your agent to apply the `agent-instructions` skill once. It wires your AGENTS.md or CLAUDE.md so each installed pack is used when its work comes up; in a product that already has code, it also adds the tests those skills name that it lacks.

<details>
<summary>Install commands: Claude Code, Codex, any other agent</summary>

### Claude Code

```bash
claude plugin marketplace add phuryn/product-engineering
claude plugin install product@product-engineering
claude plugin install ai-shipping@product-engineering
claude plugin install agent-teams@product-engineering
claude plugin install agent-harness@product-engineering
claude plugin install app-stack@product-engineering
claude plugin install work-humanizer@product-engineering
```

These install for your user, in every project. Add `--scope project` to each line for this project only (`.claude/settings.json`, shared once committed), or `--scope local` for yourself here.

Then turn on updates, which third-party marketplaces don't do by default: `/plugin` → Marketplaces → `product-engineering` → enable auto-update. To update by hand: Update marketplace on the same screen, or `claude plugin update <pack>@product-engineering`. A session already running keeps the version it started with, even after `/reload-skills`. Type `/reload-plugins` in it, or restart it with `claude --resume` in its folder, on the machine that hosts it.

### Codex

```bash
codex plugin marketplace add phuryn/product-engineering
codex plugin add product@product-engineering   # and the other packs
```

Every skill runs in Codex. The four you start run only when you name them: `$product:start-here`, `$ai-shipping:ship-check`, `$agent-harness:handover`, `$agent-harness:retro`. The rest also start themselves when you ask in plain words. To update: `codex plugin marketplace upgrade product-engineering`, then a new session; a session you keep, such as a build's coordinator, reads its skills again instead.

When Claude Code hands a build to Codex, Codex reads only the packs installed in Codex, so install there what its builds need: `app-stack` for screens and an MCP server.

### Any other agent (Cursor, Gemini CLI, OpenCode, Copilot, Windsurf …)

```bash
npx skills add phuryn/product-engineering          # pick skills and agents interactively
npx skills update                             # later, to update
```

`npx skills` needs Node.js 22.20 or later; on an older Node, run `npx -p node@22 -p skills -c "skills add phuryn/product-engineering"`.

Or copy skill folders by hand into the folder your agent reads (`.agents/skills/`, `.claude/skills/`, `.cursor/skills/`, `~/.gemini/skills/` …). In your home folder, `~/.claude/skills/` reaches Claude Code, and `~/.agents/skills/` reaches Codex, Antigravity, Grok and Mistral Vibe. Leave `code-review` out of `~/.claude/skills/`: there it replaces Claude Code's built-in skill of the same name, while the plugin keeps both. Every skill works from its own folder alone; keep `LICENSE.md`, and the license and notice files in the skill's folder, with a copy you share. A skill both copied and installed as a pack loads twice: keep one, and prefer the pack, which updates.

</details>

## How it differs from collections written for engineers

Collections written for engineers who own their code do what they are for well: test-first code, in a vocabulary you review line by line. This one starts from a different place and checks a different thing.

| | Written for engineers | Product Engineering |
|---|---|---|
| **Starts from** | Your idea, sharpened by an interview | Evidence: research on the alternatives and the segment, then a proposal with every claim's source |
| **Questions** | About your idea; no market research | Up to three before the research, only what you alone know; the decisions after it, each with a recommended answer |
| **The spec** | A document, then tasks or tickets | One artifact with research, key screens and decisions; no tickets |
| **You check** | The code, line by line | Your decisions, in the proposal, the plan and one page of what waits on you; the release's evidence; and the product, clicking through every change you can see |
| **Tests** | Written first | Land with the change; every fix with a test that failed before it |
| **Reviewed by** | The session that wrote the code, or its subagents | A fresh reviewer that never saw the build, with Codex by default or a named alternative such as Grok |
| **Ends at** | The pull request, sometimes the deploy | Paying users: legal pages, sign-in, payments, email, analytics and monitoring in production, through a release you say go to; then the next round |

## Scripts

Some skills ship scripts: wrappers for Codex, Claude Code and reviews, and hook templates. They need Python 3.9+ and the CLI they drive; each skill says which. Nothing runs unless your agent runs it.

[`newcomer_check.py`](product/skills/newcomer-check/scripts/newcomer_check.py) gives a blind reader one screen per turn and saves the predictions and closing answers. Install Pillow to tile full-page screenshots.

## Related

- **[PM Skills](https://github.com/phuryn/pm-skills)**, free: discovery, prioritization, experimentation and go-to-market, beside this collection.
- **[work-humanizer](https://github.com/phuryn/work-humanizer)**, free: if writing that reads like you, and still says what you said, is all you want. It's the same skill as the `work-humanizer` pack here, so install one or the other.

## Updates and feedback

What changed in each version: [releases](https://github.com/phuryn/product-engineering/releases). Questions and reports: [open an issue](https://github.com/phuryn/product-engineering/issues).

## License

MIT: see [LICENSE.md](LICENSE.md).
