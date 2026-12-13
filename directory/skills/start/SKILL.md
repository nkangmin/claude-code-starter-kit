---
name: start
description: First steps for a Claude Code beginner in this project (stack, safety check, three prompts to try, basic controls)
disable-model-invocation: true
---
Look only at the manifests, the README's first section, `.gitignore`, `.claude/settings.json` and file names; never open secret files (`.env`, keys, credentials) and change nothing. Warn about secret files that git tracks or does not ignore, and about missing git.

Answer in the user's language (Korean if they write Korean, or if unsure ask), in everyday words, at most 25 lines:
1. **This project** what it is and how it is organized, 2-3 lines.
2. **Safety check** each warning in plain words with one next step (tracked secrets first), asking one yes per step. Change nothing without a yes, and do only the step approved. If the permission mode is `default`, you may offer `acceptEdits` (file edits run without asking, commands still ask) in `.claude/settings.local.json`; never suggest `bypassPermissions`.
3. **Try one of these** three prompts built from real files you saw: one question (explain), one small fix with a check, one plan-first task.
4. **Controls** `Esc` stop what is running · `/plan` plan before changing · `/rewind` go back to before a change · `/handoff` save notes · `/clear` start fresh (after /handoff).
If this is an ML project, add two lines within the limit: a Hugging Face connector or plugin, when connected, lets `/hf-models` search the Hub; keep `HF_TOKEN` in an environment variable, never in chat, code or a committed file.

Until the user says stop, after each change say what changed, how to check it and the next step, in plain words, and explain jargon.
