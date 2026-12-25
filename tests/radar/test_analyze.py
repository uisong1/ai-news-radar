from datetime import date

import pytest

import radar.__main__ as cli
from radar import analyze
from radar.score import score_items
from radar.sources.youtube import parse_comments, video_id_from_url
from radar.vault import note_path, render_note
from tests.radar.helpers import NOW, make

ROW = {"id": "yt-v1", "플랫폼": "YouTube", "제목": 'New "AI" tool', "링크": "https://www.youtube.com/watch?v=v1",
       "조회": "90000", "배수": "4.5", "속도": "3000/h", "뽑힌 이유": "🔥 평소의 4.5배"}


def test_request_body_adds_video_only_for_youtube():
    body = analyze.request_body("P", "C", "m", "https://www.youtube.com/watch?v=v1")
    assert body["model"] == "m" and body["system_instruction"] == "P"
    assert body["input"][1] == {"type": "video", "uri": "https://www.youtube.com/watch?v=v1", "resolution": "low"}
    assert len(analyze.request_body("P", "C", "m", None)["input"]) == 1


def test_build_context_marks_text_only_posts_and_limits_comments():
    ctx = analyze.build_context({**ROW, "플랫폼": "HN"}, [f"c{i}" for i in range(50)])
    assert "영상이 없는 글" in ctx
    assert "c19" in ctx and "c20" not in ctx


def test_extract_text_reads_steps_then_outputs():
    assert analyze.extract_text({"steps": [{"content": [{"type": "text", "text": "A"}]},
                                           {"content": [{"type": "text", "text": "B"}]}]}) == "B"
    assert analyze.extract_text({"outputs": [{"text": "C"}]}) == "C"
    with pytest.raises(ValueError):
        analyze.extract_text({"steps": [{"content": [{"type": "image"}]}]})
    with pytest.raises(ValueError):
        analyze.extract_text([])


def test_render_analysis_has_front_matter_and_backlink():
    text = analyze.render_analysis(date(2026, 12, 22), ROW, "m", "## 첫 3초\n...")
    assert text.startswith("---\ndate: 2026-12-22\nid: yt-v1\ntitle: \"New 'AI' tool\"")
    assert "[[수집/2026-12-22]]" in text and "## 첫 3초" in text


def test_video_id_and_comments_parsing():
    assert video_id_from_url("https://www.youtube.com/watch?v=abc123XYZ") == "abc123XYZ"
    assert video_id_from_url("https://youtube.com/shorts/abcdef1") == "abcdef1"
    assert video_id_from_url("https://news.ycombinator.com/") is None
    data = {"items": [{"snippet": {"topLevelComment": {"snippet": {
        "textDisplay": "great\n video " + "x" * 300, "authorDisplayName": "secret"}}}}, {"bad": 1}]}
    comments = parse_comments(data)
    assert len(comments) == 1 and comments[0].startswith("great video") and len(comments[0]) == 200
    assert "secret" not in comments[0]


def test_analyze_cli_writes_note_for_selected_item(tmp_path, monkeypatch):
    day = date(2026, 12, 22)
    path = note_path(tmp_path, day)
    path.parent.mkdir(parents=True)
    path.write_text(render_note(day, 2, score_items([make(raw_id="a"), make(raw_id="b", views=60_000)], NOW),
                                "yt-b"), encoding="utf-8")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    seen = {}

    def fake_call(body, key):
        seen["body"] = body
        return {"steps": [{"content": [{"type": "text", "text": "## 첫 3초\n좋음"}]}]}

    monkeypatch.setattr(analyze, "call_gemini", fake_call)
    args = ["analyze", "--vault", str(tmp_path), "--date", "2026-12-22"]
    assert cli.main(args) == 0
    out = tmp_path / "분석" / "2026-12-22-yt-b.md"
    assert "좋음" in out.read_text(encoding="utf-8")
    assert seen["body"]["model"] == "gemini-3.8-flash"
    assert cli.main(args) == 0  # 이미 있으면 건너뜀


def test_analyze_cli_needs_key(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert cli.main(["analyze", "--vault", str(tmp_path)]) == 1


def test_call_gemini_retries_on_503(monkeypatch):
    import io
    import urllib.error
    from radar import analyze

    calls = []

    def fake_urlopen(req, timeout):
        calls.append(1)
        if len(calls) < 3:
            raise urllib.error.HTTPError(req.full_url, 503, "busy", {}, None)
        return io.BytesIO(b'{"ok": 1}')

    monkeypatch.setattr(analyze.urllib.request, "urlopen", fake_urlopen)
    assert analyze.call_gemini({}, "k", sleep=lambda s: None) == {"ok": 1}
    assert len(calls) == 3


def test_call_gemini_does_not_retry_on_400(monkeypatch):
    import urllib.error
    import pytest
    from radar import analyze

    def fake_urlopen(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 400, "bad", {}, None)

    monkeypatch.setattr(analyze.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(urllib.error.HTTPError):
        analyze.call_gemini({}, "k", sleep=lambda s: None)


def test_retry_wait_uses_retry_after_then_backoff():
    import urllib.error
    from radar import analyze
    with_header = urllib.error.HTTPError("u", 429, "x", {"Retry-After": "42"}, None)
    huge = urllib.error.HTTPError("u", 429, "x", {"Retry-After": "9999"}, None)
    without = urllib.error.HTTPError("u", 429, "x", {}, None)
    assert analyze.retry_wait(with_header, 0) == 42
    assert analyze.retry_wait(huge, 0) == analyze.MAX_RETRY_AFTER
    assert analyze.retry_wait(without, 0) == 15 and analyze.retry_wait(without, 9) == 60


def test_call_gemini_spaces_out_calls(monkeypatch):
    import io
    from radar import analyze
    waits = []
    monkeypatch.setattr(analyze, "_last_call", [100.0])
    monkeypatch.setattr(analyze.urllib.request, "urlopen", lambda req, timeout: io.BytesIO(b"{}"))
    analyze.call_gemini({}, "k", sleep=waits.append, clock=lambda: 101.0)
    assert waits == [analyze.MIN_GAP_SECONDS - 1.0]


def test_call_gemini_stops_at_once_on_daily_quota(monkeypatch):
    import io
    import urllib.error
    import pytest
    from radar import analyze
    calls = []
    body = b'{"error":{"code":429,"details":[{"violations":[{"quotaId":"GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}]}}'

    def fake_urlopen(req, timeout):
        calls.append(1)
        raise urllib.error.HTTPError(req.full_url, 429, "quota", {}, io.BytesIO(body))

    monkeypatch.setattr(analyze.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(analyze.QuotaExhausted):
        analyze.call_gemini({}, "k", sleep=lambda s: None)
    assert len(calls) == 1


def test_minute_quota_429_still_retries(monkeypatch):
    import io
    import urllib.error
    from radar import analyze
    calls = []
    body = b'{"error":{"details":[{"violations":[{"quotaId":"GenerateRequestsPerMinutePerProjectPerModel-FreeTier"}]}]}}'

    def fake_urlopen(req, timeout):
        calls.append(1)
        if len(calls) < 2:
            raise urllib.error.HTTPError(req.full_url, 429, "quota", {}, io.BytesIO(body))
        return io.BytesIO(b'{"ok": 1}')

    monkeypatch.setattr(analyze.urllib.request, "urlopen", fake_urlopen)
    assert analyze.call_gemini({}, "k", sleep=lambda s: None) == {"ok": 1}


def test_text_post_analysis_reads_the_article_and_youtube_does_not():
    seen = []

    def fake_call(body, key):
        seen.append(body["input"][0]["text"])
        return {"steps": [{"content": [{"type": "text", "text": "ok"}]}]}

    hn = {**ROW, "플랫폼": "HN", "링크": "https://example.com/post"}
    analyze.analyze_row(hn, "k", "m", [], call=fake_call, fetch=lambda url: "We are expanding safeguards.")
    assert "We are expanding safeguards." in seen[0] and "평서문" in seen[0]

    yt = {**ROW, "플랫폼": "YouTube"}
    analyze.analyze_row(yt, "k", "m", [], call=fake_call, fetch=lambda url: 1 / 0)
    assert "원문 본문" not in seen[1]


def test_article_fetch_failure_does_not_stop_analysis():
    row = {**ROW, "플랫폼": "HN", "링크": "https://example.com/post"}
    assert analyze.article_text(row, fetch=lambda url: (_ for _ in ()).throw(OSError("blocked"))) == ""


def test_video_calls_wait_longer():
    from radar import settings
    video = analyze.request_body("P", "C", "m", "https://www.youtube.com/watch?v=v1")
    text = analyze.request_body("P", "C", "m", None)
    assert analyze.call_timeout(video) == settings.VIDEO_ANALYSIS_TIMEOUT > analyze.call_timeout(text)
    assert analyze.call_timeout({}) == settings.ANALYSIS_TIMEOUT


def test_call_gemini_retries_without_resolution_on_400(monkeypatch):
    import io
    import json as _json
    import urllib.error
    sent = []

    def fake_urlopen(req, timeout):
        body = _json.loads(req.data)
        sent.append(body)
        if "resolution" in body["input"][1]:
            raise urllib.error.HTTPError(req.full_url, 400, "bad", {}, io.BytesIO(b"{}"))
        return io.BytesIO(b'{"outputs": [{"text": "ok"}]}')

    monkeypatch.setattr(analyze.urllib.request, "urlopen", fake_urlopen)
    body = analyze.request_body("P", "C", "m", "https://www.youtube.com/watch?v=v1")
    assert analyze.call_gemini(body, "k", sleep=lambda s: None) == {"outputs": [{"text": "ok"}]}
    assert len(sent) == 2 and "resolution" not in sent[1]["input"][1]
    assert analyze.without_resolution({"input": [{"type": "text"}]}) is None


def test_many_429_in_a_row_stops_as_quota(monkeypatch):
    import urllib.error
    monkeypatch.setattr(analyze, "_consecutive_429", [0])

    def fake_urlopen(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 429, "busy", {}, None)
    monkeypatch.setattr(analyze.urllib.request, "urlopen", fake_urlopen)
    body = analyze.request_body("P", "C", "m", None)
    import pytest
    with pytest.raises(analyze.QuotaExhausted):
        for _ in range(5):
            try:
                analyze.call_gemini(body, "k", sleep=lambda s: None)
            except urllib.error.HTTPError:
                pass
    assert analyze._consecutive_429[0] >= analyze.MAX_CONSECUTIVE_429
