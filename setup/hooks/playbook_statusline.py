#!/usr/bin/env python3
"""Status line: model, mode, context use, 5-hour and weekly limit use. Calls no model (terminal CLI)."""
import json
import sys
from pathlib import Path


def line(data, mode=""):
    parts = [(data.get("model") or {}).get("display_name") or "Claude"]
    if mode:
        parts.append("mode " + mode)
    used = (data.get("context_window") or {}).get("used_percentage")
    if used is not None:
        parts.append("context %d%%" % used + (" - consider /compact or /clear" if used >= 70 else ""))
    limits = data.get("rate_limits") or {}
    for key, label in (("five_hour", "5h"), ("seven_day", "weekly")):
        limit = (limits.get(key) or {}).get("used_percentage")
        if limit is not None:
            parts.append("%s limit %d%%" % (label, limit))
    return " | ".join(parts)


if __name__ == "__main__":
    try:
        try:
            mode = " · ".join(x for x in (Path.home() / ".claude" / "mode").read_text().splitlines() if x.strip())
        except OSError:
            mode = ""
        print(line(json.loads(sys.stdin.buffer.read()), mode))
    except Exception:
        print("Claude")
