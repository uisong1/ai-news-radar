# 사실 확인이 공식 페이지를 못 읽을 때 (plan)

> **상태: 승인 (a) — 2026-12-21 21:27 KST 사용자 카드 "못 읽을 때만 Gemini가 읽기". V1–V3 구현 완료.**

## 1. 문제 (3일 연속 대본 실패)

| 날짜 | 소재 | 실패 이유 |
|---|---|---|
| 12-21 새벽 | HN 글 2개 | 분석이 원문을 안 읽고 추측성 주장 → 0개 (PR 31로 고침) |
| 12-21 재실행 | X 게시물 | twitter.com이 429, 원문을 못 읽음 → 0개 |
| 12-21 맥 | GPT-Live 1.2 (YouTube) | 확인 주소가 `openai.com/index/`(목록), 시간 초과 → 0개 |
| 12-20 맥 | Gemini Helium | blog.google 503 → 1개 (PR 35로 재시도 추가) |

지금 사실 확인은 **우리 코드가 직접 페이지를 받아** 그 안에 인용구가 글자 그대로 있는지 본다. 가장 확실하지만 openai.com·x.com처럼 자동 요청을 막는 곳이 많아, 화제가 큰 소재일수록 실패한다.

## 2. 바꾸는 방법

| | (a) 추천: 못 읽을 때만 Gemini가 읽기 | (b) 영상 속 말도 근거로 | (c) 지금 그대로 |
|---|---|---|---|
| 방법 | 직접 받기가 실패(403·429·5xx·시간 초과)했을 때만 Gemini에 [URL context](https://ai.google.dev/gemini-api/docs/interactions/url-context.md.txt)와 [Google 검색](https://ai.google.dev/gemini-api/docs/interactions/google-search.md.txt) 도구를 켜고 다시 확인. 근거 주소가 주장에 적힌 공식 도메인(같은 회사)일 때만 인정 | YouTube 소재는 영상에서 말한 내용도 "영상 기준"으로 사실 1개까지 인정 | 바꾸지 않음 |
| 확실성 | 인용구를 우리가 직접 대조하지 못하고 Gemini가 준 인용을 믿음. 대본에 "공식 발표 기준"은 그대로 | 영상 주장이 틀릴 수 있음(번역·과장 위험) | 가장 확실 |
| 대본 성공률 | 크게 오름 | 조금 오름 | 그대로(최근 3일 0편) |
| 비용 | Gemini 호출 몇 번 더(검색 도구는 무료 한도 안) | 없음 | 없음 |

**추천: (a).** 직접 읽기가 되면 지금처럼 글자 대조, 막힐 때만 Gemini가 대신 읽는다. 근거 도메인 검사로 엉뚱한 출처는 거른다.

## 3. Task (결정 후)

| Task | 내용 |
|---|---|
| V1 ✅ | `radar/verify.py`: 직접 받기 실패 시 `check_with_gemini(claim, url)` (url_context + google_search), 근거 URL의 도메인 검사 |
| V2 ✅ | Fact에 `via` 칸("직접 대조" / "Gemini 확인") → 대본 앞머리 `checked:`(예: 직접 대조 2, Gemini 확인 1)와 대본 모델에 주는 사실 줄에 표시. `출처:` 줄은 카드·영상이 읽으므로 주소만 둠 |
| V3 ✅ | 테스트(가짜 Gemini 응답: 지원·미지원·다른 도메인) |
| V4 | 맥에서 12-21 GPT-Live 1.2로 다시 만들어 확인 |

## 4. 구현 메모

- Gemini에 맡기는 경우: 직접 받기가 401·403·429·5xx·시간 초과·연결 실패일 때만(404 등은 아님), 주장마다 막힌 첫 링크 하나만.
- 인정 조건: supported=true, 인용 12자 이상, `source_url`의 도메인 끝 두 마디가 원래 링크와 같음(openai.com ↔ openai.com/index/gpt-live…).
- 프롬프트 `radar/prompts/verify_web.md`, 도구 `url_context`+`google_search`(`radar/llm.py` WEB_TOOLS).
