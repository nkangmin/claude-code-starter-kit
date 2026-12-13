"""directory/ is the Markdown-only edition listed in the Claude directory."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LITE, FULL = ROOT / "directory", ROOT / "setup"


class DirectoryEdition(unittest.TestCase):
    def test_only_data_files(self):
        extra = [p.name for p in LITE.rglob("*") if p.is_file()
                 and p.suffix not in (".md", ".json", ".png") and p.name not in ("LICENSE", ".DS_Store")]
        self.assertEqual(extra, [])
        self.assertFalse((LITE / "hooks").exists())

    def test_manifest_follows_full_kit(self):
        lite, full = (json.loads((d / ".claude-plugin/plugin.json").read_text("utf-8")) for d in (LITE, FULL))
        self.assertEqual(lite["version"], full["version"])
        self.assertNotIn("network", lite)

    def test_copies_match_full_kit(self):
        names = [f"agents/{p.name}" for p in (FULL / "agents").glob("*.md")]
        names += [f"skills/{s}/SKILL.md" for s in ("handoff", "safe-ask", "kit-init", "orchestrate")]
        for name in names:
            want = (FULL / name).read_text("utf-8").replace("starter-kit:", "starter-kit-lite:")
            want = want.replace(" or PLAYBOOK_COACH=1)", ")")
            self.assertEqual((LITE / name).read_text("utf-8"), want, name)


if __name__ == "__main__":
    unittest.main()
