"""④' 자동 확인: 분석의 "확인할 사실"을 공식 페이지로 대조한다 (pipeline.plan.md 6절).

환각 방지: 페이지를 실제로 받아 오고, 모델이 낸 인용구가 그 본문에 글자 그대로 있어야만 통과.
"""
import html
import re
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from radar import settings

PROMPT_PATH = Path(__file__).parent / "prompts" / "verify.md"
WEB_PROMPT_PATH = Path(__file__).parent / "prompts" / "verify_web.md"
VIA_DIRECT = "직접 대조"
VIA_GEMINI = "Gemini 확인"
_URL_RE = re.compile(r"https?://[^\s)\]>|\"'`]+")
_TAG_RE = re.compile(r"<(script|style|noscript)\b.*?</\1>|<[^>]+>", re.S | re.I)
MIN_QUOTE_CHARS = 12
_BULLET_RE = re.compile(r"^\s*(?:[-*]|\d+[.)])\s+")


@dataclass(frozen=True)
class Claim:
    text: str
    urls: tuple[str, ...]


@dataclass(frozen=True)
class Fact:
    claim: str
    url: str
    quote: str
    korea: str
    via: str = VIA_DIRECT


def section(md: str, heading: str) -> str:
    """'## heading' 아래부터 다음 '## ' 전까지."""
    m = re.search(rf"^##\s*{re.escape(heading)}\s*$(.*?)(?=^##\s|\Z)", md, re.S | re.M)
    return m.group(1) if m else ""


def parse_claims(analysis_md: str) -> list[Claim]:
    claims = []
    for line in section(analysis_md, "확인할 사실").splitlines():
        line = _BULLET_RE.sub("", line).strip()
        if not line:
            continue
        urls = tuple(dict.fromkeys(u.rstrip(".,;") for u in _URL_RE.findall(line)))
        text = line.split("—")[0].split(" - ")[0].strip()
        if text:
            claims.append(Claim(text=text, urls=urls))
    return claims


def page_text(raw_html: str) -> str:
    return " ".join(html.unescape(_TAG_RE.sub(" ", raw_html or "")).split())


def _norm(text: str) -> str:
    return " ".join((text or "").split()).lower()


def quote_in_page(quote: str, text: str) -> bool:
    q = _norm(quote)
    return len(q) >= MIN_QUOTE_CHARS and q in _norm(text)


FETCH_RETRY_STATUSES = (500, 502, 503, 504)
FETCH_RETRY_WAIT = 5


def fetch_page(url: str, sleep=time.sleep) -> str:
    """공식 페이지 본문. 서버가 잠깐 503 등을 주면 한 번 더 시도한다."""
    req = urllib.request.Request(url, headers={"User-Agent": settings.USER_AGENT})
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=settings.HTTP_TIMEOUT) as resp:
                raw = resp.read(settings.VERIFY_MAX_BYTES).decode("utf-8", "replace")
            return page_text(raw)[: settings.VERIFY_MAX_CHARS]
        except urllib.error.HTTPError as exc:
            if exc.code not in FETCH_RETRY_STATUSES or attempt == 1:
                raise
            sleep(FETCH_RETRY_WAIT)
    raise RuntimeError("unreachable")


BLOCKED_STATUSES = (401, 403, 429, 500, 502, 503, 504)


def fetch_blocked(exc: Exception) -> bool:
    """우리 요청이 막히거나 늦은 것(페이지가 없는 404 등은 아님). 이때만 Gemini에 맡긴다."""
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code in BLOCKED_STATUSES
    return isinstance(exc, (TimeoutError, socket.timeout, urllib.error.URLError, ConnectionError))


def site_of(url: str) -> str:
    """도메인 끝 두 마디(openai.com, blog.google). 하위 도메인이 달라도 같은 회사로 본다."""
    host = (urllib.parse.urlsplit(url or "").hostname or "").lower()
    parts = [p for p in host.split(".") if p]
    return ".".join(parts[-2:]) if len(parts) >= 2 else ""


def check_with_gemini(claim: Claim, url: str, ask_web) -> Fact | None:
    """직접 못 읽은 공식 페이지를 Gemini(URL 읽기·검색)가 대신 읽고 확인. 근거가 같은 도메인일 때만 인정."""
    prompt = WEB_PROMPT_PATH.read_text(encoding="utf-8")
    try:
        reply = ask_web(prompt, f"주장: {claim.text}\n공식 페이지: {url}")
    except Exception as exc:
        print(f"[경고] Gemini 확인 실패 {url}: {exc}", file=sys.stderr)
        return None
    quote = " ".join(str(reply.get("quote") or "").split())
    source = str(reply.get("source_url") or "").strip()
    if reply.get("supported") is not True or len(quote) < MIN_QUOTE_CHARS:
        return None
    if not source.startswith(("https://", "http://")) or not site_of(source) or site_of(source) != site_of(url):
        print(f"[경고] Gemini 근거가 공식 도메인이 아님: {source or '(없음)'} ≠ {site_of(url)}", file=sys.stderr)
        return None
    return Fact(claim=claim.text, url=source, quote=quote, korea=str(reply.get("korea") or ""), via=VIA_GEMINI)


def check_claim(claim: Claim, ask, fetch=fetch_page, ask_web=None) -> Fact | None:
    """주장의 링크를 차례로 열어, 인용구가 본문에 그대로 있는 첫 근거를 돌려준다.
    직접 받기가 막힌 링크가 있었고 아무 근거도 못 찾았으면, 그 링크 하나만 Gemini에 맡긴다."""
    prompt = PROMPT_PATH.read_text(encoding="utf-8")
    blocked = None
    for url in claim.urls[: settings.VERIFY_MAX_URLS]:
        try:
            text = fetch(url)
        except Exception as exc:
            print(f"[경고] 확인 실패 {url}: {exc}", file=sys.stderr)
            if blocked is None and fetch_blocked(exc):
                blocked = url
            continue
        try:
            reply = ask(prompt, f"주장: {claim.text}\n\n페이지 본문:\n{text}")
        except Exception as exc:
            print(f"[경고] 확인 실패 {url}: {exc}", file=sys.stderr)
            continue
        quote = str(reply.get("quote") or "")
        if reply.get("supported") is True and quote_in_page(quote, text):
            return Fact(claim=claim.text, url=url, quote=quote, korea=str(reply.get("korea") or ""))
    if blocked and ask_web is not None:
        return check_with_gemini(claim, blocked, ask_web)
    return None


def verify_claims(claims: list[Claim], ask, fetch=fetch_page, ask_web=None) -> list[Fact]:
    facts = [check_claim(c, ask, fetch, ask_web) for c in claims[: settings.VERIFY_MAX_CLAIMS]]
    return [f for f in facts if f is not None]
