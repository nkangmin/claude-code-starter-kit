#!/usr/bin/env python3
"""Replays local session logs through the nudge, Stop and compact hooks. Read-only.

  python3 tools/session_replay.py [examples]

Counts how often each hook would have fired, so a hook is kept on evidence
rather than guesswork (same idea as guard_replay.py). Subagent logs are skipped.
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "setup", "hooks"))
from workbench_nudge import LIMIT, streak  # noqa: E402
from workbench_stop import prompt, unverified  # noqa: E402


def load(path):
    out = []
    for line in open(path, encoding="utf-8", errors="ignore"):
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if item.get("type") in ("user", "assistant", "system"):
            out.append(item)
    return out


def failures(items):
    """(failed Bash results, nudges) replaying each failure with the log up to that point."""
    bash = set()
    failed = nudges = 0
    for i, item in enumerate(items):
        for block in (item.get("message") or {}).get("content") or []:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use" and block.get("name") == "Bash":
                bash.add(block.get("id"))
            if (block.get("type") == "tool_result" and block.get("tool_use_id") in bash and block.get("is_error") is True
                    and "doesn't want to proceed" not in str(block.get("content"))):
                failed += 1
                count = streak(items[:i], block.get("tool_use_id"))
                nudges += count >= LIMIT and count % LIMIT == 0
    return failed, nudges


def turns(items):
    """(turns, turns that would be blocked) cutting the log at each new user prompt."""
    starts = [i for i, item in enumerate(items) if prompt(item)] + [len(items)]
    blocked = [starts[k] for k in range(len(starts) - 1) if unverified(items[starts[k]:starts[k + 1]])]
    return len(starts) - 1, blocked


def main():
    show = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    files = [f for f in glob.glob(os.path.expanduser("~/.claude/projects/*/*.jsonl"))]
    totals = dict(sessions=0, failed=0, nudges=0, turns=0, blocked=0, compactions=0, compacted_sessions=0)
    examples = []
    for f in files:
        items = load(f)
        if not items:
            continue
        totals["sessions"] += 1
        failed, nudges = failures(items)
        n, blocked = turns(items)
        compactions = sum(1 for item in items if item.get("subtype") == "compact_boundary")
        totals["failed"] += failed
        totals["nudges"] += nudges
        totals["turns"] += n
        totals["blocked"] += len(blocked)
        totals["compactions"] += compactions
        totals["compacted_sessions"] += compactions > 0
        for i in blocked[:1]:
            content = items[i]["message"]["content"]
            text = content if isinstance(content, str) else " ".join(
                b.get("text", "") for b in content if isinstance(b, dict))
            examples.append(text.strip().replace("\n", " ")[:90])
    t = totals
    print("sessions: %(sessions)d" % t)
    print("nudge:   %d failed Bash calls, nudge would fire %d times" % (t["failed"], t["nudges"]))
    print("stop:    %d turns, gate would block %d (%.1f%%)" % (t["turns"], t["blocked"], 100 * t["blocked"] / max(t["turns"], 1)))
    print("compact: %(compactions)d compactions in %(compacted_sessions)d sessions" % t)
    print("turns the Stop gate would block (prompt start; check whether verifying was really missing):")
    for text in examples[:show]:
        print("  - " + text)


if __name__ == "__main__":
    main()
