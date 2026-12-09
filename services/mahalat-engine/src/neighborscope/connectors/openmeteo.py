"""کیفیت هوا: مدل CAMS از طریق API رایگان Open-Meteo (بدون کلید).

این داده «مدل‌شده» با تفکیک مکانی درشت است و فقط زمینه منطقه‌ای را نشان می‌دهد.
"""
from __future__ import annotations

from .base import HttpConnector


class OpenMeteoAQConnector(HttpConnector):
    source_id = "openmeteo"
    source_version = "air-quality-api-v1"
    url = "https://air-quality-api.open-meteo.com/v1/air-quality"

    def fetch(self, lat: float, lon: float, window_days: int = 92):
        params = {"latitude": round(lat, 3), "longitude": round(lon, 3), "hourly": "pm2_5",
                  "past_days": min(int(window_days), 92), "forecast_days": 0,
                  "timezone": "Asia/Tehran", "domains": "cams_global"}
        key = "aq|" + "|".join(f"{k}={v}" for k, v in sorted(params.items()))
        raw, retrieved, _ = self._cached(key, lambda: self._request("GET", self.url,
                                                                    params=params).json())
        payload = {"lat": raw.get("latitude"), "lon": raw.get("longitude"),
                   "times": raw.get("hourly", {}).get("time", []),
                   "pm2_5": raw.get("hourly", {}).get("pm2_5", []),
                   "model": "CAMS global (Open-Meteo)"}
        return self.batch(payload, raw, retrieved, ["coarse_model_resolution_cams_global"])
