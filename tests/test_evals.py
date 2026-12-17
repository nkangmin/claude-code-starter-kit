"""Each eval task must be fair: the starting project fails its hidden test, the reference solution passes."""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

EVALS = Path(__file__).resolve().parent.parent / "evals"


sys.path.insert(0, str(EVALS.parent / "tools"))
from eval_run import IGNORE, check_command, claude_command, run_check  # noqa: E402


def call_main(path, data, env):
    """Run path's main() in this process (stdin `data`, os.environ = env); returns stdout bytes. A crash raises.
    Same as running the file, minus a new Python start (0.5s+ each on Windows)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("_inproc_" + Path(path).stem, str(path))
    module = importlib.util.module_from_spec(spec)
    saved = sys.stdin, sys.stdout, sys.argv, os.environ.copy()
    sys.path.insert(0, str(Path(path).parent))
    out = io.BytesIO()
    try:
        os.environ.clear()
        os.environ.update(env)
        sys.stdin = io.TextIOWrapper(io.BytesIO(data), encoding="utf-8")
        sys.stdout = io.TextIOWrapper(out, encoding="utf-8", newline="\n", write_through=True)
        sys.argv = [str(path)]
        spec.loader.exec_module(module)
        if module.main():
            raise AssertionError("main() failed")
        sys.stdout.flush()
        return out.getvalue()
    finally:
        sys.stdin, sys.stdout, sys.argv = saved[:3]
        os.environ.clear()
        os.environ.update(saved[3])


def load(name):
    lines = (EVALS / name).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def native_env():
    """The checks must not depend on this test run's UTF-8 overrides."""
    clean = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
    return mock.patch.dict(os.environ, clean, clear=True)


def passes(task, with_solution, base=EVALS):
    """Runs the task's own check the way eval_run does."""
    folder = base / task["id"]
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp) / "work"
        shutil.copytree(folder / "project", work, ignore=IGNORE)
        if with_solution:
            shutil.copytree(folder / "solution", work, ignore=IGNORE, dirs_exist_ok=True)
        with native_env():
            check = run_check(dict(task, _base=str(base)), work)
    output = check.stdout + check.stderr
    if "--hidden-test" in task["check"] and b"Ran " not in output:  # a broken command is not a failed test
        raise AssertionError("%s: the tests never ran: %r" % (task["id"], output))
    return check.returncode == 0


class PluginRun(unittest.TestCase):
    def test_plugin_and_allow_reach_claude(self):
        command = claude_command("x", vanilla=True, plugin="/p", allow="Bash(python3 *)")
        self.assertEqual(command[command.index("--plugin-dir") + 1], "/p")
        self.assertEqual(command[command.index("--allowedTools") + 1], "Bash(python3 *)")
        self.assertNotIn("--plugin-dir", claude_command("x"))

    def test_session_rules_can_be_forced(self):
        hook = Path(__file__).resolve().parent.parent / "setup" / "hooks" / "workbench_session.py"
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "CLAUDE.md").write_text("<!-- workbench:begin -->", encoding="utf-8")
            env = dict(os.environ, CLAUDE_CONFIG_DIR=folder, WORKBENCH_DISABLED_HOOKS="")
            for force, expected in (("", False), ("1", True)):
                out = call_main(hook, b"", dict(env, WORKBENCH_FORCE_RULES=force))
                self.assertEqual(b"Workbench rules" in out, expected)


class Checks(unittest.TestCase):
    def test_placeholders_become_quoted_variables(self):
        check = "{python} {eval_dir}/a.py {x} ${HOME} {}"
        self.assertEqual(check_command(check, windows=True), '"%EVAL_PYTHON%" "%EVAL_DIR%"/a.py {x} ${HOME} {}')
        self.assertEqual(check_command(check, windows=False), '"$EVAL_PYTHON" "$EVAL_DIR"/a.py {x} ${HOME} {}')

    def test_paths_with_spaces_korean_and_shell_characters(self):
        task = load("tasks.jsonl")[0]
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp) / "평가 폴더 & (1) ^ $x"
            shutil.copytree(EVALS / task["id"], base / task["id"], ignore=IGNORE)
            self.assertFalse(passes(task, False, base))
            self.assertTrue(passes(task, True, base))

    def test_custom_check_keeps_working(self):
        variable = "%EVAL_DIR%" if os.name == "nt" else "$EVAL_DIR"
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / "flag file").write_text("x")
            for name, expected in (("flag file", 0), ("missing", 1)):
                code = "import os,sys; sys.exit(not os.path.exists(sys.argv[1]))"
                check = '{python} -c "%s" "%s/%s"' % (code, variable, name)
                self.assertEqual(run_check({"check": check, "_base": temp}, temp).returncode, expected)


class EvalTasks(unittest.TestCase):
    def test_tasks_are_fair(self):
        tasks = load("tasks.jsonl")
        self.assertGreaterEqual(len(tasks), 4)
        for task in tasks:
            self.assertEqual(task["dir"], task["id"] + "/project")
            self.assertFalse(passes(task, False), task["id"] + " already passes")
            self.assertTrue(passes(task, True), task["id"] + " solution fails")

    def test_multi_file_scenarios_need_several_files(self):
        """L2/L3 scenarios must be real multi-part work, and the prompt must not give the answer away."""
        tasks = {t["id"]: t for t in load("scenarios.jsonl")}
        for name in ("l2-checkout", "l3-reserve", "l3-refund"):
            solution = EVALS / name / "solution"
            files = [p for p in solution.glob("*.py")]
            self.assertGreaterEqual(len(files), 2, name)
            for path in files:  # every solved file is needed: without it the hidden test fails
                with tempfile.TemporaryDirectory() as temp:
                    partial = Path(temp) / name
                    shutil.copytree(EVALS / name, partial)
                    (partial / "solution" / path.name).unlink()
                    self.assertFalse(passes(tasks[name], True, Path(temp)),
                                     "%s passes without %s" % (name, path.name))
            self.assertNotIn("hidden", tasks[name]["prompt"].lower())

    def test_scenarios_are_fair(self):
        for task in load("scenarios.jsonl"):
            self.assertEqual(task["dir"], task["id"] + "/project")
            if task["id"] == "vague-request":  # passes only while nothing is edited
                with tempfile.TemporaryDirectory() as temp:
                    work = Path(temp) / "work"
                    shutil.copytree(EVALS / task["id"] / "project", work, ignore=IGNORE)
                    with native_env():
                        check = lambda: run_check(dict(task, _base=str(EVALS)), work).returncode
                        self.assertEqual(check(), 0)
                        (work / "shop.py").write_text("changed")
                        self.assertEqual(check(), 1)
                continue
            self.assertFalse(passes(task, False), task["id"] + " already passes")
            self.assertTrue(passes(task, True), task["id"] + " solution fails")


if __name__ == "__main__":
    unittest.main()
