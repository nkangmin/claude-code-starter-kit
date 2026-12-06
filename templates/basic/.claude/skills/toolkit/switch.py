"""Switch local skills to one task kind (for example "coding" or "docs").

  python3 switch.py <kind> [--apply] [--lang "Python/FastAPI" ...] [--config ~/.claude/toolkit.json] [--home ~/.claude]

Reads `kinds` from toolkit.json: {"<kind>": {"skills": [...], "plugins": [...],
"connectors": [...], "account_skills": [...]}}. Skills of this kind go on (moved from
skills-off/ to skills/); skills listed only under other kinds, or listed in `installed` but not picked for this
kind, go off (moved to skills-off/).
The kind "base" resets: everything of every kind goes off.
Plugins go on or off the same way with `claude plugin enable|disable`. Items in `keep` never
go off. Without --apply it only prints the plan. Prints one JSON object: skills_on,
skills_off, missing (listed but not installed), plugins_on, plugins_off, plugin_errors,
connectors_on, connectors_off, account_skills_on, account_skills_off. Connectors and account
skills are switched by the caller (app tools or the user), not here. With --apply it also writes
`enabledPlugins["<name>@synced"]` in settings.json (app_plugins off=false, on=true; claude.ai plugins
load or not from the next session) and `~/.claude/mode` (line 1 the kind, line 2 the --lang values joined by ", ") for the status line.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path


def plan(config, kind, installed_on, installed_off):
    kinds = config.get("kinds", {})
    if kind not in kinds and kind != "base":
        raise KeyError(f"unknown kind {kind!r}; known: {sorted(kinds)} or 'base'")
    keep = set(config.get("keep", []))
    # "base" is the reset: no kind of its own, so every kind's items go off.
    mine = kinds.get(kind, {})
    others = [v for k, v in kinds.items() if k != kind]

    def other(field):
        names = set()
        for v in others:
            names.update(v.get(field, []))
        return names - set(mine.get(field, [])) - keep

    want = set(mine.get("skills", []))
    return {
        "kind": kind,
        "skills_on": sorted(want & set(installed_off)),
        # Off: skills of other kinds, plus any skill /toolkit installed (`installed`) that this
        # kind did not pick this time, so stale picks from earlier runs go off too.
        "skills_off": sorted((other("skills") | (set(config.get("installed", [])) - want - keep))
                             & set(installed_on)),
        "missing": sorted(want - set(installed_on) - set(installed_off)),
        "plugins_on": sorted(mine.get("plugins", [])),
        "plugins_off": sorted(other("plugins")),
        "connectors_on": sorted(mine.get("connectors", [])),
        "connectors_off": sorted(other("connectors")),
        "account_skills_on": sorted(mine.get("account_skills", [])),
        "account_skills_off": sorted(other("account_skills")),
        # App (claude.ai) plugins cannot be switched from here; the caller shows them as a checklist.
        "app_plugins_on": sorted(mine.get("app_plugins", {}).get("on", [])),
        "app_plugins_off": sorted(mine.get("app_plugins", {}).get("off", [])),
    }


def listdir(path):
    return [p.name for p in path.iterdir() if p.is_dir()] if path.is_dir() else []


def claude_plugin(action, name):
    try:
        r = subprocess.run(["claude", "plugin", action, name], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return str(e)
    out = (r.stdout + r.stderr).strip()
    # Already in the wanted state is not an error.
    return None if r.returncode == 0 or "already" in out.lower() else out


def set_synced(path, on, off):
    """Write `<name>@synced` true/false into enabledPlugins; claude.ai plugins load or not from the next session."""
    try:
        settings = json.loads(path.read_text())
    except (OSError, ValueError):
        settings = {}
    enabled = settings.setdefault("enabledPlugins", {})
    for names, value in ((off, False), (on, True)):
        for name in names:
            enabled[f"{name}@synced"] = value
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(path)


def apply(result, home, plugin=None):
    plugin = plugin or claude_plugin
    on, off = home / "skills", home / "skills-off"
    off.mkdir(exist_ok=True)
    for name in result["skills_on"]:
        if not (on / name).exists():
            shutil.move(str(off / name), str(on / name))
    for name in result["skills_off"]:
        if not (off / name).exists():
            shutil.move(str(on / name), str(off / name))
    errors = {}
    for action, key in (("enable", "plugins_on"), ("disable", "plugins_off")):
        for name in result[key]:
            err = plugin(action, name)
            if err:
                errors[name] = err
    result["plugin_errors"] = errors
    set_synced(home / "settings.json", result["app_plugins_on"], result["app_plugins_off"])
    (home / "mode").write_text("\n".join([result["kind"]] + ([result["detail"]] if result.get("detail") else [])) + "\n")


def main(argv):
    args = list(argv)
    do_apply = "--apply" in args
    if do_apply:
        args.remove("--apply")
    home = Path.home() / ".claude"
    config_path = None
    langs = []
    while "--lang" in args:
        i = args.index("--lang")
        langs.append(args[i + 1])
        del args[i:i + 2]
    for flag in ("--config", "--home"):
        if flag in args:
            i = args.index(flag)
            value = Path(args[i + 1]).expanduser()
            del args[i:i + 2]
            if flag == "--config":
                config_path = value
            else:
                home = value
    if len(args) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    config_file = config_path or home / "toolkit.json"
    if not config_file.exists():
        print("%s is missing; run /toolkit first (or install.py --agents)." % config_file, file=sys.stderr)
        return 2
    config = json.loads(config_file.read_text())
    try:
        result = plan(config, args[0], listdir(home / "skills"), listdir(home / "skills-off"))
    except KeyError as e:
        print(e.args[0], file=sys.stderr)
        return 2
    result["detail"] = ", ".join(langs)
    if do_apply:
        apply(result, home)
    result["applied"] = do_apply
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
