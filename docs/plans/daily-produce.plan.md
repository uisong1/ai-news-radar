# 매일 완성본 자동 만들기 plan (대본 → 영상·카드·캡션이 앱에 준비되기)

> **상태: 승인됨 (2026-12-19 03:33 KST, 사용자 카드 "둘 다 추천대로 승인"). D1 = (a) 맥에서.** T1–T4 구현 완료, T5는 맥에서.
>
> **메모 다는 법**: 고치고 싶은 줄 바로 아래에 `> 메모:`로 시작하는 줄을 넣으면 됩니다.

- 상위: [roadmap.plan.md](roadmap.plan.md) "하루 흐름"(대본 바로 이어서 자동 P5·P6), [pipeline.plan.md](pipeline.plan.md) ⑥ 제작·⑦ 배포 꾸러미
- 그대로 쓰는 코드: `radar/motion`(Remotion 영상, [motion-video.plan.md](motion-video.plan.md)), `radar/cards`(Pillow 카드), `radar/video/package.py`(캡션), `dashboard/`(P8)
- 건드리지 않는 것: `.github/workflows/daily-collect.yml`(수집·대본, 다른 작업이 맡음)
- 쓸 ECC 도구: `python-patterns`, `python-testing`, `fastapi-patterns`, `browser-qa`, `remotion-video-creation`

## 1. 지금 상태 (2026-12-19 확인)

| 단계 | 매일 자동? | 확인한 것 |
|---|---|---|
| 수집·선별(P1) | 예, Actions 새벽 | `vault/수집/2026-12-18.md` 363개 → 10개 |
| 분석·대본(P3·P4) | 예, Actions | `scripts/2026-12-18.md`(미스트랄 5) |
| 카드·영상·캡션(P5·P6) | **아니오** | 손으로 `python -m radar.motion 2026-12-18` 돌리면 됨: 무음 미리보기 24.8초, 클라우드 CPU 4개에서 1분 27초, 장면 hook·text×3·screen·outro, 오류 없음 |
| 앱(P8) | 열면 보임 | 실제 데이터(12-18)로 열어 봄: 후보·분석·캡션·게시(시험) 다 뜸. 영상은 만든 뒤에만 보이고, 카드 이미지는 "아직 없음" |
| 게시(P7) | 없음 | [p7-publish.plan.md](p7-publish.plan.md) 승인 대기 → 2026-12-19 승인 |

즉 아침에 앱을 열어도 영상이 없다. 첫 업로드(2027-01-11) 전에 이 빈칸을 채워야 한다.

같이 본 문제(이번 plan 범위 밖, 기록만):
- 12-18 캡처(`out/2026-12-18/capture.png`)에 쿠키 동의 창이 화면을 가림 → 캡처 코드(대본 쪽)에서 쿠키 창 닫기 필요.
- 무음 기준 24.8초. 실제 음성은 더 길지만 목표 45~60초에 못 미칠 수 있음 → 실제 음성으로 1편 만들어 길이 확인(아래 T5).

## 2. 결정 D1: 영상을 어디서 만드나

| | (a) 맥에서, 앱을 열 때 | (b) GitHub Actions에서, 대본 직후 |
|---|---|---|
| 아침에 앱 열면 | 대본은 있고 영상은 2~3분 뒤 생김(화면에 "만드는 중") | 이미 영상이 있음 |
| 소재를 앱에서 바꾸면 | 그 자리에서 분석·대본·영상 다시 만듦 | Actions 수동 실행을 앱이 불러야 함(토큰 필요), 10분 이상 |
| 저장소 크기 | 영상은 맥에만(레포에 안 올림) | 매일 mp4 5~10MB 커밋 → 1년 2~3GB. git 기록에 계속 쌓임 |
| 게시(P7) | 영상이 이미 맥에 있음 | git pull로 받아야 함 |
| 키 | 맥에 이미 있는 GEMINI_API_KEY | Secrets에 이미 있음 |
| 맥이 꺼져 있으면 | 앱을 열 때 만듦(어차피 게시는 맥에서) | 상관없음 |

**추천: (a) 맥에서.** 게시 버튼도 맥에 있고, 소재를 바꿨을 때 바로 다시 만들 수 있고, 레포가 영상으로 불어나지 않는다. 기다리는 2~3분은 앱이 알아서 돌리는 동안 다른 칸(후보·분석·캡션)을 보면 된다.

## 3. 접근 (추천안 (a) 기준)

```
앱 열기 (python -m dashboard)
  └ git pull (레포에 바뀐 게 있으면, 실패해도 계속)
  └ 오늘 대본이 있고 out/날짜/video_9x16.mp4가 없으면 → 뒤에서 제작 시작
       radar.cards  → out/날짜/card_*.png   (썸네일·인스타 캐러셀)
       radar.motion → out/날짜/video_9x16.mp4, subtitles.srt, captions.md, video_meta.txt
  └ 화면 ④ 완성본: "만드는 중 (1/2 카드, 2/2 영상)" → 끝나면 자동 새로고침
앱에서 "이걸로" 바꾸기
  └ radar produce --id <고른 id> (분석·사실 확인·대본) → 위 제작 다시
④에 "다시 만들기" 버튼 (대본을 옵시디언에서 고쳤을 때)
```

- 제작은 앱 프로세스 안에서 한 번에 하나만(잠금 파일 `out/날짜/.making`). 같은 날짜 두 번 시작 안 함.
- 실패하면 `out/날짜/make_log.txt`에 이유를 남기고 화면에 보여 줌. 게시 버튼은 영상이 없으면 꺼짐.
- 무음(`RADAR_TTS=silent`)으로 만든 영상은 `video_meta.txt`의 "게시 금지"를 보고 게시 버튼을 막음.
- 새 파일: `dashboard/make.py`(제작 실행·상태 읽기, 상태 읽기는 순수 함수로 테스트), 라우트 `POST /d/{date}/make`, `GET /d/{date}/make-status`.
- `radar produce`는 이미 앞머리 `selected`부터 시도하므로 `--id` 없이 그대로 부른다(파이프라인 코드 변경 없음).
- `.gitignore`에 `out/*/video_9x16.mp4`, `out/*/audio/`, `out/*/narration.wav`, `out/*/.making` 추가 → 맥에서 만든 큰 파일이 커밋되지 않음.

## 4. Task

| Task | 내용 | 완료 기준 |
|---|---|---|
| T1 ✅ | `dashboard/make.py` 제작 실행(카드 → 영상), 잠금, 로그, 상태 | pytest(subprocess는 mock) |
| T2 ✅ | 앱 화면: 만드는 중 표시, 다시 만들기, 영상 없거나 무음이면 게시 막기 | TestClient + 브라우저 화면 확인 |
| T3 ✅ | 앱 시작 때 git pull + 오늘 영상 없으면 자동 제작 | 클라우드에서 무음으로 한 바퀴 |
| T4 ✅ | "이걸로" → `radar produce --id` → 제작 | pytest(mock) |
| T5 | 맥에서 실제 음성으로 1편: 길이·렌더 시간(motion M6) 기록 | 사용자가 보고 "좋다", 렌더 3분 이하 |

예상: 5~7시간(T5는 맥에서 10분).

## 5. 결정할 것

- **D1 영상 만드는 곳**: (a) 맥, 앱 열 때 (b) Actions. — 추천 (a).

## 구현 기록 (2026-12-19)

- `dashboard/make.py`: 단계 고르기(`plan_steps`, 대본 id가 선택과 다르면 대본부터, 영상이 대본보다 오래되면 카드·영상), 뒤에서 실행(`radar produce` → `radar.cards` → `radar.motion`), 잠금 `.making`, 기록 `make_log.txt`, 새 대본이면 옛 `captions.md`를 `captions.prev.md`로.
- 게시 막기: 만드는 중, 영상 없음, 무음 미리보기, 영상이 다른 소재일 때.
- 앱: ④에 진행 표시(10초 새로고침)·"다시 만들기"·만들기 기록, "이걸로" 누르면 새 소재로 다시 만들기. `python -m dashboard`는 열 때 git pull + 최근 날짜 자동 제작(`--no-make`로 끔).
- 클라우드 확인: 12-18 실제 대본으로 카드 → 영상(무음) 성공(약 2분), 화면에 영상·카드·게시 막힘 표시.
- 맥에서 처음 한 번: `cd video && npm ci`, `pip install -r radar/requirements-media.txt -r dashboard/requirements.txt`, 환경 변수 `GEMINI_API_KEY`.
