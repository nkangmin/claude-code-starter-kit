"""directory/ is the Markdown-only edition listed in the Claude directory."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LITE, FULL = ROOT / "directory", ROOT / "setup"

# The directory refuses commands, addresses and settings file names, so lite words these differently.
ARGS = ("Request: $ARGUMENTS", "The request is the text typed after the command.")
TOKEN = ("never ask for `HF_TOKEN`", "never ask for a Hugging Face access token")
W = {
 "agents/chief-orchestrator.md": [(" Also usable as the main agent with claude --agent.", ""), TOKEN],
 "agents/implementer.md": [TOKEN],
 "agents/reviewer.md": [("`HF_TOKEN` hardcoded", "a Hugging Face access token hardcoded")],
 "agents/guide.md": [("(.env, keys)", "(passwords, keys)")],
 "skills/safe-ask/SKILL.md": [ARGS],
 "skills/orchestrate/SKILL.md": [("Task: $ARGUMENTS", "The task is the text typed after the command."), TOKEN,
    ("suggest `/model opusplan`", "suggest switching to a stronger planning model")],
 "skills/kit-init/SKILL.md": [
    ("Write a short, verified CLAUDE.md for this project", "Write short, verified project instructions"),
    ("a project CLAUDE.md of at most 15 lines that holds", "a project instructions file (the one Claude Code loads at the start of each session, in the project root) of at most 15 lines that holds"),
    ("Notes from the user: $ARGUMENTS", "Notes from the user are the text typed after the command."),
    ("Read only the manifests that exist: `package.json` scripts, `pyproject.toml`, `setup.cfg`, `Makefile`, `justfile`, `Cargo.toml`, `go.mod`, `pom.xml`, `build.gradle*`, CI files under `.github/workflows/`, and the README's setup section.",
     "Read only what exists of the package manifests, build files, CI workflow files and the README's setup section."),
    ("required environment variables (names only, never values)", "required environment variables (names only, never values)"),
    ("No `CLAUDE.md` yet:", "No instructions file yet:"),
    ("A `CLAUDE.md` already exists:", "An instructions file already exists:"),
    (re.compile(r"\n- If `\.claude/settings\.json`[^\n]*"), ""),
 ],
}
def lite(name, text):
    text = text.replace("starter-kit:", "starter-kit-lite:").replace(" or PLAYBOOK_COACH=1)", ")")
    for old, new in W.get(name, []):
        if isinstance(old, re.Pattern):
            text, n = old.subn(new, text); assert n == 1, (name, old.pattern)
        else:
            assert old in text, (name, old); text = text.replace(old, new)
    return text
# What the directory check refused (link fields in plugin.json and the LICENSE are allowed).
REFUSED = re.compile(r"https?://|huggingface\.co|\$[A-Z{]|HF_TOKEN|CLAUDE\.md|\.env\b|settings(\.local)?\.json"
                     r"|package\.json|\bnpm\b|\bpip\b|\binstalls?\b| --[a-z]|/plugin |/model |\bhooks?\b", re.I)


class DirectoryEdition(unittest.TestCase):
    def test_only_data_files(self):
        extra = [p.name for p in LITE.rglob("*") if p.is_file()
                 and p.suffix not in (".md", ".json", ".png") and p.name not in ("LICENSE", ".DS_Store")]
        self.assertEqual(extra, [])
        self.assertFalse((LITE / "hooks").exists())

    def test_manifest_follows_full_kit(self):
        lite, full = (json.loads((d / ".claude-plugin/plugin.json").read_text("utf-8")) for d in (LITE, FULL))
        self.assertEqual(lite["version"], full["version"])
        self.assertNotIn("network", lite)

    def test_copies_match_full_kit(self):
        names = [f"agents/{p.name}" for p in (FULL / "agents").glob("*.md")]
        names += [f"skills/{s}/SKILL.md" for s in ("handoff", "safe-ask", "kit-init", "orchestrate")]
        for name in names:
            want = lite(name, (FULL / name).read_text("utf-8"))
            self.assertEqual((LITE / name).read_text("utf-8"), want, name)

    def test_no_text_the_directory_refuses(self):
        for path in [*LITE.rglob("*.md"), LITE / ".claude-plugin/plugin.json"]:
            text = path.read_text("utf-8")
            if path.suffix == ".json":
                text = re.sub(r'"(homepage|repository|privacyPolicyUrl)": "[^"]*"', "", text)
            self.assertEqual([m.group() for m in REFUSED.finditer(text)], [], path.relative_to(LITE))


if __name__ == "__main__":
    unittest.main()
