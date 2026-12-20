import shutil
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from dashboard.app import create_app  # noqa: E402

SAMPLE = Path(__file__).resolve().parents[2] / "dashboard" / "sample"
DAY = "2026-12-21"


@pytest.fixture
def root(tmp_path):
    shutil.copytree(SAMPLE, tmp_path, dirs_exist_ok=True)
    return tmp_path


@pytest.fixture
def started():
    return []


@pytest.fixture
def client(root, started):
    def fake_start(root_, date, steps):
        started.append((date, steps))
        return bool(steps)
    return TestClient(create_app(root, start=fake_start))


def test_index_redirects_to_latest(client):
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == f"/d/{DAY}"


def test_empty_root_shows_hint(tmp_path):
    r = TestClient(create_app(tmp_path)).get("/")
    assert r.status_code == 200 and "아직 수집 결과가 없어요" in r.text


def test_day_page_shows_candidates_analysis_and_dry_run(client):
    r = client.get(f"/d/{DAY}")
    assert r.status_code == 200
    assert "회의록을 자동으로 정리" in r.text
    assert "회의록 자동 정리 도구 분석" in r.text
    assert "시험 모드" in r.text


def test_bad_date_is_404(client):
    assert client.get("/d/..%2F..").status_code == 404
    assert client.get("/d/2026-13-01").status_code == 404


def test_select_changes_frontmatter(client, root):
    r = client.post(f"/d/{DAY}/select", data={"item_id": "hn-demo002"}, follow_redirects=False)
    assert r.status_code == 303
    text = (root / "vault" / "수집" / f"{DAY}.md").read_text(encoding="utf-8")
    assert "selected: hn-demo002" in text
    assert client.post(f"/d/{DAY}/select", data={"item_id": "nope"}).status_code == 400


def test_save_captions_and_human_line(client, root):
    client.post(f"/d/{DAY}/captions", data={"cap_X": "새 캡션"})
    caps = (root / "out" / DAY / "captions.md").read_text(encoding="utf-8")
    assert "## X\n\n새 캡션" in caps
    client.post(f"/d/{DAY}/human-line", data={"human_line": "써 보니\n좋다"})
    assert (root / "out" / DAY / "human_line.txt").read_text(encoding="utf-8") == "써 보니 좋다\n"


def test_publish_blocked_until_video_exists(client, root):
    r = client.post(f"/d/{DAY}/publish", data={
        "pub_YouTube": "on", "privacy_YouTube": "private", "consent": "on"}, follow_redirects=False)
    assert "err=" in r.headers["location"]
    assert not (root / "out" / DAY / "publish_log.md").exists()


def test_select_starts_new_script(client, started):
    client.post(f"/d/{DAY}/select", data={"item_id": "hn-demo002"})
    assert started == [(DAY, ["script", "cards", "video"])]


def test_remake_button_starts_cards_and_video(client, root, started):
    (root / "out" / DAY / "video_9x16.mp4").write_bytes(b"x")
    r = client.post(f"/d/{DAY}/make", follow_redirects=False)
    assert "msg=" in r.headers["location"]
    assert started == [(DAY, ["cards", "video"])]


def test_publish_rejects_without_consent_and_logs_dry_run(client, root):
    (root / "out" / DAY / "video_9x16.mp4").write_bytes(b"x")
    log = root / "out" / DAY / "publish_log.md"
    r = client.post(f"/d/{DAY}/publish", data={"pub_YouTube": "on", "privacy_YouTube": "private"},
                    follow_redirects=False)
    assert "err=" in r.headers["location"] and not log.exists()
    client.post(f"/d/{DAY}/publish", data={
        "pub_YouTube": "on", "privacy_YouTube": "private", "consent": "on"})
    assert "시험 게시(업로드 안 함)" in log.read_text(encoding="utf-8")


def test_files_serves_media_only(client):
    assert client.get(f"/files/{DAY}/carousel/01.png").status_code == 200
    assert client.get(f"/files/{DAY}/captions.md").status_code == 404
    assert client.get(f"/files/{DAY}/..%2F..%2Fvault%2F%EC%88%98%EC%A7%91%2F{DAY}.md").status_code == 404


def test_live_publish_calls_publisher_and_shows_failures(root):
    from radar.publish.base import PublishResult
    (root / "out" / DAY / "video_9x16.mp4").write_bytes(b"x")
    calls = []

    def publisher(root_, date, privacy, options):
        calls.append(privacy)
        return [PublishResult("YouTube", True, url="u"), PublishResult("틱톡", False, error="감사 전")]

    info = {"creator_nickname": "오늘의AI", "privacy_level_options": ["SELF_ONLY"]}
    client = TestClient(create_app(root, start=lambda *a: False, publisher=publisher,
                                   tiktok_info=lambda: info))
    assert "실제 게시" in client.get(f"/d/{DAY}").text
    r = client.post(f"/d/{DAY}/publish", data={
        "pub_YouTube": "on", "privacy_YouTube": "private",
        "pub_틱톡": "on", "privacy_틱톡": "SELF_ONLY", "consent": "on"}, follow_redirects=False)
    assert calls == [{"YouTube": "private", "틱톡": "SELF_ONLY"}]
    assert "err=" in r.headers["location"]


def test_live_tiktok_panel_and_rules(root):
    (root / "out" / DAY / "video_9x16.mp4").write_bytes(b"x")
    calls = []
    info = {"creator_nickname": "오늘의AI", "privacy_level_options": ["SELF_ONLY"],
            "duet_disabled": True}
    client = TestClient(create_app(root, start=lambda *a: False,
                                   publisher=lambda *a: calls.append(a) or [],
                                   tiktok_info=lambda: info))
    page = client.get(f"/d/{DAY}").text
    assert "오늘의AI" in page and "나만 보기" in page and "음악 사용 확인" in page
    r = client.post(f"/d/{DAY}/publish", data={
        "pub_틱톡": "on", "privacy_틱톡": "PUBLIC_TO_EVERYONE", "consent": "on"},
        follow_redirects=False)
    assert "err=" in r.headers["location"] and calls == []
    client.post(f"/d/{DAY}/publish", data={
        "pub_틱톡": "on", "privacy_틱톡": "SELF_ONLY", "tt_comment": "on", "tt_duet": "on",
        "consent": "on"})
    options = calls[0][3]["틱톡"]
    assert options["disable_comment"] is False and options["disable_duet"] is True


def test_weekly_report_page(client, root):
    assert "아직 주간 분석이 없어요" in client.get("/weekly").text
    wdir = root / "vault" / "주간분석"
    wdir.mkdir(parents=True, exist_ok=True)
    (wdir / "2026-12-20.md").write_text("---\ndate: 2026-12-20\n---\n# 주간 분석\n앱 기능 후보: 자막 크기\n",
                                        encoding="utf-8")
    page = client.get("/weekly").text
    assert "앱 기능 후보: 자막 크기" in page and "date: 2026" not in page
    assert client.get("/weekly/2026-01-01").status_code == 404
    assert client.get("/weekly/..%2F..%2Fx").status_code == 404


def test_making_page_polls_status_instead_of_full_refresh(client, root):
    out = root / "out" / DAY
    out.mkdir(parents=True, exist_ok=True)
    (out / ".making").write_text("2/3 카드\n", encoding="utf-8")
    page = client.get(f"/d/{DAY}").text
    assert 'http-equiv="refresh"' not in page
    assert f'data-status-url="/d/{DAY}/status"' in page
    assert client.get(f"/d/{DAY}/status").json() == {"making": True, "step": "2/3 카드"}
    (out / ".making").unlink()
    assert client.get(f"/d/{DAY}/status").json()["making"] is False
