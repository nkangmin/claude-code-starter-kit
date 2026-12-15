---
name: mode-undo
description: Undo the last mode switch or reset
argument-hint: "[--dry-run]"
disable-model-invocation: true
---

Script `mode_backup.py` in this skill's folder (`MB` below; run with `python3`, Windows `py` or `python`). Answer in
the user's language. Never uninstall, delete or overwrite; `--scope user` on every plugin command.
With `--dry-run`: add it to every `MB` call, never `MB skip`, and stop after showing the plan in step 3.

1. `MB status`. No current backup: say "Already undone" if `undone` is true, else nothing to undo; stop. A `problem`:
   ask "Skip this backup?" and on yes run `MB skip`; change nothing else.
2. Plan against the real state (`claude plugin list --json`, connector status, `MB skills`): set each plugin and connector
   that differs back to `enabledBefore` (null = disable, never uninstall), and `MB revert-moves --dry-run` for skills.
   An item no longer installed, or with a non-user plugin scope, goes under Failed.
3. Show the plan with `createdAt` and `older`, ask "Undo?"; stop on anything but yes.
4. `MB revert-moves`, then the toggles. Read the state again and retry a failure once.
5. Restore the mode: `MB set-mode "<modeBefore>"`, or `MB clear-mode` when it is null. Nothing failed: `MB pop`, so the
   next run undoes the switch before. Only permanent failures left: ask whether to set the backup aside (`MB skip`).
   Otherwise keep it, so a second run can finish.
6. Report: Restored, Unchanged, Failed, Pending auth, Mode, Backups left.
