"""Serialização de jobs/itens: URLs de preview, progresso, ETA e resumo."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

from app.config import IMAGE_CATEGORIES, AppPaths
from app.db import TERMINAL_ITEM_STATUSES

TERMINAL_JOB_STATUSES = {"completed", "partial", "failed", "cancelled"}


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def file_url(paths: AppPaths, path: str | Path | None) -> str | None:
    if not path:
        return None
    candidate = Path(path)
    try:
        rel = candidate.resolve().relative_to(paths.base.resolve())
    except ValueError:
        return None
    parts = rel.parts
    if len(parts) == 2 and parts[0] == "images":
        return f"/api/inbox/{quote(parts[1])}"
    if len(parts) == 3 and parts[0] in IMAGE_CATEGORIES:
        return f"/api/files/{parts[0]}/{parts[1]}/{quote(parts[2])}"
    return None


def file_category_date(paths: AppPaths, path: str | Path | None) -> dict[str, str] | None:
    if not path:
        return None
    try:
        rel = Path(path).resolve().relative_to(paths.base.resolve())
    except ValueError:
        return None
    parts = rel.parts
    if len(parts) == 3 and parts[0] in IMAGE_CATEGORIES:
        return {"category": parts[0], "date": parts[1], "name": parts[2]}
    return None


def present_item(paths: AppPaths, item: dict[str, Any]) -> dict[str, Any]:
    data = dict(item)
    input_source = data.get("original_path") or data.get("input_path")
    data["input_url"] = file_url(paths, input_source)
    data["output_url"] = file_url(paths, data.get("output_path"))
    data["output_file"] = file_category_date(paths, data.get("output_path"))
    return data


def _item_fraction(item: dict[str, Any]) -> float:
    status = item.get("status")
    if status in TERMINAL_ITEM_STATUSES:
        return 1.0
    if status == "running":
        total = int(item.get("step_total") or 0)
        index = int(item.get("step_index") or 0)
        if total > 0:
            return max(0.0, min(0.999, index / total))
    return 0.0


def summarize_job(job: dict[str, Any], items: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Resumo leve do job (sem itens/logs) com contagens, % e ETA."""
    has_items = items is not None or "items" in job
    items_list = items if items is not None else job.get("items", [])
    status = job.get("status", "queued")
    total = len(items_list) or int(job.get("total_items") or 0)
    counts = {"pending": 0, "running": 0, "succeeded": 0, "failed": 0, "cancelled": 0}
    units = 0.0
    for item in items_list:
        counts[item.get("status", "pending")] = counts.get(item.get("status", "pending"), 0) + 1
        units += _item_fraction(item)
    if not has_items:
        counts["succeeded"] = int(job.get("succeeded") or 0)
        counts["failed"] = int(job.get("failed") or 0)
        counts["cancelled"] = int(job.get("cancelled") or 0)
        terminal = counts["succeeded"] + counts["failed"] + counts["cancelled"]
        remaining = max(0, total - terminal)
        counts["running"] = 1 if remaining > 0 and status == "running" else 0
        counts["pending"] = max(0, remaining - counts["running"])
        units = float(terminal)

    percent = round(100 * units / total, 1) if total else (100.0 if status == "completed" else 0.0)
    if status == "completed":
        percent = 100.0

    started = _parse_iso(job.get("started_at"))
    finished = _parse_iso(job.get("finished_at"))
    updated = _parse_iso(job.get("updated_at"))
    now = datetime.now().astimezone()

    elapsed_seconds: float | None = None
    if started is not None:
        if finished is not None:
            end = finished
        elif status in ("paused", "cancelled", "failed", "partial", "completed"):
            end = updated or finished or now
            if status in ("cancelled", "failed", "partial") and updated and finished:
                end = finished
        else:
            end = now
        if end.tzinfo is None:
            end = end.astimezone()
        if started.tzinfo is None:
            started = started.astimezone()
        elapsed_seconds = max(0.0, (end - started).total_seconds())

    eta_seconds: float | None = None
    if (
        status == "running"
        and elapsed_seconds
        and elapsed_seconds > 0.3
        and units > 0.15
        and units < total
    ):
        speed = units / elapsed_seconds
        if speed > 0:
            eta_seconds = (total - units) / speed

    current_step = None
    current_item = None
    for item in items_list:
        if item.get("status") == "running":
            current_step = item.get("step")
            current_item = item.get("input_name")
            break

    summary = {
        "id": job["id"],
        "tool": job["tool"],
        "params": job.get("params", {}),
        "keep_in_inbox": bool(job.get("keep_in_inbox")),
        "status": status,
        "cancel_requested": bool(job.get("cancel_requested")),
        "total_items": total,
        "succeeded": counts.get("succeeded", 0),
        "failed": counts.get("failed", 0),
        "cancelled": counts.get("cancelled", 0),
        "pending": counts.get("pending", 0),
        "running": counts.get("running", 0),
        "percent": percent,
        "eta_seconds": eta_seconds,
        "elapsed_seconds": elapsed_seconds,
        "current_step": current_step,
        "current_item": current_item,
        "error": job.get("error"),
        "created_at": job.get("created_at"),
        "started_at": job.get("started_at"),
        "finished_at": job.get("finished_at"),
        "updated_at": job.get("updated_at"),
    }
    return summary


def present_job(paths: AppPaths, job: dict[str, Any]) -> dict[str, Any]:
    """Job detalhado: resumo + itens apresentáveis + logs."""
    items = job.get("items", [])
    summary = summarize_job(job, items)
    summary["items"] = [present_item(paths, item) for item in items]
    summary["logs"] = job.get("logs", [])
    return summary
