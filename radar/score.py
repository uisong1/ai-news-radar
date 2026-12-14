"""배수·속도·교차 화제·점수. 전부 순수 함수 (pipeline.plan.md 3절)."""
import re
from dataclasses import dataclass
from datetime import datetime
from statistics import median

from radar import settings
from radar.item import Item


@dataclass(frozen=True)
class Scored:
    item: Item
    ratio: float | None      # 평소 대비 배수 (HN은 None)
    velocity: float          # 시간당 반응
    topics: frozenset[str]   # 제목에 나온 도구·회사 이름
    cross: bool              # 다른 플랫폼에서도 같은 화제
    score: float             # 0~1
    reason: str


def _keyword_re(words) -> re.Pattern:
    return re.compile(r"\b(" + "|".join(re.escape(w) for w in words) + r")\b", re.I)


_TOPIC_RE = _keyword_re(settings.TOPIC_KEYWORDS)


def topics_of(title: str) -> frozenset[str]:
    return frozenset(m.lower() for m in _TOPIC_RE.findall(title or ""))


def age_hours(item: Item, now: datetime) -> float:
    return (now - item.published_at).total_seconds() / 3600


def main_metric(item: Item) -> int:
    """조회수가 있으면 조회수, 없으면(HN) 점수."""
    if item.views is not None:
        return item.views
    return item.likes or 0


def median_or_none(values) -> float | None:
    clean = [v for v in values if v is not None]
    return float(median(clean)) if clean else None


def outlier_ratio(item: Item) -> float | None:
    """조회수 기준 배수, 조회수가 없으면 좋아요 기준 배수. 둘 다 없으면(HN) None."""
    if item.views is not None and item.author_median_views:
        return item.views / item.author_median_views
    if item.likes is not None and item.author_median_likes:
        return item.likes / item.author_median_likes
    return None


def velocity(item: Item, now: datetime) -> float:
    return main_metric(item) / max(age_hours(item, now), 1.0)


def percentiles(values: list[float]) -> list[float]:
    """같은 값은 같은 백분위. 1개면 1.0."""
    if not values:
        return []
    ordered = sorted(values)
    n = len(ordered)
    if n == 1:
        return [1.0]
    rank = {}
    for i, v in enumerate(ordered):
        rank[v] = i / (n - 1)  # 같은 값은 마지막 위치로 덮임 → 높은 쪽
    return [rank[v] for v in values]


def cross_flags(items: list[Item]) -> list[bool]:
    """같은 도구 이름이 다른 플랫폼 글에도 나오면 True."""
    platforms_by_topic: dict[str, set[str]] = {}
    for it in items:
        for t in topics_of(it.title):
            platforms_by_topic.setdefault(t, set()).add(it.platform)
    return [
        any(len(platforms_by_topic[t]) > 1 for t in topics_of(it.title))
        for it in items
    ]


def _reason(ratio, cross, item, now) -> str:
    parts = []
    if ratio is not None:
        mark = "🔥 " if ratio >= settings.HOT_RATIO else ""
        parts.append(f"{mark}평소의 {ratio:.1f}배")
    if item.platform == "HN":
        parts.append(f"HN {item.likes}점·댓글 {item.comments or 0}")
    elif item.views is None and item.likes is not None:
        parts.append(f"좋아요 {item.likes}")
    if cross:
        parts.append("다른 플랫폼에서도 화제")
    parts.append(f"게시 {age_hours(item, now):.0f}시간 전")
    return ", ".join(parts)


def _platform_percentiles(items, values) -> list[float]:
    """플랫폼마다 따로 백분위 (조회수와 HN 점수는 비교할 수 없으므로)."""
    out = [0.0] * len(items)
    for platform in {it.platform for it in items}:
        idx = [i for i, it in enumerate(items) if it.platform == platform]
        for i, p in zip(idx, percentiles([values[i] for i in idx])):
            out[i] = p
    return out


def _ratio_percentiles(items, ratios) -> list[float]:
    """플랫폼에 배수가 있는 글이 있으면 배수끼리만 백분위. 배수 없는 글은 이 몫이 0 (속도 점수만).
    플랫폼 전체에 배수가 없으면(HN) 주 지표로 백분위."""
    out = [0.0] * len(items)
    for platform in {it.platform for it in items}:
        idx = [i for i, it in enumerate(items) if it.platform == platform]
        with_ratio = [i for i in idx if ratios[i] is not None]
        use = with_ratio or idx
        values = [ratios[i] if with_ratio else float(main_metric(items[i])) for i in use]
        for i, p in zip(use, percentiles(values)):
            out[i] = p
    return out


def _base_scores(ratio_pct, vel_pct) -> list[float]:
    return [settings.WEIGHT_RATIO * rp + settings.WEIGHT_VELOCITY * vp for rp, vp in zip(ratio_pct, vel_pct)]


def pooled_cross_flags(items: list[Item], base: list[float], pool: int) -> list[bool]:
    """1차 점수 상위 pool개 안에서만 교차 화제를 본다 (큰 이름 하나로 다 묶이지 않게)."""
    order = sorted(range(len(items)), key=lambda i: base[i], reverse=True)[:pool]
    flags = cross_flags([items[i] for i in order])
    out = [False] * len(items)
    for i, f in zip(order, flags):
        out[i] = f
    return out


def score_items(items: list[Item], now: datetime) -> list[Scored]:
    """점수 높은 순으로 돌려준다."""
    ratios = [outlier_ratio(it) for it in items]
    vels = [velocity(it, now) for it in items]
    vel_pct = _platform_percentiles(items, vels)
    ratio_pct = _ratio_percentiles(items, ratios)
    crosses = pooled_cross_flags(items, _base_scores(ratio_pct, vel_pct), settings.CROSS_POOL)
    scored = [
        Scored(
            item=it, ratio=r, velocity=v, topics=topics_of(it.title), cross=c,
            score=round(settings.WEIGHT_RATIO * rp + settings.WEIGHT_VELOCITY * vp
                        + settings.WEIGHT_CROSS * (1.0 if c else 0.0), 4),
            reason=_reason(r, c, it, now),
        )
        for it, r, v, c, rp, vp in zip(items, ratios, vels, crosses, ratio_pct, vel_pct)
    ]
    return sorted(scored, key=lambda s: s.score, reverse=True)
