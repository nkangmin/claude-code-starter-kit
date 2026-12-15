# 22. 최고조율 에이전트

큰 요청은 먼저 크기를 재고, 필요한 만큼만 팀을 만든다. 플러그인은 세션 시작 때 짧은 규칙으로 이 판단을 켜고(L0~L2는 coding 모드, L3 게이트는 모든 모드), `/starter-kit:orchestrate <작업>`으로 직접 부를 수 있다. 메인 에이전트로 쓰려면 `claude --agent starter-kit:chief-orchestrator`.

크기는 불확실성, 결합도, 영향 범위, 비용 대비 효과로 정한다(파일 수는 힌트일 뿐). 에이전트는 따로 읽게 해서 아끼는 양이나 잡는 위험이 지시와 다시 읽는 비용보다 클 때만 더한다.

| 단계 | 언제 | 팀 | 통과 기준 |
|---|---|---|---|
| L0 | 질문, 안내, 첫걸음 | 없음 | 답과 다음 행동 1~2개 |
| L1 | 분명하고 좁고 되돌리기 쉬움(흔히 파일 1~2개) | 직접, 또는 `implementer` 1 | 테스트 |
| L2 | 서로 얽힌 부분이나 모르는 점이 있고 영향은 제한적 | `scout` → 짧은 계획 → 구현 | 테스트 (LLM 리뷰 없음) |
| L3 | 열린 설계, 넓은 영향, 또는 인증·결제·데이터 무결성·동시성·상태 머신·복구(아무리 작아도) | 질문 최대 3개 또는 PLAN.md 승인 → `architect` → 파일이 겹치지 않는 `implementer` 최대 4 → 실패 시 `debugger` → `reviewer` | 테스트 + 리뷰 지적 없음 |

| 에이전트 | 모델 | effort | 권한 | 최대 턴 | 답 길이 |
|---|---|---|---|---|---|
| chief-orchestrator | sonnet | high | 읽기·쓰기·Bash·Agent | 60 | 10줄 |
| scout | haiku | low | 읽기 | 15 | 8줄 |
| architect | sonnet (위험하면 opus) | high | 읽기 | 20 | 30줄 |
| implementer | sonnet | medium | 읽기·쓰기·Bash | 40 | 8줄 |
| debugger | sonnet | high | 읽기·Bash | 20 | 8줄 |
| reviewer | sonnet (위험하면 opus) | high | 읽기 | 15 | 10줄 |
| web-reader | sonnet | medium | 웹 | 10 | 10줄 |
| guide | haiku | low | 읽기 | 8 | 10줄 |

- `opus`는 위험이 큰 작업(위 L3 영역이나 아키텍처 경계)의 `architect`, `reviewer`에만 쓴다.
- 병렬 `implementer`마다 맡은 파일 표, 건드리면 안 되는 목록, 확인 명령을 준다. 얽힌 파일과 공유 인터페이스는 한 담당이 맡는다. 이는 지시문이다. 편집 가드([13](13-install.md))의 범위는 세션 전체에 하나이며 `implementer`별이 아니다. 범위가 켜진 동안에는 `.claude/hooks/**`와 `.claude.json`도 잠근다.
- 답은 `STATUS`, `OWNED_FILES`, `FACTS/DIFF_SUMMARY`, `TEST_RESULT`, `OPEN_RISKS/NEXT` 다섯 키로만 한다.
- 하지 않는 것: 서브에이전트가 이미 요약한 파일을 고치지 않으면서 다시 읽기, 서브에이전트에 대화 기록 넘기기(목표, 경로, 줄 범위만), 겹치는 파일·lockfile·레지스트리에 병렬 에이전트 돌리기, 실패하는 테스트를 건너뛰거나 느슨하게 하거나 mock으로 없애기.
- 얽힌 수정은 검색부터 테스트까지 한 에이전트가 맡는다. 찾은 경로와 줄 범위를 넘겨 같은 것을 다시 읽지 않는다.
- MCP와 웹 결과는 뒤의 모든 턴에 남는다. 행과 필드를 적게 요청하고, 클 수 있으면 서브에이전트가 가져와 답만 돌려준다(플러그인은 `MAX_MCP_OUTPUT_TOKENS`를 정할 수 없고 `install.py`가 정한다).
- 답 길이는 지시문으로 정한 것이다. Claude Code에는 에이전트별 출력 토큰 제한 필드가 없어서 강제되는 것은 최대 턴 수다.
- 독립된 부분만 나눈다. `implementer`는 sqrt(병렬 비율 / 조율 비용) 정도이며 4개를 넘지 않는다.
- 실패는 `debugger`가 실패 로그와 관련 코드만 보고 원인을 찾는다. 같은 부분이 두 번 실패하면 그 컨텍스트에서의 재시도를 멈추고(새 `debugger`에 오류 끝부분과 path:line만 넘긴다) 올린다(haiku → sonnet, sonnet → opus `architect`/`reviewer` 진단). 그래도 실패하면 멈추고 묻는다. 상향 이력과 남은 위험은 `PLAN.md`에, 계획이 없으면 `PROGRESS.md`에 적는다.
- 서브에이전트는 사용자 승인을 기다릴 수 없어서, `chief-orchestrator`를 서브에이전트로 부르면 `NEEDS_APPROVAL`과 계획을 돌려준다.
- 훅 두 개가 이를 뒷받침한다([13](13-install.md)). `playbook_orchestrate_guard.py`는 위험 경로(auth, login, payment, migration, schema, deploy, security 등) 수정이나 한 턴의 세 번째 코드 파일 수정을, 대화 기록에 `PLAN.md`·사용자 승인·`chief-orchestrator`/`architect` 실행이 없으면 없는 동안 계속 거절한다. `PLAN.md`, `PROGRESS.md`, `SESSION_NOTES.md`, 테스트는 제외하고 오류가 나면 수정을 허용한다. `playbook_router.py`는 일상어 요청을 `/idea`, `/fix`, `/check`, `/hf-models`, `chief-orchestrator`로 안내하며 슬래시 명령과 일반 요청에는 조용하다. `PLAYBOOK_DISABLED_HOOKS=orchestrate` 또는 `router`로 끈다.
- 가드는 `PLAN.md`, 거절 뒤의 `chief-orchestrator`/`architect` 호출, 또는 사용자의 yes가 있을 때까지 계속 거절한다. 새 L3 요청이 오면 다시 작동하고, 오케스트레이션된 세션의 서브에이전트는 제외된다. 라우터는 L3를 먼저 보고, `/idea` 트리거가 더 좁으며, 몇 마디 덧붙인 yes 답도 받아들인다. 한계: Bash로 쓰는 파일은 편집 훅을 우회하고, Claude가 직접 쓴 `PLAN.md`도 계획으로 인정된다.

## 작업 모드별

팀은 `~/.claude/mode`의 모드에 따라 다르다. L3 게이트는 모든 모드에 적용된다.

| 모드 | 팀 |
|---|---|
| coding | 위 단계 그대로 |
| document | 용어와 사실은 `scout`, 긴 초안은 `implementer`, 출처 대조는 `reviewer` |
| research | `web-reader` 병렬(10줄, 출처 표기) 후 조율자가 종합 |
| data | 먼저 요약, `implementer`가 읽기 전용 분석 스크립트를 저장해 작성, `reviewer`가 방법 확인 |

모드별 코딩 에이전트: coding은 모두 켜 두고, data는 `implementer`와 `debugger`, document는 `implementer`만 두며, research는 셋 모두 확인한 같은 계획에서 `agents-off/`로 옮긴다.

## Hugging Face 작업

모델·데이터셋·Space 요청에는 위 단계에 다음을 더한다. 에이전트 지시문의 규칙이며 훅으로 강제되지는 않는다.

| 단계 | 하는 일 |
|---|---|
| L0 | 파이프라인 유형·라이선스·크기 판단법과 `/hf-models` 안내. 서브에이전트 없음 |
| L1 | `hf-models`로 후보 비교(라이선스, `gated`, 다운로드 크기)와 최소 실행 코드 |
| L2 | 공식 저장소 우선으로 선별하고 탈락 사유를 밝힘 → `implementer`가 연동 코드와 테스트. `scout`은 저장소만 읽음 |
| L3 | `architect`가 실행 위치(로컬·API), 디스크·메모리, Python/PyTorch/Transformers 호환성, 라이선스 의무, `trust_remote_code` 위험을 설계에 넣음 → `implementer` → `reviewer` |

어느 단계든 OK 없이는 가중치를 받거나 `trust_remote_code=True`를 쓰지 않고, `HF_TOKEN`을 묻거나 파일에 쓰지 않는다.
- 비교 방법은 [평가 시나리오](../../evals/README.md). 2026-12-13 측정(14과제 × 3회, Sonnet): 켬 42/42 통과·토큰 +7%·비용 +3%, 끔 41/42. 조건과 한계는 평가 문서에 있다. 작은 과제 위주라 팀 구성 자체의 효과는 재지 못했다.
