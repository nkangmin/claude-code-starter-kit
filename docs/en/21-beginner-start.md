# 21. Beginner start in 5 minutes

## 1. Install (1 minute)
You need Claude Code, Python 3 and git; on Windows also [Git for Windows](https://git-scm.com/download/win). Type these into Claude Code, one at a time:
```text
/plugin marketplace add nkangmin/claude-code-starter-kit
```
```text
/plugin install starter-kit@claude-code-starter-kit
```
Then start a new session.

## 2. First command (2 minutes)
Start `claude` in your project folder and type:
```text
/starter-kit:start
```
If no other command has the same name, `/start` is enough. It shows the project layout, a safety check (a deny rule for reading secret files, `.gitignore`, CLAUDE.md, git, secret files git already tracks, the permission mode), three prompts to try and the basic controls. It does not open secret files or change project files; it only asks git which files it tracks. A tracked secret comes with `git rm --cached` steps (older commits still hold it, so replace those keys). It warns about `bypassPermissions` and may offer `acceptEdits`. Each fix waits for your yes, and only the approved step is done. It only saves the coach mode setting in the Claude config folder. (With `install.py`, `/start` needs `--agents`.)

## 3. Five places people get stuck
| Situation | What to do |
|---|---|
| Not sure what to type | Copy an example from `/start`, or ask "explain what this project does" |
| You typed "fix everything", "fix this" or "add a new feature" | Claude first shows the goal, files and risk. Read it, then answer `yes` or `narrower`. It can miss some wordings; if it does not appear, say "show me the plan before changing anything" |
| A confirmation prompt looks scary | The guard's prompt gives the reason and what to ask. If unsure, choose **No** and ask "explain what this command does" |
| Slow, token warning, or compacted | Same task: `/compact`. New task: `/handoff`, `/clear`, then "Read SESSION_NOTES.md and continue" |
| Not sure what is next | Ask "what should I do next?" (the `guide` agent suggests a safe step) |

## 4. Undo
`Esc` stops what is running. `/rewind` goes back to before a change. In a git repository, commit before a large task.

## Plain-language mode
Running `/start` turns coach mode on: after each change Claude says in plain words what changed, how to check it and what to do next (uses a few more tokens). It stays on in new sessions until `/start off` (`/starter-kit:start off` with the plugin). The environment variable `PLAYBOOK_COACH=1` or `0` overrides the saved setting.

## Limits
The guard and the confirmations reduce mistakes; they are not a security boundary ([4](04-permissions-sandbox.md), [11](11-hook-guard.md)).
