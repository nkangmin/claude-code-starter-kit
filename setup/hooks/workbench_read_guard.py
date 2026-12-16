#!/usr/bin/env python3
"""PreToolUse(Read|Grep|Glob) hook: stop whole-file reads of large text files, cap Grep content output.

A large file read without offset or limit enters the context in full and is reread
on every later turn. This sends Claude back to search first and read a range. Passing
limit (or offset) reads anything on purpose, so nothing is blocked for good.
Generated files (minified, maps, lock files, dist/build output, node_modules) and logs get
a lower limit. A Grep in content mode without head_limit gets head_limit 100; any explicit
head_limit (0 = unlimited) is respected.

Claude Code already cuts Glob at 100 paths, so only one case is left: a match-all pattern in a
folder holding dependencies or build output, where those 100 paths are mostly noise. It is
refused with a hint; any narrower pattern or path passes.

Smaller text files that barely compress to anything new (highly repetitive) are refused whole too,
and so are opaque blobs: high byte entropy that hardly compresses (random, compressed or encrypted
bytes), or mostly unbroken ASCII runs (one-line base64, hex, minified data). Base64 or hex wrapped
into short lines only meets the size limit.
Reading the same unchanged range twice in one session is refused once; repeating the call passes.
"""
import hashlib
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from workbench_math import SAMPLE, info_density, shannon_entropy  # noqa: E402
from workbench_session import active_mode  # noqa: E402
from workbench_state import state_dir, state_key  # noqa: E402

LIMIT = 20000  # bytes; about 5,000 tokens
NOISY_LIMIT = 8000
HUGE = 1_000_000
DENSE_LIMIT = 12000
DENSITY = 0.25
BLOB_ENTROPY = 5.8  # bits per byte; Korean prose can pass this, so density has to agree
BLOB_DENSITY = 0.85
# Printable ASCII only: Chinese or Japanese prose has long lines without spaces, and must not count.
RUN = re.compile(rb"[!-~]{200,}")
RUN_SHARE = 0.6
RENDERED = (b"\x89PNG", b"\xff\xd8\xff", b"GIF8", b"%PDF", b"BM")  # shown by Read whatever the name
SOURCE = {".py", ".js", ".ts", ".tsx", ".jsx", ".cs", ".go", ".rs", ".java", ".kt", ".c", ".h", ".cpp", ".rb",
          ".php", ".sql", ".md"}  # .sql is data in data mode
TRACKED = 200  # reads remembered per session
REPEAT = ("Workbench read guard: already requested unchanged in this session; reuse that result. "
          "If it failed or is no longer in context, repeat the same Read and it will pass.")
NOISY = re.compile(r"(?:\.(?:log(?:\.\d+)?|jsonl|ndjson|csv|tsv|har|trace|lock|map)|\.(?:min|generated)\.\w+|\.g\.cs|\.designer\.cs|\.pb\.go"
                   r"|_pb2(?:_grpc)?\.py|package-lock\.json|pnpm-lock\.yaml|go\.sum)$", re.I)
DATA = re.compile(r"\.(?:csv|tsv|jsonl|ndjson|sql|har|trace|json)$", re.I)
PROFILED = re.compile(r"\.(?:csv|tsv|jsonl|ndjson|json)$", re.I)
NOISY_DIRS = {"node_modules", "dist", "build", ".next"}
GREP_LINES = 100
CATCH_ALL = re.compile(r"(?:\*\*/)*\*{1,2}(?:/\*)?(?:\.\*)?")  # *, **, **/*, **/*.*
HEAVY = NOISY_DIRS | {".venv", "venv", "target", "__pycache__"}
SKIP = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".pdf", ".ipynb", ".svg"}


def is_noisy(path, cwd=None):
    """A log, or a file a tool wrote. Folder names count only below the project folder."""
    path, cwd = path.replace("\\", "/"), (cwd or "").replace("\\", "/").rstrip("/")
    if cwd and path.startswith(cwd + "/"):
        path = path[len(cwd) + 1:]
    return bool(NOISY.search(path)) or bool(NOISY_DIRS & set(path.split("/")[:-1]))


def repetitive(path, data_mode):
    """True for a text file, not source code, that is mostly the same content over and over."""
    ext = os.path.splitext(path)[1].lower()
    if ext in SOURCE and not (data_mode and ext == ".sql"):
        return False
    try:
        with open(path, "rb") as f:
            sample = f.read(SAMPLE)
    except OSError:
        return False
    return b"\0" not in sample and info_density(sample) < DENSITY


def blob_sample(path, data_mode):
    """The first bytes of a file that is not source code or an image or PDF, else b""."""
    ext = os.path.splitext(path)[1].lower()
    if ext in SOURCE and not (data_mode and ext == ".sql"):
        return b""
    try:
        with open(path, "rb") as f:
            sample = f.read(SAMPLE)
    except OSError:
        return b""
    if sample.startswith(RENDERED) or (sample[:4] == b"RIFF" and sample[8:12] == b"WEBP"):
        return b""
    return sample


def opaque(path, data_mode):
    """True if the bytes look random."""
    sample = blob_sample(path, data_mode)
    return shannon_entropy(sample) > BLOB_ENTROPY and info_density(sample) > BLOB_DENSITY


def unbroken(path, data_mode):
    """True if most of the file is long ASCII runs without a space or newline."""
    sample = blob_sample(path, data_mode)
    return bool(sample) and sum(len(m) for m in RUN.findall(sample)) >= RUN_SHARE * len(sample)


def reason(tool_input, cwd=None):
    """Why this read should be narrowed, or None to let it through."""
    path = tool_input.get("file_path") or ""
    if any(tool_input.get(k) is not None for k in ("offset", "limit", "pages")) or tool_input.get("allow_large"):
        return None
    if os.path.splitext(path)[1].lower() in SKIP:
        return None
    if not os.path.isfile(path):
        return None  # missing, a folder or a device: let Read handle it
    try:
        size = os.path.getsize(path)
    except OSError:
        return None  # missing or unreadable: let Read report it
    data_mode = active_mode() == "data"
    data = data_mode and bool(DATA.search(path))
    noisy = is_noisy(path, cwd) or data
    profile = "Data mode: profile it with data_profile.py (columns, counts, samples) instead of reading it"
    if size > DENSE_LIMIT and opaque(path, data_mode):
        return ("Workbench read guard: %s is %d KB of opaque data (encoded, compressed or encrypted). Grep it for "
                "the text you need, or Read a range with offset and limit. To read it whole on purpose, pass "
                "limit." % (path, size // 1000))
    if size <= (NOISY_LIMIT if noisy else LIMIT):
        if size > DENSE_LIMIT and unbroken(path, data_mode):
            return ("Workbench read guard: %s is %d KB of long unbroken strings (base64, hex or minified data). "
                    "Grep it for the text you need, or Read a range with offset and limit. To read it whole on "
                    "purpose, pass limit." % (path, size // 1000))
        if size <= DENSE_LIMIT or not repetitive(path, data_mode):
            return None
        return ("Workbench read guard: %s is %d KB of highly repetitive text. %s, or Read a range with offset "
                "and limit. To read it whole on purpose, pass limit." % (
                    path, size // 1000,
                    profile if data and PROFILED.search(path) else "Grep it for the text you need first"))
    lines, seen = 0, 0
    with open(path, "rb") as f:
        while seen < 8_000_000:  # enough to describe it; never scan a huge file whole
            chunk = f.read(1 << 20)
            if not chunk:
                break
            lines, seen = lines + chunk.count(b"\n"), seen + len(chunk)
    count = "%d lines" % lines if seen >= size else "over %d lines" % lines
    hint = ("It is a log or generated file: profile or grep first (Grep it for the error or name you need)" if noisy
            else "Grep it for the symbol or text you need (-n gives line numbers)")
    tail = ("It is very large: never read it whole, or let a subagent search it and report back."
            if size > HUGE else "To read it whole on purpose, pass limit.")
    if data and PROFILED.search(path):
        hint = profile
    return "Workbench read guard: %s is %d KB (%s). %s, then Read with offset and limit. %s" % (
        path, size // 1000, count, hint, tail)


def repeat_read(data):
    """True if this exact read of an unchanged file was already let through; it then passes next time."""
    session = state_key(data.get("session_id"))
    tool_input = data["tool_input"]
    path = tool_input.get("file_path")
    if not session or not path:
        return False
    path = os.path.normcase(os.path.realpath(os.path.join(data.get("cwd") or ".", path)))
    if not os.path.isfile(path):
        return False
    info = os.stat(path)
    key = hashlib.sha256(json.dumps([data.get("agent_id"), data.get("transcript_path"), path] + [
        tool_input.get(k) for k in ("offset", "limit", "pages")]).encode("utf-8")).hexdigest()
    stamp = "%d:%d" % (info.st_mtime_ns, info.st_size)
    folder = state_dir()
    state = os.path.join(folder, "reads-%s.json" % session)
    try:
        with open(state, encoding="utf-8") as f:
            seen = json.load(f)
        assert isinstance(seen, dict)
    except (OSError, ValueError, AssertionError):
        seen = {}
    repeat = seen.pop(key, None) == stamp  # dropped on a repeat, so the next call passes and re-arms
    if not repeat:
        seen[key] = stamp
    for old in list(seen)[:-TRACKED]:
        del seen[old]
    os.makedirs(folder, mode=0o700, exist_ok=True)
    handle, temp = tempfile.mkstemp(dir=folder, prefix="reads-", suffix=".tmp")  # created 0600
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as f:
            json.dump(seen, f)
        os.replace(temp, state)  # a failure here raises: never deny what could not be remembered
    finally:
        if os.path.exists(temp):
            os.remove(temp)
    return repeat


def capped_grep(tool_input):
    """The Grep input with a line cap, or None to leave it alone."""
    if tool_input.get("output_mode") != "content" or tool_input.get("head_limit") is not None:
        return None
    return dict(tool_input, head_limit=GREP_LINES)


def broad_glob(tool_input, cwd=None):
    """Why this Glob should be narrowed, or None to let it through."""
    if not CATCH_ALL.fullmatch(tool_input.get("pattern") or ""):
        return None
    root = os.path.join(cwd or ".", tool_input.get("path") or "")
    heavy = sorted(d for d in HEAVY if os.path.isdir(os.path.join(root, d)))
    if not heavy:
        return None
    return ("Workbench read guard: this pattern also lists %s, and Glob shows only 100 paths. "
            "Use a narrower pattern or path, such as src/**/* or **/*.py." % ", ".join(heavy))


def main():
    if {"read", "all"} & set(os.environ.get("WORKBENCH_DISABLED_HOOKS", "").replace(",", " ").split()):
        return 0
    try:
        data = json.loads(sys.stdin.buffer.read())
        tool_input = data["tool_input"]
        grep = data.get("tool_name") == "Grep"
        check = broad_glob if data.get("tool_name") == "Glob" else reason
        why = None if grep else check(tool_input, data.get("cwd"))
        capped = capped_grep(tool_input) if grep else None
    except Exception:
        return 0
    if data.get("tool_name") == "Read" and not why:
        try:
            why = REPEAT if repeat_read(data) else None
        except Exception:
            why = None
    if capped:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": capped}}))
    if why:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": why}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
