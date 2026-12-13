# 12. 모델과 에이전트 팀 고르기

**무엇** 시작 전에 작업 크기를 판단하고, 조율자의 모델, 서브에이전트를 쓸지 말지, 각자 어떤 모델을 줄지 정한다.

**왜** 모든 일에 가장 강한 모델을 쓰면 느리고 한도를 빨리 쓴다. 모든 일에 가장 가벼운 모델을 쓰면 어려운 일에서 실패한다. 서브에이전트는 메인 세션보다 똑똑하지 않다. 병렬로 읽기와, 코드를 쓰지 않은 쪽의 리뷰에 도움이 되고, 각자 자기 토큰을 쓴다([best practices](https://code.claude.com/docs/en/best-practices), [sub-agents](https://code.claude.com/docs/en/sub-agents)).

**1단계: 작업 크기 판단**
| 크기 | 징후 | 구성 |
|---|---|---|
| 쉬움 | 한 곳, 고칠 것이 분명, 되돌리기 쉬움 | 서브에이전트 없음. 메인 세션이 한다 |
| 중간 | 여러 파일, 목표가 분명 | 메인 세션이 하고, 넓은 검색은 `haiku` 서브에이전트에 맡겨 파일 내용이 컨텍스트에 쌓이지 않게 한다. 판정은 테스트로, LLM 리뷰 없음 |
| 어려움 | 목표가 모호, 설계 선택, 위험하거나 되돌릴 수 없음, 독립된 부분이 많음 | 계획부터([01](01-daily-workflow.md)), 그다음 아래 팀 |

크기는 파일 수가 아니라 불확실성, 결합도, 영향 범위, 비용 대비 효과로 판단한다(파일 수는 힌트일 뿐). 인증이나 돈에 관한 한 줄 변경은 어려운 일이다. L0~L3 단계는 [22](22-orchestrator.md).

**2단계: 조율자 (메인 세션)**
- 조율자는 계획하고, 일을 나누고, 결과를 읽고, 결정한다. 모델은 시작할 때 고른 것이다(`/model`, `claude --model`, 설정의 `model`). 작업 중 스스로 바꿀 수 없으니 시작할 때 고른다.
- 키트의 `chief-orchestrator` 에이전트는 `sonnet`이다. `opus`는 위험이 큰 작업의 `architect`나 `reviewer`에만 쓴다([22](22-orchestrator.md)).
- `opusplan`은 plan mode에서는 `opus`, 실행에서는 `sonnet`을 쓴다([model config](https://code.claude.com/docs/en/model-config)). 설계와 일상 수정이 섞인 일에 좋은 기본값이다.
- 처음부터 끝까지 어려운 일은 `opus`. 요금제에 있다면 가장 어렵고 긴 일에 `fable`. 대부분의 일상 코딩은 `sonnet`(공식 비용 문서: Sonnet이 대부분의 코딩을 잘 처리하고, Opus는 아키텍처와 여러 단계 추론에 남겨 두라).

**3단계: 어려운 작업 팀**
| 역할 | 모델 | effort | 도구 | 이유 |
|---|---|---|---|---|
| `scout` (파일 찾기, 로그 읽기, 요약) | `haiku` | `low` | Read, Grep, Glob | 싸게 읽고 요약만 돌려준다 |
| 구현자, 독립 부분마다 하나 | `sonnet` | `medium` | Read, Edit, Bash | 코드에 강하고 opus보다 싸다. 각자 다른 파일, 또는 각자 worktree([06](06-parallel-work.md)) |
| 리뷰어 (새 컨텍스트, diff와 명세만) | `sonnet`. diff가 인증·돈·데이터 손실·동시성에 닿으면 `opus` | `high` | Read, Grep, Glob | 작성자의 추론을 보지 않았다([03](03-review-and-verification.md)). 비싼 모델은 놓치면 비싼 곳에만 |
| "완료" 판정 | 모델 없음 | | 테스트, 타입 검사, CI | 말로 설득해 통과시킬 수 없다([16](16-code-veto.md)) |

바로 쓰는 정의: [templates/basic/.claude/agents](../../templates/basic/.claude/agents). 같은 템플릿의 `/orchestrate`은 시작 전에 Claude가 작업 크기를 판단하고 이 구성을 제안하게 한다.

**자동으로 하게 하는 규칙** 설치기의 규칙에 한 줄이 있어, Claude가 모든 작업의 크기를 판단하고 위 팀을 꾸리게 한다([setup/CLAUDE.ko.md](../../setup/CLAUDE.ko.md)). 세션 모델이 너무 가벼우면 `/model opusplan`을 권한다.

**품질은 지키며 덜 쓰기** 위 팀을 다음 규칙으로 돌린다([/orchestrate](../../templates/basic/.claude/skills/orchestrate/SKILL.md)과 에이전트 파일에 들어 있음):
1. **얽힌 일은 한 컨텍스트에서.** 중간 작업과 파일을 공유하는 부분은 조율자가 직접 한다. 나누면 같은 파일을 여러 컨텍스트에서 다시 읽을 뿐이다.
2. **모든 호출에 모델을 명시.** 싼 역할이 비싼 세션 모델을 물려받지 않게 한다.
3. **기록 말고 지시.** 호출에는 목표, 맡은 파일, 테스트 명령, 제약, 그리고 붙여 넣은 내용 대신 경로만 담는다. superpowers는 4만 2천 자짜리 호출의 99%가 붙여 넣은 기록이었던 사례를 보고한다.
4. **반환 약속.** `STATUS`, `OWNED_FILES`, `FACTS/DIFF_SUMMARY`, `TEST_RESULT`, `OPEN_RISKS/NEXT` 다섯 키로, 10줄 이내. diff는 답장이 아니라 파일에 있다.
5. **근거가 있을 때만 올리기.** 크기 표가 허용하는 가장 싼 모델로 시작하고, 테스트에 두 번 실패한 부분만 실패 출력과 함께 한 단계 위 모델로 올린다. opus도 실패하면 멈추고 묻는다.
6. **위험에 맞춘 리뷰.** 중간: 테스트만. 어려움: 리뷰어는 diff와 명세만 받고, 기본은 sonnet, 인증·돈·데이터 손실·동시성일 때만 opus.
7. **장부.** 어려운 작업은 `PLAN.md`(부분, 담당, 파일, 확인 명령, 상태)를 두고, 상향 이력과 남은 위험을 거기에, 계획이 없으면 `PROGRESS.md`에 적는다. compact 훅이 압축 뒤 `PLAN.md`, `PROGRESS.md`, `SESSION_NOTES.md` 중 처음 찾은 파일 하나를 다시 넣는다([13](13-install.md)).
8. **재고 나서 배정.** `tools/eval_run.py --model <m> --out trials.jsonl`이 시도마다 통과 여부, 토큰, 비용, 턴을 기록하므로 내 과제로 배정 표를 확인할 수 있다(아래 결과).

**인기 에이전트 가이드와의 차이** (2026년 12월에 읽음, [20](20-evidence.md))
| | 이 키트 | superpowers | wshobson/agents, VoltAgent | ECC | Anthropic 리서치 시스템 |
|---|---|---|---|---|---|
| 모델을 고르는 기준 | 작업 크기와 위험, 규칙 한 줄 + `/orchestrate` | 작업 신호, 호출마다 명시 | 카탈로그에서 에이전트별 고정 | 설정 기본값(sonnet, 서브에이전트 haiku) | Opus 리더, Sonnet 작업자 |
| 반환 형식 | 고정 키 5개, 10줄 이내 | 상태 + 보고 파일 | 정하지 않음 | 정하지 않음 | 요약된 결과, 파일은 참조로 |
| 상향 | 테스트 2회 실패 뒤 한 단계 | 수정 4~5회차에 한 단계 | 없음 | 없음 | 없음 |
| "완료" 판정 | 테스트. 리뷰어는 어려운 작업만 | LLM 리뷰 2번 + 테스트 | 정하지 않음 | TDD 관문, 훅 | 루브릭 있는 LLM 판정 |
| 장치의 크기 | 규칙 2줄, 에이전트 8개, 스킬 6개 | 19KB 스킬 + 참고 파일 | 에이전트 199 / 161개 | 에이전트 72, 스킬 328 | 해당 없음 |
| 모델별 품질 대비 토큰 측정 | 있음, 저장소에 평가 세트 | 없음(작성자 관찰) | 없음(유료 성적표는 안 읽음) | 방법 없는 주장 | 내부 평가, 비공개 |

**모델 정하기** ([sub-agents](https://code.claude.com/docs/en/sub-agents))
- 에이전트 파일: `model: haiku | sonnet | opus | fable | inherit` 또는 전체 id, 그리고 `effort: low | medium | high | xhigh | max`(쓸 수 있는 단계는 모델에 따라 다름).
- 여러 곳에 정해져 있을 때 순서: 메인 세션이 에이전트를 부르며 넘기는 `model`, 파일의 `model`, `CLAUDE_CODE_SUBAGENT_MODEL`, 메인 세션 모델. `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1`이면 환경 변수가 모든 것을 이긴다(v2.1.257+).
- 내장 에이전트: Explore는 부모 모델을 쓰고(구독 계정에서는 `opus`로 돈다), Plan과 general-purpose는 물려받는다. 싼 검색에는 `haiku` 검색자를 직접 정의한다.
- `/model`로 바꾸면 물려받는 서브에이전트도 모두 바뀐다. 싼 역할은 파일에 `model`을 적어 싸게 유지한다.
- 세션과 `model`이 다른 스킬·에이전트는 캐시 없이 시작하므로, 바꿀 때마다 컨텍스트를 다시 읽는다([10](10-token-saving.md)).

**에이전트 파이프라인에서는** ([14](14-agent-organization.md)) 같은 생각을 역할별로 고정한다:
| 모델 | 맡기는 일 |
|---|---|
| haiku | 단순 분류, 요약, 투표, 감시, 번역 |
| sonnet | 찬반 토론, 중간 판단, 웹 서류 수집 |
| opus | 조율, 배분, 거부권 |

무인 조율은 최상위 모델을 먼저 쓰고, "usage credits required" 오류가 나면 대체 모델로 다시 돈다. 추가 구매 없음([run_headless.py](../../templates/agent-pipeline/scripts/run_headless.py)).

**이 저장소 평가 결과** (2026-12-05, Claude Code 2.1.332, [evals/](../../evals)의 과제 6개, 각 2회, `claude -p`, 비용은 `total_cost_usd` 값)
| 모델 | pass^2 | 시도당 토큰 | 시도당 비용 | 턴 |
|---|---|---|---|---|
| `haiku` | 100% | 115.8k | $0.007 | 6.6 |
| `sonnet` | 100% | 94.6k | $0.110 | 6.0 |
| `opus` | 100% | 101.3k | $0.231 | 6.2 |

세 모델 모두 어려운 과제 둘을 포함해 전부 통과했다. 그래서 이 세트로는 아직 모델 간 품질 차이를 가를 수 없고, 더 어려운 과제가 필요하다. 보이는 것: haiku는 sonnet보다 토큰을 약 22% 더 썼지만 비용은 약 1/16이었다. 쉬운 일과 검색을 haiku에 맡기는 근거다. 모델마다 시도 12번, 기기 한 대.

**예시** 세션을 opus로 바꿔도 싸게 유지되는 검색자:
```markdown
---
name: scout
description: Finds files and facts in the repository and returns a short summary with paths
model: haiku
effort: low
tools: Read, Grep, Glob
---
Search, read only what is needed, and answer in at most 10 lines with file paths and line numbers.
```
실제로 무엇이 돌았는지 확인: `claude -p --output-format json`의 `modelUsage` 필드에 쓰인 모델이 나온다.

**한계** 싸다고 늘 좋지는 않다. 작은 시험 하나에서 haiku는 웹 수집 3번 모두 빈손이었고 sonnet은 찾았다. 에이전트 팀(실험 기능)은 팀원이 plan mode로 돌 때 보통 세션의 약 7배 토큰을 쓴다(공식 비용 문서). 팀은 작게 유지한다. 이 크기 판단 규칙이 결과를 낫게 하는지는 여기서 측정하지 않았다. [evals](../../evals)가 그것을 시험할 곳이다. 모델 이름과 사용 가능 여부는 요금제에 따라 다르고 시간이 지나며 바뀐다.
