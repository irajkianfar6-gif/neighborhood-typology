"""خط فرمان مَحَله‌اسکوپ (nscope)."""
from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
from pathlib import Path

from .core.registry import load_registry


def _setup(args):
    from .pipeline import load_config, load_policy
    return load_config(args.config), load_registry(args.registry), load_policy(args.registry)


def cmd_validate(args):
    specs = load_registry(args.registry)
    by = {}
    for s in specs.values():
        by.setdefault(s.status, []).append(s.id)
    for k, v in sorted(by.items()):
        print(f"{k:12s} {len(v):2d}  {' '.join(v)}")
    print(f"OK: {len(specs)} شاخص معتبر")


def cmd_resolve(args):
    from .connectors.nominatim import NominatimConnector
    cands = NominatimConnector(args.cache).resolve(args.query, args.city)
    for i, c in enumerate(cands):
        print(f"[{i}] conf={c['boundary_confidence']:.2f} poly={c['has_polygon']} {c['place_type']}: {c['display_name']}")
    if args.save is not None and cands:
        c = cands[args.save]
        if not c["has_polygon"]:
            sys.exit("این گزینه مرز چندضلعی ندارد؛ GeoJSON مرز را بارگذاری کنید.")
        Path(args.out).write_text(json.dumps({"type": "Feature", "properties": {
            "name_fa": args.query, "source": "osm_nominatim", "boundary_confidence": c["boundary_confidence"],
            "osm_id": c["osm_id"]}, "geometry": c["geojson"]}, ensure_ascii=False), encoding="utf-8")
        print("مرز ذخیره شد:", args.out)


def cmd_analyze(args):
    from .pipeline import fetch_live, make_hood, run_analysis, write_outputs
    from .storage import Store
    cfg, specs, policy = _setup(args)
    if args.boundary:
        gj = json.loads(Path(args.boundary).read_text(encoding="utf-8"))
        props = gj.get("properties", {}) if gj.get("type") == "Feature" else {}
        name = args.label or props.get("name_fa") or Path(args.boundary).stem
        hood = make_hood(gj, name, props.get("source", "user_upload"), props.get("boundary_confidence"))
    else:
        from .connectors.nominatim import NominatimConnector
        cands = [c for c in NominatimConnector(args.cache).resolve(args.name, args.city) if c["has_polygon"]]
        if not cands:
            sys.exit("مرز چندضلعی برای این نام پیدا نشد. با --boundary فایل GeoJSON بدهید.")
        c = cands[args.pick]
        print("مرز انتخاب‌شده:", c["display_name"], f"(اعتماد {c['boundary_confidence']})")
        hood = make_hood(c["geojson"], args.label or args.name, "osm_nominatim", c["boundary_confidence"])
    pop = None
    if args.population:
        with open(args.population, encoding="utf-8") as f:
            pop = {r["hex_id"]: float(r["population"]) for r in csv.DictReader(f)}
    from .connectors.uploads import load_uploads
    sources = [x for x in args.sources.split(",") if x and not (x == "sentinel" and args.no_sentinel)]
    batches, status = fetch_live(hood, cfg, args.period, args.cache, sources)
    if args.upload:
        ub, us = load_uploads(dict(u.split("=", 1) for u in args.upload))
        batches.update(ub)
        status.update(us)
    for s, st in status.items():
        print(f"  منبع {s}: {'موفق' if st['ok'] else 'ناموفق → ' + st['error']}")
    if args.alias:
        hood.aliases = list(args.alias)
    if pop:
        from .core.context import SourceBatch
        from .core.models import utcnow
        batches["population"] = SourceBatch("population", {"blocks": [{"hex_id": k, "population": v} for k, v in pop.items()]},
                                            "user_population_csv", utcnow(), "upload-1", [])
    res = run_analysis(hood, args.period, cfg, specs, batches, status, seed=args.seed, analyst=args.analyst,
                       registry_root=args.registry, sensitivity=not args.no_sensitivity)
    d = write_outputs(res, args.out, policy, Store(Path(args.out) / "neighborscope.sqlite"))
    print(res["card"]["summary_fa"])
    print("سلامت داده:", res["card"]["data_health"]["score"], "—", res["card"]["data_health"]["verdict_fa"])
    print("خروجی:", d)


def cmd_snapshot(args):
    from .pipeline import compute_from_snapshot, digest, write_outputs
    cfg, specs, policy = _setup(args)
    res = compute_from_snapshot(args.snapshot, cfg, specs, seed=args.seed)
    print("digest:", digest(res["observations"]))
    if args.out:
        print("خروجی:", write_outputs(res, args.out, policy))


def cmd_publish(args):
    from .publish.card_html import render_card_html
    from .publish.gate import filter_card_for_level
    _, _, policy = _setup(args)
    d = Path(args.analysis_dir)
    card = json.loads((d / "card.json").read_text(encoding="utf-8"))
    pub = filter_card_for_level(card, policy, args.level)
    (d / f"card_L{args.level}.json").write_text(json.dumps(pub, ensure_ascii=False, indent=2), encoding="utf-8")
    (d / f"card_L{args.level}.html").write_text(render_card_html(pub), encoding="utf-8")
    print(f"سطح {args.level}: سرکوب‌شده={len(pub.get('suppressed', []))}")


def cmd_freeze(args):
    """صدک ۵ و ۹۵ مقادیر خام هر شاخص روی همه تحلیل‌های یک شهر → فایل bounds قفل‌شده."""
    import numpy as np
    import yaml
    vals = {}
    for f in Path(args.runs).glob("*/observations.jsonl"):
        for line in f.read_text(encoding="utf-8").splitlines():
            o = json.loads(line)
            if o["status"] == "computed":
                vals.setdefault(o["indicator_id"], []).append(o["value_raw"])
    out = {}
    for k, v in sorted(vals.items()):
        if len(v) < args.min_hoods:
            print(f"{k}: فقط {len(v)} محله؛ مرز صدکی ساخته نشد")
            continue
        out[k] = {"L": float(np.percentile(v, 5)), "U": float(np.percentile(v, 95)),
                  "source": f"city_percentile_{args.period}_n{len(v)}"}
    Path(args.save).write_text(yaml.safe_dump({"frozen_period": args.period, "bounds": out},
                                              allow_unicode=True), encoding="utf-8")
    print("ذخیره شد:", args.save, "— برای استفاده، bounds را در config جایگزین و status را frozen کنید.")


def cmd_extract(args):
    """اسناد وب/PDF/متن → رکورد ساختاریافته با شاهد (برای --upload projects|events|listings)."""
    from .ai.adapter import ModelAdapter
    from .ai.extraction import extract_document
    from .connectors.documents import DocumentConnector
    ad = ModelAdapter.from_env()
    if args.model:
        ad.model = args.model
    docs = []
    for u in args.url or []:
        docs.append(DocumentConnector(args.cache).fetch_text(u))
    for t in args.text_file or []:
        docs.append({"url": "file://" + t, "text": Path(t).read_text(encoding="utf-8")})
    out = []
    for d in docs:
        r = extract_document(ad, d, args.kind)
        print(f"{d['url']}: پذیرفته={len(r['accepted'])} ردشده={len(r['rejected'])}")
        out.append(r)
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("ذخیره شد:", args.out, f"(توکن مصرفی: {ad.used_tokens})")


def cmd_audit_images(args):
    """Mapillary → نمونه تصویر هر هگز → مدل بینایی → street_audit.json"""
    from .ai.adapter import ModelAdapter
    from .ai.vision import audit_images
    from .connectors.mapillary import MapillaryConnector, sample_images_per_hex
    from .core.models import utcnow
    from .spatial.frame import build_frame
    from .spatial.geo import bbox_lonlat, geojson_polygons
    cfg, _, _ = _setup(args)
    gj = json.loads(Path(args.boundary).read_text(encoding="utf-8"))
    frame = build_frame(gj, None, cfg)
    ims, _ = MapillaryConnector(args.cache).images(bbox_lonlat(geojson_polygons(gj), 50))
    sc = cfg["street_audit"]
    sample = sample_images_per_hex(ims, frame, args.max_per_hex or sc["max_images_per_hex"], sc["max_image_age_years"], utcnow())
    print(f"تصاویر: {len(ims)} → نمونه {len(sample)} در {frame.n_hex} هگز")
    if args.dry_run:
        return
    ad = ModelAdapter.from_env()
    ad.budget_guard_tokens = args.max_tokens
    r = audit_images(ad, sample, sc["min_confidence"])
    Path(args.out).write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"پذیرفته={len(r['records'])} ردشده={len(r['rejected'])} → {args.out}")


def cmd_citywide(args):
    from .pipeline import citywide_update
    from .storage import Store
    cfg, _, policy = _setup(args)
    r = citywide_update(Store(Path(args.out) / "neighborscope.sqlite"), args.period, cfg, policy, args.out)
    print(json.dumps({k: v for k, v in r.items() if k != "percentile_bounds_preview"}, ensure_ascii=False))
    if r["percentile_bounds_preview"]:
        print("مرزهای صدکی قابل قفل:", ", ".join(r["percentile_bounds_preview"]))


def _load_card(pth: str) -> dict:
    p = Path(pth)
    return json.loads((p / "card.json" if p.is_dir() else p).read_text(encoding="utf-8"))


def cmd_diff(args):
    from .publish.diff import version_diff
    r = version_diff(_load_card(args.a), _load_card(args.b), args.threshold)
    for row in r["rows"]:
        if row["indicator_id"] in r["review_indicators"]:
            print(f"  {row['indicator_id']}: {row['std_a']} → {row['std_b']} (Δ {row['delta']}) method_changed={row['method_changed']}")
    print("requires_review:", r["requires_review"])
    if r["requires_review"]:
        sys.exit(2)


def cmd_log_decision(args):
    import uuid

    from .core.models import utcnow
    from .storage import Store
    st = Store(Path(args.out) / "neighborscope.sqlite")
    rec = {"decision_id": "DEC-" + uuid.uuid4().hex[:10], "analysis_id": args.analysis, "diagnosis_id": args.diagnosis,
           "decision": args.decision, "evidence_level": args.evidence_level, "alternatives": args.alternative or [],
           "decided_by": args.by, "decided_at": utcnow().isoformat(timespec="seconds"), "review_date": args.review_date,
           "outcome": None}
    st.log_decision(rec)
    print("ثبت شد:", rec["decision_id"])


def cmd_batch(args):
    """اجرای چند محله از یک فایل YAML: [{name, boundary?, uploads?: {kind: path}}]"""
    import yaml
    items = yaml.safe_load(Path(args.hoods).read_text(encoding="utf-8"))
    for it in items:
        ns = argparse.Namespace(**vars(args))
        ns.name, ns.boundary, ns.label = it.get("name"), it.get("boundary"), it.get("name")
        ns.upload = [f"{k}={v}" for k, v in (it.get("uploads") or {}).items()]
        ns.alias, ns.pick, ns.population = it.get("aliases"), it.get("pick", 0), None
        print("==>", it.get("name"))
        try:
            cmd_analyze(ns)
        except SystemExit as e:
            print("  رد شد:", e)
    if args.citywide:
        cmd_citywide(args)


def cmd_templates(args):
    import shutil
    src = Path(args.registry).parent / "templates" / "data"
    shutil.copytree(src, args.dest, dirs_exist_ok=True)
    print("قالبها کپی شد:", args.dest)


def cmd_serve(args):
    import uvicorn
    uvicorn.run("neighborscope.publish.api:app", host=args.host, port=args.port)


def main(argv=None):
    p = argparse.ArgumentParser(prog="nscope", description="مَحَله‌اسکوپ: سنجش شواهدمحور کیفیت محله")
    p.add_argument("--registry", default="registry")
    p.add_argument("--config", default="config/tehran.yaml")
    p.add_argument("--cache", default="data/raw")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate-registry").set_defaults(fn=cmd_validate)
    r = sub.add_parser("resolve", help="نام محله → مرزهای پیشنهادی")
    r.add_argument("query")
    r.add_argument("--city", default="تهران")
    r.add_argument("--save", type=int)
    r.add_argument("--out", default="boundary.geojson")
    r.set_defaults(fn=cmd_resolve)
    a = sub.add_parser("analyze", help="اجرای کامل تحلیل یک محله با داده باز زنده")
    a.add_argument("--name")
    a.add_argument("--city", default="تهران")
    a.add_argument("--pick", type=int, default=0)
    a.add_argument("--boundary")
    a.add_argument("--label")
    a.add_argument("--period", required=True, help="مثلاً 2026Q4")
    a.add_argument("--population", help="CSV با ستون‌های hex_id,population")
    a.add_argument("--no-sentinel", action="store_true")
    a.add_argument("--sources", default="overpass,overpass_jobs,openmeteo,sentinel,landsat,ookla")
    a.add_argument("--upload", action="append", metavar="KIND=PATH",
                   help="survey|listings|complaints|census|population|hazards|gtfs|admin_values|field_points|street_audit|projects|events")
    a.add_argument("--alias", action="append", help="نام دیگر محله برای تطبیق اسناد")
    a.add_argument("--no-sensitivity", action="store_true")
    a.add_argument("--seed", type=int, default=2027)
    a.add_argument("--analyst", default="cli")
    a.add_argument("--out", default="data/outputs")
    a.set_defaults(fn=cmd_analyze)
    s = sub.add_parser("snapshot", help="اجرای آفلاین روی snapshot ثابت")
    s.add_argument("snapshot")
    s.add_argument("--seed", type=int, default=2027)
    s.add_argument("--out")
    s.set_defaults(fn=cmd_snapshot)
    pb = sub.add_parser("publish", help="ساخت نسخه کارت برای یک سطح دسترسی")
    pb.add_argument("analysis_dir")
    pb.add_argument("--level", type=int, default=1, choices=[1, 2, 3, 4])
    pb.set_defaults(fn=cmd_publish)
    fz = sub.add_parser("freeze-bounds", help="ساخت مرزهای صدکی شهر از چند تحلیل")
    fz.add_argument("--runs", default="data/outputs")
    fz.add_argument("--period", required=True)
    fz.add_argument("--min-hoods", type=int, default=10)
    fz.add_argument("--save", default="config/bounds_frozen.yaml")
    fz.set_defaults(fn=cmd_freeze)
    ex = sub.add_parser("extract", help="استخراج AI از اسناد (projects/events/listings)")
    ex.add_argument("--kind", required=True, choices=["projects", "events", "listings"])
    ex.add_argument("--url", action="append")
    ex.add_argument("--text-file", action="append")
    ex.add_argument("--model")
    ex.add_argument("--out", required=True)
    ex.set_defaults(fn=cmd_extract)
    ai = sub.add_parser("audit-images", help="ممیزی بینایی تصاویر Mapillary")
    ai.add_argument("--boundary", required=True)
    ai.add_argument("--out", default="street_audit.json")
    ai.add_argument("--max-per-hex", type=int)
    ai.add_argument("--max-tokens", type=int, default=400000)
    ai.add_argument("--dry-run", action="store_true")
    ai.set_defaults(fn=cmd_audit_images)
    cw = sub.add_parser("citywide", help="گروه همتا، T، R و رتبه برای همه محلات یک دوره")
    cw.add_argument("--period", required=True)
    cw.add_argument("--out", default="data/outputs")
    cw.set_defaults(fn=cmd_citywide)
    df = sub.add_parser("diff", help="گزارش تفاوت دو تحلیل (خروج ۲ اگر بازبینی لازم باشد)")
    df.add_argument("a")
    df.add_argument("b")
    df.add_argument("--threshold", type=float, default=15.0)
    df.set_defaults(fn=cmd_diff)
    ld = sub.add_parser("log-decision", help="ثبت تصمیم در decision log")
    ld.add_argument("--analysis", required=True)
    ld.add_argument("--diagnosis")
    ld.add_argument("--decision", required=True)
    ld.add_argument("--evidence-level", type=int)
    ld.add_argument("--alternative", action="append")
    ld.add_argument("--by", default="cli")
    ld.add_argument("--review-date")
    ld.add_argument("--out", default="data/outputs")
    ld.set_defaults(fn=cmd_log_decision)
    bt = sub.add_parser("batch", help="اجرای چند محله از فایل YAML")
    bt.add_argument("--hoods", required=True)
    bt.add_argument("--period", required=True)
    bt.add_argument("--city", default="تهران")
    bt.add_argument("--sources", default="overpass,overpass_jobs,openmeteo,sentinel,landsat,ookla")
    bt.add_argument("--no-sentinel", action="store_true")
    bt.add_argument("--no-sensitivity", action="store_true")
    bt.add_argument("--seed", type=int, default=2027)
    bt.add_argument("--analyst", default="batch")
    bt.add_argument("--out", default="data/outputs")
    bt.add_argument("--citywide", action="store_true")
    bt.set_defaults(fn=cmd_batch)
    tp = sub.add_parser("templates", help="کپی قالبهای CSV بارگذاری")
    tp.add_argument("dest")
    tp.set_defaults(fn=cmd_templates)
    sv = sub.add_parser("serve", help="اجرای API")
    sv.add_argument("--host", default="0.0.0.0")
    sv.add_argument("--port", type=int, default=8000)
    sv.set_defaults(fn=cmd_serve)
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING)
    args.fn(args)


if __name__ == "__main__":
    main()
