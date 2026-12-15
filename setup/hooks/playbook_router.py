#!/usr/bin/env python3
"""UserPromptSubmit hook: point a prompt at the matching workflow, in one or two short lines.

Silent for normal prompts, slash commands and prompts the scope hook already answers (vague ones).
  idea-to-app -> /idea, error or failing test -> /fix, check before saving -> /check,
  Hugging Face model pick -> /hf-models, payment/login/migration/architecture -> chief-orchestrator first.
  A prompt that belongs to another work mode gets one note to offer a one-word switch, once per session
  and mode. It also resets the orchestrate guard's per-turn file count and turns a short "yes" after
  a deny into approval. Turn off with PLAYBOOK_DISABLED_HOOKS=router.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

I = re.I
IDEA = re.compile(
    r"(?:앱|app|서비스|사이트|웹사이트|웹\s*앱|프로그램|봇|게임|도구|툴|시스템|제품|플랫폼)[을를은는이가]?\s*"
    r"(?:하나\s*)?(?:만들고\s*싶|만들어\s*보고\s*싶|만들까|만들어\s*줘|만들어\s*주세요|개발하고\s*싶)"
    r"|아이디어\s*(?:가|를|좀)?\s*(?:있|하나|생각|떠올)"
    r"|\b(?:build|make|create|develop)\s+(?:me\s+)?(?:an?|the)\s+(?:\w+\s+){0,3}(?:app|application|website|web\s?site|bot|game|tool|saas|service|platform)\b"
    r"|\bi\s+(?:want|wanna|would like)\s+to\s+(?:build|make|create)\b"
    r"|\bidea\s+for\s+(?:an?\s+)?(?:app|website|product)\b", I)
FIX = re.compile(
    r"(?:에러|오류|버그|예외)\s*(?:가\s*|이?\s*)?(?:나|났|남|발생|떠|뜨)"
    r"|테스트\s*(?:가|도|들이)?\s*(?:깨|실패|안\s*돼|안\s*돼요|fail)|안\s*돌아가|작동\s*(?:이\s*)?안\s*(?:해|돼|되)"
    r"|Traceback \(most recent call last\)|\bat\s+\S+\s+\([^)\n]*:\d+:\d+\)|\b\w*(?:Error|Exception):\s*\S"
    r"|\b(?:tests?\s+(?:are\s+|is\s+)?(?:failing|failed|broken)|(?:getting|got|throws?|threw)\s+(?:an?\s+)?(?:error|exception)"
    r"|(?:is|it'?s|are)\s+(?:crashing|broken)|crash(?:es|ed)\b|stack\s?trace)\b"
    r"|\bexit code [1-9]", I)
CHECK = re.compile(
    r"(?:커밋|푸시|배포|저장|올리기?|제출)(?:하기|해도|하기\s*전)?\s*(?:하기\s*)?전에?\s*(?:한\s*번\s*)?(?:확인|점검|검토|체크)"
    r"|(?:저장|커밋|푸시|올려)\s*해도\s*(?:돼|될까|되나|괜찮)"
    r"|\b(?:before\s+(?:i\s+)?(?:commit|push|ship|merge)|(?:ok|safe|ready)\s+to\s+(?:commit|push|merge|ship)|can\s+i\s+(?:commit|push))\b"
    r"|\bcheck\s+(?:it|this|everything)\s+before\s+(?:i\s+)?(?:commit|push)", I)
HF = re.compile(
    r"허깅\s*페이스.{0,12}(?:모델|추천)|(?:모델|추천).{0,12}허깅\s*페이스|hugging\s?face.{0,30}(?:model|recommend)"
    r"|\b(?:recommend|pick|choose|suggest|best)\b.{0,25}\b(?:local\s+llm|open[- ]source\s+(?:llm|model)|hf\s+model)"
    r"|\blocal\s+(?:llm|model)s?\b|로컬\s*(?:llm|모델|엘엘엠)", I)
L3 = re.compile(
    r"결제\s*(?:(?:연동|시스템|기능|모듈)\s*)?(?:(?:을|를)\s*)?(?:연동|구현|붙|추가|개발|만들)"
    r"|(?:결제|로그인|회원가입|인증)\s*(?:(?:기능|시스템)\s*)?(?:(?:을|를)\s*)?(?:연동|구현|개발|붙여|추가해)"
    r"|(?:db|디비|데이터베이스)\s*마이그레이션|마이그레이션\s*(?:해|하자|작업|계획|스크립트)|아키텍처\s*(?:설계|다시|재설계|바꿔)|전체\s*(?:리팩토링|리팩터링|재작성)"
    r"|\b(?:implement|add|build|integrate|set\s?up|create)\s+(?:\w+\s+){0,2}(?:payments?|billing|checkout|login|oauth|authentication|auth)\b"
    r"|\b(?:payment|stripe|oauth)\s+integration\b|\b(?:db|database|schema)\s+migration\b|\bmigrate\s+(?:the\s+)?(?:db|database)\b"
    r"|\b(?:design|redesign|rework)\s+(?:the\s+)?architecture\b|\b(?:full|whole|entire|complete)\s+(?:code\s?base\s+)?refactor"
    r"|실거래|자동\s*매매|주문\s*로직|\blive\s+trading\b|동시성|레이스\s*컨디션|\bconcurrency\b|\brace\s+conditions?\b"
    r"|보안\s*(?:취약점|감사|수정|강화)|권한\s*(?:체크|관리|시스템)|\bsecurity\s+(?:audit|fix|hardening)\b|\brbac\b|\bpermission\s+system\b", I)

# mode -> (what a prompt must look like to belong there)
MODES = {
    "document": re.compile(
        r"(?:보고서|제안서|기획서|ppt|파워포인트|슬라이드|발표\s*자료|공문|계획서).{0,12}(?:써|작성|만들|초안)"
        r"|\b(?:write|draft|prepare|create)\s+(?:\w+\s+){0,3}(?:report|proposal|presentation|slide\s?deck|slides|ppt|whitepaper)\b", I),
    "data": re.compile(
        r"(?:\.(?:csv|xlsx|xls)\b|\bsql\b|데이터\s*셋|dataset|엑셀).{0,40}(?:분석|통계|집계|피벗|차트|그래프|analy[sz]|pivot|aggregate|summar)"
        r"|(?:분석|통계|집계|analy[sz]e).{0,40}(?:\.(?:csv|xlsx|xls)\b|데이터\s*셋|dataset|엑셀)", I),
    "research": re.compile(
        r"시장\s*(?:조사|규모|분석)|팩트\s*체크|사실\s*확인|경쟁사\s*(?:조사|분석)|최신\s*동향|논문\s*조사|웹\s*(?:검색|조사)"
        r"|\b(?:market\s+(?:research|size|analysis)|fact[- ]?check|competitor\s+(?:research|analysis)|literature\s+review|deep\s+research)\b", I),
    "coding": re.compile(
        r"(?:함수|버그|리팩토링|디버그|코드\s*(?:수정|짜|작성|리뷰)|테스트\s*코드|엔드포인트)"
        r"|\b(?:function|bug|refactor|debug|unit\s+tests?|endpoint|pull\s+request)\b|\.(?:py|js|ts|tsx|jsx|go|rs|java)\b", I),
}
SWITCH = ("Mode note: this looks like {m} work but the current mode is {c}. Before starting, offer the user a one-word "
          "(\"응\") switch via the /{m} skill, then continue in their answer's mode.")
L3_NOTE = ("Router: this is large or high-risk work (L3). Invoke the chief-orchestrator right away: plan first, show the plan "
           "in plain language, and wait for the user's OK before any edit.")
ROUTES = (
    (L3, L3_NOTE),
    (IDEA, "Router: the user wants to build something new. Follow the /idea skill workflow (clarify, then plan, then build)."),
    (FIX, "Router: this is an error or failing test. Follow the /fix skill workflow (reproduce, find the cause, minimal fix, verify)."),
    (CHECK, "Router: the user wants a check before saving. Follow the /check skill workflow and report before any commit."),
    (HF, "Router: this is a model pick. Follow the /hf-models skill."),
)
YES_WORDS = frozenset((
    "응 네 예 넵 좋아 좋아요 진행 진행해 진행해줘 진행해주세요 승인 ok okay yes yep yeah proceed approve approved sure 그래 ㅇㅇ"
).split())
YES_REPEAT = {"응": "응", "네": "네", "예": "예"}


CODE_TOKEN = re.compile(r"`|/|\\|\.(?:py|pyw|ts|tsx|js|jsx|mjs|json|md|yml|yaml|toml|sh|go|rs|java|sql|html|css|txt)\b", I)
ACTION = re.compile(r"\b(?:fix|delete|add|remove|write|change|refactor|rename|create)\b|고쳐|삭제|추가|수정|바꿔|만들", I)


HEDGE = re.compile(r"\b(?:but|first|however|instead|wait)\b|근데|그런데|하지만|먼저|대신|잠깐", I)


def is_yes(prompt):
    """A short reply (<= 5 words) whose first word is a whole yes word. Linear: split, count, set lookup."""
    words = prompt[:4000].split()
    if not words or len(words) > 5:
        return False
    if CODE_TOKEN.search(prompt[:4000]) or ACTION.search(prompt[:4000]):
        return False  # "go fix auth.py" is a new request, not an approval
    if "?" in prompt or "？" in prompt or HEDGE.search(prompt[:4000]):
        return False  # a question or a condition is not an approval
    first = words[0].strip(".,!~").lower()
    if first == "go":
        return " ".join(w.strip(".,!~").lower() for w in words) in ("go", "go ahead")
    return first in YES_WORDS or (bool(first) and first[0] in YES_REPEAT and set(first) == {first[0]})


REQUEST = re.compile(r"\b(?:please|can\s+you|could\s+you|build|implement|add|fix|refactor|rewrite|create|make|change|remove|delete)\b|해\s*줘|해\s*주세요|해줄래|만들|구현|고쳐|수정|리팩토링|바꿔|추가|삭제", I)
ASKING = re.compile(r"^\s*(?:what(?:'s|\s+is|\s+are)|why|how\s+(?:does|do|is)|explain)\b|뭐야|뭔가요|뭐예요|설명|알려\s*줘", I)


def asking(text):
    """A plain question about a topic (not a request to change something): it must not arm the guard."""
    text = text[:4000]
    if REQUEST.search(text):
        return False
    return text.rstrip().endswith(("?", "？")) or bool(ASKING.search(text))


NO = re.compile(r"아니|안\s*돼|하지\s*마|말아|취소|중지|멈춰|\b(?:no|nope|don'?t|do\s+not|stop|cancel|wait|not)\b", I)


def config_dir():
    return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")


def current_mode():
    try:
        with open(os.path.join(config_dir(), "mode"), encoding="utf-8", errors="ignore") as f:
            mode = f.read().lstrip("﻿").split("\n")[0].strip().lower()
    except OSError:
        return "coding"
    return mode if mode in MODES else "coding"


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            state = json.load(f)
        if isinstance(state, dict):
            return state
    except (OSError, ValueError):
        pass
    return {}


def save(path, state):
    from playbook_state import write_json_atomic
    write_json_atomic(path, state)


def arm(folder, key, data, keep_approved=False):
    """A new L3 prompt: forget the old approval and deny, and remember where the transcript is now.
    A prompt that itself approved the pending deny keeps that approval."""
    try:
        size = os.path.getsize(data["transcript_path"])
    except (OSError, KeyError, TypeError):
        size = 0
    state = {"arm_offset": size, "turn_files": []}
    if keep_approved:
        state["approved"] = True
    save(os.path.join(folder, "orch-%s.json" % key), state)


def reset_turn(folder, key, prompt):
    """New turn: clear the file count; a short yes after a deny approves. True when this prompt approved."""
    prompt = prompt[:4000]
    path = os.path.join(folder, "orch-%s.json" % key)
    if not os.path.isfile(path):
        return False
    state = load(path)
    yes = bool(state.get("pending")) and is_yes(prompt) and not NO.search(prompt)
    if yes:
        state["approved"] = True
    state.update(turn_files=[], pending=False)
    save(path, state)
    return yes


def mode_note(folder, key, prompt):
    current = current_mode()
    target = next((m for m in ("document", "data", "research", "coding") if m != current and MODES[m].search(prompt)), None)
    if not target or not key:
        return None
    path = os.path.join(folder, "router-%s.json" % key)
    state = load(path)
    seen = state.get("nudged") if isinstance(state.get("nudged"), list) else []
    if target in seen:
        return None
    save(path, {"nudged": seen + [target]})
    return SWITCH.format(m=target, c=current)


def route(prompt, folder, key):
    notes = []
    for pattern, note in ROUTES:
        if pattern is L3 and asking(prompt):
            continue
        if pattern.search(prompt):
            notes.append(note)
            break
    extra = mode_note(folder, key, prompt)
    if extra:
        notes.append(extra)
    return "\n".join(notes)


def main():
    off = {"router", "all"} & set(os.environ.get("PLAYBOOK_DISABLED_HOOKS", "").replace(",", " ").split())
    try:
        from playbook_state import state_dir, state_key
        data = json.loads(sys.stdin.buffer.read())
        prompt = str(data["prompt"])[:4000]
        folder, key = state_dir(), state_key(data.get("session_id"))
        approved = reset_turn(folder, key, prompt) if key else False
        text = prompt.strip()
        if off or not text or text.startswith(("/", "<")):
            return 0
        text = text[:4000]
        l3 = bool(L3.search(text)) and not asking(text)
        if key and l3:
            arm(folder, key, data, approved)
        try:
            from playbook_scope import vague
            if not {"scope", "all"} & set(os.environ.get("PLAYBOOK_DISABLED_HOOKS", "").replace(",", " ").split()) and vague(text):  # the scope hook answers; only a large-work phrase also reaches the orchestrator
                note = L3_NOTE if l3 else ""
                if note:
                    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": note}}))
                return 0
        except Exception:
            pass
        note = route(text, folder, key)
    except Exception:
        return 0
    if note:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": note}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
