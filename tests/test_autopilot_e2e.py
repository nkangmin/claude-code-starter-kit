"""Multi-turn end-to-end: workbench_dispatch.py as a subprocess, fresh config dir and session per test."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DISPATCH = ROOT / "setup" / "hooks" / "workbench_dispatch.py"


class Session:
    def __init__(self, test):
        self.tmp = tempfile.TemporaryDirectory()
        test.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name).resolve()
        self.config = base / "config"
        self.project = base / "project"
        self.config.mkdir()
        self.project.mkdir()
        self.sid = "e2e-" + os.path.basename(self.tmp.name)
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("WORKBENCH_", "CLAUDE_"))}
        self.env.update(CLAUDE_CONFIG_DIR=str(self.config), CLAUDE_PROJECT_DIR=str(self.project),
                        PYTHONUTF8="1")

    def run(self, event, **fields):
        data = dict(session_id=self.sid, cwd=str(self.project), **fields)
        proc = subprocess.run([sys.executable, str(DISPATCH), event], input=json.dumps(data).encode("utf-8"),
                              capture_output=True, env=self.env, timeout=60)
        out = proc.stdout.decode("utf-8", "replace").strip()
        try:
            return json.loads(out) if out else {}
        except ValueError:
            return {}  # session-start prints plain text

    def prompt(self, text):
        out = self.run("user-prompt", hook_event_name="UserPromptSubmit", prompt=text)
        return (out.get("hookSpecificOutput") or {}).get("additionalContext", "")

    def edit(self, name, tool="Edit"):
        path = str(self.project / name)
        out = self.run("pre-edit", hook_event_name="PreToolUse", tool_name=tool,
                       tool_input={"file_path": path, "old_string": "a", "new_string": "b", "content": "x"})
        return (out.get("hookSpecificOutput") or {}).get("permissionDecision", "allow")


class AutopilotE2E(unittest.TestCase):
    def setUp(self):
        self.s = Session(self)

    def test_mode_switch_request_gives_plan_mode_directive(self):
        note = self.s.prompt("코딩 모드에서 문서 모드로 바꿔줘")
        self.assertIn("mode_backup.py", note)
        self.assertIn("plan-mode", note)

    def test_mismatch_note_then_yes_gives_concrete_directive(self):
        note = self.s.prompt("Please write a report about our quarterly results")
        self.assertIn("document", note)
        self.assertNotIn("plan-mode", note)
        note = self.s.prompt("응")
        self.assertIn("mode_backup.py", note)
        self.assertIn("plan-mode document", note)

    def deny_reason(self, name):
        path = str(self.s.project / name)
        out = self.s.run("pre-edit", hook_event_name="PreToolUse", tool_name="Edit",
                         tool_input={"file_path": path, "old_string": "a", "new_string": "b"})
        hso = out.get("hookSpecificOutput") or {}
        return hso.get("permissionDecision", "allow"), hso.get("permissionDecisionReason", "")

    def write_plan(self, text="plan"):
        self.s.edit("PLAN.md", "Write")  # the hook sees the write; the file itself is made here
        (self.s.project / "PLAN.md").write_text(text, encoding="utf-8")

    def orch_state(self):
        files = list(self.s.config.glob("workbench-state/orch-*.json")) or list(self.s.config.rglob("orch-*.json"))
        return json.loads(files[0].read_text(encoding="utf-8")) if files else {}

    def test_l3_change_blocks_until_user_approves(self):
        s = self.s
        s.prompt("로그인 인증 구현해줘")
        self.assertEqual(s.edit("auth.py"), "deny")
        # PLAN.md written in the same turn does not unblock the code
        self.write_plan()
        decision, why = self.deny_reason("auth.py")
        self.assertEqual(decision, "deny")
        self.assertIn("PLAN.md was just written", why)
        s.prompt("응")
        self.assertEqual(s.edit("auth.py"), "allow")

    def test_turn_one_preemptive_plan_needs_user_ok(self):
        s = self.s
        s.prompt("로그인 인증 구현해줘")
        self.write_plan()  # the model wrote the plan before any code edit was denied
        decision, why = self.deny_reason("auth.py")
        self.assertEqual((decision, "PLAN.md was just written" in why), ("deny", True))
        s.prompt("응")
        self.assertEqual(s.edit("auth.py"), "allow")

    def test_revision_turn_plan_is_shown_again(self):
        s = self.s
        s.prompt("로그인 인증 구현해줘")
        self.assertEqual(s.edit("auth.py"), "deny")
        s.prompt("2번 항목만 수정해서 다시 보여줘")  # not a yes: the router clears pending
        self.write_plan("plan v2")
        decision, why = self.deny_reason("auth.py")
        self.assertEqual((decision, "PLAN.md was just written" in why), ("deny", True))
        self.assertIs(self.orch_state().get("pending"), True)
        s.prompt("응")
        self.assertEqual(s.edit("auth.py"), "allow")

    def test_no_reply_after_fresh_plan_does_not_approve(self):
        s = self.s
        s.prompt("로그인 인증 구현해줘")
        self.assertEqual(s.edit("auth.py"), "deny")
        self.write_plan()
        self.assertEqual(self.deny_reason("auth.py")[0], "deny")  # FRESH_PLAN
        s.prompt("아니, 하지 마")
        plan = s.project / "PLAN.md"
        st = plan.stat()
        os.utime(plan, (st.st_atime, st.st_mtime - 2))  # clock skew: older than the last prompt
        self.assertEqual(self.deny_reason("auth.py")[0], "deny")
        s.prompt("응")
        self.assertEqual(s.edit("auth.py"), "allow")

    def test_self_written_plan_without_arm_needs_user_ok(self):
        s = self.s
        s.prompt("how do I implement OAuth?")
        self.write_plan()
        decision, why = self.deny_reason("auth.py")
        self.assertEqual((decision, "PLAN.md was just written" in why), ("deny", True))
        s.prompt("응")
        self.assertEqual(s.edit("auth.py"), "allow")

    def test_older_plan_than_last_prompt_still_approves(self):
        s = self.s
        plan = s.project / "PLAN.md"
        plan.write_text("old", encoding="utf-8")
        st = plan.stat()
        os.utime(plan, (st.st_atime, st.st_mtime - 30))
        s.prompt("how do I implement OAuth?")
        self.assertEqual(s.edit("auth.py"), "allow")

    def test_session_start_clear_wipes_orch_and_router_state(self):
        s = self.s
        s.prompt("로그인 인증 구현해줘")
        self.assertEqual(s.edit("auth.py"), "deny")
        self.assertTrue(self.orch_state())
        s.run("session-start", hook_event_name="SessionStart", source="clear")
        self.assertEqual(self.orch_state(), {})
        self.assertEqual(list(s.config.rglob("router-*.json")), [])

    def test_plan_and_test_files_always_allowed(self):
        s = self.s
        s.prompt("로그인 인증 구현해줘")
        self.assertEqual(s.edit("auth.py"), "deny")
        self.assertEqual(s.edit("tests/PLAN.md", "Write"), "allow")
        self.assertEqual(s.edit("tests/test_auth.py"), "allow")

    def test_pure_question_does_not_arm_the_guard(self):
        # auth.py is denied by its risky path (trigger A) whatever the prompt was; the question itself arms nothing,
        # so an ordinary file stays editable and no approval state exists.
        s = self.s
        s.prompt("how do I implement OAuth?")
        self.assertEqual(s.edit("utils.py"), "allow")
        s.prompt("응")
        self.assertEqual(s.edit("utils.py"), "allow")


if __name__ == "__main__":
    unittest.main()
