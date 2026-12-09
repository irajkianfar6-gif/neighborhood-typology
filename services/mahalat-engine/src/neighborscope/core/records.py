"""ابزار مشترک برای شاخصهای مبتنی بر بارگذاری و استخراج (بدون وابستگی شاخصها به هم)."""
from __future__ import annotations

import re
from datetime import date

import numpy as np


def period_end(period: str) -> date:
    y, q = int(period[:4]), int(period[-1])
    return date(y, 3 * q, 31 if q in (1, 4) else 30)


def hood_aliases(hood) -> list[str]:
    base = [hood.name_fa, re.sub(r"\(.*?\)", "", hood.name_fa).strip()]
    return [a for a in base + list(getattr(hood, "aliases", []) or []) if a]


def points_mask(frame, rows: list) -> tuple:
    """رکوردهای مختصاتدار داخل مرز؛ بدون مختصات → شامل با هشدار."""
    with_ll = [i for i, r in enumerate(rows) if r.get("lon") is not None and r.get("lat") is not None]
    keep = np.zeros(len(rows), dtype=bool)
    warn = []
    if with_ll:
        ins = frame.inside([rows[i]["lon"] for i in with_ll], [rows[i]["lat"] for i in with_ll])
        for i, ok in zip(with_ll, ins):
            keep[i] = bool(ok)
    no_ll = [i for i in range(len(rows)) if i not in set(with_ll)]
    if no_ll:
        keep[no_ll] = True
        warn.append("records_without_coordinates_assumed_inside")
    return keep, warn


def audit_hex_values(frame, records: list, fn, cfg: dict):
    """ممیزی تصویر خیابان → میانگین هر هگز (nan بدون تصویر)."""
    mc = cfg["street_audit"]["min_confidence"]
    recs = [r for r in records if (r.get("confidence") or 0) >= mc and r.get("lon") is not None]
    vals = np.full(frame.n_hex, np.nan)
    if not recs:
        return vals, 0, 0.0
    k = frame.hex_index([r["lon"] for r in recs], [r["lat"] for r in recs])
    acc = {}
    for r, kk in zip(recs, k):
        v = fn(r)
        if kk >= 0 and v is not None:
            acc.setdefault(int(kk), []).append(v)
    for kk, vs in acc.items():
        vals[kk] = float(np.mean(vs))
    n_img = sum(len(v) for v in acc.values())
    return vals, n_img, float(np.mean(np.isfinite(vals)))


def listings_per_m2(rows: list, frame, hood, cfg: dict):
    """اجاره معادل ماهانه هر متر مربع برای آگهیهای داخل محله، با حذف پرت IQR."""
    hc = cfg["housing"]
    lo_a, hi_a = hc["area_range_m2"]
    f = hc["deposit_to_rent_monthly"]
    aliases = hood_aliases(hood)
    keep, warn = [], []
    for r in rows:
        if r.get("lon") is not None and r.get("lat") is not None:
            if not bool(frame.inside([r["lon"]], [r["lat"]])[0]):
                continue
        elif not any(a and a in (r.get("neighborhood") or "") for a in aliases):
            continue
        a = r.get("area_m2")
        rent, dep = r.get("rent_monthly_toman"), r.get("deposit_toman")
        if a is None or not (lo_a <= a <= hi_a) or (rent is None and dep is None):
            continue
        keep.append(((rent or 0.0) + f * (dep or 0.0)) / a)
    v = np.asarray(keep, dtype=float)
    if len(v) >= 8:
        q1, q3 = np.percentile(v, [25, 75])
        iqr = q3 - q1
        m = (v >= q1 - 1.5 * iqr) & (v <= q3 + 1.5 * iqr)
        if (~m).sum():
            warn.append(f"iqr_outliers_removed_{int((~m).sum())}")
        v = v[m]
    return v, warn


def complaints_in_hood(rows: list, frame):
    keep, warn = points_mask(frame, rows)
    return [r for r, k in zip(rows, keep) if k], warn


def days_between(a: str | None, b: str | None):
    if not a or not b:
        return None
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def ai_records_for_hood(records: list, hood, cfg: dict) -> list:
    from ..ai.extraction import location_matches
    al = hood_aliases(hood)
    mc = cfg["ai_records"]["min_location_confidence"]
    return [r for r in records if location_matches(r, al, mc)]
