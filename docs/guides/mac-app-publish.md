# 맥에서 앱 쓰기와 게시 준비 (P8·P6·P7)

매일 새벽 GitHub Actions가 수집·분석·대본까지 만들어 레포에 올린다. 맥에서 앱을 열면 그 대본으로 카드·영상을 만들고, 사람은 확인 뒤 게시 버튼만 누른다.

## 1. 처음 한 번 (10분)

```bash
cd ~/Code/ai-news-radar            # 레포 위치에 맞게
git pull
python3 -m pip install -r dashboard/requirements.txt -r radar/requirements-media.txt
cd video && npm ci && cd ..         # 영상(Remotion). Node 필요
```

키는 셸 설정(`~/.zshrc`)에 넣는다. 레포·채팅에는 넣지 않는다.

```bash
export GEMINI_API_KEY=...           # 목소리(TTS)와 소재를 바꿀 때 대본 다시 쓰기
```

## 2. 매일

```bash
cd ~/Code/ai-news-radar && python3 -m dashboard
```

- 열면 `git pull` → 오늘 영상이 없으면 카드·영상을 뒤에서 만든다(2~3분, ④에 "만드는 중").
- ①에서 "이걸로"로 소재를 바꾸면 분석·대본·카드·영상을 다시 만든다.
- 대본을 옵시디언에서 고쳤으면 ④ "다시 만들기".
- 게시 버튼은 영상이 없거나, 무음 미리보기거나, 다른 소재의 영상이면 꺼져 있다.
- 만들기 실패 이유는 ④ "만들기 기록"에 있다.

브라우저: <http://127.0.0.1:8765>. 앱은 내 맥에서만 열린다(127.0.0.1).

## 3. 게시 준비 (플랫폼마다 한 번)

리디렉션 주소는 모두 `http://127.0.0.1:8770/callback`. 클라이언트 ID·비밀은 `~/.zshrc`에 export. 토큰은 `~/.config/radar/tokens.json`(권한 600)에 저장된다.

| 플랫폼 | 콘솔에서 할 일 | 환경 변수 | 로그인 |
|---|---|---|---|
| YouTube | Google Cloud 기존 프로젝트 → OAuth 동의 화면(외부, 테스트 사용자에 내 계정) → 사용자 인증 정보 → OAuth 클라이언트 ID(데스크톱 앱) | `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET` | `python3 -m radar.publish.auth YouTube` |
| 틱톡 | developers.tiktok.com → 앱 만들기 → Login Kit + Content Posting API(Direct Post) → 리디렉션 등록 → 감사 신청(감사 전엔 나만 보기만) | `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET` | `python3 -m radar.publish.auth 틱톡` |
| 인스타 | 인스타를 프로페셔널 계정으로 → developers.facebook.com 앱 → Instagram API(콘텐츠 게시 권한) → 장기 액세스 토큰과 IG 사용자 ID 받기 | 없음 | `python3 -m radar.publish.auth 인스타 --token ... --user-id ...` (Instagram 로그인 방식이면 `--graph-host graph.instagram.com`) |
| X | developer.x.com → 프로젝트·앱 → OAuth 2.0 켜기(읽기·쓰기), 결제 등록 | `X_CLIENT_ID`(기밀 앱이면 `X_CLIENT_SECRET`도) | `python3 -m radar.publish.auth X` |

## 4. 실제로 올리기

```bash
RADAR_PUBLISH=live python3 -m dashboard
```

- ⑤ 배지가 빨간 "실제 게시"로 바뀐다. 이 모드에서만 진짜로 올라간다.
- 플랫폼·공개 범위를 고르고 동의 칸을 체크한 뒤 버튼 한 번. 결과 링크는 `out/날짜/publish_log.md`에 남고, 성공한 곳은 다시 눌러도 건너뛴다.
- 인스타·X는 공개만 된다. 처음 시험은 YouTube·틱톡 비공개로, 인스타는 올린 뒤 앱에서 보관.
- 틱톡 칸(계정 이름, 공개 범위, 댓글·듀엣·스티치, 상업 콘텐츠 공개, 동의 문구)은 틱톡 감사 기준대로 만든 것이다. 감사 신청 때 이 화면을 녹화해 낸다.

앱 없이: `python3 -m radar.publish 2026-12-21 --platform YouTube=private --platform 틱톡=private --yes`
