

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


def _blocked_fetch(code=403):
    import urllib.error

    def fetch(url):
        raise urllib.error.HTTPError(url, code, "blocked", {}, None)
    return fetch


def _no_ask(system, user):
    raise AssertionError("직접 대조 모델은 부르지 않아야 함")


def test_gemini_fallback_accepts_same_site_source():
    from radar import verify
    claim = verify.Claim("GPT-Live 1.2 출시", ("https://openai.com/index/",))
    seen = []

    def ask_web(system, user):
        seen.append(user)
        return {"supported": True, "quote": "Today we are releasing GPT-Live 1.2",
                "source_url": "https://openai.com/index/gpt-live-1-2/", "korea": ""}

    fact = verify.check_claim(claim, _no_ask, _blocked_fetch(), ask_web)
    assert fact is not None and fact.via == verify.VIA_GEMINI
    assert fact.url == "https://openai.com/index/gpt-live-1-2/"
    assert "https://openai.com/index/" in seen[0]


def test_gemini_fallback_rejects_other_domain_and_unsupported():
    from radar import verify
    claim = verify.Claim("주장", ("https://openai.com/index/",))
    other = lambda s, u: {"supported": True, "quote": "Today we are releasing it", "source_url": "https://theverge.com/a"}
    lookalike = lambda s, u: {"supported": True, "quote": "Today we are releasing it", "source_url": "https://openai.com.evil.io/a"}
    no = lambda s, u: {"supported": False, "quote": "", "source_url": "https://openai.com/a"}
    short = lambda s, u: {"supported": True, "quote": "yes", "source_url": "https://openai.com/a"}
    for ask_web in (other, lookalike, no, short):
        assert verify.check_claim(claim, _no_ask, _blocked_fetch(), ask_web) is None


def test_gemini_fallback_only_when_blocked_not_404_or_missing():
    from radar import verify
    claim = verify.Claim("주장", ("https://openai.com/index/some-post/",))
    called = []
    ask_web = lambda s, u: called.append(1) or {}
    assert verify.check_claim(claim, _no_ask, _blocked_fetch(404), ask_web) is None
    assert verify.check_claim(claim, _no_ask, _blocked_fetch(403), None) is None
    assert called == []


def test_fetch_blocked_kinds():
    import socket
    import urllib.error
    from radar import verify
    assert verify.fetch_blocked(urllib.error.HTTPError("u", 429, "", {}, None))
    assert verify.fetch_blocked(socket.timeout("The read operation timed out"))
    assert verify.fetch_blocked(urllib.error.URLError("timed out"))
    assert not verify.fetch_blocked(urllib.error.HTTPError("u", 404, "", {}, None))
    assert not verify.fetch_blocked(ValueError("x"))


def test_site_of():
    from radar import verify
    assert verify.site_of("https://blog.google/x") == "blog.google"
    assert verify.site_of("https://www.openai.com/a") == "openai.com"
    assert verify.site_of("not a url") == ""


def test_ask_json_adds_tools_only_when_asked():
    from radar import llm
    bodies = []
    call = lambda body, key: bodies.append(body) or {"outputs": [{"text": '{"a": 1}'}]}
    llm.ask_json("s", "u", "k", "m", call=call)
    llm.ask_json("s", "u", "k", "m", call=call, tools=llm.WEB_TOOLS)
    assert "tools" not in bodies[0]
    assert bodies[1]["tools"] == [{"type": "url_context"}, {"type": "google_search"}]


def test_checked_line_counts_by_method():
    from radar import script, verify
    facts = [verify.Fact("a", "u", "q", ""), verify.Fact("b", "u", "q", ""),
             verify.Fact("c", "u", "q", "", via=verify.VIA_GEMINI)]
    assert script.checked_line(facts) == "직접 대조 2, Gemini 확인 1"


def test_listing_urls_go_to_gemini_without_fetch():
    from radar import verify
    assert verify.is_listing_url("https://openai.com/index/")
    assert verify.is_listing_url("https://openai.com")
    assert verify.is_listing_url("https://platform.openai.com/docs")
    assert not verify.is_listing_url("https://openai.com/index/gpt-live-1-2/")
    fetched = []
    claim = verify.Claim("공개", ("https://openai.com/index/",))
    ask_web = lambda s, u: {"supported": True, "quote": "Today we are releasing GPT-Live",
                            "source_url": "https://openai.com/index/gpt-live/", "fact": "OpenAI가 GPT-Live를 공개했다"}
    fact = verify.check_claim(claim, _no_ask, lambda u: fetched.append(u) or "", ask_web)
    assert fetched == [] and fact.claim == "OpenAI가 GPT-Live를 공개했다"


def test_short_js_page_counts_as_unreadable():
    from radar import verify
    claim = verify.Claim("공개", ("https://openai.com/index/gpt-live-1-2/",))
    ask_web = lambda s, u: {"supported": True, "quote": "Today we are releasing GPT-Live",
                            "source_url": "https://openai.com/index/gpt-live-1-2/"}
    fact = verify.check_claim(claim, _no_ask, lambda u: "Loading…", ask_web)
    assert fact is not None and fact.via == verify.VIA_GEMINI


def test_claim_without_url_needs_official_site():
    from radar import verify
    claims = [verify.Claim("OpenAI가 Voyager를 발표했다", ())]
    good = lambda s, u: {"supported": True, "quote": "Introducing OpenAI Voyager program",
                         "source_url": "https://openai.com/index/voyager/"}
    blog = lambda s, u: {"supported": True, "quote": "Introducing OpenAI Voyager program",
                         "source_url": "https://someblog.com/voyager"}
    assert len(verify.verify_claims(claims, _no_ask, lambda u: "", good)) == 1
    assert verify.verify_claims(claims, _no_ask, lambda u: "", blog) == []
    assert verify.verify_claims(claims, _no_ask, lambda u: "", None) == []


def test_verify_claims_fetches_each_page_once_and_caps_gemini():
    from radar import settings, verify
    urls = ("https://hn.example/item/123456",)
    claims = [verify.Claim(f"주장 {i}", urls) for i in range(8)]
    fetched, web_calls = [], []

    def fetch(u):
        fetched.append(u)
        raise TimeoutError("The read operation timed out")

    def ask_web(s, u):
        web_calls.append(u)
        raise TimeoutError("slow")

    assert verify.verify_claims(claims, _no_ask, fetch, ask_web) == []
    assert len(fetched) == 1
    assert len(web_calls) == 1  # 시간 초과 난 주소는 다시 부르지 않음
    assert settings.VERIFY_MAX_WEB_CALLS >= 1


def test_verify_claims_stops_when_enough():
    from radar import settings, verify
    claims = [verify.Claim(f"주장 {i}", ()) for i in range(8)]
    calls = []
    ask_web = lambda s, u: calls.append(1) or {"supported": True, "quote": "Official statement text here",
                                               "source_url": "https://openai.com/index/x-post/"}
    facts = verify.verify_claims(claims, _no_ask, lambda u: "", ask_web)
    assert len(facts) == min(settings.VERIFY_ENOUGH_FACTS, settings.VERIFY_MAX_WEB_CALLS)


def test_quota_hint_reads_429_body():
    from radar import analyze
    body = '{"error":{"details":[{"violations":[{"quotaMetric":"generate_content_input_token_count","quotaId":"InputTokensPerMinute"}]}]}}'
    assert "quotaId=InputTokensPerMinute" in analyze.quota_hint(body)
    assert analyze.quota_hint("") == "한도 정보 없음(본문 없음)"
    assert "RESOURCE_EXHAUSTED" in analyze.quota_hint("{\"error\": {\"status\": \"RESOURCE_EXHAUSTED\"}}")


def test_claims_on_same_page_are_checked_in_one_call():
    from radar import verify
    page = "Today we launch the tracker. Labs are rated negatively overall. " + "Filler text here. " * 40
    url = "https://www.adriankrebs.ch/hn-lab-sentiment/"
    claims = [verify.Claim("트래커 공개", (url,)), verify.Claim("연구소 평가는 부정적", (url,)),
              verify.Claim("없는 내용", (url,))]
    calls = []

    def ask(system, user):
        calls.append(user)
        return {"results": [{"n": 1, "supported": True, "quote": "Today we launch the tracker"},
                            {"n": 2, "supported": True, "quote": "Labs are rated negatively overall"},
                            {"n": 3, "supported": False, "quote": ""}]}
    facts = verify.verify_claims(claims, ask, lambda u: page, None)
    assert [f.claim for f in facts] == ["트래커 공개", "연구소 평가는 부정적"]
    assert len(calls) == 1
