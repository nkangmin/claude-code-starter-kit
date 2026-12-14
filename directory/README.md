# starter-kit-lite

Agents and skills for people starting with Claude Code. This edition is Markdown only: no scripts and no configuration changes.

## What is inside

- Skills: `/start`, `/idea`, `/fix`, `/check`, `/safe-ask`, `/orchestrate`, `/handoff`, `/kit-init`, `/hf-models`
- Agents: chief-orchestrator, scout, architect, implementer, debugger, reviewer, web-reader, guide

## Examples

- `/idea a shopping list app for my family` asks up to three questions, writes a short plan, then builds it step by step.
- `/fix the tests fail after I renamed a function` finds the cause, makes a small patch and runs the tests again.
- `/check` reviews what you changed before you save it with git and explains any risk in plain words.

## Troubleshooting

- A command is not listed: start a new session, and check that the plugin is turned on. Its full name starts with `starter-kit-lite:`.
- A step did not work: type `/rewind` to go back, or `Esc` to stop what is running.
- The session got long and slow: type `/handoff`, then `/clear`.

## Permissions and network

Agents and skills act through Claude Code's normal tools, under your permission settings. `/hf-models` reads public model information from the Hugging Face Hub and needs no token. The web-reader agent searches and reads public pages. See the [privacy policy](PRIVACY.md).

## Support

Open an issue in the repository linked on this listing. Do not include passwords or keys.

## Not included

The command guard, output trimming and other automation are only in the full kit, in the same repository.

MIT license.
