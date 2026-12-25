# YouTube 로그인이 7일마다 풀리지 않게 하기

Google Cloud 앱 "Ai_content_auto"가 **테스트 중** 상태라서, 2026-12-20 17시에 받은 로그인이 7일 뒤 **2026-12-27 17:00 KST**에 끊긴다(토큰 파일의 refresh_token_expires_in으로 계산). 앱을 **프로덕션**으로 바꾸면 이 제한이 없어진다. 혼자 쓰는 앱이라 Google 심사는 필요 없다(로그인할 때 "확인되지 않은 앱" 경고만 뜸).

## 1. 브랜딩 채우기 (약 3분)

[Google 인증 플랫폼 → 브랜딩](https://console.cloud.google.com/auth/branding) (프로젝트 ai-news-radar)

| 칸 | 넣을 값 |
|---|---|
| 앱 홈페이지 | `https://github.com/uisong1/ai-news-radar` |
| 개인정보처리방침 링크 | `https://github.com/uisong1/ai-news-radar/blob/main/docs/privacy.md` |
| 승인된 도메인 | `github.com` |

저장.

## 2. 앱 게시

[대상(Audience)](https://console.cloud.google.com/auth/audience) → **앱 게시** → 확인. 상태가 "프로덕션 단계"가 되면 끝.

## 3. 다시 로그인 (한 번만)

테스트 중에 받은 로그인은 그대로 7일 뒤 끊기므로 새로 받는다. 맥 터미널에서:

```
cd ~/Code/ai-news-radar && python3 -m radar.publish.auth YouTube
```

브라우저에서 "확인되지 않은 앱" → **고급** → **Ai_content_auto(으)로 이동** → 브랜드 계정 「오늘의 AI 한 장」 선택 → 허용.

## 안 될 때

- 1단계에서 `github.com`을 승인된 도메인으로 못 넣게 하면: 레포 Settings → Pages에서 Source를 `main` / `/docs`로 켜고, 홈페이지 `https://uisong1.github.io/ai-news-radar/`, 개인정보처리방침 `https://uisong1.github.io/ai-news-radar/privacy`, 승인된 도메인 `uisong1.github.io`로 넣는다.
- 2단계 "앱 게시"가 회색이면 브랜딩 페이지 위쪽에 빠진 칸 경고가 있는지 본다.
