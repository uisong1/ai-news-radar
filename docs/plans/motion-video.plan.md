# 영상 디자인 v2 plan: 웹 화면 장면 + 움직임 (P5·P6 다시 만들기)

> **상태: 승인됨 (2026-12-14 16:07 KST, 사용자 "내가 쓸 것 중에 최대한 좋은 걸로 확정해서 ㄱㄱ").** 같은 시각 "도구는 안 파는 기준"으로 바뀌어 결정 D1을 Remotion으로 바꿔 확정. 아래 6장이 확정안.
>
> **메모 다는 법**: 고치고 싶은 줄 바로 아래에 `> 메모:`로 시작하는 줄을 넣으면 됩니다.

- 계기: 2026-12-14 사용자가 P5·P6 첫 결과(카드가 한 장씩 넘어가는 영상)와 시안 A·B·C가 모두 마음에 안 든다고 함. 참고로 준 릴스(hongik.man, 30초)의 느낌으로 가기로 함(시안 1장 보고 "좋다").
- 바뀌는 문서: [card-video.plan.md](card-video.plan.md)의 P5 렌더링 방식과 P6 영상 합성. 대본 읽기·정책 확인·TTS·자막 타이밍·캡션 꾸러미는 그대로 쓴다.
- 쓸 ECC 도구: `frontend-design-direction`, `make-interfaces-feel-better`(장면 디자인), `motion-foundations`·`motion-patterns`(움직임 규칙 참고), `remotion-video-creation`(Remotion 규칙), `python-testing`

## 1. 참고 릴스에서 본 것 (6장면 확인)

| 요소 | 참고 영상 | 우리 쪽 |
|---|---|---|
| 배경 | 연한 모눈종이, 가운데가 살짝 밝음. 가끔 어둡게 흐린 장면 | 같은 구조, 색은 우리 색(결정 D2) |
| 화면 | 실제 문서 페이지·앱 화면을 맥 창 테두리에 넣고 그림자·은은한 빛. 위에 회사 이름 배지를 선으로 연결 | P4가 찍은 **공식 페이지 캡처**를 창에 넣음. 배지는 로고 그림이 아니라 제품 이름 글자(상표 문제 피함) |
| 커서 | 마우스 커서가 움직이며 짚음 | 캡처 안 강조 위치로 이동(위치는 결정 D5) |
| 자막 | 화면 가운데 아래 큰 굵은 글씨 한두 단어씩, 핵심 단어만 강조색. 가끔 손글씨체 | 같은 방식. TTS 단어 시각에 맞춰 나옴 |
| 장면 | 1~2초마다 바뀜. 아이콘 타일 줄, 터미널 창 여러 개, 목록 카드 | 장면 종류 6개(3장)를 대본에 맞춰 고름 |
| 얼굴 | 아래 절반에 진행자 | **안 씀**(얼굴 비공개 결정). 그 자리는 화면과 자막이 채움 |

베끼지 않을 것: 그 채널의 캐릭터(픽셀 마스코트), 모서리 픽셀 장식 모양, 주황 색 조합 그대로. 구조(모눈 배경 + 창 + 큰 자막)만 가져오고 모양은 우리 것으로.

## 2. 접근 방식 (확정)

장면을 **Remotion(React로 영상 만드는 도구)** 컴포지션으로 만들고, Python 파이프라인이 대본·음성 길이·단어 시각·캡처 경로를 JSON(props)으로 넘겨 `npx remotion render`로 mp4를 만든다.

- 프레임 단위로 움직임을 계산하는 API(`useCurrentFrame`, `spring`, `interpolate`), 장면 전환(`@remotion/transitions`), 단어 자막(`@remotion/captions`)이 이미 있어 참고 영상 수준의 움직임을 직접 짜는 것보다 빨리, 더 매끄럽게 만든다.
- 음성(narration.wav)과 캡처 이미지는 Remotion의 `public/`에 복사해 `staticFile()`로 씀.
- 브라우저는 맥에서는 Remotion이 받는 Chrome Headless Shell, 이 클라우드에서는 이미 깔린 Chromium(`--browser-executable`).
- Node는 맥에 이미 있음(ECC 훅이 Node를 씀). `video/` 폴더에 `npm ci` 한 번.

### 결정 D1. 렌더링 도구 (확정: Remotion)

| | HTML/CSS + Playwright (Python) | Remotion (React) |
|---|---|---|
| 지금 코드와 | 그대로 이어짐 | Node·React 새로 들임(Python이 CLI 호출) |
| 움직임 표현 | CSS 애니메이션, 시간 맞춤 직접 구현 | 프레임 단위 API·전환·단어 자막 기본 제공 |
| 라이선스 | 제한 없음 | **개인 무료**([가격](https://www.remotion.dev/docs/license/pricing)). 도구를 팔지 않기로 해서(2026-12-14) 문제없음 |
| ECC 도구 | `ui-demo` 참고 | `remotion-video-creation` 스킬(규칙 29개) 그대로 사용 |

**확정: Remotion.** 내가 쓰는 도구라 라이선스 걱정이 없어졌고, 움직임 품질과 만드는 속도가 더 좋다.

## 3. 장면 종류

| 장면 | 쓰는 곳 | 모양 | 움직임 |
|---|---|---|---|
| S1 훅 | 카드 1 | 모눈 배경 + 제품 이름 배지 + 큰 두세 줄 문구, 핵심 단어 강조 | 글자 줄마다 아래에서 올라옴, 강조 단어 펜 칠 |
| S2 공식 화면 | 카드 5(캡처) 또는 캡처가 있는 카드 | 맥 창 + 캡처 + URL 바 + 배지 연결선 + 커서 | 창이 살짝 커지며 등장 → 커서 이동 → 강조 상자 |
| S3 숫자 | 가격·한도·속도 같은 숫자가 있는 카드 | 아주 큰 숫자 + 단위 + 한 줄 설명 | 숫자 올라가며 세기 |
| S4 목록 | 기능 2~4개가 나오는 카드 | 작은 카드 2~4개가 세로로 | 하나씩 들어옴, 체크 표시 |
| S5 비교 | "vs", "대신" 같은 말이 있는 카드 | 두 칸 나란히 | 왼쪽 흐려지고 오른쪽 강조 |
| S6 마무리 | 마지막 카드 | 짧은 행동 문구(저장·팔로우), 출처 한 줄 | 천천히 확대 |

- 장면 고르기는 규칙 함수(순수 함수, 테스트)로: 카드 번호·캡처 유무·숫자 유무·키워드. 대본에 `> 장면: S3` 줄이 있으면 그걸 따름(P4와 형식 합의, 파이프라인 스레드에 알림).
- 강조 단어: 대본 문구에서 `**단어**`로 표시하면 강조색. 없으면 강조 없이.
- 직전 편과 장면 순서·강조색 조합이 겹치지 않게 순환(반복형 콘텐츠 판정 대비).
- 자막(내레이션): 화면 아래 큰 글씨, 1~2단어씩. Google TTS v1beta1의 단어 시각(SSML `<mark>` + timepoints)으로 맞추고, 시각을 못 받으면 지금처럼 글자 수 비율로.
- 빠른 장면 전환: 카드 한 장 안에서도 2~3초가 넘으면 같은 장면 안에서 확대·이동으로 변화.

## 4. 파일 구조

```
video/                      # Remotion 프로젝트 (Node)
  package.json, remotion.config.ts, tsconfig.json
  src/Root.tsx              # 컴포지션 등록 (1080×1920, 30fps, 길이는 props로)
  src/Short.tsx             # 장면 이어 붙이기 + 음성 + 단어 자막 + 진행 막대
  src/scenes/Hook.tsx Screen.tsx Number.tsx List.tsx Compare.tsx Outro.tsx
  src/ui/Grid.tsx Window.tsx Badge.tsx Caption.tsx theme.ts
  public/fonts/             # Pretendard + 손글씨체(OFL)
radar/motion/               # Python 쪽
  scenes.py                 # 순수 함수: 카드 → 장면 종류·데이터(강조 단어, 숫자, 목록)
  props.py                  # 순수 함수: 대본 + 음성 길이 + 단어 시각 → Remotion props JSON
  build.py                  # CLI: python -m radar.motion 날짜 → TTS → props → npx remotion render
tests/motion/
```

- 그대로 쓰는 것: `radar/cards/layout.py`(대본 읽기·정책 확인), `radar/video/`의 tts·timing·package·audio.
- `radar/cards/render.py`(Pillow 카드)는 썸네일·캐러셀용으로 남김(D4). `radar/video/build_video.py`(정지 카드 영상)는 Remotion이 안 될 때 비상용으로 남김.
- 출력 파일 이름은 그대로(`video_9x16.mp4`, `subtitles.srt`, `captions.md`, `video_meta.txt`). 앱(P8)은 바꿀 것 없음.

## 5. Task

| Task | 내용 | 완료 기준 |
|---|---|---|
| M1 ✅ | Remotion 장면 6종 + 공통 UI, 정지 화면으로 확인 | 예시 소재로 6장면 캡처, 사용자 확인 |
| M2 ✅ | `scenes.py` 장면 고르기 규칙, 강조 단어 읽기 | pytest |
| M3 ✅ | `props.py` 대본·음성 → props JSON | pytest |
| M4 ✅(Google 단어 시각은 키 받은 뒤 실측) | `timeline.py` + Google TTS 단어 시각(mock 테스트) | pytest |
| M5 ✅(무음 미리보기까지) | `build.py` 합성, 예시 소재 30~45초 영상 | 사용자가 보고 "좋다" |
| M6 ✅ | 맥에서 렌더 시간 측정 | 1편 3분 이하(제안값) → 2026-12-20 맥에서 Gemini 음성 포함 약 2분(26.8초 영상) |
| M7 | P4 대본 형식에 `> 장면:`·`**강조**` 추가 합의(파이프라인 스레드) | 대본 1편이 그대로 들어감 |

예상 시간: 12~18시간.

## 6. 결정 (2026-12-14 확정, 기준: 내가 쓰기에 가장 좋은 것)

- **D1 렌더링 도구: Remotion.** (2장)
- **D2 우리 색 (2026-12-14 16:51 KST 변경, 사용자 "A 말한거야"): A 팝.** 크림(#FFF4E2) 모눈 배경, 강조 코랄(#FF5A36), 보조 강조(형광펜) 민트(#9BF0C9), 글꼴 Black Han Sans(OFL). 처음 안(파랑+밝은 배경+Pretendard)은 "검정 파랑 말고", "글꼴 맘에 안 듦"으로 바꿈. 시안 4개(A 팝·B 네온·C 산뜻·D 캔디)는 `video/src/ui/theme.ts` THEMES에 남아 있어 props `theme`로 바꿀 수 있음.
- **D3 손글씨체: 섞음.** 한 편에 1~2번, 강조 장면에만. OFL 무료 한글 손글씨체 1개.
- **D4 Pillow 카드: 남김.** 썸네일·인스타 캐러셀용.
- **D5 커서: 좌표가 있으면 커서 + 강조 상자, 없으면 화면 확대.** 좌표는 P4가 캡처할 때 Gemini에게 "강조할 곳" 상자를 받아 대본에 적음(파이프라인 스레드와 형식 합의). 그전까지는 확대만.
- **D6 장면 길이: 참고 영상처럼 빠르게.** 카드 하나(5~8초)를 장면 1개로 하되, 안에서 2초마다 변화(확대·다음 줄·강조)를 줘서 화면이 2초 넘게 멈춰 있지 않게.

## 구현 기록 (2026-12-14)

- `video/`(Remotion 4.0.549, React 19) + `radar/motion/`(scenes·props·build). 장면 7종(hook·text·screen·number·list·compare·outro), 단어 자막, 진행 막대, 모눈 배경, 손글씨 서명(나눔손글씨 붓, OFL).
- 대본 추가 문법(선택): 문구에 `**강조**`, 카드에 `> 장면: number`, `> 강조: x,y,w,h`(캡처 기준 0~1). 없으면 규칙으로 고름.
- 클라우드 컨테이너 렌더 시간: 22초 영상 약 1분 30초(CPU 4개). 맥은 더 빠를 것으로 예상(M6 측정 남음).
- 실행:
  ```bash
  cd video && npm ci && cd ..           # 처음 한 번
  RADAR_TTS=silent python -m radar.motion 2026-12-21 --root dashboard/sample   # 무음 미리보기
  GEMINI_API_KEY=... python -m radar.motion 날짜          # 실제(기본 Gemini TTS, tts-voice.plan.md)
  cd video && npx remotion studio       # 브라우저에서 장면 미리보기·수정
  ```
- ~~남은 것: M6, M7, Google TTS 키~~ → M6 ✅(2026-12-20 맥 약 2분), M7 ✅(PR 9), TTS는 Gemini로 바꿔 키 불필요(tts-voice.plan.md).
