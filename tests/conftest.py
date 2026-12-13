import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from radar.item import Item

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 12, 13, 22, 0, tzinfo=timezone.utc)  # 12/14 07:00 KST


def load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def make_item(**overrides) -> Item:
    fields = dict(
        platform="youtube", item_id="x1", url="https://www.youtube.com/watch?v=x1", author="ch",
        title="Claude demo", published_at=datetime(2026, 12, 13, 0, 0, tzinfo=timezone.utc),
        views=100_000, likes=1_000, comments=10, duration_s=50, author_median_views=20_000,
        keywords=("claude",),
    )
    fields.update(overrides)
    return Item(**fields)


@pytest.fixture
def now():
    return NOW
