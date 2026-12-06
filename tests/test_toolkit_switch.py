import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("switch", ROOT / "templates/basic/.claude/skills/toolkit/switch.py")
switch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(switch)

CONFIG = {
    "keep": ["find-skills", "shared"],
    "kinds": {
        "coding": {"skills": ["code-review", "debug", "shared"], "plugins": ["github@x"], "connectors": ["GitHub"],
                   "account_skills": []},
        "docs": {"skills": ["tech-writing", "shared", "absent"], "connectors": ["Notion", "Google Drive"],
                 "account_skills": ["docx", "pdf"]},
    },
}


class SwitchTest(unittest.TestCase):
    def test_base_turns_everything_off(self):
        r = switch.plan(CONFIG, "base", ["code-review", "tech-writing", "find-skills", "shared"], [])
        self.assertEqual(r["skills_on"], [])
        self.assertEqual(r["skills_off"], ["code-review", "tech-writing"])
        self.assertEqual(r["plugins_off"], ["github@x"])
        self.assertEqual(r["connectors_off"], ["GitHub", "Google Drive", "Notion"])
        self.assertEqual(r["account_skills_off"], ["docx", "pdf"])

    def test_docs_turns_coding_off(self):
        r = switch.plan(CONFIG, "docs", ["code-review", "debug", "find-skills", "shared"], ["tech-writing"])
        self.assertEqual(r["skills_on"], ["tech-writing"])
        self.assertEqual(r["skills_off"], ["code-review", "debug"])
        self.assertEqual(r["missing"], ["absent"])
        self.assertEqual(r["connectors_off"], ["GitHub"])
        self.assertEqual(r["account_skills_on"], ["docx", "pdf"])

    def test_coding_turns_docs_off_but_not_keep(self):
        r = switch.plan(CONFIG, "coding", ["tech-writing", "shared"], ["code-review", "debug"])
        self.assertEqual(r["skills_on"], ["code-review", "debug"])
        self.assertEqual(r["skills_off"], ["tech-writing"])
        self.assertEqual(r["connectors_off"], ["Google Drive", "Notion"])
        self.assertEqual(r["account_skills_off"], ["docx", "pdf"])

    def test_plugins_follow_kind(self):
        r = switch.plan(CONFIG, "docs", [], [])
        self.assertEqual((r["plugins_on"], r["plugins_off"]), ([], ["github@x"]))
        calls = []
        def fake(action, name):
            calls.append((action, name))
            return "boom"
        with tempfile.TemporaryDirectory() as d:
            switch.apply(r, Path(d), plugin=fake)
        self.assertEqual(calls, [("disable", "github@x")])
        self.assertEqual(r["plugin_errors"], {"github@x": "boom"})
        r = switch.plan(CONFIG, "coding", [], [])
        self.assertEqual((r["plugins_on"], r["plugins_off"]), (["github@x"], []))

    def test_apply_writes_synced_plugins_to_settings(self):
        config = {"kinds": {"docs": {"app_plugins": {"on": ["microsoft-docs"], "off": ["data"]}}, "coding": {}}}
        r = switch.plan(config, "docs", [], [])
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "settings.json").write_text(json.dumps({"model": "x", "enabledPlugins": {"keep@m": True}}))
            switch.apply(r, Path(d), plugin=lambda a, n: None)
            got = json.loads((Path(d) / "settings.json").read_text())
        self.assertEqual(got["model"], "x")
        self.assertEqual(got["enabledPlugins"], {"keep@m": True, "data@synced": False, "microsoft-docs@synced": True})

    def test_stale_installed_pick_goes_off(self):
        config = dict(CONFIG, installed=["old-pick", "code-review", "find-skills"])
        r = switch.plan(config, "coding", ["old-pick", "code-review", "find-skills"], [])
        self.assertEqual(r["skills_off"], ["old-pick"])

    def test_unknown_kind(self):
        with self.assertRaises(KeyError):
            switch.plan(CONFIG, "design", [], [])

    def test_apply_moves_folders(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            for name in ["code-review", "shared"]:
                (home / "skills" / name).mkdir(parents=True)
            (home / "skills-off" / "tech-writing").mkdir(parents=True)
            (home / "toolkit.json").write_text(json.dumps(CONFIG))
            switch.claude_plugin, real = (lambda a, n: None), switch.claude_plugin
            try:
                self.assertEqual(switch.main(["docs", "--apply", "--home", d]), 0)
            finally:
                switch.claude_plugin = real
            self.assertEqual(sorted(p.name for p in (home / "skills").iterdir()), ["shared", "tech-writing"])
            self.assertEqual([p.name for p in (home / "skills-off").iterdir()], ["code-review"])
            self.assertEqual((home / "mode").read_text().strip(), "docs")

    def test_mode_file_has_languages(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            (home / "skills").mkdir()
            (home / "toolkit.json").write_text(json.dumps(CONFIG))
            switch.claude_plugin, real = (lambda a, n: None), switch.claude_plugin
            try:
                switch.main(["coding", "--apply", "--home", d, "--lang", "Python/FastAPI", "--lang", "Go/Gin"])
                self.assertEqual((home / "mode").read_text(), "coding\nPython/FastAPI, Go/Gin\n")
                switch.main(["docs", "--apply", "--home", d])
                self.assertEqual((home / "mode").read_text(), "docs\n")
            finally:
                switch.claude_plugin = real

    def test_missing_config_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(switch.main(["coding", "--home", d]), 2)

    def test_dry_run_moves_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            (home / "skills" / "code-review").mkdir(parents=True)
            (home / "toolkit.json").write_text(json.dumps(CONFIG))
            switch.main(["docs", "--home", d])
            self.assertTrue((home / "skills" / "code-review").is_dir())
            self.assertFalse((home / "mode").exists())


if __name__ == "__main__":
    unittest.main()
