"""틱톡 게시 화면 규칙 (TikTok Content Sharing Guidelines, Direct Post 감사 조건).

- 계정 이름 표시, 공개 범위는 creator_info가 준 값만·기본값 없음
- 댓글·듀엣·스티치는 사람이 직접 켬(기본 꺼짐), 계정에서 막힌 건 회색으로
- 상업 콘텐츠 공개: 기본 꺼짐, 켜면 "내 브랜드"·"브랜디드 콘텐츠" 중 하나 이상, 브랜디드는 나만 보기 불가
- 동의 문구(음악 사용 확인, 브랜디드면 정책 추가), 영상 길이는 최대 길이 안
"""

from __future__ import annotations

import re

LEVEL_LABELS = {
    "PUBLIC_TO_EVERYONE": "전체 공개",
    "MUTUAL_FOLLOW_FRIENDS": "서로 팔로우하는 친구",
    "FOLLOWER_OF_CREATOR": "팔로워",
    "SELF_ONLY": "나만 보기",
}
INTERACTIONS = (("comment", "댓글 허용", "comment_disabled"),
                ("duet", "듀엣 허용", "duet_disabled"),
                ("stitch", "스티치 허용", "stitch_disabled"))
MUSIC_URL = "https://www.tiktok.com/legal/page/global/music-usage-confirmation/en"
BRANDED_URL = "https://www.tiktok.com/legal/page/global/bc-policy/en"
_LENGTH_RE = re.compile(r"^length:\s*([\d.]+)s", re.MULTILINE)


def video_seconds(video_meta: str) -> float | None:
    m = _LENGTH_RE.search(video_meta or "")
    return float(m.group(1)) if m else None


def view(info: dict, video_meta: str) -> dict:
    """템플릿에 넘길 틱톡 칸 정보."""
    if info.get("error"):
        return {"error": info["error"]}
    levels = [lv for lv in info.get("privacy_level_options") or [] if lv in LEVEL_LABELS]
    max_sec = info.get("max_video_post_duration_sec")
    length = video_seconds(video_meta)
    too_long = bool(max_sec and length and length > float(max_sec))
    return {
        "nickname": info.get("creator_nickname") or info.get("creator_username") or "(이름 없음)",
        "levels": [(lv, LEVEL_LABELS[lv]) for lv in levels],
        "interactions": [(key, label, bool(info.get(flag))) for key, label, flag in INTERACTIONS],
        "too_long": too_long,
        "max_sec": max_sec,
        "music_url": MUSIC_URL,
        "branded_url": BRANDED_URL,
    }


def parse(form: dict, info: dict, video_meta: str) -> tuple[dict, list[str]]:
    """폼 → 틱톡 게시 옵션(radar.publish Post.options)과 오류 목록."""
    errors: list[str] = []
    if info.get("error"):
        return {}, [f"틱톡 계정 정보를 못 받음: {info['error']}"]
    level = str(form.get("privacy_틱톡", ""))
    if level not in (info.get("privacy_level_options") or []):
        errors.append("틱톡 공개 범위를 고르세요.")
    options: dict = {"privacy_level": level}
    for key, _, flag in INTERACTIONS:
        allowed = form.get(f"tt_{key}") == "on" and not info.get(flag)
        options[f"disable_{key}"] = not allowed
    if form.get("tt_disclose") == "on":
        yours, branded = form.get("tt_your_brand") == "on", form.get("tt_branded") == "on"
        if not (yours or branded):
            errors.append("상업 콘텐츠를 켰다면 내 브랜드·브랜디드 콘텐츠 중 무엇인지 고르세요.")
        if branded and level == "SELF_ONLY":
            errors.append("브랜디드 콘텐츠는 나만 보기로 올릴 수 없어요.")
        options["brand_organic_toggle"] = yours
        options["brand_content_toggle"] = branded
    if view(info, video_meta)["too_long"]:
        errors.append(f"영상이 이 계정의 최대 길이({info.get('max_video_post_duration_sec')}초)보다 길어요.")
    return options, errors
