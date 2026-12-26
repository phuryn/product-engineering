# agent-teams — work with other agents as partners

A delegate is a partner who gets the goal and the reasons behind it. The `delegation` skill covers how to brief any delegate and drive Codex, Grok or Claude Code headless as a peer, builder or reviewer, Gemini (through Google's Antigravity CLI) or Muse Code as a peer, builder or second opinion, and Mistral Vibe or DeepSeek Harness as a peer, builder or stand-in reviewer. Any of them can be the one that starts another. The review loop itself, round after round, is `independent-review`, in the `ai-shipping` pack.

## Install

```bash
claude plugin marketplace add phuryn/product-engineering
claude plugin install agent-teams@product-engineering
```

Codex, Cursor and other agents: see the collection's root `README.md`.

## Skill (1)

`delegation` covers what stays with the session agent, when a change is too small to hand off, and what the brief needs: the goal and why, binding constraints and traps, and how to prove the result. It explains how to choose the delegate and its model, work in parallel without lost writes, and verify what comes back.

- [Starting an agent from any agent](skills/delegation/references/starting-an-agent.md) covers what every pair shares: what the caller's own shell must reach, whose API key pays, how to pass the brief, what a failed run looks like, and five checks for a CLI that has no reference here.
- The [Codex reference](skills/delegation/references/codex.md) covers using OpenAI's Codex CLI as a peer, stage builder or fresh reviewer. Its wrapper keeps sessions per directory, resumes by id and re-sends the model on every resume. The reference includes a tested command for a read-only review session.
- The Codex, Claude Code and Gemini wrappers don't start a new builder until its initiative has a current status file that links the owner's page (`--deck`, or `--deck none` for a single handoff).
- The [Grok reference](skills/delegation/references/grok.md) covers driving the CLI headless as a peer, builder or fresh reviewer. It gives the flags for each role, how to name and resume sessions, how to isolate a review, how to sign in by device code, and how to recognize an out-of-credit answer.
- The [Claude Code reference](skills/delegation/references/claude-code.md) covers how Codex, Grok, Cursor or another Claude session drives Claude Code headless as a peer, builder or reviewer. Its wrapper manages session continuity and safe permission modes.
- The [Gemini reference](skills/delegation/references/gemini.md) covers using Google's Antigravity CLI as a peer, builder or second reviewer. Its wrapper checks what actually ran. Google's terms let another agent run the official CLI as a subagent and name no plan (read 2026-12-01). The reference also covers API-key and Cloud routes.
- The [Vibe](skills/delegation/references/vibe.md), [Muse](skills/delegation/references/muse.md) and [DeepSeek](skills/delegation/references/deepseek.md) references give the commands that worked for a peer and a builder, what each loads or sends by default, and what its vendor's terms say.

Which of them reviews a release, and how a review round runs, is `independent-review`, in the `ai-shipping` pack.

## Author

Paweł Huryn — [The Product Compass](https://www.productcompass.pm)
