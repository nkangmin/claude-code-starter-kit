#!/usr/bin/env python3
"""Print a short summary of a project for /start. Secret files are never opened and no
project file is changed (git is only asked which files it tracks). `--coach on|off` saves
coach mode in the Claude config folder. `--protect-env [dir]` adds Read(**/.env) to
<dir>/.claude/settings.local.json."""
import json
import os
import re
import shlex
import stat
import subprocess
import sys
import tempfile
from fnmatch import fnmatchcase
from pathlib import Path

MANIFESTS = {"package.json": ("JavaScript/TypeScript", "npm test"), "pyproject.toml": ("Python", "pytest"),
             "requirements.txt": ("Python", "pytest"), "go.mod": ("Go", "go test ./..."),
             "Cargo.toml": ("Rust", "cargo test"), "pom.xml": ("Java (Maven)", "mvn test"),
             "build.gradle": ("Java/Kotlin (Gradle)", "./gradlew test"),
             "build.gradle.kts": ("Java/Kotlin (Gradle)", "./gradlew test")}
GENERATED = {"package.json": ["node_modules/"], "pyproject.toml": ["__pycache__/", ".venv/"],
             "requirements.txt": ["__pycache__/", ".venv/"], "Cargo.toml": ["target/"], "pom.xml": ["target/"],
             "build.gradle": ["build/"], "build.gradle.kts": ["build/"]}
SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", "target", "bin", "obj"}


def config_dir():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude"))


def set_coach(value):
    """Save "on" or "off", private to this user where the system supports it."""
    folder = config_dir() / "workbench-state"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / "coach"
    with os.fdopen(os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        f.write(value + "\n")
    for target, mode in ((folder, 0o700), (path, 0o600)):
        try:
            os.chmod(target, mode)
        except OSError:
            pass


def secret(name):
    low = name.lower()
    if low.endswith((".example", ".sample", ".template")):
        return False
    return low == ".env" or low.startswith(".env.") or low.endswith((".pem", ".key")) or low == "credentials.json"


def text(path):
    try:
        return path.read_text(encoding="utf-8-sig", errors="ignore")
    except OSError:
        return ""


def ignored(root, relative):
    """Whether the .gitignore files cover this path (the common pattern forms; git itself is not run)."""
    parts, hit = Path(relative).parts, False
    for depth in range(len(parts)):
        sub = parts[depth:]
        for line in text(root.joinpath(*parts[:depth], ".gitignore")).splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            pattern = re.sub(r"^(\*\*/)+", "", line.lstrip("!").rstrip("/"))
            names = sub[:-1] if line.endswith("/") else sub
            if "/" in pattern:
                found = any(fnmatchcase("/".join(sub[:i]), pattern.lstrip("/")) for i in range(1, len(names) + 1))
            else:
                found = any(fnmatchcase(n, pattern) for n in names)
            if found:
                hit = not line.startswith("!")
    return hit


def tracked_secrets(root):
    """Secret files git already tracks; .gitignore does nothing for those. [] without git."""
    try:
        # fsmonitor off: a repository's own config must not get to run a program here
        out = subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", str(root), "ls-files", "-z"],
                             capture_output=True, check=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return [p for p in out.decode("utf-8", "replace").split("\0")
            if p and p.isprintable() and secret(p.rsplit("/", 1)[-1])]


def default_mode(root, config):
    for settings in (root / ".claude" / "settings.local.json", root / ".claude" / "settings.json",
                     config / "settings.json"):
        try:
            return str(json.loads(text(settings))["permissions"]["defaultMode"])
        except (ValueError, KeyError, TypeError):
            pass
    return "default"


def scan(root, home=None):
    root = Path(root)
    config = Path(home) / ".claude" if home else config_dir()
    top = sorted(p for p in root.iterdir() if p.name not in SKIP)
    stacks = ["%s (test: %s, from %s)" % (*MANIFESTS[p.name], p.name) for p in top if p.name in MANIFESTS]
    if any(p.suffix in (".csproj", ".sln") for p in top):
        stacks.append(".NET (test: dotnet test)")
    secrets, seen = [], 0
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP]
        seen += len(files)
        secrets += [os.path.relpath(os.path.join(folder, f), root) for f in files if secret(f)]
        if seen > 5000:
            break
    denied = []
    for settings in (root / ".claude" / "settings.json", root / ".claude" / "settings.local.json",
                     config / "settings.json"):
        try:
            rules = json.loads(text(settings))["permissions"]["deny"]
            denied += [r[5:-1].split("/")[-1] for r in rules if r.startswith("Read(") and ".env" in r]
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
    has_claude_md = any((root / p).is_file() for p in ("CLAUDE.md", ".claude/CLAUDE.md"))
    lines = ["stack: " + ("; ".join(stacks) or "not detected"),
             "folders: " + (", ".join(p.name for p in top if p.is_dir() and not p.name.startswith("."))[:200] or "none"),
             "files: " + (", ".join(p.name for p in top if p.is_file() and not secret(p.name))[:300] or "none"),
             "CLAUDE.md: " + ("present" if has_claude_md else "MISSING"),
             "permission mode: " + default_mode(root, config)]
    if secrets:
        lines.append("secret files: " + ", ".join(secrets[:5]))

    def warn(problem, step):
        lines.extend(["WARNING: " + problem, "  next (after one yes): " + step])

    tracked = tracked_secrets(root)
    if tracked:
        warn("git already tracks secret files: " + ", ".join(tracked[:5]),
             "git rm --cached -- %s (the file stays on disk), list it in .gitignore, commit; older commits "
             "still hold it, so replace those keys" % " ".join(shlex.quote(p) for p in tracked[:5]))
    if default_mode(root, config) == "bypassPermissions":
        warn("permission mode bypassPermissions runs commands without asking",
             'set permissions.defaultMode to "acceptEdits" in .claude/settings.local.json')
    env = [s for s in secrets if os.path.basename(s).lower().startswith(".env")]
    exposed = [s for s in env if not any(fnmatchcase(os.path.basename(s), p) for p in denied)]
    if exposed:
        warn("no deny rule stops Claude from reading .env files (%s)" % ", ".join(exposed[:5]),
             'add "Read(**/.env)" and "Read(**/.env.*)" to permissions.deny in .claude/settings.json')
    missing = [os.path.basename(s) for s in secrets if not ignored(root, s)]
    if not env and not ignored(root, ".env"):
        missing.append(".env")
    missing += [e for name in GENERATED for e in GENERATED[name]
                if (root / name).is_file() and not ignored(root, os.path.join(e.rstrip("/"), "x"))]
    missing = list(dict.fromkeys(missing))
    if missing:
        warn(".gitignore does not list: " + ", ".join(missing[:8]),
             "append those lines to .gitignore (nothing is removed; a file git already tracks stays tracked)")
    if not has_claude_md:
        warn("no CLAUDE.md, so Claude has no project notes", "run /kit-init to draft a short one")
    if not any((p / ".git").exists() for p in (root, *root.resolve().parents)):
        warn("not a git repository, so changes are hard to undo",
             "fix .gitignore first, then run git init and make a first commit")
    return "\n".join(lines)


RULE = "Read(**/.env)"


def protect_env(project):
    """Idempotently add RULE to permissions.deny in settings.local.json. Raises ValueError to refuse."""
    folder = Path(project) / ".claude"
    path = folder / "settings.local.json"
    if folder.is_symlink() or path.is_symlink():
        raise ValueError("refusing: .claude or settings.local.json is a symlink")
    data = {}
    raw = None
    if path.exists():
        try:
            raw = path.read_bytes()
            data = json.loads(raw.decode("utf-8-sig"))
        except (OSError, ValueError) as exc:
            raise ValueError("refusing: settings.local.json is unreadable or invalid JSON (%s)" % exc)
        if not isinstance(data, dict):
            raise ValueError("refusing: settings.local.json is not a JSON object")
    perms = data.get("permissions")
    if perms is None:
        perms = data["permissions"] = {}
    if not isinstance(perms, dict):
        raise ValueError("refusing: permissions is not an object")
    deny = perms.get("deny")
    if deny is None:
        deny = perms["deny"] = []
    if not isinstance(deny, list):
        raise ValueError("refusing: permissions.deny is not a list")
    if RULE in deny:
        return {"added": False, "path": str(path)}
    deny.append(RULE)
    folder.mkdir(parents=True, exist_ok=True)
    if folder.is_symlink():
        raise ValueError("refusing: .claude is a symlink")
    fd, tmp = tempfile.mkstemp(dir=str(folder), prefix=".settings.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write("\n")
        if folder.is_symlink() or path.is_symlink():
            raise ValueError("refusing: symlink appeared")
        try:
            now = path.read_bytes() if path.exists() else None
        except OSError:
            now = b"?"
        if now != raw:
            raise ValueError("refusing: settings.local.json changed while editing; run again")
        if raw is not None:
            try:
                os.chmod(tmp, stat.S_IMODE(os.stat(str(path)).st_mode))
            except OSError:
                pass
        os.replace(tmp, str(path))
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return {"added": True, "path": str(path)}


def main(argv):
    out = []
    if argv[:1] == ["--protect-env"]:
        if len(argv) > 2:
            print("usage: scan.py --protect-env [project_dir]", file=sys.stderr)
            return 2
        try:
            result = protect_env(argv[1] if len(argv) > 1 else os.getcwd())
        except (ValueError, OSError) as exc:
            print(str(exc), file=sys.stderr)
            return 1
        print(json.dumps(result))
        return 0
    if argv[:1] == ["--coach"]:
        value = argv[1] if len(argv) > 1 else ""
        if value not in ("on", "off"):
            print("usage: scan.py [folder] | --coach on|off | --protect-env [dir]")
            return 2
        try:
            set_coach(value)
            out.append("coach mode: " + value)
        except OSError:
            out.append("coach mode: could not be saved")
        argv = argv[2:]
        if value == "off":
            argv = None
    if argv is not None:
        out.append(scan(argv[0] if argv else os.getcwd()))
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8", errors="replace"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
