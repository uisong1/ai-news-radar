# ai-news-radar

해외 AI 소식(YouTube·Hacker News)을 매일 모아, 평소보다 잘 된 것 상위 10개를 옵시디언 노트로 남긴다.
설계: `docs/plans/pipeline.plan.md` (지금은 P1: 수집·선별·대기 목록·매일 실행).

## 실행

```bash
export YOUTUBE_API_KEY=...        # 없으면 YouTube는 건너뛰고 HN만
python3 -m radar collect          # vault/수집/YYYY-MM-DD.md 저장 (날짜는 KST)
python3 -m radar collect --dry-run   # 저장 없이 화면에 출력
python3 -m pytest tests/          # 테스트 (pip install -r requirements-dev.txt)
```

- 매일 07:00 KST에 GitHub Actions(`.github/workflows/daily.yml`)가 같은 명령을 돌리고 노트를 커밋한다. Actions 탭에서 수동 실행도 된다.
- 맥에서 `git pull` 하면 옵시디언(볼트 = `vault/`)에 그날 노트가 보인다.

## 설정 파일

| 파일 | 내용 |
|---|---|
| `radar/settings.py` | 기준값(신선도 6~72시간, 최소 조회 5만·HN 100점), 가중치, 키워드 |
| `sources/watchlist.csv` | 감시 채널 `platform,handle,name,why`. YouTube handle은 `@핸들` 또는 `UC…` 채널 ID |
| `sources/covered.csv` | 이미 다룬 소재 `date,title,url,keywords`. 여기 있는 링크는 다시 안 뽑는다 |

## 선별 방식 (요약)

1. 통과 조건: 게시 후 6~72시간, 제목이 AI 주제, 최소값 이상, 이미 다룬 링크 아님
2. 점수 = 0.5 × 배수 백분위 + 0.3 × 속도 백분위 + 0.2 × 교차 화제 (백분위는 플랫폼 안에서)
   - 배수 = 조회수 ÷ 채널 최근 20개 조회수 중앙값 (HN은 점수 백분위)
   - 속도 = 시간당 조회수(HN은 시간당 점수)
   - 교차 화제 = 같은 도구 이름이 다른 플랫폼에 24시간 안에 나옴
3. 상위 10개를 표로, 1위를 자동 선택 (최근 14일 안에 고른 도구와 겹치면 다음 순위)
