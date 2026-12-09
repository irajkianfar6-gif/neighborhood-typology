"""خط لوله نسخه ۰.۲:
resolve → ingest (API + بارگذاری) → frame → compute (۴۰ شاخص) → calibrate → aux → chains → K/Q
→ equity → diagnose → prescribe → decision cards → evidence graph → data gaps → boundary sensitivity
→ card → publish (گیت) ؛ و در سطح شهر: peers → T → R → rankings → freeze-bounds.
"""
from __future__ import annotations

import copy
import dataclasses
import hashlib
import json
import logging
import math
import traceback
from datetime import datetime
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import numpy as np
import yaml

from .aggregate.aux import compute_aux
from .aggregate.capitals import aggregate_capitals, data_health
from .aggregate.chains import build_chains, kq_summary
from .aggregate.equity import equity_report
from .aggregate.gaps import data_gaps
from .calibration.calibrate import calibrate_observations
from .core.context import Bounds, Hood, RunContext, computed_obs, null_obs
from .core.models import utcnow
from .diagnose.engine import decision_cards, diagnose
from .evidence_graph.graph import build_evidence_graph, detect_conflicts
from .publish.card_builder import build_card
from .publish.card_html import render_card_html
from .publish.gate import filter_card_for_level
from .spatial.frame import build_frame
from .spatial.geo import bbox_lonlat, buffer_geojson, centroid_lonlat, geojson_polygons, hex_area
from .survey.compute import survey_indicator

log = logging.getLogger("neighborscope")
UPLOAD_SOURCES = {"survey", "listings", "complaints", "census", "population", "hazards", "gtfs", "admin_values",
                  "field_points", "street_audit", "projects", "events"}


def load_config(path: str | Path) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def load_policy(registry_root: str | Path = "registry") -> dict:
    p = Path(registry_root) / "publication_policy.yaml"
    return yaml.safe_load(p.read_text(encoding="utf-8"))["publication_policy_v0_4"]


def load_extras(registry_root: str | Path = "registry") -> dict:
    r = Path(registry_root)
    out = {}
    for k in ("survey", "chains", "convergence", "interventions"):
        f = r / f"{k}.yaml"
        out[k] = yaml.safe_load(f.read_text(encoding="utf-8")) if f.exists() else {}
    return out


def deep_merge(a: dict, b: dict) -> dict:
    out = copy.deepcopy(a)
    for k, v in (b or {}).items():
        out[k] = deep_merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def make_hood(boundary_geojson: dict, name_fa: str, boundary_source: str = "user",
              boundary_confidence: float | None = None, aliases: list | None = None) -> Hood:
    geojson_polygons(boundary_geojson)
    h = hashlib.sha256(json.dumps(boundary_geojson, sort_keys=True).encode()).hexdigest()
    return Hood(location_id=uuid5(NAMESPACE_URL, "neighborscope:boundary:" + h), name_fa=name_fa,
                boundary_geojson=boundary_geojson, boundary_source=boundary_source,
                boundary_confidence=boundary_confidence, aliases=list(aliases or []))


def sentinel_year(period: str) -> int:
    y, q = int(period[:4]), int(period[-1])
    return y if q >= 4 else y - 1


def load_impls() -> dict:
    import importlib
    import pkgutil

    from . import indicators as pkg
    out = {}
    for m in pkgutil.iter_modules(pkg.__path__):
        mod = importlib.import_module(f"neighborscope.indicators.{m.name}")
        out[mod.SPEC_ID] = mod
    return out


LIVE_SOURCES = ("overpass", "overpass_jobs", "openmeteo", "sentinel", "landsat", "ookla")


def fetch_live(hood: Hood, cfg: dict, period: str, cache_dir="data/raw", sources=LIVE_SOURCES):
    from .connectors.base import SourceUnavailable
    from .connectors.landsat import LandsatLSTConnector
    from .connectors.ookla import OoklaConnector
    from .connectors.openmeteo import OpenMeteoAQConnector
    from .connectors.overpass import OverpassConnector
    from .connectors.sentinel import SentinelNDVIConnector
    polys = geojson_polygons(hood.boundary_geojson)
    bbox_buf = bbox_lonlat(polys, cfg["city"]["data_buffer_m"])
    bbox_in = bbox_lonlat(polys, 50)
    bbox_jobs = bbox_lonlat(polys, cfg["city"]["job_buffer_m"])
    lon, lat = centroid_lonlat(polys)
    jobs = {
        "overpass": lambda: OverpassConnector(cache_dir, max_cache_age_days=90).fetch(bbox_buf),
        "overpass_jobs": lambda: OverpassConnector(cache_dir, max_cache_age_days=90).fetch_jobs(bbox_jobs, cfg["jobs"]["weights"]),
        "openmeteo": lambda: OpenMeteoAQConnector(cache_dir, max_cache_age_days=7).fetch(lat, lon, cfg["air_quality"]["window_days"]),
        "sentinel": lambda: SentinelNDVIConnector(cache_dir).fetch(bbox_in, sentinel_year(period), cfg["sentinel"]),
        "landsat": lambda: LandsatLSTConnector(cache_dir).fetch(bbox_buf, sentinel_year(period), cfg["landsat"]),
        "ookla": lambda: OoklaConnector(cache_dir, max_cache_age_days=120).fetch(bbox_lonlat(polys, 400), period, cfg["ookla"]),
    }
    batches, status = {}, {}
    for s in sources:
        try:
            batches[s] = jobs[s]()
            status[s] = {"ok": True, "retrieved_at": batches[s].retrieved_at.isoformat(),
                         "input_hash": batches[s].input_hash[:16], "flags": batches[s].quality_flags}
        except SourceUnavailable as e:
            status[s] = {"ok": False, "error": str(e)}
        except Exception as e:
            log.exception("source %s failed", s)
            status[s] = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    return batches, status


def population_inputs(batches: dict):
    pts, override = [], None
    for k in ("population", "census"):
        b = batches.get(k)
        if b is None:
            continue
        for r in b.payload["blocks"]:
            if r.get("hex_id"):
                override = override or {}
                override[r["hex_id"]] = float(r["population"] or 0)
            elif r.get("lon") is not None and r.get("population") is not None:
                pts.append((r["lon"], r["lat"], float(r["population"])))
        if pts or override:
            break
    return pts or None, override


def admin_obs(spec, row: dict, hood, ctx, batch, cfg_bounds: dict):
    b = cfg_bounds.get(spec.id) or {}
    bounds = Bounds(row["L"] if row["L"] is not None else b.get("L"),
                    row["U"] if row["U"] is not None else b.get("U"),
                    "admin_row" if row["L"] is not None else b.get("source"))
    ci = [row["ci_low"], row["ci_high"]] if row["ci_low"] is not None and row["ci_high"] is not None else None
    return computed_obs(spec, hood, ctx, bounds, row["value"], ci, row["n"], "admin", [batch],
                        tier=min(2, spec.tier_max_without_field + 1), tier_ceiling=2,
                        warnings=["admin_supplied_value"], components={"admin_source": row["source"],
                                                                        "admin_date": row["date"]})


def compute_observations(hood, period, cfg, specs, batches, source_status, impls, seed, now, analyst,
                         scenario="base", survey_cfg=None):
    ctx = RunContext(period=period, cfg=cfg, seed=seed, analyst=analyst, now=now, data=batches,
                     boundary_scenario=scenario)
    osm = batches["overpass"].payload if "overpass" in batches else None
    pts, override = population_inputs(batches)
    frame = build_frame(hood.boundary_geojson, osm, cfg, override, pts)
    ctx.spatial = frame
    bcfg = cfg["reference_distribution"]["bounds"]
    admin = batches.get("admin_values")
    arow = {} if admin is None else admin.payload["values"]
    obs = []
    for sid, spec in specs.items():
        b = bcfg.get(sid) or {}
        bounds = Bounds(b.get("L"), b.get("U"), b.get("source"))
        try:
            if spec.status == "unmeasured":
                if "survey" in batches and survey_cfg and sid in survey_cfg.get("indicators", {}):
                    obs.append(survey_indicator(spec, batches["survey"], survey_cfg, hood, frame, ctx, bounds))
                else:
                    obs.append(null_obs(spec, hood, ctx, "field_survey_required", "not_measured",
                                        warnings=["social_capital_unmeasured"] if spec.capital == "S" else []))
                continue
            mod = impls.get(sid)
            missing = [] if mod is None else [r for r in mod.REQUIRES if r not in batches]
            if mod is not None and not missing:
                obs.append(mod.compute(hood, frame, spec, bounds, ctx))
                continue
            if sid in arow and arow[sid]["value"] is not None:
                obs.append(admin_obs(spec, arow[sid], hood, ctx, admin, bcfg))
                continue
            if mod is None:
                obs.append(null_obs(spec, hood, ctx, "not_implemented" if spec.status == "planned" else "upload_required",
                                    "not_measured", warnings=["admin_values_upload_can_supply_this"]))
                continue
            up = [r for r in missing if r in UPLOAD_SOURCES]
            reason = "upload_required" if up and len(up) == len(missing) else "source_unavailable"
            errs = [f"{r}: {source_status.get(r, {}).get('error', 'not_supplied')}"[:160] for r in missing]
            obs.append(null_obs(spec, hood, ctx, reason, "not_measured", warnings=errs))
        except Exception as e:
            log.error("indicator %s failed: %s", sid, traceback.format_exc())
            obs.append(null_obs(spec, hood, ctx, "computation_error", "not_measured", status="null_quality_block",
                                warnings=[f"{type(e).__name__}: {str(e)[:200]}"]))
    return obs, frame, ctx


def run_sensitivity(hood, period, cfg, specs, batches, status, impls, seed, now, analyst, survey_cfg, base_obs):
    sc = cfg.get("sensitivity", {})
    res, scen = {}, {}
    for name, d in (("restricted", sc.get("restricted_m", -100)), ("extended", sc.get("extended_m", 300))):
        try:
            gj = buffer_geojson(hood.boundary_geojson, d)
        except ValueError as e:
            scen[name] = {"error": str(e)}
            continue
        h2 = dataclasses.replace(hood, boundary_geojson=gj)
        o2, _, _ = compute_observations(h2, period, cfg, specs, batches, status, impls, seed, now, analyst, name, survey_cfg)
        scen[name] = {o.indicator_id: o.value_standardized for o in o2}
    thr = sc.get("flag_delta_std", 10)
    for o in base_obs:
        if o.status != "computed" or o.value_standardized is None:
            continue
        vals = {"base": o.value_standardized}
        for name in ("restricted", "extended"):
            v = scen.get(name, {}).get(o.indicator_id) if isinstance(scen.get(name), dict) else None
            vals[name] = v
        diffs = [abs(v - o.value_standardized) for k, v in vals.items() if k != "base" and v is not None]
        md = max(diffs) if diffs else None
        res[o.indicator_id] = dict(vals, max_delta=None if md is None else round(md, 1),
                                   sensitive=bool(md is not None and md > thr))
    return {"scenarios_m": {"restricted": sc.get("restricted_m"), "extended": sc.get("extended_m")},
            "threshold": thr, "by_indicator": res,
            "sensitive": sorted(k for k, v in res.items() if v["sensitive"]),
            "errors": {k: v["error"] for k, v in scen.items() if isinstance(v, dict) and "error" in v},
            "message_fa": "تشخیص شاخصهای حساس به مرز پیش از تصمیم اجرایی باید با مرز مورد توافق شهرداری بازبینی شود."}


def run_analysis(hood: Hood, period: str, cfg: dict, specs: dict, batches: dict, source_status: dict,
                 impls: dict | None = None, seed: int = 2027, now: datetime | None = None,
                 analyst: str = "system", population_override: dict | None = None,
                 registry_root: str | Path = "registry", extras: dict | None = None,
                 sensitivity: bool | None = None) -> dict:
    impls = impls if impls is not None else load_impls()
    extras = extras if extras is not None else load_extras(registry_root)
    now = now or utcnow()
    scfg = extras.get("survey") or None
    obs, frame, ctx = compute_observations(hood, period, cfg, specs, batches, source_status, impls, seed, now,
                                           analyst, "base", scfg)
    calib = {}
    if "field_points" in batches:
        obs, calib = calibrate_observations(obs, frame, batches["field_points"], specs, cfg, seed)
    aux = compute_aux(frame, batches, obs, specs, cfg, scfg, ctx)
    chains = build_chains(obs, aux, extras["chains"], seed) if extras.get("chains") else {}
    kqt = kq_summary(obs, specs, seed)
    equity = equity_report(obs, aux, frame, scfg)
    diags = diagnose(chains, obs, aux, equity, frame, extras["interventions"]) if extras.get("interventions") else []
    dcards = decision_cards(diags, hood, period, extras["interventions"], frame) if diags else []
    conflicts = detect_conflicts(obs, aux, extras.get("convergence") or {})
    graph = build_evidence_graph(hood, obs, specs, aux, source_status, conflicts, batches)
    gaps = data_gaps(obs, specs)
    do_sens = cfg.get("sensitivity", {}).get("enabled", True) if sensitivity is None else sensitivity
    sens = run_sensitivity(hood, period, cfg, specs, batches, source_status, impls, seed, now, analyst, scfg, obs) \
        if do_sens and "overpass" in batches else None
    capitals = aggregate_capitals(obs, specs)
    health = data_health(obs, frame.warnings, source_status, frame.unconnected_share())
    lon, lat = centroid_lonlat(frame.polys)
    frame_info = {"area_ha": round(frame.area_m2 / 1e4, 2), "n_hex": frame.n_hex, "hex_edge_m": frame.edge_m,
                  "hex_area_m2": round(hex_area(frame.edge_m), 1), "centroid": [round(lon, 6), round(lat, 6)],
                  "frame_warnings": frame.warnings, "unconnected_hex_share": round(frame.unconnected_share(), 3)}
    key = "|".join([str(hood.location_id), period] + sorted(b.input_hash for b in batches.values()))
    analysis_id = "A-" + period + "-" + hashlib.sha256(key.encode()).hexdigest()[:10]
    extra = {"aux_measures": aux, "domain_chains": chains, "kqt": kqt, "equity": equity, "diagnoses": diags,
             "decision_cards": dcards, "conflicts": conflicts, "evidence_graph_summary": graph["summary"],
             "data_gaps": gaps, "boundary_sensitivity": sens, "calibration": calib}
    card = build_card(analysis_id, hood, period, obs, specs, capitals, health, source_status, frame_info, cfg,
                      now.isoformat(timespec="seconds"), extra)
    return {"analysis_id": analysis_id, "observations": obs, "card": card, "frame": frame, "hood": hood,
            "evidence_graph": graph}


def hex_geojson(frame, observations) -> dict:
    layers = {o.indicator_id: (o.components or {}).get("hex_score") for o in observations
              if o.status == "computed" and (o.components or {}).get("hex_score")}
    wsum = float(np.sum(frame.pop_w)) or 1.0
    feats = []
    for i in range(frame.n_hex):
        cx, cy = frame.hex_x[i], frame.hex_y[i]
        ang = [math.radians(30 + 60 * k) for k in range(7)]
        lon, lat = frame.proj.inv([cx + frame.edge_m * math.cos(a) for a in ang],
                                  [cy + frame.edge_m * math.sin(a) for a in ang])
        props = {"hex_id": frame.hex_ids[i], "pop_weight_share": round(float(frame.pop_w[i]) / wsum, 5)}
        if frame.h3_ids:
            props["h3"] = frame.h3_ids[i]
        for k, v in layers.items():
            props[k] = v[i] if v else None
        feats.append({"type": "Feature", "properties": props, "geometry": {"type": "Polygon", "coordinates": [
            [[round(float(a), 6), round(float(b), 6)] for a, b in zip(lon, lat)]]}})
    return {"type": "FeatureCollection", "features": feats}


def write_outputs(result: dict, out_root: str | Path, policy: dict, store=None) -> Path:
    d = Path(out_root) / result["analysis_id"]
    d.mkdir(parents=True, exist_ok=True)
    card = result["card"]
    (d / "card.json").write_text(json.dumps(card, ensure_ascii=False, indent=2), encoding="utf-8")
    (d / "card.html").write_text(render_card_html(card), encoding="utf-8")
    for lv in (1, 3):
        pub = filter_card_for_level(card, policy, lv)
        (d / f"card_L{lv}.json").write_text(json.dumps(pub, ensure_ascii=False, indent=2), encoding="utf-8")
        (d / f"card_L{lv}.html").write_text(render_card_html(pub), encoding="utf-8")
    with open(d / "observations.jsonl", "w", encoding="utf-8") as f:
        for o in result["observations"]:
            f.write(o.model_dump_json() + "\n")
    (d / "boundary.geojson").write_text(json.dumps(result["hood"].boundary_geojson, ensure_ascii=False), encoding="utf-8")
    (d / "hexes.geojson").write_text(json.dumps(hex_geojson(result["frame"], result["observations"])), encoding="utf-8")
    if result.get("evidence_graph"):
        (d / "evidence_graph.json").write_text(json.dumps(result["evidence_graph"], ensure_ascii=False), encoding="utf-8")
    if store is not None:
        store.save_analysis(result["analysis_id"], result["hood"], card["period"], "done", card,
                            created_at=card["generated_at"])
        store.save_observations(result["analysis_id"], result["observations"])
        store.save_conflicts(result["analysis_id"], card.get("conflicts") or [])
    return d


def rewrite_card_files(card: dict, out_root, policy: dict):
    d = Path(out_root) / card["analysis_id"]
    if not d.exists():
        return
    (d / "card.json").write_text(json.dumps(card, ensure_ascii=False, indent=2), encoding="utf-8")
    (d / "card.html").write_text(render_card_html(card), encoding="utf-8")
    for lv in (1, 3):
        pub = filter_card_for_level(card, policy, lv)
        (d / f"card_L{lv}.json").write_text(json.dumps(pub, ensure_ascii=False, indent=2), encoding="utf-8")
        (d / f"card_L{lv}.html").write_text(render_card_html(pub), encoding="utf-8")


def citywide_update(store, period: str, cfg: dict, policy: dict, out_root, seed: int = 2027) -> dict:
    from .aggregate.citywide import peers_and_T, percentile_bounds, reproduction
    cards = store.cards_for_period(period)
    pt = peers_and_T(cards, cfg, seed)
    updated = 0
    for c in cards:
        r = pt.get(c["analysis_id"])
        if r:
            c["peers"] = {"names": r["peers"], "table": r["peer_table"]}
            c["kqt"]["T"] = r["T"] or {"value": None, "reason": "K_or_Q_missing"}
            c["rankings"] = {"rank_Q": r["rank_Q"], "n": r["n_ranked"], "note_fa": "فقط سطح ۳ و بالاتر؛ هرگز عمومی"}
        prev = store.previous_card(c["hood"]["location_id"], period)
        c["kqt"]["R"] = reproduction(c, prev)
        store.update_card(c["analysis_id"], c)
        rewrite_card_files(c, out_root, policy)
        updated += 1
    return {"period": period, "hoods": len(cards), "updated": updated, "peer_status": pt.get("_status"),
            "percentile_bounds_preview": percentile_bounds(cards, cfg["peers"]["min_hoods"])}


def digest(observations) -> str:
    rows = sorted(json.dumps(o.model_dump(mode="json", exclude={"observation_id", "computed_at"}),
                             sort_keys=True, ensure_ascii=False) for o in observations)
    return hashlib.sha256("\n".join(rows).encode()).hexdigest()


def compute_from_snapshot(snap_dir, cfg: dict, specs: dict, impls: dict | None = None, seed: int = 2027,
                          registry_root: str | Path = "registry", extras: dict | None = None, sensitivity=None):
    from .connectors.snapshot import load_snapshot
    snap = load_snapshot(snap_dir)
    meta = snap["meta"]
    cfg = deep_merge(cfg, meta.get("cfg_overrides") or {})
    hood = make_hood(snap["boundary"], meta.get("name_fa", "snapshot"), "snapshot", meta.get("boundary_confidence"),
                     meta.get("aliases"))
    status = dict(snap.get("status", {}))
    for k, v in snap["batches"].items():
        status.setdefault(k, {"ok": True, "retrieved_at": v.retrieved_at.isoformat(), "flags": v.quality_flags})
    return run_analysis(hood, meta["period"], cfg, specs, snap["batches"], status, impls=impls, seed=seed,
                        now=datetime.fromisoformat(meta["analysis_now"]), analyst="snapshot",
                        registry_root=registry_root, extras=extras, sensitivity=sensitivity)
