"""قاب مکانی یک تحلیل: مرز، هگزها، گراف پیاده، وزن جمعیت و ابزار دسترسی."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .geo import (LocalProjection, bbox_lonlat, centroid_lonlat, geojson_polygons, hex_area,
                  hex_grid, points_in_polygons, polygons_area, polygons_to_xy, xy_to_axial)
from .network import NodeIndex, build_walk_graph, distances_from_sources
from .population import population_weights

try:  # اختیاری
    import h3  # type: ignore
except Exception:  # pragma: no cover
    h3 = None


@dataclass
class SpatialFrame:
    proj: LocalProjection
    polys: list
    polys_xy: list
    area_m2: float
    edge_m: float
    hex_q: np.ndarray
    hex_r: np.ndarray
    hex_x: np.ndarray
    hex_y: np.ndarray
    hex_lon: np.ndarray
    hex_lat: np.ndarray
    hex_ids: list
    h3_ids: list | None
    G: object = None
    node_index: object = None
    hex_node: np.ndarray | None = None
    hex_snap_m: np.ndarray | None = None
    pop_w: np.ndarray | None = None
    warnings: list = field(default_factory=list)
    cfg: dict = field(default_factory=dict)

    @property
    def n_hex(self) -> int:
        return len(self.hex_ids)

    def hex_index(self, lon, lat) -> np.ndarray:
        """شماره هگز برای هر نقطه داخل محله؛ ۱- برای بیرون."""
        x, y = self.proj.fwd(lon, lat)
        q, r = xy_to_axial(x, y, self.edge_m)
        lut = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(self.hex_q, self.hex_r))}
        return np.asarray([lut.get((int(a), int(b)), -1) for a, b in zip(q, r)], dtype=int)

    def inside(self, lon, lat) -> np.ndarray:
        x, y = self.proj.fwd(lon, lat)
        return points_in_polygons(x, y, self.polys_xy)

    def walk_minutes_to(self, points: list, cutoff_min: float = 60.0) -> np.ndarray:
        """دقیقه پیاده شبکه‌ای از مرکز هر هگز تا نزدیک‌ترین نقطه؛ inf یعنی در دسترس نیست."""
        wcfg = self.cfg["walk"]
        mpm = wcfg["speed_kmh"] * 1000 / 60.0
        out = np.full(self.n_hex, np.inf)
        if not points or self.G is None or self.G.number_of_nodes() == 0:
            return out
        lon = np.asarray([p["lon"] for p in points])
        lat = np.asarray([p["lat"] for p in points])
        px, py = self.proj.fwd(lon, lat)
        nodes, off = self.node_index.nearest(px, py)
        ok = off <= wcfg["max_snap_m"]
        d = distances_from_sources(self.G, nodes[ok], off[ok], cutoff_m=cutoff_min * mpm)
        for i in range(self.n_hex):
            if self.hex_snap_m[i] > wcfg["max_snap_m"]:
                continue
            v = d.get(self.hex_node[i].item() if hasattr(self.hex_node[i], "item") else self.hex_node[i])
            if v is not None:
                out[i] = (v + self.hex_snap_m[i]) / mpm
        return out

    def unconnected_share(self) -> float:
        if self.hex_snap_m is None:
            return 1.0
        return float(np.mean(self.hex_snap_m > self.cfg["walk"]["max_snap_m"]))


def build_frame(boundary_geojson: dict, osm, cfg: dict, population_override: dict | None = None,
                population_points: list | None = None):
    polys = geojson_polygons(boundary_geojson)
    lon0, lat0 = centroid_lonlat(polys)
    proj = LocalProjection(lat0, lon0)
    polys_xy = polygons_to_xy(polys, proj)
    area = polygons_area(polys_xy)
    s = float(cfg["city"]["hex_edge_m"])
    q, r, x, y = hex_grid(polys_xy, s)
    lon, lat = proj.inv(x, y)
    ids = [f"hx_{a}_{b}" for a, b in zip(q, r)]
    h3_ids = None
    if h3 is not None:
        res = int(cfg["city"].get("h3_resolution", 9))
        h3_ids = [h3.latlng_to_cell(float(b), float(a), res) for a, b in zip(lon, lat)]
    fr = SpatialFrame(proj=proj, polys=polys, polys_xy=polys_xy, area_m2=area, edge_m=s,
                      hex_q=q, hex_r=r, hex_x=x, hex_y=y, hex_lon=lon, hex_lat=lat,
                      hex_ids=ids, h3_ids=h3_ids, cfg=cfg)
    if osm is not None:
        fr.G = build_walk_graph(osm, proj)
        if fr.G.number_of_nodes() > 0:
            fr.node_index = NodeIndex(fr.G)
            fr.hex_node, fr.hex_snap_m = fr.node_index.nearest(x, y)
        else:
            fr.warnings.append("walk_network_empty")
        fr.pop_w, pw = population_weights(fr, osm, population_override, population_points)
        fr.warnings.extend(pw)
    else:
        fr.pop_w = np.ones(len(ids))
        if population_points:
            from .population import population_from_points
            pw = population_from_points(fr, population_points)
            if pw.sum() > 0:
                fr.pop_w = pw
        fr.warnings.append("walk_network_missing")
    if fr.unconnected_share() > 0.10:
        fr.warnings.append("many_hexes_unconnected_to_walk_network")
    return fr


__all__ = ["SpatialFrame", "build_frame", "bbox_lonlat", "hex_area"]
