from radar.video.eleven import pick_voices, safe_name


def test_pick_voices_alternates_gender_and_limits():
    payload = {"voices": [
        {"voice_id": "m1", "name": "M1", "gender": "male"},
        {"voice_id": "m2", "name": "M2", "gender": "male"},
        {"voice_id": "f1", "name": "F1", "gender": "female"},
        {"voice_id": "x", "name": "X"},
        {"name": "no id"},
    ]}
    assert [v for v, _ in pick_voices(payload, 4)] == ["f1", "m1", "m2", "x"]


def test_pick_voices_bad_payload():
    assert pick_voices({}, 3) == [] and pick_voices(None, 3) == []


def test_safe_name():
    assert safe_name("지수 / Jisoo!") == "지수___Jisoo_"
