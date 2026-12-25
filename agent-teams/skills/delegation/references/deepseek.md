# DeepSeek Harness as a partner

**Run `dsh` headless as a peer, builder or stand-in reviewer from another model family.** Read `SKILL.md` for the brief and the handoff, and `starting-an-agent.md` for what every CLI shares. Run on 2026-12-25, `dsh` 0.2.1-rc.5 on Windows 11, unless a line says otherwise.

**Treat it as a developer preview.** DeepSeek warns of breaking changes and says it has had no security audit (its README and `SAFETY.md`, read 2026-12-25). Keep it to a worktree with nothing in it you can't lose, and recheck these commands after an update.

**It runs on an API key that bills per token, so the owner decides the spend.** The key goes in `DEEPSEEK_API_KEY`, put there by the owner. Headless had no other way in. The package is `@deepseek-ai/dsh` on npm; its `latest` needs Node 24.22.3 or later, or 26.13.1 or later.

The modes below set the permissions through patch files, which 0.2.1-rc.5 needs. From 0.3.0-rc.3 `headless` also has `--permission-mode <preset>` and `--approval-policy ask|never` (its command reference, read 2026-12-25, not run).

```yaml
# read-only.yml
- id: sandbox-policy
  config: { mode: read-only }
- id: permission
  config: { defaultPreset: read-only }
```

```yaml
# no-instructions.yml: a reviewer sees no project or personal guidance
- id: agent-instructions
  disabled: true
```

```yaml
# full.yml: no sandbox, no approvals
- id: sandbox-policy
  config: { mode: danger-full-access }
- id: approval
  config: { policy: never }
- id: permission
  config: { defaultPreset: danger-full-access }
```

```bash
# peer: reads only
dsh --profile headless --patch read-only.yml --json "Read brief.md and do what it says." < /dev/null
# builder on Windows: no sandbox; start it in a worktree of its own
dsh --profile headless --patch full.yml --json "Read brief.md and do what it says." < /dev/null
# builder elsewhere (not run on macOS or Linux): its sandbox keeps writes in the folder it starts in
dsh --profile headless --json "Read brief.md and do what it says." < /dev/null
# a peer's next turn: the id is in the first line of --json's output; without the patch it could write
dsh --profile headless --patch read-only.yml --session-id <id> --json "Read next.md and do what it says." < /dev/null
# a builder's next turn: the builder's own patch again, here the Windows one
dsh --profile headless --patch full.yml --session-id <id> --json "Read next.md and do what it says." < /dev/null
# reviewer: read only, no guidance, and an empty home so no configured tool server starts
DSH_HOME="$(mktemp -d)" dsh --profile headless --patch read-only.yml --patch no-instructions.yml \
    --json "Read <prompt file> and do what it says." < /dev/null
```

- **The read-only patch is the peer's write boundary.** Told to write three ways, the run left nothing on disk.
- **On Windows, run a builder without the sandbox.** The sandbox works in some folders and not in others. Where the user could modify files but not permissions, every shell command failed with `SetNamedSecurityInfoW failed (Win32 5)`, while its file tool still wrote and the run exited 0. In a folder under the user's home it worked. Even there it blocks a Node program that starts another with piped input and output, as most JavaScript test tools do (observed 2026-12-21). A build that can't run its tests and still looks finished costs more than the sandbox saves.
- **Without the sandbox, the brief is the only boundary.** The builder wrote outside its folder, with the user's own rights and no approvals. A worktree protects your files from a clash, not the machine. Keep production credentials out of its environment, and use it only on a repository you trust (`SKILL.md` § What never delegates).
- **A peer or a reviewer keeps the read-only patch on Windows too.** It reads with its file tool, which needs no shell.
- **It loads both `AGENTS.md` and `CLAUDE.md`.** `no-instructions.yml` removed both, and personal guidance too.
- **As a reviewer, it needs `read-only.yml`, `no-instructions.yml` and an empty `DSH_HOME`, never `full.yml`.** With the two patches alone, a tool server configured in the user's profile still started, and the reviewer called it. Give it the `independent-review` skill's prompt, which its wrapper writes with `--subject-only`. In a test repository the round read the subject inside the Git folder, found the planted bug with its file and line, and changed nothing.
- **No effort setting was tried.** 0.2.1-rc.5 has no flag for it; its config reference lists `reasoningEffort` under `agent-default-model`. Until a run shows `high` or `xhigh`, its review is a second opinion, not the round a release rests on.

**Terms.** DeepSeek's Open Platform terms (effective 2026-04-29, read on 2026-12-25) allow building the API into other tools and bar sharing the key.
