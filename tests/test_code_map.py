"""code_map: symbol ranges, redaction, skipped files, output cap and --changed."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "templates/basic/.claude/skills/coding/code_map.py"


def run(cwd, *args):
    done = subprocess.run([sys.executable, "-B", str(SCRIPT), *args], cwd=str(cwd), capture_output=True)
    return done.returncode, done.stdout.decode("utf-8"), done.stderr.decode("utf-8", "replace")


class Base(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


class Outline(Base):
    def test_python_ranges_and_redaction(self):
        self.write("a.py", "import os\nfrom x.y import z\n\n\nclass A(Base):\n"
                           "    def f(self, key='sk-secret', n: int = 4242) -> 'T':\n        return 1\n\n"
                           "@dec('tok')\nasync def g(*, token=\"hunter2\"):\n    pass\n")
        code, out, _ = run(self.root)
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines(), [
            "a.py:1-2 imports os, x.y",
            "a.py:5-7 class A(Base)",
            "a.py:6-7 method A.f(self, key=..., n: int=...) -> ...",
            "a.py:9-11 function g(*, token=...)",
        ])

    def test_syntax_error_falls_back_to_regex(self):
        self.write("bad.py", "class A:\n    def f(self, k='sk-secret'):\n        return (\n\ndef g(p='open-secret\n")
        out = run(self.root)[1]
        self.assertIn("approximate", out)
        self.assertIn("bad.py:1-3 class class A", out)
        self.assertIn("bad.py:2-3 function def f(self, k=...)", out)
        self.assertNotIn("secret", out)

    def test_regex_languages(self):
        self.write("a.ts", "export class S {\n  async load(id: string = 'sk-secret') {\n    if (id) {\n    }\n  }\n}\n"
                           "export const h = async (a = 'pw-secret') => {\n  return `}`;\n};\n"
                           "const n = (1 + 2);\n")
        self.write("b.go", 'func (s *S) Run(x int) error {\n\treturn nil\n}\n')
        self.write("c.rs", "pub fn pick<'a>(v: &'a str) -> &'a str {\n    v\n}\n")
        self.write("D.java", 'public class D {\n    @Override\n    public String name()\n    {\n'
                             '        return "x";\n    }\n}\n')
        out = run(self.root)[1]
        for expected in ("a.ts:1-6 class export class S", "a.ts:2-5 method async load(id: string =...)",
                         "a.ts:7-9 function h async (a =...)", "b.go:1-3 function func (s *S) Run(x int) error",
                         "c.rs:1-3 function pub fn pick<'a>(v: &'a str)", "D.java:1-7 class public class D",
                         "D.java:3-6 method public String name()"):
            self.assertIn(expected, out)
        self.assertNotIn("secret", out)
        self.assertNotIn("const n", out)

    def test_skips_and_output_cap(self):
        for name in ("node_modules/x.js", "build/y.py", ".env.py"):
            self.write(name, "def hidden():\n    pass\nfunction hidden() {}\n")
        self.write("big.py", "def big():\n    pass\n" + "#" * 1_000_001)
        for i in range(3):
            self.write("m%d.py" % i, "def a():\n    pass\ndef b():\n    pass\n")
        out = run(self.root, "--max-lines", "4")[1].splitlines()
        self.assertEqual(len(out), 4)
        self.assertEqual(out[-1], "... omitted 3 symbols in 2 files")
        full = run(self.root)[1]
        self.assertNotIn("hidden", full)
        self.assertNotIn("big", full)

    def test_missing_path(self):
        self.assertEqual(run(self.root, "nope")[0], 2)


@unittest.skipUnless(shutil.which("git"), "git missing")
class Changed(Base):
    def git(self, *args):
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                       check=True, capture_output=True)

    def test_changed_from_subfolder_with_non_ascii_names(self):
        self.git("init", "-q")
        self.write("sub/old.py", "def old():\n    pass\n")
        self.write("same.py", "def same():\n    pass\n")
        self.write("한글.py", "def one():\n    pass\n")
        self.git("add", ".")
        self.git("commit", "-qm", "init")
        self.write("한글.py", "def two():\n    pass\n")
        self.write("새 파일.py", "def fresh():\n    pass\n")
        code, out, err = run(self.root / "sub", "--changed")
        self.assertEqual(code, 0, err)
        self.assertIn("../한글.py:1-2 function two()", out)
        self.assertIn("../새 파일.py:1-2 function fresh()", out)
        self.assertNotIn("same", out)
        self.assertNotIn("old", out)

    def test_changed_leaves_the_index_alone(self):
        self.git("init", "-q")
        self.write("a.py", "def a():\n    pass\n")
        self.git("add", ".")
        self.git("commit", "-qm", "init")
        os.utime(self.root / "a.py", (1_000_000_000, 1_000_000_000))  # same content, stale stat
        index = self.root / ".git" / "index"
        before = index.read_bytes()
        self.assertEqual(run(self.root, "--changed")[0], 0)
        self.assertEqual(index.read_bytes(), before)

    def test_not_a_repository(self):
        if subprocess.run(["git", "-C", str(self.root), "rev-parse"], capture_output=True).returncode == 0:
            self.skipTest("temp dir is inside a repository")
        code, _, err = run(self.root, "--changed")
        self.assertEqual(code, 2)
        self.assertIn("git repository", err)


if __name__ == "__main__":
    unittest.main()
