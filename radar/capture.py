"""공식 페이지 화면 캡처 (카드 5번 "확인 결과"용). Playwright가 없으면 건너뛴다."""
import sys
from pathlib import Path

VIEWPORT = {"width": 1080, "height": 1350}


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
            page = browser.new_page(viewport=VIEWPORT)
            page.goto(url, wait_until="networkidle", timeout=30_000)
            page.screenshot(path=str(out))
            browser.close()
    except Exception as exc:
        print(f"[경고] 캡처 실패 {url}: {exc}", file=sys.stderr)
        return None
    return out
