"""API (FastAPI) — قرارداد بخش ۱۳ سند، نسخه فاز ۰.

اجرا: nscope serve   یا   uvicorn neighborscope.publish.api:app
"""
from __future__ import annotations

import os
import threading
import traceback
from pathlib import Path

from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from ..core.registry import load_registry
from ..pipeline import fetch_live, load_config, load_policy, make_hood, run_analysis, write_outputs
from ..storage import Store
from .card_html import render_card_html
from .gate import filter_card_for_level

ROOT = Path(os.environ.get("NSCOPE_ROOT", "."))
CFG = load_config(ROOT / os.environ.get("CITY_CONFIG", "config/tehran.yaml"))
SPECS = load_registry(ROOT / "registry")
POLICY = load_policy(ROOT / "registry")
OUT = ROOT / os.environ.get("NSCOPE_OUT", "data/outputs")
CACHE = ROOT / os.environ.get("NSCOPE_CACHE", "data/raw")
STORE = Store(OUT / "neighborscope.sqlite")
STORE.save_specs(SPECS)
JOBS: dict[str, dict] = {}

app = FastAPI(title="NeighborScope API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=os.environ.get("NSCOPE_CORS", "*").split(","),
                   allow_methods=["*"], allow_headers=["*"])


class ResolveIn(BaseModel):
    query: str
    city: str | None = "تهران"


class AnalysisIn(BaseModel):
    name_fa: str
    period: str
    boundary_geojson: dict
    boundary_source: str = "user"
    boundary_confidence: float | None = None
    include_sentinel: bool = True
    sources: list[str] | None = None
    uploads: dict[str, str] | None = None        # {kind: upload_id}
    aliases: list[str] | None = None
    sensitivity: bool = True


@app.get("/health")
def health():
    return {"ok": True, "indicators": len(SPECS)}


@app.get("/registry")
def registry():
    return [s.model_dump() for s in SPECS.values()]


@app.post("/locations/resolve")
def resolve(body: ResolveIn):
    from ..connectors.nominatim import NominatimConnector
    try:
        return NominatimConnector(CACHE).resolve(body.query, body.city)
    except Exception as e:
        raise HTTPException(502, f"سرویس مکان‌یابی در دسترس نیست: {e}") from e


def _run(job_id: str, body: AnalysisIn):
    j = JOBS[job_id]
    try:
        from ..connectors.uploads import load_uploads
        hood = make_hood(body.boundary_geojson, body.name_fa, body.boundary_source, body.boundary_confidence,
                         body.aliases)
        j.update(stage="ingest", progress=10)
        srcs = body.sources or [s for s in ("overpass", "overpass_jobs", "openmeteo", "sentinel", "landsat", "ookla")
                                if body.include_sentinel or s != "sentinel"]
        batches, status = fetch_live(hood, CFG, body.period, CACHE, srcs)
        if body.uploads:
            ub, us = load_uploads({k: _upload_path(v) for k, v in body.uploads.items()})
            batches.update(ub)
            status.update(us)
        j.update(stage="compute", progress=60, sources=status)
        res = run_analysis(hood, body.period, CFG, SPECS, batches, status, analyst="api",
                           registry_root=ROOT / "registry", sensitivity=body.sensitivity)
        j.update(stage="publish", progress=90)
        write_outputs(res, OUT, POLICY, STORE)
        j.update(stage="done", progress=100, analysis_id=res["analysis_id"])
    except Exception as e:
        j.update(stage="failed", error=f"{type(e).__name__}: {e}", trace=traceback.format_exc()[-2000:])


UPLOADS = ROOT / os.environ.get("NSCOPE_UPLOADS", "data/uploads")


def _upload_path(upload_id: str) -> Path:
    d = UPLOADS / upload_id
    files = [p for p in d.iterdir()] if d.exists() else []
    if not files:
        raise HTTPException(404, f"بارگذاری پیدا نشد: {upload_id}")
    return files[0]


@app.post("/uploads/{kind}")
async def upload(kind: str, file: UploadFile = File(...)):
    """بارگذاری فایل کارفرما. فایل zip برای gtfs پذیرفته میشود. اعتبارسنجی فوری با پیام روشن."""
    import uuid

    from ..connectors.uploads import UPLOAD_KINDS, load_upload
    if kind not in UPLOAD_KINDS:
        raise HTTPException(400, f"نوع نامعتبر؛ مجاز: {UPLOAD_KINDS}")
    uid = kind + "-" + uuid.uuid4().hex[:10]
    d = UPLOADS / uid
    d.mkdir(parents=True, exist_ok=True)
    name = Path(file.filename or (kind + ".bin")).name
    f = d / name
    f.write_bytes(await file.read())
    try:
        b = load_upload(kind, f)
    except Exception as e:
        raise HTTPException(422, f"فایل نامعتبر: {e}") from e
    return {"upload_id": uid, "kind": kind, "input_hash": b.input_hash[:16], "flags": b.quality_flags}


@app.post("/analyses")
def create_analysis(body: AnalysisIn):
    import uuid
    job_id = "J-" + uuid.uuid4().hex[:12]
    JOBS[job_id] = {"job_id": job_id, "stage": "queued", "progress": 0}
    threading.Thread(target=_run, args=(job_id, body), daemon=True).start()
    return JOBS[job_id]


@app.get("/jobs/{job_id}")
def job_status(job_id: str):
    if job_id not in JOBS:
        raise HTTPException(404, "کار پیدا نشد")
    return {k: v for k, v in JOBS[job_id].items() if k != "trace"}


@app.get("/analyses")
def list_analyses():
    return STORE.list_analyses()


def _card(analysis_id: str, level: int):
    r = STORE.get_card(analysis_id)
    if not r or r["card"] is None:
        raise HTTPException(404, "تحلیل پیدا نشد")
    return filter_card_for_level(r["card"], POLICY, level)


@app.get("/analyses/{analysis_id}/card")
def card(analysis_id: str, level: int = 1):
    return _card(analysis_id, level)


@app.get("/analyses/{analysis_id}/indicators")
def indicators(analysis_id: str, level: int = 1):
    return _card(analysis_id, level)["indicators"]


@app.get("/analyses/{analysis_id}/card.html", response_class=HTMLResponse)
def card_html(analysis_id: str, level: int = 1):
    return render_card_html(_card(analysis_id, level))


@app.get("/analyses/{analysis_id}/hexes")
def hexes(analysis_id: str):
    import json
    f = OUT / analysis_id / "hexes.geojson"
    if not f.exists():
        raise HTTPException(404, "لایه هگز پیدا نشد")
    return json.loads(f.read_text())


@app.get("/analyses/{analysis_id}/provenance")
def provenance(analysis_id: str):
    c = _card(analysis_id, 4)
    return {"analysis_id": analysis_id, "pipeline_version": c["pipeline_version"], "sources": c["sources"],
            "indicators": {r["indicator_id"]: r.get("provenance") for r in c["indicators"]}}



def _section(analysis_id: str, key: str, level: int):
    c = _card(analysis_id, level)
    if key not in c:
        raise HTTPException(403, f"بخش {key} در سطح دسترسی {level} در دسترس نیست")
    return c[key]


@app.get("/analyses/{analysis_id}/chains")
def chains(analysis_id: str, level: int = 2):
    return _section(analysis_id, "domain_chains", level)


@app.get("/analyses/{analysis_id}/diagnosis")
def diagnosis(analysis_id: str, level: int = 2):
    return _section(analysis_id, "diagnoses", level)


@app.get("/analyses/{analysis_id}/prescriptions")
def prescriptions(analysis_id: str, level: int = 3):
    return _section(analysis_id, "decision_cards", level)


@app.get("/analyses/{analysis_id}/equity")
def equity(analysis_id: str, level: int = 3):
    return _section(analysis_id, "equity", level)


@app.get("/analyses/{analysis_id}/sensitivity")
def sensitivity(analysis_id: str, level: int = 2):
    return _section(analysis_id, "boundary_sensitivity", level)


@app.get("/analyses/{analysis_id}/data-gaps")
def gaps(analysis_id: str, level: int = 1):
    return _section(analysis_id, "data_gaps", level)


@app.get("/analyses/{analysis_id}/evidence")
def evidence(analysis_id: str, level: int = 3):
    import json
    if level < 3:
        raise HTTPException(403, "گراف شواهد فقط سطح ۳ و بالاتر")
    f = OUT / analysis_id / "evidence_graph.json"
    if not f.exists():
        raise HTTPException(404, "گراف شواهد پیدا نشد")
    return json.loads(f.read_text(encoding="utf-8"))


class CitywideIn(BaseModel):
    period: str


@app.post("/citywide")
def citywide(body: CitywideIn):
    from ..pipeline import citywide_update
    return citywide_update(STORE, body.period, CFG, POLICY, OUT)


@app.get("/diff")
def diff(a: str, b: str, threshold: float = 15.0):
    from .diff import version_diff
    return version_diff(_card(a, 4), _card(b, 4), threshold)


class DecisionIn(BaseModel):
    analysis_id: str
    diagnosis_id: str | None = None
    decision: str
    evidence_level: int | None = None
    alternatives: list[str] = []
    decided_by: str = "api"
    review_date: str | None = None


@app.post("/decisions")
def log_decision(body: DecisionIn):
    import uuid

    from ..core.models import utcnow
    rec = dict(body.model_dump(), decision_id="DEC-" + uuid.uuid4().hex[:10],
               decided_at=utcnow().isoformat(timespec="seconds"), outcome=None)
    STORE.log_decision(rec)
    return rec


@app.get("/decisions")
def decisions(analysis_id: str | None = None):
    return STORE.decisions(analysis_id)


class ExtractIn(BaseModel):
    kind: str
    url: str | None = None
    text: str | None = None
    provider: str = "openai_compatible"
    model: str
    base_url: str | None = None


@app.post("/extract")
def extract(body: ExtractIn, x_ai_key: str = Header(..., alias="X-AI-Key")):
    """کلید API کاربر فقط در سرآیند همین درخواست؛ ذخیره یا لاگ نمیشود."""
    from ..ai.adapter import ModelAdapter
    from ..ai.extraction import extract_document
    from ..connectors.documents import DocumentConnector
    if body.kind not in ("projects", "events", "listings"):
        raise HTTPException(400, "kind باید projects، events یا listings باشد")
    doc = DocumentConnector(CACHE).fetch_text(body.url) if body.url else {"url": "inline", "text": body.text or ""}
    ad = ModelAdapter(provider=body.provider, model=body.model, api_key=x_ai_key, base_url=body.base_url,
                      budget_guard_tokens=200000)
    try:
        return extract_document(ad, doc, body.kind)
    except Exception as e:
        raise HTTPException(502, f"خطای مدل: {type(e).__name__}") from e
