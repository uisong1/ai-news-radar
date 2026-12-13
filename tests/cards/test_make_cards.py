import pytest

pytest.importorskip("PIL")
from PIL import Image  # noqa: E402

from radar.cards.make_cards import make_cards, previous_variant  # noqa: E402
from tests.cards.test_layout import make_script  # noqa: E402


def _setup(tmp_path, text):
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "2027-01-11.md").write_text(text, encoding="utf-8")


def test_make_cards_writes_1080x1920_and_rotates_variant(tmp_path):
    _setup(tmp_path, make_script())
    prev = tmp_path / "out" / "2027-01-08"
    prev.mkdir(parents=True)
    (prev / "card_variant.txt").write_text("light\n", encoding="utf-8")
    paths = make_cards(tmp_path, "2027-01-11")
    assert len(paths) == 6
    with Image.open(paths[0]) as img:
        assert img.size == (1080, 1920)
    assert previous_variant(tmp_path / "out", "2027-01-12") == "dark"


def test_make_cards_refuses_without_capture_or_note(tmp_path):
    _setup(tmp_path, make_script(card5=""))
    with pytest.raises(ValueError, match="만들지 않음"):
        make_cards(tmp_path, "2027-01-11")
    assert not (tmp_path / "out" / "2027-01-11").exists()


def test_make_cards_blocks_image_outside_root(tmp_path):
    _setup(tmp_path, make_script(card5="![](../../etc/passwd.png)"))
    with pytest.raises(ValueError):
        make_cards(tmp_path, "2027-01-11")
