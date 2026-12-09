"""Ookla Speedtest Open Data (کاشیهای zoom 16، فصلی) از S3 عمومی با duckdb (neighborscope[ookla])."""
from __future__ import annotations

import math

from .base import HttpConnector, SourceUnavailable, utcnow

Z = 16


def lonlat_to_tile(lon: float, lat: float, z: int = Z):
    n = 2 ** z
    x = int((lon + 180.0) / 360.0 * n)
    lr = math.radians(lat)
    y = int((1.0 - math.asinh(math.tan(lr)) / math.pi) / 2.0 * n)
    return x, y


def tile_to_quadkey(x: int, y: int, z: int = Z) -> str:
    qk = []
    for i in range(z, 0, -1):
        d, m = 0, 1 << (i - 1)
        if x & m:
            d += 1
        if y & m:
            d += 2
        qk.append(str(d))
    return "".join(qk)


def quadkey_center(qk: str):
    x = y = 0
    z = len(qk)
    for i, ch in enumerate(qk):
        m = 1 << (z - i - 1)
        d = int(ch)
        if d & 1:
            x |= m
        if d & 2:
            y |= m
    n = 2 ** z
    lon = (x + 0.5) / n * 360.0 - 180.0
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 0.5) / n))))
    return lon, lat


def bbox_quadkeys(bbox) -> list[str]:
    w, s, e, n = bbox
    x0, y1 = lonlat_to_tile(w, s)
    x1, y0 = lonlat_to_tile(e, n)
    return [tile_to_quadkey(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]


def ookla_period(period: str, lag_quarters: int):
    y, q = int(period[:4]), int(period[-1])
    idx = y * 4 + (q - 1) - lag_quarters
    return idx // 4, idx % 4 + 1


class OoklaConnector(HttpConnector):
    source_id = "ookla"
    source_version = "ookla-open-data-parquet-v1"

    def fetch(self, bbox, period: str, cfg: dict):
        qks = bbox_quadkeys(bbox)
        year, quarter = ookla_period(period, cfg.get("lag_quarters", 2))
        kind = cfg.get("kind", "mobile")
        url = (f"s3://ookla-open-data/parquet/performance/type={kind}/year={year}/"
               f"quarter={quarter}/*.parquet")

        def fetch():
            try:
                import duckdb
            except Exception as e:  # pragma: no cover
                raise SourceUnavailable("duckdb نصب نیست (pip install neighborscope[ookla])") from e
            con = duckdb.connect()
            con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';")
            ph = ",".join(["?"] * len(qks))
            sql = ("SELECT quadkey, avg_d_kbps, avg_u_kbps, avg_lat_ms, tests, devices FROM read_parquet('"
                   + url + "') WHERE quadkey IN (" + ph + ")")
            rows = con.execute(sql, qks).fetchall()
            return [list(r) for r in rows]

        rows, retrieved, _ = self._cached("ookla|" + url + "|" + ",".join(qks[:3]) + str(len(qks)), fetch)
        tiles = []
        for qk, d, u, lat_ms, tests, dev in sorted(rows):
            lon, lat = quadkey_center(qk)
            tiles.append({"quadkey": qk, "lon": lon, "lat": lat, "avg_d_kbps": d, "avg_u_kbps": u,
                          "avg_lat_ms": lat_ms, "tests": tests, "devices": dev})
        flags = ["crowdsourced_test_bias"]
        if not tiles:
            flags.append("no_ookla_tiles")
        return self.batch({"tiles": tiles, "year": year, "quarter": quarter, "kind": kind},
                          {"url": url, "rows": rows}, retrieved or utcnow(), flags)
