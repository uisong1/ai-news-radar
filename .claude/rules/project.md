# 이 프로젝트 기준 (ECC 규칙·훅보다 우선)

`.claude/` 아래 에이전트·명령·스킬·규칙·훅은 Everything Claude Code(ECC) 전체 설치본이다. 이 레포는 1인 개발자의 작은 Python 스크립트(Hacker News·Reddit AI 소식 수집)와 그 운영 계획이므로, ECC와 이 파일이 다르면 **이 파일이 이긴다**.

## 기본 원칙

- 단순함 우선. 클래스·계층·설정 옵션은 실제로 두 번째 쓰임이 생길 때 만든다.
- 테스트는 pytest로, 점수 계산·필터·정렬 같은 순수 함수 위주. 네트워크 호출은 mock 처리.
- 외부 API 응답은 믿지 말고 필드 누락·타입을 검사한다. API 키 등 비밀값은 환경 변수로만 받는다.
- 사용자와는 한국어로 소통한다. 시간은 KST로 말한다.

## 작업 순서 (ECC `development-workflow.md`보다 우선)

판단이 들어가는 일(새 기능, 필터·점수 규칙, 콘텐츠 방식)은 바로 구현하지 않는다.

1. 관련 코드·자료를 읽고 필요하면 `research.md` 작성
2. `docs/plans/`에 플랜 작성 (ECC `planner` 에이전트·`/plan` 명령 사용 가능)
3. 사용자가 플랜에 인라인 메모 → 반영만 하고 구현하지 않음. 승인까지 반복
4. 승인 후 구현, 끝난 항목은 플랜에 완료 표시
5. 방향이 틀리면 덧대지 말고 git으로 되돌린 뒤 범위를 좁혀 다시

오타·작은 수정은 이 절차를 건너뛴다.

## ECC와 충돌하는 지점 정리

| ECC 쪽 | 이 프로젝트 |
|---|---|
| `.claude/AGENTS.md`의 Agent-First·TDD 필수·커버리지 80% | 아래 항목과 같이 이 파일 기준 |
| `common/testing.md`, `code-review.md`, `development-workflow.md`의 커버리지 80%·TDD 순서·E2E 필수 | 강제하지 않는다. 순수 함수 테스트만 |
| `common/agents.md`의 "묻지 않고 바로 에이전트 사용", 병렬 에이전트 실행 | ECC 도구를 최대한 쓴다(사용자 결정 2026-12-14). 덩어리 plan에 적은 ECC 에이전트·스킬은 묻지 않고 쓴다(단계별 표: `docs/plans/roadmap.plan.md` 10장). 게시·비용·외부 전송은 plan 승인 범위 안에서만 |
| `common/code-review.md`의 "코드 작성 후 항상 code-reviewer" | 사용자가 리뷰를 원할 때만 |
| `common/security.md`의 웹 서비스 항목(CSRF, 레이트리밋 등) | 해당 없음. 비밀값·외부 입력 검증만 적용 |
| `common/development-workflow.md`의 "비슷한 오픈소스부터 찾기" | 소식 수집·자동화 도구에 한해 참고만 |
| 훅 `doc-file-warning`(비표준 .md 경고) | `docs/plans/`, `research.md`, `plan.md`는 이 프로젝트의 정식 문서다. 경고는 무시해도 된다 |
| 훅 `gateguard-fact-force`(첫 편집·명령 전에 사실 확인 요구) | 사용자 결정으로 꺼 둠(`.claude/settings.json`의 env `ECC_GATEGUARD=off`, 2026-12-14). 켜려면 그 줄을 지운다 |
| 다른 언어·프레임워크 규칙(`rules/ecc/<언어>/`) | 해당 파일을 건드릴 때만 자동 적용(paths 지정). Python 규칙만 해당 |
| 콘텐츠 자동화 관련 스킬(소셜 배포, 미디어 생성 등) | `docs/plans/roadmap.plan.md` 순서를 지킨다(2026-12-14 사용자 변경: 파이프라인 P1–P9 먼저 만들고 업로드 시작). 게시는 사람이 앱에서 확인 후 버튼을 누를 때만. 예약·무검토 게시 금지 |
