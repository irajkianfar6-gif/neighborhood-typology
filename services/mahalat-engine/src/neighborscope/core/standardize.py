from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class StdResult:
    value: float | None
    status: str
    warnings: list[str] = field(default_factory=list)


def standardize(x: float | None, L: float | None, U: float | None, direction: str) -> StdResult:
    """x' = 100·(x−L)/(U−L) برای مثبت و 100·(U−x)/(U−L) برای منفی؛ برش به ۰ تا ۱۰۰ با هشدار."""
    w: list[str] = []
    if x is None:
        return StdResult(None, "null_no_data", w)
    if L is None or U is None:
        return StdResult(None, "null_quality_block", ["reference_bounds_missing"])
    if U <= L:
        return StdResult(None, "null_quality_block", ["reference_bounds_degenerate"])
    s = 100 * (x - L) / (U - L)
    if direction == "negative":
        s = 100 - s
    if s < 0 or s > 100:
        w.append("clipped_outside_reference_range")
        s = min(100.0, max(0.0, s))
    return StdResult(round(s, 2), "computed", w)


def standardize_interval(lo: float | None, hi: float | None, L, U, direction) -> tuple:
    """بازه مقدار خام را به مقیاس ۰ تا ۱۰۰ می‌برد (ترتیب برای جهت منفی معکوس می‌شود)."""
    if lo is None or hi is None:
        return None, None
    a = standardize(lo, L, U, direction).value
    b = standardize(hi, L, U, direction).value
    if a is None or b is None:
        return None, None
    return (min(a, b), max(a, b))
