from __future__ import annotations

import json
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from .models import IndicatorSpec

ALL_IDS = [f"{c}{i}" for c in "HSEPNCGR" for i in range(1, 6)]


class RegistryError(ValueError):
    ...


def load_registry(root: Path | str = Path("registry")) -> dict[str, IndicatorSpec]:
    root = Path(root)
    schema = json.loads((root / "schema/indicator_spec.json").read_text(encoding="utf-8"))
    v = Draft202012Validator(schema)
    specs: dict[str, IndicatorSpec] = {}
    for f in sorted((root / "indicators").glob("*.yaml")):
        raw = yaml.safe_load(f.read_text(encoding="utf-8"))
        errs = sorted(v.iter_errors(raw), key=lambda e: list(e.path))
        if errs:
            raise RegistryError(f"{f.name}: " + "; ".join(e.message for e in errs))
        if raw["id"] != f.stem:
            raise RegistryError(f"{f.name}: id با نام فایل نمی‌خواند")
        if raw["id"] in specs:
            raise RegistryError(f"شاخص تکراری: {raw['id']}")
        if raw["status"] == "unmeasured" and any(s["stream"] != "field" for s in raw["sources"]):
            raise RegistryError(f"{raw['id']}: شاخص unmeasured فقط منبع field مجاز است")
        specs[raw["id"]] = IndicatorSpec(**raw)
    missing = set(ALL_IDS) - specs.keys()
    if missing:
        raise RegistryError(f"شاخص‌های تعریف‌نشده در رجیستری: {sorted(missing)}")
    return {k: specs[k] for k in ALL_IDS}
