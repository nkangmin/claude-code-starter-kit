---
name: mode-reset
description: Turn off what mode switches turned on and clear the mode, undoably
argument-hint: "[--dry-run] [--include-orphans] [--clear-cache]"
disable-model-invocation: true
---

Script `mode_backup.py` in the `mode-undo` skill folder (`MB` below; run with `python3`, Windows `py` or `python`). Answer in
the user's language. Never uninstall, delete or overwrite; `--scope user` on every plugin command.

Flags: `--dry-run` adds `--dry-run` to every `MB` call, shows the plan and stops. `--include-orphans` goes to `MB reset-plan`.
`--clear-cache` runs `MB clear-cache` after confirmation. Without a flag, do neither.

1. `MB reset-plan` and `claude plugin list --json` (plus connector status). Turn off only the listed plugins and
   connectors that are enabled now; move the listed skills and agents. Hand-made changes stay. Nothing is installed or re-enabled.
   Show `orphans` (items in `skills-off/` or `agents-off/` with no record; moved back only with `--include-orphans`) and `conflicts`
   (kept as they are: never overwrite). Nothing to change, no mode and no flag work: say "Already at the baseline",
   write nothing and stop.
2. Show the plan and ask "Reset?" (`--dry-run` stops here).
3. Record it first: pipe the chosen `plugins`, `connectors` and `skillMoves` to `MB push` (no `--mode`). If it fails,
   apply nothing.
4. `MB clear-mode`; only if step 3 answered `written: true`, `MB apply-moves`, then the toggles. Then `MB clear-cache`
   if asked. Read the state again and retry a failure once.
5. Report: Mode (None), Turned off, Kept, Skill and agent moves, Orphans, Conflicts, Failed, Undo (`/mode-undo`; a cleared cache
   is not restored). Changes apply in a new session.
