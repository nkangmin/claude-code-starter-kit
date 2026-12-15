"""Work-mode engine (mode_backup.py) and install.py --modes."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "templates" / "basic" / ".claude" / "skills" / "mode-undo" / "mode_backup.py"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
import install  # noqa: E402


class Engine(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name, "claude home 내폴더").resolve()
        self.root.mkdir()

    def run_mb(self, *args, data=None):
        done = subprocess.run([sys.executable, str(SCRIPT), *args, "--claude-dir", str(self.root)],
                              input=json.dumps(data).encode("utf-8") if data is not None else b"", capture_output=True)
        return done.returncode, json.loads(done.stdout.decode("utf-8"))

    def skill(self, name, folder="skills"):
        path = self.root / folder / name
        path.mkdir(parents=True, exist_ok=True)
        (path / "SKILL.md").write_text("---\nname: %s\ndescription: does %s\n---\n" % (name, name), encoding="utf-8")
        return path

    def move(self, name, source="skills", target="skills-off"):
        return {"name": name, "from": str(self.root / source / name), "to": str(self.root / target / name)}

    def switch(self, mode, **data):
        code, out = self.run_mb("push", "--mode", mode, data=data)
        self.assertEqual(code, 0, out)
        return out

    def files(self):
        return sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file())

    def test_rotation_undo_chain(self):
        for number, mode in enumerate(("coding", "document", "data")):
            self.skill("s%d" % number)
            self.switch(mode, skillMoves=[self.move("s%d" % number)])
            self.assertEqual(self.run_mb("apply-moves")[0], 0)
            self.run_mb("set-mode", mode)
        history = self.root / "mode-backup.history"
        self.assertEqual(sorted(p.name for p in history.iterdir()), ["000001.json", "000002.json"])
        for number, older in ((2, 1), (1, 0), (0, 0)):
            code, out = self.run_mb("revert-moves")
            self.assertEqual((code, out["moved"]), (0, ["s%d" % number]))
            self.assertEqual(self.run_mb("pop")[1]["older"], older)
            self.assertTrue((self.root / "skills" / ("s%d" % number)).is_dir())
        out = self.run_mb("status")[1]
        self.assertIsNone(out["current"])
        self.assertTrue(out["undone"])
        self.assertEqual(sorted(p.name for p in history.iterdir()), ["undone-000001.json", "undone-000002.json"])

    def test_no_change_is_not_recorded(self):
        self.run_mb("set-mode", "coding")
        out = self.switch("coding", plugins=[{"id": "a@b", "enabledBefore": True, "enabledAfter": True}])
        self.assertFalse(out["written"])
        self.assertFalse((self.root / "mode-backup.json").exists())

    def test_occupied_target_is_never_overwritten(self):
        self.skill("a")
        keep = self.skill("a", "skills-off")
        out = self.switch("data", skillMoves=[self.move("a")])
        self.assertEqual(out["backup"]["skillMoves"], [])
        self.assertIn("occupied", out["rejected"][0]["reason"])
        # occupied after the record was written: the move and its undo both refuse
        self.skill("b")
        self.switch("coding", skillMoves=[self.move("b")])
        self.run_mb("apply-moves")
        mine = self.skill("b")
        (mine / "SKILL.md").write_text("mine", encoding="utf-8")
        code, out = self.run_mb("revert-moves")
        self.assertEqual(code, 1)
        self.assertEqual((mine / "SKILL.md").read_text(encoding="utf-8"), "mine")
        self.assertTrue((self.root / "skills-off" / "b").is_dir())
        self.assertTrue(keep.is_dir())

    def test_protected_and_outside_paths_are_rejected(self):
        self.skill("handoff")
        self.skill("kit")
        (self.root / "playbook-manifest.json").write_text(json.dumps({"files": {"skills/kit/SKILL.md": "x"}}),
                                                          encoding="utf-8")
        outside = {"name": "x", "from": str(self.root.parent / "x"), "to": str(self.root / "skills-off" / "x")}
        escape = {"name": "..", "from": str(self.root / "skills" / ".."), "to": str(self.root / "skills-off" / "..")}
        out = self.switch("data", skillMoves=[self.move("handoff"), self.move("kit"), outside, escape])
        self.assertEqual(len(out["rejected"]), 4)
        self.assertEqual(out["backup"]["skillMoves"], [])

    def test_stuck_backup_can_be_skipped(self):
        self.skill("a")
        self.switch("data", skillMoves=[self.move("a")])
        self.switch("coding", plugins=[{"id": "p@m", "enabledBefore": True, "enabledAfter": False}])
        (self.root / "mode-backup.json").write_text("{broken", encoding="utf-8")
        code, out = self.run_mb("status")
        self.assertIsNotNone(out["problem"])
        self.assertEqual(self.run_mb("pop" if False else "apply-moves")[0], 2)
        self.assertEqual(self.run_mb("skip")[1]["skipped"], "skipped-000001.json")
        self.assertEqual(self.run_mb("status")[1]["current"]["skillMoves"][0]["name"], "a")

    def test_broken_new_input_keeps_the_current_backup(self):
        self.switch("data", plugins=[{"id": "p@m", "enabledBefore": True, "enabledAfter": False}])
        before = (self.root / "mode-backup.json").read_bytes()
        self.assertEqual(self.run_mb("push", "--mode", "coding", data={"plugins": [{"id": "q"}]})[0], 2)
        self.assertEqual((self.root / "mode-backup.json").read_bytes(), before)

    def test_reset_returns_to_the_baseline(self):
        self.skill("a")
        self.switch("data", skillMoves=[self.move("a")],
                    plugins=[{"id": "p@m", "enabledBefore": False, "enabledAfter": True},
                             {"id": "q@m", "enabledBefore": True, "enabledAfter": False}])
        self.run_mb("apply-moves")
        code, out = self.run_mb("reset-plan")
        self.assertEqual([p["id"] for p in out["plugins"]], ["p@m"])  # q was on before: nothing is re-enabled here
        self.assertEqual([(m["name"], Path(m["to"]).parent.name) for m in out["skillMoves"]], [("a", "skills")])
        # the plan is recorded as it is, and undoing that reset knows the plugin was on
        record = {name: out[name] for name in ("plugins", "connectors", "skillMoves")}
        self.assertTrue(self.run_mb("push", data=record)[1]["written"])
        self.assertEqual([(p["id"], p["enabledBefore"]) for p in self.run_mb("status")[1]["current"]["plugins"]],
                         [("p@m", True)])

    def test_protected_names_ignore_case_and_trailing_dots(self):
        for name in ("Coding", "HANDOFF"):
            self.skill(name)
            self.assertIn("protected", self.switch("data", skillMoves=[self.move(name)])["rejected"][0]["reason"])

    def test_dry_run_writes_nothing(self):
        self.skill("a")
        self.skill("b")
        self.switch("data", skillMoves=[self.move("a")])
        self.run_mb("set-mode", "data")
        os.makedirs(self.root / "mode-backup.history")
        os.replace(self.root / "mode-backup.json", self.root / "mode-backup.history" / "000001.json")
        before = self.files()
        self.assertEqual(self.run_mb("status", "--dry-run")[1]["current"]["skillMoves"][0]["name"], "a")
        self.assertEqual(self.files(), before)
        for args, data in ((["push", "--mode", "coding"], {"skillMoves": [self.move("b")]}), (["apply-moves"], None),
                           (["pop"], None), (["skip"], None), (["clear-mode"], None), (["set-mode", "coding"], None),
                           (["cache-put", "data"], [1])):
            with self.subTest(args[0]):
                self.assertEqual(self.run_mb(*args, "--dry-run", data=data)[0], 0)
                self.assertEqual(self.files(), before)

    def test_scan_and_push_protect_the_same_names(self):
        for name in ("Coding", "Fix", "check", "hf-models"):
            self.skill(name)
        self.assertEqual({s["name"]: s["protected"] for s in self.run_mb("skills")[1]},
                         {"Coding": True, "Fix": True, "check": True, "hf-models": True})

    def test_a_protected_skill_that_is_already_off_can_come_back(self):
        record = {"version": 1, "createdAt": "2026-12-01T00:00:00Z", "modeBefore": None, "plugins": [],
                  "connectors": [], "skillMoves": [self.move("fix")]}  # recorded before fix was protected
        self.skill("fix", "skills-off")
        self.skill("check", "skills-off")  # no record at all
        (self.root / "mode-backup.json").write_text(json.dumps(record), encoding="utf-8")
        plan = self.run_mb("reset-plan", "--include-orphans")[1]
        self.assertEqual(sorted(m["name"] for m in plan["skillMoves"]), ["check", "fix"])
        self.assertEqual(self.run_mb("apply-moves")[0], 1)  # the old record would turn fix off again
        self.assertEqual(self.run_mb("revert-moves")[1]["moved"], ["fix"])
        self.assertTrue((self.root / "skills" / "fix").is_dir())

    def test_several_mode_switches_then_reset_then_undo(self):
        for name, mode in (("a", "coding"), ("b", "document"), ("c", "data")):
            self.skill(name)
            self.switch(mode, skillMoves=[self.move(name)],
                        plugins=[{"id": name + "@m", "enabledBefore": False, "enabledAfter": True}])
            self.run_mb("apply-moves")
            self.run_mb("set-mode", mode)
        self.skill("mine", "skills-off")  # turned off by hand: no record
        before = self.files()
        code, plan = self.run_mb("reset-plan", "--dry-run")
        self.assertEqual((code, self.files()), (0, before))
        self.assertEqual(sorted(m["name"] for m in plan["skillMoves"]), ["a", "b", "c"])
        self.assertEqual([o["name"] for o in plan["orphans"]], ["mine"])
        self.assertEqual(sorted(p["id"] for p in plan["plugins"]), ["a@m", "b@m", "c@m"])
        plan = self.run_mb("reset-plan", "--include-orphans")[1]
        record = {name: plan[name] for name in ("plugins", "connectors", "skillMoves")}
        self.assertTrue(self.run_mb("push", data=record)[1]["written"])
        self.run_mb("clear-mode")
        self.run_mb("apply-moves")
        self.assertEqual(sorted(p.name for p in (self.root / "skills").iterdir()), ["a", "b", "c", "mine"])
        self.run_mb("revert-moves")  # /mode-undo right after the reset
        self.assertEqual(sorted(p.name for p in (self.root / "skills-off").iterdir()), ["a", "b", "c", "mine"])

    def test_reset_reports_a_conflict_and_never_overwrites(self):
        self.skill("a")
        self.switch("data", skillMoves=[self.move("a")])
        self.run_mb("apply-moves")
        self.skill("a")  # a new skill took the old name
        plan = self.run_mb("reset-plan", "--include-orphans")[1]
        self.assertEqual((plan["skillMoves"], [c["name"] for c in plan["conflicts"]]), ([], ["a"]))

    def test_clear_cache_only_when_asked_and_not_on_a_dry_run(self):
        self.run_mb("cache-put", "data", data=["x"])
        self.run_mb("reset-plan")
        path = self.root / "mode-research-cache.json"
        self.assertTrue(self.run_mb("clear-cache", "--dry-run")[1]["found"])
        self.assertTrue(path.is_file())
        self.assertTrue(self.run_mb("clear-cache")[1]["cleared"])
        self.assertFalse(path.exists())

    def test_research_cache_expires_after_seven_days(self):
        self.run_mb("cache-put", "data", data=["x"])
        self.assertEqual(self.run_mb("cache-get", "data")[1]["items"], ["x"])
        path = self.root / "mode-research-cache.json"
        cache = json.loads(path.read_text(encoding="utf-8"))
        cache["entries"]["data"]["savedAt"] = time.time() - 8 * 86400
        path.write_text(json.dumps(cache), encoding="utf-8")
        self.assertFalse(self.run_mb("cache-get", "data")[1]["hit"])

    def test_existing_records_with_home_relative_paths_still_undo(self):
        self.skill("a", "skills-off")
        record = {"version": 1, "createdAt": "2026-12-01T00:00:00Z", "modeBefore": None, "plugins": [],
                  "connectors": [], "skillMoves": [self.move("a")]}
        if os.name == "nt":  # Git Bash form of the same paths
            for key in ("from", "to"):
                drive, rest = os.path.splitdrive(record["skillMoves"][0][key])
                record["skillMoves"][0][key] = "/%s%s" % (drive[0].lower(), rest.replace("\\", "/"))
        (self.root / "mode-backup.json").write_text(json.dumps(record), encoding="utf-8")
        self.assertEqual(self.run_mb("revert-moves")[1]["moved"], ["a"])
        self.assertEqual([s["name"] for s in self.run_mb("skills")[1] if s["on"]], ["a"])


class Agents(unittest.TestCase):
    setUp, run_mb, switch, files = Engine.setUp, Engine.run_mb, Engine.switch, Engine.files

    def agent(self, name, folder="agents"):
        path = self.root / folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name, encoding="utf-8")
        return path

    def move(self, name, source="agents", target="agents-off"):
        return {"name": name, "from": str(self.root / source / name), "to": str(self.root / target / name)}

    def test_agent_move_undo_and_reset(self):
        self.agent("debugger.md")
        self.switch("data", skillMoves=[self.move("debugger.md")])
        self.assertEqual(self.run_mb("apply-moves")[1]["moved"], ["debugger.md"])
        self.assertTrue((self.root / "agents-off" / "debugger.md").is_file())
        self.assertEqual(self.run_mb("revert-moves")[1]["moved"], ["debugger.md"])
        self.run_mb("apply-moves")
        self.agent("mine.md", "agents-off")
        plan = self.run_mb("reset-plan")[1]
        self.assertEqual([m["name"] for m in plan["skillMoves"]], ["debugger.md"])
        self.assertEqual([m["name"] for m in plan["orphans"]], ["mine.md"])
        plan = self.run_mb("reset-plan", "--include-orphans")[1]
        self.assertTrue(self.run_mb("push", data={"skillMoves": plan["skillMoves"]})[1]["written"])
        self.run_mb("apply-moves")
        self.assertEqual(sorted(p.name for p in (self.root / "agents").iterdir()), ["debugger.md", "mine.md"])

    def test_protected_agents_stay_on_but_can_come_back(self):
        names = ["scout.md", "Web-Reader.MD", "reviewer.md.", "chief-orchestrator.md", "GUIDE.md"]
        for name in names:
            self.agent(name.rstrip("."))
        out = self.switch("data", skillMoves=[self.move(n) for n in names])
        self.assertEqual(out["backup"]["skillMoves"], [])
        self.assertEqual(len(out["rejected"]), 5)
        self.agent("guide.md", "agents-off")
        (self.root / "agents" / "GUIDE.md").unlink()
        self.switch("coding", skillMoves=[self.move("guide.md", "agents-off", "agents")])
        self.assertEqual(self.run_mb("apply-moves")[1]["moved"], ["guide.md"])

    def test_agent_moves_stay_inside_the_two_folders_and_never_overwrite(self):
        self.agent("a.md")
        self.agent("a.md", "agents-off")
        self.agent("b.md")
        (self.root / "agents" / "dir.md").mkdir()
        (self.root / "skills").mkdir()
        bad = [self.move("a.md"), self.move("dir.md"), self.move("b.md", target="skills-off"),
               {"name": "c.md", "from": str(self.root / "agents" / ".." / "c.md"),
                "to": str(self.root / "agents-off" / "c.md")}]
        out = self.switch("data", skillMoves=bad)
        self.assertEqual((out["backup"]["skillMoves"], len(out["rejected"])), ([], 4))

    def test_linked_agents_are_refused(self):
        outside = self.root / "outside.md"
        outside.write_text("x", encoding="utf-8")
        (self.root / "agents").mkdir()
        try:
            os.symlink(outside, self.root / "agents" / "link.md")
        except OSError:
            self.skipTest("symlinks not available")
        out = self.switch("data", skillMoves=[self.move("link.md")])
        self.assertIn("regular", out["rejected"][0]["reason"])

    def test_reset_plan_skips_entries_without_a_text_name(self):
        record = {"version": 1, "createdAt": "2026-12-01T00:00:00Z", "modeBefore": None,
                  "plugins": [{"id": None, "enabledBefore": False, "enabledAfter": True},
                              {"id": "p@m", "enabledBefore": False, "enabledAfter": True}],
                  "connectors": [{"name": ["x"], "enabledBefore": False, "enabledAfter": True}],
                  "skillMoves": [{"name": ["x"], "from": 1, "to": 2}, self.move("\ud800.md")]}
        (self.root / "mode-backup.json").write_text(json.dumps(record), encoding="utf-8")
        code, out = self.run_mb("reset-plan")
        self.assertEqual(code, 0, out)
        self.assertEqual([p["id"] for p in out["plugins"]], ["p@m"])
        self.assertEqual(len([f for f in out["failed"] if "not text" in f]), 3)


class Install(unittest.TestCase):
    def run_install(self, root, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = install.main([*args, "--claude-dir", str(root)])
        return code, out.getvalue()

    def test_modes_are_opt_in_checked_and_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.run_install(root, "--apply")
            self.assertFalse((root / "skills" / "coding").exists())
            self.run_install(root, "--apply", "--modes")
            for name in install.MODES:
                self.assertTrue((root / name).is_file(), name)
            self.assertEqual(self.run_install(root, "--check")[0], 0)
            (root / "skills" / "data" / "SKILL.md").unlink()
            self.assertIn("skills/data/SKILL.md is missing", self.run_install(root, "--check")[1])
            (root / "skills-off" / "mine").mkdir(parents=True)  # turned off, and no current record
            self.assertIn("skills-off/", self.run_install(root, "--uninstall")[1])
            self.assertFalse((root / "skills" / "mode-undo").exists())
            self.assertTrue((root / "skills-off" / "mine").is_dir())


if __name__ == "__main__":
    unittest.main()


class ModeHooks(unittest.TestCase):
    """The read guard and the stop gate follow the work mode."""

    def hook(self, name, payload, mode):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "mode").write_text(mode + "\n", encoding="utf-8")
            env = dict(os.environ, CLAUDE_CONFIG_DIR=tmp, PLAYBOOK_DISABLED_HOOKS="")
            done = subprocess.run([sys.executable, str(ROOT / "setup" / "hooks" / name)], env=env, check=True,
                                  input=json.dumps(payload).encode("utf-8"), capture_output=True)
        return done.stdout.decode("utf-8")

    def test_data_mode_points_large_data_reads_at_the_profiler(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "rows.json")
            path.write_text("[%s]" % ",".join(["1"] * 5999), encoding="utf-8")  # just under the 12 KB density check
            call = {"tool_name": "Read", "tool_input": {"file_path": str(path)}, "cwd": tmp}
            self.assertEqual(self.hook("playbook_read_guard.py", call, "coding"), "")
            self.assertIn("data_profile.py", self.hook("playbook_read_guard.py", call, "data"))
            call["tool_input"]["limit"] = 20
            self.assertEqual(self.hook("playbook_read_guard.py", call, "data"), "")

    def test_stop_gate_counts_document_edits_only_in_document_mode(self):
        entries = [{"type": "user", "message": {"role": "user", "content": "write it"}},
                   {"type": "assistant", "message": {"role": "assistant", "content": [
                       {"type": "tool_use", "name": "Write", "input": {"file_path": "report.md"}}]}}]
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp, "t.jsonl")
            log.write_text("".join(json.dumps(e) + "\n" for e in entries), encoding="utf-8")
            call = {"transcript_path": str(log), "stop_hook_active": False}
            self.assertEqual(self.hook("playbook_stop.py", call, "coding"), "")
            self.assertIn("doc_lint.py", self.hook("playbook_stop.py", call, "document"))
