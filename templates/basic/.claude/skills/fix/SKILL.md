---
name: fix
description: Fix an error or failing test from its message - find the cause, patch as little as possible, and prove it by running it again
disable-model-invocation: true
argument-hint: "[error message or what goes wrong]"
---
The problem is the text typed after the command. If there is none, ask what was done, what happened and what was expected.

1. **Reproduce** Run the failing command or test and keep the key lines. If it cannot be run, say so and work from the message. Never run anything that deletes data, deploys or publishes.
2. **Find the cause** Read only the lines the message points to and their callers. State the cause in one plain sentence with `path:line`; if it is a guess, say so. For a long log or a wide search use the `debugger` or `scout` agent.
3. **Patch** Fix the cause, not the symptom, with the smallest change. Never silence a test, delete a check or swallow the error to make it pass. Ask first if it touches login, payment or stored data, or more than three files.
4. **Prove** Run the same command again. After two failed attempts, stop, say what was ruled out and ask.
5. **Report** in the user's language, at most 6 lines: cause, what changed, the command and its result, how to undo (/rewind).
