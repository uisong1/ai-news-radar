"""공식 페이지 화면 캡처 (카드 5번 "확인 결과"용). Playwright가 없으면 건너뛴다.

쿠키·동의 창이 화면을 가리지 않게: 수락 버튼을 눌러 보고, 그래도 남은 동의 창은 숨긴다.
(거부 버튼을 누르지 않는 이유: 사이트마다 거부 뒤 다시 묻는 창이 뜨는 일이 많음. 캡처용 브라우저는 매번 새로 열고 닫는다.)
"""
import re
import sys
from pathlib import Path

VIEWPORT = {"width": 1080, "height": 1350}
LOAD_TIMEOUT_MS = 30_000
SETTLE_MS = 2_500
CLICK_TIMEOUT_MS = 1_500

# 쿠키 창의 수락 버튼 글자 (영어·한국어 사이트에서 흔한 것)
ACCEPT_TEXT = re.compile(
    r"^\s*(accept( all| all cookies| cookies)?|allow( all)?( cookies)?|i agree|agree|got it|ok(ay)?"
    r"|모두 (허용|동의|수락)|동의|수락|확인)\s*$",
    re.IGNORECASE,
)

# 수락 버튼이 없거나 안 눌린 동의 창을 숨긴다: id·class·aria-label에 cookie/consent/gdpr가 있고
# 화면에 고정된(fixed·sticky) 요소, 그리고 잘 알려진 동의 도구의 상자.
HIDE_CONSENT_JS = r"""
() => {
  const known = ['#onetrust-consent-sdk', '#onetrust-banner-sdk', '#CybotCookiebotDialog',
                 '.cc-window', '.cookie-banner', '#cookie-banner', '#usercentrics-root',
                 '.osano-cm-window', '#truste-consent-track', '.qc-cmp2-container'];
  let hidden = 0;
  const hide = (el) => { el.style.setProperty('display', 'none', 'important'); hidden++; };
  known.forEach(sel => document.querySelectorAll(sel).forEach(hide));
  const word = /cookie|consent|gdpr|privacy-banner/i;
  document.querySelectorAll('body *').forEach(el => {
    const tag = `${el.id} ${el.className && el.className.baseVal === undefined ? el.className : ''} ${el.getAttribute('aria-label') || ''}`;
    if (!word.test(tag)) return;
    const pos = getComputedStyle(el).position;
    if (pos === 'fixed' || pos === 'sticky') hide(el);
  });
  document.documentElement.style.setProperty('overflow', 'auto', 'important');
  document.body.style.setProperty('overflow', 'auto', 'important');
  return hidden;
}
"""


def is_accept_label(text: str) -> bool:
    return bool(ACCEPT_TEXT.match(text or ""))


def _dismiss_consent(page) -> None:
    """수락 버튼을 하나 눌러 보고, 남은 동의 창은 숨긴다. 실패해도 캡처는 계속."""
    try:
        buttons = page.get_by_role("button", name=ACCEPT_TEXT)
        if buttons.count():
            buttons.first.click(timeout=CLICK_TIMEOUT_MS)
            page.wait_for_timeout(500)
    except Exception as exc:  # 버튼이 가려졌거나 사라짐: 숨기기로 넘어간다
        print(f"[안내] 쿠키 버튼 누르기 건너뜀: {exc}", file=sys.stderr)
    try:
        page.evaluate(HIDE_CONSENT_JS)
    except Exception as exc:
        print(f"[안내] 동의 창 숨기기 실패: {exc}", file=sys.stderr)


def capture(url: str, out: Path) -> Path | None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("[안내] Playwright가 없어 캡처를 건너뜁니다.", file=sys.stderr)
        return None
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport=VIEWPORT, locale="en-US")
            # networkidle은 광고·분석 요청이 끝없는 사이트에서 시간 초과가 남 → DOM 로드 후 잠깐 기다림
            page.goto(url, wait_until="domcontentloaded", timeout=LOAD_TIMEOUT_MS)
            page.wait_for_timeout(SETTLE_MS)
            _dismiss_consent(page)
            page.screenshot(path=str(out))
            browser.close()
    except Exception as exc:
        print(f"[경고] 캡처 실패 {url}: {exc}", file=sys.stderr)
        return None
    return out
