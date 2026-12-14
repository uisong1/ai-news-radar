import pytest

from radar.item import as_int, make_item_id


def test_make_item_id_adds_prefix():
    assert make_item_id("YouTube", "abc_123-X") == "yt-abc_123-X"
    assert make_item_id("HN", 4123) == "hn-4123"


def test_make_item_id_strips_unsafe_and_limits_length():
    assert make_item_id("YouTube", "a/b c?d") == "yt-abcd"
    assert len(make_item_id("HN", "9" * 100)) == 64


def test_make_item_id_rejects_unknown_platform_and_empty():
    with pytest.raises(ValueError):
        make_item_id("Myspace", "1")
    with pytest.raises(ValueError):
        make_item_id("HN", "///")


@pytest.mark.parametrize("raw,expected", [("12", 12), (5, 5), (None, None), ("x", None), (True, None)])
def test_as_int(raw, expected):
    assert as_int(raw) == expected
