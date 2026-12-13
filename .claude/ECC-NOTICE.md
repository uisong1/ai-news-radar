# Everything Claude Code에서 가져온 파일

원본: https://github.com/affaan-m/everything-claude-code (v2.2.3, 커밋 `4adeee6`)
라이선스: MIT, Copyright (c) 2026 Affaan Mustafa — 전문은 [ECC-LICENSE](ECC-LICENSE)

아래 파일은 원본을 수정 없이 복사했다.

| 이 레포 경로 | 원본 경로 |
|---|---|
| `rules/ecc/common/coding-style.md` | `rules/common/coding-style.md` |
| `rules/ecc/common/git-workflow.md` | `rules/common/git-workflow.md` |
| `rules/ecc/python/*.md` (coding-style, patterns, security, testing) | `rules/python/` |
| `agents/python-reviewer.md` | `agents/python-reviewer.md` |
| `skills/python-patterns/` | `skills/python-patterns/` |
| `skills/python-testing/` | `skills/python-testing/` |

`rules/project.md`는 이 프로젝트용으로 새로 쓴 파일이며 ECC 규칙보다 우선한다.

## 일부러 뺀 것

- hooks (Node.js 스크립트 필요), commands, MCP 설정, 설치 스크립트
- 다른 언어·프레임워크 규칙과 나머지 에이전트·스킬 (300개 이상)
- `rules/common/agents.md`, `development-workflow.md`, `code-review.md`: 서브에이전트를 자동으로 여러 개 띄우게 해서 토큰 비용이 큼
- `rules/common/testing.md`, `security.md`, `patterns.md`: 커버리지 80%·E2E 필수, CSRF·레이트리밋 등 웹 서비스 기준이라 작은 스크립트에 과함
- `rules/python/fastapi.md`, `hooks.md`: 해당 없음
