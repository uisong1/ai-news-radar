from radar.capture import is_accept_label


def test_accept_labels():
    for text in ["Accept all", "Accept All Cookies", "I agree", "Got it", "모두 허용", "동의", "OK"]:
        assert is_accept_label(text), text


def test_not_accept_labels():
    for text in ["Reject all", "Manage preferences", "Accept and subscribe", "Settings", ""]:
        assert not is_accept_label(text), text
