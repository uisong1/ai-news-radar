

def test_fetch_page_retries_once_on_503(monkeypatch):
    import io
    import urllib.error
    from radar import verify
    calls = []

    def fake_urlopen(req, timeout):
        calls.append(1)
        if len(calls) == 1:
            raise urllib.error.HTTPError(req.full_url, 503, "busy", {}, None)
        return io.BytesIO(b"<p>Gemini Helium is here</p>")

    monkeypatch.setattr(verify.urllib.request, "urlopen", fake_urlopen)
    assert "Gemini Helium is here" in verify.fetch_page("https://x", sleep=lambda s: None)
    assert len(calls) == 2
