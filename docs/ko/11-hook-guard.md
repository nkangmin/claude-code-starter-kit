# 11. 훅 가드와 권한

**무엇** `PreToolUse` 훅이 Bash 명령을 실행 전에 검사하고, `permissions.allow/deny`가 두 번째 층이 된다.

**왜** "그러지 마"라는 지시와 달리 훅은 실제로 막는다.

**어떻게** ([guard_hook.py](../../templates/agent-pipeline/scripts/guard_hook.py), [settings.json](../../templates/agent-pipeline/.claude/settings.json))
- stdin JSON에서 `tool_input.command`를 읽는다. **종료 코드 2 = 막기**(1은 막지 않는다).
- 어떤 오류든 막는다(fail-closed). exec 형식(`"command": "python3", "args": [...]`)에 `"onFailure": "block"`을 써서 훅이 시작조차 못 해도 막히게 한다(v2.1.295+). 더 오래된 버전은 `|| exit 2`를 붙인다.
- matcher는 `Bash|PowerShell`. `Bash` matcher는 Monitor 도구도 보는데, 거기서는 허용이나 입력 재작성이 효과가 없다.
- 훅이 명령을 바꾸면(`updatedInput`) 권한 규칙은 새 명령으로 다시 검사된다.
- 막는 예: 비밀 파일, 토큰 캐시, `rm -rf`, `curl`/`wget`, 승인 파일.
- allow 규칙은 스크립트별로 좁게, 예: `Bash(python3 scripts/x.py *)`. `*` 앞 공백은 인자 없는 명령도 맞춘다. 공백이 없으면 `x.py*`가 `x.pyc`까지 맞춘다. 명령 파일에도 "Bash는 `python scripts/...` 한 줄에만"이라고 적어 allow 목록과 맞춘다.

**테스트**
```bash
echo '{"tool_input":{"command":"cat .env"}}' | python3 scripts/guard_hook.py; echo $?
```
`2`가 나와야 한다.

**deny 규칙** `Read(.env)`는 모든 폴더의 `.env`에 맞는다(gitignore 규칙). `.env.local`에는 `Read(.env.*)`를 더한다. Bash deny는 경로로 부른 프로그램이나 `sh -c` 안에는 맞지 않고, `Read` deny는 Bash의 `cat .env`를 막지 못한다. 그래서 훅이 셸로 비밀을 읽는 것도 묻는다.

**발견을 규칙으로** 리뷰가 실제 문제를 찾으면 테스트와 함께 결정적 규칙으로 넣는다. 처음엔 기록만, 다음엔 경고, 그다음 막기([ratchet](https://github.com/itsthecsguy/ratchet) 아이디어). 먼저 과거 명령으로 오탐을 잰다([guard_replay.py](../../tools/guard_replay.py)).

**카나리아** 아무도 읽으면 안 되는 가짜 비밀 파일이 누가 읽으려 하는지 알려준다. Anthropic의 샌드박스 탈출 평가(1,700개 넘는 시나리오)에서 허니토큰은 탈출의 약 93%를 오탐 없이 막았을 것이다.

**키트의 가드** ([workbench_guard.py](../../setup/hooks/workbench_guard.py), [13](13-install.md))는 위 템플릿 훅과 달리 막지 않고 묻기만 하며, 입력을 읽지 못하면 평소 권한 흐름에 맡긴다. 확인창에는 무엇이 위험한지(영어와 한국어), 모르겠으면 No를 누르고 Claude에게 물을 말이 나온다. heredoc 본문은 보통 자료로 보지만, 그 줄에서 `python`, `sh`, `bash`, `zsh`, `node`, `ruby`, `perl` 같은 인터프리터에 넘기면 코드로 검사한다.

**한계** `Bash`만 검사하고, 정규식은 명령을 바꿔 쓰면 피해 갈 수 있다. 키트의 [우회 모음](../../tests/guard_corpus.jsonl)에서 위험한 형태 80개 중 69개에서 묻고, 놓치는 11개는 적어 두었다. 보안 경계가 아니라 실수 방지로 보고, 파일 권한, 샌드박스([04](04-permissions-sandbox.md)), deny 규칙과 함께 쓴다. 템플릿의 `.env` 규칙은 넓어서 오탐이 날 수 있다.
