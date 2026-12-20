"""Servidor FastAPI local: API JSON, SSE, uploads, arquivos e frontend estático."""

from __future__ import annotations

import asyncio
import json
import os
import platform
import re
import sys
import tempfile
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from app.config import (
    APP_NAME,
    APP_VERSION,
    DEFAULT_HOST,
    DEFAULT_PORT,
    IMAGE_CATEGORIES,
    JOBS_TOOLS,
    MAX_IMAGE_PIXELS,
    MAX_UPLOAD_MB,
    SETTING_KEYS,
    SUPPORTED_EXTENSIONS,
    AppPaths,
    default_workers,
    ensure_dirs,
    get_paths,
)
from app.db import TERMINAL_JOB_STATUSES, Database, now_iso
from app.events import EventBroker
from app.fs import list_valid_images, unique_path
from app.migrations import migrate_avatar_outputs
from app.presenters import present_job, summarize_job
from app.processor import analyze_image, parse_color, rembg_model_status
from app.scheduler import (
    InvalidStateError,
    JobNotFoundError,
    JobScheduler,
)

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CATEGORY_EXTS = {
    "originals": {".png", ".jpg", ".jpeg", ".webp"},
    "no-bg": {".png", ".jpg", ".jpeg", ".webp"},
    "compressed": {".png", ".jpg", ".jpeg", ".webp"},
    "avatars": {".png", ".jpg", ".jpeg", ".webp"},
    "vectorized": {".svg"},
}
MEDIA_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
}
DEFAULT_SETTINGS = {
    "theme": "default",
    "color_mode": "dark",
    "keep_in_inbox": True,
}


class JobCreate(BaseModel):
    tool: str
    params: dict[str, Any] = Field(default_factory=dict)
    files: list[str] | None = None
    keep_in_inbox: bool | None = None


class AnalyzeRequest(BaseModel):
    files: list[str] | None = None


class CancelRequest(BaseModel):
    force: bool = False


class SettingsUpdate(BaseModel):
    theme: str | None = None
    color_mode: str | None = None
    keep_in_inbox: bool | None = None


# --------------------------------------------------------------------- helpers
def _to_int(
    value: Any, name: str, default: int | None = None, *, minimum: int | None = None,
    maximum: int | None = None,
) -> int | None:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        raise ValueError(f"{name} inválido")
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} deve ser um número inteiro")
    if minimum is not None and number < minimum:
        raise ValueError(f"{name} deve ser >= {minimum}")
    if maximum is not None and number > maximum:
        raise ValueError(f"{name} deve ser <= {maximum}")
    return number


def _to_float(
    value: Any, name: str, default: float | None = None, *, minimum: float | None = None,
    maximum: float | None = None,
) -> float | None:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        raise ValueError(f"{name} inválido")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} deve ser um número")
    if minimum is not None and number < minimum:
        raise ValueError(f"{name} deve ser >= {minimum}")
    if maximum is not None and number > maximum:
        raise ValueError(f"{name} deve ser <= {maximum}")
    return number


def _to_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on", "sim")
    return bool(value)


def validate_job_params(tool: str, params: dict[str, Any]) -> dict[str, Any]:
    if tool not in JOBS_TOOLS:
        raise ValueError(f"Ferramenta inválida: {tool}")
    p = params or {}
    if tool == "remove_bg":
        bg_type = str(p.get("type", "auto"))
        if bg_type not in ("auto", "ai", "color"):
            raise ValueError("type deve ser 'auto', 'ai' ou 'color'")
        color = str(p.get("color", "auto") or "auto").strip()
        if color.lower() != "auto":
            try:
                parse_color(color)
            except ValueError as exc:
                raise ValueError(f"Cor inválida: {color}") from exc
        tolerance = _to_int(p.get("tolerance"), "tolerance", 15, minimum=0, maximum=255)
        return {"type": bg_type, "color": color, "tolerance": tolerance}

    if tool == "compress":
        quality = _to_int(p.get("quality"), "quality", 80, minimum=0, maximum=100)
        fmt_raw = p.get("format")
        if fmt_raw in (None, "", "auto"):
            fmt = None
        else:
            fmt = str(fmt_raw).lower()
            if fmt not in ("webp", "jpg", "jpeg", "png"):
                raise ValueError("format deve ser auto, webp, jpg ou png")
        return {
            "quality": quality,
            "format": fmt,
            "keep_format": _to_bool(p.get("keep_format"), False),
            "lossless": _to_bool(p.get("lossless"), False),
        }

    if tool == "avatar":
        max_size = _to_int(p.get("max_size"), "max_size", 1000, minimum=10, maximum=100_000)
        return {
            "max_size": max_size,
            "keep_format": _to_bool(p.get("keep_format"), False),
        }

    if tool == "vectorize":
        mode = str(p.get("mode", "outline"))
        if mode not in ("outline", "centerline"):
            raise ValueError("mode deve ser 'outline' ou 'centerline'")
        if mode == "outline":
            colormode = str(p.get("colormode", "color"))
            if colormode not in ("color", "binary"):
                raise ValueError("colormode deve ser 'color' ou 'binary'")
            hierarchical = str(p.get("hierarchical", "stacked"))
            if hierarchical not in ("stacked", "cutout"):
                raise ValueError("hierarchical deve ser 'stacked' ou 'cutout'")
            preset = str(p.get("preset", "excellent"))
            if preset not in ("excellent", "standard", "draft"):
                raise ValueError("preset deve ser excellent, standard ou draft")
            cleaned: dict[str, Any] = {
                "mode": mode,
                "colormode": colormode,
                "hierarchical": hierarchical,
                "preset": preset,
                "upscale": _to_int(p.get("upscale"), "upscale", 1, minimum=1, maximum=8),
            }
            optional_ints = {
                "filter_speckle": (0, 1000),
                "color_precision": (1, 8),
                "corner_threshold": (0, 180),
                "path_precision": (0, 16),
            }
            for key, (lo, hi) in optional_ints.items():
                value = p.get(key)
                if value is not None and value != "":
                    cleaned[key] = _to_int(value, key, minimum=lo, maximum=hi)
            if p.get("length_threshold") not in (None, ""):
                cleaned["length_threshold"] = _to_float(
                    p.get("length_threshold"), "length_threshold", minimum=0.1, maximum=100
                )
            return cleaned
        threshold = p.get("threshold")
        cleaned_threshold = (
            _to_int(threshold, "threshold", minimum=0, maximum=255)
            if threshold not in (None, "")
            else None
        )
        return {
            "mode": mode,
            "threshold": cleaned_threshold,
            "invert": _to_bool(p.get("invert"), False),
            "stroke_width": _to_int(p.get("stroke_width"), "stroke_width", 3, minimum=1, maximum=100),
        }
    raise ValueError(f"Ferramenta inválida: {tool}")


def _safe_child(directory: Path, name: str) -> Path:
    if not name or name in (".", "..") or "/" in name or "\\" in name or "\x00" in name:
        raise HTTPException(status_code=400, detail="Nome de arquivo inválido.")
    base = directory.resolve()
    target = (directory / name).resolve()
    try:
        target.relative_to(base)
    except ValueError:
        raise HTTPException(status_code=400, detail="Nome de arquivo inválido.")
    return target


def _select_inbox_files(paths: AppPaths, files: list[str] | None) -> list[Path]:
    images_dir = paths.images_dir
    if files is None:
        selected = list_valid_images(images_dir)
        if not selected:
            raise HTTPException(
                status_code=400,
                detail="Nenhuma imagem válida na inbox (app/images/).",
            )
        return selected
    seen: set[str] = set()
    selected: list[Path] = []
    for raw in files:
        name = Path(str(raw)).name
        if name != str(raw) or name in seen:
            continue
        seen.add(name)
        if Path(name).suffix.lower() not in SUPPORTED_EXTENSIONS:
            raise HTTPException(status_code=400, detail=f"Arquivo não suportado: {name}")
        target = _safe_child(images_dir, name)
        if not target.is_file():
            raise HTTPException(status_code=400, detail=f"Arquivo não encontrado na inbox: {name}")
        selected.append(target)
    if not selected:
        raise HTTPException(status_code=400, detail="Nenhum arquivo selecionado.")
    return selected


def _rembg_status() -> dict[str, Any]:
    return rembg_model_status()


def _sse_format(event: dict[str, Any]) -> str:
    data = {
        "seq": event["seq"],
        "type": event["type"],
        "payload": event["payload"],
        "created_at": event["created_at"],
    }
    return f"id: {event['seq']}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


# ----------------------------------------------------------------------- app
def create_app(
    *,
    paths: AppPaths | None = None,
    db: Database | None = None,
    scheduler: JobScheduler | None = None,
    workers: int | None = None,
) -> FastAPI:
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

    resolved_paths = paths or get_paths()
    ensure_dirs(resolved_paths)
    database = db or Database(resolved_paths.db_path)
    database.initialize()
    migrate_avatar_outputs(resolved_paths, database)
    broker = EventBroker(database)
    job_scheduler = scheduler or JobScheduler(
        resolved_paths, database, broker, max_workers=workers or default_workers()
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        broker.bind_loop(asyncio.get_running_loop())
        job_scheduler.start()
        try:
            yield
        finally:
            job_scheduler.shutdown()

    app = FastAPI(
        title=APP_NAME,
        version=APP_VERSION,
        description="Remoção de fundo, compressão, avatar e vetorização local.",
        lifespan=lifespan,
    )
    app.state.paths = resolved_paths
    app.state.db = database
    app.state.broker = broker
    app.state.scheduler = job_scheduler

    # ------------------------------------------------------------------ meta
    @app.get("/api/health")
    def health() -> dict[str, Any]:
        active = database.get_active_job()
        return {
            "name": APP_NAME,
            "version": APP_VERSION,
            "python": sys.version.split()[0],
            "os": platform.system(),
            "host_default": DEFAULT_HOST,
            "port_default": DEFAULT_PORT,
            "paths": {
                "base": str(resolved_paths.base),
                "data_dir": str(resolved_paths.data_dir),
                "db_path": str(resolved_paths.db_path),
                "web_dir": str(resolved_paths.web_dir),
                "web_built": (resolved_paths.web_dir / "index.html").is_file(),
            },
            "rembg": _rembg_status(),
            "scheduler": job_scheduler.health(),
            "active_job_id": active["id"] if active else None,
            "tools": list(JOBS_TOOLS),
            "max_upload_mb": MAX_UPLOAD_MB,
        }

    # ---------------------------------------------------------------- uploads
    @app.post("/api/uploads")
    async def upload_images(files: list[UploadFile] = File(...)) -> dict[str, Any]:
        uploaded: list[dict[str, Any]] = []
        errors: list[dict[str, str]] = []
        max_bytes = MAX_UPLOAD_MB * 1024 * 1024
        for upload in files:
            original_name = Path(upload.filename or "arquivo").name
            ext = Path(original_name).suffix.lower()
            if ext not in SUPPORTED_EXTENSIONS:
                errors.append({"name": original_name, "error": "Formato não suportado"})
                await upload.close()
                continue
            if original_name.startswith("."):
                errors.append({"name": original_name, "error": "Nome inválido"})
                await upload.close()
                continue
            # nome seguro
            stem = Path(original_name).stem.strip() or "imagem"
            safe_stem = re.sub(r"[^\w\-. ]+", "_", stem, flags=re.UNICODE).strip() or "imagem"
            safe_name = f"{safe_stem}{ext}"
            target = unique_path(resolved_paths.images_dir / safe_name)
            size = 0
            too_big = False
            try:
                with target.open("wb") as out:
                    while True:
                        chunk = await upload.read(1024 * 1024)
                        if not chunk:
                            break
                        size += len(chunk)
                        if size > max_bytes:
                            too_big = True
                            break
                        out.write(chunk)
            finally:
                await upload.close()
            if too_big:
                target.unlink(missing_ok=True)
                errors.append({
                    "name": original_name,
                    "error": f"Arquivo maior que {MAX_UPLOAD_MB} MB",
                })
                continue
            try:
                with Image.open(target) as im:
                    width, height = im.size
                    im.verify()
            except Exception as exc:
                target.unlink(missing_ok=True)
                errors.append({"name": original_name, "error": f"Imagem inválida: {exc}"})
                continue
            uploaded.append({
                "name": target.name,
                "size": size,
                "width": width,
                "height": height,
                "url": f"/api/inbox/{target.name}",
            })
        if not uploaded and errors:
            raise HTTPException(status_code=400, detail=errors[0]["error"])
        return {"uploaded": uploaded, "errors": errors}

    @app.get("/api/inbox")
    def inbox() -> dict[str, Any]:
        entries = []
        for path in list_valid_images(resolved_paths.images_dir):
            stat = path.stat()
            width = height = None
            error = None
            try:
                with Image.open(path) as im:
                    width, height = im.size
            except Exception as exc:  # pragma: no cover
                error = str(exc)
            entries.append({
                "name": path.name,
                "size": stat.st_size,
                "size_kb": round(stat.st_size / 1024, 1),
                "width": width,
                "height": height,
                "modified_at": stat.st_mtime,
                "error": error,
                "url": f"/api/inbox/{path.name}",
            })
        entries.sort(key=lambda e: e["modified_at"], reverse=True)
        return {"files": entries, "count": len(entries)}

    @app.get("/api/inbox/{name}")
    def inbox_file(name: str, download: bool = False) -> FileResponse:
        target = _safe_child(resolved_paths.images_dir, name)
        if target.suffix.lower() not in SUPPORTED_EXTENSIONS or not target.is_file():
            raise HTTPException(status_code=404, detail="Arquivo não encontrado.")
        media = MEDIA_TYPES.get(target.suffix.lower(), "application/octet-stream")
        return FileResponse(
            target,
            media_type=media,
            filename=name if download else None,
            headers={"X-Content-Type-Options": "nosniff"},
        )

    @app.delete("/api/inbox/{name}")
    def delete_inbox_file(name: str) -> dict[str, Any]:
        target = _safe_child(resolved_paths.images_dir, name)
        if target.suffix.lower() not in SUPPORTED_EXTENSIONS or not target.is_file():
            raise HTTPException(status_code=404, detail="Arquivo não encontrado.")
        target.unlink()
        return {"deleted": name}

    # ---------------------------------------------------------------- analyze
    @app.post("/api/analyze")
    def analyze(payload: AnalyzeRequest) -> dict[str, Any]:
        files = _select_inbox_files(resolved_paths, payload.files)
        results = []
        for file_path in files:
            result = analyze_image(file_path)
            result["name"] = file_path.name
            if "size_kb" in result:
                result["size_kb"] = round(float(result["size_kb"]), 1)
                result["skip_suggested"] = result["size_kb"] < 50
            results.append(result)
        return {"results": results, "count": len(results)}

    # ------------------------------------------------------------------ jobs
    @app.post("/api/jobs", status_code=202)
    def create_job(payload: JobCreate) -> dict[str, Any]:
        try:
            cleaned = validate_job_params(payload.tool, payload.params)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        files = _select_inbox_files(resolved_paths, payload.files)
        if payload.keep_in_inbox is not None:
            keep = bool(payload.keep_in_inbox)
        else:
            keep = bool(database.get_setting("keep_in_inbox", True))
        job_id = database.create_job(
            payload.tool, cleaned, files, keep_in_inbox=keep
        )
        job_scheduler.notify_new_job(job_id)
        job = database.get_job(job_id)
        return present_job(resolved_paths, job)  # type: ignore[arg-type]

    @app.get("/api/jobs")
    def list_jobs(
        limit: int = Query(50, ge=1, le=200),
        status: str | None = None,
    ) -> dict[str, Any]:
        statuses: set[str] | None = None
        if status:
            statuses = {s.strip() for s in status.split(",") if s.strip()}
        jobs = database.list_jobs(limit=limit, statuses=statuses)
        items = [summarize_job(job) for job in jobs]
        return {
            "jobs": items,
            "active": [
                summarize_job(job)
                for job in database.list_jobs(
                    limit=50, statuses={"queued", "running", "paused", "cancelling"}
                )
            ],
        }

    @app.get("/api/jobs/active")
    def active_job() -> dict[str, Any]:
        job = database.get_active_job()
        return {"job": present_job(resolved_paths, job) if job else None}

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: int) -> dict[str, Any]:
        # Captura o seq antes de ler o snapshot: qualquer evento entre a
        # leitura e a conexão SSE será reenviado (nunca perdido).
        last_seq = database.last_event_seq(job_id)
        job = database.get_job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job não encontrado.")
        detail = present_job(resolved_paths, job)
        detail["last_event_seq"] = last_seq
        return detail

    @app.get("/api/jobs/{job_id}/events")
    async def job_events(job_id: int, request: Request, after: int = 0) -> StreamingResponse:
        job = database.get_job(job_id, include_logs=False, include_items=False)
        if job is None:
            raise HTTPException(status_code=404, detail="Job não encontrado.")
        header = request.headers.get("last-event-id")
        try:
            after_seq = max(int(after or 0), int(header) if header else 0)
        except ValueError:
            after_seq = 0

        async def generator():
            queue = broker.subscribe(job_id)
            last_seq = after_seq
            try:
                backlog = database.get_events(job_id, after_seq=last_seq, limit=5000)
                current = database.get_job(
                    job_id, include_logs=False, include_items=False
                )
                active_now = bool(
                    current and current["status"] not in TERMINAL_JOB_STATUSES
                )
                current_terminal = bool(
                    current and current["status"] in TERMINAL_JOB_STATUSES
                )

                def is_terminal_job_event(event: dict[str, Any]) -> bool:
                    return (
                        event["type"] == "job"
                        and event["payload"].get("job", {}).get("status")
                        in TERMINAL_JOB_STATUSES
                    )

                # Jobs retomados/repetidos acumulam ciclos: eventos terminais
                # antigos não podem encerrar o stream do ciclo atual.
                terminal_events = [e for e in backlog if is_terminal_job_event(e)]
                cutoff = 0
                if active_now and terminal_events:
                    cutoff = terminal_events[-1]["seq"]
                elif current_terminal:
                    current_finished = current.get("finished_at")
                    matching_idx: int | None = None
                    for idx in range(len(terminal_events) - 1, -1, -1):
                        summary = terminal_events[idx]["payload"].get("job", {})
                        if summary.get("status") != current["status"]:
                            continue
                        if (
                            current_finished is not None
                            and summary.get("finished_at") != current_finished
                        ):
                            continue
                        matching_idx = idx
                        break
                    if matching_idx is not None:
                        # Descarta ciclos anteriores ao evento terminal atual.
                        if matching_idx > 0:
                            cutoff = terminal_events[matching_idx - 1]["seq"]
                    elif terminal_events:
                        # O evento terminal atual ainda não foi persistido:
                        # descarta todos os terminais antigos e envia o snapshot.
                        cutoff = terminal_events[-1]["seq"]

                for event in backlog:
                    if event["seq"] <= last_seq:
                        continue
                    if event["seq"] <= cutoff:
                        last_seq = event["seq"]
                        continue
                    last_seq = event["seq"]
                    yield _sse_format(event)
                    if is_terminal_job_event(event):
                        return
                if current_terminal:
                    # Snapshot final garante o estado atualizado; o seq sintético
                    # é sempre maior que o último evento já entregue.
                    final_job = database.get_job(job_id, include_logs=False)
                    if final_job:
                        summary = summarize_job(final_job, final_job["items"])
                        snapshot_seq = max(
                            last_seq + 1, database.last_event_seq(job_id)
                        )
                        yield (
                            f"data: {json.dumps({'seq': snapshot_seq, 'type': 'job', 'payload': {'job': summary}, 'created_at': now_iso()}, ensure_ascii=False)}\n\n"
                        )
                    return
                while True:
                    if await request.is_disconnected():
                        break
                    try:
                        event = await asyncio.wait_for(queue.get(), timeout=15)
                    except asyncio.TimeoutError:
                        yield ": ping\n\n"
                        continue
                    if event["seq"] <= last_seq:
                        continue
                    last_seq = event["seq"]
                    yield _sse_format(event)
                    if is_terminal_job_event(event):
                        break
            finally:
                broker.unsubscribe(job_id, queue)

        return StreamingResponse(
            generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    def _control(job_id: int, action: str, *, force: bool = False) -> dict[str, Any]:
        try:
            if action == "pause":
                return job_scheduler.pause_job(job_id)
            if action == "resume":
                return job_scheduler.resume_job(job_id)
            if action == "cancel":
                return job_scheduler.cancel_job(job_id, force=force)
            if action == "retry":
                return job_scheduler.retry_job(job_id)
            raise HTTPException(status_code=400, detail="Ação inválida.")
        except JobNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except InvalidStateError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/api/jobs/{job_id}/pause")
    def pause_job(job_id: int) -> dict[str, Any]:
        return _control(job_id, "pause")

    @app.post("/api/jobs/{job_id}/resume")
    def resume_job(job_id: int) -> dict[str, Any]:
        return _control(job_id, "resume")

    @app.post("/api/jobs/{job_id}/cancel")
    def cancel_job(job_id: int, payload: CancelRequest | None = None) -> dict[str, Any]:
        return _control(job_id, "cancel", force=bool(payload.force) if payload else False)

    @app.post("/api/jobs/{job_id}/retry")
    def retry_job(job_id: int) -> dict[str, Any]:
        return _control(job_id, "retry")

    @app.get("/api/jobs/{job_id}/download")
    def download_job(job_id: int) -> FileResponse:
        job = database.get_job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job não encontrado.")
        outputs = []
        for item in job["items"]:
            if item["status"] == "succeeded" and item.get("output_path"):
                output = Path(item["output_path"])
                if output.is_file():
                    outputs.append(output)
        if not outputs:
            raise HTTPException(status_code=404, detail="Nenhum resultado disponível para este job.")
        resolved_paths.tmp_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=resolved_paths.tmp_dir, suffix=".zip")
        os.close(fd)
        tmp_path = Path(tmp_name)
        used_names: set[str] = set()
        with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for output in outputs:
                try:
                    arcname = output.resolve().relative_to(resolved_paths.base.resolve()).as_posix()
                except ValueError:
                    arcname = output.name
                candidate = arcname
                counter = 1
                while candidate in used_names:
                    candidate = f"{counter}-{arcname}"
                    counter += 1
                used_names.add(candidate)
                zf.write(output, arcname=candidate)
        return FileResponse(
            tmp_path,
            media_type="application/zip",
            filename=f"remove-bg-job-{job_id}.zip",
            background=BackgroundTask(lambda: tmp_path.unlink(missing_ok=True)),
        )

    # ----------------------------------------------------------------- files
    def _file_job_links() -> dict[str, dict[str, Any]]:
        links: dict[str, dict[str, Any]] = {}
        base_resolved = resolved_paths.base.resolve()
        for row in database.file_job_links():
            for column in ("output_path", "original_path"):
                raw = row.get(column)
                if not raw:
                    continue
                try:
                    relative = Path(raw).resolve().relative_to(base_resolved).as_posix()
                except ValueError:
                    continue
                links.setdefault(
                    relative,
                    {
                        "job_id": row["job_id"],
                        "item_id": row["item_id"],
                        "tool": row["tool"],
                        "job_status": row.get("job_status"),
                    },
                )
        return links

    @app.get("/api/files")
    def list_files(
        category: str = Query(...),
        date: str | None = None,
    ) -> dict[str, Any]:
        if category not in IMAGE_CATEGORIES:
            raise HTTPException(status_code=400, detail="Categoria inválida.")
        category_dir = resolved_paths.category_dir(category)
        dates: list[str] = []
        if category_dir.is_dir():
            dates = sorted(
                (d.name for d in category_dir.iterdir() if d.is_dir() and DATE_RE.match(d.name)),
                reverse=True,
            )
        if date is not None and not DATE_RE.match(date):
            raise HTTPException(status_code=400, detail="Data inválida (use YYYY-MM-DD).")
        target_date = date or (dates[0] if dates else None)
        files: list[dict[str, Any]] = []
        links = _file_job_links()
        if target_date and target_date in dates:
            day_dir = category_dir / target_date
            for entry in sorted(day_dir.iterdir(), key=lambda p: p.name.lower()):
                if not entry.is_file() or entry.name.startswith("."):
                    continue
                if entry.suffix.lower() not in CATEGORY_EXTS[category]:
                    continue
                stat = entry.stat()
                width = height = None
                if entry.suffix.lower() != ".svg":
                    try:
                        with Image.open(entry) as im:
                            width, height = im.size
                    except Exception:
                        pass
                link = links.get(f"{category}/{target_date}/{entry.name}")
                files.append({
                    "name": entry.name,
                    "category": category,
                    "date": target_date,
                    "size": stat.st_size,
                    "size_kb": round(stat.st_size / 1024, 1),
                    "width": width,
                    "height": height,
                    "modified_at": stat.st_mtime,
                    "url": f"/api/files/{category}/{target_date}/{entry.name}",
                    "download_url": f"/api/files/{category}/{target_date}/{entry.name}?download=1",
                    "job_id": link["job_id"] if link else None,
                    "item_id": link["item_id"] if link else None,
                    "tool": link["tool"] if link else None,
                })
        files.sort(key=lambda f: f["modified_at"], reverse=True)
        return {
            "category": category,
            "dates": dates,
            "date": target_date,
            "files": files,
        }

    @app.get("/api/files/{category}/{date}/{name}")
    def serve_file(category: str, date: str, name: str, download: bool = False) -> FileResponse:
        if category not in IMAGE_CATEGORIES:
            raise HTTPException(status_code=404, detail="Arquivo não encontrado.")
        if not DATE_RE.match(date):
            raise HTTPException(status_code=400, detail="Data inválida.")
        day_dir = resolved_paths.category_dir(category) / date
        target = _safe_child(day_dir, name)
        if target.suffix.lower() not in CATEGORY_EXTS[category] or not target.is_file():
            raise HTTPException(status_code=404, detail="Arquivo não encontrado.")
        media = MEDIA_TYPES.get(target.suffix.lower(), "application/octet-stream")
        headers = {"X-Content-Type-Options": "nosniff"}
        if target.suffix.lower() == ".svg":
            headers["Content-Security-Policy"] = "sandbox"
        return FileResponse(
            target,
            media_type=media,
            filename=name if download else None,
            headers=headers,
        )

    @app.delete("/api/files/{category}/{date}/{name}")
    def delete_file(category: str, date: str, name: str) -> dict[str, Any]:
        if category not in IMAGE_CATEGORIES:
            raise HTTPException(status_code=404, detail="Arquivo não encontrado.")
        if not DATE_RE.match(date):
            raise HTTPException(status_code=400, detail="Data inválida.")
        day_dir = resolved_paths.category_dir(category) / date
        target = _safe_child(day_dir, name)
        if target.suffix.lower() not in CATEGORY_EXTS[category] or not target.is_file():
            raise HTTPException(status_code=404, detail="Arquivo não encontrado.")
        target.unlink()
        try:
            if day_dir.is_dir() and not any(day_dir.iterdir()):
                day_dir.rmdir()
        except OSError:
            pass
        return {"deleted": f"{category}/{date}/{target.name}"}

    # -------------------------------------------------------------- settings
    @app.get("/api/settings")
    def get_settings() -> dict[str, Any]:
        stored = database.all_settings()
        settings = dict(DEFAULT_SETTINGS)
        for key, value in stored.items():
            if key in SETTING_KEYS:
                settings[key] = value
        return {"settings": settings}

    @app.put("/api/settings")
    def update_settings(payload: SettingsUpdate) -> dict[str, Any]:
        updates: dict[str, Any] = {}
        if payload.theme is not None:
            theme = str(payload.theme).strip()
            if not theme or len(theme) > 64 or not re.match(r"^[\w\- ]+$", theme):
                raise HTTPException(status_code=400, detail="Tema inválido.")
            updates["theme"] = theme
        if payload.color_mode is not None:
            if payload.color_mode not in ("dark", "light"):
                raise HTTPException(status_code=400, detail="color_mode deve ser 'dark' ou 'light'.")
            updates["color_mode"] = payload.color_mode
        if payload.keep_in_inbox is not None:
            updates["keep_in_inbox"] = bool(payload.keep_in_inbox)
        for key, value in updates.items():
            database.set_setting(key, value)
        stored = database.all_settings()
        settings = dict(DEFAULT_SETTINGS)
        for key, value in stored.items():
            if key in SETTING_KEYS:
                settings[key] = value
        return {"settings": settings}

    # ---------------------------------------------------------------- static
    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        web_dir = resolved_paths.web_dir
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Rota não encontrada.")
        index = web_dir / "index.html"
        if web_dir.is_dir() and full_path:
            try:
                candidate = (web_dir / full_path).resolve()
                candidate.relative_to(web_dir.resolve())
            except (ValueError, OSError):
                raise HTTPException(status_code=404, detail="Arquivo não encontrado.")
            if candidate.is_file():
                headers = {"X-Content-Type-Options": "nosniff"}
                return FileResponse(candidate, headers=headers)
            if Path(full_path).suffix:
                raise HTTPException(status_code=404, detail="Arquivo não encontrado.")
        if index.is_file():
            return FileResponse(index, media_type="text/html")
        raise HTTPException(
            status_code=503,
            detail="Interface web não encontrada. Rode 'npm run build' em web/.",
        )

    return app
