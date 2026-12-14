from datetime import datetime, timedelta, timezone

from radar.item import Item

NOW = datetime(2026, 12, 21, 22, 0, tzinfo=timezone.utc)


def make(platform="YouTube", raw_id="a1", title="New Claude AI tool", hours=24,
         views=100_000, likes=None, median=20_000.0, url=None, comments=0):
    prefix = {"YouTube": "yt", "HN": "hn"}[platform]
    return Item(
        platform=platform, item_id=f"{prefix}-{raw_id}",
        url=url or f"https://example.com/{raw_id}", author="someone", title=title,
        published_at=NOW - timedelta(hours=hours), views=views, likes=likes,
        comments=comments, author_median_views=median,
    )
