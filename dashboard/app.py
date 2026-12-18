"""FastAPI 라우트. 상태는 전부 vault/·out/ 파일에 있다. 게시는 시험(dry-run)만.
완성본(대본·카드·영상)은 make.py가 뒤에서 만든다."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import make, vault
from .paths import is_valid_date, is_valid_item_id, safe_join, servable_file

log = logging.getLogger(__name__)
HERE = Path(__file__).parent


def _dates(root: Path) -> list[str]:
    queue_dir = root / "vault" / "수집"
    if not queue_dir.is_dir():
        return []
    names = (p.stem for p in queue_dir.glob("*.md"))
    return sorted((d for d in names if is_valid_date(d)), reverse=True)


def _check_date(date: str) -> str:
    if not is_valid_date(date):
        raise HTTPException(status_code=404, detail="날짜 형식이 아닙니다")
    return date


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def _media(out_dir: Path) -> dict:
    """P5 카드(card_*.png)를 먼저, 없으면 carousel/*.png."""
    slides = sorted(p.name for p in out_dir.glob("card_*.png")) if out_dir.is_dir() else []
    if not slides and (out_dir / "carousel").is_dir():
        slides = [f"carousel/{p.name}" for p in sorted((out_dir / "carousel").glob("*.png"))]
    return {
        "video": (out_dir / "video_9x16.mp4").is_file(),
        "slides": slides,
        "video_meta": _read(out_dir / "video_meta.txt").strip(),
    }


def create_app(root: Path, start=make.start) -> FastAPI:
    """start: 완성본 만들기 시작 함수(테스트에서 바꿔 끼움)."""
    root = root.resolve()
    app = FastAPI(title="오늘의 AI 한 장 대시보드", docs_url=None, redoc_url=None)
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    templates = Jinja2Templates(directory=HERE / "templates")

    def queue_path(date: str) -> Path:
        return safe_join(root, "vault", "수집", f"{date}.md")

    def out_dir(date: str) -> Path:
        return safe_join(root, "out", date)

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request):
        dates = _dates(root)
        if dates:
            return RedirectResponse(f"/d/{dates[0]}", status_code=303)
        return templates.TemplateResponse(request, "empty.html", {"root": str(root)})

    @app.get("/d/{date}", response_class=HTMLResponse)
    def day(request: Request, date: str, msg: str = "", err: str = ""):
        _check_date(date)
        qpath = queue_path(date)
        if not qpath.is_file():
            raise HTTPException(status_code=404, detail="그날 수집 파일이 없습니다")
        queue = vault.parse_queue(_read(qpath), date)
        selected = next((c for c in queue.candidates if c.item_id == queue.selected_id), None)
        analysis = ""
        if selected and is_valid_item_id(selected.item_id):
            analysis = _read(safe_join(root, "vault", "분석", f"{date}-{selected.item_id}.md"))
        odir = out_dir(date)
        script_text = _read(safe_join(root, "scripts", f"{date}.md")) or None
        status = make.read_status(odir)
        context = {
            "make": status,
            "publish_block": make.publish_block_reason(odir, script_text, queue.selected_id),
            "dates": _dates(root),
            "queue": queue,
            "selected": selected,
            "analysis": vault.parse_frontmatter(analysis)[1].strip(),
            "captions": vault.parse_captions(_read(odir / "captions.md")),
            "has_captions": (odir / "captions.md").is_file(),
            "human_line": _read(odir / "human_line.txt").strip(),
            "media": _media(odir),
            "publish_log": _read(odir / "publish_log.md"),
            "platforms": vault.PLATFORMS,
            "privacy_labels": vault.PRIVACY_LABELS,
            "msg": msg[:200],
            "err": err[:500],
        }
        return templates.TemplateResponse(request, "index.html", context)

    @app.post("/d/{date}/select")
    def select(date: str, item_id: str = Form(...)):
        _check_date(date)
        qpath = queue_path(date)
        queue = vault.parse_queue(_read(qpath), date)
        if item_id not in {c.item_id for c in queue.candidates}:
            raise HTTPException(status_code=400, detail="후보에 없는 항목")
        qpath.write_text(vault.set_frontmatter_value(_read(qpath), "selected", item_id),
                         encoding="utf-8")
        log.info("선택 변경 %s → %s", date, item_id)
        started = start(root, date, make.needed_steps(root, date, item_id))
        note = "소재를 바꿨어요. 대본·카드·영상을 새로 만드는 중이에요" if started else "소재를 바꿨어요"
        return RedirectResponse(f"/d/{date}?msg={note}", status_code=303)

    @app.post("/d/{date}/make")
    def remake(date: str):
        _check_date(date)
        queue = vault.parse_queue(_read(queue_path(date)), date)
        steps = make.needed_steps(root, date, queue.selected_id, force=True)
        if not start(root, date, steps):
            return RedirectResponse(f"/d/{date}?err=이미 만드는 중이에요#out", status_code=303)
        return RedirectResponse(f"/d/{date}?msg=완성본을 다시 만드는 중이에요#out", status_code=303)

    @app.post("/d/{date}/captions")
    async def save_captions(request: Request, date: str):
        _check_date(date)
        form = await request.form()
        captions = {p: str(form.get(f"cap_{p}", "")) for p in vault.PLATFORMS}
        odir = out_dir(date)
        odir.mkdir(parents=True, exist_ok=True)
        (odir / "captions.md").write_text(vault.render_captions(captions), encoding="utf-8")
        return RedirectResponse(f"/d/{date}?msg=캡션을 저장했어요", status_code=303)

    @app.post("/d/{date}/human-line")
    def save_human_line(date: str, human_line: str = Form("")):
        _check_date(date)
        odir = out_dir(date)
        odir.mkdir(parents=True, exist_ok=True)
        (odir / "human_line.txt").write_text(vault.clean_human_line(human_line) + "\n",
                                             encoding="utf-8")
        return RedirectResponse(f"/d/{date}?msg=사람 한 줄을 저장했어요", status_code=303)

    @app.post("/d/{date}/publish")
    async def publish(request: Request, date: str):
        _check_date(date)
        form = await request.form()
        platforms = tuple(p for p in vault.PLATFORMS if form.get(f"pub_{p}") == "on")
        req = vault.PublishRequest(
            platforms=platforms,
            privacy={p: str(form.get(f"privacy_{p}", "")) for p in platforms},
            consent=form.get("consent") == "on",
        )
        errors = vault.validate_publish(req)
        queue = vault.parse_queue(_read(queue_path(date)), date)
        script_text = _read(safe_join(root, "scripts", f"{date}.md")) or None
        block = make.publish_block_reason(out_dir(date), script_text, queue.selected_id)
        if block:
            errors.append(block)
        if errors:
            return RedirectResponse(f"/d/{date}?err={' '.join(errors)}#publish", status_code=303)
        odir = out_dir(date)
        odir.mkdir(parents=True, exist_ok=True)
        entry = vault.publish_log_entry(req, queue.selected_id, datetime.now())
        log_path = odir / "publish_log.md"
        log_path.write_text(_read(log_path) + entry + "\n", encoding="utf-8")
        log.info("시험 게시 기록 %s %s", date, platforms)
        return RedirectResponse(
            f"/d/{date}?msg=시험 게시를 기록했어요(실제 업로드는 하지 않음)#publish",
            status_code=303)

    @app.get("/files/{date}/{rel:path}")
    def files(date: str, rel: str):
        _check_date(date)
        try:
            target = servable_file(out_dir(date), rel)
        except ValueError:
            raise HTTPException(status_code=404, detail="없는 파일")
        if not target.is_file():
            raise HTTPException(status_code=404, detail="없는 파일")
        return FileResponse(target)

    return app
