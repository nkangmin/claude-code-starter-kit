# Changelog

Versions follow the plugin version in `setup/.claude-plugin/plugin.json`. Dates are when the change was pushed.

## Unreleased
- **Renamed to claude-code-workbench:** docs, installer header, the marketplace name and the GitHub repository (`nkangmin/claude-code-workbench`; the old address redirects). The plugin id `starter-kit` is unchanged. A marketplace added under the old name has to be added again (`starter-kit@claude-code-workbench`).
- **Work modes (from claude-code-work-modes):** `/coding`, `/document`, `/research`, `/data`, `/mode-undo`, `/mode-reset`, installed with `install.py --apply --modes`. The backup, undo and reset engine is now Python (`mode_backup.py`). Modes use a local preset and search the web only with `--refresh` (7-day cache). The `work-modes-guide` plugin and the old fallback were not carried over.
- **Mode-aware rules:** `CLAUDE.md` from `install.py` now holds only the common rules and a marker. The session hook adds the block for the mode in `~/.claude/mode` (coding when unset) at startup, `/clear` and compaction, in Korean when the installed rules are Korean; plugin users get the common rules and the mode block. An older install keeps working, but the hook adds no mode block: run `--uninstall`, then `--apply` (with the same options). `tools/diagnose.py` shows the active mode.
- **Mode helper scripts:** `--apply --modes` also installs `code_map.py` (coding), `doc_lint.py` (document), `research_ledger.py` (research) and `data_profile.py` (data).
- **`/mode-reset`:** takes `--dry-run`, `--include-orphans` and `--clear-cache`, reports orphans and conflicts and never overwrites; `/mode-undo` reverses a reset (a cleared cache is not restored).
- **Protected skills:** mode switches no longer move `/fix`, `/check`, `/idea` or `hf-models`; the skill listing marks protected names with the same case-insensitive match that moves use.
- **Read guard:** `.csv`, `.tsv`, `.ndjson`, `.har` and `.trace` files are held to the 8 KB limit in every mode; data mode adds `.sql` and `.json` and points to `data_profile.py`. Ranged reads still pass.
- **Stop gate (opt-in):** counts `.md`, `.txt` and `.rst` edits in document mode.
- **`tools/doctor.py`:** read-only health audit of the installed hooks, `autoCompactWindow` overrides, mode records and project secret safety (`--claude-dir`, `--project`, `--json`).
- **Orchestrator:** `/orchestrate` and `chief-orchestrator` list what never to do and the team for each work mode.
- **Syntax check hook:** `playbook_fast_check.py` checks each edited Python, JSON or Markdown file (disable name `fastcheck`).
- **Read guard:** also refuses one duplicate read of an unchanged range, and highly repetitive files without a limit.
- **Stop gate:** only a test, build, lint or script counts as verification.
- **Context note and nudge:** estimated replies between resets (`playbook_math.py`, `PLAYBOOK_HANDOFF_COST`; not measurements) and one early warning from 40k; the failure nudge speaks once per streak and hands off to a fresh debugger.
- **Agent isolation (opt-in):** non-coding modes may move coding agents to `agents-off/`; `/mode-reset --include-orphans` restores unrecorded ones.
- **Diagnostics:** `tools/diagnose.py` adds "Quantitative efficiency"; fan-out stays capped at 4 implementers.
- **Removed:** the `directory/` lite plugin, its marketplace entry and its test.
- **Small tasks:** the session rules give L1 a short path (read once, edit, one test run, short report). Guards and verification rules are unchanged.
- **Vague-request hook:** also catches "improve performance" and "디자인 좀 바꿔줘".
- **Evals:** `check` commands run natively on Windows and POSIX (`{python}`, `{eval_dir}`, `--hidden-test`); `tools/eval_run.py` finds `claude` on Windows.
- **High-risk guard:** asks before destructive SQL sent to a database client, `prisma migrate reset`, `alembic downgrade`, `terraform destroy`, `kubectl delete`, `docker system prune -a`, deploy commands (`vercel --prod`, `kubectl apply`, `helm upgrade` and similar), database resets, package publishing, secret-key file reads and environment dumps. It does not see SQL read from files or code run by an interpreter.
- **`templates/high-risk/`:** dry run by default, typed confirmation for live runs, and order, total, rate and diff limits enforced in code.
- **`tools/diagnose.py`:** one read-only report on tokens, leak sources, hook activity and tuning advice (`--days`, `--json`).
- **`tools/sync_copies.py`:** check or copy `templates/basic/.claude` to `setup/`.
- **Rules:** `CLAUDE.en.md`, `CLAUDE.ko.md` and the session hook share the contract, L1 and L3 rules; a test keeps them together. L3 applies however small the change is.
- **Skills:** new `/idea`, `/fix` and `/check` skills (plugin 2.1.0).
- **Hugging Face L2:** no code before license, `gated` and size are checked (with a `WebFetch` fallback when `curl` is refused), and the integration must not download weights on its own.
- **Trim hook:** also stops auto-allowing when it finds `managed-settings.d/`, a per-user MDM plist, a Windows policy registry value (HKLM or HKCU) or the server-managed cache `remote-settings.json`. A server policy not cached yet, a gateway and the registry seen from WSL are still not detected.

## 2.0.0 (2026-12-14)
- **Chief orchestrator:** L0-L3 sizing by uncertainty, coupling, blast radius and cost vs benefit; new agents `chief-orchestrator` (sonnet), `architect`, `debugger`, `guide`; `searcher` became `scout`; `/team` became `/orchestrate`. Opus only for `architect` or `reviewer` on high-risk work. Parallel implementers get owned files, a do-not-touch list and a verify command; replies use five fixed keys; escalations are recorded in PLAN.md or PROGRESS.md. All agents have a turn limit and a reply limit.
- **Beginners:** `/start` (project and safety check), `/safe-ask`, a wider vague-request hook (a regex, it can miss), plain-language guard prompts. Coach mode now persists: `/start` turns it on, `/start off` turns it off, `PLAYBOOK_COACH=1` or `0` overrides.
- **Hugging Face:** the chief orchestrator and `/orchestrate` route model, dataset and Space work by L0-L3; `/hf-models` extracts only the needed public API fields and checks more at higher levels; agents refuse unapproved weight downloads, `trust_remote_code=True` and plain `HF_TOKEN`; `/start` mentions both.
- **Trim hook:** more runners (vitest, jest, unittest, cargo, dotnet, msbuild, maven, gradle and others); success keeps a short tail, failure keeps key lines, the tail and the path of a private log. Not applied to watch modes, background or compound commands, or headless `claude -p` unless the command is already allowed or the mode is `auto` or `bypassPermissions`. In `default`, `acceptEdits` and `dontAsk` modes it answers "allow" for the rewritten command only when the plain one already matches your allow rule (project and local rules only in a trusted folder), no deny or ask rule matches and no `managed-settings.json` file exists; deny rules still apply to the rewritten command. Otherwise you may still be asked. It never auto-allows a command with quotes or glob characters (zsh glob qualifiers can run code), and in `dontAsk` it leaves a command it cannot allow unchanged. Server-managed and registry policies, and plists other than `/Library/Managed Preferences/com.anthropic.claudecode.plist`, are not detected. It rewrites the Bash tool only, not PowerShell.
- **Glob guard:** Claude Code already caps Glob at 100 paths; the read guard also refuses match-all patterns (`*`, `**`, `**/*`, `**/*.*`) in a folder holding dependencies or build output. The hook matcher is now `Read|Grep|Glob`.
- **Onboarding:** `/start` reports secret files git already tracks (with `git rm --cached` guidance; history still holds them, so replace the keys), shows the permission mode, warns about `bypassPermissions`, may offer `acceptEdits`, and does only the approved step.
- **Vague requests:** also catches wordings such as "이거 좀 손봐줘", "여기에 로그인 기능 추가해줘", "fix this", "add a new feature"; specific requests stay quiet.
- **Orchestration:** coupled edits stay with one agent, nothing is reread, replies use only the five keys and MCP payloads are kept small (a plugin cannot set `MAX_MCP_OUTPUT_TOKENS`; `install.py` does).
- **Tokens:** Grep content output is capped at 100 lines; lower read limit for logs, lock files and generated or build output, with a stronger message over 1 MB; context notes get firmer by tier; a nudge when the same command fails twice; `/handoff` overwrites and stays under 40 lines.
- **Guard:** a heredoc fed to an interpreter is now checked.
- **Installer:** also installs the session hook; symlinked `settings.json` and `CLAUDE.md` stay links; uninstall restores an otherwise unedited `CLAUDE.md` byte for byte.
- **Plugin:** hooks try `python3`, `python`, `py -3` (Windows needs Git Bash; Linux and Windows were not run locally, and CI in `.github/workflows/test.yml` has not run these changes yet); core rules are added at session start.
- **Evals:** `tools/eval_run.py` takes `--plugin-dir` and `--allow`. Two multi-file scenarios, `l2-checkout` and `l3-reserve`, bring `scenarios.jsonl` to 5.
- **Upgrading an install.py setup:** run `--uninstall`, then `--apply --agents`, so the new `Read|Grep|Glob` matcher and rules take effect.
- **Removed:** the `/document` and `/coding` commands (`setup/commands`, `templates/basic/.claude/commands`, and their `--agents` entries). They moved to https://github.com/nkangmin/claude-code-usage-line-mode (plugin `usage-line-mode`, installed with `claude plugin install usage-line-mode@claude-code-usage-line-mode`).
- **Removed:** the status line (`playbook_statusline.py`, `statusLine` setting), the `mods/` folder with the usage-line-mode plugin, and `install.py --mods`. The status line moved to https://github.com/nkangmin/claude-code-usage-line-mode.
- **Removed:** the `/toolkit` skill (`pick.py`, `switch.py`, `lang.py`, `find.py`), `toolkit.json` and its seed, and the `/기본` command. Account plugins can only be switched in the app window, so `/document` and `/code` now only read your connectors, plugins and skills and list what to turn on and off (connectors are switched with approval). The usage-line-mode mod and `--mods` stay.

## 1.7.0 (2026-12-05)
- **`/toolkit` switches by task kind:** `kinds` in `toolkit.json` groups skills, connectors and account skills by kind of work (for example `coding` and `docs`). `switch.py <kind> [--apply]` turns that kind's skills on and moves skills listed only under other kinds to `skills-off` (never `keep`), and prints the connectors and account skills to switch. A kind's first use runs find-skills searches for it first.
- Tested: `tests/test_toolkit_switch.py` (docs and coding plans, keep, unknown kind, apply and dry run). On one machine: coding kind adds code-review and systematic-debugging, docs kind adds technical-writing.

## 1.6.2 (2026-12-05)
- **Fix:** `/toolkit` ran `pick.py` from `~/.claude/skills/toolkit`, which does not exist for plugin or project installs; it now uses `${CLAUDE_SKILL_DIR}`.
- **Docs:** 08 describes the per-task run, trusted installs, Hugging Face and account skills.

## 1.6.1 (2026-12-05)
- **`/toolkit` covers account (claude.ai) skills:** they are a separate list from `~/.claude/skills`. It lists them with the app's skill tool, shows the add card for ones the task needs, and names the enabled ones the task does not use for the user to switch off in the app's settings (no tool switches them). Both lists are saved in the profile, and the report says which list each change is in.

## 1.6.0 (2026-12-05)
- **`/toolkit` now acts, not only records:** a rule line runs it when a new kind of task starts; it always searches with `npx skills find`, and `pick.py` marks results it may install without asking when `consent.install` is `trusted` (owner in `trusted_owners` or installs >= `min_installs`, default 10000; the audit stays on). It switches task connectors on and others off, suggests registry connectors that are not added yet, and for ML tasks picks Hugging Face models, datasets and Spaces into the profile. If nothing changes it says why for each kind.
- Tested: `tests/test_toolkit_pick.py` (parsing, trusted and ask policies, plugin copy equal). On one machine it installed python-testing-patterns, git-workflow-and-versioning and doc-coauthoring for repo maintenance.

## 1.5.0 (2026-12-05)
- **Compaction cap:** the compaction instructions in `setup/CLAUDE.en.md` and `setup/CLAUDE.ko.md` keep summaries to 400 words, with changed files as paths only (one summary in the kit's own session was about 20k characters).
- **`install.py --check`** reports `modelSettings.<model>.autoCompactWindow` values, which override the top-level `autoCompactWindow` (a per-model value wins). On one machine every model was set to `"auto"` (about 400K for 1M-context models), so a session grew past 300k tokens before compacting.
- **Docs:** "Full setup" section in 13 (what the repo installs and what stays personal: private CLAUDE.md lines, theme, notifications, `toolkit.json`, sign-ins); modelSettings note in 10.
- **`/toolkit`** names the app's built-in servers (Claude in Chrome, computer use), whose instructions are sent every turn; only the user can turn them off in the app's settings.

## 1.4.0 (2026-12-05)
- **`/hf-models`** (template, plugin and `install.py --agents`): finds, compares (up to 5 models: params, license, gated, downloads, updated) and gives loading code for Hugging Face Hub models. Uses Hugging Face MCP tools if connected, else the public API with curl; never asks for HF_TOKEN in chat; states the download size and waits for OK before downloading weights. Tested (sonnet, plugin, user settings off): "Korean sentiment, under 500M, commercial use" gave 5 candidates, dropped CC-BY-NC and no-license models with reasons, downloaded no weights; 18 turns, $0.35.
- **`/toolkit`** (template, plugin and `install.py --agents`): at the start of a task turns on the skills, plugins and connectors it needs and turns off the rest, within permissions asked once and saved in `~/.claude/toolkit.json` (toggle and connectors `auto` or `ask`, keep list, profiles per task kind). New installs are always asked one by one (no `-y`, no `--bypass-audit`). Not yet tested end to end.
- **Docs:** finding skills with `find-skills` and the `skills` CLI (audit on, read SKILL.md first, Node without admin rights) recommended skills and per-task tools in 08; recommended connectors in 07.

## 1.3.0 (2026-12-05)
- **Context note hook** (`UserPromptSubmit`): above 100k context tokens, and again at every 50k more, adds one line with the size, that every turn rereads it, and `/handoff` then `/clear` for a different task, otherwise bulky writes to a subagent and short command output. Silent below 100k; levels reset after `/clear` or compaction; `PLAYBOOK_CONTEXT_FIRST`, `PLAYBOOK_CONTEXT_STEP`, and `context` in `PLAYBOOK_DISABLED_HOOKS`.
- **Rule line:** edit with the shortest unique anchor, give long writes (docs, many files) to a subagent, cap command output, suggest `/handoff` then `/clear` when an unrelated task starts.
- **Measured** (one machine, main-session logs): in the kit's own long session, 40.5% of context since the last compaction was the assistant's own Bash command text and 21.5% their output; across 156 sessions, Bash/Write/Edit inputs over 2,000 characters were 17.0% of logged characters, input above 100k tokens was 64.1% of input tokens, and the hook would have spoken on 89 of 606 prompts (14.7%).

## 1.2.0 (2026-12-05)
- **Read guard hook:** stops a Read of a text file over 20 KB without offset or limit and asks for a search and a range; `limit` reads it whole on purpose. Replay estimate 7.3% of tool-result characters on one machine; in a small test 150k and 194k tokens with it, 191k and 262k without.
- **web-reader agent** (sonnet): web pages come back as an answer of at most 10 lines with sources; one rule line points web reading at it.
- **tools/output_replay.py:** shows where tool output goes in your own main-session logs and estimates both savings.
- Not added: wrapping all Bash commands. Claude Code already saves large Bash output to a file with a 2 KB preview (tested), so the leak was reading that file back whole, which the read guard covers.

## 1.1.0 (2026-12-05)
- **Plugin:** the plugin now also ships the searcher, implementer and reviewer agents and the `/team`, `/handoff` and `/kit-init` skills (copies of `templates/basic`, kept equal by a test).
- **`/kit-init`:** writes a project CLAUDE.md of at most 15 lines from commands it actually ran; never overwrites an existing one.
- **Guard:** catches `git -C x push -f`, `+refspec` and remote-branch deletes, `stash drop`/`clear`, `branch -D`, `bash <(curl ...)`, `curl | python`, `dd of=/dev/...`, `mkfs`, `shred`, `shutil.rmtree`, `rsync --delete`, and secrets under absolute home paths, `.gnupg`, `.netrc`, Docker and `gh`. Quotes are parsed in one pass, `bash` or `-c` written only inside a heredoc body no longer forces a full check, and any command substitution (`$(`, backtick) outside single quotes does. False alarms on 2,331 real commands: 5.53% → 3.73%. Bypass corpus: 68 of 80 risky forms ask; 12 known misses listed. A fresh opus review found 8 regressions in a first draft; all are fixed and in the corpus.
- **Evals:** three more hard tasks (semver ranges, exact money parsing, atomic inventory); `eval_run.py --vanilla` runs without `~/.claude` for a kit on/off comparison; model comparison (haiku, sonnet, opus) recorded in docs 12.
- **Installer:** a file that already matched the template before install is no longer recorded as installed, so `--uninstall` leaves it; unknown manifest keys are ignored.

## 1.0.0 (2026-12-05)
- Renamed to claude-code-starter-kit: `setup/`, `tools/`, `templates/basic`, `templates/agent-pipeline`, `evals/`, Korean docs, plugin and marketplace, docs checker in CI.
- Task-sized agent teams: two rule lines, three agents, `/team`, `install.py --agents`, eight token-saving dispatch rules.

## Before 1.0 (2026-11-29 to 2026-12-05)
- One-command user setup with `--check` and `--uninstall`, Bash guard with replay, test-output trimming, nudge, compact and Stop hooks, token report, eval runner, agent-pipeline template, Windows support, docs 01-20.
