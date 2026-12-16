#!/usr/bin/env python3
"""Finds candidate failures in local session logs for an eval set. Read-only on the logs.

  python3 tools/eval_mine.py [--out FILE]   default ~/.claude/workbench-evals/candidates.jsonl

A candidate is a turn the user corrected ("아니", "다시", "wrong", ...), interrupted,
or a tool call the user rejected with a reason. Each line keeps the task prompt that
came before it. The file holds your conversation text, so it is written outside the
repo. Review it by hand and turn 20-50 real failures into tasks for eval_run.py
(Anthropic, "Demystifying evals for AI agents").
"""
import argparse
import glob
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "setup", "hooks"))
from workbench_stop import prompt  # noqa: E402

CORRECTION = re.compile(r"^\s*(아니|아뇨|틀렸|틀린|잘못|다시 해|다시해|그게 아니|그거 말고|안 ?돼|왜 안|"
                        r"no\b|nope\b|wrong\b|that'?s not|not what|undo\b|revert\b|stop\b)", re.I)
INTERRUPT = "[Request interrupted by user"
REJECTED = "the user said:"


def text(item):
    content = (item.get("message") or {}).get("content")
    if isinstance(content, str):
        return content
    return " ".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")


def rejection(item):
    content = (item.get("message") or {}).get("content")
    for block in content if isinstance(content, list) else []:
        if isinstance(block, dict) and block.get("type") == "tool_result" and REJECTED in str(block.get("content")):
            return str(block["content"]).split(REJECTED, 1)[1].strip()
    return None


def candidates(items, source):
    task = None
    for item in items:
        if item.get("type") != "user":
            continue
        reason = None
        said = text(item)
        if INTERRUPT in said:
            reason = "interrupted"
        elif prompt(item) and task and CORRECTION.match(said):
            reason = "corrected"
        elif rejection(item):
            reason, said = "rejected tool call", rejection(item)
        if reason and task:
            yield {"source": source, "time": item.get("timestamp"), "kind": reason,
                   "task": task[:2000], "feedback": said.strip()[:1000]}
        if prompt(item) and INTERRUPT not in said:
            task = said.strip()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="~/.claude/workbench-evals/candidates.jsonl")
    args = ap.parse_args(argv)
    found = []
    for path in sorted(glob.glob(os.path.expanduser("~/.claude/projects/*/*.jsonl"))):
        items = []
        for line in open(path, encoding="utf-8", errors="ignore"):
            try:
                items.append(json.loads(line))
            except ValueError:
                pass
        found += candidates(items, path)
    seen = set()  # resumed and forked sessions repeat earlier lines
    found = [c for c in found if (c["task"], c["feedback"]) not in seen and not seen.add((c["task"], c["feedback"]))]
    out = Path(args.out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in found), encoding="utf-8")
    kinds = {}
    for c in found:
        kinds[c["kind"]] = kinds.get(c["kind"], 0) + 1
    print("%d candidates %s -> %s" % (len(found), kinds, out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
