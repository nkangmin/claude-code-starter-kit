#!/usr/bin/env python3
"""Render the beginner catalog as cards (terminal) or a self-contained HTML page.

Default is --live (real ON/OFF status of your skills, agents and plugins) when the claude dir exists;
--demo shows every catalog entry, --mode MODE previews what switching to that mode would do.
Read-only: never writes into the claude dir.
"""
import argparse
import os
import sys
import webbrowser
from pathlib import Path

SKILL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "templates", "basic", ".claude", "skills", "mode-undo")
sys.path.insert(0, os.path.normpath(SKILL))
import catalog_render as cr  # noqa: E402
import mode_backup as mb  # noqa: E402


def live_items(claude_dir):
    """Real state: local skills/agents (on/off folders), the active mode, user plugins (via claude CLI if present)."""
    store = mb.Store(claude_dir, True)
    items = []
    try:
        mode = store.mode()
    except Exception:
        mode = ""
    mode = str(mode or "").strip()
    if mode in mb.MODES:
        items.append({"id": mode, "kind": "mode", "name": mode, "status": "on"})
    for it in mb.scan_local(store):
        items.append({"id": it["id"], "kind": it["kind"], "name": it["id"], "description": it["description"],
                      "status": "on" if it["on"] else "off"})
    try:
        state, _why = mb.plugin_state(mb.claude_argv())
    except Exception:
        state = None
    for pid, have in sorted((state or {}).items()):
        items.append({"id": pid, "kind": "plugin", "name": pid, "description": have["description"],
                      "status": "on" if have["enabled"] else "off"})
    return items


def mode_items(claude_dir, mode, lang):
    plan = mb.plan_core(mb.Store(claude_dir, True), mode, lang, os.getcwd(), {})
    items = []
    for key, status in (("auto_enable", "enable"), ("auto_disable", "disable"), ("keep", "keep"), ("manual_only", "manual")):
        for e in plan.get(key) or []:
            items.append({"id": str(e.get("id")), "kind": str(e.get("kind", "")), "name": str(e.get("name") or e.get("id")),
                          "description": str(e.get("description") or ""), "status": status,
                          "note": str(e.get("instruction") or mb.reason_text(str(e.get("reason") or ""), lang))})
    return items


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", choices=("ko", "en"), default="ko")
    ap.add_argument("--html", nargs="?", const="", default=None, metavar="OUT_PATH")
    ap.add_argument("--open", action="store_true")
    ap.add_argument("--claude-dir", default=os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--live", action="store_true", help="real status (default when the claude dir exists)")
    g.add_argument("--demo", action="store_true", help="every catalog entry with sample statuses")
    g.add_argument("--mode", choices=mb.MODES, help="preview the plan for switching to MODE")
    a = ap.parse_args(argv)
    cdir = Path(a.claude_dir).expanduser()
    cat = cr.load_catalog()
    if a.demo:
        items = cr.demo_items(cat)
    elif a.mode:
        items = mode_items(cdir, a.mode, a.lang)
    elif a.live or cdir.is_dir():
        items = live_items(cdir)
    else:
        items = cr.demo_items(cat)
    if a.html is None and not a.open:
        sys.stdout.write(cr.render_cards(items, a.lang, cat))
        return 0
    try:
        out = cr.html_target(a.html, a.lang)
        cr.write_html(out, cr.render_html(items, a.lang, cat))
    except ValueError as error:
        print("error: %s" % error, file=sys.stderr)
        return 2
    print(out)
    if a.open:
        webbrowser.open(Path(out).resolve().as_uri())
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
