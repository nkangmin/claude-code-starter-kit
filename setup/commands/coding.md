---
description: Show what to turn on and off for coding work
argument-hint: [task]
---
Tell me what to turn on and off for coding work, then start on the task, if any: $ARGUMENTS

Read the current state; change nothing yourself except connectors in step 3 and the mode file in step 6.

0. Delete `~/.claude/mode` (`rm -f`) so the status line shows no mode while things are being switched.
1. Read: `mcp__ccd_connectors__session_connectors_status` (connectors), `ListPlugins` (claude.ai plugins on the account), `ListSkills` (claude.ai skills), and `ls ~/.claude/skills ~/.claude/skills-off` (local skills). Load the tools with ToolSearch if they are deferred.
2. Compare with these lists (claude.ai plugins are only ever turned on, never off: the user keeps them) and keep only what differs from the current state:
   - On: plugins superpowers, code-review, frontend-design, security-guidance, playwright, context7, claude-code-setup; local skills code-review, debug, refactor.
   - Off: connectors Claude Docs, Gmail, Google Drive, Notion; claude.ai skills docx, pdf, pptx, xlsx; local skills doc-coauthoring, documentation-writer, technical-writing.
3. Connectors: switch them with `mcp__ccd_connectors__set_session_connector_enabled` (the user approves each call), then say the change applies when the turn ends.
3b. Language, before any recommendation or window: ask with `AskUserQuestion` (header "언어", `multiSelect: true`) which language this work uses. The options are exactly these three: C#, Python, Java. Do not add others. In step 4 also search for plugins and skills for the chosen languages (`SearchPlugins` / `SearchSkills` by language name, for example the language server plugin) and put those not yet enabled on the add card.
4. Everything else no tool can switch. Do not open a browser and do not write text lists.
   - To turn on (claude.ai plugins and skills that are not enabled yet): find them with `SearchPlugins` / `SearchSkills` (by name) and show the add card with `SuggestPluginInstall` / `SuggestSkills` (`trigger: "user_asked"`, short Korean descriptions); the user presses the add button. Leave out what `ListPlugins` / `ListSkills` already show as enabled.
   - To turn off (local skills, anything else listed Off): show one window with `mcp__visualize__show_widget` (call `mcp__visualize__read_me` first): a "끄기" column, each item a button that toggles a check, with a done count.
   - If nothing differs, say so in one line instead.
5. Say what was switched and what is left for the window, then ask once with `AskUserQuestion`: "다 바꿨나요?" (options: "다 바꿨어요", "아직이에요"). On "아직이에요", wait for the user to say they are done, then ask again.
6. Only after "다 바꿨어요": write the mode and the chosen languages (line 2, comma-separated, e.g. `Python, C#`) so the status line shows them: `printf 'coding\nPython, C#\n' > ~/.claude/mode`, and say so in one line.
Reply in Korean.
