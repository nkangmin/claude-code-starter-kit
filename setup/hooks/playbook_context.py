#!/usr/bin/env python3
"""UserPromptSubmit hook: short guidance about context size as the session grows.

Everything in the main context is read again on every later turn, so a long session
pays for old tool output and long edits over and over. Above FIRST tokens, and again
at every STEP more, this adds one note before Claude reads the prompt. The advice gets
firmer by tier: delegate and trim, then /compact or a handoff, then stop and hand off.
The size comes from the last main-session reply's usage in the transcript.
"""
import json
import os
import sys


def _number(name, default):
    try:
        return max(1, int(os.environ.get(name, default)))
    except ValueError:
        return default


FIRST = _number("PLAYBOOK_CONTEXT_FIRST", 100000)
STEP = _number("PLAYBOOK_CONTEXT_STEP", 50000)
STATE_DIR = os.environ.get("PLAYBOOK_STATE_DIR") or os.path.join(os.path.expanduser("~"), ".claude", "playbook-state")


def context_tokens(lines):
    """Prompt size of the last main-session assistant reply, or 0."""
    size = 0
    for line in lines:
        if '"usage"' not in line:
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        usage = (entry.get("message") or {}).get("usage")
        if entry.get("isSidechain") or not isinstance(usage, dict):
            continue
        total = sum(usage.get(k) or 0 for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
        if total:  # replies after an interrupt or API error report 0; keep the last real size
            size = total
    return size


# (note for Claude, Korean line, English line); tiers are FIRST, FIRST+STEP, FIRST+2*STEP and up.
TIERS = (
    ("Split the work: give wide searches and bulky writes (docs, many files) to a subagent, read ranges, keep "
     "command output short. If this prompt starts a different task, tell the user to run /handoff, then /clear.",
     "다른 작업이면 /handoff 다음 /clear, 같은 작업이면 /compact 를 쓰세요.",
     "New task: /handoff, then /clear. Same task: /compact."),
    ("Delegate any further reading of more than a few files to a subagent. At the next finished step ask the user "
     "to run /compact (same task) or /handoff, then /clear (new task).",
     "지금 단계가 끝나면 같은 작업은 /compact, 새 작업은 /handoff 다음 /clear 를 하세요.",
     "After this step: /compact for the same task, or /handoff then /clear for a new one."),
    ("Do not start large work in this context. Finish the current step, then tell the user: what is done and what "
     "is left (2 lines), run /handoff, then /clear, then say 'Read SESSION_NOTES.md and continue'.",
     "너무 큽니다. 지금 /handoff 다음 /clear 를 하고 'SESSION_NOTES.md 읽고 계속해'라고 하세요.",
     "Too large. Run /handoff now, then /clear, then say 'Read SESSION_NOTES.md and continue'."),
)


def tier(size):
    return TIERS[max(0, min(len(TIERS) - 1, (size - FIRST) // STEP))]


def note(size, reported):
    """(text or None, new reported level). Speaks once per level: FIRST, FIRST+STEP, ..."""
    if size < FIRST:
        return None, 0  # after /clear or compaction the levels start over
    level = FIRST + (size - FIRST) // STEP * STEP
    if level <= reported:
        return None, reported
    return ("Context is about %dk tokens and every turn rereads it. %s Say anything meant for the user in "
            "their language." % (size // 1000, tier(size)[0])), level


def user_message(size, prompt):
    """One line shown to the user, in Korean when the prompt is Korean."""
    k = size // 1000
    if any("\uac00" <= c <= "\ud7a3" for c in prompt):
        return "대화가 약 %dk 토큰입니다. %s" % (k, tier(size)[1])
    return "This conversation is about %dk tokens. %s" % (k, tier(size)[2])


def main():
    if {"context", "all"} & set(os.environ.get("PLAYBOOK_DISABLED_HOOKS", "").replace(",", " ").split()):
        return 0
    try:
        data = json.loads(sys.stdin.buffer.read())
        session = "".join(c for c in str(data.get("session_id") or "") if c.isalnum() or c == "-")
        if not session:
            return 0
        with open(data["transcript_path"], encoding="utf-8", errors="ignore") as f:
            f.seek(max(0, os.fstat(f.fileno()).st_size - 4_000_000))  # the tail is enough
            size = context_tokens(f)
        os.makedirs(STATE_DIR, mode=0o700, exist_ok=True)  # per user, not a shared /tmp
        state = os.path.join(STATE_DIR, "context-" + session)
        try:
            reported = int(open(state).read())
        except (OSError, ValueError):
            reported = 0
        text, level = note(size, reported)
        if level != reported:
            with open(state, "w") as f:
                f.write(str(level))
    except Exception:
        return 0
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text},
                          "systemMessage": user_message(size, str(data.get("prompt") or ""))}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
