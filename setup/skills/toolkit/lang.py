"""Find programming languages named in /code arguments, such as `/code /파이썬 fix the bug`.

  python3 lang.py "<arguments>"

A language is a word that starts with `/` (for example `/python`, `/파이썬`, `/C#`). Case does not
matter. Only official names count: the English name or its standard Korean spelling. Anything else
(for example `/파이선`) is not guessed: it is listed under `unknown` with the closest names, so the
caller asks the user. Words with a second `/` (paths) are not languages.

Prints one JSON object: {"languages": [{"name", "frameworks"}], "unknown": [{"word", "suggest"}],
"task": the arguments without the language words}.
"""
import difflib
import json
import re
import sys

# name: (accepted words, leading frameworks, best first)
LANGUAGES = {
    "Python": (["python", "파이썬"], ["FastAPI", "Django"]),
    "Java": (["java", "자바"], ["Spring Boot"]),
    "C#": (["c#", "csharp", "씨샵", "시샵"], ["ASP.NET Core", ".NET"]),
    "JavaScript": (["javascript", "js", "자바스크립트"], ["Node.js", "React"]),
    "TypeScript": (["typescript", "ts", "타입스크립트"], ["Next.js", "React"]),
    "Go": (["go", "golang", "고"], ["Gin"]),
    "Rust": (["rust", "러스트"], ["Axum", "Tokio"]),
    "Kotlin": (["kotlin", "코틀린"], ["Spring Boot", "Ktor"]),
    "Swift": (["swift", "스위프트"], ["SwiftUI"]),
    "C++": (["c++", "cpp", "씨플러스플러스", "시플러스플러스"], ["Qt"]),
    "C": (["c"], []),
    "PHP": (["php"], ["Laravel"]),
    "Ruby": (["ruby", "루비"], ["Ruby on Rails"]),
    "Dart": (["dart", "다트"], ["Flutter"]),
    "SQL": (["sql"], ["PostgreSQL"]),
}
WORDS = {w: name for name, (words, _) in LANGUAGES.items() for w in words}
TOKEN = re.compile(r"^/([^/\s]+)$")


def parse(arguments):
    languages, unknown, rest = [], [], []
    for word in arguments.split():
        m = TOKEN.match(word)
        if not m:
            rest.append(word)
            continue
        key = m.group(1).lower()
        name = WORDS.get(key)
        if name is None:
            suggest = sorted({WORDS[w] for w in difflib.get_close_matches(key, WORDS, n=3, cutoff=0.5)})
            unknown.append({"word": word, "suggest": suggest})
        elif name not in [l["name"] for l in languages]:
            languages.append({"name": name, "frameworks": LANGUAGES[name][1]})
    return {"languages": languages, "unknown": unknown, "task": " ".join(rest)}


if __name__ == "__main__":
    print(json.dumps(parse(" ".join(sys.argv[1:])), ensure_ascii=False))
