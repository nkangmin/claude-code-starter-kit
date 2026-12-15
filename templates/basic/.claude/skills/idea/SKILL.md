---
name: idea
description: Turn a rough idea into a small written plan with a few questions, then build it one verified step at a time
disable-model-invocation: true
argument-hint: "[your idea]"
---
The idea is the text typed after the command. If PLAN.md already exists, read it first and ask whether to continue it or start over; never overwrite it silently.

1. **Ask** at most 3 questions, one message, in the user's language: who uses it and for what, the one thing it must do first, and where it should run. Offer a default answer for each.
2. **Plan** Write PLAN.md, at most 30 lines: the goal, what is left out for now, then 3-6 steps, each with its files and how to check it (a command or something to look at). Prefer what the project already uses. Say what is uncertain.
3. **Wait** for the user's OK before writing any code.
4. **Build** one step at a time. Run its check, mark it done in PLAN.md, and say in plain words what changed and what to try. Stop after each step unless told to continue.
5. A new wish goes into PLAN.md as a later step, not into the current one.
