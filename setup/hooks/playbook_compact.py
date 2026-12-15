#!/usr/bin/env python3
"""SessionStart(compact) hook: after compaction, put the project's progress file
back in context (idea from planning-with-files).

CLAUDE.md is already re-read after compaction, so rules are not re-injected;
only the first of PROGRESS_FILES found in the project root, last 8,000 characters
(hook context is capped at 10,000). Silent when there is none.
Turn off with PLAYBOOK_DISABLED_HOOKS=compact.
"""
import json
import os
import sys
from pathlib import Path

PROGRESS_FILES = ("PLAN.md", "PROGRESS.md", "SESSION_NOTES.md")
SIZE = 8000


def progress(folder):
    for name in PROGRESS_FILES:
        path = Path(folder) / name
        if path.is_file():
            text = path.read_text(encoding="utf-8", errors="ignore").strip()
            if len(text) > SIZE:
                text = "...\n" + text[-SIZE:]
            return "Progress file %s (re-read after compaction):\n\n%s" % (name, text)
    return None


def main():
    if {"compact", "all"} & set(os.environ.get("PLAYBOOK_DISABLED_HOOKS", "").replace(",", " ").split()):
        return 0
    try:
        data = json.loads(sys.stdin.buffer.read())
        text = progress(os.environ.get("CLAUDE_PROJECT_DIR") or data["cwd"])
    except Exception:
        return 0
    if text:
        sys.stdout.buffer.write((text + "\n").encode("utf-8"))  # not the console code page
    return 0


if __name__ == "__main__":
    sys.exit(main())
