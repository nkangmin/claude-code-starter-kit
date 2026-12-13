# 04. 권한 모드, auto 모드, 샌드박스

**무엇** Claude가 묻지 않고 얼마나 할 수 있는지, 그리고 단단한 경계는 어디서 오는지.

**왜** 읽지 않고 승인하는 확인창은 아무것도 막지 못하는 가드다. 남은 확인창이 읽을 가치가 있는 것만 되도록 모드를 고르고, 진짜 제한은 deny 규칙과 샌드박스에 둔다.

**모드** ([permission modes](https://code.claude.com/docs/en/permission-modes))
| 모드 | 묻지 않고 하는 것 | 쓸 때 |
|---|---|---|
| `default` (Manual) | 읽기 | 낯선 코드, 위험한 저장소 |
| `acceptEdits` | 여기에 프로젝트 안 수정과 흔한 파일 명령 | diff로 리뷰하는 보통 작업 |
| `plan` | 읽기. 계획 승인 전까지 수정 없음 | 일 시작([01](01-daily-workflow.md)) |
| `auto` | 전부, 분류기가 행동마다 검사 | 지켜보지 않을 긴 작업 |
| `dontAsk` | allow 규칙이 허용한 것만, 나머지는 거부 | CI와 잠근 실행 |
| `bypassPermissions` | 전부 | 버릴 컨테이너와 VM에서만 |

- `Shift+Tab`은 default, acceptEdits, plan을 돈다. `claude --permission-mode <mode>`로 시작 시 정하고, 설정의 `permissions.defaultMode`로 기본값을 정한다.
- **deny 규칙은 모든 모드에서 유지된다.** bypass도 마찬가지다. bypass에서는 allow 규칙이 아무 일도 하지 않는다.
- **auto 모드**는 연속 세 번 또는 모두 스무 번 막히면 멈추고 다시 묻는다. 기본값으로는 `~/.claude/settings.json`에서만 정할 수 있고 프로젝트 설정에서는 안 된다. 쓸 수 있는지는 요금제와 모델에 따라 다르니 문서를 확인한다.

**샌드박스** ([sandboxing](https://code.claude.com/docs/en/sandboxing))
- 기본은 꺼짐. `/sandbox`로 켜거나 설정에 `"sandbox": {"enabled": true}`.
- Bash(그리고 PowerShell, Monitor)에 적용: 쓰기는 프로젝트, 임시, 추가한 폴더에만. 네트워크는 `sandbox.network.allowedDomains`(처음엔 비어 있음)로만. 읽기는 여전히 기기 대부분에 닿으니 비밀에는 `sandbox.filesystem.denyRead`를 넣는다.
- Read, Edit, Write, WebFetch 도구, 훅, MCP 서버는 덮지 않는다. 그래서 deny 규칙이 여전히 중요하다.
- macOS는 Seatbelt, Linux와 WSL2는 bubblewrap과 socat이 필요하다. 네이티브 Windows는 `sandbox.failIfUnavailable`이 true가 아니면 샌드박스 없이 돈다.

**이 저장소가 하는 것** 파괴적이거나 비밀을 읽는 명령 전에 묻는 가드 훅을 설치한다([11](11-hook-guard.md)). 과거 명령 1,669개로 재보니 2.22%에서 물었다([13](13-install.md)). 샌드박스를 켜거나 모드를 바꾸지는 않는다. 둘 다 모든 세션의 동작을 바꾸고 환경에 따라 다르기 때문이다. 가드는 실수를 막는 안전벨트이고, 경계는 샌드박스다. 확인창에는 무엇이 위험한지와 모를 때 Claude에게 물을 말이 영어와 한국어로 나온다. 테스트·빌드 출력 자르기 훅은 명령을 바꿔 쓴다. `default`와 `acceptEdits` 모드에서는 내 규칙이 원래 명령을 이미 허용할 때만 "allow"로 답하고, 그 밖에는 확인창이 뜰 수 있다([13](13-install.md)).

**추천 설정** 일상 작업: `acceptEdits`와 가드. 내 기기에서 지켜보지 않는 긴 작업: `auto` 또는 샌드박스, 비밀에는 deny 규칙. CI: `-p`에 `dontAsk`나 `--permission-prompts none`, 그리고 명시한 도구 목록([19](19-unattended-runs.md)). 내 키가 있는 기기에서는 절대 `bypassPermissions`를 쓰지 않는다.

**한계** 모드 이름, 기본값, auto 모드 조건은 버전마다 바뀐다. `claude --help`와 위 문서를 확인한다. 분류기 판단은 결정적이지 않다.
