#!/usr/bin/env python3
"""Read-only checks for .md/.txt/.rst files. Never fetches URLs.

Heading and link checks run on Markdown only; .txt/.rst get placeholders, glossary and limits.
Exit codes: 0 clean, 1 findings, 2 bad input.
"""
import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote

SUFFIXES = {".md", ".txt", ".rst"}
LIMIT = 25
TAGS = set("""a abbr address article aside audio b bdi bdo blockquote body br button caption cite code col
colgroup data dd del details dfn dialog div dl dt em embed fieldset figcaption figure footer form h1 h2 h3
h4 h5 h6 head header hr html i iframe img input ins kbd label legend li link main mark menu meta meter nav
noscript object ol optgroup option output p picture pre progress q rp rt ruby s samp script section select
small source span strong style sub summary sup svg table tbody td template textarea tfoot th thead time
title tr track u ul var video wbr center font""".split())
FENCE = re.compile(r"^\s*(?:>\s*)*(?:(?:[-*+]|\d+[.)])\s+)?(`{3,}|~{3,})(.*)$")
CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`)(?:(?!\n\s*\n).)+?(?<!`)\1(?!`)", re.S)
LINK = re.compile(r"""\]\(\s*(<[^<>\n]*>|(?:[^()\s]|\([^()\s]*\))+)(?:\s+(?:"[^"]*"|'[^']*'|\([^)]*\)))?\s*\)""")
REFDEF = re.compile(r"^ {0,3}\[(?!\^)[^\]]+\]:\s*(<[^<>\n]*>|\S+)")
SLOT = re.compile(r"(?<![\\<])(?<!\]\()(?<!\]: )<([^\W\d_](?:[^<>\n]{0,58}[^<>\n\s/])?)>")


def blank(match):
    return re.sub(r"[^\n]", " ", match.group(0))


def mask_fences(lines):
    """Blank fenced blocks; return (lines, line number of an unclosed fence or None)."""
    out, fence, start = [], None, None
    for number, line in enumerate(lines, 1):
        found = FENCE.match(line)
        if fence:
            if found and found[1][0] == fence[0] and len(found[1]) >= len(fence) and not found[2].strip():
                fence = None
            out.append("")
        elif found and not (found[1][0] == "`" and "`" in found[2]):
            fence, start = found[1], number
            out.append("")
        else:
            out.append(line)
    return out, start if fence else None


def headings(lines):
    """Yield (line number, level, raw title) for ATX and setext headings."""
    for i, line in enumerate(lines):
        atx = re.match(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))??(?:[ \t]+#+)?[ \t]*$", line)
        if atx:
            yield i + 1, len(atx[1]), atx[2] or ""
        elif i and re.match(r"^ {0,3}(=+|-+)[ \t]*$", line):
            prev = lines[i - 1].strip()
            if prev and not re.match(r"[#>|<=]|[-*+] |\d+[.)] |-+$", prev):
                yield i, 1 if "=" in line else 2, prev


def slug(title):
    title = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", title)
    title = re.sub(r"\[([^\]]*)\](\([^)]*\)|\[[^\]]*\])", r"\1", title)
    title = re.sub(r"<[^<>`]+>(?=(?:[^`]*`[^`]*`)*[^`]*$)", "", title)
    title = re.sub(r"(?<!\w)(_{1,2})(?=\S)(.+?)(?<=\S)\1(?!\w)", r"\2", title)
    return re.sub(r"[^\w\- ]", "", title.strip().lower()).replace(" ", "-")


def parse(path):
    text = path.read_text(encoding="utf-8-sig")
    lines = text.split("\n")
    if path.suffix.lower() != ".md":
        return text, lines, None, CODE_SPAN.sub(blank, text).split("\n")
    body = list(lines)
    if body[0].strip() == "---":  # front matter is not Markdown
        end = next((i for i in range(1, len(body)) if body[i].strip() == "---"), 0)
        body[:end + 1] = [""] * (end + 1) if end else body[:1]
    body, unclosed = mask_fences(body)
    body = re.sub(r"<!--.*?-->", blank, "\n".join(body), flags=re.S).split("\n")
    prose = mask_fences(lines)[0]
    return text, body, unclosed, CODE_SPAN.sub(blank, "\n".join(prose)).split("\n")


def anchors(path):
    body = parse(path)[1]
    seen = {}
    for _, _, title in headings(body):
        base = name = slug(title)
        while name in seen:
            seen[base] += 1
            name = "%s-%d" % (base, seen[base])
        seen[name] = 0
    return set(seen) | set(re.findall(r"""<[^>]*\b(?:id|name)=["']([^"']+)["']""", "\n".join(body)))


def check_link(path, target):
    target = target.strip("<>")
    if re.match(r"[a-zA-Z][a-zA-Z0-9+.-]+:|//", target):
        return None
    name, _, fragment = target.partition("#")
    name = unquote(name.split("?")[0])
    dest = path
    if name.startswith("/"):
        root = next((p for p in path.resolve().parents if (p / ".git").exists()), None)
        if root is None:
            return None
        dest = root / name.lstrip("/")
    elif name:
        dest = path.parent / name
    if not dest.exists():
        return "broken link: " + target
    if fragment and fragment != "top" and dest.suffix.lower() == ".md" and dest.is_file():
        if unquote(fragment) not in anchors(dest):
            return "broken anchor: " + target
    return None


def lint(path, glossary, max_chars):
    text, body, unclosed, prose = parse(path)
    found = []
    if unclosed:
        found.append((unclosed, "unclosed code fence"))
    if path.suffix.lower() == ".md":
        stack = [(0, set())]
        previous = 0
        for number, level, title in headings(body):
            if previous and level > previous + 1:
                found.append((number, "skipped heading level: h%d to h%d" % (previous, level)))
            previous = level
            while stack[-1][0] >= level:
                stack.pop()
            if title.casefold() in stack[-1][1]:
                found.append((number, "duplicate sibling heading: " + title))
            stack[-1][1].add(title.casefold())
            stack.append((level, set()))
        for number, line in enumerate(CODE_SPAN.sub(blank, "\n".join(body)).split("\n"), 1):
            for target in LINK.findall(line) + REFDEF.findall(line):
                message = check_link(path, target)
                if message:
                    found.append((number, message))
    for number, line in enumerate(prose, 1):
        found += [(number, "placeholder: " + m) for m in re.findall(r"\bTODO\b|\bTBD\b|\?{3,}", line)]
        for slot in SLOT.finditer(line):
            inner = slot[1]
            if inner.split()[0].rstrip("/").lower() in TAGS or "@" in inner or re.match(r"[\w+.-]{2,}:", inner):
                continue
            found.append((number, "placeholder: " + slot[0]))
        words = re.sub(r"\]\([^)]*\)|https?://\S+", " ", line)
        for preferred, variant in glossary:
            flags = 0 if variant.casefold() == preferred.casefold() else re.I
            rest = re.sub(re.escape(preferred), "\0", words, flags=flags) if preferred != variant else words
            head = r"(?<![A-Za-z0-9_])" if re.match(r"[A-Za-z0-9_]", variant) else ""
            tail = r"(?![A-Za-z0-9_])" if re.search(r"[A-Za-z0-9_]$", variant) else ""
            if re.search(head + re.escape(variant) + tail, rest, flags):
                found.append((number, "glossary: use '%s' instead of '%s'" % (preferred, variant)))
    if max_chars is not None and len(text) > max_chars:
        found.append((1, "too long: %d chars (max %d)" % (len(text), max_chars)))
    stats = {"path": path.as_posix(), "lines": len(text.splitlines()), "words": len(text.split()), "chars": len(text)}
    return stats, sorted(found, key=lambda item: item[0])


def load_glossary(path):
    pairs = []
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        preferred, colon, variants = line.partition(":")
        names = [v.strip() for v in variants.split(",") if v.strip()]
        if not colon or not preferred.strip() or not names:
            raise ValueError("bad glossary line: " + line.strip())
        pairs += [(preferred.strip(), v) for v in names if v != preferred.strip()]
    return pairs


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--glossary")
    parser.add_argument("--max-chars", type=int)
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        files = []
        for raw in args.paths:
            path = Path(raw)
            if path.is_dir():
                files += sorted(p for p in path.rglob("*") if p.is_file() and p.suffix.lower() in SUFFIXES
                                and not any(part.startswith(".") for part in p.relative_to(path).parts))
            elif path.is_file() and path.suffix.lower() in SUFFIXES:
                files.append(path)
            else:
                raise ValueError("not a .md/.txt/.rst file or folder: " + raw)
        if not files:
            raise ValueError("no .md/.txt/.rst files found")
        glossary = load_glossary(args.glossary) if args.glossary else []
        results = [lint(path, glossary, args.max_chars) for path in dict.fromkeys(files)]
    except (OSError, ValueError) as error:
        print("doc_lint: %s" % error, file=sys.stderr)
        return 2
    stats = [s for s, _ in results]
    found = [{"path": s["path"], "line": n, "message": m} for s, items in results for n, m in items]
    if args.json:
        shown = found[:LIMIT]
        print(json.dumps({"files": stats, "findings": shown, "omitted": len(found) - len(shown)}, ensure_ascii=False))
    else:
        total = {key: sum(s[key] for s in stats) for key in ("lines", "words", "chars")}
        print("%d files, %d lines, %d words, %d chars, %d findings"
              % (len(stats), total["lines"], total["words"], total["chars"], len(found)))
        shown = found if len(found) <= LIMIT - 1 else found[:LIMIT - 2]
        for item in shown:
            print(("%(path)s:%(line)d %(message)s" % item)[:200])
        if len(found) > len(shown):
            print("... %d more omitted" % (len(found) - len(shown)))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
