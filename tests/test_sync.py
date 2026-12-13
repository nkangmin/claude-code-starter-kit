"""setup/ (plugin) and templates/basic/.claude (installer source) must not drift apart."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SETUP, TEMPLATE = ROOT / "setup", ROOT / "templates" / "basic" / ".claude"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
import install  # noqa: E402

KEYS = ("STATUS:", "OWNED_FILES:", "FACTS/DIFF_SUMMARY:", "TEST_RESULT:", "OPEN_RISKS/NEXT:")


def files(base):
    return {p.relative_to(base).as_posix(): p.read_bytes() for folder in ("agents", "skills")
            for p in (base / folder).rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store"}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class Sync(unittest.TestCase):
    def test_setup_and_template_are_identical(self):
        plugin, template = files(SETUP), files(TEMPLATE)
        self.assertEqual(sorted(plugin), sorted(template))
        for name, content in plugin.items():
            with self.subTest(name):
                self.assertEqual(content, template[name])

    def test_installer_team_matches_setup(self):
        self.assertEqual(sorted(install.TEAM), sorted(files(SETUP)))

    def test_plugin_and_marketplace_agree(self):
        plugin = load(SETUP / ".claude-plugin" / "plugin.json")
        entry, _lite = load(ROOT / ".claude-plugin" / "marketplace.json")["plugins"]  # lite: test_directory.py
        self.assertRegex(plugin["version"], r"^\d+\.\d+\.\d+$")
        self.assertEqual(entry.get("version", plugin["version"]), plugin["version"])
        self.assertEqual((entry["name"], entry["description"]), (plugin["name"], plugin["description"]))
        self.assertEqual((ROOT / entry["source"]).resolve(), SETUP)

    def test_agents_have_frontmatter_and_handoff_keys(self):
        for path in (SETUP / "agents").glob("*.md"):
            with self.subTest(path.name):
                _, block, body = path.read_text(encoding="utf-8").split("---\n", 2)
                meta = dict(line.split(": ", 1) for line in block.strip().splitlines())
                self.assertLessEqual({"name", "description", "model", "maxTurns", "tools"}, set(meta))
                self.assertIn(meta.get("effort", "low"), ("low", "medium", "high", "xhigh", "max"))
                for key in KEYS:
                    self.assertIn("\n" + key, body)

    def test_handoff_skill_uses_the_same_keys(self):
        text = (SETUP / "skills" / "handoff" / "SKILL.md").read_text(encoding="utf-8")
        for key in KEYS:
            self.assertIn("\n" + key, text)

    def test_hugging_face_rules(self):
        def text(name):
            return (SETUP / name).read_text(encoding="utf-8")
        chief = text("agents/chief-orchestrator.md")
        block = chief[chief.index("**Hugging Face**"):chief.index("\nA brief is goal")]
        self.assertIn(block, text("skills/orchestrate/SKILL.md"))
        for level in ("L0", "L1", "L2", "L3"):
            self.assertIn("\n- %s:" % level, block)
        for name in ("agents/implementer.md", "agents/reviewer.md", "skills/hf-models/SKILL.md"):
            with self.subTest(name):
                self.assertIn("trust_remote_code", text(name))
                self.assertIn("HF_TOKEN", text(name))
        self.assertIn("trust_remote_code", text("agents/architect.md"))
        self.assertIn("/hf-models", text("agents/guide.md"))


if __name__ == "__main__":
    unittest.main()
