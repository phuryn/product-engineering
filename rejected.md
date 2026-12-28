# Rejected and deferred

Requests the collection decided not to take, or not yet: a skill, a pattern, a change of approach. Read this before proposing a new skill; reopen an entry only with new evidence, and say what it is. Upstream changes deliberately not ported are recorded with the skill's provenance (`skipped`, in `sources.json` or `sources.local.json`), not here.

Each entry: the date, the request, **rejected** or **deferred**, the reason, the evidence, and who decided.

---

## Tickets: a spec cut into vertical slices on a tracker

- **2026-10-27 · rejected.**
- **Request:** a skill that turns a spec into tickets sized for one context window, as another public collection does.
- **Reason:** in this collection's process the unit of work is the artifact the owner reviews, and a plan only for a complex change (what to implement, how to test it, acceptance criteria). Tickets make a document about the code the thing the human checks, and the agents here own the code and review it for each other.
- **Evidence:** a monitoring product went from three days of research to a spec the owner reviewed, a prototype of every screen on simulated data and the build (`2026-10-16` to `2026-10-21`), and was in production by `2026-10-27`, with no tickets anywhere: the reviewed spec and prototype were the unit of work. The other collection's own docs call its spec "intended to be deleted immediately".
- **Decided by:** the owner, accepting the comparison's recommendation.

## Test-first as a skill

- **2026-10-27 · rejected.**
- **Request:** a test-driven-development skill: tests written first at agreed seams.
- **Reason:** what it protects is already a rule where it matters: a fix lands with a regression test whose failing half is run before the fix (the `test-harness` skill). Writing every test first makes the code the human checks; here the human checks the product.
- **Evidence:** `test-harness`'s `receipts.md`, § A bug fix lands with a regression test run against broken behaviour (`2026-10-23`: a fix's journey check passed on the commit before it, so the fix was reverted and the assertion kept).
- **Decided by:** the owner, accepting the comparison's recommendation.

## A glossary or domain-modeling skill

- **2026-10-27 · rejected.**
- **Request:** a shared glossary file and decision records every skill reads.
- **Reason:** the shared language here is the product itself, with its business objects visible on realistic data, and the system docs hold the roles, flows and rules (`shipping-artifacts`). Decisions already have a home: the decision log (`app-lifecycle`) and the proposal (`propose`).
- **Evidence:** none of the collection's receipts trace a defect to vocabulary drift.
- **Decided by:** the owner, accepting the comparison's recommendation.

## A code-shape or codebase-architecture skill

- **2026-10-27 · deferred.**
- **Request:** a skill for module boundaries, code structure and refactoring toward a design.
- **Reason:** no receipt yet. The collection adds a rule only from an observed failure.
- **Reopen when:** the review rounds on the next product show defects whose cause is the code's structure.
- **Decided by:** the owner, accepting the comparison's recommendation.

## Debugging as its own skill

- **2026-10-27 · rejected, in favour of a section in `test-harness`.**
- **Request:** a separate debugging skill.
- **Reason:** models already know that a fix should fail without the change and pass with it. The receipts show the failure is elsewhere: the agent's picture of the problem is wrong, so correct, green fixes don't move the symptom. That is one rule, now `test-harness` § When a fix doesn't land: after two such fixes, stop and get one observation that tells the explanations apart.
- **Evidence:** `2026-08-21`, a remote-control product: four rounds of correct, green fixes, none fixing what the owner saw; `2026-08-19`: a fix tested twice against the previous night's build.
- **Decided by:** the owner.

## An interview ("grilling") skill

- **2026-12-28 · partly reopened by the owner.** `propose` now asks up to three questions before researching a new idea, about what only the owner knows, and interviews at length when asked. New evidence: a blind reader stopped at a proposal that assumed they wanted to sell. Still rejected: a skill of its own, and deciding things in an interview.
- **2026-10-27 · rejected, in favour of `propose`.**
- **Request:** a skill that interviews the builder about the open decisions before anything is built.
- **Reason:** questions sharpen what the builder already thinks; they don't bring in what the builder doesn't know. Here the agent researches first and asks only what the evidence can't decide, inside `propose` (step 7).
- **Evidence:** the other collection's users: "10+ questions at once is unbearable", and decisions lost between the interview, the spec and the tickets.
- **Decided by:** the owner.

## Making `release-gate`, `grok-agents`, `delegation` and `app-lifecycle` user-invoked

- **2026-10-27 · rejected.**
- **Request:** mark the four process skills as started by the user only, to take their descriptions out of the agent's context.
- **Reason:** other skills and ordinary agent moments rely on loading them: before a push that deploys, before spawning a delegate, when planning a stage. In Claude Code an agent can't load a user-invoked skill at all, and in Codex it drops out of the list the agent chooses from, so the calls other skills make to them would stop working. The context cost was cut instead by rewriting every description, trigger first: from 24,767 characters for 32 skills to 5,576 for the 38 an agent can load, and in Claude Code from 9,143 tokens a turn to 2,423. Only workflows that are a whole session's work or a moment the user picks are user-invoked: `start-here`, `ship-check`, `handover`, `retro`.
- **Evidence:** the calls themselves (`app-lifecycle` § What holds at every stage, `test-harness` § The gate). Measured `2026-10-27`: in Claude Code 2.1.311 the Skill tool refuses such a skill ("cannot be used with Skill tool due to disable-model-invocation"); in Codex CLI 0.159.0 it is left out of the prompt's skill list, still runs when named with `$`, and can still be read by an agent that goes looking for the file.
- **Decided by:** the maintaining agent and Codex, converged over two rounds; confirmed by the owner on `2026-10-28` ("keep what works").

## Cutting the always-loaded descriptions to under 1,500 tokens

- **2026-10-28 · rejected.**
- **Request:** bring the descriptions an agent always has in context under 1,500 tokens a turn.
- **Reason:** the target came from dividing characters by four. Measured, the listing runs about 2.8 characters a token, so 1,500 tokens would mean descriptions of about 80 characters: room for the trigger and nothing else. At about 150 there is room for the trigger, a clause on what the skill does and, where a skill needs one, a clause that stops it starting on the wrong request (`propose`: "Not for agreed changes or bugs"; three others start "Only when"). The validator held the total to 6,000 characters then (rule 7 in `AGENTS.md`; 6,200 since `2026-11-14`).
- **Evidence:** measured `2026-10-27` in Claude Code 2.1.311: 5,576 characters of descriptions cost 2,423 tokens a turn, against 9,143 before the rewrite. The trigger evals passed 17 of 17 at this length, the must-not-start cases included; 80-character descriptions are untested.
- **Decided by:** the owner ("keep").

## A full rewrite of `competitor-analysis` for use inside `propose`

- **2026-10-27 · deferred.**
- **Request:** make the helper fit a proposal: fewer alternatives, substitutes and doing nothing included, no figures without a source.
- **Reason:** `propose` passes that narrower scope when it calls the helper. Two parts were taken on `2026-10-27`, after an independent review found the helper's output sections contradicting its own done-when: a figure with no source is now left out ("no source found"), and substitutes and doing nothing are named beside the competitors. Deferred: the rest of the rewrite, such as asking for fewer than five direct competitors.
- **Reopen when:** the helper is next used on its own, or the scoped call is seen to be ignored.
- **Decided by:** the maintaining agent and Codex.

## Merge "screens on sample data" into the first real slice when setup is done first

- **2026-11-02 · rejected.**
- **Request:** from an evals product's feedback (`2026-10-31`): when the owner hands over every account first and says "full implementation", `app-lifecycle`'s stage 3 (screens on sample data) has no reason to exist, so the stage table could say "merge 3 into 5 when setup is already done".
- **Reason:** stage 3 exists so the owner judges the product while nothing real is behind it, not because the accounts are missing. The skill already lets a plan merge, split or reorder stages, and the owner's word wins over the defaults (`app-lifecycle` § What binds, in order), so an owner who says "full implementation" gets it without a rule that invites skipping the cheapest point to change a screen.
- **Evidence:** `2026-10-22`, a monitoring product: ten minutes of its owner using a preview found six problems no review had.
- **Decided by:** the agent, on the owner's "implement the rest according to your judgement" (`2026-11-02`).

## Git commands in `claude-agents`' review mode

- **2026-11-02 · rejected.**
- **Request:** from the same feedback (`2026-11-01`): review mode's tools (Read, Grep, Glob) can't run `git diff`, so it could allow `Bash(git log:*)`, `Bash(git diff:*)` and `Bash(git show:*)` itself.
- **Reason:** an allow rule matches by prefix, and `git diff --output=<file>` writes, so a reviewer given it is no longer read-only. A review of commits already has a path: the review wrapper with `--reviewer claude` (then `grok-agents`', `independent-review`'s since `2026-11-02`) writes the range to a file the same fresh session reads. `claude-agents` said so where review mode is described; since `2026-11-26` that text is the `delegation` skill's Claude Code reference.
- **Evidence:** `git diff --output` is documented to write the diff to a file instead of stdout.
- **Decided by:** the agent, on the owner's "implement the rest according to your judgement" (`2026-11-02`).

## Recipes for budget-reserved sampling, estimators and paid-call accounting

- **2026-11-02 · deferred.**
- **Request:** from the same feedback (`2026-10-31` to `2026-11-01`, review rounds 13 to 16 of one surface): recipes for budget-reserved unbiased samples, inclusion weights across a budget change, conservative accounting after a lost paid response, transactionally maintained rate counters, and erasing verdict text while keeping numeric receipts.
- **Reason:** each was learned once, on one product, and lives in that product's own docs; a general rule written from one case would be guesswork. What was general from the same rounds went in: the stopping rule's pause for a surface that keeps drawing Highs (then `grok-agents`, `independent-review` since `2026-11-02`), and brief rules for decisions a builder raises (`delegation`).
- **Reopen when:** a second product meets the same problem.
- **Decided by:** the agent, on the owner's "implement the rest according to your judgement" (`2026-11-02`).

## Pinning the collection to a version

- **2026-11-05 · rejected.**
- **Request:** let a product lock the installed packs to one version (a tag, a commit or a lock file), so the method can't change under it in the middle of a stage.
- **Reason:** the packs are installed in every agent and update themselves, and a product keeps no copy of them; a pinned pack is the frozen copy by another name, missing every fix released after it. What a product records instead is which packs each agent has installed (the `agent-instructions` skill), because a builder without them works without the method. A third-party skill a skill tells you to install (a vendor's own, through `npx skills`) may still be locked by its lock file; that is the vendor's version, not this collection's.
- **Evidence:** the pack released three versions between `2026-11-02` and `2026-11-03`, each carrying lessons from live products, and a frozen copy gets none of them (`ui-design`'s `receipts.md`, § Every screen builder loads this skill from the installed `app-stack` pack). `2026-11-03`, an evals product: its builder, with no pack installed, built screens without the method, and the owner's click-through found five layout bugs the method already named.
- **Decided by:** the owner ("I don't want people to pin our skills collection").

## Grep selling pages until there is a launch list

- **2026-11-07 · rejected.**
- **Request:** a rule to grep every selling page when a change makes a selling sentence false, until the product has a launch list.
- **Reason:** `ui-design`'s "Sell only what runs" already requires every selling page to read one launch list in code. A workaround teaches the wrong solution; add the list instead.
- **Evidence:** `2026-09-20`, a live Q&A product without the list changed a plan, corrected three surfaces and left its plan summary promising a footer logo that was absent; no gate failed on the marketing strings.
- **Decided by:** the maintaining session, as the proposing session offered to decline it in favour of the launch list.

## An incident-response skill, with the collection's default monitor

- **2026-11-08 · deferred.**
- **Request:** from the owner's initiative to teach his products through skills: a skill for the moment production breaks (acknowledge, tell users on the status page, recover, write the postmortem), with the default monitoring service's incident tools as its default.
- **Reason:** no receipt yet. Detection is `uptime-monitoring`, the first look and the panic buttons are `environments` (`references/data-and-incidents.md`), and rollback is `release-gate`; what a new skill would add is the response itself, and none of the products these skills come from has had a production incident to learn it from. The monitoring service's agent tools for incidents only read them and save a draft a person publishes, and that draft tool has not yet run through any client. A skill written now would be the collection's guess, which rule 2 exists to prevent.
- **Reopen when:** a product records a production incident whose response (who was told, when, through what, and what the postmortem changed) a stranger could reuse, or the monitoring service's incident tools are proven through a client.
- **Decided by:** the maintaining agent, on the owner's "if you think we need more skills there, build them too" (`2026-11-08`).

## A remote-agents skill: approving long agent runs from the phone

- **2026-11-08 · deferred.**
- **Request:** from the same initiative: a skill for running coding agents while away (approvals and notifications on the phone, a spending cap, what never to auto-approve), with the author's remote-control product as the default.
- **Reason:** that product has no MCP server or API an agent can drive, so the skill would tell a person what to install rather than teach an agent a method, and the rules worth keeping (never approve a push that deploys unseen, cap the spend) already live in `release-gate`, `delegation` and the agent-teams skills. A skill without a step an agent takes is a product page.
- **Reopen when:** the product exposes something an agent can call, or a receipt shows agents doing harm on long unattended runs that the existing skills don't cover.
- **Decided by:** the maintaining agent, on the owner's word above (`2026-11-08`).

## Fixed planning limits and mandatory stage reviews

- **2026-11-16 · rejected.**
- **Request:** require reuse of the owner's tools as every plan's first option, cap work in lines or turns, or mandate another review per stage.
- **Reason:** the coordinator chooses the phase split for agent capacity and quality. Every option carries an estimated size and what it adds to run. Reuse needs judgement, not a fixed position; stage checks stay light and phases receive the full gate and review series.
- **Evidence:** a live Q&A product's first three invoice stages took 301 critical-path minutes, including 110 in full gates and 137 building. Decisions without sizes led to a build the owner called "that's too complex"; the documents moved to the accounting tool already used. On prescribing reuse first, the owner said "overcomplicates. That's common sense" and asked to trust the agent's split.
- **Decided by:** the owner.

## One key per caller of a shared service

- **2026-11-18 · rejected.**
- **Request** — Teach one key per app that calls a shared service.
- **Reason** — The proposal was lower impact than the other lessons and came from a design choice.
- **Evidence** — A live Q&A product chose separate keys during design. The feedback records the choice.
- **Decided by** — The maintaining session, under the owner's rule of 2026-11-18 to take universal mechanisms; reopen on a defect it would have prevented.

## Manual walks in place of end-to-end tests before first real use

- **2026-11-19 · rejected.**
- **Request:** from the coordinator of a seven-stage build of an agent product: before first real use, automate only the key jobs and the lines that must hold, and list a manual walk for journeys still likely to change.
- **Reason:** it would reverse the owner's rule that every phase ends with implemented end-to-end tests of the journeys it changed. Nothing in the feedback showed that journey tests were the cost; the rounds were.
- **Evidence:** the rule came from `2026-11-14`, when a build went two weeks and nine development deploys with no browser test of the running app. The coordinator withdrew the proposal on reading this.
- **Decided by:** the owner, who picked the release without it, on the maintaining session's recommendation.

## A separate review bar inside a stage

- **2026-11-19 · rejected.**
- **Request:** from the same build: within a stage, count convergence only on findings the last correction caused, and put older real findings on a list fixed before production.
- **Reason:** it adds a second list and changes what "introduced" means inside a series. The triage alone ended the loop it was meant to end.
- **Evidence:** the stage had run nine rounds on reviewer labels. Its tenth, the first with `independent-review` § Triage applied, found 11 findings, none above Low, and the stage closed with no correction. Six of the eleven were settled by an earlier round's recorded verdict.
- **Reopen when:** a stage with the triage applied still fails to close because of real findings in older code of the same stage.
- **Decided by:** the maintaining session, on the coordinator's count; the owner picked the release without it.

## Review-round keywords in `independent-review`'s description

- **2026-11-19 · rejected.**
- **Request:** from the same build: add "review round", "review series", "verifying findings" and "severity" to the description, and say in `delegation` who triages when a builder verifies and a coordinator decides.
- **Reason:** the descriptions that load on their own total 6,155 of 6,200 characters, and `delegation` already says the coordinator accepts findings and treats severity as a claim. The build missed the skill because it was not installed, not because of its words.
- **Decided by:** the owner, who picked the release without it, on the maintaining session's recommendation.

## Build-speed rules from one pair of builds

- **2026-11-20 · rejected.**
- **Request:** from a comparison of a large and a small build of one agent product: stages of about 2,000 added lines, the owner's hand test as the default proof for simple features, a reviewer brief asking only for introduced defects with no severity labels, a budget of three rounds per stage, and one coordinating layer.
- **Reason:** the skills already size a phase by a few hours of builder turns, which the large build's stages (14,297 and 12,973 added lines, 12 and 10 rounds of about 2.3 hours) far exceeded. The hand test as the default reverses the rule that every stage lands end-to-end tests; it stays the owner's exception, recorded in the plan. A pre-existing High still blocks a release, and a reviewer's label is already a claim that triage judges. A round budget would let real Mediums through, and two rounds on one mechanism already go to the owner as cut or pause. The skills never recommend a second coordinating layer, and its re-verification has no measured value.
- **Evidence:** the proposing session conceded the first four. The large build's rounds ran on the reviewer's labels; its first round with triage applied closed its stage. No stage between 2,191 and 12,973 added lines was measured.
- **Reopen when:** a stage reviewed with triage from its first round still runs past its estimate on round count.
- **Decided by:** the owner, picking the maintaining session's recommendation; the same review's fresh-session, phase-numbers, like-for-like estimate and live-premise rules were taken.

## A one-line check on `npm version`'s rewrite of package.json

- **2026-11-30 · rejected.**
- **Request:** from a release of a remote-control product: after `npm version <x> --no-git-tag-version`, check that the package.json diff is one line (package-lock.json two), and edit the version by hand when npm has reformatted the file.
- **Reason:** npm re-serializes the whole file, so hand-formatted inline arrays come back multi-line. The cost is a noisy diff a reviewer can read past; nothing fails, ships wrong or is lost, and a rule every release reader loads should prevent a failure.
- **Evidence:** the one case: two inline arrays rewritten, restored from HEAD by hand.
- **Reopen when:** a reformatted file hides a real change from a review or breaks a tool that reads it.
- **Decided by:** the maintaining session; the owner can overrule.

## Nine rules from an e-signature product's go-live

- **2026-12-07 · rejected.**
- **Request:** from its coordinator's feedback (points 42, 44, 45, 47, 49, 50, 52, 53 and 54): put the uptime monitor in the go-live checklist; let the owner keep a key that touched chat until real users arrive; prove each token permission with a throwaway write; accept a display name in the From variable and drill production's From; a gotcha for `LOCK TABLE` under the Supabase CLI; a script that lists provider keys found in session transcripts; show the share card in the go-live report and render its image from config; a recipe for an automated signed-in smoke on production; deploy cron services after their target and list each cron's first run.
- **Reason:** AGENTS.md rule 11. The monitor is already go-live's step 6 in `release-gate` and stage 9's in `app-lifecycle`; the product's checklist omitted it, and the skills' defaults apply where a product's doc is silent. The owner can always overrule a default, and the agent recorded the deferred keys as it should. Tokens start minimal and gain a permission when a command is refused, as designed. The From check failed loudly, and the bare address served meanwhile. The lock failed once and rolled back whole. A transcript scan is a rare need that an agent can grep when it arises. The default share image is generated from code, and stage 8 already checks a pasted link by hand. `clerk-production` keeps authenticated smokes off production; go-live's done-when proves production with a stranger's sign-up. A cron that never ran fails go-live's check that every runtime runs production's build.
- **Evidence:** one product, one coordinator, 2 to 7 December.
- **Reopen when:** another product hits the same miss and cannot recover from it on its own.
- **Decided by:** the maintaining session, under the owner's rule of `2026-12-05`; the owner can overrule.

## Two rules from an e-signature product's launch

- **2026-12-07 · rejected.**
- **Request:** from its coordinator's feedback (points 56 and 57): a `/health` with one `{ok}` object per dependency a core journey needs, and a web manifest with `theme-color`, so a monitor's scan finds them; and walking the category leader's same journey on a phone before a key journey is built.
- **Reason:** AGENTS.md rule 11. The default monitor's site scan (its source, read 7 December) asserts the top-level status for `{"status":"ok"}` and `{"ok":true}` alike, and proposes nested component assertions for either, so the new shape gains nothing; `uptime-monitoring` already gives each dependency its own check. A manifest and `theme-color` are two of several places the scan reads a colour from. The owner narrowed point 57 to the two rules taken: one product's competitor is that product's concern.
- **Evidence:** one product, one coordinator, 7 December.
- **Reopen when:** a monitor the collection recommends reads only per-component flags.
- **Decided by:** the maintaining session (point 56) and the owner (point 57's walk); the owner can overrule.

## Four rules from an e-signature product's build

- **2026-12-05 · rejected.**
- **Request:** from its coordinator's feedback (points 35, 38, 40 and 41): estimate a stage as build plus runs times the suite's minutes, and log the suite's time at each phase close; a ledger in `review.py` that computes the next round's subject and number; keep a Low whose fix changes navigation or state out of a running fix batch; find a stage's changed journeys by searching the specs for the components in the diff.
- **Reason:** AGENTS.md rule 11. The estimate miss came from double suite runs, scoped since (P4 then landed in its band). The coordinator caught the subject slip itself, and a re-read commit costs little. The ride-along chain was one case, and the two-rounds-running rule ended it at about 35 minutes. The phase's full gate caught the missed journey, as it should; end-to-end specs reach screens by URL and text, so a search from the diff is unreliable.
- **Evidence:** one product, one coordinator, 4 to 5 December.
- **Reopen when:** another product hits the same miss and cannot recover from it on its own.
- **Decided by:** the maintaining session, under the owner's rule of the same day; the owner can overrule.

## Landing-page rules from an e-signature product's front door

- **2026-12-08 · partly rejected.**
- **Request:** from the session building the product's landing, after Google's branding review rejected its first home page: six practices, and a landing template once the product's own page ships.
- **Taken** into `app-lifecycle` stage 8's landing line: one action repeated at each decision point; shape over length (bands, cards only for a picture or a plan, edge cases in an FAQ); what it costs today, even before billing; a way to try it without an account; why it asks for Google data, which Google's homepage requirements state (corrected in `clerk-production` too).
- **Rejected:** a landing template, since the page is the product's own claim and the rules carry what transfers; a pricing page and plan section for a product that doesn't bill, since the landing's cost line answers that visitor's question; a test guarding vendor names on the page, since the legal pages' provider test and the launch list already hold claims to the code.
- **Evidence:** one product's measured page on 8 December, the owner's other two products, and competitors' pages read the same day. The best-practice sources came from search summaries, not the pages.
- **Reopen when:** a second product's landing fails a review the stage 8 line should have prevented.
- **Decided by:** the maintaining session; the owner can overrule.

## Purchase links hidden inside app-store shells

- **2026-12-14 · deferred.**
- **Request:** a rule that a product's shared header, phone menu and footer declare which links an Android or iOS store shell loading the same web pages may show, so every purchase surface, Pricing included, is hidden there, with a browser test.
- **Reason:** one product ships store shells. A store's review rejects a build over it loudly, not silently, and the stores' rules on linking out to web purchases have shifted by region in the past two years, so a rule written now would date fast. The product keeps its own rule and test. Since `2026-12-23`, `release-gate`'s `store-app.md` says what each store allows and where to look; a rule for the shared header and its test stays with the product.
- **Evidence:** that product's footer hides purchase links in its shells with a class today; its header, phone menu and member footer have no rule yet.
- **Reopen when:** a second product ships a store shell, or a store rejects or removes a build over a purchase link.
- **Decided by:** the maintaining agent.

## A blind reader that drives a live browser

- **2026-12-17 · deferred.**
- **Request:** an evals product's session proposed letting the persona choose each click in a live browser instead of reading screenshots of a scripted path. Keep what the persona types. The estimate of 2 to 3 builder hours is an assumption.
- **Reason:** the scripted pass asks which control the reader would press next on each screen. The scorer now flags each choice that differs from the journey, so wrong turns show up without a live browser. The capture step now enters what a user would type.
- **Evidence:** in that product's run, all 20 scripted turns matched the reader's own next choice. The only confusion blamed on scripting came from notes left empty for the study.
- **Reopen when:** a live browser run finds a problem the scripted pass missed.
- **Decided by:** the maintaining agent.

## Skills for evaluating AI outputs

- **2026-12-23 · deferred.**
- **Request:** keep and grow the guidance on automated judges of a product's outputs, as a capability or as skills of its own.
- **Reason:** evaluation is a method of its own, and another public collection covers it well. The one capability here was too thin to follow and too specialised for most products, so it left. What stays is the part nobody can recover later: store people's verdicts on real outputs from the first version (`app-lifecycle`, Record now, automate later).
- **Evidence:** a search of every pack found the capability's one row and section, and no other skill that used it.
- **Reopen when:** the owner wants simplified evaluation skills of our own.
- **Decided by:** the owner.

## Stripe Projects for opening provider accounts

- **2026-12-28 · rejected.**
- **Request** — Recommend one hub, Stripe Projects, to open provider accounts for the owner.
- **Reason** — Business and identity setup took about ten minutes before work could start. Both environments shared one email key. The hub supplied no Supabase server key and only a development Clerk app. Its files told agents to accept provider terms without asking the owner.
- **Evidence** — A test that day with four providers on free plans.
- **Reopen when** the hub needs no business details and gives separate keys per environment.
- **Decided by** the owner.
