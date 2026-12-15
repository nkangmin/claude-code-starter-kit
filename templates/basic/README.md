# Basic project template

Copy into the root of any project (merge with files you already have), then fill in the `<...>` lines in `CLAUDE.md`.

| File | What it does | Docs |
|---|---|---|
| `CLAUDE.md` | A short starting point: only what the code does not say | [02](../../docs/en/02-writing-claude-md.md) |
| `.claude/settings.json` | Edits without asking; secret files cannot be read | [04](../../docs/en/04-permissions-sandbox.md) |
| `.claude/agents/chief-orchestrator.md` | sonnet: sizes a complex task and builds the smallest team | [22](../../docs/en/22-orchestrator.md) |
| `.claude/agents/scout.md` | haiku, read-only: wide searches, short summary back | [12](../../docs/en/12-model-selection.md) |
| `.claude/agents/architect.md`, `debugger.md` | sonnet (architect: opus if risky): design before code; root cause from a failure log | [22](../../docs/en/22-orchestrator.md) |
| `.claude/agents/implementer.md` | sonnet: one independent part, its own files, runs its tests | [12](../../docs/en/12-model-selection.md) |
| `.claude/agents/reviewer.md` | sonnet (opus for risky diffs), read-only: fresh review of the diff against the spec | [03](../../docs/en/03-review-and-verification.md) |
| `.claude/agents/web-reader.md`, `guide.md` | sonnet: reads web pages, returns the answer; haiku: beginner help | [22](../../docs/en/22-orchestrator.md) |
| `.claude/skills/orchestrate/SKILL.md` | `/orchestrate <task>` sizes the task (L0-L3) and picks the cheapest team | [22](../../docs/en/22-orchestrator.md) |
| `.claude/skills/start/`, `safe-ask/` | `/start` for first steps; a scope check before broad edits | [21](../../docs/en/21-beginner-start.md) |
| `.claude/skills/handoff/SKILL.md` | `/handoff` writes SESSION_NOTES.md for the next session | [05](../../docs/en/05-sessions-handoff.md) |
| `.claude/skills/idea/`, `fix/`, `check/` | `/idea` plans a rough idea; `/fix` fixes an error and proves it; `/check` reviews changes before saving | |
| `.gitignore` | Keeps secrets and personal files out of git | |

The user-wide guard and rules come from `install.py` at the repository root, not from this template.
