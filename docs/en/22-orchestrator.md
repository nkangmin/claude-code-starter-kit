# 22. The chief orchestrator

A large request is sized first, and only the team it needs is built. The plugin turns this on with a short rule set at session start (L0-L2 in coding mode, the L3 gate in every mode); `/starter-kit:orchestrate <task>` calls it directly, and `claude --agent starter-kit:chief-orchestrator` makes it the main agent.

Size comes from uncertainty, coupling, blast radius and cost against benefit (file count is only a hint). An agent is added only if the reading it keeps separate or the risk it catches is worth its brief and the rereading.

| Level | When | Team | Pass criterion |
|---|---|---|---|
| L0 | question, guidance, first steps | none | answer plus 1-2 next actions |
| L1 | clear, contained, easy to undo (often 1-2 files) | do it directly, or 1 `implementer` | tests |
| L2 | coupled parts or some unknowns, limited blast radius | `scout`, short plan, implement | tests (no LLM review) |
| L3 | open design, wide blast radius, or auth, payment, data integrity, concurrency, state machines, recovery (however small) | up to 3 questions or an approved PLAN.md, `architect`, up to 4 `implementer`s with separate files, `debugger` on failure, `reviewer` | tests and no open review gap |

| Agent | Model | Effort | Access | Max turns | Reply |
|---|---|---|---|---|---|
| chief-orchestrator | sonnet | high | read, write, Bash, Agent | 60 | 10 lines |
| scout | haiku | low | read | 15 | 8 lines |
| architect | sonnet (opus if risky) | high | read | 20 | 30 lines |
| implementer | sonnet | medium | read, write, Bash | 40 | 8 lines |
| debugger | sonnet | high | read, Bash | 20 | 8 lines |
| reviewer | sonnet (opus if risky) | high | read | 15 | 10 lines |
| web-reader | sonnet | medium | web | 10 | 10 lines |
| guide | haiku | low | read | 8 | 10 lines |

- `opus` is used only for `architect` and `reviewer` on high-risk work (the L3 areas above or architecture boundaries).
- Each parallel `implementer` gets an owned-file matrix, a do-not-touch list and a verify command. Coupled files and shared interfaces have one owner. These are instructions: the edit guard ([13](13-install.md)) sets one scope for the whole session, not one per `implementer`. While a scope is active it also locks `.claude/hooks/**` and `.claude.json`.
- Replies use only five keys: `STATUS`, `OWNED_FILES`, `FACTS/DIFF_SUMMARY`, `TEST_RESULT`, `OPEN_RISKS/NEXT`.
- Never: reread a file a subagent already summarized unless you edit it; pass chat history to a subagent (goal, paths, line ranges only); run parallel agents on overlapping files, lockfiles or registries; skip, loosen or mock away a failing test.
- A coupled edit stays with one agent from search to test. Paths and line ranges already found are handed over, so nothing is read twice.
- MCP and web results stay in context on every later turn: ask for few rows and fields, and when a payload may be large have a subagent fetch it and return only the answer (a plugin cannot set `MAX_MCP_OUTPUT_TOKENS`; `install.py` does).
- Reply lengths are instructions. Claude Code has no per-agent output token field, so the enforced limit is the turn count.
- Fan out only independent parts, about sqrt(parallel share / coordination cost) `implementer`s and never more than 4.
- On failure `debugger` works from the failure log and related code only. The same part failing twice stops retries in that context (a fresh `debugger` gets only the error tail and path:line), then escalates (haiku to sonnet; sonnet to an opus `architect`/`reviewer` diagnosis); if that fails, it stops and asks. Escalations and open risks go in `PLAN.md`, or `PROGRESS.md` without a plan.
- A subagent cannot wait for your approval, so `chief-orchestrator` run as a subagent returns `NEEDS_APPROVAL` with the plan.
- Two hooks back this up ([13](13-install.md)). `playbook_orchestrate_guard.py` denies, and keeps denying until a plan, approval or orchestrator run exists, an edit to a high-risk path (auth, login, payment, migration, schema, deploy, security and similar) or the 3rd distinct code file in a turn, unless the transcript shows a `PLAN.md`, your approval or a `chief-orchestrator`/`architect` run; `PLAN.md`, `PROGRESS.md`, `SESSION_NOTES.md` and tests are exempt, and any error allows the edit. `playbook_router.py` points plain-language prompts at `/idea`, `/fix`, `/check`, `/hf-models` or `chief-orchestrator`, and stays silent on slash commands and normal prompts. Turn them off with `PLAYBOOK_DISABLED_HOOKS=orchestrate` or `router`.
- The guard keeps denying until a `PLAN.md`, a `chief-orchestrator`/`architect` call after the deny, or your yes. A new L3 prompt re-arms it, and subagents of an orchestrated session are exempt. The router checks L3 first, has a tighter `/idea` trigger, and accepts a yes-reply with a few extra words. Limits: Bash writes bypass the edit hooks, and a `PLAN.md` that Claude writes itself counts as a plan.

## By work mode

The team depends on the mode in `~/.claude/mode`. L3 gates apply in every mode.

| Mode | Team |
|---|---|
| coding | the levels above |
| document | `scout` for terms and facts, `implementer` for long drafts, `reviewer` against sources |
| research | parallel `web-reader`s (10 lines, cited), then the orchestrator synthesizes |
| data | profile first, `implementer` writes a saved read-only analysis script, `reviewer` checks method |

Coding agents per mode: coding keeps all on; data keeps `implementer` and `debugger`; document keeps `implementer`; research moves all three to `agents-off/` in the same plan you confirm.

## Hugging Face work

For model, dataset and Space requests the levels above also do the following. These are rules in the agent prompts; no hook enforces them.

| Level | What happens |
|---|---|
| L0 | how to judge pipeline type, license and size, and how to use `/hf-models`; no subagents |
| L1 | candidates compared with `hf-models` (license, `gated`, download size) and the shortest run code |
| L2 | official publisher first, rejected ones with the reason, then `implementer` writes the integration and tests; `scout` only reads the repository |
| L3 | `architect` puts where it runs (local or API), disk and memory, Python/PyTorch/Transformers compatibility, license duties and the `trust_remote_code` risk in the design, then `implementer`, then `reviewer` |

At every level: no weight download and no `trust_remote_code=True` without your OK, and `HF_TOKEN` is never asked for or written to a file.
- To compare setups see the [eval scenarios](../../evals/README.md). Measured 2026-12-13 (14 tasks × 3, Sonnet): with the plugin 42/42 passed, +7% tokens, +3% cost; without it 41/42. Conditions and limits are on that page. The tasks are small, so this does not measure the value of the agent team.
