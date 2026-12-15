---
name: data
description: Switch to data work by turning local skills, plugins and connectors on or off
argument-hint: "[task] [--dry-run] [--refresh]"
disable-model-invocation: true
---

Read `../mode-undo/SWITCH.md` from this skill's folder and follow it with MODE = `data`.
Arguments: $ARGUMENTS

Local preset:
- On: spreadsheets, CSV, SQL, notebooks, charts, database connectors already set up.
- Off: deploy, design, slide and writing-only tools.
- Optional: offer to turn off the coding-only agents `implementer`, `debugger`, `architect` if present (Team below then does without them).

Helper: `python data_profile.py FILE` (this skill's folder; CSV, TSV, JSON, JSONL, SQLite read-only).
Team: `scout` inventories data, `implementer` writes the analysis script with sanity checks, `debugger` on failures, `reviewer` checks method (opus for money or production decisions).
