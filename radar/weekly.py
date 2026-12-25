"""P9 주간 레퍼런스 분석: (A) 비슷한 채널 영상 10개, (B) 우리 방식을 가르치는 영상 10개.

YouTube 검색(최근 7일, 조회수순) → 20분 이하 상위 → 영상마다 Gemini 다섯 줄 → 묶음 요약
→ vault/주간분석/YYYY-MM-DD.md
"""
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from radar import settings
from radar import analyze
from radar.analyze import QuotaExhausted, call_gemini, extract_text
from radar.item import Item
from radar.net import get_json
from radar.sources import youtube

PROMPTS = Path(__file__).parent / "prompts"


def search_week(query: str, key: str, now: datetime, fetch=get_json) -> list[Item]:
    after = (now - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    data = fetch(f"{youtube.API}/search", {
        "part": "id", "type": "video", "q": query, "order": "viewCount",
        "publishedAfter": after, "maxResults": settings.WEEKLY_SEARCH_RESULTS, "key": key,
    })
    ids = [((r or {}).get("id") or {}).get("videoId") for r in youtube._items_of(data)]
    ids = [i for i in ids if isinstance(i, str) and i]
    raws = youtube._videos(ids, key, fetch) if ids else []
    return [i for i in (youtube.parse_video(r, {}) for r in raws) if i is not None]


def pick_group(items: list[Item], n: int, exclude: set[str]) -> list[Item]:
    """중복·너무 긴 영상(분석 무료 한도)·쇼츠 아닌 것도 허용, 조회수 높은 순 n개."""
    seen, out = set(exclude), []
    for it in sorted(items, key=lambda i: i.views or 0, reverse=True):
        if it.item_id in seen or (it.duration_s or 0) > settings.WEEKLY_MAX_DURATION_S:
            continue
        seen.add(it.item_id)
        out.append(it)
        if len(out) >= n:
            break
    return out


def collect_groups(key: str, now: datetime, fetch=get_json) -> dict[str, list[Item]]:
    groups, used = {}, set()
    for name, queries in settings.WEEKLY_QUERIES.items():
        found = []
        for q in queries:
            try:
                found += search_week(q, key, now, fetch)
            except Exception as exc:
                print(f"[경고] 주간 검색 '{q}' 실패: {exc}", file=sys.stderr)
        groups[name] = pick_group(found, settings.WEEKLY_PER_GROUP, used)
        used |= {i.item_id for i in groups[name]}
    return groups


def analyze_video(item: Item, key: str, model: str, call=call_gemini) -> str:
    body = {"model": model, "system_instruction": (PROMPTS / "weekly_item.md").read_text(encoding="utf-8"),
            "input": [{"type": "text", "text": f"제목: {item.title}"}, analyze.video_part(item.url)]}
    return extract_text(call(body, key)).strip()


def summarize(sections: str, key: str, model: str, call=call_gemini) -> str:
    body = {"model": model, "system_instruction": (PROMPTS / "weekly_summary.md").read_text(encoding="utf-8"),
            "input": [{"type": "text", "text": sections}]}
    return extract_text(call(body, key)).strip()


def render_sections(groups: dict[str, list[Item]], notes: dict[str, str]) -> str:
    out = []
    for name, items in groups.items():
        out.append(f"## {name} 묶음: {settings.WEEKLY_GROUP_TITLES.get(name, '')}")
        for n, it in enumerate(items, 1):
            mins = f"{(it.duration_s or 0) // 60}분" if it.duration_s else "길이 모름"
            out.append(f"### [{name}{n}] {it.title.replace('|', '｜')}")
            out.append(f"{it.url} · 조회 {it.views or 0:,} · {mins} · {it.author}")
            out.append(notes.get(it.item_id, "(분석 실패)"))
            out.append("")
    return "\n".join(out)


def render_report(day: date, summary: str, sections: str, count: int, model: str) -> str:
    front = f"---\ndate: {day.isoformat()}\nvideos: {count}\nmodel: {model}\n---\n"
    return front + f"# {day.isoformat()} 주간 레퍼런스 분석\n\n{summary}\n\n{sections}\n"


def run_weekly(day: date, vault: Path, yt_key: str, gem_key: str, model: str, now: datetime,
               fetch=get_json, call=call_gemini, clock=time.monotonic,
               budget_s: float = settings.WEEKLY_BUDGET_S) -> Path | None:
    """영상마다 분석하고 그때마다 보고서를 저장한다(중간에 끊겨도 앞부분은 남게).
    시간 예산을 넘으면 남은 영상은 건너뛰고 요약으로 넘어간다."""
    groups = collect_groups(yt_key, now, fetch)
    items = [i for g in groups.values() for i in g]
    if not items:
        print("[오류] 주간 분석할 영상을 찾지 못했습니다.", file=sys.stderr)
        return None
    path = vault / "주간분석" / f"{day.isoformat()}.md"
    path.parent.mkdir(parents=True, exist_ok=True)

    def save(summary: str) -> None:
        path.write_text(render_report(day, summary, render_sections(groups, notes), len(items), model),
                        encoding="utf-8")

    started, notes = clock(), {}
    for it in items:
        if clock() - started > budget_s:
            print(f"[경고] 시간 예산 {budget_s / 60:.0f}분을 넘어 남은 영상은 건너뜀", file=sys.stderr)
            break
        try:
            notes[it.item_id] = analyze_video(it, gem_key, model, call)
        except QuotaExhausted as exc:
            print(f"[중단] {exc}. 남은 영상과 요약은 건너뜀", file=sys.stderr)
            save("(요약 못 함: Gemini 하루 한도 초과. 아래는 그때까지 분석한 것)")
            return path
        except Exception as exc:
            print(f"[경고] {it.item_id} 분석 실패: {exc}", file=sys.stderr)
        save("(요약 전: 분석 중)")
    try:
        summary = summarize(render_sections(groups, notes), gem_key, model, call)
    except Exception as exc:
        print(f"[경고] 요약 실패: {exc}", file=sys.stderr)
        summary = "(요약 실패: 아래 영상별 분석을 보세요)"
    save(summary)
    return path
