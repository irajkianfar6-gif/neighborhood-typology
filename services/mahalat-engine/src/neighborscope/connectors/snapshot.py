"""اتصالدهنده آفلاین snapshot (تست بازتولیدپذیری و اجرای بدون اینترنت)، شامل بارگذاریهای کارفرما."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from ..core.context import SourceBatch
from ..spatial.osm import OSMData
from .base import sha256_json
from .uploads import UPLOAD_KINDS, load_upload

JSON_SOURCES = ("openmeteo", "sentinel", "landsat", "ookla", "overpass_jobs")


def load_snapshot(d: str | Path) -> dict:
    d = Path(d)
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    ts = datetime.fromisoformat(meta["retrieved_at"])
    syn = ["synthetic_snapshot"] if meta.get("synthetic") else []
    out = {"meta": meta, "boundary": json.loads((d / "boundary.geojson").read_text(encoding="utf-8")),
           "batches": {}, "status": {}}
    if (d / "overpass.json").exists():
        raw = json.loads((d / "overpass.json").read_text(encoding="utf-8"))
        out["batches"]["overpass"] = SourceBatch("overpass", OSMData.from_overpass(raw), sha256_json(raw), ts,
                                                 "snapshot", list(syn))
    for sid in JSON_SOURCES:
        f = d / f"{sid}.json"
        if f.exists():
            raw = json.loads(f.read_text(encoding="utf-8"))
            out["batches"][sid] = SourceBatch(sid, raw, sha256_json(raw), ts, "snapshot", list(syn))
    up = d / "uploads"
    if up.exists():
        for p in sorted(up.iterdir()):
            kind = p.stem if p.is_file() else p.name
            if kind in UPLOAD_KINDS:
                b = load_upload(kind, p, ts)
                b.quality_flags.extend(syn)
                out["batches"][kind] = b
    return out
