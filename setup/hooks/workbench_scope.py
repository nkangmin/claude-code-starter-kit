#!/usr/bin/env python3
"""UserPromptSubmit hook: a broad, vague change request gets a short confirmation first.

"Fix everything" or "refactor it" can turn into edits across dozens of files. When a short
prompt asks for that and names no file, Claude is told to state the goal, the files and the
risk and wait for a yes. Turn off with WORKBENCH_DISABLED_HOOKS=scope.
"""
import json
import os
import re
import sys

LONG = 200  # a longer prompt has said enough about what it wants

# Korean imperative verbs. The lookahead drops "고쳐도 돼?", "정리해야 할까", "수정해서", "고쳐졌어".
ACT = (r"(?:(?:고쳐|바꿔|다듬어|손\s*(?:좀\s*)?봐)(?![도서야졌짐])|고치자"
       r"|(?:수정|정리|개선|리팩토링|리팩터링|리팩|최적화|해결|업그레이드)\s*(?:좀\s*)?(?:해(?![도서야])|하자|부탁|시켜))")
# "다" only as its own word or glued to a verb (not 다크, 다운로드); "전체 선택" names a button.
ALL = r"(?:(?<![가-힣])(?:싹\s*)?다(?=\s|고|바꿔|수정|정리|개선|해결|최적|리팩|손|업그)|전부|(?:모두|전체)(?!\s*(?:선택|화면|보기|해제|동의))|싹|알아서|몽땅|죄다|통째로|전반적|모든)"
FILLER = r"(?:(?:이거|이것|이\s|그냥|제발|좀|내|우리|왜|이게|지금|더)\s*)*"
KOREAN = (
    ALL + r".{0,12}?" + ACT
    + r"|^" + FILLER + r"(?:(?:코드|프로젝트|앱|사이트|웹사이트|프로그램|버그|에러|오류|문제|디자인)(?:들)?(?:을|를|점)?\s*)(?:좀\s*)?" + ACT
    + r"|^" + FILLER + r"(?:리팩토링|리팩터링|리팩|최적화|개선|정리)\s*(?:좀\s*)?(?:해|하자|부탁)(?![도서야])"
    + r"|^" + FILLER + r"(?:안\s*(?:돼|되|됨|돌아|작동)[가-힣]{0,3}|작동\s*(?:이\s*)?안\s*[가-힣]{1,3}|에러\s*(?:나|남|남아)[가-힣]{0,2}|이상해[가-힣]?)"
    r"[\s.,?!~ㅠㅜ]*(?:좀\s*)?" + ACT
    + r"|(?:프로덕션|상용|배포|출시)\S*\s*(?:수준|준비|가능|레벨|급|되게|할\s*수\s*있게).{0,12}?(?:만들|해\s*[줘주]|바꿔)"
    + r"|^" + FILLER + r"(?:좋게|완벽하게|깔끔하게|예쁘게)\s*(?:좀\s*)?(?:만들어|바꿔|해\s*[줘주]|" + ACT + ")")

# Nothing but "this / here" and a verb, or a feature to add with no file or detail.
PLEASE = r"(?:\s*(?:줘|주세요|줄래|주라))?[\s.,!?~ㅠㅜ]*$"
ADD = r"(?:(?:추가|구현)\s*(?:좀\s*)?(?:해|부탁해?)|(?:넣어|붙여|만들어))"
LEADIN = r"^(?:(?:제발|그냥|이제|좀|혹시)\s*)*"
KOREAN += (
    "|" + LEADIN + r"(?:이거|이것|저거|여기|이\s?부분|이쪽)(?:을|를|는|도)?\s*(?:좀\s*)?" + ACT + PLEASE
    + "|" + LEADIN + r"(?:여기|이거|이\s?(?:앱|프로젝트|사이트|코드|화면|페이지))(?:에|에다|에다가|에도)\s.{1,20}?" + ADD + PLEASE
    + "|" + LEADIN + r"(?:[가-힣A-Za-z]{1,8}\s){0,2}기능(?:을|도|\s좀)?\s*(?:좀\s*)?" + ADD + PLEASE)

VERB = r"(?:fix|clean(?:\s|-)?up|clean|refactor|improve|rewrite|optimi[sz]e|update|polish|tidy(?:\s+up)?|overhaul|moderni[sz]e|debug|solve|resolve)"
END = r"(?=\s*(?:$|[.,!?;]|and\b|so\b|please\b|for me\b))"
LEAD = r"^(?:(?:please|pls|can you|could you|just|hey)[\s,]+)*"
ENGLISH = (
    r"\b" + VERB + r"\b.{0,20}?\b(?:everything|all of (?:it|them|this)|(?:the )?(?:whole|entire) \w+"
    r"|all (?:(?:the|my|of the|these|those) )?(?:issues|bugs|errors|warnings|problems|code|files)"
    r"|(?<!\bin )(?<!\bon )(?<!\bof )(?<!\bfor )(?:the|this|my|our) (?:code(?:\s?base)?|project|app|repo|site|website)" + END + r")\b"
    r"|" + LEAD + r"(?:refactor|clean(?:\s|-)?up|improve|optimi[sz]e|polish|tidy(?: up)?) (?:it|this|that|things)"
    r"(?: up)?(?: please)?[\s.!?]*$"
    r"|" + LEAD + r"(?:improve|optimi[sz]e) (?:the )?(?:performance|speed|design|ui)(?: please)?[\s.!?]*$"
    r"|\bmake (?:it|this|everything|(?:the|my|this) (?:code|app|project|site|website)) (?:(?:more )?production[- ]ready"
    r"|(?:better|work|perfect|clean(?:er)?|nicer|faster)" + END + r")"
    r"|^(?:why )?(?:(?:it|this|the app|something) (?:is )?(?:doesn'?t work|isn'?t working|not working|broken)|nothing works)"
    r".{0,15}?\bfix\b"
    r"|" + LEAD + r"(?:fix|change|update|edit|tweak) this(?: a (?:bit|little))?(?: please)?[\s.!?]*$"
    r"|" + LEAD + r"add (?:(?:a|an|some|the|new) )*(?:\w+ )?(?:feature|functionality)"
    r"(?: (?:here|to (?:this|it|(?:the|my) app)))?(?: please)?[\s.!?]*$"
    r"|" + LEAD + r"add (?:\w+ ){0,3}(?:here|to this)(?: please)?[\s.!?]*$")
VAGUE = re.compile(KOREAN + "|" + ENGLISH, re.I)

# The request already says where to look: a file, path, identifier, line number or error text.
NAMED = re.compile(
    r"`|(?i:[\w/-]+\.(?:py|js|jsx|ts|tsx|go|rs|cs|java|kt|rb|php|c|h|cpp|swift|md|json|ya?ml|toml|html|css|sh|sql|txt)\b)"
    r"|\w\(\)|[A-Za-z]_[A-Za-z]|\b[a-z]+[A-Z]\w*|[A-Za-z]+(?:Error|Exception)\b|(?i:\b(?:error|exception):\s*\S)"
    r"|(?i:\bline \d+)|\d+\s*(?:번째\s*)?(?:줄|라인)|[A-Za-z0-9_-]+/[A-Za-z0-9_-]+/?|\"[^\"]{6,}\"|'[^']{12,}'")
# Questions and "do not" are not change requests.
ASKING = re.compile(
    r"(?i)^(?:how|what|should|is|are|does|do|did|which|when|where|would|have|has|explain|tell me|don'?t|never)\b"
    r"|\bhow (?:to|do|can|would|should)\b|\bexplain\b|방법|어떻게|설명")
NOTE = ("Workbench: this request is broad. Before editing any file, reply in the user's language with only: "
        "(1) the goal as you understand it, one line; (2) the files or folders (scope) you would change; "
        "(3) risk: low, medium or high, why, and how to undo (Esc stops, /rewind goes back, or git); "
        "(4) ask whether to proceed. Then wait.")


def vague(prompt):
    text = prompt.strip()
    return bool(text) and len(text) <= LONG and not text.startswith(("/", "<")) \
        and not NAMED.search(text) and not ASKING.search(text) and bool(VAGUE.search(text))


def main():
    if {"scope", "all"} & set(os.environ.get("WORKBENCH_DISABLED_HOOKS", "").replace(",", " ").split()):
        return 0
    try:
        hit = vague(str(json.loads(sys.stdin.buffer.read())["prompt"]))
    except Exception:
        return 0
    if hit:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": NOTE}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
