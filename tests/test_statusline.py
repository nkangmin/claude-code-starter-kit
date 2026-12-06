import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("sl", ROOT / "setup/hooks/playbook_statusline.py")
sl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sl)


class StatuslineMode(unittest.TestCase):
    def test_mode_shown(self):
        self.assertEqual(sl.line({"model": {"display_name": "M"}}, "coding"), "M | mode coding")

    def test_no_mode(self):
        self.assertEqual(sl.line({"model": {"display_name": "M"}}), "M")


if __name__ == "__main__":
    unittest.main()
