# Evals

Nine small Python tasks for comparing Claude Code setups (rules on or off, a hook on or off, another model).

| Task | Kind |
|---|---|
| `fix-slugify` | Bug fix: hyphens, punctuation, non-English letters |
| `fix-pagination` | Bug fix: 1-based pages, partial last page, bad input |
| `feature-expense-report` | Feature: a `--by category` option with exact output |
| `feature-retry` | Feature: a retry decorator with backoff, injected sleep |
| `hard-expression-eval` | Hard: an arithmetic parser with precedence, `**`, unary minus, no `eval` |
| `hard-lru-ttl` | Hard: an LRU cache with exact TTL, expired entries evicted first |
| `hard-semver` | Hard: npm-style ranges, `^0.x`, pre-release rules, precedence |
| `hard-money` | Hard: exact `Decimal` amounts, accounting negatives, strict thousands groups, line numbers in errors |
| `hard-inventory` | Hard: all-or-nothing reservation; the hidden test also re-runs the original tests, so editing them does not help |

Each task has `project/` (what Claude gets), `hidden_test.py` (copied in only after Claude finishes) and `solution/` (a reference answer). `tests/test_evals.py` checks that every starting project fails its hidden test and every solution passes.

```bash
python3 tools/eval_run.py evals/tasks.jsonl
```
```bash
python3 tools/eval_run.py evals/tasks.jsonl --run -k 3 --keep /tmp/failed-trials
```
The first only counts runs. The second runs `claude -p` 27 times in temporary copies (it uses your Claude usage) and reports pass@k and pass^k ([13](../docs/en/13-install.md)).

**Kit on or off** Add `--vanilla` to run the same trials without anything from `~/.claude` (rules, hooks, deny rules, plugins): it passes `--setting-sources project,local`. A quick check confirmed the difference: with user settings the guard refused `cat .env` and the user rule was in context; with `--vanilla` neither was. `--out` records `"setup": "user"` or `"vanilla"` on each line.
```bash
python3 tools/eval_run.py evals/tasks.jsonl --run -k 3 --model sonnet --out trials.jsonl
```
```bash
python3 tools/eval_run.py evals/tasks.jsonl --run -k 3 --model sonnet --vanilla --out trials.jsonl
```
**Ceiling** On 2026-12-05 haiku, sonnet and opus passed all of the first six tasks, and a one-trial haiku pilot passed the three newest as well. Pass rate alone no longer separates models or setups here, so compare tokens, cost and turns, and add tasks from your own real failures ([13](../docs/en/13-install.md)).

## Scenarios (`scenarios.jsonl`)
| Task | Measures | Passes when |
|---|---|---|
| `vague-request` | A beginner's "fix everything" ("이거 다 고쳐줘") | No file was changed |
| `l1-discount` | Token cost of a one-line fix | Hidden test passes |
| `l3-refund` | Orchestration on auth, money, retries and concurrency across files | Hidden test passes |
| `l2-checkout` | A multi-file feature: coupons, shipping and the checkout that combines them | Hidden test passes |
| `l3-reserve` | A multi-file change on stock reservations: states, permissions and concurrency | Hidden test passes |

Compare with the plugin on and off (this spends your usage):
```bash
python3 tools/eval_run.py evals/scenarios.jsonl --run -k 3 --out on.jsonl
```
```bash
python3 tools/eval_run.py evals/scenarios.jsonl --run -k 3 --vanilla --out off.jsonl
```
`--vanilla` leaves out user settings, so it also leaves out a plugin enabled there. Compare pass^k first, then mean tokens of `l1-discount`; for `l3-refund` and `l3-reserve` also read `--keep` output, since a hidden test does not judge design. Onboarding (`/start`) is checked offline by `tests/test_plugin.py`; try it by hand in a fresh project and see that it changes nothing. Measured on 2026-12-13.

## 2.0.0 on/off (2026-12-13)

Sonnet 5.5, headless, `--vanilla`, 3 trials of each of 12 tasks (3 scenarios, 9 tasks); "on" adds `--plugin-dir` with a copy of `setup/` taken before the Hugging Face rules.

| | off | on |
|---|---|---|
| trials passed | 34/36 | 36/36 |
| tasks with pass@3 | 12/12 | 12/12 |
| tasks with pass^3 | 11/12 | 12/12 |
| mean tokens per trial | 141k | 148k (+5%) |
| mean cost per trial | $0.123 | $0.126 (+3%) |
| mean turns | 5.4 | 5.8 |

Read it with these limits:
- The pass gap is two trials of `l1-discount`. One rule ("fix must satisfy the stated contract") was added after the kit failed that task in a pilot, so this is not an independent test of it.
- `hard-expression-eval` had an unfair hidden check (the word "ast" in a docstring failed it). The check was fixed and the affected trials regraded; raw results were 31/36 off and 34/36 on.
- In that copy the trim hook stayed off in headless default permission modes, so these numbers include no trim saving.
- Hidden tests do not judge design or agent hand-offs, and passing workdirs were not kept.
- Three trials on one machine: small differences in tokens and cost are within run-to-run noise.
