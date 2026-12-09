"""گراف پیاده از OSM و فاصله شبکه‌ای (دایکسترا)."""
from __future__ import annotations

import networkx as nx
import numpy as np

WALK_EXCLUDE = {"motorway", "motorway_link", "trunk", "trunk_link", "construction", "proposed",
                "raceway", "bus_guideway", "abandoned", "platform", "elevator"}
ROAD_CLASSES = {"primary", "primary_link", "secondary", "secondary_link", "tertiary",
                "tertiary_link", "residential", "unclassified", "living_street", "service"}
MAIN_ROADS = {"primary", "primary_link", "secondary", "secondary_link", "tertiary", "tertiary_link"}
FOOT_ONLY = {"footway", "pedestrian", "path", "steps", "corridor"}


def is_walkable(tags: dict) -> bool:
    hw = tags.get("highway")
    if hw is None or hw in WALK_EXCLUDE:
        return False
    if tags.get("foot") in ("no", "private") or tags.get("access") == "private" and "foot" not in tags:
        return False
    if tags.get("area") == "yes":
        return False
    return True


def build_walk_graph(osm, proj):
    G = nx.Graph()
    for wy in osm.ways:
        t = wy["tags"]
        if not is_walkable(t):
            continue
        ids = [n for n in wy["nodes"] if n in osm.nodes]
        if len(ids) < 2:
            continue
        a = np.asarray([osm.nodes[n] for n in ids])
        x, y = proj.fwd(a[:, 0], a[:, 1])
        for i, nid in enumerate(ids):
            G.add_node(nid, x=float(x[i]), y=float(y[i]))
        seg = np.hypot(np.diff(x), np.diff(y))
        for i in range(len(ids) - 1):
            if ids[i] == ids[i + 1]:
                continue
            L = float(seg[i])
            if G.has_edge(ids[i], ids[i + 1]) and G[ids[i]][ids[i + 1]]["length"] <= L:
                continue
            G.add_edge(ids[i], ids[i + 1], length=L, way=wy["id"], highway=t.get("highway"))
    if G.number_of_nodes() == 0:
        return G
    comp = max(nx.connected_components(G), key=len)
    return G.subgraph(comp).copy()


class NodeIndex:
    def __init__(self, G):
        self.ids = np.asarray(list(G.nodes()))
        self.xy = np.asarray([(G.nodes[n]["x"], G.nodes[n]["y"]) for n in self.ids], dtype=float)

    def nearest(self, xs, ys, chunk: int = 512):
        xs = np.asarray(xs, dtype=float)
        ys = np.asarray(ys, dtype=float)
        idx = np.empty(len(xs), dtype=int)
        dist = np.empty(len(xs), dtype=float)
        for s in range(0, len(xs), chunk):
            dx = xs[s:s + chunk, None] - self.xy[None, :, 0]
            dy = ys[s:s + chunk, None] - self.xy[None, :, 1]
            d2 = dx * dx + dy * dy
            k = np.argmin(d2, axis=1)
            idx[s:s + chunk] = k
            dist[s:s + chunk] = np.sqrt(d2[np.arange(len(k)), k])
        return self.ids[idx], dist


def distances_from_sources(G, src_nodes, src_offsets, cutoff_m: float) -> dict:
    """فاصله شبکه‌ای هر گره تا نزدیک‌ترین منبع، با احتساب فاصله اتصال منبع به شبکه."""
    if len(src_nodes) == 0:
        return {}
    VS = "__virtual_source__"
    H = G.copy(as_view=False)
    H.add_node(VS)
    for n, off in zip(src_nodes, src_offsets):
        n = n.item() if hasattr(n, "item") else n
        if not H.has_edge(VS, n) or H[VS][n]["length"] > off:
            H.add_edge(VS, n, length=float(off))
    d = nx.single_source_dijkstra_path_length(H, VS, cutoff=cutoff_m, weight="length")
    d.pop(VS, None)
    return d
