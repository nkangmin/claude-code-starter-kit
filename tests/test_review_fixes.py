"""Regressions for the adversarial security review."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HOOKS = Path(__file__).resolve().parent.parent / "setup" / "hooks"
sys.dont_write_bytecode = True
sys.path.insert(0, str(HOOKS))
import workbench_compact as compact  # noqa: E402
import workbench_edit_guard as edit_guard  # noqa: E402
import workbench_session as session  # noqa: E402
from workbench_guard import check  # noqa: E402


def temp(case):
    folder = Path(tempfile.mkdtemp())
    case.addCleanup(shutil.rmtree, folder)
    return folder


class Review(unittest.TestCase):
    def test_progress_file_link_out_of_the_project(self):
        project, outside = temp(self), temp(self)
        (outside / "secret").write_text("x", encoding="utf-8")
        try:
            os.link(outside / "secret", project / "PLAN.md")
        except OSError:
            self.skipTest("no hardlinks here")
        self.assertIsNone(compact.progress(str(project)))
        os.remove(project / "PLAN.md")
        try:
            os.symlink(outside / "secret", project / "PLAN.md")
        except (OSError, NotImplementedError):
            return
        self.assertIsNone(compact.progress(str(project)))

    def scoped(self, deny, path):
        project = temp(self)
        (project / ".claude").mkdir()
        (project / ".claude" / "edit-scope.json").write_text(json.dumps({"deny": deny}), encoding="utf-8")
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(project), "WORKBENCH_OWNED_FILES": "",
                                          "WORKBENCH_READONLY": ""}):
            return edit_guard.check({"cwd": str(project), "tool_input": {"file_path": path}})

    def test_deny_is_broad(self):
        for deny, path in ((["secrets"], "SECRETS/a"), (["secrets/*"], "secrets/sub/k.pem"),
                           (["*.pem"], "keys/a.pem"), (["src"], ".claude/hooks/workbench_edit_guard.py"),
                           (["src"], ".claude.json")):
            self.assertIsNotNone(self.scoped(deny, path), (deny, path))
        for deny, path in ((["secrets/*"], "secrets.md"), (["*.pem"], "keys/a.pem.md"),
                           (["config.json"], "sub/config.json")):
            self.assertIsNone(self.scoped(deny, path), (deny, path))

    def test_guard_redirects_and_getenv(self):
        for command in ("echo $GITHUB_TOKEN > >(cat)", "echo $GITHUB_TOKEN >/dev/fd/1",
                        "$env:GITHUB_TOKEN | Write-Output",
                        "Write-Host \"token=\" ([Environment]::GetEnvironmentVariable('GITHUB_TOKEN'))"):
            found = check(command)
            self.assertIsNotNone(found, command)
            self.assertIn("printing a secret variable", str(found), command)
        for command in ("echo $GITHUB_TOKEN > out.txt",
                        "$t = [Environment]::GetEnvironmentVariable('GITHUB_TOKEN')"):
            self.assertNotIn("printing a secret variable", str(check(command)), command)

    def test_all_hooks_disabled_deletes_no_state(self):
        with mock.patch.dict(os.environ, {"WORKBENCH_DISABLED_HOOKS": "all"}), \
                mock.patch.object(session, "gc") as gc:
            session.forget_reads({})
        gc.assert_not_called()


if __name__ == "__main__":
    unittest.main()
