---
name: research
description: Switch to research work by turning local skills, plugins and connectors on or off
argument-hint: "[task] [--dry-run] [--refresh]"
disable-model-invocation: true
---

Read `../mode-undo/SWITCH.md` from this skill's folder and follow it with MODE = `research`.
Arguments: $ARGUMENTS

Local preset:
- On: web search and reading, paper and source search, notes, document export.
- Off: build, test, deploy, design and office-automation tools.
- Optional: offer to turn off the coding-only agents `implementer`, `debugger`, `architect` if present (Team below then does without them).

Helper: `python research_ledger.py REPORT` (this skill's folder; `--max-age-days`).
Team: up to 4 `web-reader`s on separate questions, `scout` for the local cross-check, you synthesize, `reviewer` (opus for high-stakes decisions) looks for unsupported leaps and missing counter-evidence.
