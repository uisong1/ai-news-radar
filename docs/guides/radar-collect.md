# 매일 아침 수집 (P1) 쓰는 법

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
4. PR이 main에 합쳐지면 예약 실행이 켜진다. 바로 보고 싶으면 Actions 탭 → daily-collect → Run workflow.

키가 없으면 YouTube는 건너뛰고 HN만 모은다. 모든 출처가 0개면 노트를 쓰지 않고 실패로 끝난다(전날 노트는 그대로).

## 맥에서 직접 돌리기

```bash
cd ai-news-radar
export YOUTUBE_API_KEY=...        # 없으면 HN만
python3 -m radar collect --dry-run   # 파일 안 쓰고 결과만 보기
python3 -m radar collect             # vault/수집/오늘.md 저장
python3 -m pytest tests/radar -q     # 테스트
```

Python 3.10 이상, 표준 라이브러리만 쓴다(설치할 것 없음, 테스트만 pytest).

## 기준 바꾸기

숫자는 전부 `radar/settings.py` 한 곳: 신선도 6~72시간, 최소 조회 5만 / HN 100점, 가중치 0.5·0.3·0.2,
🔥 3배, 상위 10개, 14일 안에 다룬 도구는 자동 선택에서 건너뜀. 2주 돌려 보고 조정한다.

## 쓰는 유닛 (YouTube 하루 10,000 무료)

채널 1개당 약 3유닛(channels 1 + playlistItems 1 + videos 1), 키워드 검색 4개(search 별도 한도 100회 중 4회 + videos 4).
채널 30개여도 하루 100유닛 안쪽.
