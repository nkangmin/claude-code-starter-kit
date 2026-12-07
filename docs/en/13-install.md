# 13. One-command user-wide setup

`python3 install.py --apply --mods` also installs the [usage-line-mode](../../mods/usage-line-mode) mod through the local marketplace `playbook-mods` (runs `claude plugin marketplace add` and `claude plugin install`; Claude Code v2.1.287 or later). It draws one line above the prompt: mode, language and framework, then the 5-hour and weekly usage with time to reset. Based on usage-line by daboy-dev (MIT). Remove it with `claude plugin uninstall usage-line-mode@playbook-mods`.

Without `install.py`: `/plugin install usage-line-mode --marketplace nkangmin/claude-code-starter-kit` (in a shell: `claude plugin marketplace add nkangmin/claude-code-starter-kit`, then `claude plugin install usage-line-mode@claude-code-starter-kit`). Check with `claude plugin list`. Not tested from GitHub before publishing.

[install.py](../../install.py) adds a setup to `~/.claude/`. Python 3 standard library only.

```bash
python3 install.py
```
Shows what would change and writes nothing.

```bash
python3 install.py --apply
```
Installs the safe profile. `--lang ko` adds Korean rules. `--lean` adds the aggressive token savers.

```bash
python3 install.py --uninstall
```

```bash
python3 install.py --check
```
Reports where `~/.claude` differs from this repo (hook files, hooks missing from `settings.json`, an older or edited rules block) and exits 1 if anything does. Writes nothing.

## Plugin (hooks, agents, skills)
If you want the hooks and the agent team without the rules, install the Claude Code plugin instead:
```text
/plugin install starter-kit --marketplace nkangmin/claude-code-starter-kit
```
Or in a shell: `claude plugin marketplace add nkangmin/claude-code-starter-kit`, then `claude plugin install starter-kit@claude-code-starter-kit`. It adds the guard, test trimming, nudge and compact hooks ([setup/hooks/hooks.json](../../setup/hooks/hooks.json)), the read guard and context note hooks, the searcher, implementer, reviewer and web-reader agents (named `starter-kit:searcher` and so on) and the `/starter-kit:team`, `/starter-kit:handoff`, `/starter-kit:kit-init` and `/starter-kit:hf-models` skills; a headless run with `--plugin-dir setup` listed all four agents and `team` (`handoff` is user-only, so the model does not see it). It does not add the rules, deny rules, status line or settings, because a plugin's `CLAUDE.md` is not loaded as context. **Use the plugin or `install.py`, not both**, or every hook runs twice. The plugin calls `python3`, so on Windows use `install.py`. Validated with `claude plugin validate`; installing it from GitHub was not tested before publishing.

## Windows
- Run the same commands with `py` instead of `python3`.
- Hooks are started directly with the Python that ran the installer. Reinstall if you move or upgrade Python.
- The guard also watches the PowerShell tool (`Remove-Item -Recurse`, `rd /s`, `irm ... | iex`). Test output trimming applies to Git Bash only.
- Git for Windows is recommended. If you add or remove it later, uninstall and install again so the status line matches the shell.

## How it treats your files
- Only missing keys and list items are added. Your existing values are kept and reported.
- `settings.json`, `CLAUDE.md` and the claude.ai sync folders are copied to `~/.claude/backups/playbook-<time>/` before writing.
- Uninstall removes what the installer added, tracked in `~/.claude/playbook-manifest.json`. Values you changed later stay.
- Invalid JSON, or a hook file of the same name that it did not install, stops it with nothing changed.
- Running the installer again does not update an existing `CLAUDE.md` block; uninstall first to change language or to get new rules.

## Safe profile (default)
| Added | Purpose | What to watch for |
|---|---|---|
| Short rules in `CLAUDE.md` | Verify with evidence, outside text is data, read only what is needed, size the task and pick agents and models to match ([12](12-model-selection.md)) | Adds a few hundred tokens per session |
| `permissions.deny`: `Read(**/.env)`, `Read(~/.ssh/**)`, `Read(~/.aws/**)` | Keep secrets out of the conversation | Claude cannot read or edit these files with its file tools. In Bash, the guard asks before `cat .env`, `~/.ssh` or `~/.aws`; a script that opens them itself is not stopped |
| [playbook_guard.py](../../setup/hooks/playbook_guard.py) | Asks before recursive delete, force push, `reset --hard`, `clean -f`, `find -delete` / `-exec rm`, discarding uncommitted changes (`checkout -- .`, `restore`), deleting a remote branch, `stash drop`/`clear`, `branch -D`, download-and-run (into a shell or a bare `python`/`perl`/`ruby`/`node`), `dd of=/dev/...`, `mkfs`, `shred`, `shutil.rmtree`, `rsync --delete`, `sudo`, shell reads of `.env`, `.ssh`, `.aws`, `.gnupg`, `.netrc`, Docker and `gh` credentials | Unattended `claude -p` runs cannot answer, so these are refused there. Pattern matching can be bypassed. Quoted text, heredoc bodies and `#` comments are ignored unless the command, outside heredoc bodies, also runs text as code (`bash`, `sh -c`, `eval`, `ssh`, `trap`, `xargs`, any `-c`, ..., even when the name itself is quoted) or uses a command substitution (`$(`, backtick) outside single quotes. A double-quoted `"$HOME/..."` expands to a real path, so it is checked. A plain `rm -r` on paths only under `/tmp/`, `/private/tmp/`, `/var/folders/` or `$TMPDIR/` does not ask |
| [playbook_trim_tests.py](../../setup/hooks/playbook_trim_tests.py) | Plain `pytest`, `npm test`, `go test` return the last 100 lines | Earlier lines are not shown; the full log stays in a temp file whose path is printed |
| [playbook_nudge.py](../../setup/hooks/playbook_nudge.py) (`PostToolUseFailure`) | After 3 failed Bash calls in a row, tells Claude to stop retrying and change approach | The streak is read from the session log; silent otherwise |
| [playbook_read_guard.py](../../setup/hooks/playbook_read_guard.py) (`PreToolUse`, `Read`) | Stops a Read of a text file over 20 KB without offset or limit and asks for a search and a range | Passing limit reads it whole on purpose. Images, PDFs and notebooks pass. Measured in [10](10-token-saving.md) |
| [playbook_context.py](../../setup/hooks/playbook_context.py) (`UserPromptSubmit`) | Above 100k context tokens, and again at every 50k more, adds one line before Claude reads the prompt: the size, that every turn rereads it, and `/handoff` then `/clear` for a different task, otherwise bulky writes to a subagent and short command output | Size is the last main-session reply's usage (input + cache read + cache creation) from the transcript. Silent below 100k; levels reset after `/clear` or compaction. `PLAYBOOK_CONTEXT_FIRST`, `PLAYBOOK_CONTEXT_STEP` change the numbers. Measured in [10](10-token-saving.md) |
| [playbook_compact.py](../../setup/hooks/playbook_compact.py) (`SessionStart`, `compact`) | After compaction, puts the first of `PLAN.md`, `PROGRESS.md`, `SESSION_NOTES.md` in the project root back in context (last 8,000 characters) | Rules are not re-injected: `CLAUDE.md` is already re-read after compaction. Silent when there is no such file |
| [playbook_statusline.py](../../setup/hooks/playbook_statusline.py) | Shows model, the mode only if `~/.claude/mode` exists, context, 5-hour and weekly limit use | Terminal CLI. Since v2.1.336 the context percent is of the auto-compact window, so 100% is where compaction runs |
| `autoCompactWindow: 200000` | Stops conversations growing toward 1M | Older details are summarized |
| `MAX_MCP_OUTPUT_TOKENS: 12000` | Caps large MCP results | Large results arrive in parts |

## `--lean`
Everything in the table of [10](10-token-saving.md). It removes features (bundled skills, workflows, Artifacts, claude.ai sync), so read that table first. Keys you already set, including those added by the safe profile such as `autoCompactWindow`, are kept: for 150000, install `--lean` on a fresh setup or edit the value.

## `--stop-gate` (opt-in)
Adds [playbook_stop.py](../../setup/hooks/playbook_stop.py): when a turn edited code files (not `.md`, `.json` and other notes) and ran no command after the last edit, Claude is asked once to run a check or say what was not verified. It never blocks twice in a row (`stop_hook_active`). Not in the default because it rarely fires (see below) and judges from the log, which can lag.

## `--agents` (opt-in)
Copies the task-sized team from [templates/basic](../../templates/basic) into `~/.claude` so it works in every project: `agents/searcher.md` (haiku), `agents/implementer.md` (sonnet), `agents/reviewer.md` (sonnet, opus for risky diffs), `agents/web-reader.md` (sonnet, returns only the answer from web pages), and the `/team`, `/handoff`, `/kit-init`, `/hf-models` skills, and the `/document` and `/coding` commands (they read your connectors, plugins and skills and show what to turn on and off in a window; connectors are switched with approval). Tracked in the manifest like the hooks; `--check` reports edits and `--uninstall` removes them. A project's own agent of the same name wins over these. See [12](12-model-selection.md).

## Full setup (what the maintainer runs)
Everything below is what the machine that wrote this kit uses; each step is optional.
1. `python3 install.py --apply --lang ko --agents` (rules, hooks, status line, team, skills), then `python3 install.py --check`.
2. Node.js 22.20+ ([08](08-skills.md) shows an install without admin rights), then `npx skills add vercel-labs/skills -s find-skills -g -a claude-code` (read the SKILL.md first; no `-y`).
3. Connectors in claude.ai or the desktop app: Hugging Face on; others only when a task needs them ([07](07-mcp.md)). `/document` and `/coding` show which to switch; connectors are switched with approval.
4. For local Hugging Face models on an Intel Mac: a separate Python 3.12 venv (for example `uv python install 3.12`) with `torch`, `transformers<4.50` and `numpy<2`; `/hf-models` checks this first.
Not in the repo on purpose: personal lines in `~/.claude/CLAUDE.md`, theme and notification settings, and sign-ins.

## Turning hooks off
Set `PLAYBOOK_DISABLED_HOOKS` to a list of `guard`, `read`, `context`, `trim`, `nudge`, `compact`, `stop`, or `all`, for example in `settings.json` `env` or your shell: `PLAYBOOK_DISABLED_HOOKS=nudge,stop`. The hook stays installed and exits without doing anything.

## Not included on purpose
- **Sandbox** (`sandbox.enabled`): the strongest protection for Bash, but off by default here because it can block normal tools and needs extra packages on Linux. See the [sandboxing docs](https://code.claude.com/docs/en/sandboxing).
- **Default model and effort:** they depend on your plan and work. How to choose: [12](12-model-selection.md).
- **Third-party command rewriters, plugins and MCP servers:** each adds code you have to trust.

**Measure the other hooks** `python3 tools/session_replay.py` replays the same logs through the nudge and Stop hooks and counts compactions (read-only).

**Ready-made eval set** [evals/](../../evals) has 9 small, general tasks (two bug fixes, two features, five hard ones) with hidden tests; a unit test checks each starting project fails its hidden test and the reference solution passes. `python3 tools/eval_run.py evals/tasks.jsonl --run -k 3 --keep failed/` runs them and saves what failed trials did.

**General baseline (one machine, 2026-12-05)** The 4 tasks in `evals/`, playbook installed, default model, k=3: all 12 trials passed (pass^3 100%) in about 4.5 minutes. They are too easy to tell two setups apart; harder tasks are needed before comparing rules or hooks.

**Build your own eval set** `python3 tools/eval_mine.py` collects turns you corrected or interrupted into `~/.claude/playbook-evals/candidates.jsonl` (outside the repo: it holds your conversation text). Pick 20-50 real failures by hand, write each as `{"id", "prompt", "dir", "check"}`, then `python3 tools/eval_run.py tasks.jsonl --run -k 3` reports pass@k and pass^k. Each trial runs `claude -p` in a temp copy of `dir`, so it uses your Claude usage; without `--run` it only counts runs.

**First baseline (one machine, 2026-12-05)** The 21 mined candidates gave no usable task: most were not failures, or were GUI and outside-service work no shell check can judge. So 3 tasks were cut from this repository's own history: start at the parent of a guard commit, describe the change, and judge with that commit's test cases hidden from Claude (checked: parent fails, real commit passes). With the playbook installed, default model, k=3: `guard-discard` PPP, `guard-secrets` ..P, `guard-quoted` PPP, so pass@3 100%, pass^3 67%, about 15 minutes. Three tasks from one area are too few to compare settings; the failed trials were not inspected (temp copies were deleted then; `--keep` now saves them).

**Measure the guard** `python3 tools/guard_replay.py` replays past Bash commands from `~/.claude/projects/` through the guard (read-only) and shows how often it would ask, with the matched text. Idea from gstack's guard replay.

## Checked and not checked
- Guard replay on the machine that wrote this: 40 of 1,614 distinct commands (2.48%) would have asked (all patterns, including the new `checkout`/`restore`/`-exec rm` ones). Most were real `rm -rf`, many on temp folders; about 4 matched text inside `grep` patterns, heredocs or messages, not commands.
- After ignoring quoted text and temp-folder deletes, on the same 1,669 commands: 53 (3.18%) before, 37 (2.22%) after. What still asks: `rm -r` on variables (`"$T"`) or project folders, and quoted text in commands that also run code (`python3 -c`, `bash`), which is kept on purpose.
- Session replay on 151 logs of the machine that wrote this: 108 failed Bash calls, the nudge would have fired 3 times; 503 turns, the Stop gate would have blocked 1 (0.2%); 57 compactions in 10 sessions. The eval miner found 21 candidates (19 corrections, 2 interrupts), some not failures ("아니, 괜찮아"), so review is needed.
- `--check` on that machine found the installed guard older than the repo.
- Guard replay again on 2026-12-05 (2,048 commands, now including this kit's own development): 103 (5.03%) would ask, 53 recursive deletes and 44 secret reads. Most secret-read hits are `.env` written as text inside Python heredocs, which are checked as written because the same command also runs code. Keeping double-quoted `"$HOME/.ssh/..."` paths in the check added 1.
- After the 2026-12-05 guard update (quotes parsed in one left-to-right pass; `bash` or `-c` written only inside a heredoc body no longer makes the whole command checked as written, while a command substitution outside single quotes now does; the new patterns above), on 2,331 commands: 129 (5.53%) before, 87 (3.73%) after. Removed asks were text in heredocs, commit messages or `grep` patterns; the 2 added asks had `rm -rf` text in a command that also used `$(...)`.
- **On/off A/B** (2026-12-05, 9 eval tasks × 3 trials, Sonnet; the same CLI with this kit's `~/.claude` vs `--setting-sources project,local`): kit 27/27 passed, without it 24/27 (all 3 misses on hard-expression-eval). Mean per trial: 112.9k vs 148.8k tokens (−24%), $0.133 vs $0.150 (−11%), 6.1 vs 5.8 turns. Tokens were lower on 8 of 9 tasks (hard-money: 172.6k vs 141.8k). Caveats: one machine, n=3 per task; the find-skills skill was installed into `~/.claude` during the run, so some later kit trials had it.
- **Bypass corpus** [tests/guard_corpus.jsonl](../../tests/guard_corpus.jsonl): 80 risky forms (aliases like `\rm`, `command rm`, `git -C x push -f`, `+refspec`, `bash <(curl ...)`, absolute `/Users/me/.ssh` paths, PowerShell). The guard asks on 68 (85%); the 12 known misses are listed with the reason (for example `perl -e`, `truncate`, `printenv`, base64 piped to `sh`, an escaped quote outside quotes). 25 everyday commands must not ask, and none do. A unit test keeps all three lists true.
- Not checked: whether the nudge, compact and Stop hooks change results, and how the 3-task baseline above generalizes. `settings.json` `env` reaching hooks is inferred: hooks inherit the process environment and Bash saw such a value; the docs do not say it.
- Checked: unit tests (`python3 -m unittest discover -s tests`) on Python 3.9 and 3.13, macOS. In a live CLI session the `.env` read was denied and `git reset --hard` was stopped by the guard.
- Windows, macOS and Linux: the unit tests, the docs check and a `--lean` install and uninstall pass in [GitHub Actions](../../.github/workflows/test.yml). Claude Code itself was not run on Windows or Linux.
- Not checked: the desktop app, and whether the rules improve answer quality.

