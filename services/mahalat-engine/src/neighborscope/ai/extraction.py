"""استخراج ساختاریافته بدون توهم — بخش‌های ۱۵-۴ و ۳۳ سند.

سه اصل غیرقابل‌مذاکره: (۱) خروجی فقط JSON مطابق schema، (۲) هر مقدار غیرتهی باید
evidence_span داشته باشد که عیناً در متن منبع موجود است، (۳) null بهتر از حدس است.
"""
from __future__ import annotations

import re
from dataclasses import asdict

from jsonschema import Draft202012Validator

from .adapter import ModelAdapter, parse_json

PROMPT_VERSION = "extract-v1.0"
SYSTEM_PROMPT = """نقش تو استخراج داده ساختاریافته برای سامانه تحلیل محله است.
حق نداری عددی را حدس بزنی یا از دانش عمومی بسازی.
فقط از محتوای داده‌شده استفاده کن.
اگر مقدار صریح یا قابل‌محاسبه در منبع وجود ندارد، null برگردان.
برای هر رکورد، evidence_span (عین متن منبع) و confidence (۰ تا ۱) بده.
خروجی فقط JSON به شکل {"records": [...]} مطابق schema باشد."""

HOUSING_LISTING_SCHEMA = {
    "type": "object",
    "properties": {
        "listing_date": {"type": ["string", "null"]},
        "neighborhood": {"type": ["string", "null"]},
        "price_total_toman": {"type": ["number", "null"]},
        "rent_monthly_toman": {"type": ["number", "null"]},
        "deposit_toman": {"type": ["number", "null"]},
        "area_m2": {"type": ["number", "null"]},
        "building_age": {"type": ["number", "null"]},
        "evidence_span": {"type": "string"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    },
    "required": ["neighborhood", "evidence_span", "confidence"],
    "additionalProperties": False,
}

PROJECT_EXTRACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "project_title": {"type": ["string", "null"]},
        "location_text": {"type": ["string", "null"]},
        "budget_rial": {"type": ["number", "null"]},
        "status": {"enum": ["approved", "in_progress", "completed", "cancelled", None]},
        "physical_progress_pct": {"type": ["number", "null"], "minimum": 0, "maximum": 100},
        "document_date": {"type": ["string", "null"]},
        "location_confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "evidence_span": {"type": "string"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    },
    "required": ["evidence_span", "confidence", "location_confidence"],
    "additionalProperties": False,
}

EVENT_SCHEMA = {
    "type": "object",
    "properties": {
        "event_title": {"type": ["string", "null"]},
        "event_date": {"type": ["string", "null"]},
        "event_type": {"type": ["string", "null"]},
        "organizer": {"type": ["string", "null"]},
        "location_text": {"type": ["string", "null"]},
        "location_confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "evidence_span": {"type": "string"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    },
    "required": ["evidence_span", "confidence", "location_confidence"],
    "additionalProperties": False,
}

SCHEMAS = {"listings": HOUSING_LISTING_SCHEMA, "projects": PROJECT_EXTRACTION_SCHEMA, "events": EVENT_SCHEMA}

_FA_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def _norm(s: str) -> str:
    s = s.translate(_FA_DIGITS).replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ")
    return re.sub(r"\s+", " ", s).strip()


def validate_records(records: list, schema: dict, source_text: str) -> dict:
    """رد هر رکوردی که schema را نقض کند یا شاهدش در متن منبع نباشد."""
    v = Draft202012Validator(schema)
    src = _norm(source_text)
    accepted, rejected = [], []
    for i, r in enumerate(records):
        errs = [e.message for e in v.iter_errors(r)]
        span = r.get("evidence_span") if isinstance(r, dict) else None
        if not errs and (not span or _norm(span) not in src):
            errs.append("evidence_span_not_found_in_source")
        if not errs:
            nums = [k for k, val in r.items() if isinstance(val, (int, float)) and k not in ("confidence", "location_confidence")]
            span_n = _norm(span)
            for k in nums:
                if not re.search(r"\d", span_n):
                    errs.append(f"numeric_field_{k}_without_numeric_evidence")
        (rejected if errs else accepted).append({"index": i, "record": r, "errors": errs})
    n = len(records)
    return {"accepted": [a["record"] for a in accepted], "rejected": rejected,
            "json_validity": 1.0 if n == 0 else len(accepted) / n}


def extract(adapter: ModelAdapter, source_text: str, schema: dict, source_meta: dict) -> dict:
    user = (f"schema:\n{schema}\n\nمتن منبع ({source_meta.get('url', 'بدون نشانی')}):\n"
            f"<<<\n{source_text}\n>>>")
    call = adapter.complete_json(SYSTEM_PROMPT, user, PROMPT_VERSION)
    try:
        js = parse_json(call.output_text)
        records = js.get("records", []) if isinstance(js, dict) else []
    except Exception as e:
        return {"accepted": [], "rejected": [{"index": -1, "errors": [f"invalid_json: {e}"]}],
                "json_validity": 0.0, "call": asdict(call) | {"output_text": None}}
    out = validate_records(records, schema, source_text)
    out["call"] = {k: v for k, v in asdict(call).items() if k != "output_text"}
    out["source"] = source_meta
    return out



def norm_text(s: str) -> str:
    return _norm(s or "")


def location_matches(record: dict, aliases: list[str], min_conf: float) -> bool:
    """رکورد فقط وقتی به محله نسبت داده میشود که نام محله در متن مکان باشد و اطمینان مکان کافی باشد."""
    if (record.get("location_confidence") or 0) < min_conf:
        return False
    loc = norm_text(record.get("location_text") or "") + " " + norm_text(record.get("evidence_span") or "")
    return any(norm_text(a) and norm_text(a) in loc for a in aliases)


def chunk_text(text: str, max_chars: int = 12000, overlap: int = 400) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    out, i = [], 0
    while i < len(text):
        out.append(text[i:i + max_chars])
        i += max_chars - overlap
    return out


def extract_document(adapter: ModelAdapter, doc: dict, kind: str) -> dict:
    """سند بلند → تکهها → استخراج و اعتبارسنجی هر تکه؛ خروجی قابل بارگذاری با --upload {kind}=file.json"""
    schema = SCHEMAS[kind]
    accepted, rejected, calls = [], [], []
    for k, ch in enumerate(chunk_text(doc["text"])):
        r = extract(adapter, ch, schema, {"url": doc.get("url"), "chunk": k})
        accepted.extend(r["accepted"])
        rejected.extend(r["rejected"])
        calls.append(r.get("call"))
    return {"kind": kind, "source": {"url": doc.get("url"), "retrieved_at": doc.get("retrieved_at"),
                                     "content_hash": doc.get("content_hash")},
            "source_text": doc["text"], "accepted": accepted, "rejected": rejected,
            "prompt_version": PROMPT_VERSION, "calls": calls}
