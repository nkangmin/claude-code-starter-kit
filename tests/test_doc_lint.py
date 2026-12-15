"""doc_lint: structure, links, anchors, placeholders, glossary, limits."""
import contextlib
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
    "doc_lint", ROOT / "templates" / "basic" / ".claude" / "skills" / "document" / "doc_lint.py")
doc_lint = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(doc_lint)


class DocLint(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)

    def write(self, name, content):
        path = self.dir / name
        path.write_text(content, encoding="utf-8")
        return str(path)

    def run_tool(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = doc_lint.main(list(args))
        return code, out.getvalue()

    def test_clean_document(self):
        self.write("other.md", "# 설치 방법 (Windows)\n\n## Run `a_b` now!\n## Twice\n### x\n## Twice 2\n")
        path = self.write("a.md", "---\nk: v\n---\n# Top\n\n[k](other.md#설치-방법-windows) [c](other.md#run-a_b-now)\n"
                          "[e](#top) <https://example.com> <a@b.co> <br/> <details>\n"
                          "[w](http://x.invalid/no) [m](mailto:a@b.co)\n"
                          "`[no](missing.md) TODO <slot>`\n\n````\n```\n# TODO [x](nope)\n````\n~~~\n???\n~~~~\n")
        self.assertEqual(self.run_tool(path), (0, "1 files, 17 lines, %d words, %d chars, 0 findings\n" % (
            len(Path(path).read_text(encoding="utf-8").split()), len(Path(path).read_text(encoding="utf-8")))))

    def test_findings(self):
        path = self.write("a.md", "# A\n### Deep\n## Same\n## Same\n[x](gone.md) [y](#nope) [z](#same-1) [r]\n"
                          "[r]: gone2.md\nTODO TBD ??? <project name> <프로젝트명>\n~~~\nopen\n")
        code, out = self.run_tool(path, "--json")
        self.assertEqual(code, 1)
        found = [(f["line"], f["message"]) for f in json.loads(out)["findings"]]
        self.assertEqual(found, [
            (2, "skipped heading level: h1 to h3"), (4, "duplicate sibling heading: Same"),
            (5, "broken link: gone.md"), (5, "broken anchor: #nope"), (6, "broken link: gone2.md"),
            (7, "placeholder: TODO"), (7, "placeholder: TBD"), (7, "placeholder: ???"),
            (7, "placeholder: <project name>"), (7, "placeholder: <프로젝트명>"), (8, "unclosed code fence")])

    def test_glossary_and_max_chars(self):
        glossary = self.write("g.cfg", "# terms\nGitHub: Github, git hub\n로그인: 로그 인\n")
        path = self.write("a.txt", "GitHub and Github.\n로그 인을 하고 [l](https://github.com) `Github`\n")
        code, out = self.run_tool(path, "--glossary", glossary, "--max-chars", "5")
        self.assertEqual(code, 1)
        self.assertIn("a.txt:1 glossary: use 'GitHub' instead of 'Github'", out)
        self.assertIn("a.txt:2 glossary: use '로그인' instead of '로그 인'", out)
        self.assertIn("too long", out)
        self.assertIn("3 findings", out)

    def test_output_is_capped_and_folders_work(self):
        self.write("a.md", "TODO\n" * 40)
        code, out = self.run_tool(str(self.dir))
        lines = out.splitlines()
        self.assertEqual((code, len(lines), lines[-1]), (1, 25, "... 17 more omitted"))

    def test_bad_input(self):
        path = self.write("a.md", "x\n")
        self.assertEqual(self.run_tool(str(self.dir / "none.md"))[0], 2)
        self.assertEqual(self.run_tool(path, "--glossary", self.write("g.cfg", "broken\n"))[0], 2)
        (self.dir / "bin.md").write_bytes(b"\xff\xfe\xfa")
        self.assertEqual(self.run_tool(str(self.dir / "bin.md"))[0], 2)


if __name__ == "__main__":
    unittest.main()
