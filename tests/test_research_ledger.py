"""research_ledger: sources, URLs, dates, tiers, masking, exit codes."""
import contextlib
import datetime
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
SPEC = importlib.util.spec_from_file_location(
    "research_ledger", ROOT / "templates" / "basic" / ".claude" / "skills" / "research" / "research_ledger.py")
ledger = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ledger)
TODAY = datetime.date.today().isoformat()


class Ledger(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)

    def run_tool(self, name, content, *args):
        path = self.dir / name
        path.write_text(content, encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = ledger.main([str(path), "--json"] + list(args))
        return code, json.loads(out.getvalue()) if code != 2 else None

    def messages(self, result):
        return [(f["line"], f["message"]) for f in result["findings"]]

    def test_clean_markdown(self):
        code, result = self.run_tool("n.md", (
            "- before any heading\n# T\n- Is it fast?\n- Lead in:\n"
            "- A https://a.example.com/x (%s, primary)\n- B `src/a.py:12`\n  seen %s\n"
            "- C[^1]\n- D [doc][r]\n\n| claim | source |\n|---|---|\n| E | b.py:3 %s [secondary] |\n"
            "```\n- code\n```\n[^1]: Book, %s\n[r]: https://b.example.com %s\n") % ((TODAY,) * 5),
            "--max-age-days", "1")
        self.assertEqual((code, result["findings"], result["claims"]), (0, [], 5))
        self.assertEqual(result["tiers"], {"primary": 1, "secondary": 1, "unknown": 3})

    def test_markdown_findings(self):
        code, result = self.run_tool("n.md", (
            "# T\n- no source here\n- undefined [^9]\n- old https://a.example.com 2000-01-01\n"
            "- undated https://a.example.com/\n- broken https:/oops\n"
            "## Contradictions\n- X vs Y x.py:1 %s\n## Open questions\n- Why Z?\n") % TODAY,
            "--max-age-days", "30")
        self.assertEqual(code, 1)
        found = self.messages(result)
        for line, start in ((2, "no source"), (3, "no source"), (4, "source older than 30"),
                            (5, "source has no valid date"), (5, "duplicate URL (first at line 4)"),
                            (6, "no source"), (6, "malformed URL"), (8, "contradiction"), (10, "open question")):
            self.assertTrue(any(n == line and m.startswith(start) for n, m in found), (line, start, found))
        self.assertEqual(len(found), 9)

    def test_jsonl_and_masking(self):
        rows = [{"claim": "a", "source": "https://u:pw@a.example.com/?page=2&api_key=abc123", "date": TODAY,
                 "tier": "primary", "status": "conflicting"},
                {"claim": "b", "source": "https://u:pw@a.example.com/?page=2&api_key=abc123", "date": TODAY,
                 "tier": "rumor", "status": "open"},
                {"claim": "see https://c.example.com/?token=zzz", "source": "my memory", "date": TODAY,
                 "tier": "secondary", "status": "verified"}]
        code, result = self.run_tool("c.jsonl", "\n".join(map(json.dumps, rows)))
        self.assertEqual(code, 1)
        text = json.dumps(result)
        for secret in ("abc123", "zzz", "u:pw"):
            self.assertNotIn(secret, text)
        self.assertIn("page=2&api_key=***", text)
        self.assertEqual(result["tiers"], {"primary": 1, "secondary": 1, "unknown": 1})
        self.assertIn((2, "invalid or missing tier"), self.messages(result))
        self.assertTrue(any(m.startswith("no source") for _, m in self.messages(result)))

    def test_cap_and_bad_input(self):
        code, result = self.run_tool("n.md", "# T\n" + "- x\n" * 40)
        self.assertEqual((code, len(result["findings"]), result["omitted"]), (1, 30, 10))
        self.assertEqual(self.run_tool("c.jsonl", "{not json")[0], 2)
        self.assertEqual(self.run_tool("c.jsonl", '{"source": "a"}')[0], 2)
        self.assertEqual(self.run_tool("n.pdf", "x")[0], 2)


if __name__ == "__main__":
    unittest.main()
