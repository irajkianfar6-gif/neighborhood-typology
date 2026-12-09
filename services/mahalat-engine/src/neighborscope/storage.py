"""ذخیره‌سازی پیامد تحلیل‌ها در SQLite.

جدول‌ها: مشخصات شاخص، تحلیل‌ها (کارت JSON)، مشاهده‌ها، تناقض‌ها و تصمیم‌ها.
هر متد اتصال کوتاه خود را باز و می‌بندد تا در رشته‌های FastAPI امن باشد.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .core.models import utcnow


class Store:
    def __init__(self, path: str | Path = "data/outputs/neighborscope.sqlite"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.path, timeout=30)
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA foreign_keys=ON")
        return con

    def _init(self) -> None:
        with self._connect() as con:
            con.executescript(
                """
                CREATE TABLE IF NOT EXISTS specs (
                    id TEXT PRIMARY KEY,
                    spec_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS analyses (
                    analysis_id TEXT PRIMARY KEY,
                    location_id TEXT NOT NULL,
                    name_fa TEXT NOT NULL,
                    period TEXT NOT NULL,
                    status TEXT NOT NULL,
                    card_json TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS analyses_period ON analyses (period);
                CREATE INDEX IF NOT EXISTS analyses_location ON analyses (location_id, period);
                CREATE TABLE IF NOT EXISTS observations (
                    analysis_id TEXT NOT NULL,
                    observation_id TEXT NOT NULL,
                    data TEXT NOT NULL,
                    PRIMARY KEY (analysis_id, observation_id)
                );
                CREATE TABLE IF NOT EXISTS conflicts (
                    analysis_id TEXT NOT NULL,
                    data TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS decisions (
                    decision_id TEXT PRIMARY KEY,
                    analysis_id TEXT,
                    decided_at TEXT,
                    data TEXT NOT NULL
                );
                """
            )

    # ------------------------------------------------------------- مشخصات
    def save_specs(self, specs: dict) -> None:
        with self._connect() as con:
            for sid, spec in specs.items():
                dump = spec.model_dump(mode="json") if hasattr(spec, "model_dump") else spec
                con.execute(
                    "INSERT INTO specs (id, spec_json) VALUES (?, ?) "
                    "ON CONFLICT(id) DO UPDATE SET spec_json=excluded.spec_json",
                    (sid, json.dumps(dump, ensure_ascii=False)),
                )

    # ------------------------------------------------------------- تحلیل‌ها
    def save_analysis(self, analysis_id: str, hood, period: str, status: str, card: dict,
                      created_at: str | None = None) -> None:
        with self._connect() as con:
            con.execute(
                "INSERT INTO analyses (analysis_id, location_id, name_fa, period, status, card_json, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(analysis_id) DO UPDATE SET status=excluded.status, card_json=excluded.card_json",
                (analysis_id, str(hood.location_id), hood.name_fa, period, status,
                 json.dumps(card, ensure_ascii=False), created_at or utcnow().isoformat(timespec="seconds")),
            )

    def update_card(self, analysis_id: str, card: dict) -> None:
        with self._connect() as con:
            con.execute("UPDATE analyses SET card_json=? WHERE analysis_id=?",
                        (json.dumps(card, ensure_ascii=False), analysis_id))

    def save_observations(self, analysis_id: str, observations: list) -> None:
        with self._connect() as con:
            con.execute("DELETE FROM observations WHERE analysis_id=?", (analysis_id,))
            for o in observations:
                con.execute(
                    "INSERT OR REPLACE INTO observations (analysis_id, observation_id, data) VALUES (?, ?, ?)",
                    (analysis_id, str(o.observation_id), o.model_dump_json()),
                )

    def save_conflicts(self, analysis_id: str, conflicts: list) -> None:
        with self._connect() as con:
            con.execute("DELETE FROM conflicts WHERE analysis_id=?", (analysis_id,))
            for c in conflicts or []:
                con.execute("INSERT INTO conflicts (analysis_id, data) VALUES (?, ?)",
                            (analysis_id, json.dumps(c, ensure_ascii=False, default=str)))

    def get_card(self, analysis_id: str) -> dict | None:
        with self._connect() as con:
            row = con.execute("SELECT card_json FROM analyses WHERE analysis_id=?", (analysis_id,)).fetchone()
        if not row or not row[0]:
            return None
        return {"card": json.loads(row[0])}

    def list_analyses(self, limit: int = 50) -> list[dict]:
        with self._connect() as con:
            rows = con.execute(
                "SELECT analysis_id, name_fa, period, status, created_at FROM analyses "
                "ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [{"analysis_id": r[0], "name_fa": r[1], "period": r[2], "status": r[3], "created_at": r[4]}
                for r in rows]

    def cards_for_period(self, period: str) -> list[dict]:
        with self._connect() as con:
            rows = con.execute(
                "SELECT card_json FROM analyses WHERE period=? AND card_json IS NOT NULL", (period,)
            ).fetchall()
        return [json.loads(r[0]) for r in rows if r[0]]

    def previous_card(self, location_id: str, period: str) -> dict | None:
        with self._connect() as con:
            row = con.execute(
                "SELECT card_json FROM analyses WHERE location_id=? AND period<? AND card_json IS NOT NULL "
                "ORDER BY period DESC LIMIT 1", (location_id, period)
            ).fetchone()
        return json.loads(row[0]) if row and row[0] else None

    # ------------------------------------------------------------- تصمیم‌ها
    def log_decision(self, rec: dict) -> None:
        with self._connect() as con:
            con.execute(
                "INSERT OR REPLACE INTO decisions (decision_id, analysis_id, decided_at, data) VALUES (?, ?, ?, ?)",
                (rec["decision_id"], rec.get("analysis_id"), rec.get("decided_at"),
                 json.dumps(rec, ensure_ascii=False, default=str)),
            )

    def decisions(self, analysis_id: str | None = None) -> list[dict]:
        with self._connect() as con:
            if analysis_id:
                rows = con.execute("SELECT data FROM decisions WHERE analysis_id=? ORDER BY decided_at DESC",
                                   (analysis_id,)).fetchall()
            else:
                rows = con.execute("SELECT data FROM decisions ORDER BY decided_at DESC LIMIT 200").fetchall()
        return [json.loads(r[0]) for r in rows]
