"""④ 분석: 선택된 글을 Gemini로 해부해 vault/분석/YYYY-MM-DD-<id>.md 로 남긴다 (pipeline.plan.md 5절).

YouTube는 URL을 영상 그대로 넘기고, 그 밖의 글은 제목·링크·수치만 넘긴다.
API: Gemini Interactions (POST /v1beta/interactions, 헤더 x-goog-api-key).
"""
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

from radar import settings

INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
PROMPT_PATH = Path(__file__).parent / "prompts" / "analysis.md"


ARTICLE_MAX_CHARS = 8_000  # 글 본문은 앞부분만(분석 입력이 너무 길어지지 않게)


def build_context(row: dict[str, str], comments: list[str], article: str = "") -> str:
    """수집 노트의 한 줄(머리글 → 값)과 상위 댓글(+글이면 원문 본문)로 분석 입력을 만든다."""
    lines = [
        "분석할 콘텐츠",
        f"- 플랫폼: {row.get('플랫폼', '')}",
        f"- 제목: {row.get('제목', '')}",
        f"- 링크: {row.get('링크', '')}",
        f"- 조회/점수: {row.get('조회', '')}, 평소 대비 배수: {row.get('배수', '')}, 속도: {row.get('속도', '')}",
        f"- 뽑힌 이유: {row.get('뽑힌 이유', '')}",
    ]
    if comments:
        lines.append("- 상위 댓글(작성자 정보 없음):")
        lines += [f"  - {c}" for c in comments[: settings.ANALYSIS_MAX_COMMENTS]]
    if row.get("플랫폼") != "YouTube":
        lines.append("- 영상이 없는 글이다. 장면표는 '해당 없음'으로 두고 나머지를 글 기준으로 쓴다.")
    if article:
        lines.append("- 원문 본문(앞부분). '확인할 사실'은 이 본문에 실제로 나오는 내용만, "
                     "'~여부' 같은 질문이 아니라 평서문으로 쓰고 이 링크를 붙인다:")
        lines.append(article[:ARTICLE_MAX_CHARS])
    return "\n".join(lines)


def video_part(url: str) -> dict:
    """YouTube 영상 입력. 낮은 해상도(프레임당 66토큰, 기본의 약 1/3)로 분당 토큰 한도(429)와 시간 초과를 줄인다."""
    part = {"type": "video", "uri": url}
    if settings.VIDEO_RESOLUTION:
        part["resolution"] = settings.VIDEO_RESOLUTION
    return part


def without_resolution(body: dict) -> dict | None:
    """영상 부분에서 resolution을 뺀 새 요청. 뺄 게 없으면 None (서버가 400으로 거절할 때 한 번 더 시도용)."""
    parts = body.get("input") or []
    if not any(isinstance(p, dict) and "resolution" in p for p in parts):
        return None
    return {**body, "input": [{k: v for k, v in p.items() if k != "resolution"} if isinstance(p, dict) else p
                              for p in parts]}


def request_body(prompt: str, context: str, model: str, video_url: str | None) -> dict:
    parts: list[dict] = [{"type": "text", "text": context}]
    if video_url:
        parts.append(video_part(video_url))
    return {"model": model, "system_instruction": prompt, "input": parts}


def extract_text(resp: dict) -> str:
    """응답 모양이 바뀌어도 견디게 몇 군데를 본다. 못 찾으면 ValueError."""
    if not isinstance(resp, dict):
        raise ValueError("응답이 객체가 아님")
    for step in reversed(resp.get("steps") or []):
        texts = [c.get("text") for c in (step or {}).get("content") or [] if isinstance(c, dict)]
        texts = [t for t in texts if isinstance(t, str) and t.strip()]
        if texts:
            return "\n".join(texts)
    for out in reversed(resp.get("outputs") or []):
        if isinstance(out, dict) and isinstance(out.get("text"), str) and out["text"].strip():
            return out["text"]
    raise ValueError("응답에서 글을 찾지 못함")


RETRY_STATUSES = (429, 500, 503)
DAILY_QUOTA_MARK = "PerDay"           # 429 본문의 quotaId에 이게 있으면 하루 한도: 기다려도 안 풀림


class QuotaExhausted(Exception):
    """오늘 쓸 수 있는 Gemini 한도를 다 씀. 다시 시도하지 말고 남은 일을 멈춘다."""


def daily_quota_hit(code: int, body: str) -> bool:
    return code == 429 and DAILY_QUOTA_MARK in body


_QUOTA_RE = re.compile(r'"(quotaId|quotaMetric|quotaValue|quota_id|quota_metric)"\s*:\s*"([^"]+)"')


def quota_hint(body: str) -> str:
    """429 본문에서 어느 한도에 걸렸는지(분당 호출·분당 토큰 등)만 뽑는다."""
    found = [f"{k}={v}" for k, v in _QUOTA_RE.findall(body or "")]
    if found:
        return ", ".join(dict.fromkeys(found))
    snippet = " ".join((body or "").split())[:300]
    return f"한도 정보 없음: {snippet}" if snippet else "한도 정보 없음(본문 없음)"


def _error_body(exc: urllib.error.HTTPError) -> str:
    try:
        return exc.read().decode("utf-8", "replace")[:2000]
    except Exception:
        return ""
BACKOFF_SECONDS = (15, 30, 60, 60)   # 무료 한도는 분당 호출 수라 1분까지 기다린다
MIN_GAP_SECONDS = 5.0                # 연속 호출 사이 최소 간격 (분당 12회 이하)
MAX_RETRY_AFTER = 120
_last_call = [0.0]
MAX_CONSECUTIVE_429 = 8   # 본문에 PerDay가 없어도 429가 이만큼 이어지면 오늘 한도로 보고 멈춤(12-26 맥 재시도: 20분 내내 429)
_consecutive_429 = [0]


def retry_wait(exc: urllib.error.HTTPError, attempt: int) -> float:
    """서버가 Retry-After(초)를 주면 그만큼(최대 2분), 아니면 정해 둔 간격."""
    header = exc.headers.get("Retry-After") if exc.headers else None
    try:
        return min(float(header), MAX_RETRY_AFTER)
    except (TypeError, ValueError):
        return BACKOFF_SECONDS[min(attempt, len(BACKOFF_SECONDS) - 1)]


def call_timeout(body: dict) -> float:
    """영상이 들어간 호출은 오래 걸리니 더 기다린다."""
    has_video = any(isinstance(p, dict) and p.get("type") == "video" for p in body.get("input", []) or [])
    return settings.VIDEO_ANALYSIS_TIMEOUT if has_video else settings.ANALYSIS_TIMEOUT


def call_gemini(body: dict, key: str, retries: int = len(BACKOFF_SECONDS), sleep=time.sleep, clock=time.monotonic) -> dict:
    """일시 오류(429·500·503)는 기다렸다 다시 시도. 호출 사이엔 최소 간격을 둔다."""
    for attempt in range(retries + 1):
        if _consecutive_429[0] >= MAX_CONSECUTIVE_429:
            raise QuotaExhausted(f"Gemini 429가 {_consecutive_429[0]}번 이어짐: 오늘 한도로 보고 멈춤")
        gap = MIN_GAP_SECONDS - (clock() - _last_call[0])
        if gap > 0:
            sleep(gap)
        _last_call[0] = clock()
        req = urllib.request.Request(
            INTERACTIONS_URL, data=json.dumps(body).encode("utf-8"), method="POST",
            headers={"x-goog-api-key": key, "Content-Type": "application/json",
                     "User-Agent": settings.USER_AGENT},
        )
        try:
            with urllib.request.urlopen(req, timeout=call_timeout(body)) as resp:
                result = json.load(resp)
            _consecutive_429[0] = 0
            return result
        except urllib.error.HTTPError as exc:
            _consecutive_429[0] = _consecutive_429[0] + 1 if exc.code == 429 else 0
            body_text = _error_body(exc) if exc.code == 429 else ""
            if exc.code == 429 and daily_quota_hit(exc.code, body_text):
                raise QuotaExhausted("Gemini 하루 한도 초과(429, PerDay): 내일 다시 시도") from exc
            if exc.code == 429:
                print(f"[429] {quota_hint(body_text)}", file=sys.stderr)
            if exc.code == 400 and (plain := without_resolution(body)) is not None:
                print("[경고] 영상 해상도 지정을 거절함(400): 해상도 없이 다시 시도", file=sys.stderr)
                return call_gemini(plain, key, retries, sleep, clock)
            if exc.code not in RETRY_STATUSES or attempt == retries:
                raise
            sleep(retry_wait(exc, attempt))


def render_analysis(day: date, row: dict[str, str], model: str, body_md: str) -> str:
    title = row.get("제목", "").replace('"', "'")
    return "\n".join([
        "---",
        f"date: {day.isoformat()}",
        f"id: {row.get('id', '')}",
        f'title: "{title}"',
        f"source: {row.get('링크', '')}",
        f"model: {model}",
        "---",
        f"# 분석: {row.get('제목', '')}",
        "",
        f"원본: {row.get('링크', '')} · [[수집/{day.isoformat()}]]",
        "",
        body_md.strip(),
        "",
    ])


def analysis_path(vault: Path, day: date, item_id: str) -> Path:
    return vault / "분석" / f"{day.isoformat()}-{item_id}.md"


def article_text(row: dict[str, str], fetch=None) -> str:
    """영상이 아닌 글이면 원문 페이지 본문. 못 읽으면 빈 문자열(분석은 계속)."""
    link = row.get("링크", "")
    if row.get("플랫폼") == "YouTube" or not link.startswith(("http://", "https://")):
        return ""
    if fetch is None:
        from radar.verify import fetch_page as fetch
    try:
        return fetch(link)
    except Exception as exc:
        print(f"[경고] 원문을 못 읽음 {link}: {exc}", file=sys.stderr)
        return ""


def analyze_row(row: dict[str, str], key: str, model: str, comments: list[str], call=None, fetch=None) -> str:
    call = call or call_gemini
    prompt = PROMPT_PATH.read_text(encoding="utf-8")
    video = row.get("링크") if row.get("플랫폼") == "YouTube" else None
    body = request_body(prompt, build_context(row, comments, article_text(row, fetch)), model, video)
    return extract_text(call(body, key))
