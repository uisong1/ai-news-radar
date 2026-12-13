# Everything Claude Code(ECC) 전체 설치

원본: https://github.com/affaan-m/everything-claude-code — v2.2.3, 커밋 `4adeee6` (2026-12-13 기준 최신 태그·main)
라이선스: MIT, Copyright (c) 2026 Affaan Mustafa — 전문은 [ECC-LICENSE](ECC-LICENSE)

## 설치 방법

ECC 공식 설치기로 `full` 프로필을 이 레포에 설치했다.

```bash
git clone https://github.com/affaan-m/everything-claude-code.git ecc
cd ecc && npm install --ignore-scripts
cd <이 레포> && node <ecc>/scripts/install-apply.js --target claude-project --profile full --enable-hooks
```

- 에이전트 72, 명령 99, 스킬 328, 규칙 122(언어별 규칙은 해당 파일을 다룰 때만 적용), 훅 29개(`.claude/settings.json`), 훅 실행 스크립트(`.claude/scripts/`)
- 설치 상태(업데이트·제거용): `.claude/ecc/install-state.json`
- 빠진 것: `hermes-hooks`(설치기가 claude-project 대상에선 건너뜀). `mcp-configs/`는 참고용 파일만 있고 MCP 서버는 켜지지 않는다.

## 설치 후 손본 것

1. 훅 명령의 ECC 위치를 설치한 컴퓨터의 절대 경로 대신 `$CLAUDE_PROJECT_DIR/.claude`로 바꿨다. 클라우드 세션과 맥 어디서 열어도 동작한다.
2. `config-health` 훅에 `CONFIG_HEALTH_PLUGIN_ROOT`를 넘겨 "스크립트 없음" 오경고를 없앴다.
3. 설치기가 넣은 `includeCoAuthoredBy: false`를 뺐다 (커밋 공동작성자 표기를 유지).
4. 사용자 결정으로 GateGuard 훅을 껐다: `settings.json`의 `env.ECC_GATEGUARD=off`.

## 우선순위

`rules/project.md`가 ECC 규칙·`AGENTS.md`·훅 안내보다 우선한다. 충돌 지점은 그 파일의 표에 정리했다.

## 업데이트

ECC를 새로 받은 뒤 같은 설치 명령을 다시 돌리고, 위 "손본 것" 1~3을 다시 적용한다.
