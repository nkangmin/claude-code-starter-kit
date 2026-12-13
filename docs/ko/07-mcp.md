# 07. MCP 서버: 언제, 어떻게

**무엇** MCP 서버는 Claude가 원래 닿을 수 없는 시스템(데이터베이스, 이슈 트래커, 브라우저)을 다루는 도구를 준다.

**기본으로 쓰지 않는 이유** 코드 먼저([17](17-code-first.md)): CLI나 짧은 스크립트가 이미 답을 내면 더 싸고, 테스트할 수 있고, 답만 출력한다. Claude가 시스템을 대화하듯 탐색해야 하거나 CLI가 없을 때 서버를 추가한다.

**어떻게** ([MCP 문서](https://code.claude.com/docs/en/mcp))
```bash
claude mcp add --transport http tracker https://mcp.example.com/mcp --header "Authorization: Bearer $TRACKER_TOKEN"
```
```bash
claude mcp add --scope project --transport stdio db -- npx -y @bytebase/dbhub
```
- `--` 뒤는 모두 서버 자신의 명령이다.
- `--scope`: `local`(기본, 이 프로젝트, 나만), `project`(저장소 루트의 `.mcp.json`으로 공유), `user`(내 모든 프로젝트). 범위끼리 합쳐지지 않고 local이 project를, project가 user를 이긴다.
- `.mcp.json`에는 키를 `${VAR}`(또는 `${VAR:-default}`)로 적어 파일에 비밀이 없게 한다:
```json
{"mcpServers": {"tracker": {"type": "http", "url": "https://mcp.example.com/mcp",
  "headers": {"Authorization": "Bearer ${TRACKER_TOKEN}"}}}}
```
- `claude mcp list` / `get <name>` / `remove <name>`. 세션 안의 `/mcp`는 상태를 보여주고 OAuth를 처리한다.

**비용** MCP 도구는 기본적으로 미뤄 두었다가 필요할 때 불러온다(tool search). 그래서 쓰지 않는 서버는 비용이 작다. 출력은 `MAX_MCP_OUTPUT_TOKENS`로 제한된다(기본 25,000, 설치기는 12,000으로 정함, [13](13-install.md). 플러그인은 정할 수 없으니 플러그인만 쓰면 행과 필드를 적게 요청한다). 50,000자가 넘는 텍스트는 대신 파일로 저장된다.

**안전**
- 믿는 서버만 연결한다. 서버는 내 권한으로 돈다. `.mcp.json`의 프로젝트 서버는 대화형 세션에서 승인이 필요하다.
- 서버가 돌려준 것은 지시가 아니라 자료다(전역 규칙, [13](13-install.md)).
- 웹이나 MCP가 필요 없는 역할에는 MCP 도구를 주지 않는다([14](14-agent-organization.md)).

**추천 커넥터** 앱의 커넥터/플러그인 디렉터리나 `/plugin`에서 더한다. 모두 Anthropic 플러그인 디렉터리에 있다.

| 이름 | 용도 | 빼도 될 때 |
|---|---|---|
| GitHub (공식 MCP) | `gh` 없이 이슈, PR, CI | `gh`가 있고 그걸로 충분할 때 |
| Context7 | 최신 라이브러리 문서 | 외부 라이브러리를 쓰지 않을 때 |
| Playwright | 브라우저 테스트 | 웹 UI가 없을 때 |
| Hugging Face | 모델·데이터셋·Space. 연결돼 있으면 `/hf-models`와 최고조율 에이전트가 먼저 씀([08](08-skills.md), [22](22-orchestrator.md)). 없으면 토큰 없이 공개 API | Hugging Face를 쓰지 않을 때 |
| Sentry, Linear | 오류, 이슈 | 프로젝트가 쓰지 않을 때 |

추천하지 않음: 쓰지 않는 커넥터. 하나마다 도구 설명이 컨텍스트에 더해진다(미뤄 둔 tool search가 이를 줄인다).

**한계** 옵션, 기본값, 한도는 버전마다 바뀐다. `claude mcp --help`를 확인한다. 어떤 서버가 비용만큼 값어치를 하는지는 여기서 측정하지 않았다.
