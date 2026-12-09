"""Sentinel-2 L2A از STAC سیاره‌ای (Microsoft Planetary Computer) → نمونه پیکسلی NDVI میانه.

نیازمند `pip install neighborscope[rs]` (rasterio). اگر نصب نباشد SourceUnavailable می‌دهد و
N1 با null_reason=source_unavailable سکوت می‌کند (نه عدد فرضی).
"""
from __future__ import annotations

import numpy as np

from .base import HttpConnector, SourceUnavailable

CLOUD_SCL = {0, 1, 3, 8, 9, 10, 11}   # no-data، اشباع، سایه ابر، ابر، سیروس، برف


class SentinelNDVIConnector(HttpConnector):
    source_id = "sentinel"
    source_version = "s2-l2a-pc-stac-1"

    def fetch(self, bbox, year: int, cfg: dict, stride: int = 1):
        try:
            import rasterio
            from rasterio.warp import transform, transform_bounds
            from rasterio.windows import from_bounds
            from rasterio.enums import Resampling
        except Exception as e:  # pragma: no cover
            raise SourceUnavailable("rasterio نصب نیست (pip install neighborscope[rs])") from e
        months = cfg["months"]
        body = {"collections": [cfg["collection"]], "bbox": list(bbox),
                "datetime": f"{year}-{min(months):02d}-01T00:00:00Z/{year}-{max(months):02d}-30T23:59:59Z",
                "query": {"eo:cloud_cover": {"lt": cfg["cloud_max_pct"]}}, "limit": 50}
        items = self._request("POST", cfg["stac_url"] + "/search", json=body).json()["features"]
        if not items:
            raise SourceUnavailable("هیچ صحنه Sentinel-2 کم‌ابر در فصل رشد پیدا نشد")
        # فقط یک کاشی MGRS تا شبکه پیکسل‌ها یکسان باشد
        tiles = {}
        for it in items:
            tiles.setdefault(it["properties"].get("s2:mgrs_tile"), []).append(it)
        tile, its = max(tiles.items(), key=lambda kv: len(kv[1]))
        its = sorted(its, key=lambda i: i["properties"]["eo:cloud_cover"])[: cfg["max_scenes"]]

        def sign(href):
            return self._request("GET", cfg["sign_url"], params={"href": href}).json()["href"]

        stack, ids, grid = [], [], None
        for it in its:
            a = it["assets"]
            off = -1000 if str(it["properties"].get("s2:processing_baseline", "00")) >= "04.00" else 0
            with rasterio.open(sign(a["B04"]["href"])) as red_src:
                b = transform_bounds("EPSG:4326", red_src.crs, *bbox)
                win = from_bounds(*b, transform=red_src.transform).round_offsets().round_lengths()
                red = red_src.read(1, window=win).astype(float)
                tr = red_src.window_transform(win)
                crs = red_src.crs
            with rasterio.open(sign(a["B08"]["href"])) as nir_src:
                nir = nir_src.read(1, window=win).astype(float)
            with rasterio.open(sign(a["SCL"]["href"])) as scl_src:
                b2 = transform_bounds("EPSG:4326", scl_src.crs, *bbox)
                w2 = from_bounds(*b2, transform=scl_src.transform)
                scl = scl_src.read(1, window=w2, out_shape=red.shape, resampling=Resampling.nearest)
            red = (red + off) / 10000.0
            nir = (nir + off) / 10000.0
            with np.errstate(invalid="ignore", divide="ignore"):
                ndvi = (nir - red) / (nir + red)
            bad = np.isin(scl, list(CLOUD_SCL)) | ~np.isfinite(ndvi)
            ndvi[bad] = np.nan
            stack.append(ndvi)
            ids.append(it["id"])
            grid = (tr, crs, red.shape)
        arr = np.stack(stack)
        valid_count = np.sum(np.isfinite(arr), axis=0)
        with np.errstate(all="ignore"):
            med = np.nanmedian(arr, axis=0)
        tr, crs, shape = grid
        rows, cols = np.mgrid[0:shape[0]:stride, 0:shape[1]:stride]
        xs = tr.c + (cols + 0.5) * tr.a
        ys = tr.f + (rows + 0.5) * tr.e
        lon, lat = transform(crs, "EPSG:4326", xs.ravel().tolist(), ys.ravel().tolist())
        m = med[rows, cols].ravel()
        vc = valid_count[rows, cols].ravel()
        payload = {"lon": lon, "lat": lat, "ndvi": [None if not np.isfinite(v) else round(float(v), 4) for v in m],
                   "valid_scenes": vc.astype(int).tolist(), "scene_ids": ids, "tile": tile,
                   "year": year, "n_scenes": len(ids)}
        from .base import utcnow
        return self.batch(payload, {"scene_ids": ids, "bbox": bbox}, utcnow(),
                          [] if len(ids) >= cfg["min_valid_scenes"] else ["few_scenes"])
