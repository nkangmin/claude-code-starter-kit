#!/usr/bin/env python3
"""Wall-clock benchmark: one dispatcher process per event vs one process per hook script.

  python3 tools/bench_dispatch.py [--runs 30]

Uses a temp CLAUDE_CONFIG_DIR and cwd; prints median and p95 in ms per event. Stdlib only, no network.
"""
import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time

HOOKS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "setup", "hooks")
EVENTS = {  # event -> (scripts the dispatcher merges, stdin payload)
    "pre-bash": (["guard", "trim_tests"], {"hook_event_name": "PreToolUse", "tool_name": "Bash",
                                           "tool_input": {"command": "ls -la"}}),
    "pre-edit": (["edit_guard", "orchestrate_guard"], {"hook_event_name": "PreToolUse", "tool_name": "Edit",
                 "tool_input": {"file_path": "/tmp/x.py", "old_string": "a", "new_string": "b"}}),
    "user-prompt": (["context", "scope", "router"], {"hook_event_name": "UserPromptSubmit",
                                                     "prompt": "fix the failing test in parser"}),
    "session-start": (["session"], {"hook_event_name": "SessionStart", "source": "startup"}),
}


def launch(args, raw, env, cwd):
    t = time.perf_counter()
    subprocess.run([sys.executable] + args, input=raw, env=env, cwd=cwd,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    return (time.perf_counter() - t) * 1000


def p95(xs):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(0.95 * (len(xs) - 1))))]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--runs", type=int, default=30)
    runs = max(1, ap.parse_args().runs)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, CLAUDE_CONFIG_DIR=tmp, PYTHONDONTWRITEBYTECODE="1")
        print("%-14s %-22s %-22s %s" % ("event", "dispatcher med/p95 ms", "separate med/p95 ms", "speedup"))
        for event, (scripts, payload) in EVENTS.items():
            raw = json.dumps(payload).encode()
            one = [os.path.join(HOOKS, "workbench_dispatch.py"), event]
            many = [[os.path.join(HOOKS, "workbench_%s.py" % s)] for s in scripts]
            launch(one, raw, env, tmp)  # warm-up
            d, s = [], []
            for _ in range(runs):
                d.append(launch(one, raw, env, tmp))
                s.append(sum(launch(a, raw, env, tmp) for a in many))
            md, ms = statistics.median(d), statistics.median(s)
            print("%-14s %-22s %-22s %.2fx" % (event, "%.1f / %.1f" % (md, p95(d)),
                                               "%.1f / %.1f (%d procs)" % (ms, p95(s), len(many)), ms / md))


if __name__ == "__main__":
    main()
