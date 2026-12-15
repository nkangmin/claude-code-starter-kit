---
name: coding
description: Switch to coding work by turning local skills, plugins and connectors on or off
argument-hint: "[task] [--dry-run] [--refresh]"
disable-model-invocation: true
---

Read `../mode-undo/SWITCH.md` from this skill's folder and follow it with MODE = `coding`.
Arguments: $ARGUMENTS

Local preset:
- On: language servers, testing, review, debugging, git and build tooling.
- Off: office documents, slides, spreadsheets, research-only and data-analysis-only tools.
- With `--refresh`, ask which languages first and use them in the cache key (`coding:python`) and as a second line of the mode text.
- Offer to move `implementer`, `debugger`, `architect` back from `agents-off/` if they are there.

Helper: `python code_map.py PATH|--changed` (this skill's folder) lists symbols with line ranges.
Team: `scout` then `implementer` (L2); `architect`, `implementer`s, `debugger`, `reviewer` with approval (L3).
