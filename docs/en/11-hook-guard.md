# 11. Hook guards and permissions

**What** A `PreToolUse` hook inspects Bash commands before they run, and `permissions.allow/deny` forms a second layer.

**Why** Unlike a "don't do that" instruction, a hook actually blocks.

**How** ([guard_hook.py](../../templates/agent-pipeline/scripts/guard_hook.py), [settings.json](../../templates/agent-pipeline/.claude/settings.json))
- Read `tool_input.command` from the JSON on stdin. **Exit 2 = block** (exit 1 does not block).
- Block on any error (fail-closed). Use the exec form (`"command": "python3", "args": [...]`) with `"onFailure": "block"` so a hook that cannot start also blocks (v2.1.295+); on older versions append `|| exit 2`.
- Matcher `Bash|PowerShell`. A `Bash` matcher also sees the Monitor tool, where allowing or rewriting input has no effect.
- If a hook rewrites the command (`updatedInput`), permission rules are checked again on the new command.
- Examples blocked: secret files, token caches, `rm -rf`, `curl`/`wget`, approval files.
- Keep allow rules narrow, per script, such as `Bash(python3 scripts/x.py *)`. A space before `*` also matches the bare command; without it, `x.py*` matches `x.pyc` too. The command file must also say "Bash is only for a single `python scripts/...` line" so it matches the allow list.

**Test**
```bash
echo '{"tool_input":{"command":"cat .env"}}' | python3 scripts/guard_hook.py; echo $?
```
It should print `2`.

**Deny rules** `Read(.env)` matches `.env` in any folder (gitignore rules); add `Read(.env.*)` for `.env.local`. A Bash deny does not match a program called by path or inside `sh -c`, and `Read` deny does not stop `cat .env` in Bash, so the hook also asks about shell reads of secrets.

**Turn findings into rules** When a review finds a real problem, add it as a deterministic rule with a test, first logging only, then warning, then blocking ([ratchet](https://github.com/itsthecsguy/ratchet) idea). Measure false alarms on past commands first ([guard_replay.py](../../tools/guard_replay.py)).

**Canaries** A fake secret file that nothing should read shows when something tries. In Anthropic's sandbox-escape evaluation (1,700+ scenarios), honeytokens would have stopped about 93% of escapes, with no false positives.

**The kit's guard** ([workbench_guard.py](../../setup/hooks/workbench_guard.py), [13](13-install.md)), unlike the template hook above, only asks and never blocks; if it cannot read its input, the normal permission flow applies. The prompt says what is at risk (English and Korean) and what to ask Claude after choosing No if unsure. A heredoc body is normally treated as data, but when its line feeds an interpreter such as `python`, `sh`, `bash`, `zsh`, `node`, `ruby` or `perl`, it is checked as code.

**Limits** Only `Bash` is inspected, and a regex can be bypassed with a rewritten command: on the kit's [bypass corpus](../../tests/guard_corpus.jsonl) it asks on 69 of 80 risky forms, and the 11 misses are listed. Treat it as a guard against mistakes, not a security boundary, and combine it with file permissions, sandboxing and deny rules. The template's `.env` rule is broad and may give false positives.
