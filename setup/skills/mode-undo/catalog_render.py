#!/usr/bin/env python3
"""Beginner-friendly catalog cards for skills, agents, modes and plugins.

Stdlib only, no network. Importable and runnable:
    python catalog_render.py --lang ko|en [--html OUT] [--open]
"""
import argparse
import html
import json
import os
import re
import sys
import tempfile
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
HEX = re.compile(r"#[0-9a-fA-F]{6}")
STATUSES = ("on", "off", "enable", "disable", "keep", "manual")
HEADINGS = {
    "ko": {"on": "장착됨", "off": "꺼짐", "enable": "자동 장착", "disable": "자동 해제", "keep": "유지", "manual": "직접 1클릭 필요"},
    "en": {"on": "Turned on", "off": "Turned off", "enable": "Will turn on", "disable": "Will turn off", "keep": "Kept", "manual": "One click needed from you"},
}
LABELS = {
    "ko": {"on": "장착됨", "off": "꺼짐", "enable": "장착 예정", "disable": "자동 해제", "keep": "유지", "manual": "로그인 필요"},
    "en": {"on": "On", "off": "Off", "enable": "Will turn on", "disable": "Will turn off", "keep": "Kept", "manual": "Login needed"},
}
LINES = {
    "ko": ("무슨 기능인지", "언제 쓰나요", "안내"),
    "en": ("What it does", "Try saying", "Note"),
}
MORE = {"ko": "자세히", "en": "More"}
EMPTY = {"ko": "해당 조건에 맞는 항목이 없어요.", "en": "No matching items."}
CHIPS = {  # label, statuses (space list) or mode
    "ko": (("전체", "", ""), ("장착됨", "on enable keep", ""), ("꺼짐", "off disable", ""), ("코딩", "", "coding"),
           ("문서", "", "document"), ("리서치", "", "research"), ("데이터", "", "data")),
    "en": (("All", "", ""), ("On", "on enable keep", ""), ("Off", "off disable", ""), ("Coding", "", "coding"),
           ("Documents", "", "document"), ("Research", "", "research"), ("Data", "", "data")),
}
KIND_STYLE = {  # fallback category: (emoji, color)
    "skill": ("🧩", "#3b7dd8"),
    "agent": ("🤖", "#7b4fa8"),
    "plugin": ("🔌", "#d0702a"),
    "mode": ("🎚️", "#2a9d8f"),
}
KEYWORDS = (
    (("test", "check", "review", "lint"), "✅", "#3a8f5c"),
    (("doc", "word", "excel", "ppt", "pdf", "office", "write"), "📄", "#d0702a"),
    (("data", "chart", "sql", "csv", "analy"), "📊", "#7b52c4"),
    (("web", "search", "browse", "research", "fetch"), "🌐", "#2b8fc4"),
    (("git", "pr", "github", "commit"), "🔀", "#d4542e"),
    (("design", "figma", "ui", "image"), "🎨", "#d14f8a"),
    (("mail", "calendar", "slack", "note", "task"), "📅", "#e0a21e"),
    (("code", "dev", "debug", "build"), "💻", "#3b7dd8"),
)

# ---- svg safety -----------------------------------------------------------
_TAGS = {"svg", "path", "rect", "circle", "line", "g", "ellipse", "polygon"}
_ATTRS = {
    "viewbox", "xmlns", "d", "x", "y", "cx", "cy", "r", "rx", "ry", "width", "height",
    "x1", "y1", "x2", "y2", "points", "fill", "stroke", "stroke-width",
    "stroke-linecap", "stroke-linejoin", "opacity", "transform", "fill-opacity",
}
_BAD_VALUE = re.compile(r"url\s*\(|javascript|data:|<|>|&|expression|@import", re.I)


class _Check(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.ok = True
        self.tags = 0

    def handle_starttag(self, tag, attrs):
        self.tags += 1
        if tag not in _TAGS:
            self.ok = False
        for k, v in attrs:
            if k.lower() not in _ATTRS or v is None or _BAD_VALUE.search(v):
                self.ok = False

    handle_startendtag = handle_starttag

    def handle_data(self, data):
        if data.strip():
            self.ok = False

    def handle_comment(self, data):
        self.ok = False

    def handle_decl(self, decl):
        self.ok = False

    def handle_pi(self, data):
        self.ok = False

    def handle_entityref(self, name):
        self.ok = False

    def handle_charref(self, name):
        self.ok = False


def svg_is_safe(svg):
    if not isinstance(svg, str) or len(svg) > 4000:
        return False
    s = svg.strip()
    if not (s.startswith("<svg") and s.endswith("</svg>")):
        return False
    p = _Check()
    try:
        p.feed(s)
        p.close()
    except Exception:
        return False
    return p.ok and p.tags > 1


def safe_color(c, default="#3b7dd8"):
    return c if isinstance(c, str) and HEX.fullmatch(c) else default


def fallback_svg(name, color, kind=None):
    """Tile built only from allowlisted shapes (no text); the pattern follows a hash of kind+name."""
    color = safe_color(color)
    h = sum((n + 1) * ord(ch) for n, ch in enumerate("%s|%s" % (kind, name)))
    cx, cy, r = 14 + h % 20, 14 + (h // 7) % 20, 6 + (h // 3) % 8
    bar = 10 + (h // 11) % 20
    return (
        '<svg viewBox="0 0 48 48"><rect x="0" y="0" width="48" height="48" rx="10" fill="%s"/>'
        '<circle cx="%d" cy="%d" r="%d" fill="#ffffff" fill-opacity="0.9"/>'
        '<rect x="10" y="38" width="%d" height="4" rx="2" fill="#ffffff" fill-opacity="0.7"/></svg>' % (color, cx, cy, r, bar)
    )


def infer_modes(item):
    """Modes for a non-catalog item: its own list, else PRESETS keyword match on name+description (best effort)."""
    given = [m for m in item.get("modes") or [] if isinstance(m, str)]
    if given:
        return given
    try:
        sys.path.insert(0, HERE)
        try:
            import mode_backup as mb
        finally:
            if sys.path and sys.path[0] == HERE:
                sys.path.pop(0)
        text = "%s %s" % (item.get("name") or item.get("id") or "", item.get("description") or _file_description(item.get("path")))
        return [m for m, keys in mb.PRESETS.items() if mb.hits(text, keys)]
    except Exception:
        return []


# ---- loading / describing -------------------------------------------------
def load_catalog(dir=None):
    d = dir or HERE
    path = d if str(d).endswith(".json") else os.path.join(d, "catalog.json")
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return {e["id"]: e for e in data if isinstance(e, dict) and isinstance(e.get("id"), str)}


def _one_line(text, limit=140):
    t = re.sub(r"\s+", " ", str(text or "")).strip().strip("\"'")
    if len(t) > limit:
        t = t[: limit - 1].rstrip() + "…"
    return t


def _file_description(path):
    if not path:
        return ""
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read(20000)
    except OSError:
        return ""
    if path.lower().endswith(".json"):
        try:
            data = json.loads(text)
            return str(data.get("description", "")) if isinstance(data, dict) else ""
        except ValueError:
            return ""
    m = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.S)
    if not m:
        return ""
    lines = m.group(1).splitlines()
    for i, ln in enumerate(lines):
        mm = re.match(r"description:\s*(.*)$", ln)
        if mm:
            v = mm.group(1).strip()
            if v in (">", "|", ">-", "|-"):
                v = " ".join(x.strip() for x in lines[i + 1:] if x.startswith((" ", "\t")))
            return v
    return ""


def _guess(item):
    hay = ("%s %s" % (item.get("id", ""), item.get("name", ""))).lower()
    for words, emoji, color in KEYWORDS:
        if any(w in hay for w in words):
            return emoji, color
    return KIND_STYLE.get(item.get("kind"), KIND_STYLE["skill"])


OFFICIAL_MARKETPLACES = ("claude-plugins-official", "anthropic-agent-skills", "claude-code-plugins")


def _lookup(item, iid, catalog):
    """Exact id and kind only; a plugin card needs the official marketplace (or a bare catalog id)."""
    kind = item.get("kind")
    base, _, market = iid.partition("@")
    if kind == "plugin" and market:
        if market not in OFFICIAL_MARKETPLACES:
            return None
        iid = base
    entry = catalog.get(iid)
    if isinstance(entry, dict) and (not kind or entry.get("kind") == kind):
        return entry
    return None


def describe(item, catalog, lang="ko"):
    lang = "en" if lang == "en" else "ko"
    iid = str(item.get("id", ""))
    name = str(item.get("name") or iid)
    entry = _lookup(item, iid, catalog or {})
    if entry:
        svg = entry.get("icon_svg")
        color = safe_color(entry.get("color"))
        return {
            "id": iid, "kind": entry.get("kind", item.get("kind")), "from_catalog": True,
            "badge": entry.get("icon_badge") or "🧩", "color": color,
            "svg": svg if svg_is_safe(svg) else fallback_svg(entry.get("title_en") or name, color, entry.get("kind")),
            "title": entry.get("title_" + lang) or name,
            "summary": entry.get("summary_" + lang, ""),
            "detail": entry.get("detail_" + lang, ""),
            "example": entry.get("example_" + lang, ""),
            "modes": [m for m in entry.get("modes") or [] if isinstance(m, str)],
        }
    raw = item.get("description") or _file_description(item.get("path"))
    first = re.split(r"(?<=[.!?。])\s", _one_line(raw, 400), 1)[0] if raw else ""
    summary = _one_line(first) or ("설명이 아직 없는 항목이에요." if lang == "ko" else "No description is available yet.")
    badge, color = _guess(item)
    return {
        "id": iid, "kind": item.get("kind"), "from_catalog": False,
        "badge": badge, "color": color, "svg": fallback_svg(name, color, item.get("kind")),
        "title": name, "summary": summary, "detail": summary,
        "modes": infer_modes(item), "example": ("%s 기능을 써 줘." if lang == "ko" else "Please use %s for me.") % name,
    }


# ---- terminal -------------------------------------------------------------
def _group(items):
    groups = {s: [] for s in STATUSES}
    for it in items:
        groups[it.get("status") if it.get("status") in groups else "keep"].append(it)
    return groups


def _flat(text):
    return re.sub(r"\s+", " ", str(text or "")).strip()


def rich_detail(d):
    sm, dt = _flat(d.get("summary")), _flat(d.get("detail"))
    return dt if dt and dt != sm and len(dt) > len(sm) else ""


def render_cards(items, lang="ko", catalog=None):
    lang = "en" if lang == "en" else "ko"
    catalog = load_catalog() if catalog is None else catalog
    what, say, note_l = LINES[lang]
    out = []
    for status, group in _group(items).items():
        if not group:
            continue
        out.append("## %s" % HEADINGS[lang][status])
        out.append("")
        for it in group:
            d = describe(it, catalog, lang)
            out.append("%s **%s**  ·  [%s]" % (d["badge"], _flat(d["title"]), LABELS[lang][status]))
            out.append("    %s: %s" % (what, _flat(d["summary"])))
            if rich_detail(d):
                out.append("    %s: %s" % (MORE[lang], rich_detail(d)))
            out.append("    %s: %s" % (say, _flat(d["example"])))
            if it.get("note"):
                out.append("    %s: %s" % (note_l, _flat(it["note"])))
            out.append("")
    return "\n".join(out).rstrip() + "\n" if out else ""


# ---- html -----------------------------------------------------------------
_CSS = """
:root{--bg:#f6f7f9;--fg:#1c1f24;--card:#fff;--mut:#5b6470;--line:#e1e4e8}
@media (prefers-color-scheme:dark){:root{--bg:#14161a;--fg:#e8eaed;--card:#1d2026;--mut:#a0a8b3;--line:#2c313a}}
body{margin:0;padding:24px 16px;background:var(--bg);color:var(--fg);font:16px/1.55 system-ui,-apple-system,"Segoe UI","Malgun Gothic",sans-serif}
main{max-width:640px;margin:0 auto}
h2{font-size:15px;color:var(--mut);margin:28px 0 10px;letter-spacing:.02em}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px;margin:0 0 12px}
.head{display:flex;align-items:center;gap:12px}
.tile{flex:none;width:48px;height:48px;border-radius:12px;display:flex;align-items:center;justify-content:center;
background:color-mix(in srgb,var(--c) 16%,transparent);color:var(--c)}
.tile svg{width:48px;height:48px}
.name{font-weight:700;font-size:17px}
.pill{display:inline-block;margin-left:8px;padding:1px 10px;border-radius:999px;font-size:12px;font-weight:600;
background:color-mix(in srgb,var(--c) 18%,transparent);color:var(--fg);border:1px solid var(--c);vertical-align:middle}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 8px}
.chip{font:inherit;font-size:14px;padding:4px 14px;border-radius:999px;border:1px solid var(--line);background:var(--card);color:var(--fg);cursor:pointer}
.chip[aria-pressed=true]{background:var(--fg);color:var(--bg)}
[hidden]{display:none!important}
.empty{color:var(--mut);margin:28px 0;text-align:center}
.row{margin:8px 0 0;color:var(--fg)}.row b{color:var(--mut);font-weight:600;margin-right:6px}
""".strip()


_JS = (
    "(function(){var c=document.querySelectorAll('.chip'),k=document.querySelectorAll('.card'),"
    "g=document.querySelectorAll('.group'),n=document.querySelector('.empty');"
    "function t(a,w){return(' '+a+' ').indexOf(' '+w+' ')>=0}"
    "c.forEach(function(b){b.hidden=false;b.addEventListener('click',function(){"
    "var s=b.getAttribute('data-s')||'',m=b.getAttribute('data-m')||'';"
    "c.forEach(function(x){x.setAttribute('aria-pressed',x===b?'true':'false')});"
    "k.forEach(function(e){var ok=true;"
    "if(s){ok=s.split(' ').some(function(v){return v===e.getAttribute('data-status')})}"
    "if(m){ok=t(e.getAttribute('data-modes')||'',m)}"
    "e.hidden=!ok});"
    "var any=false;k.forEach(function(e){if(!e.hidden)any=true});"
    "g.forEach(function(q){q.hidden=!q.querySelector('.card:not([hidden])')});"
    "if(n)n.hidden=any})})})();"
)


def render_html(items, lang="ko", catalog=None):
    lang = "en" if lang == "en" else "ko"
    catalog = load_catalog() if catalog is None else catalog
    what, say, note_l = LINES[lang]
    e = html.escape
    parts = []
    for status, group in _group(items).items():
        if not group:
            continue
        parts.append('<div class="group"><h2>%s</h2>' % e(HEADINGS[lang][status]))
        for it in group:
            d = describe(it, catalog, lang)
            color = safe_color(d["color"])
            svg = d["svg"] if svg_is_safe(d["svg"]) else fallback_svg(d["title"], color, d.get("kind"))
            note = it.get("note")
            more = rich_detail(d)
            parts.append(
                '<section class="card" data-status="%s" data-modes="%s" style="--c:%s"><div class="head"><div class="tile">%s</div>'
                '<div><span class="name" dir="auto">%s</span><span class="pill">%s</span></div></div>'
                '<p class="row"><b>%s</b><bdi dir="auto">%s</bdi></p>%s<p class="row"><b>%s</b><bdi dir="auto">%s</bdi></p>%s</section>'
                % (
                    e(status), e(" ".join(d.get("modes") or [])), color, svg,
                    e(_flat(d["title"])), e(LABELS[lang][status]),
                    e(what), e(_flat(d["summary"])),
                    ('<p class="row"><b>%s</b><bdi dir="auto">%s</bdi></p>' % (e(MORE[lang]), e(more))) if more else "",
                    e(say), e(_flat(d["example"])),
                    ('<p class="row"><b>%s</b><bdi dir="auto">%s</bdi></p>' % (e(note_l), e(_flat(note)))) if note else "",
                )
            )
        parts.append("</div>")
    chips = "".join(
        '<button type="button" class="chip" hidden aria-pressed="%s" data-s="%s" data-m="%s">%s</button>'
        % ("true" if n == 0 else "false", e(st), e(md), e(label)) for n, (label, st, md) in enumerate(CHIPS[lang])
    )
    return (
        '<!doctype html><html lang="%s"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="color-scheme" content="light dark"><title>Catalog</title><style>%s</style></head>'
        '<body><main><nav class="chips">%s</nav>%s<p class="empty" hidden>%s</p></main><script>%s</script></body></html>'
        % (lang, _CSS, chips, "\n".join(parts), e(EMPTY[lang]), _JS)
    )


# ---- safe html output -------------------------------------------------------
def html_target(out, lang="en", create=True):
    """Output path for the html page: needs .html/.htm, never a symlink; default is a fresh private temp folder."""
    if not out:
        folder = tempfile.mkdtemp(prefix="workbench-cards-") if create else os.path.join(tempfile.gettempdir(), "workbench-cards-new")
        return os.path.join(folder, "catalog_%s.html" % lang)
    if os.path.splitext(str(out))[1].lower() not in (".html", ".htm"):
        raise ValueError("output file must end with .html or .htm: %s" % out)
    if os.path.islink(out):
        raise ValueError("refusing to write through a symlink: %s" % out)
    return str(out)


def write_html(path, text):
    """Temp file next to the target, then os.replace (never writes through an existing link)."""
    if os.path.islink(path):
        raise ValueError("refusing to write through a symlink: %s" % path)
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=folder, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(temp, path)
    except BaseException:
        if os.path.exists(temp):
            os.remove(temp)
        raise


# ---- demo CLI -------------------------------------------------------------
def demo_items(catalog):
    cycle = ("enable", "disable", "keep", "manual")
    items = []
    for i, (iid, e) in enumerate(catalog.items()):
        st = cycle[i % 4]
        it = {"id": iid, "kind": e.get("kind"), "name": e.get("title_en"), "status": st}
        if st == "manual":
            it["note"] = "Sign in once when asked."
        items.append(it)
    return items


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render the beginner catalog.")
    ap.add_argument("--lang", choices=("ko", "en"), default="ko")
    ap.add_argument("--html", nargs="?", const="", default=None, metavar="OUT")
    ap.add_argument("--open", action="store_true")
    a = ap.parse_args(argv)
    cat = load_catalog()
    items = demo_items(cat)
    if a.html is None and not a.open:
        sys.stdout.write(render_cards(items, a.lang, cat))
        return 0
    try:
        out = html_target(a.html, a.lang)
        write_html(out, render_html(items, a.lang, cat))
    except ValueError as error:
        print("error: %s" % error, file=sys.stderr)
        return 2
    print(out)
    if a.open:
        import webbrowser
        from pathlib import Path
        webbrowser.open(Path(out).resolve().as_uri())
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
