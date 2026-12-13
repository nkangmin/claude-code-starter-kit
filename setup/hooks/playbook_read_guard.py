#!/usr/bin/env python3
"""PreToolUse(Read|Grep|Glob) hook: stop whole-file reads of large text files, cap Grep content output.

A large file read without offset or limit enters the context in full and is reread
on every later turn. This sends Claude back to search first and read a range. Passing
limit (or offset) reads anything on purpose, so nothing is blocked for good.
Generated files (minified, maps, lock files, dist/build output, node_modules) and logs get
a lower limit. A Grep in content mode without head_limit gets head_limit 100; any explicit
head_limit (0 = unlimited) is respected.

Claude Code already cuts Glob at 100 paths, so only one case is left: a match-all pattern in a
folder holding dependencies or build output, where those 100 paths are mostly noise. It is
refused with a hint; any narrower pattern or path passes.
"""
import json
import os
import re
import sys

LIMIT = 20000  # bytes; about 5,000 tokens
NOISY_LIMIT = 8000
HUGE = 1_000_000
NOISY = re.compile(r"(?:\.(?:log(?:\.\d+)?|jsonl|lock|map)|\.(?:min|generated)\.\w+|\.g\.cs|\.designer\.cs|\.pb\.go"
                   r"|_pb2(?:_grpc)?\.py|package-lock\.json|pnpm-lock\.yaml|go\.sum)$", re.I)
NOISY_DIRS = {"node_modules", "dist", "build", ".next"}
GREP_LINES = 100
CATCH_ALL = re.compile(r"(?:\*\*/)*\*{1,2}(?:/\*)?(?:\.\*)?")  # *, **, **/*, **/*.*
HEAVY = NOISY_DIRS | {".venv", "venv", "target", "__pycache__"}
SKIP = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".ipynb", ".svg"}


def is_noisy(path, cwd=None):
    """A log, or a file a tool wrote. Folder names count only below the project folder."""
    path, cwd = path.replace("\\", "/"), (cwd or "").replace("\\", "/").rstrip("/")
    if cwd and path.startswith(cwd + "/"):
        path = path[len(cwd) + 1:]
    return bool(NOISY.search(path)) or bool(NOISY_DIRS & set(path.split("/")[:-1]))


def reason(tool_input, cwd=None):
    """Why this read should be narrowed, or None to let it through."""
    path = tool_input.get("file_path") or ""
    if any(tool_input.get(k) is not None for k in ("offset", "limit", "pages")) or tool_input.get("allow_large"):
        return None
    if os.path.splitext(path)[1].lower() in SKIP:
        return None
    if not os.path.isfile(path):
        return None  # missing, a folder or a device: let Read handle it
    try:
        size = os.path.getsize(path)
    except OSError:
        return None  # missing or unreadable: let Read report it
    noisy = is_noisy(path, cwd)
    if size <= (NOISY_LIMIT if noisy else LIMIT):
        return None
    lines, seen = 0, 0
    with open(path, "rb") as f:
        while seen < 8_000_000:  # enough to describe it; never scan a huge file whole
            chunk = f.read(1 << 20)
            if not chunk:
                break
            lines, seen = lines + chunk.count(b"\n"), seen + len(chunk)
    count = "%d lines" % lines if seen >= size else "over %d lines" % lines
    hint = ("It is a log or generated file: Grep it for the error or name you need" if noisy
            else "Grep it for the symbol or text you need (-n gives line numbers)")
    tail = ("It is very large: never read it whole, or let a subagent search it and report back."
            if size > HUGE else "To read it whole on purpose, pass limit.")
    return "Playbook read guard: %s is %d KB (%s). %s, then Read with offset and limit. %s" % (
        path, size // 1000, count, hint, tail)


def capped_grep(tool_input):
    """The Grep input with a line cap, or None to leave it alone."""
    if tool_input.get("output_mode") != "content" or tool_input.get("head_limit") is not None:
        return None
    return dict(tool_input, head_limit=GREP_LINES)


def broad_glob(tool_input, cwd=None):
    """Why this Glob should be narrowed, or None to let it through."""
    if not CATCH_ALL.fullmatch(tool_input.get("pattern") or ""):
        return None
    root = os.path.join(cwd or ".", tool_input.get("path") or "")
    heavy = sorted(d for d in HEAVY if os.path.isdir(os.path.join(root, d)))
    if not heavy:
        return None
    return ("Playbook read guard: this pattern also lists %s, and Glob shows only 100 paths. "
            "Use a narrower pattern or path, such as src/**/* or **/*.py." % ", ".join(heavy))


def main():
    if {"read", "all"} & set(os.environ.get("PLAYBOOK_DISABLED_HOOKS", "").replace(",", " ").split()):
        return 0
    try:
        data = json.loads(sys.stdin.buffer.read())
        tool_input = data["tool_input"]
        grep = data.get("tool_name") == "Grep"
        check = broad_glob if data.get("tool_name") == "Glob" else reason
        why = None if grep else check(tool_input, data.get("cwd"))
        capped = capped_grep(tool_input) if grep else None
    except Exception:
        return 0
    if capped:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": capped}}))
    if why:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": why}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
