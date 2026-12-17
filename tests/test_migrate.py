import contextlib
import shutil
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import install  # noqa: E402

OLD = install.OLD


class Old(unittest.TestCase):
    _fresh = None
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "claude"
        cache = Old._fresh
        if cache is None:  # one real install, copied for each test
            self.run_install("--apply", "--agents", "--lang", "en")
            Old._fresh = Path(tempfile.mkdtemp())
            shutil.copytree(self.root, Old._fresh / "claude")
            import atexit
            atexit.register(shutil.rmtree, str(Old._fresh), True)
        else:
            shutil.copytree(cache / "claude", self.root)
        self.to_old_layout()

    def run_install(self, *args):
        """install.main in this process (a new Python costs 0.6s on Windows); same result shape as subprocess.run."""
        saved = os.environ.copy()
        out, err = io.StringIO(), io.StringIO()
        code = 0
        try:
            for k in list(os.environ):
                if k.startswith(("WORKBENCH_", OLD.upper() + "_")):
                    del os.environ[k]
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                try:
                    code = install.main([*args, "--claude-dir", str(self.root)]) or 0
                except SystemExit as exc:
                    code = exc.code or 0
        finally:
            os.environ.clear()
            os.environ.update(saved)
        return subprocess.CompletedProcess(args, code, out.getvalue(), err.getvalue())

    def run_cli(self, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("WORKBENCH_", OLD.upper() + "_"))}
        env["PYTHONUTF8"] = "1"
        return subprocess.run([sys.executable, str(ROOT / "install.py"), *args, "--claude-dir", str(self.root)],
                              capture_output=True, text=True, encoding="utf-8", env=env, stdin=subprocess.DEVNULL)

    def to_old_layout(self):
        """Turn a fresh install into what the kit left behind under its old name."""
        def old(text):
            return text.replace("workbench", OLD).replace("WORKBENCH", OLD.upper())
        for path in sorted((self.root / "hooks").glob("workbench_*.py")):
            path.rename(path.with_name(old(path.name)))
        for name in ("settings.json", "CLAUDE.md", "workbench-manifest.json"):
            path = self.root / name
            path.write_text(old(path.read_text(encoding="utf-8")), encoding="utf-8")
        (self.root / "workbench-manifest.json").rename(self.root / install.OLD_MANIFEST)
        manifest = json.loads((self.root / install.OLD_MANIFEST).read_text(encoding="utf-8"))
        for path in (self.root / "hooks").glob("*.py"):
            manifest["files"][path.name] = install.digest(path)
        extra = self.root / "hooks" / (OLD + "_statusline.py")  # shipped once, not any more
        extra.write_text("print('%s')\n" % OLD, encoding="utf-8")
        manifest["files"][extra.name] = install.digest(extra)
        settings = json.loads((self.root / "settings.json").read_text(encoding="utf-8"))
        settings["statusLine"] = {"type": "command", "command": 'python3 "%s"' % extra.as_posix()}
        settings.setdefault("env", {})[OLD.upper() + "_COACH"] = "1"
        settings["hooks"]["Stop"] = [{"hooks": [{"type": "command", "command": 'python3 "/elsewhere/hooks/%s_stop.py"' % OLD}]}]
        (self.root / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
        (self.root / install.OLD_MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
        md = self.root / "CLAUDE.md"
        md.write_text(md.read_text(encoding="utf-8").replace(install.OLD_END, "my own line\n" + install.OLD_END), encoding="utf-8")
        (self.root / (OLD + "-state")).mkdir(exist_ok=True)
        (self.root / (OLD + "-state") / "keep.json").write_text("{}", encoding="utf-8")

    def snapshot(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}



class Migrate(Old):
    def test_dry_run_and_check_write_nothing(self):
        before = self.snapshot()
        self.assertEqual(self.run_install().returncode, 0)
        check = self.run_cli("--check")
        self.assertEqual(check.returncode, 1)
        self.assertIn("old name", check.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_apply_moves_everything_once(self):
        result = self.run_install("--apply")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        hooks = sorted(p.name for p in (self.root / "hooks").glob("*.py"))
        self.assertEqual(hooks, sorted(install.HOOKS + ["workbench_statusline.py"]))
        text = (self.root / "settings.json").read_text(encoding="utf-8")
        settings = json.loads(text)
        self.assertEqual(text.count(OLD), 1)  # only the hook that belongs to somebody else
        self.assertIn("/elsewhere/hooks/%s_stop.py" % OLD, text)
        self.assertIn("WORKBENCH_COACH", settings["env"])
        self.assertEqual(install.hook_problems(settings), [])
        md = (self.root / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("my own line", md)
        self.assertEqual(md.count(install.BEGIN), 1)
        self.assertNotIn(OLD, md)
        self.assertTrue((self.root / "workbench-state" / "keep.json").exists())
        self.assertFalse((self.root / install.OLD_MANIFEST).exists())
        self.assertEqual(len(list((self.root / "backups").glob("*/hooks/%s_statusline.py" % OLD))), 1)
        self.assertIn("nothing to change", self.run_install("--apply").stdout)

    def test_edited_old_hook_stays_but_is_not_run(self):
        edited = self.root / "hooks" / (OLD + "_guard.py")
        edited.write_text("# mine\n", encoding="utf-8")
        self.assertEqual(self.run_install("--apply").returncode, 0)
        self.assertEqual(edited.read_text(encoding="utf-8"), "# mine\n")
        self.assertNotIn(OLD + "_guard", (self.root / "settings.json").read_text(encoding="utf-8"))

    def test_uninstall_of_old_install(self):
        result = self.run_install("--uninstall")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual([p.name for p in (self.root / "hooks").glob("*.py")], ["workbench_statusline.py"])
        self.assertFalse((self.root / install.OLD_MANIFEST).exists())
        self.assertFalse((self.root / "workbench-manifest.json").exists())


class Recover(Old):
    def stopped(self, name):
        """Run --apply in process with install.<name> failing, as a stopped run would."""
        with mock.patch.object(install, name, side_effect=OSError("stopped")), \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaises(OSError):
            install.main(["--apply", "--claude-dir", str(self.root)])

    def assert_moved(self):
        result = self.run_install("--apply")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        manifest = json.loads((self.root / "workbench-manifest.json").read_text(encoding="utf-8"))
        self.assertLessEqual(set(install.HOOKS), set(manifest["files"]))
        self.assertFalse((self.root / install.OLD_MANIFEST).exists())
        self.assertEqual(sorted(p.name for p in (self.root / "hooks").glob("*.py")),
                         sorted(install.HOOKS + ["workbench_statusline.py"]))

    def test_stopped_before_the_manifest(self):
        self.stopped("write")
        self.assert_moved()

    def test_stopped_before_the_old_files_were_moved(self):
        self.stopped("apply_moves")
        self.assert_moved()

    def test_both_state_folders(self):
        new = self.root / "workbench-state"
        new.mkdir()
        (new / "new.json").write_text("{}", encoding="utf-8")
        self.assertEqual(self.run_install("--apply").returncode, 0)
        self.assertTrue((new / "keep.json").exists() and (new / "new.json").exists())
        self.assertFalse((self.root / (OLD + "-state")).exists())

    def test_new_name_already_taken(self):
        mine = self.root / "hooks" / "workbench_statusline.py"
        mine.write_text("# mine\n", encoding="utf-8")
        self.assertEqual(self.run_install("--apply").returncode, 0)
        self.assertEqual(mine.read_text(encoding="utf-8"), "# mine\n")
        self.assertIn(OLD + "_statusline.py", (self.root / "settings.json").read_text(encoding="utf-8"))

    def test_words_in_the_rules_block_are_not_rewritten(self):
        md = self.root / "CLAUDE.md"
        md.write_text(md.read_text(encoding="utf-8").replace("my own line", "my %s notes" % OLD), encoding="utf-8")
        self.assertEqual(self.run_install("--apply").returncode, 0)
        self.assertIn("my %s notes" % OLD, md.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
