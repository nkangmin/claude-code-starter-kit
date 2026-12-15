#!/usr/bin/env python3
"""PreToolUse(Edit|Write|MultiEdit|NotebookEdit) hook: big or risky work goes through the orchestrator first.

Two triggers, denied with a short directive that names the three ways out, and kept denied until one holds:
  A  a file whose path has a high-risk word (auth, payment, migration, deploy, ...) is edited
  B  the 3rd distinct code file of one turn (playbook_router.py resets the count on every prompt)
Ways out: a PLAN.md exists (project folder or git root); the user approved (state); the transcript shows a
chief-orchestrator/architect subagent call at a byte offset after the last deny (or after the router's
arm_offset for a new L3 prompt); or the edit is by a subagent (agent_id) in a session where one ran.
PLAN.md, PROGRESS.md, SESSION_NOTES.md and test files are exempt. Any error allows the edit. Turn off with PLAYBOOK_DISABLED_HOOKS=orchestrate.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

TAIL = 400000  # bytes of the transcript that are read
RISK = frozenset((
    "auth authn authz authentication authorization login logout oauth oauth2 jwt session sessions payment payments "
    "billing checkout wallet trade trades trading order orders broker migration migrations schema deploy deployment "
    "terraform k8s kubernetes helm security secret secrets credential credentials").split())
WEAK = frozenset("order orders session sessions schema login logout".split())  # only a whole dir name / code file stem
RISK_FILES = ("limits.py", "playbook_guard.py")
EXEMPT_NAMES = {"plan.md", "progress.md", "session_notes.md"}
CODE = frozenset(
    "py js jsx ts tsx mjs cjs go rs java kt cs rb php c h cpp hpp swift sh ps1 sql vue svelte html css scss lua dart "
    "ipynb".split())
DOCS = frozenset("md txt rst png jpg jpeg gif svg webp ico pdf csv".split())
TEST = re.compile(r"(?:^|/)(?:tests?|__tests__|spec)/|(?:^|/)test_[^/]*$|_test\.[^/]*$|\.(?:test|spec)\.[^/]*$", re.I)
AGENT = re.compile(r'"subagent_type"\s*:\s*"(?:[\w-]*:)?(?:chief-orchestrator|architect)"')
AGENT_B = re.compile(AGENT.pattern.encode("ascii"))
DISPATCH_B = re.compile(rb'"subagent_type"\s*:\s*"')
WORDS = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")

DIRECTIVE = ("Playbook orchestrate guard: %s Stop editing directly. Invoke the chief-orchestrator workflow now "
             "(/orchestrate): size the task L2 or L3, dispatch scout and architect first, show the plan to the user "
             "in plain language, and wait for their OK before any edit. Once the user agrees (or a PLAN.md exists) "
             "this guard stays quiet.")
WHY = {"A": "this file touches a high-risk area (%s).",
       "B": "this is the 3rd code file edited in one turn, so the change is bigger than a single fix."}


def state_path(data):
    from playbook_state import state_dir, state_key
    key = state_key(data.get("session_id"))
    return os.path.join(state_dir(), "orch-%s.json" % key) if key else None


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            state = json.load(f)
        if isinstance(state, dict):
            return state
    except (OSError, ValueError):
        pass
    return {}


def tokens(rel):
    out = set()
    for part in rel.split("/"):
        out.update(w.lower() for w in WORDS.findall(part))
    return out


def risky(rel):
    low = rel.lower()
    if any(low == name or low.endswith("/" + name) for name in RISK_FILES):
        return True
    if tokens(rel) & (RISK - WEAK):
        return True
    parts = low.split("/")
    if any(p in WEAK for p in parts[:-1]):
        return True
    stem, _, ext = parts[-1].rpartition(".")
    return bool(stem) and stem in WEAK and ext in CODE


def has_plan(root, cwd):
    folders = {root, cwd}
    home = os.path.normcase(os.path.realpath(os.path.expanduser("~")))
    folder = os.path.realpath(cwd)
    while True:  # up to the git root, never the home folder or a drive root
        if os.path.normcase(folder) == home or os.path.dirname(folder) == folder:
            break
        folders.add(folder)
        if os.path.lexists(os.path.join(folder, ".git")):
            break
        folder = os.path.dirname(folder)
    folders = [f for f in folders if f and os.path.normcase(os.path.realpath(f)) != home
               and os.path.dirname(os.path.realpath(f)) != os.path.realpath(f)]
    return any(os.path.isfile(os.path.join(f, "PLAN.md")) for f in folders)


def transcript_size(path):
    try:
        return os.path.getsize(path) if path else 0
    except OSError:
        return 0


def orchestrated(path, after=-1, pattern=AGENT_B):
    """An orchestrator/architect call (or, with pattern, another call) in the transcript tail at a byte offset > after."""
    if not path:
        return False
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            start = max(0, f.tell() - TAIL)
            f.seek(start)
            last = None
            for last in pattern.finditer(f.read()):
                pass
            return last is not None and start + last.start() > after
    except OSError:
        return False


def parent_transcript(path):
    """<proj>/<sid>/subagents/agent-x.jsonl -> <proj>/<sid>.jsonl when it exists, else None."""
    if not isinstance(path, str) or not path:
        return None
    folder = os.path.dirname(os.path.abspath(path))
    if os.path.basename(folder) != "subagents":
        return None
    session = os.path.dirname(folder)
    parent = session + ".jsonl"
    return parent if os.path.isfile(parent) else None


def check(data):
    """The deny directive, or None to allow."""
    tool_input = data.get("tool_input") or {}
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not isinstance(path, str) or not path:
        return None
    cwd = data.get("cwd") or os.getcwd()
    root = os.environ.get("CLAUDE_PROJECT_DIR") or cwd
    full = os.path.realpath(os.path.join(cwd, path))
    try:
        rel = os.path.relpath(full, os.path.realpath(root)).replace("\\", "/")
    except ValueError:
        rel = ""
    if not rel or rel == ".." or rel.startswith("../"):
        rel = os.path.basename(full)  # outside the project: only the file name tells
    name = os.path.basename(full)
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if name.lower() in EXEMPT_NAMES or TEST.search(rel) or ext in DOCS:
        return None
    from playbook_state import locked, write_json_atomic
    sp = state_path(data)
    if not sp:
        return None
    with locked(sp):
        state = load(sp)
        if state.get("approved"):
            return None
        denied = state.get("denied") if isinstance(state.get("denied"), list) else []
        files = state.get("turn_files") if isinstance(state.get("turn_files"), list) else []
        key = os.path.normcase(full)
        if ext in CODE and key not in files:
            files.append(key)
        tp = data.get("transcript_path")
        marks = [state[k] for k in ("denied_offset", "arm_offset") if isinstance(state.get(k), int)]
        mark = max(marks, default=-1)
        big = len(files) >= 3 and ext in CODE
        if big and data.get("agent_id") and orchestrated(parent_transcript(tp), state.get("arm_offset", -1)
                                                         if isinstance(state.get("arm_offset"), int) else -1, DISPATCH_B):
            big = False  # an implementer the orchestrator dispatched cannot ask the user
        hits = (["A"] if risky(rel) else []) + (["B"] if big else [])
        kind = hits[0] if hits else None
        state["turn_files"] = files
        if kind:
            ran = orchestrated(tp, mark)
            if not ran and data.get("agent_id"):
                ran = orchestrated(parent_transcript(tp), mark)  # a subagent has its own transcript
            if has_plan(root, cwd) or ran:
                state["approved"] = True
                kind = None
            else:
                state.update(denied=denied + ([kind] if kind not in denied else []), pending=True)
                if not data.get("agent_id"):
                    state["denied_offset"] = transcript_size(tp)
                elif parent_transcript(tp):  # a subagent transcript's size is not a main-transcript offset
                    state["denied_offset"] = transcript_size(parent_transcript(tp))
        write_json_atomic(sp, state)  # if it cannot be kept, the computed decision still stands
    return DIRECTIVE % (WHY[kind] % rel if kind == "A" else WHY[kind]) if kind else None


def main():
    if {"orchestrate", "all"} & set(os.environ.get("PLAYBOOK_DISABLED_HOOKS", "").replace(",", " ").split()):
        return 0
    try:
        data = json.loads(sys.stdin.buffer.read())
        why = check(data) if isinstance(data, dict) else None
    except Exception:
        return 0  # fail open
    if why:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": why}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
