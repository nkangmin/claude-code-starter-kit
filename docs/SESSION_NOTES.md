# SESSION_NOTES (2026-12-06 handoff, 8)

## 1. Request and constraints
- `/document` switches tools to the docs kind; `/code` to the coding kind (the Korean `/문서`·`/코딩` were removed 2026-12-06). Each turns that kind's connectors, plugins and skills on and the other kind's off. Skills are not fixed; each run uses find-skills and keeps only official ones (owner in trusted_owners, installs >= 1000), one per purpose, at most 8.
- `/code` has a language step (`/파이썬`, `/C#` ...) parsed by `toolkit/lang.py`.
- Constraints: answer in Korean; verify before reporting; minimal changes; tests for branching/parsing; release with `python3 tools/release.py "..."`; never type passwords or tokens; no `-y`/`--bypass-audit` on skill installs; changing claude.ai account settings needs the user's yes each time. Auto mode refuses `launchctl setenv` and Keychain writes, so the user runs those.

## 2. State
- GitHub token: fine-grained, no expiry, in Keychain `github-pat`. `~/.zshrc` exports it; LaunchAgent `~/Library/LaunchAgents/local.github-pat-env.plist` sets it for apps at login.
- Plugin `github@claude-plugins-official` installed and connected as nkangmin.
- `~/.claude/toolkit.json`: `coding.plugins` = [github@claude-plugins-official], coding connectors [], "GitHub" not in `keep`. Picked by the e2e run: `kinds.coding.skills` = [code-review (anthropics/knowledge-work-plugins), debug, refactor]; `kinds.docs.skills` = [doc-coauthoring, documentation-writer].
- Current mode: coding. claude.ai "파일 생성 및 편집" off; connectors Claude Docs, Gmail, Google Drive, Notion off.
- Old non-official skills (systematic-debugging, python-testing-patterns, git-workflow-and-versioning, technical-writing) sit in `~/.claude/skills-off/`; mattpocock code-review moved to `~/.claude/skills-backup/code-review-mattpocock`.
- `install.py --check` warns: `modelSettings.claude-sonnet-5-5.autoCompactWindow` is "auto" (not 400000). Not fixed.
- `switch.py` enables/disables plugins via `claude plugin`, and turns off skills in `installed` that this kind did not pick.
- `pick.py --official` prints only `package@skill installs` for official results (`official_min_installs`, default 1000); the four commands (both copies) use it so searches add little context.
- `~/.claude/settings.json` (backup `settings.json.bak-20261205`): bashOutputMaxChars=6000, env MAX_MCP_OUTPUT_TOKENS=6000, CLAUDE_CODE_FILE_READ_MAX_OUTPUT_TOKENS=8000, CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=50.
- All 11 `autoCompactWindow` entries in `~/.claude/settings.json` raised 150000 → 400000. With CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=50, compaction still fires near 200k; remove or raise that override to use the full 400k.
- `SESSION_NOTES.md` at repo root is git-excluded (`.git/info/exclude`); the tracked copy is `docs/SESSION_NOTES.md`.

## 2a. Added 2026-12-06
- Status line: `switch.py --apply [--lang "Python/FastAPI"]` writes `~/.claude/mode`; mod `mods/usage-line-mode` (marketplace `playbook-mods`, installed with `install.py --apply --mods`) shows mode, languages, 5h and weekly usage with reset time. Original usage-line (claude.ai account plugin) was turned off by the user.
- `install.py --agents` seeds `~/.claude/toolkit.json` if missing and copies `lang.py`; `switch.py` explains a missing config.
- `kinds.<kind>.pinned: true` skips the fresh skill pick; `kinds.<kind>.app_plugins {on, off}` is printed as a checklist (claude.ai plugins cannot be switched by Claude; Claude cannot operate its own app). Docs kind saved with 14 items.
- Open: skills now count as plugins in the app's plugin tab; how the app toggles local skills is unverified. Coding kind has no app_plugins yet.

## 2b. Decisions (this session)
- /코딩 e2e: the user chose option B — replace the four non-official coding skills with official picks, because the commands' rule is official-only.
- Same-name skill: back up, never delete (least destructive), now a rule in step 1.
- Sign-in page in step 4: ask the user to sign in in the pane; never type credentials, now a rule in step 4.
- /document and /code are byte-identical to /문서 and /코딩; reruns changed nothing.
- Files changed: setup/commands/{문서,document,코딩,code}.md, the same four under templates/basic/.claude/commands/, docs/SESSION_NOTES.md.

## 2c. Added later 2026-12-06 (uncommitted)
- lang.py: English words only (Korean removed), `/spring`-style framework words (top-level `frameworks`), max 2 languages (`ignored`), frameworks unlimited.
- find.py: cached `npx skills find` (7 days, `--fresh`), cache `~/.claude/toolkit-cache.json`; commands use it.
- switch.py `base` kind = reset; `/기본` command (Korean) calls it. Commands also check connectors with `session_connectors_status` and report audits in one line per skill.
- Tests 63 OK. Live copies in `~/.claude` updated; not committed/released.

## 3. Pushed (main == origin/main)
- a13aa18 1.7.0: toolkit switches skills by task kind (switch.py)
- 2214d39 /문서 and /코딩 commands switch skills, plugins, connectors, account skills
- 7c836c7 find-skills picks skills afresh each run
- daf9065 switch.py turns off installed skills not picked
- 7da003c /코딩 language step (/파이썬, /C# ...)
- 0b432a2 pick.py --official compact output
- Version stays 1.7.0 (no release cut since).
- 5995412 notes; 28a3d1d: the four commands (setup/ and templates/ copies, also copied to `~/.claude/commands/`) gained two rules: sign-in page in step 4 → ask the user to sign in in the pane; same-name skill on install → move the old one to `~/.claude/skills-backup/<name>-<owner>`.

## 4. Verified
- unittest discover OK (52 tests).
- All four commands run end to end for real (2026-12-05): /문서, /document, /코딩, /code. Reruns of the same kind change nothing.

## 5. Not verified
- LaunchAgent not tested after a reboot.

## 6. Improvement ideas (not started; user picks)
1. ~~Real end-to-end run of the four commands~~ (done)
2. Framework words like `/spring`
3. Cap on skill count when several languages are given
4. Show current mode in the status line
5. Auto-check connectors and account settings
6. Cache of picked skills
7. Short summary of audit results
8. `/기본` command to reset
9. Tests for the above

## 7. How to resume
1. Read this file. `git status -sb` should show main...origin/main clean.
2. Check tests: `python3 -m unittest discover -s tests`.
3. Ask the user which item in section 6 to do next.
4. Release only when asked: `python3 tools/release.py "..."`.
