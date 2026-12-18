from dashboard import tiktok_form as tf

INFO = {"creator_nickname": "닉", "privacy_level_options": ["PUBLIC_TO_EVERYONE", "SELF_ONLY"],
        "stitch_disabled": True, "max_video_post_duration_sec": 60}


def test_view_lists_only_offered_levels_and_greys_disabled():
    v = tf.view(INFO, "length: 48.0s\n")
    assert v["nickname"] == "닉"
    assert [k for k, _ in v["levels"]] == ["PUBLIC_TO_EVERYONE", "SELF_ONLY"]
    assert ("stitch", "스티치 허용", True) in v["interactions"] and not v["too_long"]


def test_interactions_default_off():
    options, errors = tf.parse({"privacy_틱톡": "SELF_ONLY"}, INFO, "")
    assert errors == []
    assert options == {"privacy_level": "SELF_ONLY", "disable_comment": True,
                       "disable_duet": True, "disable_stitch": True}


def test_disclosure_needs_a_choice_and_branded_cannot_be_private():
    _, errors = tf.parse({"privacy_틱톡": "SELF_ONLY", "tt_disclose": "on"}, INFO, "")
    assert any("무엇인지" in e for e in errors)
    _, errors = tf.parse({"privacy_틱톡": "SELF_ONLY", "tt_disclose": "on", "tt_branded": "on"}, INFO, "")
    assert any("나만 보기" in e for e in errors)
    options, errors = tf.parse({"privacy_틱톡": "PUBLIC_TO_EVERYONE", "tt_disclose": "on",
                                "tt_your_brand": "on"}, INFO, "")
    assert errors == [] and options["brand_organic_toggle"] and not options["brand_content_toggle"]


def test_too_long_and_unknown_level_and_error():
    _, errors = tf.parse({"privacy_틱톡": "FOLLOWER_OF_CREATOR"}, INFO, "length: 75.2s")
    assert len(errors) == 2
    _, errors = tf.parse({}, {"error": "로그인 필요"}, "")
    assert "로그인 필요" in errors[0]
