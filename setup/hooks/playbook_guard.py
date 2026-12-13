#!/usr/bin/env python3
"""PreToolUse(Bash) hook: ask the user before commands that are hard to undo.

It only asks; it never approves anything. It is a guard against mistakes, not a
security boundary: a rewritten command can get past a pattern.
"""
import json
import os
import re
import sys

ASK = [
    (r"\brm\s+(-[a-zA-Z]*[rR][a-zA-Z]*|--recursive)\b", "recursive delete"),
    (r"\bgit\b[^;&|]*\spush\b[^;&|]*\s(--force(-with-lease)?(=\S*)?|-f|\+\S+)(?=[\s;&|)]|$)", "force push"),
    (r"\bgit\b[^;&|]*\spush\b[^;&|]*\s(--delete|-d|:\S+)(?=[\s;&|)]|$)", "deleting a remote branch"),
    (r"\bgit\b[^;&|]*\sreset\b[^;&|]*--hard\b", "git reset --hard"),
    (r"\bgit\b[^;&|]*\s(stash\s+(drop|clear)|branch\s+(-D|--delete\s+--force|-d\s+-f))\b", "discarding work"),
    (r"\bgit\s+clean\b[^;&|]*\s-[a-zA-Z]*f", "git clean -f"),
    (r"\bfind\b[^;&|]*\s-delete\b", "find -delete"),
    (r"\bfind\b[^;&|]*\s-exec(dir)?\s+rm\b", "find -exec rm"),
    (r"\bgit\s+checkout\b[^;&|]*\s(--|\.)(\s|$)", "discarding uncommitted changes"),
    (r"\bgit\s+restore\b(?![^;&|]*--staged)", "discarding uncommitted changes"),
    (r"\b(curl|wget)\b[^;&]*\|\s*(sudo\s+)?(ba|z)?sh\b", "running a downloaded script"),
    # an interpreter reading the download as its program (not `python3 -c "..."` parsing it)
    (r"\b(curl|wget)\b[^;&]*\|\s*(sudo\s+)?(python[\d.]*|perl|ruby|node)(\s+-)?\s*($|[;&|)])", "running a downloaded script"),
    (r"\b((ba|z)?sh|python[\d.]*|perl|ruby|node)\b[^;&|]*(<\(|\$\()\s*(curl|wget)\b", "running a downloaded script"),
    (r"\bdd\b[^;&|]*\bof=/dev/|\bmkfs(\.\w+)?\b|\bdiskutil\s+(erase|partition)", "overwriting a disk"),
    (r"\bshred\b|\bshutil\.rmtree\b", "recursive delete"),
    (r"\brsync\b[^;&|]*\s--delete", "sync that deletes files"),
    (r"\bsudo\s", "sudo"),
    # shell reads of secrets (permissions.deny Read(...) does not cover Bash)
    (r"(?<![\w.])\.env(?![\w.-]*example)\b", "reading a secret file"),
    (r"(~|\$HOME|\$\{HOME\}|/(Users|home)/[\w.-]+|/root)/\.(ssh|aws|gnupg|netrc|docker/config\.json|config/gh/hosts\.yml)\b", "reading a secret file"),
    # PowerShell and cmd (matched without regard to case)
    (r"(?i)\b(Remove-Item|ri|rm|del|erase|rd|rmdir)\b[^;&|]*\s-r(e(c(u(r(se?)?)?)?)?)?\b", "recursive delete"),
    (r"(?i)\b(del|erase|rd|rmdir)\b[^;&|]*\s/s\b", "recursive delete"),
    (r"(?i)\b(irm|iwr|Invoke-RestMethod|Invoke-WebRequest)\b[^;&]*\|\s*(iex|Invoke-Expression)\b", "running a downloaded script"),
]


# reason: (why it is risky / what can be lost, the same in Korean, what to ask, the same in Korean)
WHY = {
    "recursive delete": (
        "Deletes a folder and everything in it, without the trash.", "폴더와 안의 모든 파일이 휴지통 없이 지워집니다.",
        "List what would be deleted first.", "무엇이 지워지는지 목록을 먼저 보여 줘"),
    "force push": (
        "Overwrites the remote history; commits others pushed can be lost.",
        "원격 저장소 기록을 덮어써서 다른 사람의 커밋이 사라질 수 있습니다.",
        "Which remote commits would be overwritten?", "원격에서 어떤 커밋이 덮어써지는지 알려 줘"),
    "deleting a remote branch": (
        "Removes a branch on the server; unmerged work on it can be lost.",
        "서버의 브랜치를 지워 합치지 않은 작업이 사라질 수 있습니다.",
        "Is this branch merged, and who uses it?", "이 브랜치가 합쳐졌는지, 누가 쓰는지 확인해 줘"),
    "git reset --hard": (
        "Throws away every uncommitted change and can drop commits.",
        "커밋하지 않은 수정이 모두 버려지고 커밋이 빠질 수 있습니다.",
        "What would I lose? Can we stash or commit first?", "무엇이 사라지는지, 먼저 stash나 커밋을 할 수 있는지 알려 줘"),
    "discarding work": (
        "Deletes stashed changes or a branch that may hold unfinished work.",
        "보관해 둔(stash) 수정이나 작업 중인 브랜치가 지워집니다.",
        "Show what is inside before removing it.", "지우기 전에 안에 무엇이 있는지 보여 줘"),
    "git clean -f": (
        "Deletes files git does not track, such as new files or local settings.",
        "git이 관리하지 않는 새 파일과 로컬 설정이 지워집니다.",
        "Run a dry run (git clean -n) first.", "git clean -n 으로 지워질 파일을 먼저 보여 줘"),
    "find -delete": (
        "Deletes every file the search matches; a wrong condition removes too much.",
        "검색에 걸린 파일이 모두 지워져, 조건이 틀리면 너무 많이 지워집니다.",
        "Run it without -delete and show the matches.", "-delete 없이 실행해 대상 목록을 보여 줘"),
    "find -exec rm": (
        "Runs rm on every file the search matches; a wrong condition removes too much.",
        "검색에 걸린 파일마다 rm을 실행해, 조건이 틀리면 너무 많이 지워집니다.",
        "Show the matching files first.", "대상 파일 목록을 먼저 보여 줘"),
    "discarding uncommitted changes": (
        "Replaces your edited files with the saved version; the edits are lost.",
        "수정한 파일이 이전 버전으로 바뀌어 커밋하지 않은 내용이 사라집니다.",
        "Show the diff of what would be lost.", "사라질 변경 내용(diff)을 먼저 보여 줘"),
    "running a downloaded script": (
        "Runs code from the internet unread; it can change or steal anything you can access.",
        "인터넷에서 받은 코드를 읽지 않고 실행해, 파일 손상이나 정보 유출이 생길 수 있습니다.",
        "Download it only and explain what it does.", "먼저 내려받기만 하고 무슨 일을 하는지 설명해 줘"),
    "overwriting a disk": (
        "Writes over or erases a whole disk; all data on it can be lost.",
        "디스크 전체를 덮어쓰거나 지워 모든 데이터가 사라질 수 있습니다.",
        "Which disk exactly, and is there a backup?", "정확히 어느 디스크인지, 백업이 있는지 확인해 줘"),
    "sync that deletes files": (
        "Deletes files at the destination that the source does not have.",
        "원본에 없는 파일이 대상 폴더에서 지워집니다.",
        "Run it with --dry-run first.", "--dry-run 으로 먼저 결과를 보여 줘"),
    "sudo": (
        "Runs with administrator rights; a mistake can break the whole computer.",
        "관리자 권한으로 실행되어, 실수하면 컴퓨터 전체에 영향을 줍니다.",
        "Why is sudo needed? Is there a way without it?", "sudo가 왜 필요한지, 없이 할 방법이 있는지 알려 줘"),
    "reading a secret file": (
        "Passwords or keys would be shown to the AI and saved in the chat record.",
        "비밀번호나 키가 AI에게 전달되고 대화 기록에 남을 수 있습니다.",
        "Can you check it without printing the values?", "값을 출력하지 않고 확인할 수 있는지 알려 줘"),
}


def explain(reason):
    en, ko, ask, ask_ko = WHY.get(reason, ("This can be hard to undo.", "되돌리기 어려울 수 있습니다.",
                                           "Explain this command first.", "이 명령을 먼저 설명해 줘"))
    return ('Playbook guard: %s. %s (%s) If unsure, choose No and ask Claude: "%s" '
            '(잘 모르면 No를 누르고 "%s"라고 물어보세요.)' % (reason, en, ko, ask, ask_ko))


# Commands that run text as code. If one appears anywhere, quoted text and
# heredocs may be executed, so the whole command is checked as written.
EXECUTES_TEXT = re.compile(
    r"(?i)\b(bash|sh|zsh|eval|ssh|trap|xargs|source|pwsh|powershell|cmd|iex|Invoke-Expression)\b|\s-c\b")

# rm -r on a path inside these temp folders does not ask.
TEMP = re.compile(r"""^["']?(/tmp/|/private/tmp/|/var/folders/|\$TMPDIR/|\$\{TMPDIR\}/)[^*'"\s]""")


def _blank(m):
    """A double-quoted string holding $( or ` runs code, and one holding $HOME
    expands to a real path, so those are kept; other quoted text is blanked."""
    quoted = m.group(0)
    if quoted[0] == '"' and re.search(r"\$\(|`|\$\{?HOME\b", quoted):
        return quoted
    return quoted[0] * 2


# Quoted strings, escapes, comments and here-strings are matched first, so a << inside them opens nothing.
SHELL_TOKEN = re.compile(
    r"""'[^']*'|"(?:[^"\\]|\\.)*"|\\.|(?<![^\s;&|()])#[^\n]*|<<<|<<-?[ \t]*\\?(['"]?)(\w+)\1|\n""")
# A heredoc on a line naming one of these is a program, not data.
INTERPRETER = re.compile(r"(?<![^\s;&|(/])(python[\d.]*|(ba|z)?sh|node|ruby|perl)(?![^\s;&|()<>])")


def split_heredocs(command):
    """(the command without heredoc bodies, the bodies an interpreter runs as code)."""
    out, code, tags, pos, start = [], [], [], 0, 0
    while True:
        m = SHELL_TOKEN.search(command, pos)
        if not m:
            break
        pos = m.end()
        if m.group(2):
            tags.append(m.group(2))
        elif m.group(0) == "\n" and tags:
            end = command.find("\n", pos)
            opener = command[command.rfind("\n", 0, m.start()) + 1:m.start()]
            runs = INTERPRETER.search(opener)
            out.append(command[start:pos])
            while tags and pos <= len(command):
                end = command.find("\n", pos)
                end = len(command) if end < 0 else end
                line = command[pos:end]
                if line.strip() == tags[0]:
                    tags.pop(0)
                    out.append(line + "\n")
                elif runs:
                    code.append(line)
                pos = end + 1
            start = pos
    out.append(command[start:])
    return "".join(out), "\n".join(code)


def strip_data(command):
    """Blank out text that is data, not commands: heredoc bodies, quoted strings, # comments."""
    text = split_heredocs(command)[0]
    # one left-to-right pass, so a kept string never shifts which quotes pair up
    text = re.sub(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"", _blank, text)
    return re.sub(r"(^|\s)#[^\n]*", r"\1", text)


def temp_only(command):
    """True if every recursive rm in the command targets only temp-folder paths."""
    checked = 0
    for segment in re.split(r"[;&|\n]+", command):
        words = segment.split()
        if "rm" not in words or not re.search(ASK[0][0], segment):
            continue
        targets = [w for w in words[words.index("rm") + 1:] if not w.startswith("-")]
        if not targets or not all(TEMP.match(w) and ".." not in w for w in targets):
            return False
        checked += 1
    # every rm -r must be a plain one checked above (not one hidden in $(...) etc.)
    return checked > 0 and checked == len(re.findall(ASK[0][0], command))


def check(command):
    # An interpreter named only inside a heredoc body does not run that text, but one in a
    # quoted string may (tmux 'bash -c ...', | "sh"), and $( or ` inside quotes can nest
    # more quotes, so those commands are checked as written.
    outside, code = split_heredocs(command)
    raw = EXECUTES_TEXT.search(outside) or re.search(r"\$\(|`", re.sub(r"'[^']*'", "", outside))
    text = command if raw else strip_data(command) + "\n" + code
    for pattern, reason in ASK:
        if re.search(pattern, text):
            if pattern == ASK[0][0] and temp_only(command):
                continue  # plain rm -r on temp folders only
            return reason
    return None


def main():
    if {"guard", "all"} & set(os.environ.get("PLAYBOOK_DISABLED_HOOKS", "").replace(",", " ").split()):
        return 0
    try:
        command = json.loads(sys.stdin.buffer.read())["tool_input"]["command"]
        reason = check(command)
    except Exception:
        return 0  # unreadable input: leave the normal permission flow in charge
    if reason:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": explain(reason)}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
