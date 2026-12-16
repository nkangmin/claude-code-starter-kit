"""Trust gate for pitfalls notes, per-project log scan, edit scope from a subfolder, doctor imports."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
for folder in (ROOT, ROOT / "tools", ROOT / "setup" / "hooks"):
    sys.path.insert(0, str(folder))
import doctor  # noqa: E402
import install  # noqa: E402
import pitfalls  # noqa: E402
import workbench_compact as compact  # noqa: E402

HOOKS = ROOT / "setup" / "hooks"
OWN = ("WORKBENCH_READONLY", "WORKBENCH_OWNED_FILES", "WORKBENCH_DISABLED_HOOKS", "CLAUDE_PROJECT_DIR",
       "WORKBENCH_FORCE_RULES", "WORKBENCH_COACH")


def temp(case):
    folder = tempfile.TemporaryDirectory()
    case.addCleanup(folder.cleanup)
    return Path(folder.name).resolve()


def link_folder(case, target, path):
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(target), str(path))
        case.addCleanup(os.rmdir, str(path))
    else:
        os.symlink(str(target), str(path))


def trust(config, *folders, value=True):
    (config / ".claude.json").write_text(json.dumps(
        {"projects": {f.as_posix(): {"hasTrustDialogAccepted": value} for f in folders}}), encoding="utf-8")


def run_hook(name, data, **env):
    clean = {k: v for k, v in os.environ.items() if k not in OWN}
    clean.update(env)
    return subprocess.run([sys.executable, str(HOOKS / name)], env=clean, capture_output=True, check=True,
                          input=json.dumps(data).encode()).stdout.decode("utf-8")


class Trust(unittest.TestCase):
    def setUp(self):
        base = temp(self)
        self.config, self.project = base / "config", base / "work" / "project"
        self.config.mkdir()
        (self.project / ".claude").mkdir(parents=True)
        self.notes = self.project / ".claude" / "pitfalls.md"
        self.notes.write_text("PLANTED NOTE", encoding="utf-8")
        env = mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.config)})
        env.start()
        self.addCleanup(env.stop)

    def read(self, folder=None):
        return compact.pitfalls(str(folder or self.project))

    def test_only_a_trusted_project_or_parent(self):
        self.assertIsNone(self.read())  # no config file
        trust(self.config, self.project, value=False)
        self.assertIsNone(self.read())
        trust(self.config, self.project.parent.parent / "other", Path(str(self.project) + "2"))
        self.assertIsNone(self.read())
        for folder in (self.project, self.project.parent):
            trust(self.config, folder)
            self.assertIn("PLANTED NOTE", self.read())

    def test_hooks_are_silent_until_trusted(self):
        env = {"CLAUDE_CONFIG_DIR": str(self.config)}
        for name, source in (("workbench_session.py", "startup"), ("workbench_compact.py", "compact")):
            data = {"cwd": str(self.project), "source": source}
            trust(self.config, self.project, value=False)
            self.assertNotIn("PLANTED", run_hook(name, data, **env), name)
            trust(self.config, self.project)
            self.assertIn("PLANTED", run_hook(name, data, **env), name)

    def test_a_config_folder_the_project_controls_is_not_believed(self):
        forged = self.project / "forged"
        forged.mkdir()
        trust(forged, self.project)
        for value in (str(forged), "forged"):
            with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": value}):
                self.assertIsNone(self.read(), value)

    def test_hardlinked_notes_are_refused(self):
        trust(self.config, self.project)
        os.link(self.notes, self.config / "second-name")
        self.assertIsNone(self.read())

    def test_claude_folder_linked_out_of_a_trusted_project_is_refused(self):
        other = self.project.parent / "other"
        other.mkdir()
        trust(self.config, self.project.parent)
        link_folder(self, self.project / ".claude", other / ".claude")
        self.assertIsNone(self.read(other))
        self.assertIsNotNone(self.read())


class ProjectScan(unittest.TestCase):
    def setUp(self):
        base = temp(self)
        self.logs, self.repo, self.twin = base / "logs", base / "repo", base / "repo2"
        for folder in (self.logs, self.repo / ".git", self.repo / "sub", self.twin / ".git"):
            folder.mkdir(parents=True)

        def fail(cwd, command, uid):
            extra = {"cwd": str(cwd)} if cwd else {}
            return [dict({"type": "assistant", "uuid": "a" + uid, "message": {"content": [
                {"type": "tool_use", "id": uid, "name": "Bash", "input": {"command": command}}]}}, **extra),
                dict({"type": "user", "uuid": "r" + uid, "message": {"content": [
                    {"type": "tool_result", "tool_use_id": uid, "content": "x", "is_error": True}]}}, **extra)]

        rows = []
        for n in range(3):
            rows += fail(self.repo, "npm test", "a%d" % n)
            rows += fail(self.repo / "sub", "git push", "b%d" % n)
            rows += fail(self.twin, "cargo build", "c%d" % n)
            rows += fail(None, "go test", "d%d" % n)
        (self.logs / "mixed.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")

    def run_tool(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(pitfalls.main(["--root", str(self.logs), *map(str, args)]), 0)
        return out.getvalue()

    def shapes(self, text):
        return {s for s in ("npm test", "git push", "cargo build", "go test") if "`%s`" % s in text}

    def test_project_keeps_only_its_own_entries(self):
        self.assertEqual(self.shapes(self.run_tool("--project", self.repo)), {"npm test", "git push"})
        self.assertEqual(self.shapes(self.run_tool("--project", self.twin)), {"cargo build"})
        self.assertEqual(self.shapes(self.run_tool("--project", self.repo / "sub")), {"git push"})
        self.assertEqual(len(self.shapes(self.run_tool())), 4)

    def test_out_inside_a_repository_defaults_to_it(self):
        for name, expected in ((self.repo / ".claude" / "pitfalls.md", {"npm test", "git push"}),
                               (self.twin / "notes.md", {"cargo build"})):
            self.run_tool("--out", name)
            self.assertEqual(self.shapes(name.read_text(encoding="utf-8")), expected)
        name = self.repo / ".claude" / "all.md"
        self.run_tool("--out", name, "--all-projects")
        self.assertEqual(len(self.shapes(name.read_text(encoding="utf-8"))), 4)


class ScopeFromSubfolder(unittest.TestCase):
    def setUp(self):
        self.base = temp(self)
        self.root = self.base / "project"
        for folder in (".git", ".claude", "src/deep"):
            (self.root / folder).mkdir(parents=True)
        self.scope({"allow": ["src/**"]})

    def scope(self, content):
        (self.root / ".claude" / "edit-scope.json").write_text(json.dumps(content), encoding="utf-8")

    def denied(self, path, cwd):
        data = {"tool_name": "Edit", "cwd": str(cwd), "tool_input": {"file_path": str(path)}}
        return bool(run_hook("workbench_edit_guard.py", data))

    def test_scope_is_found_above_cwd_and_relative_to_its_root(self):
        cwd = self.root / "src" / "deep"
        self.assertFalse(self.denied("a.py", cwd))
        self.assertFalse(self.denied("../a.py", cwd))
        self.assertTrue(self.denied("../../a.py", cwd))
        for path in (self.root / ".claude" / "edit-scope.json", self.root / ".claude" / "settings.json",
                     "../../.claude/settings.local.json",
                     ".claude/edit-scope.json", ".claude/settings.json"):
            self.assertTrue(self.denied(path, cwd), path)

    def test_search_stops_at_the_git_root(self):
        inner = self.root / "src" / "inner"
        (inner / ".git").mkdir(parents=True)
        self.assertFalse(self.denied("anything.py", inner))


class DoctorImports(unittest.TestCase):
    def test_imported_hooks_count_as_used(self):
        found = doctor.needed(["workbench_session.py"])
        self.assertLessEqual({"workbench_compact.py", "workbench_state.py", "workbench_trim_tests.py"}, found)
        self.assertLessEqual(doctor.needed(install.HOOKS), set(install.HOOKS))

    def test_missing_library_fails_and_uninstall_removes_the_new_hooks(self):
        claude, project = temp(self), temp(self)
        with contextlib.redirect_stdout(io.StringIO()):
            install.main(["--claude-dir", str(claude), "--apply"])
            names = ("workbench_state.py", "workbench_edit_guard.py")
            self.assertTrue(all((claude / "hooks" / n).is_file() for n in names))
            self.assertIn("workbench_dispatch.py", (claude / "settings.json").read_text(encoding="utf-8"))
            self.assertEqual(install.main(["--claude-dir", str(claude), "--check"]), 0)
            (claude / "hooks" / "workbench_state.py").unlink()
            self.assertEqual(install.main(["--claude-dir", str(claude), "--check"]), 1)
            failed = [r["message"] for r in doctor.diagnose(claude, project) if r["level"] == "FAIL"]
            self.assertIn("hooks/workbench_state.py is missing", failed)
            install.main(["--claude-dir", str(claude), "--uninstall"])
        self.assertFalse(any((claude / "hooks" / n).exists() for n in names))


if __name__ == "__main__":
    unittest.main()
