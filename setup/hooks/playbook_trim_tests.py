#!/usr/bin/env python3
"""PreToolUse(Bash) hook: shorten the output of a plain test, build, lint or type-check command.

The command is piped into this same file (--collect), which writes everything to a private
temp log; a second call (--filter) gets the command's exit code through `$?` under
`pipefail` (works in bash and zsh), prints the short form and exits with that code.
Success: the last 15 lines. Failure: the key error lines plus the last 80. The full output
stays in the log whose path is printed, so nothing is lost (idea from rtk: "nothing
hidden"). Commands with pipes, redirects or chaining are left alone, and so are watch
modes, background runs and the PowerShell tool.

The rewritten command no longer matches allow rules such as Bash(npm test:*). So in the default
and acceptEdits modes the hook answers "allow" itself, but only when the plain command already
matches an allow rule in the user settings (or, in a folder you have trusted, the project or
local settings), matches no deny or ask rule in any of them, and no managed policy is found (see managed()). Claude Code still applies its deny and ask rules to the
rewritten command. Otherwise a person may be asked. `claude -p` cannot be asked: there it
rewrites only when the command is allowed this way or the mode does not ask (NO_PROMPT).
Turn off with PLAYBOOK_DISABLED_HOOKS=trim.
"""
import collections
import json
import os
import re
import secrets
import shutil
import sys
import tempfile

KEEP_ALL, TAIL, FAILURES, WIDTH = 100, 80, 40, 400
OK_KEEP_ALL, OK_TAIL, CONTEXT = 25, 15, 8
RUNNERS = (r"npm test|npm run (?:test|build|lint)|(?:pnpm|yarn)(?: run)? (?:test|build|lint)"
           r"|vitest|jest|pytest|mypy|ruff check|tsc|eslint|golangci-lint run"
           r"|next build|(?:python3?|py) -m (?:pytest|unittest|mypy|ruff check)|go (?:test|build)"
           r"|cargo (?:test|build|check|clippy)|dotnet (?:test|build|publish)|(?i:msbuild)(?:\.exe)?"
           r"|(?:\./)?mvnw?(?: clean| -[\w.=:-]+)* (?:test|package|verify|install)"
           r"|(?:\./)?gradlew?(?: clean| -[\w.=:-]+)* (?:test|build|check)")
PATTERN = re.compile(r"(?:(?:npx|poetry run|uv run) )?(?:%s)(?: [^;&|<>`$#\\\x00-\x1f]*)?" % RUNNERS)
# Watch modes never end; help and listing output is what was asked for, so it is not cut.
SKIP = re.compile(r"--watch|--continuous|\b(?:tsc|vitest)\b.* -w(?: |$)|\bgradlew?\b.* -t(?: |$)"
                  r"| (?:-h|--help|--version|--collect-only|--co|--showConfig|--print-config|--list[\w-]*)(?:[ =]|$)")
NO_PROMPT = {"bypassPermissions", "auto"}  # headless runs rewrite only in these: nobody can answer
ASKING_MODES = {"default", "acceptEdits", "dontAsk"}
# "allow" skips Claude Code's own command checks, so no quotes or glob syntax: zsh `*(e:...:)` runs code.
PLAIN = re.compile(r"[\w ./:=@,+-]+")
MANAGED = ("/Library/Application Support/ClaudeCode/managed-settings.json",
           "/etc/claude-code/managed-settings.json", "C:/Program Files/ClaudeCode/managed-settings.json",
           "/Library/Managed Preferences/com.anthropic.claudecode.plist")
# package.json scripts that stay running, and the options that make them run once.
WATCHING = re.compile(r"--watch(?:All)?\b|\breact-scripts test\b|\bng test\b|\bkarma start\b|\bvitest\b"
                      r"|\b(?:tsc|jest)\b.* -w\b")
ONCE = re.compile(r"--watch(?:All)?[= ]false|--single-run|--run\b|\bvitest run\b|--ci\b")
FAILED = re.compile(
    r"FAIL|\bERROR\b|\b[Ee]rror(?:\[\w+\])?\s?:|error [A-Z]+\d+|Assertion|panicked|^panic:|Traceback"
    r"|^\s*[✕✗×●] |\bFailed\b|^E |\b[1-9]\d* (?:failed|errors?)\b"
    r"|^[\w.]*(?:Error|Exception)\b"                       # last line of a Python traceback
    r"|^[^\s:]+\.\w+(?::\d+:\d+\b|\(\d+,\d+\))"           # file:line:col, file(line,col)
    r"|^\s*--> |^\s+\d+:\d+\s+error\b"                     # rustc/ruff location, eslint
    r"|^(?:[A-Za-z]:)?[^\s:]+\.\w+:\d+: "                     # file:line: (pytest, go vet)
    # the test's own stack frame, which blank lines separate from the message (jest, vitest, .NET, JVM)
    r"|^\s+at (?!.*(?:node_modules|node:)).*:\d+:\d+\)?$|^\s*❯ \S+:\d+:\d+"
    r"|^\s+at .* in .+:line \d+"
    r"|^\s+at (?!org\.(?:junit|gradle)|java\.|jdk\.)\S+\([\w$]+\.(?:java|kt):\d+\)")
CONTINUED = re.compile(r"\s+\S|\d*\s*\||Caused by|[\^~]")  # lines that explain the one above
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def filter_output(source, out, status=None, path=None):
    """Cut a long output to its key lines and tail. status 0 means success, None unknown.

    Returns True if everything was shown, so the caller may delete its log (after closing it).

    path is the log that source was read from; without it the log is written here.
    """
    log = None
    if path is None:
        fd, path = tempfile.mkstemp(prefix="playbook-", suffix=".log")  # mode 0600
        log = os.fdopen(fd, "wb")
    ok = status == 0
    keep_all, keep = (OK_KEEP_ALL, OK_TAIL) if ok else (KEEP_ALL, TAIL)
    tail, failures, seen, total, more, header = collections.deque(), [], set(), 0, 0, None

    def look(line):
        nonlocal more, header
        text = ANSI.sub("", line.decode("utf-8", "replace")).rstrip()
        if FAILED.search(text):
            more, wanted = CONTEXT, [line]
            if header and text[:1].isspace() and text.lstrip()[:1].isdigit():
                wanted.insert(0, header)  # eslint names the file once, above its errors
        elif more and CONTINUED.match(text):
            more, wanted = more - 1, [line]
        else:
            more, wanted = 0, []
            if text and not text[0].isspace():
                header = line
        for item in wanted:
            if item not in seen and len(failures) < FAILURES:
                seen.add(item)
                failures.append(item)

    for raw in source:
        if log:
            log.write(raw)
        total += 1
        tail.append(raw)
        if len(tail) > keep_all:
            line = tail.popleft()
            if not ok:
                look(line)
    if log:
        log.close()
    if total <= keep_all:
        out.write(b"".join(tail))
        if log:
            os.remove(path)
        return True
    kept = list(tail)
    if not ok:
        for line in kept[:-keep]:
            look(line)

    def clip(line):
        return line.rstrip(b"\r\n")[:WIDTH] + b"\n"

    if failures:
        out.write(b"[failure lines from the part cut off]\n" + b"".join(map(clip, failures)) + b"[last lines]\n")
    out.write(b"".join(map(clip, kept[-keep:])))
    out.write(("[%d lines, full output: %s]\n" % (total, path.replace("\\", "/"))).encode("utf-8"))


def log_path(key):
    return os.path.join(tempfile.gettempdir(), "playbook-%s.log" % "".join(c for c in key if c.isalnum()))


def collect(key):
    """First half of the pipe: keep everything. Returns 0 so `$?` is the command's own code."""
    try:
        fd = os.open(log_path(key), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except OSError:
        shutil.copyfileobj(sys.stdin.buffer, sys.stdout.buffer)  # no log: show it all
        return 0
    # Said first and written unbuffered: a killed (timed out) run still leaves the output findable.
    note = "[if this run is cut off, its output so far is in %s]\n" % log_path(key).replace("\\", "/")
    sys.stderr.buffer.write(note.encode("utf-8"))  # stderr: stdout stays the command's output
    sys.stderr.buffer.flush()
    with os.fdopen(fd, "wb", 0) as log:
        for chunk in iter(lambda: sys.stdin.buffer.read1(65536), b""):
            log.write(chunk)
    return 0


def report(status, key):
    """Second half: print the short form of the log and exit with the command's code."""
    path = log_path(key)
    try:
        with open(path, "rb") as source:
            whole = filter_output(source, sys.stdout.buffer, status, path)
        if whole:
            os.remove(path)  # closed first: Windows cannot delete an open file
    except FileNotFoundError:
        pass  # collect already showed the output
    except Exception:
        print("[output filter failed, full output: %s]" % path.replace("\\", "/"))
    return status


def wrap(command):
    paths = (sys.executable, os.path.abspath(__file__))
    me = '"%s" "%s"' % tuple(p.replace("\\", "/") for p in paths)
    key = secrets.token_hex(8)
    return "set -o pipefail; %s 2>&1 | %s --collect %s; %s --status $? %s --filter" % (command, me, key, me, key)


def watches(command, cwd):
    """True if `npm|pnpm|yarn test/build` runs a package.json script that waits for changes."""
    found = re.match(r"(?:npm|pnpm|yarn)(?: run)? (test|build|lint)", command)
    if not found:
        return False
    try:
        with open(os.path.join(cwd or ".", "package.json"), encoding="utf-8") as f:
            script = str(json.load(f)["scripts"][found.group(1)])
    except (OSError, ValueError, KeyError, TypeError):
        return False
    return bool(WATCHING.search(script)) and not ONCE.search(script + " " + command)


def rule_matches(rule, command):
    """One Bash permission rule: exact, `prefix:*`, or `*` as a wildcard."""
    if rule == "Bash":
        return True
    if not (rule.startswith("Bash(") and rule.endswith(")")):
        return False
    body = rule[5:-1]
    if body.endswith(":*"):
        body = body[:-2] + " *"
    tail = ""
    if body.endswith(" *"):
        body, tail = body[:-2], "(?: .*)?"
    return bool(re.fullmatch(re.escape(body).replace(r"\*", ".*") + tail, command))


def trusted(project):
    """True if the trust dialog was accepted here or in a parent. Until then Claude Code ignores a
    project's own allow rules, and so must we: a cloned repository could ship them."""
    home = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~")
    try:
        with open(os.path.join(home, ".claude.json"), encoding="utf-8") as f:
            accepted = {os.path.normcase(os.path.realpath(k)) for k, v in json.load(f)["projects"].items()
                        if v.get("hasTrustDialogAccepted") is True}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False
    folder = os.path.normcase(os.path.realpath(project))
    while folder not in accepted:
        parent = os.path.dirname(folder)
        if parent == folder:
            return False
        folder = parent
    return True


def managed(config):
    """True when an organization policy is present: then the hook never answers "allow" itself.

    Seen: the managed settings files and their managed-settings.d folder, the macOS MDM plist, the
    Windows policy registry values (HKLM and HKCU) and the server-managed cache in the config folder.
    Not seen: a server policy that has not been cached yet, a gateway, or the Windows registry from WSL.
    """
    paths = list(MANAGED) + [os.path.join(config, "remote-settings.json")]
    paths += [os.path.join(os.path.dirname(p), "managed-settings.d") for p in MANAGED if p.endswith(".json")]
    user = os.environ.get("USER")
    if user:  # MDM can also deliver per user
        paths += [os.path.join(os.path.dirname(p), user, os.path.basename(p)) for p in MANAGED if p.endswith(".plist")]
    if any(os.path.exists(p) for p in paths):
        return True
    if sys.platform != "win32":
        return False
    import winreg
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(hive, r"SOFTWARE\Policies\ClaudeCode") as key:
                winreg.QueryValueEx(key, "Settings")
            return True
        except FileNotFoundError:
            continue
        except OSError:
            return True  # a policy key that cannot be read counts as a policy
    return False


def already_allowed(command, project):
    """True only if the user's own settings let the plain command run without asking."""
    config = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    if managed(config):
        return False  # an organization's policy may ignore user rules: do not second-guess it
    files = [os.path.join(config, "settings.json")]
    if project:
        files += [os.path.join(project, ".claude", n) for n in ("settings.json", "settings.local.json")]
    allowed, trust = False, bool(project) and trusted(project)
    for number, path in enumerate(files):
        if not os.path.exists(path):
            continue
        try:
            with open(path, encoding="utf-8-sig") as f:
                rules = json.load(f).get("permissions", {})
            if any(rule_matches(r, command) for k in ("deny", "ask") for r in rules.get(k, [])):
                return False
            if number == 0 or trust:  # files[0] is the user's own settings
                allowed = allowed or any(rule_matches(r, command) for r in rules.get("allow", []))
        except (OSError, ValueError, AttributeError, TypeError):
            return False  # unreadable rules: say nothing
    return allowed


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["--filter"]:
        filter_output(sys.stdin.buffer, sys.stdout.buffer)
        return 0
    if argv[:1] == ["--collect"]:
        return collect(argv[1])
    if argv[:1] == ["--status"]:
        return report(int(argv[1]), argv[2])
    if {"trim", "all"} & set(os.environ.get("PLAYBOOK_DISABLED_HOOKS", "").replace(",", " ").split()):
        return 0
    try:
        data = json.loads(sys.stdin.buffer.read())
        if data.get("tool_name", "Bash") != "Bash":
            return 0  # the rewrite below is bash syntax
        tool_input = data["tool_input"]
        command = tool_input["command"]
        # The rewrite is a compound command, so an allow rule for the plain one no longer matches. A person
        # can answer the prompt; `claude -p` (entrypoint sdk-cli) would deny it, so it is left alone there.
        if (tool_input.get("run_in_background") or not PATTERN.fullmatch(command) or SKIP.search(command)
                or watches(command, data.get("cwd"))):
            return 0
        mode = data.get("permission_mode")
        allowed = mode in ASKING_MODES and bool(PLAIN.fullmatch(command)) and already_allowed(
            command, os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd"))
        if os.environ.get("CLAUDE_CODE_ENTRYPOINT") == "sdk-cli" and mode not in NO_PROMPT and not allowed:
            return 0
        if mode == "dontAsk" and not allowed:
            return 0  # nobody is asked, so the rewritten command would just be refused
        output = {"hookEventName": "PreToolUse", "updatedInput": dict(tool_input, command=wrap(command))}
        if allowed:
            output["permissionDecision"] = "allow"
            output["permissionDecisionReason"] = "Already allowed by your rules; only its output is shortened."
        print(json.dumps({"hookSpecificOutput": output}))
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
