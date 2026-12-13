"""CLI: python -m radar collect [--date YYYY-MM-DD] [--vault vault] [--dry-run]"""

import argparse
import csv
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from radar import select
from radar.queue_md import recent_selected_keywords, render
from radar.score import score_items
from radar.sources.hn import fetch_hn
from radar.sources.youtube import fetch_youtube

KST = timezone(timedelta(hours=9))
ROOT = Path(__file__).resolve().parent.parent


def read_csv_column(path: Path, column: str, platform: str | None = None) -> list[str]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        rows = csv.DictReader(handle)
        return [
            (row.get(column) or "").strip()
            for row in rows
            if (row.get(column) or "").strip()
            and (platform is None or (row.get("platform") or "").strip().lower() == platform)
        ]


def collect(day: date | None, vault: Path, dry_run: bool) -> int:
    now = datetime.now(timezone.utc)
    day = day or now.astimezone(KST).date()
    notes: list[str] = []

    hn_items = fetch_hn(now)
    youtube_key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if youtube_key:
        handles = read_csv_column(ROOT / "sources" / "watchlist.csv", "handle", platform="youtube")
        youtube_items = fetch_youtube(now, youtube_key, handles)
        if not handles:
            notes.append("YouTube 감시 채널이 아직 없어 키워드 검색 결과만 봤어요 (sources/watchlist.csv).")
    else:
        youtube_items = []
        notes.append("YouTube는 YOUTUBE_API_KEY가 없어 건너뛰었어요.")

    items = select.dedupe(hn_items + youtube_items)
    covered = frozenset(read_csv_column(ROOT / "sources" / "covered.csv", "url"))
    passed = [i for i in items if select.passes(i, now, covered)]
    ranked = select.top_n(score_items(passed, now))
    folder = vault / "수집"
    picked = select.pick(ranked, recent_selected_keywords(folder, day))

    text = render(day, ranked, picked, {"hn": len(hn_items), "youtube": len(youtube_items)}, len(passed), notes)
    if dry_run:
        print(text)
        return 0
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"{day.isoformat()}.md"
    out.write_text(text, encoding="utf-8")
    print(f"저장: {out} (수집 {len(items)}, 통과 {len(passed)}, 상위 {len(ranked)})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m radar", description="AI 소식 수집·선별")
    commands = parser.add_subparsers(dest="command", required=True)
    collect_cmd = commands.add_parser("collect", help="YouTube·HN 수집 → vault/수집/날짜.md")
    collect_cmd.add_argument("--date", type=date.fromisoformat, help="노트 날짜 (기본: 오늘 KST)")
    collect_cmd.add_argument("--vault", type=Path, default=ROOT / "vault", help="옵시디언 볼트 폴더")
    collect_cmd.add_argument("--dry-run", action="store_true", help="파일 대신 화면에 출력")
    args = parser.parse_args(argv)
    if args.command == "collect":
        return collect(args.date, args.vault, args.dry_run)
    return 1


if __name__ == "__main__":
    sys.exit(main())
