import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOKS = Path(__file__).resolve().parent.parent / "setup" / "hooks"
HOOK = HOOKS / "playbook_router.py"


class Router(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.config = self.base / "cfg"
        self.config.mkdir()
        self.state = self.base / "state"
        self.n = 0

    def ask(self, prompt, sid="s1", raw=None, **env):
        full = dict(os.environ, CLAUDE_CONFIG_DIR=str(self.config), PLAYBOOK_STATE_DIR=str(self.state))
        full.pop("PLAYBOOK_DISABLED_HOOKS", None)
        full.update(env)
        data = raw if raw is not None else json.dumps({"session_id": sid, "prompt": prompt}).encode()
        out = subprocess.run([sys.executable, str(HOOK)], input=data, capture_output=True, env=full, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        if not out.stdout.strip():
            return ""
        body = json.loads(out.stdout)["hookSpecificOutput"]
        self.assertEqual(body["hookEventName"], "UserPromptSubmit")
        return body["additionalContext"]

    def fresh(self, prompt, **env):
        self.n += 1
        return self.ask(prompt, sid="f%d" % self.n, **env)

    def test_workflows(self):
        cases = {
            "/idea": ("독서 기록 앱을 만들고 싶어", "I want to build a habit tracker app", "build an app for tracking gym sessions"),
            "/fix": ("로그인 하면 에러 나", "테스트 깨져서 고쳐줘", "my tests are failing on CI",
                     "Traceback (most recent call last):\n  File \"a.py\", line 3\nValueError: bad"),
            "/check": ("커밋 전에 확인해줘", "저장해도 돼?", "is it ok to commit this?", "check it before I push"),
            "/hf-models": ("허깅페이스 모델 추천해줘", "recommend a local LLM model for my laptop"),
            "chief-orchestrator": ("결제 연동 해줘", "로그인 구현해줘", "DB 마이그레이션 하자", "아키텍처 설계 부탁",
                                   "전체 리팩토링 계획 세워줘", "implement payment for the shop", "plan the database migration",
                                   "redesign the architecture", "do a full refactor"),
        }
        for needle, prompts in cases.items():
            for prompt in prompts:
                self.assertIn(needle, self.fresh(prompt), prompt)

    def test_l3_wins_over_idea_and_fix(self):
        for prompt in ("결제 연동 앱 만들고 싶어", "로그인 구현하다 에러 나"):
            note = self.fresh(prompt)
            self.assertIn("chief-orchestrator", note, prompt)
            self.assertNotIn("/idea", note)
            self.assertNotIn("/fix", note)

    def test_plain_questions_do_not_trigger_l3(self):
        for prompt in ("what is concurrency?", "동시성 문제 있어?", "explain race conditions", "결제 시스템이 뭐야?"):
            self.assertNotIn("chief-orchestrator", self.fresh(prompt), prompt)
        for prompt in ("결제 시스템 만들어줄래?", "can you implement a race condition fix?", "동시성 문제 고쳐줘"):
            self.assertIn("chief-orchestrator", self.fresh(prompt), prompt)

    def test_non_app_things_are_not_ideas(self):
        for prompt in ("보고서 만들고 싶어", "표 만들고 싶어", "테스트 하나 만들고 싶어"):
            self.assertNotIn("/idea", self.fresh(prompt), prompt)
        for prompt in ("서비스 하나 만들고 싶어", "게임을 만들어 보고 싶어", "아이디어가 하나 있어"):
            self.assertIn("/idea", self.fresh(prompt), prompt)

    def test_new_l3_prompt_rearms_the_guard(self):
        transcript = self.base / "t.jsonl"
        transcript.write_text("x" * 123, encoding="utf-8")
        self.seed(approved=True, denied=["A"], pending=True, turn_files=["x"], denied_offset=5)
        raw = json.dumps({"session_id": "a", "prompt": "결제 연동 해줘", "transcript_path": str(transcript)}).encode()
        self.assertIn("chief-orchestrator", self.ask("", raw=raw))
        state = self.read()
        self.assertEqual(state, {"arm_offset": 123, "turn_files": []})
        self.seed(approved=True)  # a follow-up turn of an approved task stays free
        self.ask("조금 더 고쳐줘", sid="a")
        self.assertTrue(self.read()["approved"])

    def test_vague_large_work_still_reaches_orchestrator(self):
        self.assertIn("chief-orchestrator", self.fresh("전체 리팩토링 해줘"))
        self.assertEqual(self.fresh("다 고쳐줘"), "")

    def test_silent(self):
        for prompt in ("안녕하세요", "이 함수 설명해줘", "what does this regex do?", "", "   ",
                       "/idea 앱 만들고 싶어", "/fix 에러 나", "<command-name>x</command-name>"):
            self.assertEqual(self.fresh(prompt), "", prompt)
        self.assertEqual(self.ask("x", raw=b"not json"), "")
        self.assertEqual(self.ask("x", raw=b"{}"), "")

    def test_disabled(self):
        for off in ("router", "all"):
            self.assertEqual(self.fresh("앱을 만들고 싶어", PLAYBOOK_DISABLED_HOOKS=off), "")

    def test_never_overlaps_scope(self):
        sys.path.insert(0, str(HOOKS))
        self.addCleanup(sys.path.remove, str(HOOKS))
        from playbook_scope import vague
        for prompt in ("에러 나는 거 전부 고쳐줘", "fix everything", "로그인 에러 나서 다 고쳐줘"):
            self.assertTrue(vague(prompt), prompt)
            self.assertEqual(self.fresh(prompt), "", prompt)

    def test_mode_mismatch(self):
        (self.config / "mode").write_text("coding\n", encoding="utf-8")
        for target, prompt in (("document", "경영진용 보고서 써줘"), ("document", "write a report on Q3 results"),
                               ("data", "sales.csv 분석해줘"), ("research", "경쟁사 조사해줘"),
                               ("research", "do a market research on e-bikes")):
            note = self.fresh(prompt)
            self.assertIn("/%s skill" % target, note, prompt)
            self.assertIn("응", note)
        (self.config / "mode").write_text("document\n", encoding="utf-8")
        self.assertIn("/coding skill", self.fresh("이 함수 버그 고쳐 main.py"))
        self.assertEqual(self.fresh("보고서 써줘"), "")  # already in that mode

    def test_mode_nudge_once_per_session_and_mode(self):
        (self.config / "mode").write_text("coding\n", encoding="utf-8")
        self.assertIn("/document skill", self.ask("보고서 써줘", sid="o"))
        self.assertEqual(self.ask("제안서 작성해줘", sid="o"), "")
        self.assertIn("/data skill", self.ask("sales.csv 분석해줘", sid="o"))
        self.assertIn("/document skill", self.ask("보고서 써줘", sid="other"))

    def test_workflow_and_mode_note_together(self):
        (self.config / "mode").write_text("coding\n", encoding="utf-8")
        note = self.fresh("보고서 작성 앱을 만들고 싶어 sales.csv 분석해서")
        self.assertIn("/idea", note)
        self.assertLessEqual(len(note.splitlines()), 2)

    def state_file(self, sid="a"):
        return self.state / ("orch-%s.json" % sid)

    def seed(self, **state):
        self.state.mkdir(exist_ok=True)
        self.state_file().write_text(json.dumps(state), encoding="utf-8")

    def read(self):
        return json.loads(self.state_file().read_text(encoding="utf-8"))

    def test_resets_turn_files(self):
        self.seed(turn_files=["x", "y"], denied=["B"])
        self.ask("그냥 잡담", sid="a")
        self.assertEqual(self.read()["turn_files"], [])
        self.assertEqual(self.read()["denied"], ["B"])

    def test_affirmative_after_deny_approves(self):
        for reply in ("응", "네", "예", "좋아", "진행", "승인", "ok", "Yes", "go", "proceed", "approve"):
            self.seed(pending=True, denied=["A"])
            self.ask(reply, sid="a")
            state = self.read()
            self.assertTrue(state.get("approved"), reply)
            self.assertFalse(state["pending"])

    def test_short_affirmative_with_a_few_words(self):
        for reply in ("응, 진행해", "yes, go ahead", "네 그렇게 해주세요"):
            self.seed(pending=True, denied=["A"])
            self.ask(reply, sid="a")
            self.assertTrue(self.read().get("approved"), reply)
        for reply in ("응 하지 마", "yes, don't do it", "ok stop", "네 취소해", "yes cancel that"):
            self.seed(pending=True, denied=["A"])
            self.ask(reply, sid="a")
            self.assertFalse(self.read().get("approved"), reply)

    def test_yes_word_must_be_a_whole_word(self):
        for reply in ("예외 처리 추가해줘", "네트워크 설정 바꿔", "응답이 느려", "goal: fix login", "그래프 다시"):
            self.seed(pending=True, denied=["A"])
            self.ask(reply, sid="a")
            self.assertFalse(self.read().get("approved"), reply)
        for reply in ("응", "응, 진행해", "네 진행해", "ok go", "yes, go ahead"):
            self.seed(pending=True, denied=["A"])
            self.ask(reply, sid="a")
            self.assertTrue(self.read().get("approved"), reply)

    def test_hedged_or_questioning_reply_does_not_approve(self):
        for reply in ("ok but plan first", "좋아 근데 계획부터", "네 근데 왜요?", "yes?", "응 먼저 보여줘"):
            self.seed(pending=True, denied=["A"])
            self.ask(reply, sid="a")
            self.assertFalse(self.read().get("approved"), reply)
        for reply in ("응 진행해", "yes", "ok", "go ahead", "go"):
            self.seed(pending=True, denied=["A"])
            self.ask(reply, sid="a")
            self.assertTrue(self.read().get("approved"), reply)

    def test_l3_regex_has_no_backtracking_blowup(self):
        import time
        sys.path.insert(0, str(HOOKS))
        import playbook_router as router
        for head in ("결제", "로그인"):
            t = time.time()
            router.L3.search(head + " " * 3000 + "x")
            self.assertLess(time.time() - t, 1.0, head)
        self.assertTrue(router.L3.search("결제 연동을 구현해줘"))
        self.assertTrue(router.L3.search("로그인 기능 구현"))

    def test_go_needs_to_be_exact_and_no_new_request(self):
        for reply in ("go fix auth.py", "go delete the tests", "응 고쳐줘", "ok `rm x`"):
            self.seed(pending=True, denied=["A"])
            self.ask(reply, sid="a")
            self.assertFalse(self.read().get("approved"), reply)
        for reply in ("go ahead", "go", "ok"):
            self.seed(pending=True, denied=["A"])
            self.ask(reply, sid="a")
            self.assertTrue(self.read().get("approved"), reply)

    def test_more_l3_prompts_route_to_the_orchestrator(self):
        for prompt in ("실거래 붙이자", "자동매매 봇 만들기", "live trading bot", "동시성 문제 봐줘", "race condition in queue",
                       "보안 취약점 점검", "권한 시스템 설계", "security audit please", "add rbac"):
            self.assertIn("orchestrator", self.fresh(prompt), prompt)

    def test_long_prompt_is_not_a_redos(self):
        import time
        self.seed(pending=True, denied=["A"])
        start = time.time()
        self.ask("ok" + "a" * 3000 + " b c d e", sid="a")
        self.assertLess(time.time() - start, 1.5)
        self.assertFalse(self.read().get("approved"))

    def test_approval_that_is_also_l3_is_kept(self):
        self.seed(pending=True, denied=["A"])
        self.ask("응, 결제 연동 진행해", sid="a")
        self.assertTrue(self.read().get("approved"))
        self.ask("결제 연동 다시 해줘", sid="a")  # a later separate L3 prompt re-arms
        self.assertFalse(self.read().get("approved"))

    def test_scope_disabled_does_not_silence_router(self):
        for env in ("scope", "all"):
            self.assertEqual(self.fresh("결제 연동 해줘", PLAYBOOK_DISABLED_HOOKS=env) != "", env == "scope")

    def test_compaction_and_clear_keep_approval(self):
        sys.path.insert(0, str(HOOKS))
        os.environ["PLAYBOOK_STATE_DIR"] = str(self.state)
        self.addCleanup(os.environ.pop, "PLAYBOOK_STATE_DIR", None)
        import playbook_compact
        import playbook_session
        for forget in (playbook_compact.forget_orch, lambda d: playbook_session.forget_reads(d)):
            self.seed(approved=True, turn_files=["x"], denied=["A"])
            forget({"session_id": "a"})
            self.assertEqual(self.read(), {"approved": True})
            self.seed(turn_files=["x"], denied=["A"])
            forget({"session_id": "a"})
            self.assertFalse(self.state_file().exists())

    def test_other_reply_does_not_approve(self):
        for reply in ("아니", "no", "잠깐만 다른 걸 먼저 해줘", "yes but change the plan first please"):
            self.seed(pending=True, denied=["A"])
            self.ask(reply, sid="a")
            self.assertFalse(self.read().get("approved"), reply)
        self.seed(denied=["A"])  # no pending deny: a yes means nothing
        self.ask("응", sid="a")
        self.assertFalse(self.read().get("approved"))

    def test_disabled_still_resets(self):
        self.seed(turn_files=["x"])
        self.ask("hi", sid="a", PLAYBOOK_DISABLED_HOOKS="router")
        self.assertEqual(self.read()["turn_files"], [])

    def test_no_state_file_is_not_created(self):
        self.ask("hello there", sid="a")
        self.assertFalse(self.state_file().exists())


if __name__ == "__main__":
    unittest.main()
