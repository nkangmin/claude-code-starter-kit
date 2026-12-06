import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("lang", ROOT / "templates/basic/.claude/skills/toolkit/lang.py")
lang = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lang)


def names(arguments):
    return [l["name"] for l in lang.parse(arguments)["languages"]]


class LangTest(unittest.TestCase):
    def test_english_only_any_case(self):
        self.assertEqual(names("/PYTHON"), ["Python"])
        self.assertEqual(names("/C#"), ["C#"])
        self.assertEqual(names("/Java /java"), ["Java"])
        r = lang.parse("/파이썬 fix")
        self.assertEqual(r["languages"], [])
        self.assertEqual(r["unknown"][0]["word"], "/파이썬")

    def test_two_languages_max_frameworks_unlimited(self):
        r = lang.parse("/python /go /rust /go /fastapi /spring /react /django")
        self.assertEqual(names("/python /go /rust"), ["Python", "Go"])
        self.assertEqual(r["ignored"], ["Rust"])
        self.assertEqual(r["frameworks"], ["FastAPI", "Spring Boot", "React", "Django"])

    def test_frameworks_come_with_language(self):
        self.assertEqual(lang.parse("/java")["languages"][0]["frameworks"], ["Spring Boot"])

    def test_misspelling_is_asked_not_guessed(self):
        r = lang.parse("/pyton fix it")
        self.assertEqual(r["languages"], [])
        self.assertEqual(r["unknown"][0]["word"], "/pyton")
        self.assertIn("Python", r["unknown"][0]["suggest"])
        self.assertEqual(r["task"], "fix it")

    def test_paths_and_plain_words_are_task(self):
        r = lang.parse("/python fix /Users/me/app.py now")
        self.assertEqual(names("/python fix /Users/me/app.py now"), ["Python"])
        self.assertEqual(r["task"], "fix /Users/me/app.py now")
        self.assertEqual(lang.parse("python")["languages"], [])

    def test_copies_match(self):
        self.assertEqual((ROOT / "setup/skills/toolkit/lang.py").read_bytes(),
                         (ROOT / "templates/basic/.claude/skills/toolkit/lang.py").read_bytes())


if __name__ == "__main__":
    unittest.main()
