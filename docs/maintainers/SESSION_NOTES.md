# SESSION_NOTES (2026-12-06)

## Removed and why
- The `/toolkit` skill (`pick.py`, `switch.py`, `lang.py`, `find.py`), `toolkit.json` and its seed, and the `/기본` command.
- Reason: plugins synced from an account can only be switched in the app window, so a script cannot do the switching reliably.
- Also gone: the `/toolkit` rule line in `setup/CLAUDE.en.md` and `setup/CLAUDE.ko.md`, and the copy-list entries in `install.py`.

## What remains
- `/document` and `/code` (`setup/commands/`, `templates/basic/.claude/commands/`): plain read-and-tell commands. They read connectors, plugins and skills and show what to turn on and off in a window; connectors are switched with approval.
- `install.py --mods` and the usage-line-mode mod are kept (restore `mods/usage-line-mode` from git if missing).
- `workbench_statusline.py` is unchanged; it shows the mode only if `~/.claude/mode` exists.
- Team, `/team`, `/handoff`, `/kit-init`, `/hf-models` are unchanged.

## Checks
- `python3 -m unittest discover -s tests`: 38 tests, OK.
- `python3 tools/check_docs.py`: ok.
- Not done: no commit, no version bump (CHANGELOG entry is "Unreleased").
