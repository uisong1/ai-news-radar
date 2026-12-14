# 매일 아침 수집·분석·대본 (P1·P3·P4) 쓰는 법

매일 07:00 KST에 GitHub Actions가 YouTube·HN에서 AI 화제 글을 모아 점수를 매기고
`vault/수집/YYYY-MM-DD.md`(옵시디언 노트)로 커밋한다. 1위가 자동 선택되고, 대시보드(P8)에서 바꿀 수 있다.

## 처음 한 번 할 일 (사용자)

1. **YouTube API 키 만들기** (무료, 5분)
   - Google Cloud 콘솔 → 새 프로젝트 → "YouTube Data API v3" 사용 설정 → 사용자 인증 정보 → API 키 만들기
   - 키 제한: "API 제한 → YouTube Data API v3"만 허용 추천
2. **키를 GitHub에 넣기**: 레포 Settings → Secrets and variables → Actions → New repository secret
   - 이름 `YOUTUBE_API_KEY`, 값: 위 키. (채팅·파일에 키를 붙여 넣지 마세요)
3. **감시 채널 고르기**: `docs/research/watchlist-candidates.md` 후보 중 10개를 `sources/watchlist.csv`에 한 줄씩
   (`youtube,@핸들,이름,이유`). 비워 둬도 키워드 검색으로 돈다.
4. **분석용 Gemini API 키** (무료 등급, 선택): Google AI Studio → Get API key → 같은 방법으로 Secret `GEMINI_API_KEY`.
   있으면 매일 수집 뒤 선택된 1개를 Gemini가 영상째 보고 `vault/분석/날짜-id.md`(첫 3초·장면표·구조·CTA·반응 이유·카드 구성안·확인할 사실)를 쓴다.
   YouTube URL 분석은 2026-12 기준 미리보기라 무료(하루 8시간 분량)지만 바뀔 수 있다.
5. PR이 main에 합쳐지면 예약 실행이 켜진다. 바로 보고 싶으면 Actions 탭 → daily-collect → Run workflow.

키가 없으면 YouTube는 건너뛰고 HN만 모은다. 모든 출처가 0개면 노트를 쓰지 않고 실패로 끝난다(전날 노트는 그대로).

## 맥에서 직접 돌리기

```bash
cd ai-news-radar
export YOUTUBE_API_KEY=...        # 없으면 HN만
python3 -m radar collect --dry-run   # 파일 안 쓰고 결과만 보기
python3 -m radar collect             # vault/수집/오늘.md 저장
export GEMINI_API_KEY=...
python3 -m radar analyze                       # 오늘 선택된 항목 분석
python3 -m radar analyze --id yt-abc --force   # 다른 항목을 다시 분석
python3 -m radar script                        # 사실 확인 → scripts/오늘.md
python3 -m pytest tests/radar -q     # 테스트
```

Python 3.10 이상, 표준 라이브러리만 쓴다(설치할 것 없음, 테스트만 pytest).

## 기준 바꾸기

숫자는 전부 `radar/settings.py` 한 곳: 신선도 6~72시간, 최소 조회 5만 / HN 100점, 가중치 0.5·0.3·0.2,
🔥 3배, 상위 10개, 14일 안에 다룬 도구는 자동 선택에서 건너뜀. 2주 돌려 보고 조정한다.

## 쓰는 유닛 (YouTube 하루 10,000 무료)

채널 1개당 약 3유닛(channels 1 + playlistItems 1 + videos 1), 키워드 검색 4개(search 별도 한도 100회 중 4회 + videos 4).
채널 30개여도 하루 100유닛 안쪽.

분석 지시문은 `radar/prompts/analysis.md` 한 파일이다. 고치면 다음 분석부터 반영된다. 모델은 `GEMINI_MODEL` 환경 변수로 바꿀 수 있다(기본 `gemini-3.8-flash`).

## 대본 자동 확정 (P4)

`python -m radar script`가 하는 일:
1. 분석 노트의 "확인할 사실"마다 적힌 공식 페이지를 실제로 열어 본다(HN 글은 원문 링크도).
2. Gemini가 "뒷받침된다"고 하고, 그 근거 인용구가 **페이지 본문에 글자 그대로 있을 때만** 사실로 인정한다.
3. 확인된 사실이 2개 미만이면 대본을 만들지 않는다(지어내지 않기 위해).
4. 첫 근거 페이지를 캡처해 `out/날짜/capture.png`(카드 5번용, Playwright가 있을 때).
5. 카드 6장 대본을 `scripts/날짜.md`로. 카드 사이 `---`, 맨 아래 `출처:` 줄(카드 플랜 P5 형식).
   - `out/날짜/human_line.txt`(대시보드의 "사람 한 줄")가 있으면 5번 카드에 넣고 `basis: 사람 경험 포함`.
   - 없으면 1인칭 체험 표현("직접 써 보니" 등)이 나오면 대본을 버리고, `basis: 공식 데모 기준`.
   - 직전 2편과 같은 구조 유형은 피한다.

## X·인스타 수집 (P2, 키를 넣을 때만 켜짐)

**X** (사용량 과금, 결정 2: 계정 10개 이하 → 월 약 7천 원 예상)
1. developer.x.com 콘솔에서 앱 만들기 → Bearer Token 발급. 콘솔에서 **월 지출 상한**을 꼭 설정(예: $7).
2. Secret `X_BEARER_TOKEN` 추가, `sources/watchlist.csv`에 `x,@핸들,이름,이유` 줄 추가.
3. 비용을 아끼는 방식: 계정 id는 처음 한 번만 조회해 `sources/x_cache.json`에 저장(Actions가 커밋),
   글은 매일 "게시 후 6~30시간" 구간만 읽어 같은 글을 두 번 사지 않는다. 평소 기준은 지난번 읽은 기록으로 계산.

**인스타** (공식 Business Discovery, 0원, 결정 3)
1. 인스타 계정을 프로페셔널(크리에이터/비즈니스)로 바꾸고 페이스북 페이지에 연결.
2. Meta 개발자 앱 → Instagram Graph API → 우리 계정 id와 장기 사용자 액세스 토큰 발급.
3. Secret `IG_USER_ID`, `IG_ACCESS_TOKEN` 추가, watchlist에 `instagram,@핸들,…` 줄 추가.
   상대가 비즈니스/크리에이터 계정이어야 보인다. 재생 10만 이상 릴스만 통과(사진은 조회수가 없어 빠짐).
   토큰은 보통 60일마다 갱신해야 한다(**확인 필요**).

## 주간 레퍼런스 분석 (P9)

매주 일요일 09:00 KST에 `weekly-analysis` 워크플로가 돌아요. 필요한 키는 매일 수집과 같은 `YOUTUBE_API_KEY`, `GEMINI_API_KEY`입니다.

- A 묶음(콘텐츠 개선용): "AI tools", "AI 툴 추천" 등으로 지난 7일 조회수 상위 10개
- B 묶음(앱 기능 확장용): "Claude Code automation", "AI content automation", "클로드 코드 자동화" 등 10개
- 결과: `vault/주간분석/YYYY-MM-DD.md` (맨 위에 "콘텐츠 개선점"과 "앱 기능 후보", 아래에 영상별 다섯 줄)
- 검색어는 `radar/settings.py`의 `WEEKLY_QUERIES`에서 바꿉니다. 유닛은 검색 7번 × 100 = 700 정도.
- 맥에서 직접: `YOUTUBE_API_KEY=... GEMINI_API_KEY=... python3 -m radar weekly`
