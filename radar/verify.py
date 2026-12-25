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
BATCH_PROMPT_PATH = Path(__file__).parent / "prompts" / "verify_batch.md"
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


def is_listing_url(url: str) -> bool:
    """회사 첫 화면·목록처럼 개별 글이 아닌 주소(https://openai.com, /index/, /docs). 직접 대조로는 근거가 안 나온다."""
    path = urllib.parse.urlsplit(url or "").path.strip("/")
    return "/" not in path and len(path) <= settings.LISTING_PATH_MAX_CHARS


def official_ok(source: str, url: str | None) -> bool:
    """근거 주소 검사: 주장에 주소가 있으면 같은 도메인, 없으면 공식 사이트 목록 안."""
    if not source.startswith(("https://", "http://")) or not site_of(source):
        return False
    return site_of(source) == site_of(url) if url else site_of(source) in settings.OFFICIAL_SITES


def check_with_gemini(claim: Claim, url: str | None, ask_web) -> Fact | None:
    """직접 못 읽은(또는 주소가 없는) 주장을 Gemini(URL 읽기·검색)가 공식 사이트에서 확인.
    호출 자체가 실패하면 예외를 그대로 올린다(같은 주소로 다시 부르지 않게)."""
    prompt = WEB_PROMPT_PATH.read_text(encoding="utf-8")
    where = f"공식 페이지: {url}" if url else "공식 페이지: (모름. 해당 회사 공식 사이트를 검색)"
    reply = ask_web(prompt, f"주장: {claim.text}\n{where}")
    quote = " ".join(str(reply.get("quote") or "").split())
    source = str(reply.get("source_url") or "").strip()
    if reply.get("supported") is not True or len(quote) < MIN_QUOTE_CHARS:
        print(f"  Gemini도 근거를 못 찾음 ({url or '주소 없음'})", file=sys.stderr)
        return None
    if not official_ok(source, url):
        print(f"[경고] Gemini 근거가 공식 사이트가 아님: {source or '(없음)'}", file=sys.stderr)
        return None
    fact_text = " ".join(str(reply.get("fact") or "").split()) or claim.text
    return Fact(claim=fact_text, url=source, quote=quote, korea=str(reply.get("korea") or ""), via=VIA_GEMINI)


class PageCache:
    """한 번 실행하는 동안 같은 주소를 다시 받지 않는다(실패도 기억). 주장 8개가 같은 페이지를 가리키는 일이 흔함."""

    def __init__(self, fetch):
        self._fetch, self._seen = fetch, {}

    def __call__(self, url: str) -> str:
        if url not in self._seen:
            try:
                self._seen[url] = (self._fetch(url), None)
            except Exception as exc:
                self._seen[url] = (None, exc)
        text, exc = self._seen[url]
        if exc is not None:
            raise exc
        return text


class WebBudget:
    """Gemini 대신 읽기 호출 수 제한. 호출이 실패한(시간 초과 등) 주소는 다시 부르지 않는다."""

    def __init__(self, ask_web, limit: int):
        self.ask_web, self.left, self.dead = ask_web, limit, set()

    def check(self, claim: Claim, url: str | None) -> Fact | None:
        if self.ask_web is None or self.left <= 0 or (url and url in self.dead):
            return None
        self.left -= 1
        try:
            return check_with_gemini(claim, url, self.ask_web)
        except Exception as exc:
            if url:
                self.dead.add(url)
            print(f"[경고] Gemini 확인 실패 {url}: {exc}", file=sys.stderr)
            return None


def batch_replies(claims: list[Claim], ask, fetch) -> dict[tuple[str, str], dict]:
    """같은 페이지를 가리키는 주장이 2개 이상이면 그 페이지를 한 번에 확인(Gemini 호출 수 줄이기, 무료 한도 429 대응).
    돌려주는 것: (주장, 주소) → 그 주장에 대한 답. 실패한 페이지는 빠지고, 그 주장들은 하나씩 확인으로 넘어간다."""
    by_url: dict[str, list[Claim]] = {}
    for c in claims:
        for url in c.urls[: settings.VERIFY_MAX_URLS]:
            if not is_listing_url(url):
                by_url.setdefault(url, []).append(c)
    out: dict[tuple[str, str], dict] = {}
    prompt = BATCH_PROMPT_PATH.read_text(encoding="utf-8")
    for url, group in by_url.items():
        if len(group) < 2:
            continue
        try:
            text = fetch(url)
        except Exception:
            continue  # 하나씩 확인에서 다시 기록·처리
        if len(text) < settings.VERIFY_MIN_PAGE_CHARS:
            continue
        listed = "\n".join(f"{i}. {c.text}" for i, c in enumerate(group, 1))
        try:
            reply = ask(prompt, f"주장:\n{listed}\n\n페이지 본문:\n{text}")
        except Exception as exc:
            print(f"[경고] 확인 모델 호출 실패(묶음) {url}: {exc}", file=sys.stderr)
            continue
        rows = reply.get("results") if isinstance(reply, dict) else None
        for row in rows if isinstance(rows, list) else []:
            n = row.get("n") if isinstance(row, dict) else None
            if isinstance(n, int) and 1 <= n <= len(group):
                out[(group[n - 1].text, url)] = row
    return out


def check_claim(claim: Claim, ask, fetch=fetch_page, ask_web=None, replies=None) -> Fact | None:
    """주장의 링크를 차례로 열어, 인용구가 본문에 그대로 있는 첫 근거를 돌려준다.
    직접 못 읽은 링크(막힘·시간 초과·본문이 거의 빈 JS 페이지)가 있었고 근거를 못 찾았으면, 그 링크 하나만 Gemini에 맡긴다."""
    web = ask_web if isinstance(ask_web, WebBudget) else WebBudget(ask_web, 1)
    prompt = PROMPT_PATH.read_text(encoding="utf-8")
    unreadable = None
    for url in claim.urls[: settings.VERIFY_MAX_URLS]:
        if is_listing_url(url):
            print(f"  개별 글이 아닌 주소(첫 화면·목록): {url}", file=sys.stderr)
            unreadable = unreadable or url
            continue
        try:
            text = fetch(url)
        except Exception as exc:
            print(f"[경고] 페이지 받기 실패 {url}: {exc}", file=sys.stderr)
            if unreadable is None and fetch_blocked(exc):
                unreadable = url
            continue
        if len(text) < settings.VERIFY_MIN_PAGE_CHARS:
            print(f"  본문이 거의 없음({len(text)}자, 화면을 스크립트로 그리는 페이지일 수 있음): {url}", file=sys.stderr)
            unreadable = unreadable or url
            continue
        try:
            reply = (replies or {}).get((claim.text, url)) or ask(prompt, f"주장: {claim.text}\n\n페이지 본문:\n{text}")
        except Exception as exc:
            print(f"[경고] 확인 모델 호출 실패 {url}: {exc}", file=sys.stderr)
            continue
        quote = str(reply.get("quote") or "")
        if reply.get("supported") is True and quote_in_page(quote, text):
            return Fact(claim=claim.text, url=url, quote=quote, korea=str(reply.get("korea") or ""))
        why = "인용구가 본문에 없음" if reply.get("supported") is True else "본문에서 근거를 못 찾음"
        print(f"  {why}: {url}", file=sys.stderr)
    if unreadable:
        return web.check(claim, unreadable)
    return None


def verify_claims(claims: list[Claim], ask, fetch=fetch_page, ask_web=None) -> list[Fact]:
    """주장을 차례로 확인. 충분히 모이면(VERIFY_ENOUGH_FACTS) 멈춘다. 주장마다 결과를 한 줄씩 남긴다."""
    cached = PageCache(fetch)
    web = WebBudget(ask_web, settings.VERIFY_MAX_WEB_CALLS)
    todo = claims[: settings.VERIFY_MAX_CLAIMS]
    replies = batch_replies(todo, ask, cached)
    facts = []
    for i, claim in enumerate(todo, 1):
        fact = check_claim(claim, ask, cached, web, replies) if claim.urls else web.check(claim, None)
        mark = f"확인({fact.via})" if fact else "못 확인"
        print(f"사실 {i}: {mark} — {claim.text[:60]}", file=sys.stderr)
        if fact:
            facts.append(fact)
            if len(facts) >= settings.VERIFY_ENOUGH_FACTS:
                break
    return facts
