"""Gemini 글 응답에서 JSON 꺼내기 (순수 함수) + 글 전용 호출."""
import json
import re

from radar import analyze

_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.S)


def parse_json_reply(text: str) -> dict:
    """```json 울타리나 앞뒤 잡담이 있어도 첫 JSON 객체를 꺼낸다. 없으면 ValueError."""
    if not isinstance(text, str):
        raise ValueError("응답이 글이 아님")
    m = _FENCE_RE.search(text)
    body = m.group(1) if m else text
    start, end = body.find("{"), body.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("JSON을 찾지 못함")
    data = json.loads(body[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("JSON이 객체가 아님")
    return data


WEB_TOOLS = ({"type": "url_context"}, {"type": "google_search"})


def ask_json(system: str, user: str, key: str, model: str, call=None, tools=()) -> dict:
    call = call or analyze.call_gemini
    body = {"model": model, "system_instruction": system, "input": [{"type": "text", "text": user}]}
    if tools:
        body["tools"] = [dict(t) for t in tools]
    return parse_json_reply(analyze.extract_text(call(body, key)))
