"""ممیزی بینایی تصویر خیابان (P1، P5، مؤلفه سایه P2) با مدل بینایی کاربر.

خروجی مدل فقط JSON طبق STREET_AUDIT_SCHEMA. هر برچسب باید visible_evidence داشته باشد؛ رکورد با
اطمینان پایین یا schema نامعتبر رد میشود. ۵٪ رکوردها برای ممیزی انسانی علامت میخورند.
"""
from __future__ import annotations

import hashlib

from jsonschema import Draft202012Validator

from .adapter import ModelAdapter, parse_json

PROMPT_VERSION = "street-audit-v1.0"
STREET_AUDIT_SCHEMA = {
    "type": "object",
    "properties": {
        "sidewalk_present": {"type": ["integer", "null"], "enum": [0, 1, None]},
        "sidewalk_obstructed": {"type": ["integer", "null"], "enum": [0, 1, None]},
        "litter": {"type": ["integer", "null"], "minimum": 0, "maximum": 3},
        "graffiti": {"type": ["integer", "null"], "enum": [0, 1, None]},
        "vacant_or_derelict": {"type": ["integer", "null"], "enum": [0, 1, None]},
        "building_condition": {"type": ["integer", "null"], "minimum": 1, "maximum": 5},
        "tree_shade": {"type": ["integer", "null"], "minimum": 0, "maximum": 3},
        "lighting_visible": {"type": ["integer", "null"], "enum": [0, 1, None]},
        "visible_evidence": {"type": "string", "minLength": 5},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    },
    "required": ["visible_evidence", "confidence"],
    "additionalProperties": False,
}
SYSTEM = """تو ممیز بصری فضای شهری هستی. فقط آنچه در تصویر واقعاً دیده میشود را برچسب بزن.
اگر چیزی دیده نمیشود یا مطمئن نیستی، null بده. حدس نزن.
litter: ۰ هیچ، ۱ کم، ۲ متوسط، ۳ زیاد. building_condition: ۱ مخروبه تا ۵ نوساز/سالم. tree_shade: ۰ تا ۳.
visible_evidence: توضیح کوتاه آنچه دیدهای. خروجی فقط یک شیء JSON مطابق schema."""


def audit_images(adapter: ModelAdapter, images: list, min_conf: float = 0.6, audit_share: float = 0.05) -> dict:
    v = Draft202012Validator(STREET_AUDIT_SCHEMA)
    recs, rejected = [], []
    for im in images:
        try:
            call = adapter.complete_json(SYSTEM, "schema: " + str(STREET_AUDIT_SCHEMA), PROMPT_VERSION, images=[im["url"]])
            js = parse_json(call.output_text)
            errs = [e.message for e in v.iter_errors(js)]
            if not errs and js["confidence"] < min_conf:
                errs.append("low_confidence")
        except Exception as e:  # noqa: PERF203
            js, errs = None, [f"{type(e).__name__}: {e}"]
        if errs:
            rejected.append({"image_id": im["image_id"], "errors": errs})
            continue
        h = int(hashlib.sha256(im["image_id"].encode()).hexdigest()[:8], 16)
        recs.append(dict(js, image_id=im["image_id"], lon=im["lon"], lat=im["lat"], captured_at=im.get("captured_at"),
                         model=adapter.model, prompt_version=PROMPT_VERSION,
                         human_audit_sample=(h % 1000) < audit_share * 1000))
    return {"records": recs, "rejected": rejected, "prompt_version": PROMPT_VERSION}
