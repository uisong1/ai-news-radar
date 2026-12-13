"""사용법: python -m radar collect [--vault vault] [--watchlist sources/watchlist.csv] [--dry-run]

YOUTUBE_API_KEY 환경 변수가 없으면 YouTube는 건너뛰고 HN만 모은다.
"""
import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from radar import settings
from radar.score import score_items
from radar.select import filter_items, pick
from radar.sources.hn import fetch_hn
from radar.sources.youtube import fetch_youtube
from radar.vault import existing_selection, note_path, recent_history, render_note
from radar.watchlist import load_handles


def collect_all(now: datetime, watchlist: Path) -> list:
    items = []
    key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if key:
        items += fetch_youtube(load_handles(watchlist, "youtube"), key, now)
    else:
        print("[안내] YOUTUBE_API_KEY가 없어 YouTube는 건너뜁니다.", file=sys.stderr)
    items += fetch_hn(now)
    return items


def run_collect(args) -> int:
    now = datetime.now(timezone.utc)
    today = now.astimezone(settings.KST).date()
    vault = Path(args.vault)
    raw = collect_all(now, Path(args.watchlist))
    if not raw:
        print("[오류] 모든 출처에서 0개. 네트워크·API 키를 확인하세요. 노트는 쓰지 않습니다.", file=sys.stderr)
        return 1
    seen_urls, recent_topics = recent_history(vault, today, settings.REPEAT_DAYS)
    top = score_items(filter_items(raw, now, seen_urls), now)[: settings.TOP_N]
    path = note_path(vault, today)
    chosen = pick(top, recent_topics)
    selected = existing_selection(path, {s.item.item_id for s in top}) or (chosen.item.item_id if chosen else None)
    text = render_note(today, len(raw), top, selected)
    print(f"수집 {len(raw)}개 → 통과 {len(top)}개, 선택: {selected or '없음'}")
    if args.dry_run:
        print(text)
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"저장: {path}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="radar", description="해외 AI 화제 수집 (P1)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect", help="수집 → 선별 → vault/수집/오늘.md")
    c.add_argument("--vault", default="vault")
    c.add_argument("--watchlist", default="sources/watchlist.csv")
    c.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않고 출력만")
    args = ap.parse_args(argv)
    if args.cmd == "collect":
        return run_collect(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
