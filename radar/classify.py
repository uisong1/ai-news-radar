"""소재 맞춤 판정: 상위 후보 제목을 Gemini 한 번에 분류해 도구 출시·사용법만 남긴다.

키가 없거나 호출이 실패하면 거르지 않고 그대로 돌려준다 (수집은 멈추지 않는다).
"""
import sys
from pathlib import Path

from radar import settings
from radar.llm import ask_json
from radar.score import Scored

PROMPT_PATH = Path(__file__).parent / "prompts" / "classify.md"
CATEGORIES = ("release", "howto", "drama", "other")


def build_user_text(scored: list[Scored]) -> str:
    return "\n".join(f"{s.item.item_id}\t{s.item.title}" for s in scored)


def parse_categories(reply: dict, ids: set[str]) -> dict[str, str]:
    """모델 응답에서 우리가 넘긴 id의 분류만 꺼낸다. 모르는 값은 other."""
    rows = reply.get("items") if isinstance(reply, dict) else None
    out = {}
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        item_id, cat = row.get("id"), row.get("category")
        if isinstance(item_id, str) and item_id in ids:
            out[item_id] = cat if cat in CATEGORIES else "other"
    return out


def keep_on_topic(scored: list[Scored], categories: dict[str, str]) -> list[Scored]:
    """분류가 release·howto인 것만. 분류가 빠진 글은 남긴다 (모델이 빼먹은 것을 버리지 않게)."""
    return [s for s in scored if categories.get(s.item.item_id, "release") in settings.CLASSIFY_KEEP]


def filter_on_topic(scored: list[Scored], key: str, model: str, ask=None) -> list[Scored]:
    pool = scored[: settings.CLASSIFY_POOL]
    if not key or not pool:
        return scored
    ask = ask or (lambda system, user: ask_json(system, user, key, model))
    try:
        reply = ask(PROMPT_PATH.read_text(encoding="utf-8"), build_user_text(pool))
    except Exception as exc:
        print(f"[경고] 소재 분류 실패, 거르지 않고 진행: {type(exc).__name__}", file=sys.stderr)
        return scored
    categories = parse_categories(reply, {s.item.item_id for s in pool})
    dropped = [s.item.item_id for s in pool if s not in keep_on_topic([s], categories)]
    if dropped:
        print(f"소재 분류로 뺌 {len(dropped)}개: {', '.join(dropped)}")
    # 분류가 됐으면 분류한 글만 돌려준다 (분류 안 된 아래쪽 글이 빈자리를 채우지 않게)
    return keep_on_topic(pool, categories)
