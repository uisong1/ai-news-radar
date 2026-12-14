# 목소리 플랜: Gemini TTS로 바꾸기 (2026-12-14 17:08 KST 사용자 "일단 구글로 해보자"로 승인, 구현 완료)

2026-12-14 17:07 KST 사용자: "제일 사람 같은 목소리", "일단 구글로 할까".

## 왜 바꾸나

지금 기본값은 Google Cloud TTS의 WaveNet(`ko-KR-Wavenet-A`)이다. 싸지만 구형이라 기계 느낌이 난다.
구글 안에서 가장 사람 같은 건 **Gemini TTS**다. 말투를 글로 지시할 수 있다(예: "친구한테 신기한 걸 알려 주듯 밝게").

| | WaveNet(지금) | Chirp 3 HD | **Gemini 3.8 Flash TTS(제안)** |
|---|---|---|---|
| 자연스러움 | 낮음 | 높음 | 높음 + 말투 지시 |
| 키 | Cloud TTS 키 새로 만들기 | Cloud TTS 키 새로 만들기 | **이미 있는 `GEMINI_API_KEY` 그대로** |
| 비용 | 월 400만 자 무료 | 월 100만 자 무료 | 오디오 1초 = 25토큰, 출력 $9/100만 토큰(2026-12-31까지, 1월부터 $18). 20초 영상 1편 ≈ 500토큰 ≈ 1원 미만 |
| 단어별 타이밍 | SSML mark로 받음 | mark 미지원 | 안 줌 |

출처: [Gemini API 음성 생성 문서](https://ai.google.dev/gemini-api/docs/generate-content/speech-generation?hl=ko), [Cloud TTS 가격](https://cloud.google.com/text-to-speech/pricing).

좋은 점은 Cloud TTS 키를 따로 만들 필요가 없다는 것이다(앞서 안내한 1~4단계 불필요). 맥에 `GEMINI_API_KEY`만 있으면 된다.

## 무엇을 바꾸나

1. `radar/video/tts.py`
   - 제공자 `gemini` 추가, 기본값을 `gemini`로 바꾼다. `google`(WaveNet), `say`, `silent`는 그대로 둔다.
   - 요청: `POST https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`, 헤더 `x-goog-api-key`.
     본문은 `contents`(대본 한 장) + `generationConfig.responseModalities=["AUDIO"]` + `speechConfig.voiceConfig`(목소리 이름)이다. 말투 지시는 문서 형식대로 넣는다.
   - 응답: base64 WAV(24kHz 모노 16bit)를 꺼내 기존 `SAMPLE_RATE`로 맞춰 저장한다. 필드가 없거나 형식이 다르면 `TTSError`.
   - 환경 변수: `RADAR_TTS_MODEL`(기본 `gemini-3.8-flash-tts`), `RADAR_TTS_VOICE`(기본 V1에서 정함), `RADAR_TTS_STYLE`(기본 V2에서 정함).
   - 503·429는 파이프라인 쪽처럼 2번까지 다시 시도한다.
2. 자막 타이밍
   - 지금도 카드마다 따로 합성하므로 **카드 단위 타이밍은 정확하다**.
   - 카드 안 단어 타이밍은 기존 `estimate_word_times`(글자 수 비례)로 추정한다. 카드가 짧아(60자 안쪽) 어긋남은 작을 것으로 본다.
   - 실제로 어긋나 보이면 다음 단계로 강제 정렬(오디오에 단어 시간 맞추기)을 따로 플랜한다. 지금은 안 한다.
3. 목소리 고르기 도구 `python -m radar.video.voices`
   - 같은 문장을 후보 목소리 6개로 뽑아 `out/voices/`에 wav로 저장한다. 사용자가 듣고 고른다.
4. 테스트(pytest, 네트워크는 mock): 요청 본문 모양, 응답 디코딩·누락 필드 오류, 재시도, 제공자 선택.

## 구현 기록 (2026-12-14)

- [x] 1 `tts.py` gemini 제공자(기본값), `_post_json` 재시도, WAV/PCM 둘 다 처리
- [x] 2 자막은 카드 단위 정확 + 카드 안 글자 수 추정(기존 코드 그대로 동작)
- [x] 3 `python -m radar.video.voices` (Kore, Aoede, Leda, Puck, Charon, Orus)
- [x] 4 테스트 `tests/video/test_tts_gemini.py` 12개
- [x] 실제 호출 확인: 맥에서 후보 6개 생성 성공(2026-12-14)

## 결정할 것

- **V1 목소리: `Orus`(남성) 확정, 지금은 Gemini로 진행** — 2026-12-14 17:18 KST 사용자가 후보 6개 중 6번 선택. 맥에서 실제 호출 성공 확인.
- **V2 말투 지시 기본값** 추천: "한국어로, 친구한테 새로 나온 도구를 신나게 알려 주듯 밝고 빠르게. 광고처럼 과장하지 말 것."
- **V2 말투: "자연"으로 변경** — 처음 기본값("신나게, 밝게, 조금 빠르게")은 사용자 "너무 AI스러워"(2026-12-14). 과장 없는 "자연" 말투를 기본값으로. 다른 후보는 `python -m radar.video.voices --styles`.
- **V3 ElevenLabs: 준비만 완료(2026-12-14 17:30 KST 사용자 "좋은데? 나중에 바꿀 수 있게 준비만, 일단 구글로")** — 사이트에서 들어 보니 더 사람 같음. 제공자 `elevenlabs` 추가(eleven_v3, 24kHz PCM). 바꿀 때: Starter(월 $6) 가입 → `sk_`로 시작하는 키를 `ELEVENLABS_API_KEY`, 목소리 ID를 `RADAR_TTS_VOICE`, `RADAR_TTS=elevenlabs`. 단어 시각(with-timestamps)은 바꿀 때 붙인다. 목소리 비교: `python -m radar.video.eleven`.

## 사용자가 할 일

- 맥 터미널에서 `echo 'export GEMINI_API_KEY=키값' >> ~/.zshrc` (GitHub Secrets에 넣은 것과 같은 키). 키는 채팅에 붙이지 않는다.
