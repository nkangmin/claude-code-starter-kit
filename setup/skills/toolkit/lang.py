"""Find languages and frameworks named in /code arguments, such as `/code /python /fastapi fix the bug`.

  python3 lang.py "<arguments>"

A language or framework is a word that starts with `/` (for example `/python`, `/C#`, `/spring`).
Case does not matter. Only official English names count (Korean spellings are not accepted). Anything
else is not guessed: it is listed under `unknown` with the closest names, so the caller asks the user.
Words with a second `/` (paths) are not languages. At most MAX_LANGUAGES (2) languages are kept, the
first ones; the rest are listed under `ignored`. Frameworks have no limit.

Prints one JSON object: {"languages": [{"name", "frameworks"}], "frameworks": [name],
"unknown": [{"word", "suggest"}], "ignored": [name], "task": the arguments without those words}.
"""
import difflib
import json
import re
import sys

MAX_LANGUAGES = 2
# name: (accepted words, leading frameworks, best first)
LANGUAGES = {
    "Python": (["python"], ["FastAPI", "Django"]),
    "Java": (["java"], ["Spring Boot"]),
    "C#": (["c#", "csharp"], ["ASP.NET Core", ".NET"]),
    "JavaScript": (["javascript", "js"], ["Node.js", "React"]),
    "TypeScript": (["typescript", "ts"], ["Next.js", "React"]),
    "Go": (["go", "golang"], ["Gin"]),
    "Rust": (["rust"], ["Axum", "Tokio"]),
    "Kotlin": (["kotlin"], ["Spring Boot", "Ktor"]),
    "Swift": (["swift"], ["SwiftUI"]),
    "C++": (["c++", "cpp"], ["Qt"]),
    "C": (["c"], []),
    "PHP": (["php"], ["Laravel"]),
    "Ruby": (["ruby"], ["Ruby on Rails"]),
    "Dart": (["dart"], ["Flutter"]),
    "SQL": (["sql"], ["PostgreSQL"]),
}
# name: accepted words
FRAMEWORKS = {
    "FastAPI": ["fastapi"], "Django": ["django"], "Flask": ["flask"],
    "Spring Boot": ["spring", "springboot"], "ASP.NET Core": ["aspnet", "asp.net"], ".NET": ["dotnet", ".net"],
    "Node.js": ["node", "nodejs", "node.js"], "React": ["react"], "Vue": ["vue"], "Angular": ["angular"],
    "Next.js": ["next", "nextjs", "next.js"], "Express": ["express"], "NestJS": ["nest", "nestjs"],
    "Gin": ["gin"], "Axum": ["axum"], "Tokio": ["tokio"], "Ktor": ["ktor"], "SwiftUI": ["swiftui"],
    "Qt": ["qt"], "Laravel": ["laravel"], "Ruby on Rails": ["rails"], "Flutter": ["flutter"],
    "PostgreSQL": ["postgres", "postgresql"],
}
WORDS = {w: name for name, (words, _) in LANGUAGES.items() for w in words}
FRAMEWORK_WORDS = {w: name for name, words in FRAMEWORKS.items() for w in words}
TOKEN = re.compile(r"^/([^/\s]+)$")


def parse(arguments):
    languages, frameworks, unknown, ignored, rest = [], [], [], [], []
    for word in arguments.split():
        m = TOKEN.match(word)
        if not m:
            rest.append(word)
            continue
        key = m.group(1).lower()
        if key in WORDS:
            name = WORDS[key]
            if name in [l["name"] for l in languages] or name in ignored:
                continue
            if len(languages) >= MAX_LANGUAGES:
                ignored.append(name)
            else:
                languages.append({"name": name, "frameworks": LANGUAGES[name][1]})
        elif key in FRAMEWORK_WORDS:
            if FRAMEWORK_WORDS[key] not in frameworks:
                frameworks.append(FRAMEWORK_WORDS[key])
        else:
            known = {**WORDS, **FRAMEWORK_WORDS}
            suggest = sorted({known[w] for w in difflib.get_close_matches(key, known, n=3, cutoff=0.5)})
            unknown.append({"word": word, "suggest": suggest})
    return {"languages": languages, "frameworks": frameworks, "unknown": unknown, "ignored": ignored,
            "task": " ".join(rest)}


if __name__ == "__main__":
    print(json.dumps(parse(" ".join(sys.argv[1:])), ensure_ascii=False))
