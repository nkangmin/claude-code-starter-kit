# starter-kit-lite

Agents and skills for people starting with Claude Code. This edition is Markdown only: no scripts and no configuration changes.

## What is inside

- Skills: `/start`, `/orchestrate`, `/safe-ask`, `/handoff`, `/kit-init`, `/hf-models`
- Agents: chief-orchestrator, scout, architect, implementer, debugger, reviewer, web-reader, guide

## Permissions and network

Agents and skills act through Claude Code's normal tools, under your permission settings. `/hf-models` reads public model information from the Hugging Face Hub and needs no token. The web-reader agent searches and reads public pages. See the [privacy policy](PRIVACY.md).

## Not included

The command guard, output trimming and other automation are only in the full kit, in the same repository.

MIT license.
