"""تصاویر سطح خیابان Mapillary (Graph API v4) برای ممیزی بینایی. نیازمند MAPILLARY_TOKEN."""
from __future__ import annotations

import os
from datetime import datetime, timezone

from .base import HttpConnector, SourceUnavailable


class MapillaryConnector(HttpConnector):
    source_id = "mapillary"
    source_version = "graph-api-v4"
    url = "https://graph.mapillary.com/images"

    def images(self, bbox, token: str | None = None, limit: int = 2000):
        token = token or os.environ.get("MAPILLARY_TOKEN")
        if not token:
            raise SourceUnavailable("MAPILLARY_TOKEN تنظیم نشده است")
        w, s, e, n = bbox
        params = {"access_token": token, "fields": "id,computed_geometry,captured_at,thumb_1024_url",
                  "bbox": f"{w},{s},{e},{n}", "limit": limit}
        key = "img|" + params["bbox"]
        data, retrieved, _ = self._cached(key, lambda: self._request("GET", self.url, params=params).json())
        out = []
        for im in data.get("data", []):
            g = im.get("computed_geometry") or {}
            if g.get("type") != "Point":
                continue
            ts = im.get("captured_at")
            cap = None if ts is None else datetime.fromtimestamp(ts / 1000, tz=timezone.utc).date().isoformat()
            out.append({"image_id": str(im["id"]), "lon": g["coordinates"][0], "lat": g["coordinates"][1],
                        "captured_at": cap, "url": im.get("thumb_1024_url")})
        return out, retrieved


def sample_images_per_hex(images: list, frame, max_per_hex: int, max_age_years: int, now) -> list:
    """حداکثر n تصویر تازه در هر هگز (برای کنترل هزینه مدل بینایی و پوشش متوازن)."""
    if not images:
        return []
    k = frame.hex_index([i["lon"] for i in images], [i["lat"] for i in images])
    by = {}
    for im, kk in zip(images, k):
        if kk < 0:
            continue
        if im.get("captured_at") and (now.year - int(im["captured_at"][:4])) > max_age_years:
            continue
        by.setdefault(int(kk), []).append(im)
    out = []
    for kk in sorted(by):
        out.extend(sorted(by[kk], key=lambda i: i.get("captured_at") or "", reverse=True)[:max_per_hex])
    return out
