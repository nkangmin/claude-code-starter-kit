#!/usr/bin/env python3
"""Runs an eval set k times per task and reports pass@k and pass^k.

  python3 tools/eval_run.py TASKS.jsonl            show what would run (spends nothing)
  python3 tools/eval_run.py TASKS.jsonl --run -k 3 run it (uses your Claude usage)

One task per line: {"id": "...", "prompt": "...", "dir": "project folder", "check": "shell command"}
("dir" may be relative to the tasks file; "check" runs inside the copy with $EVAL_DIR = the tasks file's folder.)
"check" runs in the OS shell (sh, or cmd.exe on Windows). For one that works on both, write these without quotes:
  {python}    the Python running this tool      {eval_dir}  the tasks file's folder
  {eval_run}  this file; `{python} {eval_run} --hidden-test FILE` copies FILE to tests/test_hidden.py and runs tests/
Each trial runs `claude -p` in a fresh copy of "dir" (the original is never touched),
then runs "check" in that copy: exit code 0 is a pass. pass^k (all k trials pass)
measures consistency; pass@k (any passes) measures capability.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

IGNORE = shutil.ignore_patterns(".git", "node_modules", ".venv", "__pycache__")


def scores(results):
    """{task id: [bool per trial]} -> (pass@k, pass^k) as fractions of tasks."""
    if not results:
        return 0.0, 0.0
    return (sum(any(r) for r in results.values()) / len(results),
            sum(all(r) and bool(r) for r in results.values()) / len(results))


def usage_of(answer):
    """Tokens, cost and turns from `claude -p --output-format json`, summed over every model used."""
    try:
        data = json.loads(answer)
    except ValueError:
        return None
    per_model = data.get("modelUsage") or {}
    tokens = sum(m.get(k, 0) for m in per_model.values()
                 for k in ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens"))
    return {"tokens": tokens, "output": sum(m.get("outputTokens", 0) for m in per_model.values()),
            "cost": data.get("total_cost_usd", 0.0), "turns": data.get("num_turns", 0), "models": sorted(per_model)}


def summary(trials):
    """[(passed, usage)] -> mean tokens, mean cost, mean turns over trials that reported usage."""
    used = [u for _, u in trials if u]
    if not used:
        return 0, 0.0, 0.0
    return (sum(u["tokens"] for u in used) // len(used), sum(u["cost"] for u in used) / len(used),
            sum(u["turns"] for u in used) / len(used))


def claude_command(prompt, model=None, vanilla=False, plugin=None, allow=None):
    """The headless run for one trial. vanilla leaves out user-level settings and rules
    (~/.claude: CLAUDE.md, hooks, deny rules, plugins), so the kit can be compared on and off."""
    return (["claude", "-p", prompt, "--permission-mode", "acceptEdits", "--permission-prompts", "none",
             "--no-session-persistence", "--output-format", "json"] + (["--model", model] if model else [])
            + (["--setting-sources", "project,local"] if vanilla else [])
            + (["--plugin-dir", plugin] if plugin else []) + (["--allowedTools", allow] if allow else []))


def check_command(check, windows=os.name == "nt"):
    """Puts quoted variable references in place of the placeholders, so the shell never parses a path."""
    for name, variable in (("python", "EVAL_PYTHON"), ("eval_dir", "EVAL_DIR"), ("eval_run", "EVAL_RUN")):
        check = check.replace("{%s}" % name, ('"%%%s%%"' if windows else '"$%s"') % variable)
    return check


def run_check(task, work):
    env = dict(os.environ, EVAL_DIR=task.get("_base", ""), EVAL_PYTHON=sys.executable,
               EVAL_RUN=str(Path(__file__).resolve()))
    return subprocess.run(check_command(task["check"]), shell=True, cwd=work, capture_output=True, env=env)


def hidden_test(source):
    """Run from a check, inside the trial's copy: cp + unittest without shell-specific syntax."""
    shutil.copy(source, Path("tests") / "test_hidden.py")
    return subprocess.call([sys.executable, "-m", "unittest", "discover", "-s", "tests"])


def trial(task, model, timeout, keep=None, label="", vanilla=False, plugin=None, allow=None, no_plan_gate=False):
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp) / "work"
        shutil.copytree(Path(task["dir"]).expanduser(), work, ignore=IGNORE, symlinks=True)
        command = claude_command(task["prompt"], model, vanilla, plugin, allow)
        command[0] = shutil.which(command[0]) or command[0]
        feed = {"stdin": subprocess.DEVNULL}
        if command[0].lower().endswith((".cmd", ".bat")):  # cmd.exe cuts an argument at a newline
            feed = {"input": command.pop(2).encode("utf-8")}
        # a plugin under test must add its rules even if ~/.claude (excluded by vanilla) already has them
        env = dict(os.environ, WORKBENCH_FORCE_RULES="1") if plugin and vanilla else None
        if no_plan_gate:  # headless runs have nobody to approve a plan; the L3 rule text stays, only the edit block goes
            env = dict(env or os.environ, WORKBENCH_DISABLED_HOOKS="orchestrate")
        try:
            run = subprocess.run(command, cwd=work, capture_output=True, timeout=timeout, env=env, **feed)
            answer = run.stdout.decode("utf-8", "replace")
        except subprocess.TimeoutExpired:
            answer, check = "timeout", None
        else:
            check = run_check(task, work)
        passed = check is not None and check.returncode == 0
        if keep and not passed:  # keep what a failed trial did, for reading later
            out = Path(keep) / label
            shutil.copytree(work, out / "work", ignore=IGNORE, symlinks=True, dirs_exist_ok=True)
            (out / "claude.json").write_text(answer, encoding="utf-8")
            if check is not None:
                (out / "check.txt").write_bytes(check.stdout + check.stderr)
        return passed, usage_of(answer)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tasks", nargs="?")
    ap.add_argument("--hidden-test", help="for use inside a check: run this test file against the current folder")
    ap.add_argument("-k", type=int, default=3)
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--model")
    ap.add_argument("--timeout", type=float, default=900, help="seconds per trial")
    ap.add_argument("--keep", help="folder to save failed trials (files, Claude's answer, check output)")
    ap.add_argument("--vanilla", action="store_true",
                    help="leave out ~/.claude settings and rules (setting sources project,local) for an on/off comparison")
    ap.add_argument("--plugin-dir", help="load this plugin for every trial")
    ap.add_argument("--allow", help="extra allowed tools, for example 'Bash(python3 -m unittest *)'")
    ap.add_argument("--no-plan-gate", action="store_true",
                    help="turn off only the orchestrate hook (it blocks L3 edits until a user approves a plan; headless has none)")
    ap.add_argument("--out", help="append one JSON line per trial (task, model, passed, tokens, cost, turns)")
    args = ap.parse_args(argv)
    if args.hidden_test:
        return hidden_test(args.hidden_test)
    if not args.tasks:
        ap.error("the following arguments are required: tasks")
    tasks = [json.loads(line) for line in open(args.tasks, encoding="utf-8") if line.strip()]
    for task in tasks:  # "dir" may be relative to the tasks file
        task["_base"] = str(Path(args.tasks).resolve().parent)  # $EVAL_DIR in "check"
        if "dir" in task and not Path(task["dir"]).expanduser().is_absolute():
            task["dir"] = str(Path(args.tasks).resolve().parent / task["dir"])
    for task in tasks:
        missing = {"id", "prompt", "dir", "check"} - set(task)
        if missing:
            raise SystemExit("task %s lacks %s" % (task.get("id", "?"), sorted(missing)))
    if not args.run:
        print("%d tasks x %d trials = %d claude runs. Add --run to start." % (len(tasks), args.k, len(tasks) * args.k))
        return 0
    results, everything = {}, []
    for task in tasks:
        trials = [trial(task, args.model, args.timeout, args.keep, "%s-%d" % (task["id"], i + 1), args.vanilla,
                        args.plugin_dir and str(Path(args.plugin_dir).resolve()), args.allow,
                        args.no_plan_gate) for i in range(args.k)]
        results[task["id"]] = [passed for passed, _ in trials]
        everything += trials
        tokens, cost, turns = summary(trials)
        print("%-26s %s  tokens %9d  cost $%.3f  turns %4.1f" % (
            task["id"], "".join("P" if r else "." for r in results[task["id"]]), tokens, cost, turns), flush=True)
        if args.out:
            with open(args.out, "a", encoding="utf-8") as f:
                for passed, usage in trials:
                    f.write(json.dumps({"task": task["id"], "model": args.model or "default",
                                        "setup": "plugin" if args.plugin_dir else "vanilla" if args.vanilla else "user", "passed": passed,
                                        **(usage or {})}) + "\n")
    capable, consistent = scores(results)
    tokens, cost, turns = summary(everything)
    print("pass@%d %.0f%%   pass^%d %.0f%%   mean per trial: tokens %d, cost $%.3f, turns %.1f" % (
        args.k, 100 * capable, args.k, 100 * consistent, tokens, cost, turns))
    return 0


if __name__ == "__main__":
    sys.exit(main())
