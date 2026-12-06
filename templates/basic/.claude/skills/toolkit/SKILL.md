---
name: toolkit
description: At the start of a task, turn on the skills, plugins and connectors it needs and turn off the ones it does not, within permissions the user granted once. Use when a new kind of task starts or the user asks which tools to use.
argument-hint: "[task]"
---
Task: $ARGUMENTS (if empty, use the current request)

Every enabled skill, plugin and connector adds its description to every turn, so keep only what this task needs.

**1. Permissions (once)** Read `~/.claude/toolkit.json`. If it is missing, ask the user these questions in one go and save the answers there:
- turn installed plugins and skills on or off for each task: `auto` or `ask`
- turn connectors on or off for each task: `auto` or `ask`
- install new skills found for a task: `trusted` (install without asking when the owner is in `trusted_owners` or installs >= `min_installs`; ask for the rest) or `ask`
- Hugging Face per task (`auto` or `ask`): pick models with /hf-models and look up Spaces and datasets
- always-on items that must never be turned off (offer the current list)
Save as `{"consent": {"toggle": "auto|ask", "connectors": "auto|ask", "install": "trusted|ask", "hf": "auto|ask"}, "trusted_owners": ["anthropics", "vercel-labs", "huggingface", "microsoft", "github"], "min_installs": 10000, "keep": [...], "installed": [], "profiles": {}}`. A missing `install` means `ask`. The user can edit or delete the file at any time.

**2. What is on now** `claude plugin list --json` (CLI-installed plugins), `ls ~/.claude/skills ~/.claude/skills-off` (standalone skills; `skills-off` holds the ones turned off), the connector list from this app's connector status tool if there is one (it also lists app servers such as Claude in Chrome and computer use, whose instructions are sent every turn; only the user can switch those off, in the app's settings), `~/.claude/plugins/synced` (plugins synced from claude.ai; only the user can toggle those, in claude.ai settings), and the account (claude.ai) skills from the app's skill list tool (`ListSkills`) where there is one; these are a separate list from `~/.claude/skills`, and the user sees them in the app's settings. `claude plugin details <name>` shows a plugin's always-on token cost. If reading `~/.claude` is refused, ask the user to allow it rather than planning blind.

**3. What the task needs** Name the kind of task in a few words (for example "Python backend bug", "React UI", "docs", "ML model choice", "security review", "release"). If `profiles` in `toolkit.json` has it, use that list. Otherwise always search, even when installed items seem enough: run `npx skills find "<query>" </dev/null | python3 "${CLAUDE_SKILL_DIR}/pick.py"` for 1 to 3 queries (it marks each result `auto` true or false by the saved policy), check the app's account skill search (`SearchSkills`) and the app's connector registry for the task's services. Keep at most 3 new skills that fit the task, then save the chosen lists (skills, connectors, Hugging Face items) as a new profile.

**3b. Task kinds** `kinds` in `toolkit.json` groups items by kind of work, for example `coding` and `docs`: `{"kinds": {"docs": {"skills": [...], "plugins": [...], "connectors": [...], "account_skills": [...]}}}`. `/document` and `/code` switch to `docs` and `coding` directly, picking that kind's skills afresh with find-skills each time. When the task is one of these kinds, run `python3 "${CLAUDE_SKILL_DIR}/switch.py" <kind>`: it turns that kind's skills and plugins on and every one listed only under other kinds off (never `keep`), and prints the connectors and account skills to switch. With `toggle: auto` add `--apply`. For a kind's first use, or when its list is missing a skill the task needs, run find-skills searches for that kind (step 3) first and add what you install to the kind's `skills`. Then switch connectors on and off from the printed lists (step 5), and add or list account skills the same way.

**4. Plan** Show one short table: item, kind, on → off or off → on, reason, and token cost if known. Never turned off, even with `auto`: items in `keep`, this skill, plugins that carry hooks or security checks (such as this kit's plugin), and skills listed in `~/.claude/playbook-manifest.json` (the installer tracks them). Turning those off needs the user's yes each time.

**5. Apply** with the saved permission (`auto` and `trusted` apply now; `ask` waits for a yes). Doing nothing is not a result: if nothing changed, say why for each kind (local skills, account skills, connectors, Hugging Face), and name which list each change is in.
- plugin: `claude plugin enable|disable <name>` (applies from the next session)
- standalone skill: move its folder between `~/.claude/skills/` and `~/.claude/skills-off/` (applies from the next session)
- connector: turn task connectors on and others off with this app's connector switch where available; otherwise tell the user to use `/mcp`. A connector not yet added (found in the registry) needs the user's sign-in: show the suggest card or name it
- Hugging Face (ML tasks, with `hf` consent): run /hf-models for up to 3 models, and search Spaces and datasets with the Hugging Face connector (or the public API); list them with license, size and link in the profile. Downloading weights or duplicating a Space still states the size or cost and waits for a yes
- account (claude.ai) skill: to add, show the app's add card (`SuggestSkills`, trigger `proactive`) with the task's keywords; to turn off, list the enabled ones this task does not use by name and tell the user to switch them off in the app's settings (skills), since no tool switches them. Save both lists in the profile (`account_skills_add`, `account_skills_off`)
- synced claude.ai plugin, or anything that needs a sign-in: tell the user exactly what to switch, and where
- new skill: `auto` true installs now, otherwise ask first; then `npx skills add <owner/repo> -s <skill> -g -a claude-code </dev/null` without `-y` or `--bypass-audit` (the audit stays on; if it fails or asks, stop and ask the user), read its SKILL.md and report what it does and what it can run. Add the installed skill names to the `installed` list in `toolkit.json` so later tasks can turn them off

**6. Report** what changed, what waits for the next session or for the user, and the profile saved. Never change permission modes, hooks or security settings here.
