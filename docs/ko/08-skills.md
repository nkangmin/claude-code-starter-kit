# 08. 스킬 (슬래시 명령)

**무엇** 반복하는 절차를 `.claude/skills/<name>/SKILL.md`로 만들어 `/name`으로 실행한다. 예전 `.claude/commands/<name>.md`도 아직 동작한다. 스킬 폴더에는 스크립트도 넣을 수 있다.

**어떻게** ([skills](../../templates/agent-pipeline/.claude/skills))
- frontmatter: `name`, `description`, `argument-hint`, `model`. 행동하는 절차(round, post-mortem)에는 `disable-model-invocation: true`를 넣어 사람만 시작하게 한다. 인자는 `$ARGUMENTS`로 들어온다.
- 본문은 번호 붙인 절차. 스크립트 종료 코드로 갈린다(예: 0 진행, 10 반복, 20 중단).
- 끝에 "절대 규칙" 절을 둔다. 시작, 중지, 라운드, 모드, 사후 분석은 각각 별도 명령이다. 사후 분석 명령은 분석만 하고 아무 행동도 실행하지 않는다.
- 다른 도구는 `.agents/skills/`를 읽지만 Claude Code는 읽지 않는다. 원본은 `.claude/skills/` 쪽에 둔다.
- 다른 도구를 위해 규칙은 `AGENTS.md`에 두고, `CLAUDE.md`에는 두 번째 사본 대신 `@AGENTS.md`(가져오기)를 넣는다.
- 설정 자체를 확인한다. 깨진 frontmatter나 없는 훅 경로는 조용히 실패한다. [agnix](https://github.com/agent-sh/agnix) 같은 린터가 있고, 여기서는 단위 테스트가 훅을 덮는다.

**예시** [round/SKILL.md](../../templates/agent-pipeline/.claude/skills/round/SKILL.md)의 앞부분: 종료 코드로 갈리는 번호 절차, 그리고 절대 규칙.
```markdown
---
name: round
disable-model-invocation: true
description: One round of agent work
argument-hint: "[round]"
---
0. If `python3 scripts/usage_gate.py` exits with 10, stop.
1. Run `python3 scripts/engine_filter.py` and read `data/engine_plan.md`. Call only the listed agents. If there are none, finish.
...
## Absolute rules
- Never overturn a VETO or skip the check.
```
일반 프로젝트용 `/team`(작업 크기 판단과 에이전트 구성 제안)과 `/handoff`(인계 노트), `/kit-init`(확인한 명령으로 짧은 프로젝트 CLAUDE.md), `/hf-models`(Hugging Face 모델 찾기, 비교, 불러오기 코드), 그리고 `/document`, `/coding` 명령은 [templates/basic](../../templates/basic)에 있다.

**스킬 찾기** [vercel-labs/skills](https://github.com/vercel-labs/skills)(GitHub 별 약 42k)는 `find-skills` 스킬과 `skills` CLI(레지스트리 skills.sh)를 준다. Node.js 22.20+가 필요하다.
- `npx skills find <query>`로 찾고, `npx skills add <owner/repo> -s <skill> -g -a claude-code`로 `~/.claude/skills/`에 전역 설치하고, `npx skills update`, `npx skills remove`로 갱신과 삭제를 한다.
- CLI는 skills.sh 보안 검사를 돌린다. `--bypass-audit`로 끄지 않는다. `DISABLE_TELEMETRY=1`이면 텔레메트리가 꺼진다.
- 설치 전에 SKILL.md를 읽는다. 읽지 않은 스킬에는 `-y`를 쓰지 않는다. find-skills 자체 지시는 `-g -y`를 권하지만 따르지 않는다.
- 켜 둔 스킬과 플러그인은 하나마다 설명이 모든 세션에 더해진다. 그러니 적게 더한다.
- 관리자 권한 없이 Node 설치: nodejs.org에서 공식 tarball을 받고, `shasum -a 256 -c`로 SHASUMS256.txt와 대조하고, `~/.local/lib` 아래에 풀고, node, npm, npx를 PATH에 있는 폴더에 링크한다.
- Node가 없으면 SkillDB 플러그인은 찾기와 미리보기만 한다(전체 내용은 유료 키가 필요하고 운영자가 확인되지 않았다). 추천하지 않는다.

**추천 스킬**
- `/team`: 작업 크기 판단과 에이전트 구성 제안(이 키트).
- `/handoff`: 인계 노트 쓰기(이 키트).
- `/kit-init`: 확인한 명령으로 짧은 프로젝트 CLAUDE.md(이 키트).
- `/hf-models`: Hugging Face 모델 찾기, 비교(최대 5개: 파라미터, 라이선스, gated, 다운로드 수, 갱신일), 불러오기 코드. Hugging Face 커넥터가 있으면 쓰고 없으면 공개 API를 쓴다. HF_TOKEN을 대화에서 묻지 않는다. 가중치를 받기 전에 다운로드 크기를 밝히고 OK를 기다린다(이 키트).
- `/document`와 `/coding`: 커넥터, 플러그인, 스킬을 읽고 무엇을 켜고 끌지 창에 보여 준다(커넥터는 승인을 받아 바꾼다)(이 키트).
- plugin-dev(Anthropic): 플러그인, 에이전트, 스킬 검증.
- code-review, Claude Security(Anthropic): 리뷰와 보안.
- commit-commands(Anthropic): 커밋과 PR 명령.

Anthropic 플러그인은 앱의 플러그인 디렉터리나 `/plugin`에서 설치한다. 커넥터는 [07](07-mcp.md)에 있다.

**작업별 도구** `/document`와 `/coding`은 커넥터, 플러그인, 스킬을 읽고 그 종류의 작업에 무엇을 켜고 끌지 창에 보여 준다. 커넥터는 승인을 받아 바꾼다. 아무것도 설치하지 않는다. claude.ai에서 동기화된 플러그인은 앱 창이나 claude.ai 설정에서만 바꿀 수 있다. `claude plugin details <name>`은 플러그인이 늘 차지하는 토큰 비용을 보여 준다.

**한계** 한쪽만 고치면 사본끼리 어긋난다. 스킬은 지시일 뿐 아무것도 강제하지 않는다.
