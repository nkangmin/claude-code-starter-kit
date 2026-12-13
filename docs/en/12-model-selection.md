# 12. Choosing models and agent teams

**What** Decide how big a task is before starting, then pick the coordinator's model, whether to use subagents at all, and which model each one gets.

**Why** The most capable model on everything is slow and spends your limits; the lightest model on everything fails hard tasks. Subagents are not smarter than the main session: they help with parallel reads and with review by someone who did not write the code, and each one spends its own tokens ([best practices](https://code.claude.com/docs/en/best-practices), [sub-agents](https://code.claude.com/docs/en/sub-agents)).

**Step 1: size the task**
| Size | Signs | Team |
|---|---|---|
| Easy | One place, the fix is clear, easy to undo | No subagents. The main session does it |
| Medium | Several files, the goal is clear | Main session does it; wide searches go to a `haiku` subagent so file dumps stay out of context; tests decide, no LLM review |
| Hard | Unclear goal, design choices, risky or irreversible, many independent parts | Plan first ([01](01-daily-workflow.md)), then the team below |

Size by uncertainty, coupling, blast radius and cost against benefit, not by file count (a hint only). A one-line change to auth or money is hard. The L0-L3 levels are in [22](22-orchestrator.md).

**Step 2: the coordinator (main session)**
- The coordinator plans, splits the work, reads results and decides. Its model is the one you start with (`/model`, `claude --model`, or `model` in settings); it cannot switch itself mid-task, so pick at the start.
- The kit's `chief-orchestrator` agent is `sonnet`. `opus` is used only for `architect` or `reviewer` on high-risk work ([22](22-orchestrator.md)).
- `opusplan` uses `opus` while in plan mode and `sonnet` for execution ([model config](https://code.claude.com/docs/en/model-config)): a good default for work that mixes design and routine edits.
- `opus` for hard work throughout; `fable` for the hardest and longest tasks if your plan has it; `sonnet` for most everyday coding (the official costs page: Sonnet "handles most coding tasks well"; keep Opus for architecture and multi-step reasoning).

**Step 3: the hard-task team**
| Role | Model | Effort | Tools | Why |
|---|---|---|---|---|
| `scout` (find files, read logs, summarize) | `haiku` | `low` | Read, Grep, Glob | Cheap reading; only a summary comes back |
| Implementer, one per independent part | `sonnet` | `medium` | Read, Edit, Bash | Good at code, cheaper than opus. Separate files each, or a worktree each ([06](06-parallel-work.md)) |
| Reviewer (fresh context, diff + spec only) | `sonnet`; `opus` if the diff touches auth, money, data loss or concurrency | `high` | Read, Grep, Glob | It has not seen the author's reasoning ([03](03-review-and-verification.md)); the expensive model only where a miss is expensive |
| Judge of "done" | No model | | Tests, typecheck, CI | Cannot be talked into a pass ([16](16-code-veto.md)) |

Ready-made definitions: [templates/basic/.claude/agents](../../templates/basic/.claude/agents). `/orchestrate` in the same template asks Claude to size the task and propose this layout before starting.

**The rule that does it automatically** The installer's rules include one line that asks Claude to size every task and build the team above ([setup/CLAUDE.en.md](../../setup/CLAUDE.en.md)); it suggests `/model opusplan` when the session model is too light.

**Spend less without losing quality** The team above, run with these rules (in [/orchestrate](../../templates/basic/.claude/skills/orchestrate/SKILL.md) and the agent files):
1. **Coupled work stays in one context.** Medium tasks and parts that share files are done by the coordinator; splitting them only re-reads the same files in several contexts.
2. **Explicit model on every dispatch.** A cheap role never inherits an expensive session model.
3. **Brief, not history.** A dispatch carries the goal, owned files, test command and constraints, and paths instead of pasted content. Superpowers reports one dispatch of 42k characters that was 99% pasted history.
4. **A return contract.** Five keys, `STATUS`, `OWNED_FILES`, `FACTS/DIFF_SUMMARY`, `TEST_RESULT`, `OPEN_RISKS/NEXT`, in at most 10 lines. The diff is in the files, not the reply.
5. **Escalate on evidence.** Start at the cheapest model the size table allows; move a part one model up only after it fails its tests twice, with the failing output; stop and ask after opus fails.
6. **Review by risk.** Medium: tests only. Hard: a reviewer gets the diff and the spec, on sonnet by default and opus only for auth, money, data loss or concurrency.
7. **A ledger.** A hard task keeps `PLAN.md` (part, owner, files, verify command, status); escalations and open risks go there, or in `PROGRESS.md` without a plan. After compaction the compact hook puts back the first of `PLAN.md`, `PROGRESS.md`, `SESSION_NOTES.md` it finds ([13](13-install.md)).
8. **Measure, then route.** `tools/eval_run.py --model <m> --out trials.jsonl` records pass rate, tokens, cost and turns per trial, so the routing table can be checked on your own tasks (results below).

**How this differs from popular agent guides** (read December 2026, [20](20-evidence.md))
| | This kit | superpowers | wshobson/agents, VoltAgent | ECC | Anthropic research system |
|---|---|---|---|---|---|
| Who picks models | Task size and risk, one rule + `/orchestrate` | Task signals, explicit per dispatch | Fixed per agent in a catalog | Config default (sonnet, haiku subagents) | Opus lead, Sonnet workers |
| Return format | Five fixed keys, at most 10 lines | Status + report file | Not specified | Not specified | Condensed findings, files by reference |
| Escalation | One tier after 2 failed test runs | One tier at fix rounds 4-5 | None | None | None |
| "Done" judged by | Tests; reviewer only for hard tasks | Two LLM reviews + tests | Not specified | TDD gates, hooks | LLM judge with rubric |
| Size of the machinery | 2 rule lines, 8 agents, 6 skills | 19 KB skill + references | 199 / 161 agents | 72 agents, 328 skills | n/a |
| Measured quality vs tokens per model | Yes, eval set in repo | No (author's notes) | No (paid scorecards not read) | Claims without method | Internal eval, not public |

**Setting models** ([sub-agents](https://code.claude.com/docs/en/sub-agents))
- In an agent file: `model: haiku | sonnet | opus | fable | inherit` or a full id, and `effort: low | medium | high | xhigh | max` (levels depend on the model).
- Order when several are set: the `model` the main session passes when it calls the agent, then the file's `model`, then `CLAUDE_CODE_SUBAGENT_MODEL`, then the main session's model. `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` makes the variable win over everything (v2.1.257+).
- Built-in agents: Explore uses the parent's model (on subscription accounts it runs on `opus`), Plan and general-purpose inherit. For cheap searches define your own `haiku` searcher.
- A `/model` switch reaches every subagent that inherits; set `model` in the file to keep cheap roles cheap.
- A skill or agent whose `model` differs from the session's starts without cache hits, so each switch re-reads its context ([10](10-token-saving.md)).

**In agent pipelines** ([14](14-agent-organization.md)) the same idea, fixed per role:
| Model | Work assigned |
|---|---|
| haiku | Simple classification, summaries, voting, monitoring, translation |
| sonnet | For/against debate, intermediate judgment, web paperwork collection |
| opus | Coordination, allocation, veto |

Unattended coordination tries the top model first and, on a "usage credits required" error, reruns with a fallback model; no extra purchases ([run_headless.py](../../templates/agent-pipeline/scripts/run_headless.py)).

**Results on this repo's evals** (2026-12-05, Claude Code 2.1.332, 6 tasks in [evals/](../../evals), 2 trials each, `claude -p`, cost as reported by `total_cost_usd`)
| Model | pass^2 | Tokens per trial | Cost per trial | Turns |
|---|---|---|---|---|
| `haiku` | 100% | 115.8k | $0.007 | 6.6 |
| `sonnet` | 100% | 94.6k | $0.110 | 6.0 |
| `opus` | 100% | 101.3k | $0.231 | 6.2 |

All three passed every task, including the two hard ones, so this set does not yet separate the models on quality; it needs harder tasks. What it does show: haiku used about 22% more tokens than sonnet but cost about 1/16 as much, which supports sending easy work and searches to haiku. n=12 trials per model on one machine.

**Example** A searcher that stays cheap even when you switch the session to opus:
```markdown
---
name: scout
description: Finds files and facts in the repository and returns a short summary with paths
model: haiku
effort: low
tools: Read, Grep, Glob
---
Search, read only what is needed, and answer in at most 10 lines with file paths and line numbers.
```
Check what actually ran: the `modelUsage` field in `claude -p --output-format json` lists the models used.

**Limits** Cheaper is not always better: in one small test, haiku came back empty in all 3 web-collection runs while sonnet found the items. Agent teams (experimental) use about 7× the tokens of a normal session when teammates run in plan mode (official costs page), so keep teams small. Whether this sizing rule improves results was not measured here; the [evals](../../evals) are where to test it. Model names and access depend on your plan and change over time.
