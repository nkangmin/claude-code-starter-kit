---
name: kit-init
description: Write a short, verified CLAUDE.md for this project (commands that were actually run, only non-obvious rules)
disable-model-invocation: true
argument-hint: "[notes about the project]"
---
Goal: a project CLAUDE.md of at most 15 lines that holds only what Claude cannot learn by reading the code. Notes from the user: $ARGUMENTS

**1. Find the commands** Read only the manifests that exist: `package.json` scripts, `pyproject.toml`, `setup.cfg`, `Makefile`, `justfile`, `Cargo.toml`, `go.mod`, `pom.xml`, `build.gradle*`, CI files under `.github/workflows/`, and the README's setup section. Pick the test command, and if they exist a fast single-test form, lint or type check, and build or run.

**2. Verify them** Run the test command once (time limit 5 minutes; skip commands that deploy, publish, migrate a real database or need secrets). Write down whether it passed. A command that was not run is marked "(not run)" in the file.

**3. Find what is not obvious** Look for things a newcomer would get wrong: generated or vendored folders, a non-default package manager, required environment variables (names only, never values), unusual conventions visible in the code (money in integer cents, a custom error type everyone must use). Leave out anything a linter, the type system or a quick read already enforces, and general advice ("write clean code").

**4. Write or propose**
- No `CLAUDE.md` yet: write it in this shape, nothing else:
  ```
  # <project>
  - Test: `<command>` (<passed | failed: one line | not run>). One test: `<command>`
  - Lint/types: `<command>`
  - Build/run: `<command>`
  - <non-obvious rule>
  - Do not edit `<generated folder>` by hand.
  ```
- A `CLAUDE.md` already exists: do not overwrite it. Show a diff of at most 10 changed lines (fix wrong commands, cut stale or obvious lines) and apply it only after the user agrees.
- If `.claude/settings.json` has no deny rules for secrets and the project has `.env` files, suggest `"deny": ["Read(.env)", "Read(.env.*)"]`; do not write it unasked.

**5. Report** The file, which commands were run and their results, and what was left out and why, in at most 8 lines. For a beginner, add one line: `/start` shows prompts to try next.
