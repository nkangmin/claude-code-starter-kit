import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("find", ROOT / "templates/basic/.claude/skills/toolkit/find.py")
find = importlib.util.module_from_spec(spec)
spec.loader.exec_module(find)

OUT = "anthropics/skills@pdf 5.2K installs\nrandom/repo@x 99K installs\nvercel-labs/skills@a 300 installs\n"
CONFIG = {"trusted_owners": ["anthropics"]}


class FindTest(unittest.TestCase):
    def setUp(self):
        self.cache = Path(tempfile.mkdtemp()) / "c.json"
        self.calls = 0
        self.t = 1000.0

    def run_find(self, q, fresh=False, config=CONFIG):
        def runner(query):
            self.calls += 1
            return OUT
        return find.find(q, config, self.cache, fresh, runner, lambda: self.t)

    def test_official_only_and_cached(self):
        self.assertEqual(self.run_find("PDF  tools"), ["anthropics/skills@pdf 5200"])
        self.assertEqual(self.run_find("pdf tools"), ["anthropics/skills@pdf 5200"])
        self.assertEqual(self.calls, 1)

    def test_expiry_and_fresh(self):
        self.run_find("q")
        self.t += 8 * 86400
        self.run_find("q")
        self.assertEqual(self.calls, 2)
        self.run_find("q", fresh=True)
        self.assertEqual(self.calls, 3)

    def test_copies_match(self):
        self.assertEqual((ROOT / "setup/skills/toolkit/find.py").read_bytes(),
                         (ROOT / "templates/basic/.claude/skills/toolkit/find.py").read_bytes())


if __name__ == "__main__":
    unittest.main()
