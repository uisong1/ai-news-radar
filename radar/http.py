"""얇은 HTTP GET JSON 도우미 (표준 라이브러리만)."""

import json
import sys
import urllib.parse
import urllib.request

from radar import settings

USER_AGENT = "ai-news-radar/0.1 (+https://github.com/uisong1/ai-news-radar)"


def get_json(base_url: str, params: dict[str, object]) -> object:
    query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
    request = urllib.request.Request(
        f"{base_url}?{query}", headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=settings.HTTP_TIMEOUT_SECONDS) as response:
        return json.loads(response.read().decode("utf-8"))


def warn(message: str) -> None:
    """경고는 stderr로. API 키가 든 URL은 넣지 않는다."""
    print(f"[경고] {message}", file=sys.stderr)
