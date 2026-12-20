# P7 원클릭 게시 plan (초안)

> **상태: 승인됨 (2026-12-19 03:33 KST, 사용자 카드 "둘 다 추천대로 승인"). X1 (a) X 처음부터, X2 실제 채널 비공개 시험(인스타는 게시 후 보관), X3 `radar/publish/`.** T2·T7과 T3–T6의 코드는 완료(가짜 HTTP로 테스트). 실제 시험 게시는 사용자가 앱·키를 만든 뒤(T1).

- 상위: [roadmap.plan.md](roadmap.plan.md) P7, 결정 7(공식 API 직접 연결)·결정 9(맥 확인 화면)
- 화면: [p8-app.plan.md](p8-app.plan.md) ⑤ 게시 패널에 붙인다
- 쓸 ECC 도구: `short-video-distribution`(플랫폼별 파일 규격 점검), `x-api`, `crosspost`(캡션 다듬기 참고), `python-testing`

## 1. 목표

사람이 앱에서 완성본을 보고 플랫폼·공개 범위를 고른 뒤 버튼 한 번 → 4곳 업로드 → 결과 링크가 `publish_log.md`에 남는다.

지키는 선:
- 버튼은 사람이 누른다. 예약·무검토·자동 게시는 만들지 않는다.
- 한 번 성공한 플랫폼은 다시 누르면 건너뛴다(중복 게시 방지).
- 하나가 실패해도 나머지는 계속하고, 실패 이유를 화면에 보여 준다.
- 비밀값(토큰)은 레포에 두지 않는다. 맥 키체인 또는 `~/.config/radar/`(권한 600) + 환경 변수.

## 2. 플랫폼별 흐름 (2026-12 문서 기준, 구현 직전에 다시 확인)

| 플랫폼 | 방법 | 막히는 점 |
|---|---|---|
| YouTube | Data API v3 `videos.insert` 재개형 업로드, OAuth(데스크톱 앱), 범위 `youtube.upload`. 세로 3분 이하면 쇼츠로 분류 | 검증 안 된 프로젝트는 업로드가 비공개로 잠긴다는 말이 있어 0단계에서 시험(roadmap 2장). 할당량 넉넉함 |
| 인스타 | Instagram API 콘텐츠 게시: `media_type=REELS` 컨테이너 생성 → 영상 올리기 → 상태 확인 → `media_publish`. 영상은 공개 URL 또는 재개형 업로드(`upload_type=resumable`, rupload.facebook.com)로 올릴 수 있음 | 프로페셔널 계정·Meta 앱 필요. 24시간 50개 제한. 재개형 업로드를 쓰면 영상을 따로 공개 서버에 올릴 필요가 없음(추천) |
| 틱톡 | Content Posting API Direct Post: `creator_info/query`로 공개 범위 선택지 받기 → `FILE_UPLOAD` 청크 업로드 → 상태 조회 | 앱 감사 전에는 `SELF_ONLY`(나만 보기)만, 24시간 5명. 공개 범위는 creator_info가 준 값만, 기본값 없이 사람이 고름(앱이 이미 이렇게 함) |
| X | v2 미디어 청크 업로드(INIT → APPEND → FINALIZE → STATUS) → `POST /2/tweets`에 media_id | 무료 없음. 글 1개 $0.015, URL 포함 $0.20 → 캡션에 링크를 넣지 않는 게 기본 |

출처: [YouTube videos.insert](https://developers.google.com/youtube/v3/docs/videos/insert), [Instagram 콘텐츠 게시](https://developers.facebook.com/docs/instagram-platform/content-publishing/), [Instagram 재개형 업로드](https://developers.facebook.com/documentation/instagram-platform/content-publishing/resumable-uploads), [TikTok Content Posting API](https://developers.tiktok.com/doc/content-posting-api-get-started), [X 미디어 청크 업로드](https://docs.x.com/x-api/media/quickstart/media-upload-chunked)

## 3. 구조

```
radar/publish/            # (파이프라인 패키지 안, 파이프라인 스레드와 위치 합의 필요)
  base.py      # PublishResult(platform, ok, url, error), 플랫폼 함수 모양
  youtube.py   # upload(video, caption, privacy, token) -> PublishResult
  instagram.py
  tiktok.py
  x.py
  runner.py    # 고른 플랫폼을 차례로 실행, 이미 성공한 곳 건너뛰기, 로그 쓰기
  tokens.py    # 키체인/파일에서 토큰 읽기, 만료 시 갱신
dashboard/app.py          # /publish가 runner를 부름. RADAR_PUBLISH=live일 때만 실제 업로드
```

- 플랫폼 함수는 4개뿐이라 클래스 계층 없이 같은 모양의 함수 4개로 둔다.
- 기본은 시험 모드. 환경 변수 `RADAR_PUBLISH=live`와 화면의 동의 체크가 둘 다 있어야 실제 업로드.
- 결과는 `out/날짜/publish_log.md`에 플랫폼별 성공/실패·링크·시각으로 남기고, 성공한 플랫폼은 다음 클릭에서 건너뛴다.

## 4. Task

| Task | 내용 | 완료 기준 |
|---|---|---|
| T1 | 0단계 신청 확인(인스타 프로페셔널·Meta 앱, 틱톡 앱·감사 신청, YouTube API 프로젝트, X 개발자 계정·결제 여부) | 사용자가 계정·앱 만든 뒤 키 4종이 맥에 있음 |
| T2 ✅ | `runner.py` + 로그 형식 + 중복 방지, 플랫폼은 가짜 함수로 | pytest(네트워크 없음) 통과 |
| T3 ✅ | YouTube 연결, 비공개로 1건 시험 | 비공개 영상 링크가 로그에 남음 → 2026-12-21 03:14 KST 맥 앱 버튼으로 12-20 영상(27.7초) 비공개 게시, publish_log에 링크 기록 |
| T4 (코드 ✅, 실제 시험 남음) | 틱톡 연결, SELF_ONLY로 1건 시험 | 나만 보기 게시 확인 |
| T5 (코드 ✅, 실제 시험 남음) | 인스타 연결(재개형 업로드), 시험 계정 또는 보관 처리 | 릴스 게시 후 링크 기록 |
| T6 (코드 ✅, 실제 시험 남음) | X 연결(결정 X1 뒤) | 글 1개 게시 확인 |
| T7 ✅ | 앱에 결과 표시(플랫폼별 ✓/✗, 링크, 다시 시도) | 화면 점검(browser-qa) |

## 5. 결정할 것

- **X1. X 게시 비용**: 주 3편이면 월 약 $0.2(URL 없이). (a) 처음부터 붙임 (b) 3개 플랫폼 먼저, X는 반응 보고. — 추천: (a). 비용이 작고 버튼 하나 약속을 지킬 수 있다. 단 X 개발자 계정 결제 등록이 필요하다.
- **X2. 시험 게시 계정**: 실제 채널에 비공개로 시험 vs 시험용 계정. — 추천: 실제 채널 비공개(유튜브·틱톡). 인스타는 비공개 게시가 없어 게시 후 바로 보관 처리.
- **X3. 코드 위치**: `radar/publish/`(파이프라인 패키지) vs `dashboard/publish/`. — 추천: `radar/publish/`. CLI `python -m radar publish out/날짜`(pipeline.plan.md)와 앱이 같은 코드를 쓴다.

## 구현 기록 (2026-12-19)

- `radar/publish/`: `youtube.py`(재개형 업로드), `tiktok.py`(creator_info → init FILE_UPLOAD → 조각 PUT → 상태 확인), `instagram.py`(릴스 재개형 업로드 → 처리 확인 → media_publish → permalink), `x.py`(v2 initialize/append/finalize/상태 → 글, 링크는 빼서 $0.015), `runner.py`(이미 성공한 곳 건너뛰기, 실패해도 계속, `publish_log.md`에 ✓/✗), `tokens.py`(`~/.config/radar/tokens.json` 권한 600, YouTube·틱톡·X 자동 갱신), `auth.py`(처음 로그인, PKCE, 리디렉션 `http://127.0.0.1:8770/callback`), `package.py`(captions.md + 대본 제목 → 플랫폼별 글), `__main__.py`(앱 없이 `python -m radar.publish 날짜 --platform YouTube=private --yes`).
- 앱: `RADAR_PUBLISH=live`로 띄울 때만 실제 게시(배지 빨강 "실제 게시"). 아니면 지금처럼 시험 기록. 영상 없음·무음·다른 소재·만드는 중이면 버튼이 꺼짐(daily-produce.plan.md).
- 공개 범위: 인스타·X는 공개만 받음(그 외 고르면 올리기 전에 막음). 틱톡은 creator_info가 준 값만(감사 전엔 나만 보기).
- 2026-12 문서로 확인한 엔드포인트: [X 청크 업로드](https://docs.x.com/x-api/media/quickstart/media-upload-chunked), [틱톡 Direct Post](https://developers.tiktok.com/docs/en/content-posting-api-reference-direct-post), [인스타 재개형 업로드](https://developers.facebook.com/documentation/instagram-platform/content-publishing/resumable-uploads).
- 남은 것:
  - T1(사용자): 각 콘솔에서 앱 만들기, 리디렉션 주소 등록, 환경 변수(`YOUTUBE_CLIENT_ID/SECRET`, `TIKTOK_CLIENT_KEY/SECRET`, `X_CLIENT_ID`(+`X_CLIENT_SECRET`)), `python -m radar.publish.auth <플랫폼>` 한 번씩. 인스타는 Meta 앱에서 장기 토큰을 받아 `--token --user-id`로 저장.
  - T3–T6 실제 비공개 시험 1건씩.
  - ~~틱톡 감사 대비 화면~~ ✅ 2026-12-19: `dashboard/tiktok_form.py` + 게시 칸의 "틱톡 설정". 화면을 열 때마다 creator_info를 새로 받아 계정 이름, 공개 범위(그 계정이 준 값만, 기본값 없음), 댓글·듀엣·스티치(기본 꺼짐, 계정에서 막힌 건 회색), 상업 콘텐츠 공개(내 브랜드/브랜디드, 브랜디드는 나만 보기 불가), 음악 사용 확인·브랜디드 정책 동의 문구(링크), 최대 길이 확인, "몇 분 걸릴 수 있어요" 안내. 감사 신청 때 이 화면을 녹화해 내면 된다.
  - 인스타 Graph API 버전은 `RADAR_IG_GRAPH_VERSION`(기본 v21.0), 시험 때 최신으로 맞춤.
