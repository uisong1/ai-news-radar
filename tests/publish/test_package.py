import pytest

from radar.publish.base import PublishError
from radar.publish.package import build_posts, parse_captions


def test_parse_captions_sections():
    caps = parse_captions("## YouTube\n\n유튜브 글\n\n## 인스타\n인스타 글\n## 기타\n무시\n")
    assert caps == {"YouTube": "유튜브 글", "인스타": "인스타 글"}


def test_build_posts_uses_script_title_and_id(tmp_path):
    (tmp_path / "out" / "2026-12-18").mkdir(parents=True)
    (tmp_path / "scripts").mkdir()
    (tmp_path / "out" / "2026-12-18" / "captions.md").write_text("## X\n\n엑스 글\n", encoding="utf-8")
    (tmp_path / "scripts" / "2026-12-18.md").write_text(
        '---\nid: hn-1\ntitle: "미스트랄 5"\n---\n', encoding="utf-8")
    posts, item_id = build_posts(tmp_path, "2026-12-18", {"X": "public"})
    assert item_id == "hn-1" and posts["X"].title == "미스트랄 5" and posts["X"].caption == "엑스 글"
    with pytest.raises(PublishError, match="YouTube 캡션"):
        build_posts(tmp_path, "2026-12-18", {"YouTube": "private"})
