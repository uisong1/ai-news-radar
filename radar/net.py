"""얇은 HTTP 층. 테스트에서는 이 함수를 mock 한다."""
import json
import urllib.parse
import urllib.request

from radar import settings


def get_json(url: str, params: dict | None = None) -> dict:
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": settings.USER_AGENT})
    with urllib.request.urlopen(req, timeout=settings.HTTP_TIMEOUT) as resp:
        data = json.load(resp)
    if not isinstance(data, dict):
        raise ValueError("JSON 응답이 객체가 아님")
    return data
