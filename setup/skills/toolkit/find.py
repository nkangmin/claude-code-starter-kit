"""Cached `npx skills find`: the same query within `find_cache_days` (default 7) reuses the last answer.

  python3 find.py "<query>" [--fresh] [--config ~/.claude/toolkit.json] [--cache ~/.claude/toolkit-cache.json]

Prints what `pick.py --official` prints (`package@skill installs`, official results only).
--fresh ignores and replaces the cached answer for this query.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pick  # noqa: E402


def run_find(query):
    r = subprocess.run(["npx", "skills", "find", query], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
    return r.stdout


def official_lines(text, config):
    return [f"{i['package']}@{i['skill']} {i['installs']}" for i in pick.parse(text) if pick.is_official(i, config)]


def find(query, config, cache_path, fresh=False, runner=run_find, now=time.time):
    try:
        cache = json.loads(cache_path.read_text())
    except (OSError, ValueError):
        cache = {}
    key = " ".join(query.lower().split())
    ttl = float(config.get("find_cache_days", 7)) * 86400
    hit = cache.get(key)
    if hit and not fresh and now() - hit["at"] < ttl:
        return hit["lines"]
    lines = official_lines(runner(query), config)
    cache[key] = {"at": now(), "lines": lines}
    cache_path.write_text(json.dumps(cache, ensure_ascii=False))
    return lines


def main(argv):
    args = list(argv)
    fresh = "--fresh" in args
    if fresh:
        args.remove("--fresh")
    paths = {"--config": Path.home() / ".claude" / "toolkit.json", "--cache": Path.home() / ".claude" / "toolkit-cache.json"}
    for flag in paths:
        if flag in args:
            i = args.index(flag)
            paths[flag] = Path(args[i + 1]).expanduser()
            del args[i:i + 2]
    if len(args) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        config = json.loads(paths["--config"].read_text())
    except (OSError, ValueError):
        config = {}
    print("\n".join(find(args[0], config, paths["--cache"], fresh)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
