# 04. Permission modes, auto mode and sandbox

**What** How much Claude may do without asking, and where a hard boundary comes from.

**Why** Every prompt you approve without reading is a guard that does nothing. Pick a mode so that the prompts left are the ones worth reading, and put real limits in deny rules and the sandbox.

**Modes** ([permission modes](https://code.claude.com/docs/en/permission-modes))
| Mode | Runs without asking | Use for |
|---|---|---|
| `default` (Manual) | Reads | Unfamiliar code, risky repositories |
| `acceptEdits` | Plus edits and common file commands in the project | Normal work you review as a diff |
| `plan` | Reads; no edits until you approve the plan | Starting a task ([01](01-daily-workflow.md)) |
| `auto` | Everything, with a classifier checking each action | Long tasks you will not watch |
| `dontAsk` | Only what allow rules permit; the rest is denied | CI and locked-down runs |
| `bypassPermissions` | Everything | Throwaway containers and VMs only |

- `Shift+Tab` cycles default, acceptEdits and plan; `claude --permission-mode <mode>` sets it at start; `permissions.defaultMode` in settings sets the default.
- **Deny rules hold in every mode**, bypass included. Allow rules do nothing in bypass.
- **Auto mode** pauses and asks again after three blocks in a row or twenty in total. It can only be the default from `~/.claude/settings.json`, not from a project's settings. Availability depends on plan and model; check the page.

**Sandbox** ([sandboxing](https://code.claude.com/docs/en/sandboxing))
- Off by default. Turn on with `/sandbox`, or `"sandbox": {"enabled": true}` in settings.
- Applies to Bash (and PowerShell, Monitor): writes only to the project, temp and added folders; network only to `sandbox.network.allowedDomains` (starts empty). Reads still cover most of the machine, so add `sandbox.filesystem.denyRead` for secrets.
- Does not cover the Read, Edit, Write and WebFetch tools, hooks or MCP servers: deny rules still matter.
- macOS uses Seatbelt; Linux and WSL2 need bubblewrap and socat. Native Windows runs unsandboxed unless `sandbox.failIfUnavailable` is true.

**What this repository does** Installs a guard hook that asks before destructive or secret-reading commands ([11](11-hook-guard.md)); measured on 1,669 past commands it asked on 2.22% ([13](13-install.md)). It does not turn on the sandbox or change your mode, because both change how every session behaves and depend on your setup. The guard is a seatbelt against mistakes; the sandbox is the boundary. The prompt says in English and Korean what is at risk and what to ask Claude if unsure. The test and build output trimming hook rewrites the command; in `default` and `acceptEdits` modes it answers "allow" only when your own rules already allow the plain command, and otherwise you may still be asked ([13](13-install.md)).

**Suggested setup** Daily work: `acceptEdits` plus the guard. Long unattended work on your machine: `auto` or the sandbox, with deny rules for secrets. CI: `-p` with `dontAsk` or `--permission-prompts none` and an explicit tool list ([19](19-unattended-runs.md)). Never `bypassPermissions` on a machine with your keys on it.

**Limits** Mode names, defaults and auto-mode requirements change between versions; check `claude --help` and the page above. Classifier decisions are not deterministic.
