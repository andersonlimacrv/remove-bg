"""Banco SQLite local: jobs, itens, eventos (SSE) e configurações."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tool TEXT NOT NULL,
    params_json TEXT NOT NULL DEFAULT '{}',
    keep_in_inbox INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'queued',
    total_items INTEGER NOT NULL DEFAULT 0,
    succeeded INTEGER NOT NULL DEFAULT 0,
    failed INTEGER NOT NULL DEFAULT 0,
    cancelled INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    cancel_requested INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS job_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    tool TEXT NOT NULL,
    input_name TEXT NOT NULL,
    input_path TEXT NOT NULL,
    original_path TEXT,
    output_path TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    step TEXT,
    step_index INTEGER NOT NULL DEFAULT 0,
    step_total INTEGER NOT NULL DEFAULT 0,
    steps_json TEXT NOT NULL DEFAULT '[]',
    progress REAL,
    attempts INTEGER NOT NULL DEFAULT 0,
    worker_pid INTEGER,
    metrics_json TEXT,
    error TEXT,
    created_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    duration_ms INTEGER,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_job_items_job ON job_items(job_id, position);

CREATE TABLE IF NOT EXISTS job_events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL,
    item_id INTEGER,
    type TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_job_events_job ON job_events(job_id, seq);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

TERMINAL_JOB_STATUSES = {"completed", "partial", "failed", "cancelled"}
ACTIVE_JOB_STATUSES = {"queued", "running", "paused", "cancelling"}
TERMINAL_ITEM_STATUSES = {"succeeded", "failed", "cancelled"}

JOB_FIELDS = {
    "status",
    "total_items",
    "succeeded",
    "failed",
    "cancelled",
    "error",
    "cancel_requested",
    "started_at",
    "finished_at",
    "updated_at",
    "keep_in_inbox",
}
ITEM_FIELDS = {
    "original_path",
    "output_path",
    "status",
    "step",
    "step_index",
    "step_total",
    "steps_json",
    "progress",
    "attempts",
    "worker_pid",
    "metrics_json",
    "error",
    "started_at",
    "finished_at",
    "duration_ms",
    "updated_at",
}
ITEM_JSON_FIELDS = {"steps": "steps_json", "metrics": "metrics_json"}


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def _jsonable(value: Any) -> Any:
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _dumps(value: Any) -> str:
    return json.dumps(_jsonable(value), ensure_ascii=False)


class Database:
    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("PRAGMA busy_timeout = 10000")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        with self.connect() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(SCHEMA)
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version < SCHEMA_VERSION:
                conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    # ------------------------------------------------------------------ jobs
    def create_job(
        self,
        tool: str,
        params: dict[str, Any],
        files: list[Path],
        *,
        keep_in_inbox: bool = True,
    ) -> int:
        ts = now_iso()
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO jobs (tool, params_json, keep_in_inbox, status,
                                  total_items, created_at, updated_at)
                VALUES (?, ?, ?, 'queued', ?, ?, ?)
                """,
                (
                    tool,
                    _dumps(params),
                    1 if keep_in_inbox else 0,
                    len(files),
                    ts,
                    ts,
                ),
            )
            job_id = int(cur.lastrowid)
            for position, file_path in enumerate(files):
                conn.execute(
                    """
                    INSERT INTO job_items (job_id, position, tool, input_name,
                                           input_path, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        job_id,
                        position,
                        tool,
                        Path(file_path).name,
                        str(Path(file_path).resolve()),
                        ts,
                        ts,
                    ),
                )
            return job_id

    def _decode_job(self, row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        data["params"] = json.loads(data.pop("params_json") or "{}")
        data["keep_in_inbox"] = bool(data.get("keep_in_inbox"))
        data["cancel_requested"] = bool(data.get("cancel_requested"))
        return data

    def _decode_item(self, row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        data["steps"] = json.loads(data.pop("steps_json", None) or "[]")
        metrics_raw = data.pop("metrics_json", None)
        data["metrics"] = json.loads(metrics_raw) if metrics_raw else None
        return data

    def get_job(
        self, job_id: int, *, include_logs: bool = True, include_items: bool = True
    ) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if row is None:
                return None
            job = self._decode_job(row)
            if include_items:
                items = conn.execute(
                    "SELECT * FROM job_items WHERE job_id = ? ORDER BY position, id",
                    (job_id,),
                ).fetchall()
                job["items"] = [self._decode_item(item) for item in items]
            if include_logs:
                logs = conn.execute(
                    "SELECT item_id, payload_json, created_at FROM job_events "
                    "WHERE job_id = ? AND type = 'log' ORDER BY seq DESC LIMIT 300",
                    (job_id,),
                ).fetchall()
                job["logs"] = [
                    {"ts": log["created_at"], "item_id": log["item_id"],
                     **json.loads(log["payload_json"])}
                    for log in reversed(logs)
                ]
            return job

    def list_jobs(
        self, limit: int = 50, statuses: set[str] | None = None
    ) -> list[dict[str, Any]]:
        query = "SELECT * FROM jobs"
        params: list[Any] = []
        if statuses:
            placeholders = ",".join("?" for _ in statuses)
            query += f" WHERE status IN ({placeholders})"
            params.extend(sorted(statuses))
        query += " ORDER BY id DESC LIMIT ?"
        params.append(limit)
        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
            return [self._decode_job(row) for row in rows]

    def get_active_job(self) -> dict[str, Any] | None:
        active = self.list_jobs(limit=10, statuses=ACTIVE_JOB_STATUSES)
        if not active:
            return None
        return self.get_job(active[0]["id"])

    def update_job(self, job_id: int, **fields: Any) -> None:
        updates = {k: v for k, v in fields.items() if k in JOB_FIELDS}
        if not updates:
            return
        updates.setdefault("updated_at", now_iso())
        if "cancel_requested" in updates:
            updates["cancel_requested"] = 1 if updates["cancel_requested"] else 0
        assignments = ", ".join(f"{key} = ?" for key in updates)
        with self.connect() as conn:
            conn.execute(
                f"UPDATE jobs SET {assignments} WHERE id = ?",
                (*updates.values(), job_id),
            )

    # ----------------------------------------------------------------- items
    def get_item(self, item_id: int) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM job_items WHERE id = ?", (item_id,)
            ).fetchone()
            return self._decode_item(row) if row else None

    def update_item(self, item_id: int, **fields: Any) -> None:
        updates: dict[str, Any] = {}
        for key, value in fields.items():
            if key in ITEM_JSON_FIELDS:
                updates[ITEM_JSON_FIELDS[key]] = _dumps(value)
            elif key in ITEM_FIELDS:
                if isinstance(value, Path):
                    value = str(value)
                if isinstance(value, bool):
                    value = int(value)
                updates[key] = value
        if not updates:
            return
        updates.setdefault("updated_at", now_iso())
        assignments = ", ".join(f"{key} = ?" for key in updates)
        with self.connect() as conn:
            conn.execute(
                f"UPDATE job_items SET {assignments} WHERE id = ?",
                (*updates.values(), item_id),
            )

    def list_items(self, job_id: int) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM job_items WHERE job_id = ? ORDER BY position, id",
                (job_id,),
            ).fetchall()
            return [self._decode_item(row) for row in rows]

    def refresh_job_counts(self, job_id: int) -> dict[str, int]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) AS n FROM job_items WHERE job_id = ? GROUP BY status",
                (job_id,),
            ).fetchall()
            counts = {row["status"]: row["n"] for row in rows}
        succeeded = int(counts.get("succeeded", 0))
        failed = int(counts.get("failed", 0))
        cancelled = int(counts.get("cancelled", 0))
        self.update_job(
            job_id,
            succeeded=succeeded,
            failed=failed,
            cancelled=cancelled,
        )
        return {"succeeded": succeeded, "failed": failed, "cancelled": cancelled}

    # ---------------------------------------------------------------- events
    def add_event(
        self,
        job_id: int,
        event_type: str,
        payload: dict[str, Any],
        *,
        item_id: int | None = None,
    ) -> dict[str, Any]:
        ts = now_iso()
        with self.connect() as conn:
            cur = conn.execute(
                "INSERT INTO job_events (job_id, item_id, type, payload_json, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (job_id, item_id, event_type, _dumps(payload), ts),
            )
            seq = int(cur.lastrowid)
        return {
            "seq": seq,
            "job_id": job_id,
            "item_id": item_id,
            "type": event_type,
            "payload": payload,
            "created_at": ts,
        }

    def get_events(
        self, job_id: int, after_seq: int = 0, limit: int = 1000
    ) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM job_events WHERE job_id = ? AND seq > ? ORDER BY seq LIMIT ?",
                (job_id, after_seq, limit),
            ).fetchall()
        events = []
        for row in rows:
            events.append(
                {
                    "seq": row["seq"],
                    "job_id": row["job_id"],
                    "item_id": row["item_id"],
                    "type": row["type"],
                    "payload": json.loads(row["payload_json"]),
                    "created_at": row["created_at"],
                }
            )
        return events

    def last_event_seq(self, job_id: int) -> int:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT COALESCE(MAX(seq), 0) AS seq FROM job_events WHERE job_id = ?",
                (job_id,),
            ).fetchone()
            return int(row["seq"])

    # -------------------------------------------------------------- recovery
    def jobs_for_recovery(self) -> list[dict[str, Any]]:
        return self.list_jobs(limit=1000, statuses={"queued", "running", "cancelling"})

    def mark_running_items_pending(self, job_id: int) -> None:
        ts = now_iso()
        with self.connect() as conn:
            conn.execute(
                "UPDATE job_items SET status = 'pending', step = NULL, step_index = 0, "
                "progress = NULL, worker_pid = NULL, updated_at = ? "
                "WHERE job_id = ? AND status = 'running'",
                (ts, job_id),
            )
        self.update_job(job_id, status="queued", error=None)

    def mark_pending_items_cancelled(self, job_id: int) -> None:
        ts = now_iso()
        with self.connect() as conn:
            conn.execute(
                "UPDATE job_items SET status = 'cancelled', step = 'Cancelado', "
                "updated_at = ?, finished_at = COALESCE(finished_at, ?) "
                "WHERE job_id = ? AND status IN ('pending', 'running')",
                (ts, ts, job_id),
            )

    # ------------------------------------------------------------ migrations
    def list_avatar_output_items(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT id, output_path FROM job_items "
                "WHERE tool = 'avatar' AND output_path IS NOT NULL AND output_path != '' "
                "ORDER BY id"
            ).fetchall()
            return [dict(row) for row in rows]

    def file_job_links(self) -> list[dict[str, Any]]:
        """Vínculos arquivo→job: saídas e originais arquivados por itens de jobs."""
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT ji.id AS item_id, ji.job_id, ji.tool, ji.output_path, "
                "ji.original_path, j.status AS job_status "
                "FROM job_items ji JOIN jobs j ON j.id = ji.job_id "
                "WHERE (ji.output_path IS NOT NULL AND ji.output_path != '') "
                "OR (ji.original_path IS NOT NULL AND ji.original_path != '') "
                "ORDER BY ji.job_id DESC, ji.id DESC"
            ).fetchall()
            return [dict(row) for row in rows]

    # -------------------------------------------------------------- settings
    def get_setting(self, key: str, default: Any = None) -> Any:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT value FROM settings WHERE key = ?", (key,)
            ).fetchone()
        if row is None:
            return default
        try:
            return json.loads(row["value"])
        except json.JSONDecodeError:
            return row["value"]

    def set_setting(self, key: str, value: Any) -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, _dumps(value)),
            )

    def all_settings(self) -> dict[str, Any]:
        with self.connect() as conn:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
        result: dict[str, Any] = {}
        for row in rows:
            try:
                result[row["key"]] = json.loads(row["value"])
            except json.JSONDecodeError:
                result[row["key"]] = row["value"]
        return result
