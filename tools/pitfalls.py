#!/usr/bin/env python3
"""Drafts .claude/pitfalls.md from recurring failures in local session logs. Read-only on the logs.

  python3 tools/pitfalls.py [--days N] [--root DIR] [--project DIR | --all-projects] [--out FILE [--force]]

--project counts only log entries recorded with a cwd in that folder or below it.
It is the default when --out is inside a repository (the folder holding .claude, or
the .git root), so one project's notes do not describe another; --all-projects keeps
the scan of every project, which is also the default without such an --out.

At most 15 lines: failing command shapes, user corrections and guard denials, as
counts. Nothing from the logs is copied: every word printed is a constant of this
file or of the hooks (program and subcommand from an allowlist, an error class, a
guard reason), so messages, arguments, paths, hosts and secrets cannot appear.
Prints to stdout; --out writes a file and will not replace one without --force.
"""
import argparse
import collections
import datetime
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import diagnose  # noqa: E402
import eval_mine  # noqa: E402
import workbench_guard  # noqa: E402  (diagnose put the hooks folder on the path)

MIN_REPEAT = 3  # fewer failures of one shape is not a pattern
MAX_SHAPES = 8
MAX_LINES = 15
PROGRAMS = {
    "git": "add apply branch checkout cherry-pick clone commit diff fetch log merge mv pull push rebase reset restore "
           "rm show stash status switch tag worktree",
    "npm": "audit build ci install run start test", "pnpm": "add build install run test",
    "yarn": "add build install run test", "npx": "eslint jest prettier tsc vitest",
    "pip": "install list show uninstall", "uv": "add pip run sync venv",
    "cargo": "build check clippy fmt run test", "go": "build mod run test vet",
    "dotnet": "build restore run test", "docker": "build compose exec ps pull run",
    "gh": "api issue pr release repo run workflow", "kubectl": "apply delete describe exec get logs",
    "python": "-c -m", "python3": "-c -m", "py": "-c -m", "node": "",
    "pytest": "", "make": "", "tsc": "", "eslint": "", "ruff": "check format", "mypy": "", "jest": "", "vitest": "",
    "curl": "", "rg": "", "grep": "", "find": "", "ls": "", "cat": "", "sed": "", "awk": "", "bash": "",
}
MODULES = ("pytest", "unittest", "pip", "venv", "mypy", "ruff", "http.server", "json.tool")
ERRORS = (  # first match wins
    ("command not found", r"command not found|is not recognized as|CommandNotFoundException"),
    ("missing module", r"ModuleNotFoundError|No module named|Cannot find module"),
    ("encoding error", r"Unicode(De|En)codeError"),
    ("missing file or folder", r"No such file|cannot find the (path|file)|FileNotFoundError|ENOENT|Cannot find path"),
    ("permission denied", r"Permission denied|Access is denied|EACCES|PermissionError"),
    ("timed out", r"timed out|TimeoutError|ETIMEDOUT"),
    ("syntax or quoting error", r"SyntaxError|syntax error|unexpected EOF|ParserError|unterminated"),
    ("merge conflict", r"CONFLICT \(|Merge conflict"),
    ("test failure", r"AssertionError|FAILED|[Tt]ests? failed|failures=\d"),
)
SKIPPED = (diagnose.REJECTED, "Workbench guard", "hook error", "[Request interrupted")


def shape(command):
    """"program subcommand" from the allowlist, or None."""
    for part in re.split(r"&&|\|\||[;\n|]", command):
        words = part.split()
        while words and re.match(r"[A-Za-z_]\w*=", words[0]):
            words.pop(0)
        if not words or words[0] in ("cd", "export", "set", "source"):
            continue
        name = words[0].replace("\\", "/").rsplit("/", 1)[-1].lower()
        name = name[:-4] if name.endswith(".exe") else name
        if name not in PROGRAMS:
            return None
        allowed = PROGRAMS[name].split()
        sub = next((w for w in words[1:] if w in allowed), None)
        if sub == "-m":
            after = words[words.index("-m") + 1:]
            sub = "-m " + after[0] if after and after[0] in MODULES else "-m"
        return "%s %s" % (name, sub) if sub else name
    return None


def error_class(text):
    return next((label for label, pattern in ERRORS if re.search(pattern, text)), "other error")


def resolved(path):
    return os.path.normcase(os.path.realpath(path))


def project_of(out):
    """The repository an --out file belongs to, or None."""
    folder = os.path.dirname(os.path.realpath(out))
    home = resolved(os.path.expanduser("~"))
    if os.path.basename(folder).lower() == ".claude" and resolved(os.path.dirname(folder)) != home:
        return os.path.dirname(folder)
    while not os.path.exists(os.path.join(folder, ".git")):
        parent = os.path.dirname(folder)
        if parent == folder:
            return None
        folder = parent
    return folder


def within(project):
    """A test for "this log entry's cwd is the project folder or below it"."""
    top = resolved(project)
    below, known = os.path.join(top, ""), {}

    def test(item):
        cwd = item.get("cwd")
        if not isinstance(cwd, str) or not os.path.isabs(cwd):
            return False  # unknown place: never counted for one project
        if cwd not in known:
            try:
                path = resolved(cwd)
                known[cwd] = path == top or path.startswith(below)
            except (OSError, ValueError):
                known[cwd] = False
        return known[cwd]

    return test


def scan(root, days=None, project=None):
    belongs = within(project) if project else None
    since = None
    if days is not None:
        start = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)
        since = start.strftime("%Y-%m-%dT%H:%M:%S")
    failures, feedback, asks = collections.Counter(), collections.Counter(), collections.Counter()
    seen, denied, asked = set(), set(), set()
    for path in sorted(glob.glob(os.path.join(glob.escape(root), "**", "*.jsonl"), recursive=True)):
        sub = "subagents" in os.path.relpath(path, root).split(os.sep)
        commands, items = {}, []
        for item in diagnose.read_items(path):
            if belongs and not belongs(item):
                continue
            content = item["message"].get("content")
            blocks = content if isinstance(content, list) else []
            for block in blocks:
                if block.get("type") == "tool_use" and block.get("name") in ("Bash", "PowerShell"):
                    commands[block.get("id")] = str((block.get("input") or {}).get("command") or "")
            stamp, uuid = item.get("timestamp"), item.get("uuid")
            if since and isinstance(stamp, str) and stamp[:19] < since:
                continue
            if isinstance(uuid, str):
                if uuid in seen:  # a resumed session copies earlier lines
                    continue
                seen.add(uuid)
            if not sub and not item.get("isSidechain"):
                items.append(item)
            attachment = item.get("attachment")
            if isinstance(attachment, dict) and str(attachment.get("type")).startswith("hook"):
                out = diagnose.hook_output(attachment)[0]
                reason = str(out.get("permissionDecisionReason") or "")
                key = str(attachment.get("toolUseID") or uuid)
                if out.get("permissionDecision") == "deny" and reason.startswith(diagnose.READ_DENY):
                    denied.add(key)
                if (out.get("permissionDecision") == "ask" and reason.startswith("Workbench guard: ")
                        and key not in asked):
                    asked.add(key)
                    label = reason[len("Workbench guard: "):].split(".")[0]
                    asks[label if label in workbench_guard.WHY else "other"] += 1
            for block in blocks:
                if block.get("type") != "tool_result" or block.get("is_error") is not True:
                    continue
                use_id = block.get("tool_use_id")
                text = diagnose.output_replay.text_of(block.get("content"))
                if text.find(diagnose.READ_DENY, 0, 200) >= 0:
                    denied.add(str(use_id))
                elif use_id in commands and not any(mark in text for mark in SKIPPED):
                    name = shape(commands[use_id])
                    if name:
                        failures[name, error_class(text)] += 1
        feedback.update(c["kind"] for c in eval_mine.candidates(items, ""))
    return failures, feedback, asks, len(denied)


def draft(failures, feedback, asks, denies):
    lines = ["# Pitfalls (draft from local session logs: counts only, review before keeping)"]
    repeated = sorted((-n, name, error) for (name, error), n in failures.items() if n >= MIN_REPEAT)
    lines += ["- `%s` failed %d times: %s." % (name, -n, error) for n, name, error in repeated[:MAX_SHAPES]]
    if feedback:
        lines.append("- User feedback: %d corrections, %d interrupts, %d rejected tool calls. Confirm the goal "
                     "before large changes." % (
                         feedback["corrected"], feedback["interrupted"], feedback["rejected tool call"]))
    lines += ["- Guard asked %d times: %s." % (n, reason) for reason, n in asks.most_common(3)]
    if denies:
        lines.append("- Read guard denied %d reads: Grep first, then Read a range." % denies)
    if len(lines) == 1:
        lines.append("- No recurring pattern found.")
    return "\n".join(lines[:MAX_LINES]) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Draft a pitfalls list from local session logs.")
    ap.add_argument("--days", type=int, help="only the last N days")
    ap.add_argument("--root", default=os.path.expanduser("~/.claude/projects"), help="log folder")
    which = ap.add_mutually_exclusive_group()
    which.add_argument("--project", metavar="DIR",
                       help="only log entries whose cwd is DIR or inside it (default: the repository of --out)")
    which.add_argument("--all-projects", action="store_true", help="count every project, even with --out in one")
    ap.add_argument("--out", help="write here instead of stdout, e.g. .claude/pitfalls.md")
    ap.add_argument("--force", action="store_true", help="replace an existing --out file")
    args = ap.parse_args(argv)
    if args.days is not None and not 0 <= args.days <= 36500:
        ap.error("--days must be between 0 and 36500")
    project = args.project
    if project is not None and not os.path.isdir(project):
        ap.error("--project must be a folder")
    if project is None and args.out and not args.all_projects:
        project = project_of(args.out)
    text = draft(*scan(args.root, args.days, project))
    if not args.out:
        sys.stdout.write(text)
        return 0
    try:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w" if args.force else "x", encoding="utf-8") as f:
            f.write(text)
    except FileExistsError:
        print("Not written: the file exists. Pass --force to replace it.", file=sys.stderr)
        return 1
    print("Draft written.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
