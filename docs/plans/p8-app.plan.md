# P8 대시보드 앱 뼈대 plan

> **상태: 구현함 (2026-12-14 05~08시 KST).** 사용자 지시 "다 너의 추천대로 ㄱㄱ", "아침 8시까지 할 수 있는 최대"에 따라 roadmap 결정 9·12(맥 확인 화면, 로컬 웹 앱)의 추천안으로 plan과 뼈대를 함께 만들었다. 방향이 틀리면 이 브랜치의 `dashboard/` 커밋만 되돌리면 된다.

- 상위 문서: [roadmap.plan.md](roadmap.plan.md) P8, [pipeline.plan.md](pipeline.plan.md)(PR 3) 4·6장의 파일 모양
- 분담: P1 수집 코드는 파이프라인 스레드, P8 앱은 이 스레드(코디네이터 확인 2026-12-14)
- 쓴 ECC 도구: `fastapi-patterns`, `python-patterns`, `python-testing`, `frontend-design-direction`(화면 원칙), `browser-qa`(화면 점검)

## 1. 목표와 범위

맥에서 `python -m dashboard`로 열면 브라우저 한 화면에서 그날 일을 끝낸다.

| 화면 구역 | 하는 일 | 뼈대에서 |
|---|---|---|
| 날짜 | `vault/수집/`에 있는 날짜 고르기 | 됨 |
| 오늘의 후보 | 상위 10개 표, 선택된 1개 강조, "이걸로 바꾸기" | 됨(선택을 md 앞머리에 저장) |
| 분석 | 선택한 항목의 `vault/분석/날짜-id.md` 보기 | 됨(읽기) |
| 사람 한 줄(선택) | 넣으면 대본에 들어감(파이프라인 ⑤) | 됨(`out/날짜/human_line.txt` 저장) |
| 완성본 | 영상, 캐러셀 이미지, 플랫폼별 캡션 | 됨(보기 + 캡션 고쳐 저장) |
| 게시 | 플랫폼 체크, 공개 범위(기본값 없음), 동의 체크, 버튼 | **시험 게시만**: 아무 데도 안 올리고 `publish_log.md`에 기록. 실제 업로드는 P7 |

범위 밖: 수집·분석·대본·제작(P1~P6), 실제 업로드(P7), 로그인(로컬 전용이라 없음).

## 2. 파일 모양 약속 (파이프라인과 공유)

앱은 아래 모양만 읽는다. 파이프라인 스레드에 같은 내용을 알렸다.

`vault/수집/YYYY-MM-DD.md`
```markdown
---
date: 2026-12-21
collected: 143
selected: yt-abc123
---
# 2026-12-21 수집

| 순위 | id | 플랫폼 | 제목 | 링크 | 조회 | 배수 | 속도 | 뽑힌 이유 |
|---|---|---|---|---|---|---|---|---|
| 1 | yt-abc123 | YouTube | ... | https://... | 120000 | 6.2 | 3400/h | ... |
```
- 열은 머리글 이름으로 찾는다. `id`·`제목`은 필수, 나머지는 없어도 된다.
- 앞머리 `selected`가 없으면 1위가 선택된 것으로 본다.

`vault/분석/YYYY-MM-DD-<id>.md` 자유 형식 md(앱은 그대로 보여 줌).

`out/YYYY-MM-DD/`
- `video_9x16.mp4`, `card_*.png`(P5, 없으면 `carousel/*.png`), `video_meta.txt`(P6 길이·TTS·경고, 화면에 표시), `captions.md`(`## YouTube`, `## 인스타`, `## 틱톡`, `## X` 절), 앱이 쓰는 `human_line.txt`, `publish_log.md`

## 3. 구조

```
dashboard/
  __main__.py     # python -m dashboard [--root 경로] [--sample] [--port 8765]
  app.py          # FastAPI 라우트 (얇게)
  vault.py        # 순수 함수: 앞머리·표 읽기, 선택 바꾸기, 캡션 읽고 쓰기, 시험 게시 기록
  paths.py        # 날짜·파일 이름 검사, 루트 밖 경로 차단
  templates/index.html
  static/style.css
  sample/         # 화면 확인용 예시 데이터(vault/, out/)
  requirements.txt
tests/dashboard/test_vault.py test_paths.py test_app.py
```

- 127.0.0.1에만 띄운다. 파일 제공은 날짜 형식·파일 이름을 검사하고 루트 밖으로 나가는 경로는 막는다.
- 상태는 전부 파일(md·txt)에 있다. 옵시디언에서 고쳐도, 앱에서 고쳐도 같은 파일.

## 4. 시험 게시 규칙 (P7 전까지)

- 플랫폼을 하나 이상 고르고, 고른 플랫폼마다 공개 범위를 직접 고르고(기본값 없음, 틱톡 규칙), 동의 체크를 해야 버튼이 동작한다.
- 결과는 `out/날짜/publish_log.md`에 "시험(업로드 안 함)"으로 남는다. 네트워크 호출은 없다.

## 5. Task

| Task | 내용 | 상태 |
|---|---|---|
| T1 | `vault.py` 순수 함수 + pytest | 완료 |
| T2 | `paths.py` 경로 검사 + pytest | 완료 |
| T3 | FastAPI 라우트, 템플릿, 스타일 | 완료 |
| T4 | 예시 데이터, `--sample` 실행 | 완료 |
| T5 | TestClient 스모크 테스트, 브라우저 화면 확인 | 완료 |
| T6 ✅ | P1 결과물이 나오면 실제 `vault/`로 연결 확인 | 2026-12-20 맥에서 실제 vault로 사용 중 |
| T7 ✅ | P7 붙이기: 시험 게시 → 실제 업로드 | 2026-12-21 03:14 YouTube 비공개 실제 게시 |

## 6. 실행

```bash
cd ai-news-radar
python3 -m venv .venv && source .venv/bin/activate
pip install -r dashboard/requirements.txt
python -m dashboard --sample      # 예시 데이터로 보기
python -m dashboard               # 레포의 vault/·out/ 보기
# 브라우저에서 http://127.0.0.1:8765
```
