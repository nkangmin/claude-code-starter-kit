"""skills/data/data_profile.py: formats, masking, bounds, bad input, read-only sqlite."""
import contextlib
import importlib.util
import io
import json
import os
import sqlite3
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC = importlib.util.spec_from_file_location(
    "data_profile", os.path.join(REPO, "templates", "basic", ".claude", "skills", "data", "data_profile.py"))
dp = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dp)


class ProfileTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, name, data):
        path = os.path.join(self.tmp.name, name)
        with open(path, "wb") as handle:
            handle.write(data.encode("utf-8") if isinstance(data, str) else data)
        return path

    def run_main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = dp.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def profile(self, name, data, *argv):
        code, out, err = self.run_main(self.write(name, data), "--json", *argv)
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def test_csv_bom_types_ragged_and_money(self):
        result = self.profile("a.csv", "﻿id,price,zip\n1,0.10,007\n2,0.20,010\n3,,\n4,0.20,1,extra\n")
        self.assertEqual(result["rows"], 4)
        ident, price, zipcode = result["columns"]
        self.assertEqual((ident["name"], ident["type"]), ("id", "int"))
        self.assertEqual(price["nulls"], 1)
        self.assertEqual(price["numeric"], {"min": "0.10", "median": "0.20", "max": "0.20",
                                            "median_approximate": False})
        self.assertEqual(price["top"][0], ["0.20", 2])
        self.assertEqual(zipcode["type"], "mixed")
        self.assertIn("ragged", result["notes"][0])

    def test_float_artefacts(self):
        result = self.profile("a.json", json.dumps([{"v": 0.1}, {"v": 0.2}]))
        self.assertEqual(result["columns"][0]["numeric"]["median"], "0.15")
        self.assertEqual(dp.clean(0.1 + 0.2), "0.3")

    def test_secrets_are_masked_in_text_and_json(self):
        data = ('user_email,api_key,note,ssn\nbob@example.com,12345,contact amy@corp.io,123456789\n'
                'x,y,ghp_abcdefghijklmnop1234,1\n')
        path = self.write("s.csv", data)
        for extra in ([], ["--json"]):
            code, out, _ = self.run_main(path, *extra)
            self.assertEqual(code, 0)
            for secret in ("bob@", "12345", "amy@", "ghp_"):
                self.assertNotIn(secret, out)

    def test_card_account_and_phone_columns_are_masked(self):
        names = ("card", "cc_number", "iban", "acct", "accountNo", "phone")
        data = ",".join(names) + "\n" + ",".join("987654%d" % i for i in range(len(names))) + "\n"
        code, out, _ = self.run_main(self.write("p.csv", data), "--json")
        self.assertEqual(code, 0)
        self.assertNotIn("987654", out)
        for name in ("accuracy", "success", "accepted"):
            self.assertIsNone(dp.SECRET_NAME.search(name), name)

    def test_card_numbers_are_masked_anywhere(self):
        cards = ("4111111111111111", "4111 1111 1111 1111", "5500-0000-0000-0004", "378282246310005")
        rows = [{"n": int(cards[0]), "t": "paid with %s ok" % card, "u": "%s 12/29" % card} for card in cards]
        rows.append({cards[0]: 1})
        path = self.write("c.json", json.dumps(rows))
        for extra in ([], ["--json"]):
            code, out, _ = self.run_main(path, *extra)
            self.assertEqual(code, 0)
            for card in cards:
                self.assertNotIn(card, out)
        self.assertEqual(dp.clean("1234567890123456"), "1234567890123456")  # fails the Luhn check

    def wal_database(self, name):
        path = os.path.join(self.tmp.name, name)
        db = sqlite3.connect(path)
        db.execute("PRAGMA journal_mode=wal")
        db.execute("CREATE TABLE t (x)")
        db.execute("INSERT INTO t VALUES (1)")
        db.commit()
        return path, db

    def test_sqlite_wal_creates_nothing(self):
        path, db = self.wal_database("w.db")
        db.close()
        before = sorted(os.listdir(self.tmp.name))  # Apple's SQLite keeps -wal/-shm after close
        self.assertIn("w.db", before)
        self.assertTrue(set(before) <= {"w.db", "w.db-wal", "w.db-shm"}, before)
        code, out, err = self.run_main(path)
        self.assertEqual(code, 0, err)
        self.assertIn("rows: 1", out)
        self.assertEqual(sorted(os.listdir(self.tmp.name)), before)

    def test_sqlite_wal_without_shm_is_refused(self):
        path, db = self.wal_database("w.db")
        with tempfile.TemporaryDirectory() as other:
            for suffix in ("", "-wal"):
                with open(path + suffix, "rb") as source, open(os.path.join(other, "c.db" + suffix), "wb") as copy:
                    copy.write(source.read())
            db.close()
            code, _, err = self.run_main(os.path.join(other, "c.db"))
            self.assertEqual(code, 2)
            self.assertIn("-wal", err)
            self.assertEqual(sorted(os.listdir(other)), ["c.db", "c.db-wal"])

    def test_nested_values_and_control_chars(self):
        path = self.write("a.jsonl", '{"o": {"password": "hunter2"}, "t": "a\\u001b[31mb\\nc"}\nnot json\n')
        code, out, _ = self.run_main(path)
        self.assertEqual(code, 0)
        self.assertNotIn("hunter2", out)
        self.assertNotIn("\x1b", out)
        self.assertIn("1 unreadable rows", out)

    def test_wide_output_is_short(self):
        names = ["c%d" % i for i in range(100)]
        data = ",".join(names) + "\n" + (",".join("1" for _ in names) + "\n") * 5
        code, out, _ = self.run_main(self.write("w.tsv", data.replace(",", "\t")))
        self.assertEqual(code, 0)
        self.assertLess(len(out.splitlines()), 40)
        self.assertIn("80 more columns omitted", out)

    def test_bounds_are_reported(self):
        data = "n\n" + "".join("%d\n" % i for i in range(dp.RESERVOIR + 10))
        column = self.profile("b.csv", data)["columns"][0]
        self.assertEqual(column["distinct"], dp.DISTINCT_CAP)
        self.assertTrue(column["distinct_capped"])
        self.assertTrue(column["numeric"]["median_approximate"])

    def test_empty_and_non_utf8(self):
        for name in ("e.csv", "e.jsonl", "e.json", "e.db"):
            code, _, err = self.run_main(self.write(name, b""))
            self.assertEqual(code, 0, err)
        code, out, _ = self.run_main(self.write("n.csv", b"a\n\xff\xfe\n"))
        self.assertEqual(code, 0)
        self.assertIn("non-UTF-8", out)

    def test_delimiter(self):
        result = self.profile("d.csv", "a;b\n1;2\n", "--delimiter", ";")
        self.assertEqual(result["column_count"], 2)

    def test_bad_input_exits_2(self):
        cases = [("a.json", '{"a": 1}'), ("b.json", "[1,"), ("a.txt", "x"), ("a.db", "not a database" * 100),
                 ("a.jsonl", "[1]\n")]
        for name, data in cases:
            self.assertEqual(self.run_main(self.write(name, data))[0], 2, name)
        self.assertEqual(self.run_main(os.path.join(self.tmp.name, "missing.csv"))[0], 2)
        self.assertEqual(self.run_main(self.write("c.csv", "a\n"), "--delimiter", "ab")[0], 2)

    def test_json_size_cap(self):
        path = self.write("big.json", "[]")
        old, dp.JSON_CAP = dp.JSON_CAP, 1
        self.addCleanup(setattr, dp, "JSON_CAP", old)
        code, _, err = self.run_main(path)
        self.assertEqual(code, 2)
        self.assertIn("jsonl", err)

    def test_sqlite_read_only_odd_path_and_names(self):
        path = os.path.join(self.tmp.name, "my data #1 %20.db")
        db = sqlite3.connect(path)
        db.execute('CREATE TABLE "we""ird t" ("a b" REAL, token TEXT)')
        db.execute('INSERT INTO "we""ird t" VALUES (0.1, "abc"), (NULL, "def")')
        db.execute("CREATE TABLE other (x)")
        db.commit()
        db.close()
        with open(path, "rb") as handle:
            before = handle.read()
        code, out, err = self.run_main(path)
        self.assertEqual(code, 0, err)
        self.assertIn('we"ird t: 2 rows, 2 columns', out)
        code, out, err = self.run_main(path, "--table", 'we"ird t')
        self.assertEqual(code, 0, err)
        self.assertIn("rows: 2", out)
        self.assertNotIn("abc", out)
        self.assertEqual(self.run_main(path, "--table", "nope")[0], 2)
        with open(path, "rb") as handle:
            self.assertEqual(handle.read(), before)
        self.assertEqual(os.listdir(self.tmp.name), [os.path.basename(path)])


if __name__ == "__main__":
    unittest.main()
