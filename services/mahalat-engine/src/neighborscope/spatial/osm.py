"""تبدیل پاسخ Overpass به ساختار متعارف."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

POI_KEYS = ("amenity", "shop", "leisure", "tourism", "office", "craft", "healthcare",
            "public_transport", "railway", "highway", "historic", "heritage")


@dataclass
class OSMData:
    nodes: dict = field(default_factory=dict)        # id -> (lon, lat)
    node_tags: dict = field(default_factory=dict)    # id -> tags
    ways: list = field(default_factory=list)         # {id, nodes, tags}
    pois: list = field(default_factory=list)         # {id, kind, lon, lat, tags}

    @classmethod
    def from_overpass(cls, js: dict) -> "OSMData":
        d = cls()
        for el in js.get("elements", []):
            if el["type"] == "node":
                d.nodes[el["id"]] = (el["lon"], el["lat"])
                if el.get("tags"):
                    d.node_tags[el["id"]] = el["tags"]
        for el in js.get("elements", []):
            if el["type"] == "way" and el.get("tags"):
                d.ways.append({"id": el["id"], "nodes": el.get("nodes", []), "tags": el["tags"]})
        for nid, tags in d.node_tags.items():
            if any(k in tags for k in POI_KEYS):
                lon, lat = d.nodes[nid]
                d.pois.append({"id": f"n{nid}", "lon": lon, "lat": lat, "tags": tags})
        for wy in d.ways:
            t = wy["tags"]
            if "highway" in t and not any(k in t for k in POI_KEYS if k != "highway"):
                continue
            if not any(k in t for k in POI_KEYS if k != "highway"):
                continue
            pts = [d.nodes[n] for n in wy["nodes"] if n in d.nodes]
            if not pts:
                continue
            a = np.asarray(pts)
            d.pois.append({"id": f"w{wy['id']}", "lon": float(a[:, 0].mean()),
                           "lat": float(a[:, 1].mean()), "tags": t})
        d.pois.sort(key=lambda p: p["id"])
        return d

    def select(self, rule: dict) -> list:
        """rule مانند {amenity: [school], shop: ['*']}"""
        out = []
        for p in self.pois:
            for k, vals in rule.items():
                v = p["tags"].get(k)
                if v is not None and ("*" in vals or v in vals):
                    out.append(p)
                    break
        return out

    def way_coords(self, wy) -> np.ndarray:
        return np.asarray([self.nodes[n] for n in wy["nodes"] if n in self.nodes], dtype=float)
