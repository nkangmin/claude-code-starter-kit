---
name: mode-undo
description: Undo the last mode switch or reset
argument-hint: "[--dry-run]"
disable-model-invocation: true
---

Script `mode_backup.py` in this skill's folder (`MB`; run with `python3`, Windows `py` or `python`). Answer in the
user's language. Never uninstall, delete or overwrite.

1. `MB undo-plan --dry-run`. `status` "nothing to undo" or "already undone": say so and stop. A `problem`: ask "Skip
   this backup?" and on yes run `MB skip`; change nothing else.
2. Show what it would restore (`moved`, `wouldRun`, `createdAt`, `older`) and ask "Undo?"; stop on anything but yes.
   With `--dry-run` stop after step 1.
3. `MB undo-plan`: moves skills and agents back, sets user-scope plugins to their earlier state, restores the mode,
   and retires the backup only if nothing failed (otherwise run it again, or `MB skip` if the failure is permanent).
4. Report: `moved`, `plugins`, `unchanged`, `failed`, `manual_only` (for the user to click), `older`.
