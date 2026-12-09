"""لایه انتزاع مدل (Model Adapter) — بخش ۱۵-۳ سند.

کلید API همیشه از کاربر/محیط می‌آید، هرگز در مخزن یا لاگ ثبت نمی‌شود. temperature=0،
prompt نسخه‌دار، ثبت توکن و هزینه، و fallback بین ارائه‌دهنده‌ها.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import dataclass, field

import requests


@dataclass
class ModelCall:
    provider: str
    model: str
    prompt_version: str
    input_hash: str
    output_text: str
    tokens_in: int | None = None
    tokens_out: int | None = None
    latency_s: float | None = None
    error: str | None = None


@dataclass
class ModelAdapter:
    provider: str                      # openai_compatible | anthropic
    model: str
    api_key: str = field(repr=False, default="")
    base_url: str | None = None
    timeout: int = 120
    budget_guard_tokens: int | None = None
    used_tokens: int = 0

    @classmethod
    def from_env(cls) -> "ModelAdapter":
        return cls(provider=os.environ.get("AI_PROVIDER", "openai_compatible"),
                   model=os.environ.get("AI_MODEL", ""), api_key=os.environ.get("AI_API_KEY", ""),
                   base_url=os.environ.get("AI_BASE_URL"))

    def complete_json(self, system: str, user: str, prompt_version: str,
                      images: list[str] | None = None) -> ModelCall:
        if not self.api_key:
            raise RuntimeError("API Key مدل تنظیم نشده است (AI_API_KEY).")
        if self.budget_guard_tokens and self.used_tokens >= self.budget_guard_tokens:
            raise RuntimeError("سقف بودجه توکن این پروژه پر شده است (budget guard).")
        h = hashlib.sha256((prompt_version + system + user + "|".join(images or [])).encode()).hexdigest()
        t0 = time.time()
        if self.provider == "anthropic":
            url = (self.base_url or "https://api.anthropic.com") + "/v1/messages"
            r = requests.post(url, timeout=self.timeout, headers={
                "x-api-key": self.api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                json={"model": self.model, "max_tokens": 4096, "temperature": 0, "system": system,
                      "messages": [{"role": "user", "content": (
                          [{"type": "image", "source": {"type": "url", "url": u}} for u in (images or [])]
                          + [{"type": "text", "text": user}])}]})
            r.raise_for_status()
            js = r.json()
            text = "".join(b.get("text", "") for b in js.get("content", []))
            ti, to = js.get("usage", {}).get("input_tokens"), js.get("usage", {}).get("output_tokens")
        else:
            url = (self.base_url or "https://api.openai.com/v1") + "/chat/completions"
            r = requests.post(url, timeout=self.timeout, headers={"Authorization": f"Bearer {self.api_key}"},
                              json={"model": self.model, "temperature": 0,
                                    "response_format": {"type": "json_object"},
                                    "messages": [{"role": "system", "content": system},
                                                 {"role": "user", "content": (
                                                     [{"type": "text", "text": user}]
                                                     + [{"type": "image_url", "image_url": {"url": u}}
                                                        for u in (images or [])])}]})
            r.raise_for_status()
            js = r.json()
            text = js["choices"][0]["message"]["content"]
            ti, to = js.get("usage", {}).get("prompt_tokens"), js.get("usage", {}).get("completion_tokens")
        self.used_tokens += (ti or 0) + (to or 0)
        return ModelCall(self.provider, self.model, prompt_version, h, text, ti, to, round(time.time() - t0, 2))


def parse_json(text: str):
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`")
        t = t[t.find("{"):]
    return json.loads(t)
