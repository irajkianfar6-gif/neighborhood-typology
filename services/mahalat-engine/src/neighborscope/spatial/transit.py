"""GTFS: الگوی سفر، بسامد ایستگاه و دسترسی یک‌نشستی.

ورودی payload بارگذاری GTFS: {"stops": {id: (lon, lat)}, "trips": {trip_id: route_id},
"stop_times": {trip_id: [(stop_sequence, stop_id, seconds), ...]}}.
"""
from __future__ import annotations

from functools import lru_cache

_CACHE: dict[str, dict] = {}
DEFAULT_SERVICE_HOURS = 18.0


def t2s(value) -> int:
    """«07:30:00» → ثانیه. مقدار نادرست خطا می‌دهد تا سکوت رخ ندهد."""
    parts = str(value).strip().split(":")
    if len(parts) == 3:
        h, m, s = (int(p) for p in parts)
        return h * 3600 + m * 60 + s
    if len(parts) == 2:
        h, m = (int(p) for p in parts)
        return h * 3600 + m * 60
    raise ValueError(f"زمان GTFS نامعتبر: {value!r}")


def _build(payload: dict) -> dict:
    trips = payload.get("trips") or {}
    stop_times = payload.get("stop_times") or {}
    patterns = []
    for trip_id, rows in stop_times.items():
        if not rows:
            continue
        ordered = sorted(rows, key=lambda r: r[0])
        patterns.append({
            "trip_id": trip_id,
            "route": trips.get(trip_id),
            "stops": [r[1] for r in ordered],
            "times": [int(r[2]) for r in ordered],
        })
    departures: dict[str, list[int]] = {}
    for p in patterns:
        for stop, t in zip(p["stops"], p["times"]):
            departures.setdefault(stop, []).append(t)
    span_s = DEFAULT_SERVICE_HOURS * 3600
    all_times = [t for ts in departures.values() for t in ts]
    if all_times:
        observed = max(all_times) - min(all_times)
        if observed > 3600:
            span_s = float(observed)
    freq = {stop: round(len(ts) / (span_s / 3600.0), 2) for stop, ts in departures.items()}
    return {"patterns": patterns, "frequency": freq, "span_hours": round(span_s / 3600.0, 2)}


def gtfs_patterns_cached(gt, cfg: dict | None = None) -> dict:
    key = getattr(gt, "input_hash", "") or str(id(gt))
    if key not in _CACHE:
        _CACHE.clear()
        _CACHE[key] = _build(gt.payload)
    return _CACHE[key]


def stop_frequency(patterns: dict) -> dict[str, float]:
    return dict(patterns.get("frequency") or {})


def one_seat_reach(patterns: dict, origins: dict[str, float], budget_s: float,
                   max_wait_s: float) -> dict[str, float]:
    """کمینه زمان از مبدأ تا هر ایستگاه با یک وسیله؛ origins: {stop_id: ثانیه پیاده}.

    زمان انتظار نیمی از بیشینه انتظار فرض می‌شود و در هشدارهای کارت ثبت نمی‌شود؛
    ورودی max_wait_s سقف انتظار است.
    """
    wait = max(0.0, float(max_wait_s)) / 2.0
    best: dict[str, float] = {}
    for p in patterns.get("patterns") or []:
        stops, times = p["stops"], p["times"]
        for i, stop in enumerate(stops):
            if stop not in origins:
                continue
            base = float(origins[stop]) + wait
            if base > budget_s:
                continue
            for j in range(i + 1, len(stops)):
                total = base + (times[j] - times[i])
                if total > budget_s:
                    break
                target = stops[j]
                if target not in best or total < best[target]:
                    best[target] = total
    return best


__all__ = ["t2s", "gtfs_patterns_cached", "stop_frequency", "one_seat_reach"]
