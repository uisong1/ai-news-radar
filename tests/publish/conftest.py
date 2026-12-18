import pytest

from radar.publish.base import Post
from radar.publish.http import Response


class FakeHTTP:
    """(method, url 일부) → Response 를 차례로 돌려주고 호출을 기록한다."""

    def __init__(self, routes):
        self.routes = list(routes)
        self.calls = []

    def __call__(self, method, url, headers=None, data=None, json=None):
        self.calls.append({"method": method, "url": url, "headers": headers or {},
                           "data": data, "json": json})
        for i, (m, part, resp) in enumerate(self.routes):
            if m == method and part in url:
                if not isinstance(resp, list):
                    return resp
                return resp.pop(0) if len(resp) > 1 else resp[0]
        raise AssertionError(f"예상 못 한 호출 {method} {url}")


def ok(body=b"{}", status=200, headers=None):
    import json as j
    raw = body if isinstance(body, bytes) else j.dumps(body).encode()
    return Response(status, headers or {}, raw)


@pytest.fixture
def video(tmp_path):
    path = tmp_path / "video_9x16.mp4"
    path.write_bytes(b"v" * 1000)
    return path


@pytest.fixture
def make_post(video):
    def make(privacy="private", caption="캡션 https://mistral.ai 본문", title="제목"):
        return Post(video, title, caption, privacy)
    return make
