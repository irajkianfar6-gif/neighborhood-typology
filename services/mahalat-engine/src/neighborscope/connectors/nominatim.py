"""تثبیت مکان: نام محله → مرزهای پیشنهادی (Nominatim/OSM).

سیاست استفاده Nominatim: حداکثر ۱ درخواست در ثانیه، User-Agent معتبر، کش. برای بهره‌برداری
انبوه mirror داخلی لازم است. مرز OSM همیشه مرز رسمی شهرداری نیست؛ boundary_confidence این را
صریح نشان می‌دهد و کاربر باید مرز را تأیید یا جایگزین کند.
"""
from __future__ import annotations

import time

from .base import HttpConnector

PLACE_CONF = {"neighbourhood": 0.7, "suburb": 0.7, "quarter": 0.7, "city_district": 0.6,
              "borough": 0.6, "administrative": 0.6, "residential": 0.4}


class NominatimConnector(HttpConnector):
    source_id = "nominatim"
    source_version = "nominatim-api-v1"
    url = "https://nominatim.openstreetmap.org/search"

    def resolve(self, query: str, city: str | None = None, country: str = "ir", limit: int = 6):
        q = f"{query}, {city}" if city else query
        params = {"q": q, "format": "jsonv2", "polygon_geojson": 1, "limit": limit,
                  "countrycodes": country, "accept-language": "fa", "addressdetails": 1}

        def fetch():
            time.sleep(1.0)
            return self._request("GET", self.url, params=params).json()

        data, retrieved, _ = self._cached("search|" + q + "|" + country, fetch)
        out = []
        for c in data:
            gj = c.get("geojson") or {}
            has_poly = gj.get("type") in ("Polygon", "MultiPolygon")
            kind = c.get("addresstype") or c.get("type")
            conf = PLACE_CONF.get(kind, 0.35) if has_poly else 0.0
            out.append({"display_name": c.get("display_name"), "osm_type": c.get("osm_type"),
                        "osm_id": c.get("osm_id"), "place_type": kind,
                        "lat": float(c["lat"]), "lon": float(c["lon"]),
                        "has_polygon": has_poly,
                        "geojson": gj if has_poly else None,
                        "boundary_source": "osm_nominatim",
                        "boundary_confidence": conf,
                        "note_fa": None if has_poly else
                        "مرز چندضلعی ندارد؛ مرز را رسم یا فایل GeoJSON بارگذاری کنید.",
                        "retrieved_at": retrieved.isoformat()})
        out.sort(key=lambda c: -c["boundary_confidence"])
        return out
