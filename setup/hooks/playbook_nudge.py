#!/usr/bin/env python3
"""PostToolUseFailure(Bash) hook: after 3 failed Bash calls in a row, tell Claude
to stop retrying and change approach (idea from token-optimizer).

The streak is counted from the session log, so no state file and no hook on
successful calls are needed. Silent otherwise. Turn off with
PLAYBOOK_DISABLED_HOOKS=nudge.
"""
import json
import os
import re
import sys

LIMIT = 3
# The form playbook_trim_tests.wrap() gives a command; its random key differs on every run.
WRAPPED = re.compile(r'set -o pipefail; (.*) 2>&1 \| "[^"]*" "[^"]*playbook_trim_tests\.py" --collect \w+; .*')
TEXT = ("Playbook: %d Bash calls in a row have failed. Stop retrying variations. "
        "Read the error, find the cause, and change approach, or ask the user.")

SAME = ("Playbook: the same command failed twice. Do not run it again unchanged: find the cause first "
        "(for a failing test, hand only the error output to the debugger agent).")


def entries(path, size=400_000):
    """Parsed lines from the end of a session log (the first may be cut, so it is skipped if broken)."""
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - size))
            lines = f.read().decode("utf-8", "ignore").splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def blocks(items, role):
    for item in items:
        if item.get("type") == role and isinstance((item.get("message") or {}).get("content"), list):
            for block in item["message"]["content"]:
                if isinstance(block, dict):
                    yield block


def streak(items, current=None):
    """Failed Bash results in a row at the end of the log, plus the current failure."""
    bash = {b.get("id") for b in blocks(items, "assistant") if b.get("type") == "tool_use" and b.get("name") == "Bash"}
    results = [b for b in blocks(items, "user") if b.get("type") == "tool_result" and b.get("tool_use_id") in bash
               and b.get("tool_use_id") != current]
    count = 1
    for result in reversed(results):
        if result.get("is_error") is not True or "doesn't want to proceed" in str(result.get("content")):
            break
        count += 1
    return count


def unwrap(command):
    found = WRAPPED.fullmatch(command or "")
    return found.group(1) if found else command


def repeated(items, command, current=None):
    """True if this exact command already failed once since the last successful Bash call."""
    used = {b.get("id"): (b.get("input") or {}).get("command") for b in blocks(items, "assistant")
            if b.get("type") == "tool_use" and b.get("name") == "Bash"}
    same = 0
    for result in reversed([b for b in blocks(items, "user") if b.get("type") == "tool_result"]):
        if result.get("tool_use_id") not in used or result.get("tool_use_id") == current:
            continue
        if result.get("is_error") is not True or "doesn't want to proceed" in str(result.get("content")):
            break
        same += unwrap(used[result["tool_use_id"]]) == unwrap(command)
    return same == 1


def main():
    if {"nudge", "all"} & set(os.environ.get("PLAYBOOK_DISABLED_HOOKS", "").replace(",", " ").split()):
        return 0
    try:
        data = json.loads(sys.stdin.buffer.read())
        if data.get("is_interrupt") or data.get("tool_name", "Bash") != "Bash":
            return 0
        items = entries(data["transcript_path"])
        count = streak(items, data.get("tool_use_id"))
        command = (data.get("tool_input") or {}).get("command")
        again = bool(command) and repeated(items, command, data.get("tool_use_id"))
    except Exception:
        return 0
    text = TEXT % count if count >= LIMIT and count % LIMIT == 0 else SAME if again else None
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUseFailure",
                                                 "additionalContext": text}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
