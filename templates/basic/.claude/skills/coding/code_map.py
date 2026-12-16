#!/usr/bin/env python3
"""Read-only symbol map: prints `file:start-end kind signature` so only the needed lines get read."""
import argparse
import ast
import os
import re
import subprocess
import sys
import warnings

SKIP_DIRS = {".git", "node_modules", "dist", "build", "venv", ".venv", "__pycache__", "target"}
EXTS = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cs", ".go", ".rs", ".java"}
MAX_FILES, MAX_BYTES, SIG_CAP = 400, 1_000_000, 100

STRINGS = r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\''
C_NOISE = r"//[^\n]*|/\*.*?(?:\*/|\Z)|"
NOISE = {
    ".py": r'#[^\n]*|""".*?(?:"""|\Z)|\'\'\'.*?(?:\'\'\'|\Z)|' + STRINGS,
    ".rs": C_NOISE + r'r(#*)".*?"\1|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\\n])\'',
    ".cs": C_NOISE + r'""".*?"""|\$?@\$?"(?:""|[^"])*"|' + STRINGS,
    ".java": C_NOISE + r'""".*?"""|' + STRINGS,
    ".go": C_NOISE + r"`[^`]*`|" + STRINGS,
    ".js": C_NOISE + r"`(?:\\.|[^`\\])*`|" + STRINGS,
}

NAME = r"[A-Za-z_$][\w$]*"
JS_PRE = r"(?:export\s+)?(?:default\s+)?(?:declare\s+)?"
MODS = (r"(?:public|private|protected|internal|static|final|sealed|abstract|partial|readonly|virtual|override"
        r"|async|synchronized|native|default|unsafe|extern|new|ref)")
TYPES = ("class", r"(?:%s\s+)*(?:class|interface|struct|enum|record|@interface)\s+\w+" % MODS)
MEMBER = ("method", r"(?!(?:return|new|await|else|throw|yield)\b)(?:(?:%s\s+)+(?:[\w<>\[\],.?]+\s+)*?|"
          r"[\w<>\[\],.?]+\s+)(?!(?:if|for|while|switch|catch)\b)\w+\s*(?:<[^()]*>)?\(" % MODS)
RULES = {
    ".js": [("function", JS_PRE + r"(?:async\s+)?function\b"),
            ("class", JS_PRE + r"(?:abstract\s+)?class\s+" + NAME),
            ("type", JS_PRE + r"(?:const\s+)?(?:interface|enum|namespace|type(?=\s+\w+\s*[<=]))\s+" + NAME),
            ("function", r"(?:export\s+)?(?:const|let|var)\s+(%s)\s*(?::[^=]+)?=\s*"
                         r"(?=(?:async\b\s*)?(?:\(|<|function\b|%s\s*=>))" % (NAME, NAME)),
            ("method", r"(?:(?:public|private|protected|static|async|readonly|override|get|set)\s+)*\*?\s*#?"
                       r"(?!(?:if|for|while|switch|catch|function|return)\b)%s\s*(?:<[^()]*>)?\(" % NAME)],
    ".cs": [TYPES, MEMBER],
    ".java": [TYPES, MEMBER],
    ".go": [("function", r"func\b"), ("type", r"type\s+\w+")],
    ".rs": [("function", r"(?:pub(?:\([^)]*\))?\s+)?(?:(?:async|unsafe|const|extern(?:\s+\S+)?)\s+)*fn\s+\w+"),
            ("type", r"(?:pub(?:\([^)]*\))?\s+)?(?:struct|enum|trait|mod|union)\s+\w+"), ("type", r"impl\b")],
    ".py": [("function", r"(?:async\s+)?def\s+\w+"), ("class", r"class\s+\w+")],
}


def cap(text, size=SIG_CAP):
    text = " ".join(text.split())
    return text if len(text) <= size else text[:size - 3] + "..."


def redact(node):
    unparse = getattr(ast, "unparse", None)
    return re.sub(STRINGS, "...", unparse(node)) if node is not None and unparse else "..."


def signature(node):
    if isinstance(node, ast.ClassDef):
        return node.name + ("(%s)" % ", ".join(map(redact, node.bases)) if node.bases else "")
    a = node.args
    positional = getattr(a, "posonlyargs", []) + a.args
    first_default = len(positional) - len(a.defaults)

    def one(arg, default=False, star=""):
        note = ": " + redact(arg.annotation) if arg.annotation else ""
        return star + arg.arg + note + ("=..." if default else "")

    parts = [one(x, i >= first_default) for i, x in enumerate(positional)]
    if a.vararg or a.kwonlyargs:
        parts.append(one(a.vararg, star="*") if a.vararg else "*")
    parts += [one(x, d is not None) for x, d in zip(a.kwonlyargs, a.kw_defaults)]
    if a.kwarg:
        parts.append(one(a.kwarg, star="**"))
    returns = " -> " + redact(node.returns) if node.returns else ""
    return "%s(%s)%s" % (node.name, ", ".join(parts), returns)


def outline_python(source):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        tree = ast.parse(source)
    found, imports = [], []

    def visit(node, owner=""):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.Import, ast.ImportFrom)):
                names = ([a.name for a in child.names] if isinstance(child, ast.Import)
                         else ["." * child.level + (child.module or "")])
                imports.append((child.lineno, child.end_lineno, names))
            elif isinstance(child, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                start = min([child.lineno] + [d.lineno for d in child.decorator_list])
                is_class = isinstance(child, ast.ClassDef)
                kind = "class" if is_class else "method" if owner else "function"
                found.append((start, child.end_lineno, kind, cap(owner + signature(child))))
                if is_class:
                    visit(child, owner + child.name + ".")
            elif not isinstance(child, ast.expr):
                visit(child, owner)

    visit(tree)
    if imports:
        names = dict.fromkeys(n for item in imports for n in item[2])
        found.append((min(i[0] for i in imports), max(i[1] for i in imports), "imports", cap(", ".join(names))))
    return sorted(found)


def strip_defaults(text):
    out, depth, skip = [], 0, None
    for i, char in enumerate(text):
        arrow = char == ">" and text[i - 1:i] in ("=", "-")
        if char in "([{<":
            depth += 1
        elif char in ")]}>" and not arrow:
            depth -= 1
        if skip is not None and (depth < skip or (depth == skip and char == ",")):
            skip = None
        if skip is None:
            out.append(char)
            if char == "=" and text[i + 1:i + 2] not in ("=", ">") and text[i - 1:i] not in ("=", "!", "<", ">"):
                out.append("...")
                skip = depth
    return "".join(out)


def header_end(text, pos, python):
    """Index of the character that closes the declaration starting at pos."""
    depth = 0
    for i in range(pos, min(len(text), pos + 2000)):
        char = text[i]
        if char in "([":
            depth += 1
        elif char in ")]":
            depth -= 1
        elif depth <= 0 and (char == ":" if python else char in "{;"):
            return i
        elif depth <= 0 and char == "\n" and not python:
            if not re.compile(r"\s*(?:\{|:|where\b|extends\b|implements\b|throws\b)").match(text, i):
                return i
    return min(len(text), pos + 2000) - 1


def outline_regex(source, ext):
    family = ".js" if ext in (".ts", ".tsx", ".jsx", ".mjs") else ext
    text = source.decode("utf-8", "replace").replace("\r\n", "\n")
    clean = re.sub(NOISE[family], lambda m: "..." + "\n" * m.group().count("\n"), text, flags=re.S)
    closing, stack, depths, depth_of = {}, [], [], 0
    for i, char in enumerate(clean):
        depths.append(depth_of)
        if char == "{":
            stack.append(i)
            depth_of += 1
        elif char == "}" and stack:
            closing[stack.pop()] = i
            depth_of -= 1
    lines, python = clean.split("\n"), family == ".py"
    found, classes, pos = [], [], 0
    for number, line in enumerate(lines, 1):
        offset, pos = pos, pos + len(line) + 1
        lead = re.match(r"\s*(?:(?:@(?!interface)[\w.]+(?:\([^)]*\))?|\[[^\]]*\])\s*)*", line).end()
        for kind, pattern in RULES[family]:
            match = re.compile(pattern).match(line, lead)
            if not match:
                continue
            start = offset + lead
            arrow = family == ".js" and bool(match.groups())
            stop = header_end(clean, offset + match.end() if arrow else start, python)
            head = clean[offset + match.end() if arrow else start:stop]
            if arrow and "=>" not in head and not head.startswith(("function", "async function")):
                continue
            if kind == "method" and not python:
                inside = any(a < start < b and depths[start] == depths[a] + 1 for a, b in classes)
                if not inside or (family == ".js" and clean[stop:stop + 1] != "{"):
                    continue
            if python:
                indent, end = len(line) - len(line.lstrip()), number
                for later in range(clean.count("\n", 0, stop) + 1, len(lines)):
                    body = lines[later]
                    if body.strip():
                        if len(body) - len(body.lstrip()) <= indent:
                            break
                        end = later + 1
            else:
                brace = stop
                if clean[stop:stop + 1] != "{":
                    brace = stop + len(clean[stop:]) - len(clean[stop:].lstrip())
                if arrow and clean[brace:brace + 1] != "{":
                    brace = clean.find("{", offset + match.end(), stop + 1)
                opened = brace >= 0 and clean[brace:brace + 1] == "{"
                last = closing.get(brace, len(clean) - 1) if opened else stop
                end = clean.count("\n", 0, last) + 1
                if opened and kind == "class":
                    classes.append((brace, last))
            if arrow:
                head = match.group(1) + " " + head
            head = re.split(r"[\"'`]" if family != ".rs" else r"[\"`]", strip_defaults(head))[0]
            if match.re.pattern.find("type(?=") >= 0 and re.match(JS_PRE + r"type\b", head):
                head = head.split("=")[0]
            found.append((number, end, kind, cap(head.rstrip(" =>:"))))
            break
    return found


def outline(path):
    """Return (symbols, approximate)."""
    with open(path, "rb") as handle:
        source = handle.read(MAX_BYTES)
    ext = os.path.splitext(path)[1].lower()
    if ext == ".py":
        try:
            return outline_python(source), False
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            pass
    return outline_regex(source, ext), True


def inside(path, root):
    try:
        real, base = os.path.realpath(path), os.path.realpath(root)
        return os.path.commonpath([real, base]) == os.path.commonpath([base])
    except ValueError:
        return False


def usable(path, root):
    names = [os.path.basename(p).lower() for p in (path, os.path.realpath(path))]
    if any(n.startswith(".env") or n.endswith(".env") for n in names):
        return False
    return (os.path.splitext(names[0])[1] in EXTS and os.path.isfile(path) and inside(path, root)
            and os.path.getsize(path) <= MAX_BYTES)


def walk(target):
    if os.path.isfile(target):
        if usable(target, os.path.dirname(os.path.abspath(target))):
            yield target
        return
    for folder, dirs, files in os.walk(target):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and inside(os.path.join(folder, d), target))
        for name in sorted(files):
            path = os.path.join(folder, name)
            if usable(path, target):
                yield path


def git(cwd, *args):
    command = ["git", "-C", cwd, "-c", "core.quotepath=off", "-c", "core.fsmonitor=false",
               "-c", "diff.autoRefreshIndex=false", *args]  # keeps `diff` from rewriting .git/index
    done = subprocess.run(command, capture_output=True, check=True)
    return [os.fsdecode(item) for item in done.stdout.split(b"\0") if item]


def changed(targets):
    top = git(".", "rev-parse", "--show-toplevel")[0].rstrip("\r\n")
    others = ("ls-files", "-z", "--others", "--exclude-standard")
    try:
        names = git(top, "diff", "--name-only", "-z", "HEAD", "--") + git(top, *others)
    except subprocess.CalledProcessError:  # no commit yet
        names = git(top, *others, "--cached")
    for name in sorted(set(names)):
        path = os.path.join(top, name)
        if not SKIP_DIRS.intersection(name.split("/")[:-1]) and usable(path, top):
            if not targets or any(inside(path, target) for target in targets):
                yield path


def shown(path):
    try:
        # realpath: git gives long Windows paths, the cwd may be an 8.3 short name
        path = os.path.relpath(os.path.realpath(path), os.path.realpath(os.curdir))
    except ValueError:
        pass
    return "".join(c if c.isprintable() else "?" for c in path.replace(os.sep, "/"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", metavar="PATH")
    parser.add_argument("--changed", action="store_true", help="only files changed or untracked in git")
    parser.add_argument("--max-lines", type=int, default=60)
    args = parser.parse_args(argv)
    if args.max_lines < 1:
        parser.error("--max-lines must be at least 1")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    missing = [p for p in args.paths if not os.path.exists(p)]
    if missing:
        print("code_map: no such path: " + ", ".join(missing), file=sys.stderr)
        return 2
    try:
        source = changed(args.paths) if args.changed else (f for p in args.paths or ["."] for f in walk(p))
        rows, seen, approximate, capped = [], set(), False, False
        for path in source:
            key = os.path.realpath(path)
            if key in seen:
                continue
            if len(seen) >= MAX_FILES:
                capped = True
                break
            seen.add(key)
            try:
                symbols, rough = outline(path)
            except OSError:
                continue
            approximate = approximate or (rough and bool(symbols))
            rows += [(path, "%s:%d-%d %s %s" % ((shown(path),) + item)) for item in symbols]
    except (OSError, subprocess.CalledProcessError):
        print("code_map: --changed needs git and a git repository", file=sys.stderr)
        return 2
    lines = ["note: regex outline is approximate (non-Python or unparsable files)"] if approximate else []
    limit = "scan capped at %d files" % MAX_FILES if capped else ""
    if len(lines) + len(rows) + bool(limit) > args.max_lines:
        keep = max(args.max_lines - 1 - len(lines), 0)
        lines = lines[:args.max_lines - 1]
        rest = rows[keep:]
        lines += [row for _, row in rows[:keep]]
        note = "... omitted %d symbols in %d files" % (len(rest), len({p for p, _ in rest}))
        lines.append(note + ("; " + limit if limit else ""))
    else:
        lines += [row for _, row in rows] + ([limit] if limit else [])
    print("\n".join(lines or ["no symbols found"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
