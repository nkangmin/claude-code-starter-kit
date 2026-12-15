#!/usr/bin/env python3
"""Check a research note (Markdown) or claim log (JSONL) for attached sources.

It checks that sources are attached, not that they are true. It is read-only and never fetches URLs.
Exit codes: 0 clean, 1 findings, 2 bad input.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

LIMIT = 30
TIERS = ("primary", "secondary")
STATUSES = ("verified", "conflicting", "open")
URL = re.compile(r"""\b(?:https?:|www\.)(?:\[[0-9a-fA-F:.]+\]|\([^\s()]*\)|[^\s<>()\[\]"'`|])*""", re.I)
FILE_LINE = re.compile(r"[\w./\\-]*[\w-]\.[A-Za-z]\w{0,7}:\d+")
DATE = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")
CONFLICT = re.compile(r"contradict|conflict|상충|모순|충돌", re.I)
OPEN = re.compile(r"open (question|issue)|unresolved|미해결|열린 질문|남은 질문", re.I)
ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(.*)$")
SECRET = re.compile(r"token|key|secret|sig|passw|pwd|auth|cred|session|code|jwt", re.I)


def mask(text):
    """Hide URL passwords and query values that look like tokens."""
    def param(m):
        value = m[3]
        random = len(value) >= 20 and re.search(r"\d", value) and re.search(r"[A-Za-z]", value)
        return m[1] + m[2] + "=" + ("***" if SECRET.search(m[2]) or random else value)
    text = re.sub(r"(//)[^/\s@?#]+@", r"\1***@", text)
    return re.sub(r"""([?&#;])([^=&#?;\s]+)=([^&#;\s)\]>"'|]+)""", param, text)


def urls(text):
    return [u.rstrip(".,;:!?*_") for u in URL.findall(text)]


def bad_url(url):
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
        parts.port  # raises ValueError on a bad port
    except ValueError:
        return True
    return parts.scheme not in ("http", "https") or not ("." in host.strip(".") or ":" in host or host == "localhost")


def has_source(text):
    return any(not bad_url(u) for u in urls(text)) or bool(FILE_LINE.search(URL.sub(" ", text)))


def markdown_claims(text):
    """Return (claims, contradictions, open questions, all visible lines)."""
    lines, fence = [], None
    for line in text.splitlines():
        found = re.match(r"\s*(`{3,}|~{3,})(.*)$", line)
        if fence:
            if found and found[1][0] == fence[0] and len(found[1]) >= len(fence) and not found[2].strip():
                fence = None
            line = ""
        elif found:
            fence, line = found[1], ""
        lines.append(line)
    lines = re.sub(r"<!--.*?-->", lambda m: "\n" * m[0].count("\n"), "\n".join(lines), flags=re.S).split("\n")
    refs = {m[1].lower(): m[2] for m in (re.match(r" {0,3}\[([^\]]+)\]:\s*(.*)", x) for x in lines) if m}
    items, sections, current = [], [], None  # sections: (level, kind) of the enclosing headings
    for i, line in enumerate(lines):
        heading = re.match(r" {0,3}(#{1,6})\s+(.*)", line)
        bullet = ITEM.match(line)
        if heading:
            level = len(heading[1])
            kind = "conflict" if CONFLICT.search(heading[2]) else "open" if OPEN.search(heading[2]) else None
            sections = [s for s in sections if s[0] < level] + [(level, kind)]
            current = None
        elif not sections or not line.strip():
            current = None
        elif bullet or line.lstrip().startswith("|"):
            separator = r"\s*\|?[\s:|-]*-[\s:|-]*$"
            header = i + 1 < len(lines) and re.match(separator, lines[i + 1])
            if re.match(separator, line) or (not bullet and header):
                current = None
                continue
            body = bullet[1] if bullet else line.strip().strip("|").strip()
            current = [i + 1, body, next((k for _, k in reversed(sections) if k), None)]
            items.append(current)
            if not bullet:
                current = None
        elif current and line[:1].isspace():
            current[1] += " " + line.strip()
        else:
            current = None
    claims, conflicts, opens = [], [], []
    for number, body, kind in items:
        if body.strip(" .|-").lower() in ("", "none", "n/a", "없음"):
            continue
        if kind == "open":
            opens.append((number, body))
            continue
        if kind == "conflict":
            conflicts.append((number, body))
        bare = re.sub(r"\[\^[^\]]+\]|\[[^\]]*\]\([^)]*\)|\((?:[^()]|\([^()]*\))*\)|" + URL.pattern, "", body, flags=re.I)
        if bare.rstrip(" .|*_").endswith(("?", "？", ":")):
            continue
        cited = [refs[k.lower()] for k in re.findall(r"\[([^\[\]]+)\](?![(:])", body) if k.lower() in refs]
        source = " ".join([body] + cited)
        tier = re.search(r"(?:[\[(][^\[\]()]*|\|\s*)\b(primary|secondary)\b", body, re.I)
        claims.append({"line": number, "claim": body, "source": source, "dated": URL.sub(" ", source),
                       "sourced": bool(cited) or has_source(body), "tier": tier[1].lower() if tier else "unknown"})
    return claims, conflicts, opens, lines


def jsonl_claims(text):
    claims, conflicts, opens, lines = [], [], [], text.split("\n")
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict) or not str(row.get("claim") or "").strip():
            raise ValueError("line %d: not an object with a claim" % number)
        claim, raw = str(row["claim"]), row.get("source") or ""
        source = " ".join(map(str, raw)) if isinstance(raw, list) else str(raw)
        tier, status = row.get("tier"), row.get("status")
        claims.append({"line": number, "claim": claim, "source": source, "dated": str(row.get("date") or ""),
                       "sourced": has_source(source), "tier": tier if tier in TIERS else "unknown",
                       "invalid": [n for n, v, ok in (("tier", tier, TIERS), ("status", status, STATUSES)) if v not in ok]})
        if status == "conflicting":
            conflicts.append((number, claim))
        elif status == "open":
            opens.append((number, claim))
    return claims, conflicts, opens, [str(c["source"]) for c in claims], [c["line"] for c in claims]


def check(path, max_age):
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".jsonl":
        claims, conflicts, opens, sources, numbers = jsonl_claims(text)
    else:
        claims, conflicts, opens, sources = markdown_claims(text)
        numbers = range(1, len(sources) + 1)
    found = [(n, "contradiction: " + c[:100]) for n, c in conflicts]
    found += [(n, "open question: " + c[:100]) for n, c in opens]
    for c in claims:
        found += [(c["line"], "invalid or missing " + name) for name in c.get("invalid", [])]
        if not c["sourced"]:
            found.append((c["line"], "no source: " + mask(c["claim"])[:100]))
            continue
        dates = []
        for value in DATE.findall(c["dated"]):
            try:
                dates.append(datetime.date.fromisoformat(value))
            except ValueError:
                pass
        if not dates:
            found.append((c["line"], "source has no valid date (YYYY-MM-DD)"))
        elif max_age is not None and (datetime.date.today() - max(dates)).days > max_age:
            found.append((c["line"], "source older than %d days: %s" % (max_age, max(dates))))
    seen = {}
    for number, line in zip(numbers, sources):
        for url in urls(line):
            if bad_url(url):
                found.append((number, "malformed URL: " + url))
                continue
            key = url.rstrip("/")
            if key in seen:
                found.append((number, "duplicate URL (first at line %d): %s" % (seen[key], url)))
            seen.setdefault(key, number)
    tiers = {t: sum(c["tier"] == t for c in claims) for t in TIERS + ("unknown",)}
    return len(claims), tiers, [(n, mask(m)) for n, m in sorted(found, key=lambda item: item[0])]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--max-age-days", type=int)
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    path = Path(args.path)
    try:
        if path.suffix.lower() not in (".md", ".jsonl"):
            raise ValueError("expected a .md or .jsonl file")
        count, tiers, found = check(path, args.max_age_days)
    except (OSError, ValueError) as error:
        print(mask("research_ledger: %s" % error), file=sys.stderr)
        return 2
    if args.json:
        shown = [{"line": n, "message": m} for n, m in found[:LIMIT]]
        print(json.dumps({"claims": count, "tiers": tiers, "findings": shown,
                          "omitted": len(found) - len(shown)}, ensure_ascii=False))
    else:
        print("%d claims (%s), %d findings"
              % (count, ", ".join("%s %d" % item for item in tiers.items()), len(found)))
        shown = found if len(found) <= LIMIT - 1 else found[:LIMIT - 2]
        for number, message in shown:
            print(("%s:%d %s" % (path.as_posix(), number, message))[:250])
        if len(found) > len(shown):
            print("... %d more omitted" % (len(found) - len(shown)))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
