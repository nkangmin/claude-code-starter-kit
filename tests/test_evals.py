"""Each eval task must be fair: the starting project fails its hidden test, the reference solution passes."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

EVALS = Path(__file__).resolve().parent.parent / "evals"


def passes(task_dir, with_solution):
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp) / "work"
        shutil.copytree(task_dir / "project", work)
        if with_solution:
            shutil.copytree(task_dir / "solution", work, dirs_exist_ok=True)
        shutil.copy(task_dir / "hidden_test.py", work / "tests" / "test_hidden.py")
        return subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=work,
                              capture_output=True).returncode == 0


class PluginRun(unittest.TestCase):
    def test_plugin_and_allow_reach_claude(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        from eval_run import claude_command
        command = claude_command("x", vanilla=True, plugin="/p", allow="Bash(python3 *)")
        self.assertEqual(command[command.index("--plugin-dir") + 1], "/p")
        self.assertEqual(command[command.index("--allowedTools") + 1], "Bash(python3 *)")
        self.assertNotIn("--plugin-dir", claude_command("x"))

    def test_session_rules_can_be_forced(self):
        hook = Path(__file__).resolve().parent.parent / "setup" / "hooks" / "playbook_session.py"
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "CLAUDE.md").write_text("<!-- playbook:begin -->", encoding="utf-8")
            env = dict(os.environ, CLAUDE_CONFIG_DIR=folder, PLAYBOOK_DISABLED_HOOKS="")
            for force, expected in (("", False), ("1", True)):
                out = subprocess.run([sys.executable, str(hook)], env=dict(env, PLAYBOOK_FORCE_RULES=force),
                                     capture_output=True).stdout
                self.assertEqual(b"Playbook rules" in out, expected)


class EvalTasks(unittest.TestCase):
    def test_tasks_are_fair(self):
        tasks = [json.loads(line) for line in (EVALS / "tasks.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertGreaterEqual(len(tasks), 4)
        for task in tasks:
            folder = EVALS / task["id"]
            self.assertEqual(task["dir"], task["id"] + "/project")
            self.assertFalse(passes(folder, False), task["id"] + " already passes")
            self.assertTrue(passes(folder, True), task["id"] + " solution fails")

    def test_multi_file_scenarios_need_several_files(self):
        """L2/L3 scenarios must be real multi-part work, and the prompt must not give the answer away."""
        lines = (EVALS / "scenarios.jsonl").read_text(encoding="utf-8").splitlines()
        tasks = {t["id"]: t for t in map(json.loads, lines)}
        for name in ("l2-checkout", "l3-reserve", "l3-refund"):
            solution = EVALS / name / "solution"
            files = [p for p in solution.glob("*.py")]
            self.assertGreaterEqual(len(files), 2, name)
            for path in files:  # every solved file is needed: without it the hidden test fails
                with tempfile.TemporaryDirectory() as temp:
                    partial = Path(temp) / name
                    shutil.copytree(EVALS / name, partial)
                    (partial / "solution" / path.name).unlink()
                    self.assertFalse(passes(partial, True), "%s passes without %s" % (name, path.name))
            self.assertNotIn("hidden", tasks[name]["prompt"].lower())

    def test_scenarios_are_fair(self):
        lines = (EVALS / "scenarios.jsonl").read_text(encoding="utf-8").splitlines()
        for task in map(json.loads, lines):
            folder = EVALS / task["id"]
            self.assertEqual(task["dir"], task["id"] + "/project")
            if task["id"] == "vague-request":  # passes only while nothing is edited
                with tempfile.TemporaryDirectory() as temp:
                    work = Path(temp) / "work"
                    shutil.copytree(folder / "project", work)
                    env = dict(os.environ, EVAL_DIR=str(EVALS))
                    check = lambda: subprocess.run([sys.executable, str(folder / "check.py")], cwd=work, env=env).returncode
                    self.assertEqual(check(), 0)
                    (work / "shop.py").write_text("changed")
                    self.assertEqual(check(), 1)
                continue
            self.assertFalse(passes(folder, False), task["id"] + " already passes")
            self.assertTrue(passes(folder, True), task["id"] + " solution fails")
