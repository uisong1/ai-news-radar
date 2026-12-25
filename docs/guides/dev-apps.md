# 틱톡·인스타·X 개발자 앱 만들기 — 붙여 넣기용

준비물은 다 레포에 있다. 칸마다 아래 값을 그대로 붙여 넣으면 된다. **가입·제출·결제는 직접** 한다. 비밀값(Client secret 등)은 채팅에 붙이지 말고 맥 `~/.zshrc`에만 넣는다.

## 0. 공통 준비 (한 번, 1분)

TikTok은 약관·개인정보처리방침·웹사이트 주소를 **내가 가진 사이트**로 인증해야 해서 GitHub Pages를 켠다.

1. <https://github.com/uisong1/ai-news-radar/settings/pages> → Build and deployment → Source **Deploy from a branch** → Branch **main**, 폴더 **/docs** → Save
2. 1~2분 뒤 열리는지 확인: <https://uisong1.github.io/ai-news-radar/>

| 쓸 곳 | 주소 |
|---|---|
| 웹사이트 / 홈페이지 | `https://uisong1.github.io/ai-news-radar/` |
| 개인정보처리방침 | `https://uisong1.github.io/ai-news-radar/privacy/` |
| 이용약관 | `https://uisong1.github.io/ai-news-radar/terms/` |
| 데이터 삭제 안내 | `https://uisong1.github.io/ai-news-radar/privacy/` (삭제 항목 있음) |
| 리디렉션(콜백) | `http://127.0.0.1:8770/callback` |
| 앱 아이콘 1024×1024 | 레포 `docs/assets/app-icon-1024.png` (프로젝트 파일 `channel-art/app_icon_1024.png`와 같음) |

공통 설명(영문 120자 이하):

> Personal tool: the channel owner reviews a finished short video and posts it to their own account with one click.

공통 설명(한국어):

> 채널 운영자 본인이 완성된 짧은 영상을 확인한 뒤 자기 계정에 한 번에 올리는 개인용 도구입니다.

---

## 1. TikTok (약 15분 + 심사)

<https://developers.tiktok.com> → 로그인 → 오른쪽 위 프로필 → **Manage apps** → **Connect an app** → 소유자: 개인(Individual)

| 칸 | 값 |
|---|---|
| App icon | `app-icon-1024.png` |
| App name | `오늘의 AI 한 장` |
| Category | Entertainment (없으면 Photo & Video) |
| Description | 공통 설명(영문) |
| Terms of Service URL | 이용약관 주소 |
| Privacy Policy URL | 개인정보처리방침 주소 |
| Platforms | **Web**와 **Desktop** 체크, Website URL = 웹사이트 주소 |

**URL 인증(URL properties):** Verify → **URL prefix** → `https://uisong1.github.io/ai-news-radar/` 입력 → 서명 파일(`tiktok....txt`) 내려받기 → **그 파일을 이 스레드에 올려 주면 제가 `docs/`에 넣어요**(1~2분 뒤 Verify 누르기).

**Products → Add products:**
- **Login Kit** → Redirect URI (Desktop) `http://127.0.0.1:8770/callback`
- **Content Posting API** → **Direct Post** 켜기

**Scopes:** `user.info.basic`, `video.publish` 만.

**먼저 Sandbox로 시험(심사 없이):** 앱 화면 위 **Sandbox** → 새 샌드박스 → Target Users에 내 틱톡 계정 추가 → 샌드박스의 Client key/secret으로 아래 환경 변수 설정 → 로그인. 이때 게시는 **나만 보기**만 된다.

**맥 `~/.zshrc`:**
```bash
export TIKTOK_CLIENT_KEY='...'     # 화면의 Client key
export TIKTOK_CLIENT_SECRET='...'  # 화면의 Client secret
```
그다음 `source ~/.zshrc && cd ~/Code/ai-news-radar && python3 -m radar.publish.auth 틱톡`

**심사 제출(나중에, 공개 게시용):** App review 칸에 붙여 넣기
- user.info.basic: `Shows the creator's TikTok nickname and avatar on the posting screen so the owner can confirm which account the video goes to.`
- video.publish: `After the owner reviews a finished vertical video in the desktop app, they choose privacy, interaction settings and content disclosure, then click Post. The app uploads that one video to their own account via Direct Post. No scheduled or automated posting.`
- 데모 영상: 앱 ⑤ 게시 칸의 "틱톡 설정"(계정 이름, 공개 범위, 댓글·듀엣·스티치, 상업 콘텐츠 공개, 동의 문구)을 고르고 게시하는 장면을 화면 녹화(50MB 이하). 화면은 틱톡 감사 기준대로 만들어 둠(`dashboard/tiktok_form.py`).

---

## 2. Instagram (약 10분, 심사 없이 내 계정)

먼저 인스타 앱 → 설정 → 계정 유형 → **프로페셔널 계정**(크리에이터)으로 바꾸고 **공개 계정**이어야 한다.

<https://developers.facebook.com/apps> → **Create App**

| 단계 | 고를 것 / 넣을 값 |
|---|---|
| 사용 사례 | **Other** → 앱 유형 **Business** |
| App name | `oneul-ai-hanjang` (Meta는 앱 이름에 상표 단어가 있으면 거절할 수 있어 영문 소문자) |
| App contact email | 본인 이메일 |
| Business portfolio | 건너뛰기(지금은 안 해도 됨) |
| 제품 | **Instagram** → Set up → **API setup with Instagram login** |
| 권한 | `instagram_business_basic`, `instagram_business_content_publish`만 남기고 나머지 체크 해제 |
| 액세스 토큰 생성 | **Add account** → 내 인스타 로그인(테스터로 추가됨) → **Generate token** |
| Business login settings → Redirect URL | `https://uisong1.github.io/ai-news-radar/` |
| Data deletion request URL | 데이터 삭제 안내 주소 |
| App settings → Basic → Privacy policy URL | 개인정보처리방침 주소 |
| App settings → Basic → App icon | `app-icon-1024.png` |

받은 토큰과 화면에 보이는 Instagram 사용자 ID로 맥에서 한 번:
```bash
cd ~/Code/ai-news-radar
python3 -m radar.publish.auth 인스타 --token '받은토큰' --user-id '사용자ID' --graph-host graph.instagram.com
```
(토큰은 터미널에만 붙여 넣고 채팅엔 붙이지 않기. 60일짜리 장기 토큰이다.)

---

## 3. X (약 10분 + 결제 등록)

<https://developer.x.com> → 개발자 계정 가입(사용 목적 칸에 아래 문장) → Projects & Apps → 앱 만들기

사용 목적(영문 250자 이상 요구 시):
> I run a small Korean YouTube/TikTok channel about new AI tools. I built a personal desktop tool that lets me review a finished short video and post it with a short caption to my own X account with one click. It only posts to my own account after I review each post. It does not read other users' data, does not automate replies, likes or follows, and does not post on a schedule. Expected volume is about 3 posts per week.

| 칸 | 값 |
|---|---|
| App name | `oneul-ai-hanjang` (X 전체에서 겹치지 않아야 함, 겹치면 뒤에 숫자) |
| Description | 공통 설명(영문) |
| User authentication settings → App permissions | **Read and write** |
| Type of App | **Native App** (비밀값 없이 PKCE) |
| Callback URI / Redirect URL | `http://127.0.0.1:8770/callback` |
| Website URL | 웹사이트 주소 |
| Terms of service | 이용약관 주소 |
| Privacy policy | 개인정보처리방침 주소 |

저장하면 나오는 **OAuth 2.0 Client ID**만 쓴다:
```bash
export X_CLIENT_ID='...'
```
`source ~/.zshrc && cd ~/Code/ai-news-radar && python3 -m radar.publish.auth X`

**결제:** X API는 쓴 만큼 내는 방식이라 결제 수단 등록·크레딧 충전이 필요하다(주 3편이면 월 1달러도 안 됨, p7-publish.plan.md X1). 이건 직접.

---

## 끝나면

각 플랫폼 로그인까지 마치면 앱 ⑤에서 플랫폼을 고르고 시험 게시(틱톡 나만 보기, 인스타는 올린 뒤 보관). 결과는 `out/날짜/publish_log.md`.
