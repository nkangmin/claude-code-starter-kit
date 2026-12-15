---
name: mode-reset
description: Turn off what mode switches turned on and clear the mode, undoably
argument-hint: "[--dry-run]"
disable-model-invocation: true
---

Script `mode_backup.py` in the `mode-undo` skill folder (`MB` below; run with `python3`, Windows `py` or `python`). Answer in
the user's language. Never uninstall, delete or overwrite; `--scope user` on every plugin command.

1. `MB reset-plan` and `claude plugin list --json` (plus connector status). Turn off only the listed plugins and
   connectors that are enabled now; move the listed skills. Hand-made changes stay. Nothing is installed or re-enabled.
   Nothing to change and no mode: say "Already at the baseline" and stop.
2. Show the plan and ask "Reset?" (`--dry-run` stops here).
3. Record it first: pipe the chosen `plugins`, `connectors` and `skillMoves` to `MB push` (no `--mode`). If it fails,
   apply nothing.
4. `MB clear-mode`; only if step 3 answered `written: true`, `MB apply-moves`, then the toggles. Read the state again and retry a failure once.
5. Report: Mode (None), Turned off, Kept, Skill moves, Failed, Undo (`/mode-undo`). Changes apply in a new session.
