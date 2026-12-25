# Muse Code as a partner

**Run `muse exec` headless as a peer or builder from another model family.** Read `SKILL.md` for the brief and the handoff, and `starting-an-agent.md` for what every CLI shares. Run on 2026-12-25, Muse 1.5.5 on Windows 11, unless a line says otherwise. "Docs" is Meta's Muse Code documentation (`dev.meta.ai/docs/muse-code`), read the same day.

**Pass `--contributor-mode off` on every run over code you must keep private.** A subscription is in Contributor mode by default, and Meta may use what you send to train its models. Its terms say confidential code must not go there (Terms of Service § 3.3, § 6.1 and § 6.2, updated 2026-12-02). A headless run can have the mode on when it was never saved in settings (docs). Turning it off does not reach back to what was already sent.

```bash
ID=$(python -c "import uuid; print(uuid.uuid4())")       # name the session yourself
# peer: reads only
muse exec --prompt-file <brief> --workspace <repo> --session-id "$ID" --reasoning-effort xhigh \
     --contributor-mode off --disable-write --disable-shell --disable-web-tools
# builder: no prompts, its sandbox kept, in a worktree of its own
muse exec --prompt-file <brief> --workspace <worktree> --session-id "$ID" --reasoning-effort xhigh \
     --contributor-mode off --disable-approval --trust-workspace
# the next turn: the same command with the same --session-id and the next prompt file
```

- **Pass `--reasoning-effort` every time.** Without it the effort can be the model's top tier, `max` included (`muse exec --help`).
- **`--disable-write` and `--disable-shell` together are the peer's write boundary.** Told to write three ways, the run left nothing on disk.
- **On Windows, set up its sandbox before the first build.** Until then every shell command fails with `windows_elevated setup_required`, and the run still exits 0. `muse sandbox windows check` reports it and `muse sandbox windows setup` prepares it (from its help; setup was not run). The docs say Windows may ask for administrator approval, so that step is the owner's. `--yolo` works without it, with no sandbox and no approvals.
- **`--trust-workspace` loads the project's rules, skills and MCP servers.** `AGENTS.md` won over `CLAUDE.md` in the same folder. Without trust neither loaded.
- **Committed memory loads even in an untrusted folder.** Read `<repo>/.agents/memory/` before a run on a repository you don't control: the docs call it a prompt-injection surface, and no flag was found that turns it off.
- **A peer also reads your personal guidance from other agents.** `--no-foreign-personal-context` leaves it out.
- **Cap the run with `--max-model-steps <n>`.** The docs give exit 0 for a finished turn, 1 for a failed or cancelled one and 2 for a usage error. A run whose shell never started still exited 0.

**Not run by 2026-12-25:** a project hook in `.muse/hooks.json`, a tool server configured beside the peer's flags, a review round, and a task on Linux, where only its sandbox was seen to fail (`starting-an-agent.md`). The line on committed memory is from the docs. So use Muse as a peer or builder, not as a reviewer.

**Terms.** Meta documents `muse exec` for scripts and CI. Its Terms of Service, read on 2026-12-25, tie the subscription's credential to the Muse CLI and bar sharing it or a key with anyone else. Its Acceptable Use Policy (updated 2026-12-16) bars splitting tasks across agents to evade safeguards.
