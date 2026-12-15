#!/usr/bin/env python3
"""Backup, undo and reset engine for the work modes (/coding, /document, /research, /data).

  status                 mode, current backup, how many older switches remain
  skills                 local skills (on and off) with their descriptions
  push --mode NAME       record a switch before changing anything (backup JSON on stdin or --file)
  apply-moves            move skills and agents as the current backup says
  revert-moves           move them back (undo)
  pop | skip             retire the current backup / set a broken one aside
  reset-plan             what the recorded switches changed, against the baseline, plus orphans and conflicts
  clear-cache            remove the research cache (only when the user asks)
  set-mode TEXT | clear-mode
  cache-get KEY | cache-put KEY   research results, kept for 7 days (items as JSON on stdin or --file)

Files under --claude-dir (default ~/.claude): mode, mode-backup.json, mode-backup.history/, skills-off/,
agents-off/, mode-research-cache.json. Nothing is deleted or overwritten in the backup chain or the item folders.
Agent moves (agents/x.md <-> agents-off/x.md) are recorded as skillMoves entries named x.md.
--dry-run writes nothing. Output is one JSON value; exit 1 = something failed, 2 = bad input.
"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

TTL = 7 * 24 * 3600
# never moved by a mode switch; skills the installer added are protected too
PROTECTED = {"coding", "document", "research", "data", "mode-undo", "mode-reset", "handoff", "find-skills",
             "team", "kit-init", "orchestrate", "safe-ask", "start", "fix", "check", "idea", "hf-models"}
# agents that are never turned off
PROTECTED_AGENTS = {"scout", "web-reader", "reviewer", "chief-orchestrator", "guide"}
FOLDERS = (("skills", "skills-off"), ("agents", "agents-off"))
KEYS = {"plugins": ("id", "enabledBefore"), "connectors": ("name", "enabledBefore"), "skillMoves": ("name", "from", "to")}


class Bad(Exception):
    pass


class Store:
    def __init__(self, root, dry):
        self.root, self.dry = Path(root).expanduser().resolve(), dry
        self.current = self.root / "mode-backup.json"
        self.history = self.root / "mode-backup.history"
        self.undone = self.root / "mode-backup.undone.json"
        self.mode_file = self.root / "mode"
        self.cache = self.root / "mode-research-cache.json"

    # -- files
    def write(self, path, text):
        if self.dry:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(path.name + ".tmp")
        temp.write_bytes(text.encode("utf-8"))
        os.replace(temp, path)

    def move(self, source, target):
        """Rename that never overwrites (os.rename alone would replace an empty folder or a file on POSIX)."""
        if os.path.lexists(target):
            raise Bad("target occupied: %s" % target)
        if not self.dry:
            target.parent.mkdir(parents=True, exist_ok=True)
            os.rename(source, target)

    def numbered(self, prefix=""):
        if not self.history.is_dir():
            return []
        pattern = re.compile(re.escape(prefix) + r"(\d{6})\.json$")
        return sorted(p for p in self.history.iterdir() if pattern.match(p.name))

    def next_slot(self, prefix=""):
        used = self.numbered(prefix)
        last = int(used[-1].name[len(prefix):-5]) if used else 0
        return self.history / ("%s%06d.json" % (prefix, last + 1))

    def mode(self):
        try:
            return self.mode_file.read_text(encoding="utf-8-sig").strip() or None
        except (OSError, UnicodeError):
            return None

    # -- backup chain
    def promote(self):
        """With no current backup, the newest older one becomes current."""
        older = self.numbered()
        if not self.current.exists() and older:
            self.move(older[-1], self.current)

    def read(self, path):
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as error:
            raise Bad("%s: %s" % (path.name, error))
        check(data)
        return data

    def load_current(self):
        path = self.current
        if not path.exists() and self.dry and self.numbered():
            path = self.numbered()[-1]
        if not path.exists():
            raise Bad("no current backup")
        return self.read(path)

    # -- skills and agents
    def protected(self):
        names = set(PROTECTED)
        try:
            files = json.loads((self.root / "playbook-manifest.json").read_text(encoding="utf-8-sig"))["files"]
            names.update(key.split("/")[1] for key in files if key.startswith("skills/"))
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return names

    def is_protected(self, name):
        # Windows and macOS open skills/Coding. as skills/coding
        return name.rstrip(". ").casefold() in {n.casefold() for n in self.protected()}

    def item_path(self, text):
        """A recorded path -> Path directly inside one of the four item folders, else Bad."""
        if not isinstance(text, str) or not text.strip() or "\0" in text:
            raise Bad("empty or invalid path")
        if os.name == "nt":  # records written from Git Bash look like /c/Users/...
            text = re.sub(r"^/([a-zA-Z])/", lambda m: m.group(1).upper() + ":/", text)
        path = Path(os.path.abspath(os.path.expanduser(text)))
        parent = os.path.normcase(os.path.realpath(path.parent))
        for folder in (name for both in FOLDERS for name in both):
            here = self.root / folder
            if parent != os.path.normcase(os.path.realpath(here)):
                continue
            if folder.startswith("agents"):
                if os.path.normcase(os.path.realpath(here)) != os.path.normcase(str(here)):
                    raise Bad("%s is a link; agents are not moved through links" % folder)
                if not path.name.rstrip(". ").casefold().endswith(".md"):
                    raise Bad("not an agent file: %s" % path.name)
            return here / path.name
        raise Bad("not a skill or agent under %s: %s" % (self.root, text))

    def pair(self, entry):
        source, target = self.item_path(entry.get("from")), self.item_path(entry.get("to"))
        if (source.name != target.name or source.parent == target.parent
                or (source.parent.name, target.parent.name) not in FOLDERS + tuple(f[::-1] for f in FOLDERS)):
            raise Bad("a move goes between a folder and its -off folder under the same name")
        return source, target

    def movable(self, source):
        """An agent must be a regular file, never a link."""
        if (source.parent.name.startswith("agents") and os.path.lexists(source)
                and (os.path.islink(source) or not os.path.isfile(source))):
            raise Bad("not a regular agent file: %s" % source.name)

    def keep_on(self, target):
        """Protected items are never turned off. Moving one back is always allowed."""
        if target.parent.name == "skills-off" and self.is_protected(target.name):
            raise Bad("protected skill: %s" % target.name)
        if target.parent.name == "agents-off":
            stem = target.name.rstrip(". ").casefold()
            if stem.endswith(".md"):
                stem = stem[:-3].rstrip(". ")
            if stem in PROTECTED_AGENTS:
                raise Bad("protected agent: %s" % target.name)


def check(data):
    if not isinstance(data, dict) or data.get("version") != 1:
        raise Bad("version is not 1")
    if not isinstance(data.get("modeBefore"), (str, type(None))):
        raise Bad("modeBefore is not text or null")
    for name, keys in KEYS.items():
        items = data.get(name)
        if not isinstance(items, list):
            raise Bad("%s is not an array" % name)
        for item in items:
            if not isinstance(item, dict) or any(key not in item for key in keys):
                raise Bad("a %s entry lacks %s" % (name, "/".join(keys)))


def status(store, args):
    store.promote()
    out = {"mode": store.mode(), "current": None, "problem": None, "older": len(store.numbered()),
           "undone": store.undone.exists()}
    if store.current.exists() or (store.dry and store.numbered()):
        try:
            out["current"] = store.load_current()
        except Bad as error:
            out["problem"] = str(error)
    return out, 0


def skills(store, args):
    found = []
    for folder in ("skills", "skills-off"):
        base = store.root / folder
        for path in sorted(base.iterdir()) if base.is_dir() else []:
            if path.name.startswith(".") or not path.is_dir():
                continue
            try:
                head = (path / "SKILL.md").read_text(encoding="utf-8", errors="ignore")[:4000]
            except OSError:
                head = ""
            match = re.search(r"^description:\s*(.+)$", head, re.M)
            found.append({"name": path.name, "on": folder == "skills", "path": path.as_posix(),
                          "protected": store.is_protected(path.name),
                          "description": (match.group(1) if match else " ".join(head.split()))[:200]})
    return found, 0


def push(store, args):
    data = payload(args)
    if not isinstance(data, dict):
        raise Bad("expected one backup object")
    data.setdefault("version", 1)
    data.setdefault("createdAt", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    data.setdefault("modeBefore", store.mode())
    for name in KEYS:
        data.setdefault(name, [])
    check(data)
    rejected, moves = [], []
    for name in ("plugins", "connectors"):  # entries that change nothing are not recorded
        data[name] = [e for e in data[name] if bool(e.get("enabledBefore")) != bool(e.get("enabledAfter"))]
    for entry in data["skillMoves"]:
        try:
            source, target = store.pair(entry)
            store.keep_on(target)
            if not os.path.lexists(source):
                raise Bad("nothing to move at %s" % source)
            store.movable(source)
            if os.path.lexists(target):
                raise Bad("target occupied: %s" % target)
        except Bad as error:
            rejected.append({"name": entry.get("name"), "reason": str(error)})
            continue
        moves.append({"name": source.name, "from": source.as_posix(), "to": target.as_posix()})
    data["skillMoves"] = moves
    empty = not (data["plugins"] or data["connectors"] or moves)
    before = data["modeBefore"]
    same = (before or "").split("\n")[0] == args.mode if args.mode else before is None
    if empty and same:
        return {"written": False, "rejected": rejected}, 0
    new = store.root / "mode-backup.new.json"
    store.write(new, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    if not store.dry:
        store.read(new)  # an unreadable file must not push the current one down
        slot = store.next_slot() if store.current.exists() else None
        if slot:
            store.move(store.current, slot)
        try:
            store.move(new, store.current)
        except (Bad, OSError):
            if slot:
                store.move(slot, store.current)
            raise
        store.read(store.current)
    return {"written": not store.dry, "backup": data, "rejected": rejected}, 0


def run_moves(store, reverse):
    done, failed, unchanged = [], [], []
    for entry in store.load_current()["skillMoves"]:
        try:
            source, target = store.pair(entry)
            if reverse:
                source, target = target, source
            else:
                store.keep_on(target)
            if not os.path.lexists(source):
                if os.path.lexists(target):
                    unchanged.append(entry["name"])
                    continue
                raise Bad("it is at neither place")
            store.movable(source)
            store.move(source, target)
            done.append(entry["name"])
        except (Bad, OSError) as error:
            failed.append({"name": entry.get("name"), "reason": str(error)})
    return {"moved": done, "unchanged": unchanged, "failed": failed, "dryRun": store.dry}, 1 if failed else 0


def apply_moves(store, args):
    return run_moves(store, False)


def revert_moves(store, args):
    return run_moves(store, True)


def pop(store, args):
    store.promote()
    if not (store.current.exists() or (store.dry and store.numbered())):
        raise Bad("no current backup")
    if store.undone.exists():
        store.move(store.undone, store.next_slot("undone-"))
    if not store.dry:
        store.move(store.current, store.undone)
        store.promote()
    return {"popped": not store.dry, "older": len(store.numbered())}, 0


def skip(store, args):
    store.promote()
    if not (store.current.exists() or (store.dry and store.numbered())):
        raise Bad("no current backup")
    slot = store.next_slot("skipped-")
    store.move(store.current, slot)
    if not store.dry:
        store.promote()
    return {"skipped": slot.name, "dryRun": store.dry}, 0


def reset_plan(store, args):
    """Baseline = the oldest record of an item, last = what the newest switch did to it."""
    paths = store.numbered() + store.numbered("skipped-") + [store.current]
    records, failed = [], []
    for path in paths:
        if not path.exists():
            continue
        try:
            records.append((store.read(path), path.name))
        except Bad as error:
            failed.append(str(error))
    records.sort(key=lambda r: (str(r[0].get("createdAt")), r[1]))
    out = {"modeBefore": store.mode(), "plugins": [], "connectors": [], "skillMoves": [], "failed": failed,
           "records": len(records), "orphans": [], "conflicts": []}
    for name, key in (("plugins", "id"), ("connectors", "name")):
        seen = {}
        for data, filename in records:
            for entry in data[name]:
                if not isinstance(entry[key], str):
                    failed.append("%s: skipped a %s entry whose %s is not text" % (filename, name, key))
                    continue
                seen.setdefault(entry[key], [entry.get("enabledBefore"), None])[1] = entry.get("enabledAfter")
        out[name] = [{key: item, "enabledBefore": True, "enabledAfter": False}
                     for item, (before, last) in sorted(seen.items()) if not before and last]
    moves = {}
    for data, filename in records:
        for entry in data["skillMoves"]:
            if not isinstance(entry["name"], str):
                failed.append("%s: skipped a skillMoves entry whose name is not text" % filename)
                continue
            moves.setdefault(entry["name"], [entry["from"], None])[1] = entry["to"]
    for name, (origin, last) in sorted(moves.items()):
        try:
            source, target = store.pair({"from": last, "to": origin})
            store.movable(source)
        except Bad as error:
            if last != origin and "same name" not in str(error):
                failed.append("%s: %s" % (name, error))
            continue
        if os.path.lexists(source) and not os.path.lexists(target):
            out["skillMoves"].append({"name": name, "from": source.as_posix(), "to": target.as_posix()})
        elif os.path.lexists(source) and os.path.lexists(target):
            out["conflicts"].append({"name": name, "from": source.as_posix(), "to": target.as_posix()})
    for on, off_name in FOLDERS:
        off = store.root / off_name
        for path in sorted(off.iterdir()) if off.is_dir() else []:
            if path.name.startswith(".") or path.name in moves:
                continue
            if on == "skills":
                if not path.is_dir():
                    continue
            elif not path.name.casefold().endswith(".md"):
                continue
            else:
                try:
                    store.item_path(str(path))
                    store.movable(path)
                except Bad as error:
                    failed.append("%s: %s" % (path.name, error))
                    continue
            target = store.root / on / path.name
            item = {"name": path.name, "from": path.as_posix(), "to": target.as_posix()}
            if os.path.lexists(target):
                out["conflicts"].append(item)
                continue
            out["orphans"].append(item)
            if args.include_orphans:
                out["skillMoves"].append(item)
    return out, 0


def set_mode(store, args):
    text = args.value.replace("\\n", "\n").strip()
    if not text:
        raise Bad("empty mode")
    store.write(store.mode_file, text + "\n")
    return {"mode": text, "dryRun": store.dry}, 0


def clear_mode(store, args):
    if not store.dry and store.mode_file.exists():
        store.mode_file.unlink()
    return {"mode": None, "dryRun": store.dry}, 0


def cache_entries(store):
    try:
        data = json.loads(store.cache.read_text(encoding="utf-8-sig"))
        if data["version"] == 1 and isinstance(data["entries"], dict):
            return data["entries"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return {}


def cache_get(store, args):
    entry = cache_entries(store).get(args.value)
    try:
        age = time.time() - float(entry["savedAt"])
        if 0 <= age <= TTL:
            return {"hit": True, "ageDays": int(age // 86400), "items": entry["items"]}, 0
    except (TypeError, KeyError, ValueError):
        pass
    return {"hit": False}, 0


def cache_put(store, args):
    entries = cache_entries(store)
    entries[args.value] = {"savedAt": time.time(), "items": payload(args)}
    store.write(store.cache, json.dumps({"version": 1, "entries": entries}, indent=2, ensure_ascii=False) + "\n")
    return {"saved": not store.dry}, 0


def clear_cache(store, args):
    found = store.cache.is_file()
    if found and not store.dry:
        store.cache.unlink()
    return {"cleared": found and not store.dry, "found": found}, 0


def payload(args):
    try:
        text = Path(args.file).read_text(encoding="utf-8-sig") if args.file else sys.stdin.buffer.read().decode("utf-8-sig")
        return json.loads(text)
    except (OSError, ValueError) as error:
        raise Bad("input is not valid JSON: %s" % error)


COMMANDS = {"status": status, "skills": skills, "push": push, "apply-moves": apply_moves, "revert-moves": revert_moves,
            "pop": pop, "skip": skip, "reset-plan": reset_plan, "set-mode": set_mode, "clear-mode": clear_mode,
            "cache-get": cache_get, "cache-put": cache_put, "clear-cache": clear_cache}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=sorted(COMMANDS))
    ap.add_argument("value", nargs="?", help="mode text or cache key")
    ap.add_argument("--mode", help="push: the mode being switched to (omit for a reset)")
    ap.add_argument("--file", help="read JSON from this file instead of stdin")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--include-orphans", action="store_true", help="reset-plan: also move back unrecorded skills and agents")
    ap.add_argument("--claude-dir", default=os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude")
    args = ap.parse_args(argv)
    if args.command in ("set-mode", "cache-get", "cache-put") and args.value is None:
        ap.error("%s needs a value" % args.command)
    try:
        out, code = COMMANDS[args.command](Store(args.claude_dir, args.dry_run), args)
    except Bad as error:
        out, code = {"error": str(error)}, 2
    except OSError as error:
        out, code = {"error": str(error)}, 1
    except Exception as error:  # the caller always gets JSON
        out, code = {"error": "%s: %s" % (type(error).__name__, error)}, 1
    text = json.dumps(out, indent=2, ensure_ascii=False) + "\n"
    sys.stdout.buffer.write(text.encode("utf-8", "backslashreplace"))  # a lone surrogate stays a JSON escape
    return code


if __name__ == "__main__":
    sys.exit(main())
