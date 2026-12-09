"""OSM از طریق Overpass: شبکه معابر، POIها، ساختمان‌ها، گذرگاه‌ها و ایستگاه‌ها."""
from __future__ import annotations

from ..spatial.osm import OSMData
from .base import HttpConnector, SourceUnavailable

ENDPOINTS = ["https://overpass-api.de/api/interpreter",
             "https://overpass.kumi.systems/api/interpreter",
             "https://overpass.private.coffee/api/interpreter"]

QUERY = """[out:json][timeout:180];
(
  way["highway"]({bb});
  node["highway"~"^(bus_stop|crossing)$"]({bb});
  node["crossing"]({bb});
  node["amenity"]({bb}); way["amenity"]({bb});
  node["shop"]({bb}); way["shop"]({bb});
  node["office"]({bb}); node["craft"]({bb});
  node["healthcare"]({bb}); way["healthcare"]({bb});
  node["tourism"~"^(museum|gallery)$"]({bb}); way["tourism"~"^(museum|gallery)$"]({bb});
  node["railway"~"^(station|subway_entrance|halt|tram_stop)$"]({bb});
  node["public_transport"]({bb});
  way["building"]({bb});
  way["leisure"~"^(park|garden|playground)$"]({bb});
  node["leisure"~"^(park|garden|playground)$"]({bb});
  way["place"="square"]({bb});
  node["historic"]({bb}); way["historic"]({bb}); node["heritage"]({bb}); way["heritage"]({bb});
);
out body;
>;
out skel qt;"""


JOBS_QUERY = """[out:json][timeout:240];
(
  node["shop"]({bb}); way["shop"]({bb});
  node["office"]({bb}); way["office"]({bb});
  node["craft"]({bb});
  node["amenity"~"^(school|university|college|hospital|clinic|bank|restaurant|cafe|fast_food|pharmacy|marketplace|townhall|police|post_office|kindergarten)$"]({bb});
  way["amenity"~"^(school|university|college|hospital|clinic|bank|marketplace|townhall)$"]({bb});
  way["landuse"~"^(industrial|commercial|retail)$"]({bb});
);
out center tags;"""


def job_weight(tags: dict, weights: dict) -> float:
    """وزن پروکسی فرصت شغلی یک POI (قابل تنظیم در config؛ تغییر = نسخه جدید روش)."""
    if "office" in tags:
        return float(weights.get("office", 8))
    am = tags.get("amenity")
    if am and am in weights:
        return float(weights[am])
    lu = tags.get("landuse")
    if lu:
        return float(weights.get("landuse_" + lu, 0))
    if "craft" in tags:
        return float(weights.get("craft", 3))
    if "shop" in tags:
        return float(weights.get("shop", 2))
    return 0.0


class OverpassConnector(HttpConnector):
    source_id = "overpass"
    source_version = "overpass-api-0.7"

    def fetch(self, bbox: tuple[float, float, float, float]):
        w, s, e, n = bbox
        bb = f"{s:.6f},{w:.6f},{n:.6f},{e:.6f}"
        q = QUERY.replace("{bb}", bb)

        def fetch():
            last = None
            for ep in ENDPOINTS:
                try:
                    return self._request("POST", ep, data={"data": q}).json()
                except SourceUnavailable as ex:
                    last = ex
            raise SourceUnavailable(f"همه endpointهای Overpass شکست خوردند: {last}")

        raw, retrieved, _ = self._cached("q|" + q, fetch)
        osm = OSMData.from_overpass(raw)
        flags = []
        if len(osm.pois) < 50:
            flags.append("osm_sparse_poi_coverage")
        if raw.get("remark"):
            flags.append("overpass_remark_" + str(raw["remark"])[:40].replace(" ", "_"))
        return self.batch(osm, raw, retrieved, flags)

    def fetch_jobs(self, bbox, weights: dict):
        """POIهای پروکسی اشتغال در محدوده وسیع (برای R2). فقط مرکز عناصر؛ سبک."""
        from ..core.context import SourceBatch
        from .base import sha256_json
        w, s, e, n = bbox
        bb = f"{s:.6f},{w:.6f},{n:.6f},{e:.6f}"
        q = JOBS_QUERY.replace("{bb}", bb)

        def fetch():
            last = None
            for ep in ENDPOINTS:
                try:
                    return self._request("POST", ep, data={"data": q}).json()
                except SourceUnavailable as ex:
                    last = ex
            raise SourceUnavailable(f"Overpass (jobs): {last}")

        raw, retrieved, _ = self._cached("jobs|" + q, fetch)
        pts = []
        for el in raw.get("elements", []):
            lat = el.get("lat", (el.get("center") or {}).get("lat"))
            lon = el.get("lon", (el.get("center") or {}).get("lon"))
            if lat is None or lon is None:
                continue
            wt = job_weight(el.get("tags", {}), weights)
            if wt > 0:
                pts.append([round(float(lon), 6), round(float(lat), 6), wt])
        pts.sort()
        return SourceBatch("overpass_jobs", {"points": pts}, sha256_json(raw), retrieved,
                           self.source_version, ["job_poi_weighted_proxy_not_employment_count"])
