"""پایه اتصال‌دهنده‌ها: کش محلی با hash، تلاش مجدد، User-Agent و ثبت زمان برداشت."""
from __future__ import annotations

import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from ..core.context import SourceBatch

def user_agent(email: str) -> str:
    return f"NeighborScope/0.1 (+https://github.com/neighborscope; contact: {email})"


class SourceUnavailable(RuntimeError):
    """منبع در دسترس نیست؛ شاخص‌های وابسته با null_reason=source_unavailable سکوت می‌کنند."""


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def sha256_json(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False,
                                     default=str).encode()).hexdigest()


class HttpConnector:
    source_id = "base"
    source_version = "0"

    def __init__(self, cache_dir: str | Path = "data/raw", timeout: int = 180, retries: int = 3,
                 email: str | None = None, max_cache_age_days: float | None = None):
        self.cache_dir = Path(cache_dir) / self.source_id
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.timeout = timeout
        self.retries = retries
        self.max_cache_age_days = max_cache_age_days
        self.session = requests.Session()
        self.session.headers["User-Agent"] = user_agent(
            email or os.environ.get("NSCOPE_CONTACT_EMAIL", "unset"))

    def _cached(self, key: str, fn):
        """کش بر اساس کلید درخواست؛ پاسخ خام همراه زمان برداشت ذخیره می‌شود (بازتولیدپذیری)."""
        f = self.cache_dir / f"{hashlib.sha256(key.encode()).hexdigest()[:24]}.json"
        if f.exists():
            rec = json.loads(f.read_text(encoding="utf-8"))
            age = (utcnow() - datetime.fromisoformat(rec["retrieved_at"])).days
            if self.max_cache_age_days is None or age <= self.max_cache_age_days:
                return rec["data"], datetime.fromisoformat(rec["retrieved_at"]), True
        data = fn()
        now = utcnow()
        f.write_text(json.dumps({"key": key, "retrieved_at": now.isoformat(), "data": data},
                                ensure_ascii=False), encoding="utf-8")
        return data, now, False

    def _request(self, method: str, url: str, **kw):
        last = None
        for i in range(self.retries):
            try:
                r = self.session.request(method, url, timeout=self.timeout, **kw)
                if r.status_code in (429, 502, 503, 504):
                    raise requests.HTTPError(f"HTTP {r.status_code}")
                r.raise_for_status()
                return r
            except requests.RequestException as e:   # noqa: PERF203
                last = e
                time.sleep(2 * (i + 1))
        raise SourceUnavailable(f"{self.source_id}: {last}")

    def batch(self, payload, raw, retrieved_at, flags=None) -> SourceBatch:
        return SourceBatch(source_id=self.source_id, payload=payload, input_hash=sha256_json(raw),
                           retrieved_at=retrieved_at, source_version=self.source_version,
                           quality_flags=list(flags or []))
