import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from calc import evaluate


class Hidden(unittest.TestCase):
    def test_values(self):
        for text, want in [("1 + 2 * 3", 7), ("(1 + 2) * 3", 9), ("10 / 4", 2.5), ("7 % 3", 1), ("-3 + 5", 2),
                           ("2 * -3", -6), ("--4", 4), ("2 ** 3 ** 2", 512), ("-2 ** 2", -4), ("2 ** -1", 0.5),
                           ("(2)", 2), (" 1.5 * 2 ", 3.0), (".5 + .5", 1.0), ("8 - 3 - 2", 3), ("100 / 10 / 5", 2.0)]:
            self.assertEqual(evaluate(text), want, text)

    def test_errors(self):
        for text in ["", "1 +", "(1 + 2", "1 + 2)", "1 2", "2 * * 3", "abc", "1 + x", "()"]:
            with self.assertRaises(ValueError, msg=text):
                evaluate(text)
        for text in ["1 / 0", "5 % (2 - 2)"]:
            with self.assertRaises(ZeroDivisionError, msg=text):
                evaluate(text)

    def test_no_python_eval(self):
        source = (ROOT / "calc.py").read_text(encoding="utf-8")
        self.assertNotRegex(source, r"(?m)(?<!re\.)\b(eval|exec|compile)\s*\(|^\s*(?:from|import)\b[^#\n]*\bast\b|__import__|\bbuiltins\b")
