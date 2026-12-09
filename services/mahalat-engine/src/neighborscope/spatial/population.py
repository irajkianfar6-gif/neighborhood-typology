"""وزن جمعیت هگزها.

ترتیب اعتبار: (۱) مقدار اداری/سرشماری روی شناسه هگز، (۲) نقاط جمعیت،
(۳) مساحت ساختمان‌های مسکونی OSM، (۴) وزن یکسان با پرچم هشدار.
"""
from __future__ import annotations

import numpy as np

from .geo import polygons_area, polygons_to_xy

RESIDENTIAL_BUILDINGS = ("residential", "apartments", "house", "dormitory", "terrace", "bungalow")


def _normalize(w: np.ndarray) -> np.ndarray:
    total = float(np.sum(w))
    if total <= 0:
        return np.ones(len(w), dtype=float) / max(1, len(w))
    return w / total


def population_from_points(frame, points: list) -> np.ndarray:
    """نقاط (lon, lat, population) → وزن هگز بر اساس هگز دربرگیرنده هر نقطه."""
    w = np.zeros(frame.n_hex, dtype=float)
    if not points:
        return w
    lon = [p[0] for p in points]
    lat = [p[1] for p in points]
    pop = [float(p[2] or 0) for p in points]
    idx = frame.hex_index(lon, lat)
    for i, value in zip(idx, pop):
        if i >= 0 and value > 0:
            w[i] += value
    return w


def population_from_buildings(frame, osm) -> np.ndarray:
    """وزن تقریبی از مساحت ساختمان‌های مسکونی؛ فقط برای توزیع نسبی."""
    w = np.zeros(frame.n_hex, dtype=float)
    for way in getattr(osm, "ways", []):
        if way["tags"].get("building") not in RESIDENTIAL_BUILDINGS:
            continue
        coords = osm.way_coords(way)
        if len(coords) < 4:
            continue
        try:
            area = polygons_area(polygons_to_xy([[[tuple(p) for p in coords]]], frame.proj))
        except Exception:
            continue
        lon, lat = float(coords[:, 0].mean()), float(coords[:, 1].mean())
        idx = int(frame.hex_index([lon], [lat])[0])
        if idx >= 0:
            w[idx] += max(area, 1.0)
    return w


def population_weights(frame, osm, override: dict | None = None,
                       points: list | None = None) -> tuple[np.ndarray, list[str]]:
    warnings: list[str] = []
    w = np.zeros(frame.n_hex, dtype=float)
    source = None
    if override:
        lut = {hex_id: i for i, hex_id in enumerate(frame.hex_ids)}
        for hex_id, value in override.items():
            i = lut.get(hex_id)
            if i is not None and value is not None and float(value) > 0:
                w[i] += float(value)
        if w.sum() > 0:
            source = "admin_population"
    if source is None and points:
        w = population_from_points(frame, points)
        if w.sum() > 0:
            source = "population_points"
    if source is None and osm is not None:
        w = population_from_buildings(frame, osm)
        if w.sum() > 0:
            source = "osm_residential_area"
            warnings.append("population_from_osm_buildings_proxy")
    if source is None:
        w = np.ones(frame.n_hex, dtype=float)
        source = "uniform"
        warnings.append("population_weights_uniform")
    frame.cfg.setdefault("_population_source", {})["weights"] = source
    return _normalize(w), warnings


__all__ = ["population_weights", "population_from_points", "population_from_buildings"]
