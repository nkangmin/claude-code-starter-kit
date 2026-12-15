# 20. 이 설정의 근거

2026년 11~12월에 읽었다. "초록만"은 숫자와 한계를 초록에서 가져왔고 본문은 읽지 않았다는 뜻이다. 긴 문서는 일부는 원문으로, 일부는 요약으로 읽었다. 각 출처의 숫자는 그쪽 자체 측정이다. 원문 링크와 세부 내용은 [영어판](../en/20-evidence.md)이 기준이다.

## 연구
| 출처 | 읽은 범위 | 발견 | 쓴 곳 | 한계 |
|---|---|---|---|---|
| [Evaluating AGENTS.md](https://arxiv.org/abs/2602.11988) | 초록만 | 컨텍스트 파일은 대체로 성공률을 올리지 못했고 추론 비용을 평균 20% 넘게 늘렸다. 표준이 아닌 관행에서는 유용 | 규칙은 적게, 저장소 개요는 쓰지 않음([02](02-writing-claude-md.md)) | 사용자 전체 규칙이 아니라 저장소 파일을 측정 |
| [How Many Instructions Can LLMs Follow at Once?](https://arxiv.org/abs/2507.11538) | 초록만 | 최고 모델도 지시 500개에서 정확도 68%, 앞쪽 지시에 치우침 | 규칙은 적게, 중요한 것을 먼저 | 코딩이 아닌 키워드 과제 |
| [Lost in the Middle](https://arxiv.org/abs/2307.03172) | 초록만 | 긴 입력의 중간 정보는 덜 쓰인다 | 작업 컨텍스트를 작게 | QA 과제, 오래된 모델 |
| [The Complexity Trap](https://arxiv.org/abs/2508.21433) | 초록만 | 오래된 도구 출력 가리기가 비용을 절반으로 줄이고 LLM 요약과 비슷한 성능 | 압축 지시에서 원본 출력은 버림 | 여기서 쓴 설정 중 가리기를 직접 하는 것은 없음 |
| [Context Rot](https://www.trychroma.com/research/context-rot) | 보고서 대부분 | 시험한 18개 모델 모두 입력이 길수록 정확도가 떨어짐 | 더 이른 압축, `/clear` | 합성·좁은 과제, 업체 보고서 |

## Anthropic 문서와 글
| 출처 | 쓴 곳 |
|---|---|
| [Best practices](https://code.claude.com/docs/en/best-practices) | 근거로 검증, 강제는 글이 아니라 훅으로. 누가 정하나 표, 프롬프트 전후 비교, `Stop` 훅 예, 버려도 되는 습관([01](01-daily-workflow.md), [03](03-review-and-verification.md)) |
| [Memory](https://code.claude.com/docs/en/memory) | 짧은 `CLAUDE.md`, 파일 위치, 가져오기, 200줄 아래([02](02-writing-claude-md.md)) |
| [Hooks](https://code.claude.com/docs/en/hooks), [Permissions](https://code.claude.com/docs/en/permissions) | 훅 입출력 형식, deny 규칙 문법과 빈틈([11](11-hook-guard.md)) |
| [Permission modes](https://code.claude.com/docs/en/permission-modes), [Sandboxing](https://code.claude.com/docs/en/sandboxing) | 모드 표, 모든 모드의 deny, 샌드박스가 덮는 것과 아닌 것([04](04-permissions-sandbox.md)) |
| [Sessions](https://code.claude.com/docs/en/sessions), [Checkpointing](https://code.claude.com/docs/en/checkpointing) | 이어가기, 갈라치기, 기록 보관, `/rewind`([05](05-sessions-handoff.md), [01](01-daily-workflow.md)) |
| [Common workflows](https://code.claude.com/docs/en/common-workflows) | plan mode, `--worktree`, `.worktreeinclude`([06](06-parallel-work.md)) |
| [MCP](https://code.claude.com/docs/en/mcp) | `claude mcp add`, 범위, `${VAR}`, 출력 상한, tool search([07](07-mcp.md)) |
| [Subagents](https://code.claude.com/docs/en/sub-agents), [Model configuration](https://code.claude.com/docs/en/model-config) | 세 단계 중첩, frontmatter, 모델 우선순위, `opusplan`, 내장 에이전트 모델, 팀 비용([12](12-model-selection.md), [14](14-agent-organization.md)) |
| [Skills](https://code.claude.com/docs/en/skills), [Headless](https://code.claude.com/docs/en/headless), [Scheduled tasks](https://code.claude.com/docs/en/scheduled-tasks) | 스킬 이전, `structured_output`, `--bare`, 턴·예산 상한, `/loop`([08](08-skills.md), [15](15-json-handoff.md), [19](19-unattended-runs.md)) |
| [Plugins reference](https://code.claude.com/docs/en/plugins-reference), [Plugin marketplaces](https://code.claude.com/docs/en/plugin-marketplaces) | `plugin.json`, `hooks/hooks.json`, 하위 폴더 마켓플레이스([13](13-install.md)) |
| [Harness design for long-running apps](https://www.anthropic.com/research/harness-design-long-running-apps), [Effective harnesses](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents) | 별도의 회의적 평가자, 세션 사이 진행 파일과 git([16](16-code-veto.md), [19](19-unattended-runs.md)) |
| [Multi-agent research system](https://www.anthropic.com/research/multi-agent-research-system) | 약 15배 토큰으로 90.2% 향상([14](14-agent-organization.md)) |
| [Honeytokens](https://www.anthropic.com/research/honeytokens) | 탈출의 약 93%를 막았을 것([11](11-hook-guard.md)) |
| [Components of agent memory](https://www.anthropic.com/research/components-of-agent-memory) | 메모리를 어떻게가 아니라 무엇을 위해 쓰는지 말하기([09](09-memory.md)) |
| [Demystifying evals](https://www.anthropic.com/research/demystifying-evals-for-ai-agents) | 실제 실패 20~50개로 시작, 일관성은 pass^k([13](13-install.md)) |

CLI 옵션은 Claude Code 2.1.332에서 확인했다. `python3 tools/check_docs.py`가 문서 속 `claude` 옵션을 설치된 CLI와 대조한다.

## 커뮤니티 저장소
스타, 다운로드, 추천이 많은 Claude Code·에이전트 저장소의 README를 읽었다. 받아들인 아이디어:
- 최소 변경, 위험한 로직엔 작은 테스트(andrej-karpathy-skills, ponytail) → 전역 규칙 두 줄.
- 출력을 자르되 전체 위치를 알려주기(rtk) → 테스트 출력 훅이 전체 로그를 임시 파일에 남김.
- 실제 명령으로 오탐 재생(gstack), 커밋 안 한 변경 버리기 가드(ECC), 셸로 비밀 읽기 가드(cc-safety-net) → [guard_replay.py](../../tools/guard_replay.py)와 가드 패턴.
- 비용은 캐시 쓰기를 따른다(caveman, ccusage) → `token_report.py`의 캐시 열.
- 압축 뒤 계획 파일 다시 읽기(planning-with-files), 반복 실패 뒤 알림(token-optimizer), 고정 토큰 Stop 게이트(taskmaster) → compact, nudge 훅, 선택 사항 Stop 게이트.
- 찾는 이 → 비판자 → 판정자(defending-code-reference-harness), 발견을 규칙과 테스트로(ratchet), 근거가 있을 때만 메모리 변경(backpass, claude-reflect) → [14](14-agent-organization.md), [11](11-hook-guard.md), [09](09-memory.md)의 메모.

받아들이지 않은 것과 이유(Node·데몬·외부 서비스·키 필요, 측정 근거 없음)는 [10](10-token-saving.md)과 영어판에 있다.

**스타가 가장 많은 가이드와 비교 (2026년 12월)** superpowers, ECC, claude-code-best-practice, awesome-claude-code, claude-code-tips의 README와 공식 best practices를 다시 읽고 주제별로 비교했다. 그중 둘 이상에 있고 여기 없던 주제가 [03](03-review-and-verification.md), [04](04-permissions-sandbox.md), [05](05-sessions-handoff.md), [19](19-unattended-runs.md)의 반복 실행, 플러그인, [templates/basic](../../templates/basic), [evals/](../../evals), 한국어 문서로 이어졌다. 받지 않은 것: 음성·휴대폰 제어, 여러 하네스용 패키징.

**절감 주장을 읽는 법** 비교군에서 도구를 막고(codegraph는 대조 실행 28번 중 26번이 그래도 그 도구를 썼다), 손대지 않은 대조군을 두고(headroom은 10%), n을 밝힌다.

이 출처들 중 어느 것도 이 설정 전체를 시험하지 않았다. 합리적인 출발점이지 증명된 최적값이 아니다. 내 일로 측정한다.

## 디스패처 벤치마크 (2026-12-16 측정)
`python3 tools/bench_dispatch.py --runs 20`(이벤트당 N=20), macOS(Darwin), Python 3.13.17에서 쟀다. Windows와 Linux에서는 재지 않았다. 프로세스 시작 비용이 달라서 Windows 수치로 읽으면 안 된다.

| 이벤트 | 디스패처 중앙값 / p95 ms | 개별 스크립트 중앙값 / p95 ms | 속도 향상 |
|---|---|---|---|
| pre-bash | 156.4 / 216.5 | 225.0 / 258.2 (프로세스 2개) | 1.44배 |
| pre-edit | 107.0 / 118.2 | 163.2 / 186.7 (프로세스 2개) | 1.53배 |
| user-prompt | 160.1 / 198.4 | 358.5 / 444.1 (프로세스 3개) | 2.24배 |
| session-start | 112.5 / 128.2 | 105.1 / 125.4 (프로세스 1개) | 0.93배 |

방법: 한 이벤트의 훅을 스크립트별 프로세스로 차례로 실행한 경우와 디스패처 프로세스 하나로 실행한 경우를 합성 입력으로 비교했다. session-start는 스크립트 하나를 비교하므로 속도 향상이 없다(차이는 잡음). 한 대의 기기에서 한 번 잰 값이라 대략의 참고용이다.
