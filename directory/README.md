# starter-kit-lite

Agents and skills for people starting with Claude Code. This edition is Markdown only: no hooks, no scripts, no settings changes.

## Install

```
/plugin install starter-kit-lite --marketplace nkangmin/claude-code-starter-kit
```

## What is inside

- Skills: `/start`, `/orchestrate`, `/safe-ask`, `/handoff`, `/kit-init`, `/hf-models`
- Agents: chief-orchestrator, scout, architect, implementer, debugger, reviewer, web-reader, guide

## Permissions and network

Agents and skills act through Claude Code's normal tools, under your permission settings. `/hf-models` reads public model information from huggingface.co and needs no token. The web-reader agent searches and reads public pages. See the [privacy policy](PRIVACY.md).

## Not included

The command guard, output trimming and other automatic hooks are only in the full kit: https://github.com/nkangmin/claude-code-starter-kit

MIT license.
