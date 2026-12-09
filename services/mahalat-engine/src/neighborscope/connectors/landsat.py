"""Landsat 8/9 Collection 2 Level-2 (Planetary Computer STAC) → دمای سطح زمین تابستانی (°C).

ST_B10 (lwir11): LST(K) = DN × 0.00341802 + 149.0. ماسک QA_PIXEL: پرشده، ابر گسترده، ابر، سایه، برف.
نیازمند rasterio (neighborscope[rs]).
"""
from __future__ import annotations

import numpy as np

from .base import HttpConnector, SourceUnavailable, utcnow

QA_BAD_BITS = (0, 1, 3, 4, 5)


class LandsatLSTConnector(HttpConnector):
    source_id = "landsat"
    source_version = "landsat-c2-l2-pc-stac-1"

    def fetch(self, bbox, year: int, cfg: dict, stride: int = 1):
        try:
            import rasterio
            from rasterio.warp import transform, transform_bounds
            from rasterio.windows import from_bounds
        except Exception as e:  # pragma: no cover
            raise SourceUnavailable("rasterio نصب نیست (pip install neighborscope[rs])") from e
        m = cfg["months"]
        body = {"collections": [cfg["collection"]], "bbox": list(bbox),
                "datetime": f"{year}-{min(m):02d}-01T00:00:00Z/{year}-{max(m):02d}-30T23:59:59Z",
                "query": {"eo:cloud_cover": {"lt": cfg["cloud_max_pct"]},
                          "platform": {"in": ["landsat-8", "landsat-9"]}}, "limit": 50}
        items = self._request("POST", cfg["stac_url"] + "/search", json=body).json()["features"]
        if not items:
            raise SourceUnavailable("هیچ صحنه Landsat کمابر در تابستان پیدا نشد")
        groups = {}
        for it in items:
            pr = it["properties"]
            groups.setdefault((pr.get("landsat:wrs_path"), pr.get("landsat:wrs_row")), []).append(it)
        _, its = max(groups.items(), key=lambda kv: len(kv[1]))
        its = sorted(its, key=lambda i: i["properties"]["eo:cloud_cover"])[: cfg["max_scenes"]]

        def sign(href):
            return self._request("GET", cfg["sign_url"], params={"href": href}).json()["href"]

        stack, ids, grid = [], [], None
        for it in its:
            a = it["assets"]
            with rasterio.open(sign(a["lwir11"]["href"])) as src:
                b = transform_bounds("EPSG:4326", src.crs, *bbox)
                win = from_bounds(*b, transform=src.transform).round_offsets().round_lengths()
                st = src.read(1, window=win).astype(float)
                tr, crs = src.window_transform(win), src.crs
            with rasterio.open(sign(a["qa_pixel"]["href"])) as src:
                qa = src.read(1, window=win)
            bad = np.zeros(qa.shape, dtype=bool)
            for bit in QA_BAD_BITS:
                bad |= (qa >> bit) & 1 == 1
            lst = st * 0.00341802 + 149.0 - 273.15
            lst[bad | (st == 0)] = np.nan
            stack.append(lst)
            ids.append(it["id"])
            grid = (tr, crs, lst.shape)
        arr = np.stack(stack)
        vc = np.sum(np.isfinite(arr), axis=0)
        with np.errstate(all="ignore"):
            med = np.nanmedian(arr, axis=0)
        tr, crs, shape = grid
        rows, cols = np.mgrid[0:shape[0]:stride, 0:shape[1]:stride]
        xs = tr.c + (cols + 0.5) * tr.a
        ys = tr.f + (rows + 0.5) * tr.e
        lon, lat = transform(crs, "EPSG:4326", xs.ravel().tolist(), ys.ravel().tolist())
        mv = med[rows, cols].ravel()
        payload = {"lon": lon, "lat": lat,
                   "lst": [None if not np.isfinite(v) else round(float(v), 2) for v in mv],
                   "valid_scenes": vc[rows, cols].ravel().astype(int).tolist(), "scene_ids": ids,
                   "year": year, "n_scenes": len(ids)}
        return self.batch(payload, {"scene_ids": ids, "bbox": list(bbox)}, utcnow(),
                          [] if len(ids) >= cfg["min_valid_scenes"] else ["few_scenes"])
