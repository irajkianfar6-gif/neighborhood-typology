#!/usr/bin/env python3
"""ساخت لایهٔ مکانی محلات شهر خمین (استان مرکزی) از دادهٔ باز OpenStreetMap.

منبع نقاط محله: گره‌های `place=neighbourhood` درون مرز شهر خمین (relation/9958566).
مرز شهر: همان رابطهٔ اداری OSM که در هر اجرا از API عمومی OSM خوانده می‌شود.

چون OSM برای محلات خمین چندضلعی رسمی ندارد، هر محله یک سلول ورونوی (نزدیک‌ترین‌همسایه)
از نقطهٔ مرجع خود می‌گیرد که به مرز شهر بریده شده است: پوشش کامل، بدون هم‌پوشانی.
این هندسه **مشتق** است، نه مرز رسمی شهرداری؛ به همین دلیل در فایل خروجی
`boundary_tier=derived` و `is_proxy=true` علامت می‌خورد و گزتیر برنامه آن را
پروکسی می‌شناسد (شاخص سرانه/تراکم روی آن پذیرفته نمی‌شود).

اجرا:  python3 scripts/build_khomein_neighborhoods.py
پیش‌نیاز: shapely و pyproj (نصب محلی؛ به وابستگی‌های برنامه اضافه نمی‌شود)
"""

from __future__ import annotations

import json
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

import numpy as np
from pyproj import Transformer
from shapely import transform
from shapely.geometry import MultiPoint, MultiPolygon, Point, Polygon, mapping
from shapely.ops import voronoi_diagram

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "mahalat" / "محلات شهر خمین.geojson"
CITY_RELATION = 9958566
USER_AGENT = "ara-city-onboard/1 (khomin neighborhood layer)"
EXTRACTION_DATE = date.today().isoformat()

# گره‌های place=neighbourhood داخل مرز شهر خمین (OSM, 2026-12).
# نام و مختصات از برچسب‌های OSM می‌آید؛ ترتیب پایدار است تا خروجی بازتولیدپذیر بماند.
NEIGHBORHOOD_NODES: list[tuple[int, str, float, float]] = [
    (11517412860, "عباس آباد", 33.6554237, 50.0732802),
    (11517412861, "پارک جنگلی", 33.6307629, 50.0826895),
    (11517412862, "بوجه", 33.6283867, 50.0857258),
    (11517412863, "شهرک بنیاد", 33.6348184, 50.0929141),
    (11517412864, "شاهین", 33.6399635, 50.0910365),
    (11517412865, "محسن آباد", 33.6525122, 50.0865412),
    (11517412866, "باغ لنگه", 33.6419553, 50.0636351),
    (11517412867, "گوشه عظیم", 33.6379716, 50.066843),
    (11517412868, "احمد آباد", 33.6313078, 50.0680447),
    (11517441169, "دمبره", 33.6350953, 50.0751579),
    (11517441170, "گوشه", 33.6376411, 50.0628841),
    (11517441171, "فیروز آباد", 33.632746, 50.0579488),
    (11517441172, "پایین پرند", 33.6549592, 50.085876),
    (11517441173, "شهرک صنعتی", 33.6354169, 50.1011109),
    (11517441174, "کوی بهاران", 33.6352204, 50.0962615),
    (11517441175, "کوی فرهنگیان", 33.6252868, 50.0883007),
    (11517441176, "شهرک معلم", 33.6253403, 50.1040506),
    (11517460283, "شهریار", 33.6359529, 50.0796747),
    (11517460284, "بازار", 33.6411648, 50.0776792),
    (11517466674, "باغ شهربانی", 33.6385522, 50.0725078),
    (11517507710, "نخ طلا", 33.6299232, 50.1028705),
    (11517507711, "شهرک جانبازان", 33.6259746, 50.1081383),
    (11517507712, "شهرک نیروی انتظامی", 33.6278775, 50.1074088),
]

DATA_QUALITY_NOTE = (
    "مرز مشتق (ورونوی از نقطهٔ مرجع محله در OSM، بریده‌شده به مرز شهر خمین)؛ "
    "مرز رسمی شهرداری خمین نیست و برای شاخص‌های سرانه، تراکم و مساحت‌مبنا پذیرفته نمی‌شود."
)


def fetch_city_polygon() -> Polygon | MultiPolygon:
    url = f"https://api.openstreetmap.org/api/0.6/relation/{CITY_RELATION}/full"
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    root = ET.fromstring(urllib.request.urlopen(request, timeout=90).read())
    nodes: dict[str, tuple[float, float]] = {}
    ways: dict[str, list[str]] = {}
    relation_members: list[tuple[str, str]] = []
    for element in root:
        if element.tag == "node":
            nodes[element.get("id")] = (float(element.get("lon")), float(element.get("lat")))
        elif element.tag == "way":
            ways[element.get("id")] = [nd.get("ref") for nd in element.findall("nd")]
        elif element.tag == "relation":
            relation_members = [
                (member.get("type"), member.get("ref"))
                for member in element.findall("member")
                if member.get("role") in (None, "", "outer")
            ]

    segments = [[nodes[ref] for ref in ways[way_id] if ref in nodes] for kind, way_id in relation_members if kind == "way" and way_id in ways]
    rings: list[list[tuple[float, float]]] = []
    while segments:
        ring = list(segments.pop(0))
        merged = True
        while segments and ring[0] != ring[-1] and merged:
            merged = False
            for index, segment in enumerate(segments):
                if segment[0] == ring[-1]:
                    ring += segment[1:]
                elif segment[-1] == ring[-1]:
                    ring += list(reversed(segment))[1:]
                elif segment[-1] == ring[0]:
                    ring = list(segment[:-1]) + ring
                elif segment[0] == ring[0]:
                    ring = list(reversed(segment))[:-1] + ring
                else:
                    continue
                segments.pop(index)
                merged = True
                break
        if len(ring) >= 4 and ring[0] == ring[-1]:
            rings.append(ring)

    polygons = [Polygon(ring) for ring in rings]
    return polygons[0] if len(polygons) == 1 else MultiPolygon(polygons)


def rounded(geometry, digits: int = 6):
    def round_coords(value):
        if isinstance(value, (int, float)):
            return round(value, digits)
        return [round_coords(item) for item in value]

    data = mapping(geometry)
    data["coordinates"] = round_coords(data["coordinates"])
    return dict(data)


def main() -> None:
    city = fetch_city_polygon()
    points = [(lng, lat) for _, _, lat, lng in NEIGHBORHOOD_NODES]
    outside = [
        (node_id, name)
        for (node_id, name, lat, lng) in NEIGHBORHOOD_NODES
        if not city.buffer(1e-6).contains(Point(lng, lat))
    ]
    if outside:
        raise SystemExit(f"نقاط بیرون از مرز شهر: {outside}")

    cells = voronoi_diagram(MultiPoint(points), envelope=city.envelope, edges=False)
    to_metric = Transformer.from_crs("EPSG:4326", "EPSG:32639", always_xy=True).transform

    def metric_area(geometry) -> float:
        projected = transform(geometry, lambda coords: np.column_stack(to_metric(coords[:, 0], coords[:, 1])))
        return projected.area

    features = []
    covered = None
    for node_id, name, lat, lng in NEIGHBORHOOD_NODES:
        point = Point(lng, lat)
        cell = next((polygon for polygon in cells.geoms if polygon.buffer(1e-9).contains(point)), None)
        if cell is None:
            raise SystemExit(f"سلول ورونوی برای «{name}» پیدا نشد")
        geometry = cell.intersection(city)
        if geometry.is_empty:
            raise SystemExit(f"سلول «{name}» پس از برش خالی شد")
        covered = geometry if covered is None else covered.union(geometry)
        area_km2 = round(metric_area(geometry) / 1e6, 4)
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "name_fa": name,
                    "city_fa": "خمین",
                    "province_fa": "استان مرکزی",
                    "feature_level": "mahalleh",
                    "source": "OpenStreetMap",
                    "boundary_source": (
                        f"OSM place=neighbourhood node/{node_id} · "
                        f"Voronoi clipped to OSM city boundary relation/{CITY_RELATION}"
                    ),
                    "boundary_tier": "derived",
                    "is_proxy": True,
                    "confidence": "derived_voronoi",
                    "extraction_date": EXTRACTION_DATE,
                    "osm_id": node_id,
                    "point_osm_id": node_id,
                    "centroid_lat": lat,
                    "centroid_lon": lng,
                    "area_km2": area_km2,
                    "license": "ODbL-1.0",
                    "data_quality_note": DATA_QUALITY_NOTE,
                },
                "geometry": rounded(geometry),
            }
        )

    coverage = covered.area / city.area if covered is not None else 0
    if coverage < 0.999:
        raise SystemExit(f"پوشش سلول‌ها کامل نیست: {coverage:.4f}")

    collection = {
        "type": "FeatureCollection",
        "name": "Khomein_Neighborhoods_Derived",
        "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
        "metadata": {
            "city_fa": "خمین",
            "province_fa": "استان مرکزی",
            "boundary_tier": "derived",
            "is_proxy": True,
            "source": "OpenStreetMap",
            "city_boundary": f"OSM relation/{CITY_RELATION}",
            "method": "Voronoi partition of OSM place=neighbourhood nodes, clipped to the city boundary",
            "extraction_date": EXTRACTION_DATE,
            "coverage_ratio": round(coverage, 6),
            "data_quality_note": DATA_QUALITY_NOTE,
        },
        "features": features,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(collection, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(json.dumps({"output": str(OUT.relative_to(ROOT)), "features": len(features), "coverage": round(coverage, 6)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
