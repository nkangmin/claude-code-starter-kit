#!/usr/bin/env python3
"""claude-code-workbench: install the user-wide Claude Code setup. Standard library only.

  (Windows: use "py" instead of "python3")

  python3 install.py                 show what would change (writes nothing)
  python3 install.py --apply         install the safe profile
  python3 install.py --apply --lean  also install the aggressive token savers
  python3 install.py --apply --stop-gate   also add the opt-in Stop hook (docs/en/13)
  python3 install.py --uninstall     remove what this installer added
  python3 install.py --check         report where the installed copy differs from this repo
  python3 install.py --apply --agents  also add the task-sized team (agents) and /orchestrate, /start, ... skills
  python3 install.py --apply --modes   also install /coding /document /research /data /mode-undo /mode-reset
  --lang ko   Korean CLAUDE.md rules      --claude-dir DIR   default ~/.claude

Existing values are never overwritten: only missing keys and list items are added.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path

SOURCE = Path(__file__).resolve().parent / "setup"
BEGIN, END = "<!-- playbook:begin -->", "<!-- playbook:end -->"
MANIFEST = "playbook-manifest.json"
HOOKS = ["playbook_guard.py", "playbook_trim_tests.py",
         "playbook_nudge.py", "playbook_compact.py", "playbook_stop.py", "playbook_read_guard.py", "playbook_context.py",
         "playbook_scope.py", "playbook_session.py", "playbook_math.py", "playbook_fast_check.py"]
# (event, matcher on macOS/Linux, matcher on Windows, file); None = no matcher
EVENTS = [("PreToolUse", "Bash", "Bash|PowerShell", HOOKS[0]),
          ("PreToolUse", "Bash", "Bash", HOOKS[1]),
          ("PostToolUseFailure", "Bash", "Bash", HOOKS[2]),
          ("SessionStart", "compact", "compact", HOOKS[3]),
          ("PreToolUse", "Read|Grep|Glob", "Read|Grep|Glob", HOOKS[5]),
          ("UserPromptSubmit", None, None, HOOKS[6]),
          ("UserPromptSubmit", None, None, HOOKS[7]),
          # adds coach mode; its rules stay silent because CLAUDE.md already has them
          ("SessionStart", "startup|clear|compact", "startup|clear|compact", HOOKS[8]),
          ("PostToolUse", "Edit|Write|MultiEdit", "Edit|Write|MultiEdit", HOOKS[10])]
STOP = ("Stop", None, None, HOOKS[4])
# --agents: task-sized team and skills, copied from templates/basic/.claude (paths relative to ~/.claude)
TEAM_SOURCE = Path(__file__).resolve().parent / "templates" / "basic" / ".claude"
TEAM = (["agents/%s.md" % n for n in ("chief-orchestrator", "scout", "architect", "implementer", "debugger",
                                       "reviewer", "web-reader", "guide")]
        + ["skills/%s/SKILL.md" % n for n in ("orchestrate", "start", "safe-ask", "handoff", "kit-init", "hf-models", "fix", "check", "idea")]
        + ["skills/start/scan.py"])
# --modes: work-mode switches with undo
MODES = (["skills/%s/SKILL.md" % n for n in ("coding", "document", "research", "data", "mode-undo", "mode-reset")]
         + ["skills/mode-undo/mode_backup.py", "skills/mode-undo/SWITCH.md", "skills/coding/code_map.py",
            "skills/document/doc_lint.py", "skills/research/research_ledger.py", "skills/data/data_profile.py"])
RETIRED = ["agents/searcher.md", "skills/team/SKILL.md"]  # replaced by scout and orchestrate


def installed_path(root, key):
    """Manifest file keys: a bare hook name, or a path relative to ~/.claude. Other keys give None."""
    if key in TEAM or key in MODES or key in RETIRED:
        off = root / ("agents-off/" + key[7:])
        if key.startswith("agents/") and not (root / key).exists() and off.exists():
            return off  # a mode switch parked it; check, upgrade and uninstall follow it there
        return root / key
    return root / "hooks" / key if key in HOOKS else None
WINDOWS = os.name == "nt"


def commands(root, stop_gate=False):
    """[(event, matcher, hook handler)] for this operating system."""
    events = EVENTS + [STOP] * stop_gate
    if not WINDOWS:
        default = Path("~/.claude").expanduser().resolve()
        folder = "$HOME/.claude" if root == default else str(root)

        def line(name):
            return 'python3 "%s/hooks/%s"' % (folder, name)

        return [
            (event, matcher, {"type": "command", "command": line(name)}) for event, matcher, _, name in events]
    # Windows: hooks are spawned directly (exec form), so no shell or "python3" name is needed.
    python = Path(sys.executable).as_posix()
    return [(event, matcher, {"type": "command", "command": python, "args": [(root / "hooks" / name).as_posix()]})
            for event, _, matcher, name in events]


def profile(lean):
    """(scalar values, list items) to add."""
    values = {
        ("autoCompactWindow",): 200000,
        ("env", "MAX_MCP_OUTPUT_TOKENS"): "12000",
    }
    lists = {("permissions", "deny"): ["Read(**/.env)", "Read(~/.ssh/**)", "Read(~/.aws/**)"]}
    if lean:
        values.update({
            ("autoCompactWindow",): 150000,
            ("bashOutputMaxChars",): 15000,
            ("env", "CLAUDE_CODE_FILE_READ_MAX_OUTPUT_TOKENS"): "15000",
            ("env", "CLAUDE_CODE_SUBAGENT_MODEL"): "haiku",
            ("outputStyle",): "Concise",
            ("disableBundledSkills",): True,
            ("disableWorkflows",): True,
            ("enableArtifact",): False,
            ("syncClaudeAiSkills",): False,
            ("syncClaudeAiPlugins",): False,
            ("includeGitInstructions",): False,
            ("awaySummaryEnabled",): False,
            ("autoDreamEnabled",): False,
        })
    return values, lists


def parent(settings, path):
    node = settings
    for key in path[:-1]:
        node = node.setdefault(key, {})
        if not isinstance(node, dict):
            raise SystemExit("settings.json: '%s' is not an object; nothing was changed." % key)
    return node


def has_hook(settings, handler):
    return any(h == handler
               for groups in settings.get("hooks", {}).values() if isinstance(groups, list)
               for group in groups if isinstance(group, dict)
               for h in group.get("hooks", []))


def merge(settings, lean, root, record, stop_gate=False):
    hooks = commands(root, stop_gate)
    values, lists = profile(lean)
    changes = []
    for path, value in values.items():
        node, key, name = parent(settings, path), path[-1], ".".join(path)
        if key not in node:
            node[key] = value
            record["values"].append([list(path), value])
            changes.append("add %s = %s" % (name, json.dumps(value)))
        elif node[key] != value:
            changes.append("keep your %s = %s" % (name, json.dumps(node[key])))
    for path, items in lists.items():
        target = parent(settings, path).setdefault(path[-1], [])
        for item in items:
            if item not in target:
                target.append(item)
                record["items"].append([list(path), item])
                changes.append("add %s: %s" % (".".join(path), item))
    for event, matcher, handler in hooks:
        if not has_hook(settings, handler):
            group = {"matcher": matcher, "hooks": [handler]} if matcher else {"hooks": [handler]}
            settings.setdefault("hooks", {}).setdefault(event, []).append(group)
            record["hooks"].append(handler)
            changes.append("add %s hook (%s): %s" % (event, matcher or "all",
                                                    " ".join([handler["command"], *handler.get("args", [])])))
    return changes


def unmerge(settings, record):
    """Remove only what we added and the user has not changed since."""
    for path, value in record["values"]:
        node = parent(settings, path)
        if node.get(path[-1]) == value:
            del node[path[-1]]
    for path, item in record["items"]:
        target = parent(settings, path).get(path[-1], [])
        if item in target:
            target.remove(item)
    # manifests written by the first version stored the command string only
    ours = [{"type": "command", "command": h} if isinstance(h, str) else h for h in record["hooks"]]
    for event, groups in list(settings.get("hooks", {}).items()):
        if not isinstance(groups, list):
            continue
        for group in groups:
            if isinstance(group, dict) and "hooks" in group:
                group["hooks"] = [h for h in group["hooks"] if h not in ours]
        settings["hooks"][event] = [g for g in groups if not isinstance(g, dict) or g.get("hooks")]
        if not settings["hooks"][event]:
            del settings["hooks"][event]
    # drop containers that became empty
    for outer, inner in (("permissions", "deny"), (None, "permissions"), (None, "env"), (None, "hooks")):
        node = settings.get(outer, {}) if outer else settings
        if inner in node and not node[inner]:
            del node[inner]


def load_json(path, default):
    if not path.exists():
        return default
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as error:
        raise SystemExit("%s is not valid JSON (%s); nothing was changed." % (path, error))
    if not isinstance(data, dict):
        raise SystemExit("%s is not a JSON object; nothing was changed." % path)
    return data


def write(path, text):
    path = Path(os.path.realpath(path))  # write through a symlink instead of replacing it
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_bytes(text.encode("utf-8"))  # keep line endings as given
    if path.exists():
        shutil.copymode(path, temp)
    os.replace(temp, path)


def remove(path, empty):
    """Delete a file we created; a symlink is the user's, so it stays with empty content."""
    if path.is_symlink():
        write(path, empty)
    elif path.exists():
        path.unlink()


def without_rules(md, record):
    """CLAUDE.md with our block (and the blank lines we put before it) taken out."""
    for newline in ("\n", "\r\n"):
        block = record["md"].replace("\n", newline)
        if block not in md:
            continue
        chunk = record.get("md_sep", "").replace("\n", newline) + block
        before, after = md.split(chunk if chunk in md else block, 1)
        if "md_sep" not in record:  # manifest from an older version
            rest = (before + after).strip()
            return rest + newline if rest else ""
        if before and after and not before.endswith("\n"):
            before += newline
        return before + after
    return md


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def backup(root):
    base = root / "backups" / ("playbook-" + time.strftime("%Y%m%d-%H%M%S"))
    folder, number = base, 1
    while folder.exists():
        number += 1
        folder = base.with_name("%s-%d" % (base.name, number))
    folder.mkdir(parents=True)
    for name in ("settings.json", "CLAUDE.md", MANIFEST):
        if (root / name).exists():
            shutil.copy2(root / name, folder / name)
    # claude.ai sync folders can be removed by the lean profile
    for name in ("skills/synced", "plugins/synced"):
        if (root / name).is_dir():
            shutil.copytree(root / name, folder / name, symlinks=True)
    return folder


def check(root, settings, record, md):
    """What differs between the installed copy and this repo. Writes nothing."""
    problems = []
    for name in HOOKS:
        target = root / "hooks" / name
        if not target.exists():
            problems.append("hooks/%s is missing" % name)
        elif digest(target) != digest(SOURCE / "hooks" / name):
            problems.append("hooks/%s differs from the repo" % name)
    for key in record["files"]:
        if key in TEAM or key in MODES:
            target = installed_path(root, key)
            if not target.exists():
                problems.append("%s is missing" % key)
            elif digest(target) != digest(TEAM_SOURCE / key):
                problems.append("%s differs from the repo" % key)
    for handler in record["hooks"]:
        if isinstance(handler, dict) and not has_hook(settings, handler):
            problems.append("hook no longer in settings.json: %s" % handler["command"])
    md = md.replace("\r\n", "\n")
    if not record["md"] or record["md"] not in md:
        problems.append("CLAUDE.md rules block is missing or was edited")
    elif not any(record["md"] == "%s\n%s%s\n" % (BEGIN, (SOURCE / ("CLAUDE.%s.md" % lang)).read_text(encoding="utf-8"), END)
                 for lang in ("en", "ko")):
        problems.append("CLAUDE.md rules are older than the repo (--uninstall, then --apply)")
    window = settings.get("autoCompactWindow")
    per_model = settings.get("modelSettings") if isinstance(settings.get("modelSettings"), dict) else {}
    overridden = sorted(m for m, v in per_model.items()
                        if window and isinstance(v, dict) and v.get("autoCompactWindow") not in (None, window))
    if overridden:  # a per-model value wins over the top-level one, so compaction comes much later
        problems.append("modelSettings sets autoCompactWindow for %s, overriding %s; set those to %s or remove them"
                        % (", ".join(overridden), window, window))
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--uninstall", action="store_true")
    mode.add_argument("--check", action="store_true")
    ap.add_argument("--lean", action="store_true")
    ap.add_argument("--stop-gate", action="store_true")
    ap.add_argument("--agents", action="store_true",
                    help="also install the orchestrator team (agents) and the /orchestrate, /start, /safe-ask, /handoff, /fix, /check, /idea skills")
    ap.add_argument("--modes", action="store_true", help="also install the work-mode skills (/coding ... /mode-reset)")
    ap.add_argument("--lang", choices=["en", "ko"], default="en")
    ap.add_argument("--claude-dir", default=os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude")
    args = ap.parse_args(argv)

    root = Path(args.claude_dir).expanduser().resolve()
    settings_path, md_path, manifest_path = root / "settings.json", root / "CLAUDE.md", root / MANIFEST
    settings = load_json(settings_path, {})
    record = load_json(manifest_path, {"values": [], "items": [], "hooks": [], "files": {}, "md": None})
    md = md_path.read_bytes().decode("utf-8") if md_path.exists() else ""

    if args.check:
        problems = check(root, settings, record, md) if manifest_path.exists() else ["not installed"]
        print("Target: %s" % root)
        for problem in problems or ["matches this repo"]:
            print("  - " + problem)
        return 1 if problems else 0

    if args.uninstall:
        if not manifest_path.exists():
            print("Nothing installed by this script in %s." % root)
            return 0
        print("Backup: %s" % backup(root))
        unmerge(settings, record)
        if record.get("new_settings") and not settings:
            remove(settings_path, "{}\n")
        else:
            write(settings_path, json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
        rest = without_rules(md, record) if record["md"] else md
        if rest != md:
            if rest or not record.get("new_md", True):
                write(md_path, rest)
            else:
                remove(md_path, "")
        for name, sha in record["files"].items():
            path = installed_path(root, name)
            if path and path.exists() and digest(path) == sha:
                path.unlink()
                if "/skills/" in "/" + name and not any(path.parent.iterdir()):
                    path.parent.rmdir()
        manifest_path.unlink()
        if any((root / name).exists() and any((root / name).iterdir()) for name in ("skills-off", "agents-off", "mode-backup.history")) \
                or (root / "mode-backup.json").exists():
            print("Mode switches left records (mode-backup*) or turned-off items in skills-off/ or agents-off/. Move them back"
                  " to skills/ or agents/ by hand, or reinstall with --modes and run /mode-reset.")
        print("Removed what the installer added. Values you changed afterwards were left alone.")
        return 0

    if not manifest_path.exists():
        record["new_settings"] = not settings_path.exists()
    changes = merge(settings, args.lean, root, record, args.stop_gate)

    copies = []
    files = [(name, SOURCE / "hooks" / name) for name in HOOKS]
    team = args.agents or any(key in record["files"] for key in TEAM + RETIRED)
    files += [(key, TEAM_SOURCE / key) for key in TEAM if team]
    modes = args.modes or any(key in record["files"] for key in MODES)
    files += [(key, TEAM_SOURCE / key) for key in MODES if modes]
    for name, source in files:
        target = installed_path(root, name)
        if target.exists() and digest(target) != digest(source) and digest(target) != record["files"].get(name):
            raise SystemExit("%s exists and was not installed by this script; nothing was changed." % target)
        if not target.exists() or digest(target) != digest(source):
            copies.append((source, target))
            changes.append("copy %s" % (name if "/" in name else "hooks/" + name))


    retired = [name for name in RETIRED if name in record["files"]]
    changes += ["remove replaced %s" % name for name in retired]

    block = "%s\n%s%s\n" % (BEGIN, (SOURCE / ("CLAUDE.%s.md" % args.lang)).read_text(encoding="utf-8"), END)
    new_md = md
    if BEGIN not in md:
        sep = "" if not md or md.endswith(("\n\n", "\n\r\n")) else "\n" if md.endswith("\n") else "\n\n"
        newline = "\r\n" if "\r\n" in md else "\n"
        new_md = md + (sep + block).replace("\n", newline)
        record["md_sep"], record["new_md"] = sep, not md_path.exists()
        record["md"] = block
        changes.append("append rules to CLAUDE.md (%s)" % args.lang)

    print("Target: %s" % root)
    for change in changes or ["nothing to change"]:
        print("  - " + change)
    if not args.apply:
        print("Dry run: nothing was written. Add --apply to install.")
        return 0
    if all(c.startswith("keep ") for c in changes):
        return 0

    root.mkdir(parents=True, exist_ok=True)
    print("Backup: %s" % backup(root))
    for source, target in copies:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    copied = {target for _, target in copies}
    for name, _ in files:
        target = installed_path(root, name)
        if target in copied or name in record["files"]:  # a matching file that was already there stays the user's
            record["files"][name] = digest(target)
    for name in retired:
        path = installed_path(root, name)
        if path.exists() and digest(path) == record["files"][name]:  # an edited copy stays the user's
            path.unlink()
            if name.startswith("skills/") and not any(path.parent.iterdir()):
                path.parent.rmdir()
        del record["files"][name]
    write(manifest_path, json.dumps(record, indent=2, ensure_ascii=False) + "\n")
    write(settings_path, json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
    if new_md != md:
        write(md_path, new_md)
    print("Installed. Start a new session to use it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
