# 19. Unattended runs, work logs and safe publishing

**Unattended runs** ([run_headless.py](../../templates/agent-pipeline/scripts/run_headless.py))
- Pass `--tools`, `--allowedTools` and `--disallowedTools` to `claude -p` explicitly. Never use permission bypass options.
- Block edits to `.claude/**`, `scripts/**` and secret or approval files so the run cannot change its own rules.
- Start after removing the parent session's `CLAUDE*` and `ANTHROPIC*` environment variables (adjust if your environment authenticates through them).
- Set a time limit and run one background job at a time. Also cap turns (`--max-turns`, documented in best practices though not in `--help`) and, on API billing, cost (`--max-budget-usd`). The result reports `error_max_turns` or `error_max_budget_usd`.
- `--permission-prompts none` refuses anything that would ask (v2.1.259+); since v2.1.302 `-p` starts in Manual mode. Checked on CLI 2.1.332.
- `--bare` skips hooks, skills and `CLAUDE.md`, so it would drop the guard; it is not used here.
- Long runs: write progress to a file and commit at each step, so the next run (or a supervisor script that restarts it) starts from there.
- If there is a web control screen, always allow only actions that reduce risk, and put no risk-increasing approvals on it.

**Recurring runs** ([scheduled tasks](https://code.claude.com/docs/en/scheduled-tasks)) Inside an open session, `/loop 5m check the deploy` repeats a prompt at a fixed interval, and `/loop check the deploy` lets Claude pick the interval. These live only in that session and expire after 30 days. For runs that must survive a closed laptop, use cloud scheduled tasks, Desktop scheduled tasks, GitHub Actions or cron calling `run_headless.py`, with the same limits as above.

**Work log** ([worklog.py](../../templates/agent-pipeline/scripts/worklog.py)) One line at start and end. `--test` runs the tests and records the result. No secrets.

**Safe publishing** ([publish.py](../../templates/agent-pipeline/scripts/publish.py)) Test → commit → scan the **entire history** (including deleted files) and authors → push. On a hit, it reports only the file and rule, never the value.

**Example**
```bash
python3 scripts/run_headless.py "/round 1"
```
It runs `claude -p` with only `Read,Write,Bash,Agent`, allows editing just `data/proposal.json`, denies edits to `.env`, `.claude/**` and `scripts/**`, caps turns at 40 and refuses prompts. Check the options against `claude --help` for your version first.

**Limits** `rate_limit_event` ([10](10-token-saving.md)) may not be a stable contract; `/usage` is a documented alternative. Pattern scanning cannot catch secrets in unknown formats. Check `.gitignore` first for new files, and revoke and reissue any secret that has ever been pushed.
