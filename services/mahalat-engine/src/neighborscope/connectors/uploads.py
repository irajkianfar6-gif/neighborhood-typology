"""بارگذاری داده کارفرما/میدانی — مرجع کالیبراسیون و منابع مبتنی بر توافق، نه «یک منبع دیگر».

انواع پشتیبانیشده (نام فایل در snapshot یا --upload kind=path):
survey, listings, complaints, census, population, hazards, gtfs, admin_values, field_points,
street_audit, projects, events

تاریخها میلادی (YYYY-MM-DD) یا شمسی (۱۴۰۳/۰۵/۱۲) پذیرفته میشوند؛ ارقام فارسی/عربی نرمال میشوند.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import zipfile
from datetime import date, datetime
from pathlib import Path

from ..core.context import SourceBatch
from .base import utcnow

UPLOAD_KINDS = ("survey", "listings", "complaints", "census", "population", "hazards", "gtfs",
                "admin_values", "field_points", "street_audit", "projects", "events")
_DIG = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٬،", "01234567890123456789,,")


class UploadError(ValueError):
    ...


def jalali_to_gregorian(jy: int, jm: int, jd: int):
    jy += 1595
    days = -355668 + 365 * jy + (jy // 33) * 8 + ((jy % 33) + 3) // 4 + jd
    days += (jm - 1) * 31 if jm < 7 else (jm - 7) * 30 + 186
    gy = 400 * (days // 146097)
    days %= 146097
    if days > 36524:
        days -= 1
        gy += 100 * (days // 36524)
        days %= 36524
        if days >= 365:
            days += 1
    gy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        gy += (days - 1) // 365
        days = (days - 1) % 365
    gd = days + 1
    leap = (gy % 4 == 0 and gy % 100 != 0) or gy % 400 == 0
    ml = [31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    gm = 0
    while gm < 12 and gd > ml[gm]:
        gd -= ml[gm]
        gm += 1
    return gy, gm + 1, gd


def parse_date(v) -> date | None:
    if v is None:
        return None
    s = str(v).translate(_DIG).strip()
    if not s:
        return None
    s = s.replace("T", " ").split(" ")[0].replace("/", "-")
    parts = s.split("-")
    if len(parts) != 3:
        return None
    try:
        y, m, d = (int(p) for p in parts)
    except ValueError:
        return None
    if y < 1700:
        y, m, d = jalali_to_gregorian(y, m, d)
    try:
        return date(y, m, d)
    except ValueError:
        return None


def num(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).translate(_DIG).replace(",", "").strip()
    if s == "" or s.lower() in ("na", "nan", "null", "none", "-"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def read_csv_bytes(b: bytes) -> list[dict]:
    return [{(k or "").strip(): (v.strip() if isinstance(v, str) else v) for k, v in r.items()}
            for r in csv.DictReader(io.StringIO(b.decode("utf-8-sig")))]


def _read(path: Path) -> bytes:
    if not path.exists():
        raise UploadError(f"فایل پیدا نشد: {path}")
    return path.read_bytes()


def _need(rows, cols, kind):
    if not rows:
        raise UploadError(f"{kind}: فایل خالی است")
    miss = [c for c in cols if c not in rows[0]]
    if miss:
        raise UploadError(f"{kind}: ستونهای الزامی موجود نیست: {miss}")


def _ll(r):
    lon, lat = num(r.get("lon")), num(r.get("lat"))
    return (lon, lat) if lon is not None and lat is not None else (None, None)


def _parse(kind: str, path: Path):
    """→ (payload, bytes_for_hash, flags)"""
    if kind == "gtfs":
        return _parse_gtfs(path)
    b = _read(path)
    flags = []
    if kind == "survey":
        rows = read_csv_bytes(b)
        _need(rows, ["respondent_id"], kind)
        out = []
        for r in rows:
            lon, lat = _ll(r)
            rec = {"respondent_id": r["respondent_id"], "lon": lon, "lat": lat,
                   "weight": num(r.get("weight")) or 1.0, "age": num(r.get("age")),
                   "gender": (r.get("gender") or "").strip().lower()}
            for k, v in r.items():
                if k.startswith("q"):
                    rec[k] = num(v)
            out.append(rec)
        if any(o["lon"] is None for o in out):
            flags.append("survey_some_respondents_not_geolocated")
        return {"respondents": out}, b, flags
    if kind == "listings":
        if path.suffix.lower() == ".json":
            docs = json.loads(b.decode("utf-8"))
            rows = []
            for d in (docs if isinstance(docs, list) else [docs]):
                rows.extend(d.get("accepted", d.get("records", [])))
            flags.append("listings_ai_extracted")
        else:
            rows = read_csv_bytes(b)
        out, seen = [], set()
        for r in rows:
            rec = {"listing_id": str(r.get("listing_id") or ""), "rent_monthly_toman": num(r.get("rent_monthly_toman")),
                   "deposit_toman": num(r.get("deposit_toman")), "price_total_toman": num(r.get("price_total_toman")),
                   "area_m2": num(r.get("area_m2")), "listing_date": str(parse_date(r.get("listing_date")) or ""),
                   "lon": _ll(r)[0], "lat": _ll(r)[1], "neighborhood": r.get("neighborhood")}
            key = rec["listing_id"] or (rec["rent_monthly_toman"], rec["deposit_toman"], rec["area_m2"], rec["lon"], rec["lat"])
            if key in seen:
                continue
            seen.add(key)
            out.append(rec)
        if len(out) < len(rows):
            flags.append(f"listings_deduplicated_{len(rows) - len(out)}")
        return {"listings": out}, b, flags + ["asking_prices_not_transactions"]
    if kind == "complaints":
        rows = read_csv_bytes(b)
        _need(rows, ["category", "created_at"], kind)
        out = []
        for r in rows:
            c, d = parse_date(r.get("created_at")), parse_date(r.get("closed_at"))
            lon, lat = _ll(r)
            out.append({"id": r.get("id"), "category": r.get("category", ""), "created": None if c is None else c.isoformat(),
                        "closed": None if d is None else d.isoformat(), "lon": lon, "lat": lat})
        return {"complaints": out}, b, ["voice_bias_reporting_rate"]
    if kind in ("census", "population"):
        rows = read_csv_bytes(b)
        _need(rows, ["population"], kind)
        out = []
        for r in rows:
            lon, lat = _ll(r)
            rec = {k: (num(v) if k not in ("block_id", "hex_id") else v) for k, v in r.items()}
            rec["lon"], rec["lat"] = lon, lat
            out.append(rec)
        return {"blocks": out}, b, []
    if kind == "hazards":
        gj = json.loads(b.decode("utf-8"))
        feats = [f for f in gj.get("features", []) if (f.get("geometry") or {}).get("type") in ("Polygon", "MultiPolygon")]
        if not feats:
            raise UploadError("hazards: هیچ چندضلعی معتبری نیست")
        return {"features": feats}, b, []
    if kind == "admin_values":
        rows = read_csv_bytes(b)
        _need(rows, ["indicator_id", "value", "source"], kind)
        out = {}
        for r in rows:
            out[r["indicator_id"].strip().upper()] = {
                "value": num(r["value"]), "ci_low": num(r.get("ci_low")), "ci_high": num(r.get("ci_high")),
                "n": None if num(r.get("n")) is None else int(num(r.get("n"))), "L": num(r.get("L")), "U": num(r.get("U")),
                "source": r["source"], "date": str(parse_date(r.get("date")) or "")}
        return {"values": out}, b, ["admin_supplied"]
    if kind == "field_points":
        rows = read_csv_bytes(b)
        _need(rows, ["indicator_id", "lon", "lat", "value"], kind)
        return {"points": [{"indicator_id": r["indicator_id"].strip().upper(), "lon": num(r["lon"]), "lat": num(r["lat"]),
                            "value": num(r["value"])} for r in rows]}, b, []
    if kind == "street_audit":
        recs = json.loads(b.decode("utf-8"))
        recs = recs.get("records", recs) if isinstance(recs, dict) else recs
        return {"records": recs}, b, ["vision_model_output_human_audit_required"]
    if kind in ("projects", "events"):
        from ..ai.extraction import EVENT_SCHEMA, PROJECT_EXTRACTION_SCHEMA, validate_records
        docs = json.loads(b.decode("utf-8"))
        docs = docs if isinstance(docs, list) else [docs]
        schema = PROJECT_EXTRACTION_SCHEMA if kind == "projects" else EVENT_SCHEMA
        acc, rej = [], 0
        for d in docs:
            v = validate_records(d.get("accepted", d.get("records", [])), schema, d.get("source_text", ""))
            for r in v["accepted"]:
                acc.append(dict(r, _source_url=(d.get("source") or {}).get("url")))
            rej += len(v["rejected"])
        fl = ["ai_extracted_human_audit_required"] + ([f"revalidation_rejected_{rej}"] if rej else [])
        return {"records": acc, "n_docs": len(docs)}, b, fl
    raise UploadError(f"نوع بارگذاری ناشناخته: {kind}")


def _parse_gtfs(path: Path):
    files = {}
    if path.is_dir():
        for n in ("stops.txt", "trips.txt", "stop_times.txt", "routes.txt"):
            if (path / n).exists():
                files[n] = (path / n).read_bytes()
    else:
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                base = n.split("/")[-1]
                if base in ("stops.txt", "trips.txt", "stop_times.txt", "routes.txt"):
                    files[base] = z.read(n)
    for n in ("stops.txt", "trips.txt", "stop_times.txt"):
        if n not in files:
            raise UploadError(f"gtfs: فایل {n} موجود نیست")
    stops = {r["stop_id"]: (num(r["stop_lon"]), num(r["stop_lat"])) for r in read_csv_bytes(files["stops.txt"])}
    trips = {r["trip_id"]: r.get("route_id") for r in read_csv_bytes(files["trips.txt"])}
    st = {}
    from ..spatial.transit import t2s
    for r in read_csv_bytes(files["stop_times.txt"]):
        t = r.get("departure_time") or r.get("arrival_time")
        if not t:
            continue
        st.setdefault(r["trip_id"], []).append((int(num(r["stop_sequence"])), r["stop_id"], t2s(t)))
    blob = b"".join(files[k] for k in sorted(files))
    return {"stops": stops, "trips": trips, "stop_times": st}, blob, []


def load_upload(kind: str, path: str | Path, retrieved_at: datetime | None = None) -> SourceBatch:
    if kind not in UPLOAD_KINDS:
        raise UploadError(f"نوع بارگذاری ناشناخته: {kind} (مجاز: {', '.join(UPLOAD_KINDS)})")
    path = Path(path)
    payload, blob, flags = _parse(kind, path)
    return SourceBatch(source_id=kind, payload=payload, input_hash=hashlib.sha256(blob).hexdigest(),
                       retrieved_at=retrieved_at or utcnow(), source_version="upload-1",
                       quality_flags=flags)


def load_uploads(spec: dict, retrieved_at: datetime | None = None) -> tuple[dict, dict]:
    """{kind: path} → (batches, status). خطای هر فایل پیام روشن میدهد و بقیه ادامه مییابند."""
    batches, status = {}, {}
    for kind, p in spec.items():
        try:
            batches[kind] = load_upload(kind, p, retrieved_at)
            status[kind] = {"ok": True, "upload": str(p), "input_hash": batches[kind].input_hash[:16],
                            "flags": batches[kind].quality_flags}
        except Exception as e:
            status[kind] = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    return batches, status
