#!/usr/bin/env python3
"""PostToolUse(Edit|Write|MultiEdit) hook: a syntax check of the one file just edited.

Python is parsed, JSON is loaded, Markdown is checked for an unclosed code fence. Read-only,
silent when the file passes, and it never repeats the file's text. Files over 1 MB and
JSON-with-comments files are skipped. Turn off with PLAYBOOK_DISABLED_HOOKS=fastcheck.
"""
import ast
import json
import os
import re
import sys
import warnings

MAX_BYTES = 1_000_000
JSONC_NAME = re.compile(r"(?:[tj]sconfig.*|\.devcontainer)\.json", re.I)
JSONC_DIRS = {".vscode", ".devcontainer"}
COMMENT_LINE = re.compile(r"^\s*(?://|/\*)", re.M)
QUOTE = re.compile(r"^ {0,3}(?:> ?)+")
LIST = re.compile(r"^\s*(?:[-*+]|\d{1,9}[.)])\s+")
FENCE = re.compile(r"^(\s*)(`{3,}|~{3,})(.*)$")


def python_error(raw):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # warnings would quote the source
            ast.parse(raw)
    except SyntaxError as error:
        # messages may quote a name from the file; single characters such as '(' are kept
        message = re.sub(r"'[^']{2,}'|\"[^\"]{2,}\"", "'...'", str(error.msg))
        return "line %s, column %s: %s (checked with Python %d.%d; ignore this if the project targets another version)" % (
            (error.lineno or 1, error.offset or 1, message) + sys.version_info[:2])
    return None


def json_error(path, text):
    parts = re.split(r"[\\/]", path)
    if JSONC_NAME.fullmatch(parts[-1]) or JSONC_DIRS & set(parts[:-1]):
        return None
    if not text.strip() or COMMENT_LINE.search(text):
        return None
    try:
        json.loads(text)
    except json.JSONDecodeError as error:
        if text.startswith(("//", "/*"), error.pos):
            return None  # a comment at the end of a line
        return "line %d, column %d: %s" % (error.lineno, error.colno, error.msg)
    return None


def markdown_error(text):
    opened = None  # (line number, fence, indent, quoted)
    in_list = in_comment = False
    for number, line in enumerate(text.split("\n"), 1):
        line = line.rstrip("\r")
        quote = QUOTE.match(line)
        body = line[quote.end():] if quote else line
        if opened and opened[3] and not quote:
            opened = None  # leaving a block quote ends its fence
        if opened:
            match = FENCE.match(body)
            if (match and match[2][0] == opened[1][0] and len(match[2]) >= len(opened[1])
                    and not match[3].strip() and len(match[1]) <= opened[2] + 3):
                opened = None
            continue
        if in_comment or body.lstrip().startswith("<!--"):
            in_comment = "-->" not in body
            continue
        item = LIST.match(body)
        if item:
            in_list, body = True, body[item.end():]
        elif body and not body[0].isspace():
            in_list = False
        match = FENCE.match(body)
        if match and (len(match[1]) <= 3 or in_list) and not (match[2][0] == "`" and "`" in match[3]):
            indent = len(match[1]) + (item.end() if item else 0)
            opened = (number, match[2], indent, bool(quote))
    if opened:
        return "line %d, column %d: code fence %s is never closed" % (opened[0], opened[2] + 1, opened[1][:10])
    return None


def check(path):
    """What is wrong with the file, or None."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in (".py", ".json", ".md") or not os.path.isfile(path) or os.path.getsize(path) > MAX_BYTES:
        return None
    with open(path, "rb") as f:
        raw = f.read(MAX_BYTES)
    if ext == ".py":
        return python_error(raw)
    text = raw.decode("utf-8-sig")
    return json_error(path, text) if ext == ".json" else markdown_error(text)


def main():
    if {"fastcheck", "all"} & set(os.environ.get("PLAYBOOK_DISABLED_HOOKS", "").replace(",", " ").split()):
        return 0
    try:
        data = json.loads(sys.stdin.buffer.read())
        path = os.path.join(data.get("cwd") or "", data["tool_input"]["file_path"])
        problem = check(path)
        if problem:
            name = " ".join(os.path.basename(path).split())
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "PostToolUse",
                "additionalContext": "Playbook fast check: %s: %s\nFix it before going on." % (name, problem)}}))
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
