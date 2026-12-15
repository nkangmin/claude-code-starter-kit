---
name: document
description: Switch to writing documents by turning local skills, plugins and connectors on or off
argument-hint: "[task] [--dry-run] [--refresh]"
disable-model-invocation: true
---

Read `../mode-undo/SWITCH.md` from this skill's folder and follow it with MODE = `document`.
Arguments: $ARGUMENTS

Local preset:
- On: documents, slides, PDF, writing, translation, drive and mail connectors already set up.
- Off: language servers, build, test, deploy and data-pipeline tools.
- Optional: offer to turn off the coding-only agents `implementer`, `debugger`, `architect` if present (Team below then does without them).

Helper: `python doc_lint.py PATH...` (this skill's folder; `--glossary`, `--max-chars`).
Team: `scout` gathers terms and facts, `implementer` drafts long parts, `reviewer` checks claims against sources (opus for executive or legal text).
