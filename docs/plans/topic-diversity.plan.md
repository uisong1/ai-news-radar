# 상위 10개 화제 다양화 플랜

상태: 승인됨 (2026-12-14 20:05 KST, 사용자 "플랜대로 구현"). 2절 1~3 구현 완료 ✅

## 1. 문제

2026-12-14 수집 노트 상위 10개 중 6개가 같은 "GPT-6.3 Astra" 소식(HN 2개, YouTube 4개). 큰 소식이 나온 날엔 그 하나가 목록을 다 차지해서, 1위로 대본을 못 만들면 2·3위도 같은 화제라 다른 소재로 넘어갈 수 없고, 대시보드에서 고를 것도 없다.

원인: `score.score_items`는 글마다 따로 점수를 내고, `__main__.run_collect`가 점수순 상위 10개를 그대로 자른다. 같은 화제를 묶는 단계가 없다. 기존 `topics_of`는 "gpt", "claude" 같은 큰 이름만 봐서 묶기엔 너무 넓다.

## 2. 고칠 방법 (추천)

1. **같은 화제 묶기** (`radar/cluster.py`, 순수 함수): 제목을 소문자 단어로 나누고, 흔한 말(the, ai, new, video, shorts …)과 큰 이름("gpt", "claude" 등 `TOPIC_KEYWORDS`)은 뺀 **구별 단어**를 남긴다. 버전 표기("6.3", "gpt-6.3", "5.2")는 구별 단어로 친다. 두 글이 구별 단어를 2개 이상 같이 쓰면 같은 화제로 묶는다.
   - 예: "GPT-6.3 Astra" / "Introducing GPT-6.3 Astra" / "GPT-6.3 Astra at work" → 구별 단어 {6.3, astra} 공유 → 한 묶음
   - "Latest Insane Updates That Changed How I Use Claude"는 공유 구별 단어가 없어 따로
2. **묶음당 최대 2개**만 상위 10에 넣는다 (점수 높은 순, 가능하면 서로 다른 플랫폼 하나씩). 남은 같은 화제 글은 버리지 않고 대표 글 "뽑힌 이유"에 `같은 화제 N개 더`로 적는다 (화제 크기 신호로 유지).
3. 순서: 점수 → 소재 분류(Gemini) → **묶기·자르기** → 상위 10. `produce`의 3위까지 재시도는 자연히 다른 화제로 넘어간다.

수정 파일: 새 `radar/cluster.py`, `radar/settings.py`(`MAX_PER_TOPIC = 2`, `CLUSTER_MIN_SHARED = 2`, 흔한 말 목록), `radar/__main__.py`(run_collect 한 줄), `radar/score.py`(Scored.reason에 덧붙이기용 함수), 테스트 `tests/radar/test_cluster.py`.

## 3. 트레이드오프

- 구별 단어 2개 기준은 단순해서 다른 말로 쓴 같은 소식("OpenAI's new model is out")은 못 묶는다. 대신 엉뚱한 글을 묶을 위험이 적다. 모자라면 다음에 Gemini 소재 분류 호출에 "화제 이름"을 같이 받아 묶는 방식으로 바꿀 수 있음(추가 호출 없음).
- 큰 소식 날엔 그 화제의 좋은 영상 레퍼런스가 2개로 줄어든다. "같은 화제 N개 더"로 크기는 보이게 남긴다.
