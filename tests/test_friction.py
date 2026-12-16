"""Glob guard, auto-allow of already allowed test commands, tracked secrets, wider vague requests."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
HOOKS = ROOT / "setup" / "hooks"
sys.dont_write_bytecode = True
for folder in (HOOKS, ROOT / "setup" / "skills" / "start"):
    sys.path.insert(0, str(folder))
import workbench_read_guard as guard  # noqa: E402
import workbench_scope  # noqa: E402
import workbench_trim_tests as trim  # noqa: E402
import scan  # noqa: E402


class Temp(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)

    def write(self, name, content):
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


class Glob(Temp):
    def test_match_all_is_refused_only_where_dependencies_live(self):
        for pattern in ("*", "**", "**/*", "**/*.*"):
            self.assertIsNone(guard.broad_glob({"pattern": pattern}, str(self.dir)), pattern)
        self.write("node_modules/a/x.js", "")
        for pattern in ("*", "**", "**/*", "**/*.*"):
            self.assertIn("node_modules", guard.broad_glob({"pattern": pattern}, str(self.dir)), pattern)
        for ok in ({"pattern": "**/*.py"}, {"pattern": "src/**/*"}, {"pattern": "**/*", "path": "src"}):
            self.assertIsNone(guard.broad_glob(ok, str(self.dir)), ok)

    def test_hook_denies_through_stdin(self):
        self.write("dist/a.js", "")
        data = {"tool_name": "Glob", "cwd": str(self.dir), "tool_input": {"pattern": "**/*"}}
        out = subprocess.run([sys.executable, str(HOOKS / "workbench_read_guard.py")],
                             input=json.dumps(data).encode(), capture_output=True, check=True).stdout
        self.assertEqual(json.loads(out)["hookSpecificOutput"]["permissionDecision"], "deny")


class Allow(Temp):
    def run_hook(self, command="npm test", mode="default", entry="cli", trust=True, **rules):
        projects = {str(self.dir): {"hasTrustDialogAccepted": trust}}  # a parent's trust counts
        self.write("config/.claude.json", json.dumps({"projects": projects}))
        self.write("project/.claude/settings.json", json.dumps({"permissions": rules}))
        data = {"permission_mode": mode, "cwd": str(self.dir / "project"), "tool_input": {"command": command}}
        env = dict(os.environ, CLAUDE_CODE_ENTRYPOINT=entry, CLAUDE_CONFIG_DIR=str(self.dir / "config"),
                   CLAUDE_PROJECT_DIR=str(self.dir / "project"))
        out = subprocess.run([sys.executable, str(HOOKS / "workbench_trim_tests.py")],
                             input=json.dumps(data).encode(), env=env, capture_output=True, check=True).stdout
        return json.loads(out)["hookSpecificOutput"] if out else None

    def test_rule_forms(self):
        for rule in ("Bash", "Bash(npm test)", "Bash(npm test:*)", "Bash(npm test *)", "Bash(npm *)"):
            self.assertTrue(trim.rule_matches(rule, "npm test"), rule)
        for rule in ("Read", "Bash(npm)", "Bash(npm testx:*)", "Bash(npm run *)"):
            self.assertFalse(trim.rule_matches(rule, "npm test"), rule)
        self.assertFalse(trim.rule_matches("Bash(npm test:*)", "npm testing"))

    def test_allow_only_what_the_user_already_allowed(self):
        self.assertEqual(self.run_hook(allow=["Bash(npm test:*)"])["permissionDecision"], "allow")
        self.assertNotIn("permissionDecision", self.run_hook(allow=["Bash(ls *)"]))
        for block in ("deny", "ask"):
            self.assertNotIn("permissionDecision", self.run_hook(**{"allow": ["Bash"], block: ["Bash(npm *)"]}))
        for mode in ("plan", "auto", "bypassPermissions"):
            self.assertNotIn("permissionDecision", self.run_hook(mode=mode, allow=["Bash(npm test)"]), mode)

    def test_shell_syntax_is_never_auto_allowed(self):
        for command in ("pytest *(e:'touch /tmp/x':)", 'pytest -k "a"', "pytest ~/x", "pytest {a,b}"):
            out = self.run_hook(command=command, allow=["Bash"]) or {}
            self.assertNotIn("permissionDecision", out, command)

    def test_dont_ask_mode_allows_or_leaves_alone(self):
        self.assertEqual(self.run_hook(mode="dontAsk", allow=["Bash(npm test)"])["permissionDecision"], "allow")
        self.assertIsNone(self.run_hook(mode="dontAsk", allow=[]))

    def test_untrusted_folder_rules_are_not_trusted(self):
        self.assertNotIn("permissionDecision", self.run_hook(trust=False, allow=["Bash"]))
        self.assertIsNone(self.run_hook(trust=False, entry="sdk-cli", allow=["Bash"]))
        self.write("config/settings.json", '{"permissions": {"allow": ["Bash(npm test)"]}}')
        self.assertEqual(self.run_hook(trust=False)["permissionDecision"], "allow")

    def test_headless_wraps_only_when_allowed(self):
        self.assertIsNone(self.run_hook(entry="sdk-cli", allow=[]))
        self.assertIn("--filter", self.run_hook(entry="sdk-cli", allow=["Bash(npm test)"])["updatedInput"]["command"])

    def test_managed_policy_stops_auto_allow(self):
        self.write("config/settings.json", '{"permissions": {"allow": ["Bash"]}}')
        self.write("managed.json", "{}")
        with mock.patch.dict(os.environ, CLAUDE_CONFIG_DIR=str(self.dir / "config")):
            with mock.patch.object(trim, "MANAGED", ()):
                self.assertTrue(trim.already_allowed("npm test", None))
            with mock.patch.object(trim, "MANAGED", (str(self.dir / "managed.json"),)):
                self.assertFalse(trim.already_allowed("npm test", None))

    def test_managed_drop_in_folder_mdm_and_server_cache_count(self):
        base, config = self.dir / "sys", str(self.dir / "config")
        files = (str(base / "managed-settings.json"), str(base / "com.anthropic.claudecode.plist"))
        with mock.patch.object(trim, "MANAGED", files), mock.patch.object(trim.sys, "platform", "linux"), \
                mock.patch.dict(os.environ, USER="kit"):
            self.assertFalse(trim.managed(config))
            for found in ("sys/managed-settings.d/10.json", "sys/kit/com.anthropic.claudecode.plist",
                          "config/remote-settings.json"):
                self.write(found, "{}")
                self.assertTrue(trim.managed(config), found)
                (self.dir / found).unlink()
                if "managed-settings.d" in found:
                    (self.dir / found).parent.rmdir()

    def test_windows_registry_policy_counts(self):
        def fake(error):
            key = mock.MagicMock()
            opened = mock.Mock(side_effect=error) if error else mock.Mock(return_value=key)
            return mock.Mock(HKEY_LOCAL_MACHINE=1, HKEY_CURRENT_USER=2, OpenKey=opened)

        with mock.patch.object(trim, "MANAGED", ()), mock.patch.object(trim.sys, "platform", "win32"):
            for error, want in ((None, True), (FileNotFoundError(), False), (PermissionError(), True)):
                with mock.patch.dict(sys.modules, winreg=fake(error)):
                    self.assertEqual(trim.managed(str(self.dir)), want, repr(error))


@unittest.skipUnless(shutil.which("git"), "git not installed")
class Tracked(Temp):
    def test_tracked_env_is_reported_with_removal_step(self):
        for name, content in ((".env", "K=1"), ("a b/.env.local", "K=1"), (".env.example", "K="),
                              (".gitignore", ".env\n.env.*\n")):
            self.write(name, content)
        subprocess.run(["git", "init", "-q", str(self.dir)], check=True)
        self.assertEqual(scan.tracked_secrets(self.dir), [])
        subprocess.run(["git", "-C", str(self.dir), "add", "-f", ".env", "a b/.env.local", ".env.example"], check=True)
        out = scan.scan(self.dir, home=self.dir / "home")
        self.assertIn("git already tracks secret files: .env, a b/.env.local", out)
        self.assertIn("git rm --cached -- .env 'a b/.env.local'", out)
        self.assertNotIn("K=1", out)

    def test_bypass_mode_is_warned(self):
        self.write(".claude/settings.json", '{"permissions": {"defaultMode": "bypassPermissions"}}')
        out = scan.scan(self.dir, home=self.dir / "home")
        self.assertIn("permission mode: bypassPermissions", out)
        self.assertIn("acceptEdits", out)


class Vague(unittest.TestCase):
    def test_bare_quality_requests(self):
        for prompt in ("improve performance", "please optimize the UI", "디자인 좀 바꿔줘"):
            self.assertTrue(workbench_scope.vague(prompt), prompt)
        for prompt in ("improve performance of the login query", "디자인 색을 파란색으로 바꿔", "how to improve performance"):
            self.assertFalse(workbench_scope.vague(prompt), prompt)

    def test_new_vague_requests(self):
        for prompt in ("이거 좀 손봐줘", "여기 고쳐 주세요", "이 부분 정리해줘", "여기에 로그인 기능 추가해줘",
                       "이 앱에 다크 모드 넣어줘", "결제 기능 추가해 주세요", "기능 좀 추가해줘", "fix this",
                       "add a new feature", "can you add a feature to the app", "add some logging here"):
            self.assertTrue(workbench_scope.vague(prompt), prompt)

    def test_specific_ones_stay_quiet(self):
        for prompt in ("app.py에 로그인 기능 추가해줘", "여기에 `retry()` 추가해줘", "README에 설치 방법 추가해줘",
                       "이거 고쳐도 돼?", "여기에 뭘 추가해야 해?", "로그아웃 버튼 추가해줘", "로그인 버튼 색 바꿔줘",
                       "이 함수 이름을 load_user로 바꿔줘", "이 기능 설명해줘", "fix this typo in the title",
                       "add a logout button", "add a retry to fetch_data here", "fix it",
                       "add error handling to parse_date"):
            self.assertFalse(workbench_scope.vague(prompt), prompt)


if __name__ == "__main__":
    unittest.main()
