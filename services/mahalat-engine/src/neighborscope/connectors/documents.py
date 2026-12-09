"""دریافت متن اسناد وب/PDF برای استخراج AI (صورتجلسات، بودجه، اخبار، تقویم رویداد)."""
from __future__ import annotations

import hashlib
import html
import io
import re

from .base import HttpConnector


def html_to_text(s: str) -> str:
    s = re.sub(r"(?is)<(script|style|noscript).*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</tr>|</h\d>", "\n", s)
    s = re.sub(r"(?s)<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t\u00a0]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n", s).strip()


class DocumentConnector(HttpConnector):
    source_id = "documents"
    source_version = "documents-1"

    def fetch_text(self, url: str) -> dict:
        def fetch():
            r = self._request("GET", url)
            ctype = r.headers.get("content-type", "")
            if "pdf" in ctype or url.lower().endswith(".pdf"):
                try:
                    from pypdf import PdfReader
                except Exception as e:  # pragma: no cover
                    raise RuntimeError("برای PDF کتابخانه pypdf لازم است") from e
                text = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(r.content)).pages)
                kind = "pdf"
            else:
                text = html_to_text(r.text)
                kind = "html"
            return {"text": text, "kind": kind, "content_hash": hashlib.sha256(r.content).hexdigest()}

        d, retrieved, _ = self._cached("doc|" + url, fetch)
        return {"url": url, "retrieved_at": retrieved.isoformat(), **d}
