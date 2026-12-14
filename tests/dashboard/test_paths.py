import pytest

from dashboard.paths import is_valid_date, is_valid_item_id, safe_join, servable_file


@pytest.mark.parametrize("value,ok", [
    ("2026-12-21", True), ("2026-02-30", False), ("2026-1-1", False),
    ("../etc", False), ("2026-12-21x", False),
])
def test_is_valid_date(value, ok):
    assert is_valid_date(value) is ok


@pytest.mark.parametrize("value,ok", [
    ("yt-abc_123", True), ("../x", False), ("a/b", False), ("", False), ("-a", False),
])
def test_is_valid_item_id(value, ok):
    assert is_valid_item_id(value) is ok


def test_safe_join_blocks_escape(tmp_path):
    assert safe_join(tmp_path, "a", "b.md") == (tmp_path / "a" / "b.md").resolve()
    with pytest.raises(ValueError):
        safe_join(tmp_path, "..", "x")


@pytest.mark.parametrize("rel", ["../secret.png", "/etc/x.png", "captions.md", "", "a\\b.png"])
def test_servable_file_rejects(tmp_path, rel):
    with pytest.raises(ValueError):
        servable_file(tmp_path, rel)


def test_servable_file_allows_media(tmp_path):
    assert servable_file(tmp_path, "carousel/01.png").name == "01.png"
