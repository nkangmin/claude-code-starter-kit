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

On Windows, type `python` where these commands say `python3`, and set `PYTHONUTF8=1`.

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

## Writing a check
`check` runs in the OS shell (`sh`, or `cmd.exe` on Windows) inside the trial's copy; exit code 0 passes. The checks here run on both because they use placeholders, written without quotes: `{python}` (the Python running `eval_run.py`), `{eval_dir}` (the tasks file's folder) and `{eval_run}` (the runner; `--hidden-test FILE` copies FILE to `tests/test_hidden.py` and runs the tests). Any other shell command still works, with `$EVAL_DIR` (`%EVAL_DIR%` on Windows) set.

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

Sonnet 5.5, headless, `--vanilla`, 3 trials of each of 14 tasks (5 scenarios, 9 tasks); "on" adds `--plugin-dir` with a copy of `setup/`.

| | off | on |
|---|---|---|
| trials passed | 41/42 | 42/42 |
| tasks with pass@3 | 14/14 | 14/14 |
| tasks with pass^3 | 13/14 | 14/14 |
| mean tokens per trial | 103k | 110k (+7%) |
| mean cost per trial | $0.116 | $0.119 (+3%) |
| mean turns | 6.2 | 6.4 |

Read it with these limits:
- The pass gap is one trial of `l1-discount`. One rule ("fix must satisfy the stated contract") was added after the kit failed that task in a pilot, so this is not an independent test of it.
- On that one-line fix the kit used more, not less: 93k tokens against 66k. On `vague-request` it used less (19k against 66k) by stopping after one turn.
- The trim hook stays off in headless default permission modes without a matching allow rule in settings, so these numbers include no trim saving.
- Hidden tests do not judge design or agent hand-offs, and passing workdirs were not kept.
- Three trials on one machine: small differences in tokens and cost are within run-to-run noise.

## Live checks: HF L2 and starter-kit-lite (2026-12-14)

Claude Code 2.1.332, Sonnet, headless, `--setting-sources project,local`, `acceptEdits`, a throwaway keyword-router project. Other locally installed plugins were also loaded. One trial each, so this shows behaviour, not a pass rate. Tokens are input, cache and output of the main loop.

| Run | Result | Turns | Tokens | Cost |
|---|---|---|---|---|
| `/starter-kit:orchestrate`, HF L2, first try | **Fail**: metadata calls were refused, it wrote the code anyway, and the code downloaded about 470 MB on first use | 11 | 200k | $0.157 |
| same task after the rule change | Pass: checked through `web-reader`, rejected models named with a reason, 5 tests with a fake model, `local_files_only` by default | 15 | 419k | $0.265 |
| lite `/start` | Pass: report only, no change | 2 | 67k | $0.071 |
| lite `/orchestrate` (L1) | Pass: 4 tests | 6 | 110k | $0.084 |
| lite `/hf-models` (L1) | Pass: table, pick, loading code, nothing downloaded | 11 | 332k | $0.214 |
| lite `guide` agent | Pass: answer relayed | 3 | 104k | $0.073 |
| lite `chief-orchestrator` as main agent (L1) | Pass: fix and test | 7 | 86k | $0.086 |

- No missing hook or script errors in the lite runs.
- The Hugging Face cache did not grow, and no code used `trust_remote_code`.
- In the passing L2 run the main agent wrote the code itself; neither `scout` nor `implementer` ran.
- The real model was never loaded, so routing accuracy and the 0.35 threshold are untested.
