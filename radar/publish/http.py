"""얇은 HTTP 층(표준 라이브러리). 테스트에서는 같은 모양의 가짜 함수를 넘긴다."""

from __future__ import annotations

import json as jsonlib
import urllib.error
import urllib.request
from dataclasses import dataclass

TIMEOUT_SEC = 300


@dataclass(frozen=True)
class Response:
    status: int
    headers: dict
    body: bytes

    def json(self) -> dict:
        try:
            data = jsonlib.loads(self.body or b"{}")
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}


def request(method: str, url: str, headers: dict | None = None, data: bytes | None = None,
            json: dict | None = None) -> Response:
    headers = dict(headers or {})
    if json is not None:
        data = jsonlib.dumps(json).encode("utf-8")
        headers.setdefault("Content-Type", "application/json; charset=UTF-8")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:
            return Response(resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read())
    except urllib.error.HTTPError as exc:
        return Response(exc.code, {k.lower(): v for k, v in exc.headers.items()}, exc.read())


def multipart(fields: dict[str, str], file_field: str, file_bytes: bytes,
              boundary: str = "radarBoundary7MA4YWxk") -> tuple[bytes, str]:
    """multipart/form-data 본문과 Content-Type."""
    parts = []
    for name, value in fields.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'
                     .encode("utf-8"))
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; '
                 f'filename="chunk"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode("utf-8"))
    parts.append(file_bytes + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def error_text(resp: Response) -> str:
    """응답에서 사람이 읽을 오류 한 줄(토큰 같은 값은 응답에 없다고 보고 300자로 자름)."""
    data = resp.json()
    err = data.get("error")
    if isinstance(err, dict):
        msg = err.get("message") or err.get("code") or str(err)
    else:
        msg = data.get("detail") or data.get("title") or err or resp.body[:200].decode("utf-8", "replace")
    return f"HTTP {resp.status}: {str(msg)[:300]}"
