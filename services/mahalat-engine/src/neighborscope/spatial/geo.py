"""هندسه سبک بدون وابستگی به GEOS: تصویر محلی متری، نقطه‌درچندضلعی، مساحت و شبکه شش‌ضلعی.

در مقیاس محله (چند کیلومتر) خطای تصویر هم‌فاصله محلی زیر ۰٫۱٪ است.
"""
from __future__ import annotations

import math

import numpy as np

R_EARTH = 6371008.8
SQRT3 = math.sqrt(3.0)


class LocalProjection:
    def __init__(self, lat0: float, lon0: float):
        self.lat0, self.lon0 = lat0, lon0
        self.kx = R_EARTH * math.cos(math.radians(lat0)) * math.pi / 180.0
        self.ky = R_EARTH * math.pi / 180.0

    def fwd(self, lon, lat):
        lon = np.asarray(lon, dtype=float)
        lat = np.asarray(lat, dtype=float)
        return (lon - self.lon0) * self.kx, (lat - self.lat0) * self.ky

    def inv(self, x, y):
        x = np.asarray(x, dtype=float)
        y = np.asarray(y, dtype=float)
        return x / self.kx + self.lon0, y / self.ky + self.lat0


def geojson_polygons(gj: dict) -> list[list[list[tuple[float, float]]]]:
    """FeatureCollection/Feature/Polygon/MultiPolygon → [polygon[ring[(lon,lat)]]]."""
    t = gj.get("type")
    if t == "FeatureCollection":
        out = []
        for f in gj["features"]:
            out.extend(geojson_polygons(f))
        return out
    if t == "Feature":
        return geojson_polygons(gj["geometry"])
    if t == "Polygon":
        return [[[tuple(p[:2]) for p in ring] for ring in gj["coordinates"]]]
    if t == "MultiPolygon":
        return [[[tuple(p[:2]) for p in ring] for ring in poly] for poly in gj["coordinates"]]
    raise ValueError(f"هندسه مرز باید Polygon یا MultiPolygon باشد، نه {t}")


def polygons_to_xy(polys, proj: LocalProjection):
    out = []
    for poly in polys:
        rings = []
        for ring in poly:
            a = np.asarray(ring, dtype=float)
            x, y = proj.fwd(a[:, 0], a[:, 1])
            rings.append(np.column_stack([x, y]))
        out.append(rings)
    return out


def ring_area(r: np.ndarray) -> float:
    x, y = r[:, 0], r[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def polygons_area(polys_xy) -> float:
    total = 0.0
    for rings in polys_xy:
        total += abs(ring_area(rings[0])) - sum(abs(ring_area(h)) for h in rings[1:])
    return total


def points_in_polygons(xs, ys, polys_xy) -> np.ndarray:
    """ray casting زوج/فرد روی همه حلقه‌ها؛ حفره‌ها خودبه‌خود خارج می‌شوند."""
    xs = np.asarray(xs, dtype=float)
    ys = np.asarray(ys, dtype=float)
    inside_any = np.zeros(xs.shape, dtype=bool)
    for rings in polys_xy:
        inside = np.zeros(xs.shape, dtype=bool)
        for r in rings:
            x1, y1 = r[:, 0], r[:, 1]
            x2, y2 = np.roll(x1, -1), np.roll(y1, -1)
            for a, b, c, d in zip(x1, y1, x2, y2):
                if b == d:
                    continue
                cond = (b > ys) != (d > ys)
                xint = a + (ys - b) * (c - a) / (d - b)
                inside ^= cond & (xs < xint)
        inside_any |= inside
    return inside_any


def centroid_lonlat(polys) -> tuple[float, float]:
    pts = np.asarray([p for poly in polys for p in poly[0]], dtype=float)
    return float(pts[:, 0].mean()), float(pts[:, 1].mean())


def bbox_lonlat(polys, buffer_m: float = 0.0) -> tuple[float, float, float, float]:
    pts = np.asarray([p for poly in polys for ring in poly for p in ring], dtype=float)
    w, s = pts[:, 0].min(), pts[:, 1].min()
    e, n = pts[:, 0].max(), pts[:, 1].max()
    lat0 = (s + n) / 2
    dlat = buffer_m / (R_EARTH * math.pi / 180)
    dlon = buffer_m / (R_EARTH * math.cos(math.radians(lat0)) * math.pi / 180)
    return (float(w - dlon), float(s - dlat), float(e + dlon), float(n + dlat))


# ---------------- شبکه شش‌ضلعی (pointy-top, axial) ----------------

def hex_area(edge_m: float) -> float:
    return 1.5 * SQRT3 * edge_m ** 2


def hex_center(q, r, s: float):
    return s * SQRT3 * (q + r / 2.0), s * 1.5 * r


def xy_to_axial(x, y, s: float):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    qf = (SQRT3 / 3 * x - y / 3) / s
    rf = (2.0 / 3 * y) / s
    xf, zf = qf, rf
    yf = -xf - zf
    rx, ry, rz = np.round(xf), np.round(yf), np.round(zf)
    dx, dy, dz = np.abs(rx - xf), np.abs(ry - yf), np.abs(rz - zf)
    fix_x = (dx > dy) & (dx > dz)
    fix_y = ~fix_x & (dy > dz)
    rx = np.where(fix_x, -ry - rz, rx)
    rz = np.where(~fix_x & ~fix_y, -rx - ry, rz)
    return rx.astype(int), rz.astype(int)


def hex_grid(polys_xy, s: float):
    """هگزهایی که مرکزشان داخل مرز است. خروجی: (q, r, x, y)."""
    allpts = np.vstack([ring for rings in polys_xy for ring in rings])
    xmin, ymin = allpts.min(axis=0) - 2 * s
    xmax, ymax = allpts.max(axis=0) + 2 * s
    r0, r1 = int(math.floor(ymin / (1.5 * s))), int(math.ceil(ymax / (1.5 * s)))
    qs, rs = [], []
    for r in range(r0, r1 + 1):
        q0 = int(math.floor(xmin / (s * SQRT3) - r / 2.0)) - 1
        q1 = int(math.ceil(xmax / (s * SQRT3) - r / 2.0)) + 1
        for q in range(q0, q1 + 1):
            qs.append(q)
            rs.append(r)
    q = np.asarray(qs)
    r = np.asarray(rs)
    x, y = hex_center(q, r, s)
    m = points_in_polygons(x, y, polys_xy)
    if not m.any():      # مرز خیلی کوچک: یک هگز در مرکز ثقل
        c = np.vstack([rings[0] for rings in polys_xy]).mean(axis=0)
        qq, rr = xy_to_axial([c[0]], [c[1]], s)
        cx, cy = hex_center(qq, rr, s)
        return qq, rr, cx, cy
    return q[m], r[m], x[m], y[m]


# ---------------- بافر چندضلعی (offset با گوشه miter) برای تحلیل حساسیت مرز ----------------

def offset_ring(ring: np.ndarray, d: float) -> np.ndarray:
    r = ring[:-1] if np.allclose(ring[0], ring[-1]) else ring
    sgn = 1.0 if ring_area(r) > 0 else -1.0
    n = len(r)
    out = []
    for i in range(n):
        p_prev, p, p_next = r[i - 1], r[i], r[(i + 1) % n]
        e1, e2 = p - p_prev, p_next - p
        l1, l2 = float(np.hypot(*e1)) or 1.0, float(np.hypot(*e2)) or 1.0
        n1 = sgn * np.array([e1[1], -e1[0]]) / l1
        n2 = sgn * np.array([e2[1], -e2[0]]) / l2
        c = 1.0 + float(np.dot(n1, n2))
        v = n1 if c < 1e-6 else (n1 + n2) / c
        L = float(np.hypot(*v))
        if L > 3.0:
            v = v / L * 3.0
        out.append(p + d * v)
    out.append(out[0])
    return np.asarray(out)


def buffer_geojson(gj: dict, d_m: float) -> dict:
    """بافر مثبت (گسترش) یا منفی (انقباض) مرز به متر. برای d کوچک نسبت به ابعاد محله دقیق است."""
    polys = geojson_polygons(gj)
    lon0, lat0 = centroid_lonlat(polys)
    proj = LocalProjection(lat0, lon0)
    out = []
    for rings in polygons_to_xy(polys, proj):
        new = []
        for k, r in enumerate(rings):
            o = offset_ring(r, d_m if k == 0 else -d_m)
            a0, a1 = ring_area(r), ring_area(o)
            if k == 0 and (np.sign(a0) != np.sign(a1) or abs(a1) < 0.05 * abs(a0)):
                new = None
                break
            if k > 0 and np.sign(a0) != np.sign(a1):
                continue
            lon, lat = proj.inv(o[:, 0], o[:, 1])
            new.append([[round(float(a), 7), round(float(b), 7)] for a, b in zip(lon, lat)])
        if new:
            out.append(new)
    if not out:
        raise ValueError("بافر منفی کل مرز را حذف کرد")
    if len(out) == 1:
        return {"type": "Polygon", "coordinates": out[0]}
    return {"type": "MultiPolygon", "coordinates": out}
