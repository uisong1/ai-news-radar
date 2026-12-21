from datetime import datetime

from radar.publish import runner
from radar.publish.base import PublishError


def _posts(make_post):
    return {"YouTube": make_post("private"), "틱톡": make_post("private")}


def test_continues_after_failure_and_logs(tmp_path, make_post):
    def fail(post):
        raise PublishError("토큰 없음")
    results = runner.run(tmp_path, _posts(make_post), "hn-1",
                         {"YouTube": lambda p: "https://yt/1", "틱톡": fail},
                         now=datetime(2026, 12, 21, 20, 0))
    assert [r.ok for r in results] == [True, False]
    text = (tmp_path / "publish_log.md").read_text(encoding="utf-8")
    assert "- YouTube: ✓ private https://yt/1" in text and "- 틱톡: ✗ 토큰 없음" in text


def test_skips_platforms_already_published(tmp_path, make_post):
    (tmp_path / "publish_log.md").write_text("## 이전\n\n- YouTube: ✓ private https://yt/1\n",
                                             encoding="utf-8")
    called = []
    results = runner.run(tmp_path, _posts(make_post), "hn-1",
                         {"YouTube": lambda p: called.append("yt") or "u",
                          "틱톡": lambda p: "https://tt"})
    assert called == [] and [r.platform for r in results] == ["틱톡"]
    assert "YouTube: 이미 게시됨" in (tmp_path / "publish_log.md").read_text(encoding="utf-8")


def test_dry_run_lines_do_not_count_as_published():
    assert runner.already_published("- YouTube: 비공개\n- X: ✓ public u\n") == {"X"}


def test_unexpected_exception_is_recorded(tmp_path, make_post):
    def boom(post):
        raise OSError("연결 끊김")
    results = runner.run(tmp_path, {"YouTube": make_post()}, None, {"YouTube": boom})
    assert not results[0].ok and "연결 끊김" in results[0].error


def test_already_published_counts_only_the_same_topic():
    log = ("## 2026-12-21 03:14 게시\n\n- 소재: hn-rattle\n- YouTube: ✓ private https://y/1\n\n"
           "## 2026-12-21 17:30 게시\n\n- 소재: hn-helium\n- X: ✓ public https://x/1\n\n")
    assert runner.already_published(log, "hn-rattle") == {"YouTube"}
    assert runner.already_published(log, "hn-helium") == {"X"}
    assert runner.already_published(log, "hn-other") == set()
    assert runner.already_published(log) == {"YouTube", "X"}
