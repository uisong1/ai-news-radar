"""④'+⑤ 묶음 실행: 선택된 글의 분석 → 사실 확인 → 캡처 → 대본 파일."""
import sys
from datetime import date
from pathlib import Path

from radar import settings
from radar.analyze import analysis_path
from radar.capture import capture
from radar.llm import WEB_TOOLS, ask_json
from radar.script import PROMPT_PATH, build_user_text, parse_script, recent_structures, render_script
from radar.vault import note_path, parse_rows, selected_row
from radar.verify import Claim, fetch_page, parse_claims, verify_claims


def claims_for(row: dict, analysis_md: str) -> list[Claim]:
    """분석의 주장들. 영상이 아닌 글은 원문 링크도 근거 후보로 붙인다."""
    claims = parse_claims(analysis_md)
    link = row.get("링크", "")
    if row.get("플랫폼") != "YouTube" and link:
        claims = [Claim(c.text, c.urls + ((link,) if link not in c.urls else ())) for c in claims]
    return claims


def make_script(day: date, root: Path, key: str, model: str, ask=None, fetch=fetch_page, cap=capture,
                item_id: str | None = None, ask_web=None) -> Path | None:
    if ask is None:
        ask = lambda system, user: ask_json(system, user, key, model)  # noqa: E731
        ask_web = ask_web or (lambda system, user: ask_json(system, user, key, model, tools=WEB_TOOLS))
    vault, out_dir, scripts_dir = root / "vault", root / "out" / day.isoformat(), root / "scripts"
    note = note_path(vault, day)
    text = note.read_text(encoding="utf-8") if note.exists() else ""
    if item_id:
        row = next((r for r in parse_rows(text) if r.get("id") == item_id), None)
    else:
        row = selected_row(text) if text else None
    if not row:
        print(f"[오류] 선택된 항목이 없습니다: {note}", file=sys.stderr)
        return None
    analysis_file = analysis_path(vault, day, row["id"])
    if not analysis_file.exists():
        print(f"[오류] 분석이 아직 없습니다: {analysis_file} (python -m radar analyze 먼저)", file=sys.stderr)
        return None
    analysis_md = analysis_file.read_text(encoding="utf-8")
    facts = verify_claims(claims_for(row, analysis_md), ask, fetch, ask_web)
    if len(facts) < settings.MIN_FACTS_FOR_SCRIPT:
        print(f"[중단] 확인된 사실 {len(facts)}개 < {settings.MIN_FACTS_FOR_SCRIPT}개. 대본을 만들지 않습니다.", file=sys.stderr)
        return None
    human_file = out_dir / "human_line.txt"
    human = human_file.read_text(encoding="utf-8").strip() if human_file.exists() else ""
    shot = cap(facts[0].url, out_dir / "capture.png")
    avoid = recent_structures(scripts_dir, day, settings.AVOID_RECENT_STRUCTURES)
    user = build_user_text(row, analysis_md, facts, human, avoid)
    script = parse_script(ask(PROMPT_PATH.read_text(encoding="utf-8"), user), human)
    shot_rel = f"out/{day.isoformat()}/capture.png" if shot else None
    path = scripts_dir / f"{day.isoformat()}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_script(day, row, script, facts, shot_rel, human), encoding="utf-8")
    return path
