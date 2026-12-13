"""배수·속도·교차 화제·점수 (순수 함수, 플랜 3절)."""

from dataclasses import dataclass
from datetime import datetime

from radar import settings
from radar.item import Item, age_hours


@dataclass(frozen=True)
class Scored:
    item: Item
    multiplier: float | None   # 조회수 ÷ 채널 평소 조회수 (YouTube만)
    velocity: float | None     # 시간당 조회수(YouTube) 또는 시간당 점수(HN)
    cross: bool                # 다른 플랫폼에도 같은 도구가 24시간 안에 나왔나
    score: float


def multiplier(item: Item) -> float | None:
    if item.views is None or not item.author_median_views:
        return None
    return item.views / item.author_median_views


def _main_metric(item: Item) -> int | None:
    return item.views if item.platform == "youtube" else item.likes


def velocity(item: Item, now: datetime) -> float | None:
    metric = _main_metric(item)
    hours = age_hours(item, now)
    if metric is None or hours <= 0:
        return None
    return metric / hours


def percentile_ranks(values: list[float | None]) -> list[float]:
    """0~1 백분위. 가장 큰 값이 1, 가장 작은 값이 0, 같은 값은 같은 백분위. None은 0."""
    present = [v for v in values if v is not None]
    if len(present) <= 1:
        return [1.0 if v is not None else 0.0 for v in values]
    ranks = []
    for value in values:
        if value is None:
            ranks.append(0.0)
            continue
        less = sum(1 for v in present if v < value)
        equal = sum(1 for v in present if v == value)
        ranks.append((less + (equal - 1) / 2) / (len(present) - 1))
    return ranks


def is_cross_topic(item: Item, others: list[Item]) -> bool:
    if not item.keywords:
        return False
    window = settings.CROSS_WINDOW_HOURS * 3600
    mine = set(item.keywords)
    return any(
        other.platform != item.platform
        and mine & set(other.keywords)
        and abs((other.published_at - item.published_at).total_seconds()) <= window
        for other in others
    )


def score_items(items: list[Item], now: datetime) -> list[Scored]:
    """백분위는 플랫폼 안에서 따로 낸다(계정·지표 크기가 달라서). HN 배수는 점수 백분위로 대신."""
    result: dict[int, Scored] = {}
    for platform in sorted({i.platform for i in items}):
        group = [i for i in items if i.platform == platform]
        mults = [multiplier(i) for i in group]
        vels = [velocity(i, now) for i in group]
        base = mults if platform == "youtube" else [float(i.likes) if i.likes is not None else None for i in group]
        base_pct = percentile_ranks(base)
        vel_pct = percentile_ranks(vels)
        for item, mult, vel, b, v in zip(group, mults, vels, base_pct, vel_pct):
            cross = is_cross_topic(item, items)
            total = (
                settings.WEIGHT_MULTIPLIER * b
                + settings.WEIGHT_VELOCITY * v
                + settings.WEIGHT_CROSS * (1.0 if cross else 0.0)
            )
            result[id(item)] = Scored(item, mult, vel, cross, round(total, 4))
    return [result[id(i)] for i in items]
