"""ارکستراسیون فصلی با Dagster (neighborscope[orchestration]).

dagster dev -m neighborscope.orchestration.dagster_defs
پیکربندی: NSCOPE_HOODS=hoods.yaml، NSCOPE_PERIOD=2027Q1
"""
from __future__ import annotations

import os
from pathlib import Path

import yaml
from dagster import Definitions, MetadataValue, Output, ScheduleDefinition, asset, define_asset_job

from ..core.registry import load_registry
from ..pipeline import citywide_update, fetch_live, load_config, load_policy, make_hood, run_analysis, write_outputs
from ..storage import Store

ROOT = Path(os.environ.get("NSCOPE_ROOT", "."))
OUT = ROOT / "data/outputs"


@asset
def neighborhood_analyses():
    cfg = load_config(ROOT / os.environ.get("CITY_CONFIG", "config/tehran.yaml"))
    specs, policy = load_registry(ROOT / "registry"), load_policy(ROOT / "registry")
    period = os.environ["NSCOPE_PERIOD"]
    store = Store(OUT / "neighborscope.sqlite")
    from ..connectors.uploads import load_uploads
    done, failed = [], []
    for it in yaml.safe_load((ROOT / os.environ.get("NSCOPE_HOODS", "hoods.yaml")).read_text(encoding="utf-8")):
        try:
            import json
            gj = json.loads(Path(it["boundary"]).read_text(encoding="utf-8"))
            hood = make_hood(gj, it["name"], it.get("source", "municipal"), it.get("boundary_confidence"), it.get("aliases"))
            b, s = fetch_live(hood, cfg, period, ROOT / "data/raw")
            ub, us = load_uploads(it.get("uploads") or {})
            b.update(ub)
            s.update(us)
            res = run_analysis(hood, period, cfg, specs, b, s, analyst="dagster", registry_root=ROOT / "registry")
            write_outputs(res, OUT, policy, store)
            done.append(res["analysis_id"])
        except Exception as e:  # یک محله نباید کل اجرا را متوقف کند
            failed.append({"hood": it.get("name"), "error": f"{type(e).__name__}: {e}"})
    return Output({"period": period, "done": done, "failed": failed},
                  metadata={"done": len(done), "failed": MetadataValue.json(failed)})


@asset
def citywide(neighborhood_analyses):
    cfg = load_config(ROOT / os.environ.get("CITY_CONFIG", "config/tehran.yaml"))
    return citywide_update(Store(OUT / "neighborscope.sqlite"), neighborhood_analyses["period"], cfg,
                           load_policy(ROOT / "registry"), OUT)


quarterly_job = define_asset_job("quarterly_city_run", selection="*")
defs = Definitions(assets=[neighborhood_analyses, citywide], jobs=[quarterly_job],
                   schedules=[ScheduleDefinition(job=quarterly_job, cron_schedule="0 3 1 1,4,7,10 *")])
