# Privacy policy: starter-kit-lite

Last updated: 2026-12-14

starter-kit-lite is a set of Markdown instructions for Claude Code. It has no code, server or telemetry, and its author receives no data from it.

## What it reads and writes

The skills and agents read files in the project you are working on. Some write there when you ask: `/handoff` writes `SESSION_NOTES.md`, `/kit-init` writes the project instructions file, and `/orchestrate` may write `PLAN.md`. These files stay on your machine unless you share them.

## What leaves your machine

- `/hf-models` sends your search words to the Hugging Face Hub, or to a Hugging Face connector you have connected.
- The `web-reader` agent sends search words and page addresses through Claude Code's web tools to the search service and the sites it reads.

Claude Code itself sends your conversation to Anthropic under Anthropic's own privacy policy. Hugging Face and other sites apply their own policies.

## Retention and contact

The author stores nothing. Questions: open an issue in the plugin's repository.
