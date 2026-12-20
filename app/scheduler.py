"""Orquestrador de jobs: pool de processos, fila, pausa/cancelamento/retomada."""

from __future__ import annotations

import multiprocessing
import threading
import time
from datetime import datetime, timedelta
from typing import Any

from app.config import (
    TOOL_CONCURRENCY,
    AppPaths,
    default_workers,
    ensure_dirs,
)
from app.db import (
    ACTIVE_JOB_STATUSES,
    TERMINAL_ITEM_STATUSES,
    TERMINAL_JOB_STATUSES,
    Database,
    now_iso,
)
from app.events import EventBroker
from app.presenters import present_item, present_job, summarize_job
from app.worker import TOOL_STEPS, worker_main


class SchedulerError(Exception):
    pass


class JobNotFoundError(SchedulerError):
    pass


class InvalidStateError(SchedulerError):
    pass


def _parse_iso_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.astimezone()
    return parsed


def lane_for(tool: str, params: dict[str, Any]) -> str:
    if tool == "remove_bg":
        if str(params.get("type", "auto")) in ("ai", "auto"):
            return "remove_bg_ai"
        return "remove_bg"
    if tool == "vectorize":
        if str(params.get("mode", "outline")) == "centerline":
            return "vectorize_centerline"
        return "vectorize"
    return tool


class JobScheduler:
    def __init__(
        self,
        paths: AppPaths,
        db: Database,
        broker: EventBroker,
        *,
        max_workers: int | None = None,
        heartbeat_timeout: float = 60.0,
        start_timeout: float = 15.0,
    ) -> None:
        self.paths = paths
        self.db = db
        self.broker = broker
        self.max_workers = max(1, int(max_workers or default_workers()))
        self.heartbeat_timeout = heartbeat_timeout
        self.start_timeout = start_timeout

        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None
        self._started = False

        self._ctx: Any = None
        self._event_queue: Any = None
        self._workers: list[dict[str, Any]] = []

        self._pending: list[dict[str, Any]] = []
        self._running: dict[str, dict[str, Any]] = {}
        self._queued_items: set[int] = set()
        self._running_items: set[int] = set()
        self._counter = 0

    # ------------------------------------------------------------- lifecycle
    def start(self) -> None:
        with self._lock:
            if self._started:
                return
            ensure_dirs(self.paths)
            self._recover_jobs()
            self._ctx = multiprocessing.get_context("spawn")
            self._event_queue = self._ctx.Queue()
            self._workers = [
                self._new_worker(index) for index in range(self.max_workers)
            ]
            self._stop_event.clear()
            self._started = True
            self._thread = threading.Thread(
                target=self._run, name="rmbg-orchestrator", daemon=True
            )
            self._thread.start()

    def _recover_jobs(self) -> None:
        for job in self.db.jobs_for_recovery():
            job_id = job["id"]
            if job["status"] == "cancelling" or job.get("cancel_requested"):
                self.db.mark_pending_items_cancelled(job_id)
                self.db.refresh_job_counts(job_id)
                self.db.update_job(job_id, status="cancelling")
            else:
                self.db.mark_running_items_pending(job_id)

    def shutdown(self) -> None:
        with self._lock:
            if not self._started:
                return
            self._started = False
            self._stop_event.set()
            self._wake.set()
            thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=5)
        with self._lock:
            self._thread = None
            # devolve itens em execução para a fila persistida
            jobs_touched: set[int] = set()
            for entry in self._running.values():
                try:
                    self.db.update_item(
                        entry["item_id"],
                        status="pending",
                        step="Interrompido — será retomado",
                        step_index=0,
                        progress=None,
                        worker_pid=None,
                        started_at=None,
                    )
                    jobs_touched.add(entry["job_id"])
                except Exception:
                    pass
            self._running.clear()
            self._pending.clear()
            self._queued_items.clear()
            self._running_items.clear()
            for job_id in jobs_touched:
                job = self.db.get_job(job_id, include_logs=False)
                if job and job["status"] == "running":
                    self.db.update_job(job_id, status="queued")
            for slot in self._workers:
                self._terminate_process(slot)
            self._workers.clear()
            if self._event_queue is not None:
                try:
                    self._event_queue.close()
                    self._event_queue.cancel_join_thread()
                except Exception:
                    pass
            self._event_queue = None
            self._ctx = None

    def _terminate_process(self, slot: dict[str, Any]) -> None:
        proc = slot.get("process")
        slot["task_id"] = None
        if proc is not None:
            try:
                if proc.is_alive():
                    proc.terminate()
                    proc.join(timeout=2)
                    if proc.is_alive():
                        proc.kill()
                        proc.join(timeout=1)
            except Exception:
                pass
        queue = slot.pop("task_queue", None)
        if queue is not None:
            try:
                queue.close()
                queue.cancel_join_thread()
            except Exception:
                pass

    def _new_worker(self, index: int) -> dict[str, Any]:
        # Cada worker tem sua própria fila: somente ele consome as tarefas
        # despachadas para o slot dele (sem disputa/duplicidade de dono).
        task_queue = self._ctx.Queue()
        proc = self._ctx.Process(
            target=worker_main,
            args=(task_queue, self._event_queue),
            name=f"rmbg-worker-{index}",
            daemon=True,
        )
        proc.start()
        return {
            "index": index,
            "process": proc,
            "task_id": None,
            "task_queue": task_queue,
            "respawn_at": 0.0,
        }

    def _replace_worker(self, slot: dict[str, Any]) -> None:
        self._terminate_process(slot)
        fresh = self._new_worker(slot["index"])
        slot.clear()
        slot.update(fresh)
        slot["respawn_at"] = time.monotonic() + 1.0

    def _slot_by_index(self, index: int | None) -> dict[str, Any] | None:
        if index is None:
            return None
        return next((s for s in self._workers if s["index"] == index), None)

    # --------------------------------------------------------------- helpers
    def _publish_job(self, job_id: int) -> dict[str, Any] | None:
        job = self.db.get_job(job_id, include_logs=False)
        if job is None:
            return None
        summary = summarize_job(job, job["items"])
        self.broker.publish(job_id, "job", {"job": summary})
        return summary

    def _publish_item(self, job_id: int, item_id: int) -> None:
        item = self.db.get_item(item_id)
        job = self.db.get_job(job_id, include_logs=False)
        if item is None or job is None:
            return
        summary = summarize_job(job, job["items"])
        self.broker.publish(
            job_id,
            "item",
            {"job": summary, "item": present_item(self.paths, item)},
            item_id=item_id,
        )

    def _job_detail(self, job_id: int) -> dict[str, Any]:
        job = self.db.get_job(job_id, include_logs=True, include_items=True)
        if job is None:
            raise JobNotFoundError(f"Job {job_id} não encontrado")
        return present_job(self.paths, job)

    def _lane_limit(self, lane: str) -> int:
        return max(
            1, min(int(TOOL_CONCURRENCY.get(lane, self.max_workers)), self.max_workers)
        )

    def _lane_running(self, lane: str) -> int:
        return sum(1 for entry in self._running.values() if entry["lane"] == lane)

    # -------------------------------------------------------------- commands
    def notify_new_job(self, job_id: int) -> None:
        with self._lock:
            self._publish_job(job_id)
            self._wake.set()

    def pause_job(self, job_id: int) -> dict[str, Any]:
        with self._lock:
            job = self.db.get_job(job_id, include_logs=False)
            if job is None:
                raise JobNotFoundError("Job não encontrado.")
            if job["status"] not in ("queued", "running"):
                raise InvalidStateError(
                    f"Não é possível pausar um job com status '{job['status']}'."
                )
            removed = [t for t in self._pending if t["job_id"] == job_id]
            self._pending = [t for t in self._pending if t["job_id"] != job_id]
            for task in removed:
                self._queued_items.discard(task["item_id"])
            self.db.update_job(job_id, status="paused")
            self._publish_job(job_id)
            self._wake.set()
            return self._job_detail(job_id)

    def resume_job(self, job_id: int) -> dict[str, Any]:
        with self._lock:
            job = self.db.get_job(job_id, include_logs=False)
            if job is None:
                raise JobNotFoundError("Job não encontrado.")
            if job["status"] not in ("paused", "cancelled"):
                raise InvalidStateError(
                    f"Não é possível retomar um job com status '{job['status']}'."
                )
            for item in job["items"]:
                if item["status"] == "cancelled":
                    fields = dict(
                        status="pending",
                        step=None,
                        step_index=0,
                        progress=None,
                        error=None,
                        worker_pid=None,
                        started_at=None,
                        finished_at=None,
                        duration_ms=None,
                        metrics=None,
                    )
                    self.db.update_item(item["id"], **fields)
                    self._publish_item(job_id, item["id"])
            update_fields: dict[str, Any] = {
                "status": "queued",
                "cancel_requested": 0,
                "finished_at": None,
                "error": None,
            }
            if job["status"] == "cancelled" or not job.get("started_at"):
                # Retomada de job cancelado (ou sem início): começa um novo
                # ciclo de execução; o tempo da tentativa anterior não conta.
                update_fields["started_at"] = None
            else:
                # Retomada de pausa: desconta o tempo em que ficou pausado,
                # mantendo o tempo ativo acumulado e o ETA coerentes.
                started = _parse_iso_dt(job.get("started_at"))
                paused_at = _parse_iso_dt(job.get("updated_at"))
                if started is not None and paused_at is not None:
                    paused_for = max(
                        0.0, (datetime.now().astimezone() - paused_at).total_seconds()
                    )
                    update_fields["started_at"] = (
                        started + timedelta(seconds=paused_for)
                    ).isoformat(timespec="milliseconds")
            self.db.update_job(job_id, **update_fields)
            self._publish_job(job_id)
            self._wake.set()
            return self._job_detail(job_id)

    def cancel_job(self, job_id: int, *, force: bool = False) -> dict[str, Any]:
        with self._lock:
            job = self.db.get_job(job_id, include_logs=False)
            if job is None:
                raise JobNotFoundError("Job não encontrado.")
            if job["status"] in TERMINAL_JOB_STATUSES:
                # Cancelamento idempotente: se já terminou, devolve o estado atual.
                return self._job_detail(job_id)
            if job["status"] == "cancelling" and not force:
                return self._job_detail(job_id)

            self.db.update_job(job_id, status="cancelling", cancel_requested=1)
            removed = [t for t in self._pending if t["job_id"] == job_id]
            self._pending = [t for t in self._pending if t["job_id"] != job_id]
            for task in removed:
                self._queued_items.discard(task["item_id"])

            ts = now_iso()
            for item in job["items"]:
                if item["status"] == "pending":
                    self.db.update_item(
                        item["id"],
                        status="cancelled",
                        step="Cancelado",
                        progress=0.0,
                        finished_at=ts,
                    )
                    self._publish_item(job_id, item["id"])

            running_here = [
                (tid, entry)
                for tid, entry in self._running.items()
                if entry["job_id"] == job_id
            ]
            remaining_running: list[str] = []
            for tid, entry in running_here:
                # Força encerra qualquer worker em execução; cancelamento normal
                # também descarta tarefas que ainda nem começaram (evita presas
                # em "Aguardando worker").
                must_stop = force or not entry.get("started")
                if not must_stop:
                    remaining_running.append(tid)
                    continue
                slot = self._slot_by_index(entry.get("slot_index"))
                if slot is not None:
                    # Encerra o worker dono real da tarefa; o watchdog/orquestrador
                    # recria o processo na thread correta.
                    self._terminate_process(slot)
                    slot["respawn_at"] = 0.0
                self._running.pop(tid, None)
                self._running_items.discard(entry["item_id"])
                duration_ms = int(
                    (time.monotonic() - entry["dispatched_at"]) * 1000
                )
                label = "Cancelado (forçado)" if force else "Cancelado"
                self.db.update_item(
                    entry["item_id"],
                    status="cancelled",
                    step=label,
                    progress=0.0,
                    error=label if force else None,
                    finished_at=now_iso(),
                    duration_ms=duration_ms,
                    worker_pid=None,
                )
                self._publish_item(job_id, entry["item_id"])

            self.db.refresh_job_counts(job_id)
            if not remaining_running:
                self._maybe_finalize_job(job_id)
            self._publish_job(job_id)
            self._wake.set()
            return self._job_detail(job_id)

    def retry_job(self, job_id: int) -> dict[str, Any]:
        with self._lock:
            job = self.db.get_job(job_id, include_logs=False)
            if job is None:
                raise JobNotFoundError("Job não encontrado.")
            failed = [item for item in job["items"] if item["status"] == "failed"]
            if not failed:
                raise InvalidStateError("Não há itens com falha para repetir.")
            if job["status"] in ("running", "cancelling", "paused", "queued"):
                raise InvalidStateError(
                    f"Não é possível repetir falhas com o job em '{job['status']}'."
                )
            for item in failed:
                self.db.update_item(
                    item["id"],
                    status="pending",
                    step=None,
                    step_index=0,
                    progress=None,
                    error=None,
                    worker_pid=None,
                    started_at=None,
                    finished_at=None,
                    duration_ms=None,
                    metrics=None,
                )
                self._publish_item(job_id, item["id"])
            self.db.update_job(
                job_id,
                status="queued",
                cancel_requested=0,
                started_at=None,
                finished_at=None,
                error=None,
            )
            self._publish_job(job_id)
            self._wake.set()
            return self._job_detail(job_id)

    # ------------------------------------------------------------ orchestrator
    def _run(self) -> None:
        while not self._stop_event.is_set():
            try:
                self._tick()
            except Exception as exc:  # pragma: no cover - proteção do loop
                import traceback

                traceback.print_exc()
                try:
                    print(f"[scheduler] erro no tick: {exc}", flush=True)
                except Exception:
                    pass
            self._wake.wait(0.12)
            self._wake.clear()

    def _tick(self) -> None:
        with self._lock:
            if self._stop_event.is_set():
                return
            self._drain_events()
            self._watchdog()
            self._finalize_cancelling()
            self._load_pending()
            self._dispatch()

    def _drain_events(self) -> None:
        if self._event_queue is None:
            return
        for _ in range(500):
            try:
                event = self._event_queue.get_nowait()
            except Exception:
                break
            try:
                self._handle_event(event)
            except Exception:  # pragma: no cover
                import traceback

                traceback.print_exc()

    def _handle_event(self, event: dict[str, Any]) -> None:
        kind = event.get("kind")
        task_id = event.get("task_id")
        job_id = event.get("job_id")
        item_id = event.get("item_id")
        entry = self._running.get(task_id) if task_id else None

        if kind == "started":
            if entry is None:
                return
            slot = self._slot_by_index(entry.get("slot_index"))
            pid = event.get("pid")
            if (
                slot is None
                or slot.get("task_id") != task_id
                or slot["process"].pid != pid
            ):
                return
            entry["started"] = True
            entry["pid"] = pid
            entry["last_heartbeat"] = time.monotonic()
            if item_id is not None:
                self.db.update_item(
                    item_id, worker_pid=event.get("pid"), started_at=now_iso()
                )
                self._publish_item(job_id, item_id)
            return

        if kind == "heartbeat":
            if entry is not None:
                entry["last_heartbeat"] = time.monotonic()
            return

        if kind == "item":
            if entry is None:
                return
            fields = event.get("fields") or {}
            entry["last_heartbeat"] = time.monotonic()
            if item_id is not None and fields:
                self.db.update_item(item_id, **fields)
                self._publish_item(job_id, item_id)
            return

        if kind == "log":
            payload = {
                "level": event.get("level", "info"),
                "message": event.get("message", ""),
            }
            self.broker.publish(job_id, "log", payload, item_id=item_id)
            return

        if kind == "traceback":
            text = str(event.get("text", ""))
            self.broker.publish(
                job_id,
                "log",
                {"level": "debug", "message": text[-2000:]},
                item_id=item_id,
            )
            return

        if kind == "result":
            self._handle_result(event)
            return

    def _handle_result(self, event: dict[str, Any]) -> None:
        task_id = event["task_id"]
        entry = self._running.pop(task_id, None)
        if entry is None:
            return
        job_id = entry["job_id"]
        item_id = entry["item_id"]
        self._running_items.discard(item_id)
        slot = self._slot_by_index(entry.get("slot_index"))
        if slot is not None and slot.get("task_id") == task_id:
            slot["task_id"] = None

        status = event.get("status", "failed")
        fields = dict(event.get("fields") or {})
        fields["status"] = "succeeded" if status == "succeeded" else "failed"
        fields["finished_at"] = now_iso()
        fields["worker_pid"] = None
        if fields["status"] == "succeeded":
            fields.setdefault("step", "Concluído")
            fields.setdefault("progress", 1.0)
            fields["error"] = None
        else:
            fields["step"] = "Falhou"
            fields["progress"] = 0.0
            fields.setdefault("error", "Falha ao processar")
        if "duration_ms" not in fields or fields["duration_ms"] is None:
            fields["duration_ms"] = int(
                (time.monotonic() - entry["dispatched_at"]) * 1000
            )
        self.db.update_item(item_id, **fields)
        self.db.refresh_job_counts(job_id)
        self._maybe_finalize_job(job_id)
        self._publish_item(job_id, item_id)
        self._publish_job(job_id)

    def _maybe_finalize_job(self, job_id: int) -> bool:
        job = self.db.get_job(job_id, include_logs=False)
        if job is None or job["status"] in TERMINAL_JOB_STATUSES:
            return False
        items = job["items"]
        if not items or any(
            item["status"] not in TERMINAL_ITEM_STATUSES for item in items
        ):
            return False
        succeeded = sum(1 for i in items if i["status"] == "succeeded")
        failed = sum(1 for i in items if i["status"] == "failed")
        cancelled = sum(1 for i in items if i["status"] == "cancelled")
        self.db.update_job(
            job_id, succeeded=succeeded, failed=failed, cancelled=cancelled
        )
        if job["cancel_requested"] or job["status"] == "cancelling":
            status = "cancelled" if succeeded < len(items) else "completed"
        elif failed == 0 and cancelled == 0:
            status = "completed"
        elif succeeded == 0 and failed > 0 and cancelled == 0:
            status = "failed"
        elif succeeded == 0 and cancelled > 0 and failed == 0:
            status = "cancelled"
        else:
            status = "partial"
        error = None
        if status == "failed":
            error = f"{failed} de {len(items)} itens falharam"
        elif status == "partial":
            error = (
                f"{failed + cancelled} de {len(items)} itens não foram concluídos"
            )
        self.db.update_job(
            job_id, status=status, finished_at=now_iso(), error=error
        )
        return True

    def _fail_running_task(
        self, task_id: str, message: str, *, kill_worker: bool = True
    ) -> None:
        entry = self._running.pop(task_id, None)
        if entry is None:
            return
        self._running_items.discard(entry["item_id"])
        if kill_worker:
            slot = self._slot_by_index(entry.get("slot_index"))
            if slot is not None and slot.get("task_id") == task_id:
                self._replace_worker(slot)
        duration_ms = int((time.monotonic() - entry["dispatched_at"]) * 1000)
        self.db.update_item(
            entry["item_id"],
            status="failed",
            step="Falhou",
            progress=0.0,
            error=message,
            finished_at=now_iso(),
            duration_ms=duration_ms,
            worker_pid=None,
        )
        self.db.refresh_job_counts(entry["job_id"])
        self._maybe_finalize_job(entry["job_id"])
        self._publish_item(entry["job_id"], entry["item_id"])
        self._publish_job(entry["job_id"])

    def _watchdog(self) -> None:
        now = time.monotonic()
        # workers mortos
        for slot in list(self._workers):
            proc = slot["process"]
            if proc.is_alive():
                continue
            if now < slot.get("respawn_at", 0):
                continue
            task_id = slot.get("task_id")
            if task_id:
                self._fail_running_task(
                    task_id,
                    "Worker encerrado inesperadamente. Use 'Repetir falhas'.",
                    kill_worker=False,
                )
            self._replace_worker(slot)
        # heartbeat / início da tarefa
        for task_id, entry in list(self._running.items()):
            if not entry.get("started"):
                if now - entry["dispatched_at"] > self.start_timeout:
                    self._fail_running_task(
                        task_id,
                        "Worker não iniciou a tarefa a tempo.",
                        kill_worker=True,
                    )
                continue
            last = entry.get("last_heartbeat", entry["dispatched_at"])
            if now - last > self.heartbeat_timeout:
                self._fail_running_task(
                    task_id, "Tempo limite sem resposta do worker."
                )

    def _finalize_cancelling(self) -> None:
        for job in self.db.list_jobs(limit=500, statuses={"cancelling"}):
            job_id = job["id"]
            has_running = any(
                entry["job_id"] == job_id for entry in self._running.values()
            )
            if not has_running:
                if self._maybe_finalize_job(job_id):
                    self._publish_job(job_id)

    def _load_pending(self) -> None:
        jobs = self.db.list_jobs(limit=500, statuses={"queued", "running"})
        for job in reversed(jobs):
            job_id = job["id"]
            if job["status"] == "queued":
                fields: dict[str, Any] = {"status": "running"}
                if not job.get("started_at"):
                    fields["started_at"] = now_iso()
                self.db.update_job(job_id, **fields)
                self._publish_job(job_id)
            items = self.db.list_items(job_id)
            params = job.get("params") or {}
            tool = job["tool"]
            lane = lane_for(tool, params)
            for item in items:
                item_id = item["id"]
                if item["status"] != "pending":
                    continue
                if item_id in self._queued_items or item_id in self._running_items:
                    continue
                self._counter += 1
                task = {
                    "task_id": f"{job_id}-{item_id}-{self._counter}",
                    "job_id": job_id,
                    "item_id": item_id,
                    "tool": tool,
                    "params": params,
                    "lane": lane,
                    "base": str(self.paths.base),
                    "input_path": item["input_path"],
                    "original_path": item.get("original_path"),
                    "output_path": item.get("output_path"),
                    "keep_in_inbox": bool(job.get("keep_in_inbox")),
                    "attempts": int(item.get("attempts") or 0) + 1,
                }
                self._pending.append(task)
                self._queued_items.add(item_id)
            if items and all(
                item["status"] in TERMINAL_ITEM_STATUSES for item in items
            ):
                if self._maybe_finalize_job(job_id):
                    self._publish_job(job_id)

    def _dispatch(self) -> None:
        while self._pending:
            free_slot = next(
                (
                    slot
                    for slot in self._workers
                    if slot["task_id"] is None and slot["process"].is_alive()
                ),
                None,
            )
            if free_slot is None:
                break
            chosen_index = None
            for index, task in enumerate(self._pending):
                lane = task["lane"]
                if self._lane_running(lane) < self._lane_limit(lane):
                    chosen_index = index
                    break
            if chosen_index is None:
                break
            task = self._pending.pop(chosen_index)
            item_id = task["item_id"]
            job_id = task["job_id"]
            task_id = task["task_id"]
            self._queued_items.discard(item_id)
            now = time.monotonic()
            self._running[task_id] = {
                "task_id": task_id,
                "job_id": job_id,
                "item_id": item_id,
                "tool": task["tool"],
                "lane": task["lane"],
                "slot_index": free_slot["index"],
                "started": False,
                "dispatched_at": now,
                "last_heartbeat": now,
                "pid": None,
            }
            self._running_items.add(item_id)
            free_slot["task_id"] = task_id
            ts = now_iso()
            self.db.update_item(
                item_id,
                status="running",
                step="Aguardando worker",
                progress=None,
                attempts=task["attempts"],
                started_at=ts,
                finished_at=None,
                duration_ms=None,
                error=None,
                worker_pid=None,
                metrics=None,
            )
            try:
                task_queue = free_slot.get("task_queue")
                if task_queue is None:
                    raise RuntimeError("worker sem fila de tarefas")
                task_queue.put(task)
            except Exception as exc:
                self._running.pop(task_id, None)
                self._running_items.discard(item_id)
                free_slot["task_id"] = None
                self.db.update_item(
                    item_id,
                    status="failed",
                    step="Falhou",
                    error=f"Falha ao enfileirar tarefa: {exc}",
                    finished_at=now_iso(),
                    progress=0.0,
                )
                self.db.refresh_job_counts(job_id)
                self._maybe_finalize_job(job_id)
                self._publish_job(job_id)
                continue
            self._publish_item(job_id, item_id)

    # ------------------------------------------------------------------ health
    def health(self) -> dict[str, Any]:
        with self._lock:
            return {
                "running": self._started,
                "max_workers": self.max_workers,
                "alive_workers": sum(
                    1
                    for slot in self._workers
                    if slot["process"].is_alive()
                ),
                "pending_tasks": len(self._pending),
                "running_tasks": len(self._running),
                "active_jobs": len(
                    self.db.list_jobs(limit=100, statuses=set(ACTIVE_JOB_STATUSES))
                ),
                "tool_concurrency": dict(TOOL_CONCURRENCY),
                "steps": TOOL_STEPS,
            }
