"""sources/watchlist.csv: platform,handle,name,why  (# 로 시작하는 줄은 무시)."""
import csv
from pathlib import Path


def load_handles(path: Path, platform: str) -> list[str]:
    if not path.exists():
        return []
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    out = []
    for row in csv.DictReader(lines):
        if (row.get("platform") or "").strip().lower() == platform.lower() and (row.get("handle") or "").strip():
            out.append(row["handle"].strip())
    return out
