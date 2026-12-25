"""사용법:
  python -m radar collect [--vault vault] [--watchlist sources/watchlist.csv] [--dry-run]
  python -m radar analyze [--vault vault] [--date YYYY-MM-DD] [--id yt-…] [--force]
  python -m radar script  [--date YYYY-MM-DD]   (분석 → 사실 확인 → scripts/날짜.md)
  python -m radar produce [--date YYYY-MM-DD]   (분석+대본, 실패하면 다음 순위로 최대 3개)
  python -m radar weekly  [--vault vault]       (주간 20개 분석 → vault/주간분석/날짜.md)

YOUTUBE_API_KEY가 없으면 YouTube는 건너뛴다. X_BEARER_TOKEN, IG_USER_ID+IG_ACCESS_TOKEN도 있을 때만 쓴다. analyze는 GEMINI_API_KEY가 필요하다.
"""
import argparse
import os
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

from radar import settings
from radar.score import score_items
from radar.select import filter_items, pick
from radar.sources.hn import fetch_hn
from radar.sources.instagram import fetch_instagram
from radar.sources.x import fetch_x, load_cache, save_cache
from radar.sources.youtube import fetch_youtube
from radar import analyze
from radar.classify import filter_on_topic
from radar.cluster import diversify
from radar.run_script import make_script
from radar.weekly import run_weekly
from radar.sources.youtube import fetch_top_comments
from radar.vault import (candidate_ids, existing_selection, note_path, parse_rows, recent_history,
                         render_note, selected_row, with_selection)
from radar.watchlist import load_handles


X_CACHE = Path("sources/x_cache.json")


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


def collect_x(now: datetime, watchlist: Path) -> list:
    token, handles = _env("X_BEARER_TOKEN"), load_handles(watchlist, "x")
    if not token or not handles:
        return []
    items, cache = fetch_x(handles, token, now, load_cache(X_CACHE))
    save_cache(X_CACHE, cache)
    return items


def collect_all(now: datetime, watchlist: Path) -> list:
    items = []
    if _env("YOUTUBE_API_KEY"):
        items += fetch_youtube(load_handles(watchlist, "youtube"), _env("YOUTUBE_API_KEY"), now)
    else:
        print("[안내] YOUTUBE_API_KEY가 없어 YouTube는 건너뜁니다.", file=sys.stderr)
    items += fetch_hn(now)
    items += collect_x(now, watchlist)
    if _env("IG_USER_ID") and _env("IG_ACCESS_TOKEN"):
        items += fetch_instagram(load_handles(watchlist, "instagram"), _env("IG_USER_ID"), _env("IG_ACCESS_TOKEN"))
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
    scored = score_items(filter_items(raw, now, seen_urls), now)
    model = _env("GEMINI_MODEL") or settings.GEMINI_MODEL
    # 같은 화제를 먼저 빼고, 그 목록 위쪽을 Gemini로 거른다 (거르지 않은 글이 10위 안에 올라오지 않게)
    diverse = diversify(scored, settings.MAX_PER_TOPIC, settings.CLUSTER_MIN_SHARED)
    top = filter_on_topic(diverse, _env("GEMINI_API_KEY"), model)[: settings.TOP_N]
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


def _target_row(text: str, item_id: str | None) -> dict | None:
    if not item_id:
        return selected_row(text)
    return next((r for r in parse_rows(text) if r.get("id") == item_id), None)


def analyze_one(vault: Path, day: date, row: dict, key: str, model: str, force: bool = False) -> bool:
    """한 글을 분석해 vault/분석/에 쓴다. 이미 있으면 그대로 둔다."""
    out = analyze.analysis_path(vault, day, row["id"])
    if out.exists() and not force:
        print(f"이미 있음: {out} (다시 하려면 --force)")
        return True
    yt_key = _env("YOUTUBE_API_KEY")
    comments = []
    if yt_key and row.get("플랫폼") == "YouTube":
        comments = fetch_top_comments(row.get("링크", ""), yt_key, settings.ANALYSIS_MAX_COMMENTS)
    try:
        body = analyze.analyze_row(row, key, model, comments)
    except Exception as exc:
        print(f"[오류] 분석 실패: {exc}", file=sys.stderr)
        return False
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(analyze.render_analysis(day, row, model, body), encoding="utf-8")
    print(f"저장: {out}")
    return True


def _day(args) -> date:
    return date.fromisoformat(args.date) if args.date else datetime.now(settings.KST).date()


def run_analyze(args) -> int:
    key = _env("GEMINI_API_KEY")
    if not key:
        print("[오류] GEMINI_API_KEY 환경 변수가 필요합니다.", file=sys.stderr)
        return 1
    day, vault = _day(args), Path(args.vault)
    note = note_path(vault, day)
    if not note.exists():
        print(f"[오류] 수집 노트가 없습니다: {note}", file=sys.stderr)
        return 1
    row = _target_row(note.read_text(encoding="utf-8"), args.id)
    if not row or not row.get("id"):
        print("[오류] 분석할 항목을 찾지 못했습니다.", file=sys.stderr)
        return 1
    model = _env("GEMINI_MODEL") or settings.GEMINI_MODEL
    return 0 if analyze_one(vault, day, row, key, model, args.force) else 1


def run_produce(args, make=make_script, analyze_fn=analyze_one, clock=time.monotonic) -> int:
    """선택된 글부터 순위대로 최대 PRODUCE_MAX_TRIES개: 분석 → 사실 확인·대본. 처음 성공한 글을 선택으로 남긴다."""
    key = _env("GEMINI_API_KEY")
    if not key:
        print("[오류] GEMINI_API_KEY 환경 변수가 필요합니다.", file=sys.stderr)
        return 1
    day, root = _day(args), Path(args.root)
    vault = root / "vault"
    note = note_path(vault, day)
    if not note.exists():
        print(f"[오류] 수집 노트가 없습니다: {note}", file=sys.stderr)
        return 1
    text = note.read_text(encoding="utf-8")
    model = _env("GEMINI_MODEL") or settings.GEMINI_MODEL
    rows = {r.get("id"): r for r in parse_rows(text)}
    tries = 1 if getattr(args, "only_selected", False) else settings.PRODUCE_MAX_TRIES
    started = clock()
    for n, item_id in enumerate(candidate_ids(text, tries)):
        if n and clock() - started > settings.PRODUCE_NEW_CANDIDATE_CUTOFF_S:
            print(f"[중단] {int(clock() - started) // 60}분이 지나 다음 후보는 시작하지 않습니다.", file=sys.stderr)
            break
        print(f"후보 {item_id} 시도")
        if not analyze_fn(vault, day, rows[item_id], key, model):
            continue
        try:
            path = make(day, root, key, model, item_id=item_id)
        except ValueError as exc:
            print(f"[중단] 대본 규칙 위반: {exc}", file=sys.stderr)
            continue
        if path is None:
            continue
        note.write_text(with_selection(note.read_text(encoding="utf-8"), item_id), encoding="utf-8")
        print(f"저장: {path} (선택: {item_id})")
        return 0
    print("[중단] 시도한 후보 모두 대본을 만들지 못했습니다.", file=sys.stderr)
    return 1


def run_script_cmd(args) -> int:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        print("[오류] GEMINI_API_KEY 환경 변수가 필요합니다.", file=sys.stderr)
        return 1
    day = date.fromisoformat(args.date) if args.date else datetime.now(settings.KST).date()
    model = os.environ.get("GEMINI_MODEL", "").strip() or settings.GEMINI_MODEL
    try:
        path = make_script(day, Path(args.root), key, model)
    except ValueError as exc:  # 모델 응답이 규칙을 어김
        print(f"[중단] 대본 규칙 위반: {exc}", file=sys.stderr)
        return 1
    if path is None:
        return 1
    print(f"저장: {path}")
    return 0


def run_weekly_cmd(args) -> int:
    yt, gem = _env("YOUTUBE_API_KEY"), _env("GEMINI_API_KEY")
    if not yt or not gem:
        print("[오류] YOUTUBE_API_KEY와 GEMINI_API_KEY가 모두 필요합니다.", file=sys.stderr)
        return 1
    now = datetime.now(timezone.utc)
    model = _env("GEMINI_MODEL") or settings.GEMINI_MODEL
    path = run_weekly(now.astimezone(settings.KST).date(), Path(args.vault), yt, gem, model, now)
    if path is None:
        return 1
    print(f"저장: {path}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="radar", description="해외 AI 화제 수집 (P1)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect", help="수집 → 선별 → vault/수집/오늘.md")
    c.add_argument("--vault", default="vault")
    c.add_argument("--watchlist", default="sources/watchlist.csv")
    c.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않고 출력만")
    a = sub.add_parser("analyze", help="선택된 글 → Gemini 분석 → vault/분석/")
    a.add_argument("--vault", default="vault")
    a.add_argument("--date", default=None, help="수집 노트 날짜 (기본 오늘 KST)")
    a.add_argument("--id", default=None, help="분석할 항목 id (기본: 선택된 항목)")
    a.add_argument("--force", action="store_true", help="이미 있어도 다시 분석")
    sc = sub.add_parser("script", help="선택된 글 → 사실 확인 → 대본 scripts/날짜.md")
    sc.add_argument("--root", default=".", help="레포 루트 (vault/, out/, scripts/가 있는 곳)")
    sc.add_argument("--date", default=None)
    pr = sub.add_parser("produce", help="분석 → 사실 확인 → 대본, 실패하면 다음 순위로 (최대 3개)")
    pr.add_argument("--root", default=".")
    pr.add_argument("--date", default=None)
    pr.add_argument("--only-selected", action="store_true",
                    help="고른 글 하나만 시도(앱에서 사람이 고른 경우). 다음 순위로 넘어가지 않음")
    wk = sub.add_parser("weekly", help="주간 레퍼런스 20개 분석 → vault/주간분석/")
    wk.add_argument("--vault", default="vault")
    args = ap.parse_args(argv)
    if args.cmd == "produce":
        return run_produce(args)
    if args.cmd == "weekly":
        return run_weekly_cmd(args)
    if args.cmd == "script":
        return run_script_cmd(args)
    if args.cmd == "collect":
        return run_collect(args)
    if args.cmd == "analyze":
        return run_analyze(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
