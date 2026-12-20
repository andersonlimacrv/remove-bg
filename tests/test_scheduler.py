from __future__ import annotations

import json
import re
import time
from contextlib import contextmanager

from fastapi.testclient import TestClient

from app.db import Database
from app.server import create_app
from tests.conftest import make_noisy_image, make_solid_image


@contextmanager
def slow_client(paths, monkeypatch, *, delay_ms=250, workers=2):
    monkeypatch.setenv("REMOVE_BG_WORKER_DELAY_MS", str(delay_ms))
    app = create_app(paths=paths, workers=workers)
    with TestClient(app) as client:
        yield client


def wait_status(client: TestClient, job_id: int, statuses: set[str], timeout: float = 25.0) -> dict:
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        last = client.get(f"/api/jobs/{job_id}").json()
        if last["status"] in statuses:
            return last
        time.sleep(0.05)
    raise AssertionError(f"Job {job_id} não atingiu {statuses}: {last}")


def add_images(paths, count: int, prefix: str = "img"):
    for i in range(count):
        make_solid_image(paths.images_dir / f"{prefix}{i}.png")


def create_job(client: TestClient, files=None, params=None):
    body = {
        "tool": "remove_bg",
        "params": params or {"type": "color", "color": "white", "tolerance": 15},
    }
    if files is not None:
        body["files"] = files
    response = client.post("/api/jobs", json=body)
    assert response.status_code == 202, response.text
    return response.json()["id"]


def test_pause_and_resume(paths, monkeypatch):
    add_images(paths, 4)
    with slow_client(paths, monkeypatch) as client:
        job_id = create_job(client)
        time.sleep(0.05)
        paused = client.post(f"/api/jobs/{job_id}/pause")
        assert paused.status_code == 200
        assert paused.json()["status"] == "paused"
        assert client.post(f"/api/jobs/{job_id}/pause").status_code == 409

        job = wait_status(client, job_id, {"paused"})
        # aguarda itens em execução terminarem; itens pendentes ficam parados
        deadline = time.time() + 4
        while time.time() < deadline:
            job = client.get(f"/api/jobs/{job_id}").json()
            if job["running"] == 0 and job["pending"] >= 1:
                break
            time.sleep(0.1)
        assert job["status"] == "paused"
        assert job["pending"] >= 1
        assert job["running"] == 0

        resumed = client.post(f"/api/jobs/{job_id}/resume")
        assert resumed.status_code == 200
        job = wait_status(client, job_id, {"completed", "partial", "failed", "cancelled"})
        assert job["status"] == "completed"
        assert job["succeeded"] == 4
        # originais não foram movidos duas vezes
        assert len(list((paths.base / "originals").glob("*/*.png"))) == 4


def test_cancel_and_resume(paths, monkeypatch):
    add_images(paths, 4)
    with slow_client(paths, monkeypatch) as client:
        job_id = create_job(client)
        time.sleep(0.05)
        cancelled = client.post(f"/api/jobs/{job_id}/cancel", json={})
        assert cancelled.status_code == 200
        job = wait_status(client, job_id, {"cancelled", "partial", "completed"})
        assert job["status"] == "cancelled"
        assert job["cancelled"] >= 1
        assert any(i["status"] == "cancelled" for i in job["items"])

        # repetir falhas não se aplica a cancelados
        assert client.post(f"/api/jobs/{job_id}/retry").status_code == 409

        resumed = client.post(f"/api/jobs/{job_id}/resume")
        assert resumed.status_code == 200
        job = wait_status(client, job_id, {"completed", "partial", "failed", "cancelled"})
        assert job["status"] == "completed"
        assert job["succeeded"] == 4


def test_force_cancel(paths, monkeypatch):
    add_images(paths, 4)
    with slow_client(paths, monkeypatch, delay_ms=800, workers=2) as client:
        job_id = create_job(client)
        time.sleep(0.15)
        response = client.post(f"/api/jobs/{job_id}/cancel", json={"force": True})
        assert response.status_code == 200
        job = wait_status(client, job_id, {"cancelled", "partial", "completed"})
        assert job["status"] == "cancelled"
        assert job["running"] == 0
        # workers continuam saudáveis após terminate/respawn
        time.sleep(0.4)
        health = client.get("/api/health").json()
        assert health["scheduler"]["alive_workers"] == 2
        # retomar conclui tudo
        client.post(f"/api/jobs/{job_id}/resume")
        job = wait_status(client, job_id, {"completed", "partial", "failed", "cancelled"})
        assert job["status"] == "completed"
        assert job["succeeded"] == 4


def test_retry_failed_items(paths, monkeypatch):
    # cria imagem inválida direto na inbox e um job via API não passa upload;
    # então criamos o job direto no banco para simular falha de processamento
    bad = paths.images_dir / "corrupt.png"
    bad.write_bytes(b"nao e imagem")
    with slow_client(paths, monkeypatch, delay_ms=0) as client:
        app = client.app
        db: Database = app.state.db
        job_id = db.create_job(
            "compress", {"quality": 80, "format": None, "keep_format": False, "lossless": False},
            [bad],
        )
        app.state.scheduler.notify_new_job(job_id)
        job = wait_status(client, job_id, {"failed"})
        assert job["status"] == "failed"
        item = job["items"][0]
        assert item["status"] == "failed"
        assert item["error"]

        # corrige o arquivo e repete as falhas
        make_solid_image(bad)
        retried = client.post(f"/api/jobs/{job_id}/retry")
        assert retried.status_code == 200
        job = wait_status(client, job_id, {"completed", "partial", "failed"})
        assert job["status"] == "completed"
        assert job["items"][0]["status"] == "succeeded"
        # retry sem falhas -> 409
        assert client.post(f"/api/jobs/{job_id}/retry").status_code == 409
        # não é possível pausar job finalizado
        assert client.post(f"/api/jobs/{job_id}/pause").status_code == 409


def test_recovery_after_restart(paths, monkeypatch):
    monkeypatch.setenv("REMOVE_BG_WORKER_DELAY_MS", "0")
    img = make_solid_image(paths.images_dir / "r.png")
    db = Database(paths.db_path)
    db.initialize()
    job_id = db.create_job(
        "remove_bg", {"type": "color", "color": "white", "tolerance": 15}, [img]
    )
    db.update_job(job_id, status="running", started_at="2026-01-01T10:00:00+00:00")
    item = db.list_items(job_id)[0]
    db.update_item(
        item["id"], status="running", step="Arquivando original", step_index=1, attempts=1
    )
    # simula servidor novo após queda: recupera item running -> pending e processa
    app = create_app(paths=paths, workers=1)
    with TestClient(app) as client:
        deadline = time.time() + 20
        while time.time() < deadline:
            job = client.get(f"/api/jobs/{job_id}").json()
            if job["status"] in ("completed", "failed", "partial", "cancelled"):
                break
            time.sleep(0.1)
        assert job["status"] == "completed"
        assert job["items"][0]["status"] == "succeeded"
        assert job["items"][0]["attempts"] >= 2


def test_parallelism_two_workers(paths, monkeypatch):
    add_images(paths, 2, "par")
    with slow_client(paths, monkeypatch, delay_ms=350, workers=2) as client:
        start = time.time()
        job_id = create_job(client)
        job = wait_status(client, job_id, {"completed", "failed", "partial"})
        elapsed = time.time() - start
        assert job["status"] == "completed"
        # 2 itens de ~350ms em paralelo devem terminar bem antes de 2x o tempo + overhead
        assert elapsed < 2.5


def test_force_cancel_kills_correct_worker_and_resume_completes(paths, monkeypatch):
    """Regressão: force cancel precisa matar o worker real e resume deve voltar a executar."""
    img = make_noisy_image(paths.images_dir / "alvo.png")
    with slow_client(paths, monkeypatch, delay_ms=700, workers=2) as client:
        response = client.post(
            "/api/jobs",
            json={
                "tool": "compress",
                "params": {"quality": 80, "format": "webp"},
                "files": ["alvo.png"],
                "keep_in_inbox": True,
            },
        )
        job_id = response.json()["id"]

        # espera o worker real confirmar o início da tarefa
        deadline = time.time() + 8
        item = None
        while time.time() < deadline:
            job = client.get(f"/api/jobs/{job_id}").json()
            item = job["items"][0]
            if item.get("worker_pid") is not None:
                break
            time.sleep(0.05)
        assert item and item["worker_pid"] is not None, "worker não iniciou a tarefa"

        original_started = job["started_at"]
        cancelled = client.post(f"/api/jobs/{job_id}/cancel", json={"force": True})
        assert cancelled.status_code == 200
        job = wait_status(client, job_id, {"cancelled", "partial", "completed"})
        assert job["status"] == "cancelled"
        assert job["items"][0]["status"] == "cancelled"
        cancelled_detail = client.get(f"/api/jobs/{job_id}").json()
        old_last_seq = cancelled_detail["last_event_seq"]
        assert isinstance(old_last_seq, int) and old_last_seq > 0

        # o worker antigo foi morto: não pode gerar saída depois do cancelamento
        time.sleep(1.1)
        assert list(paths.compressed_dir.rglob("*.webp")) == []
        assert img.exists()  # cópia na inbox preservada

        # retomar deve realmente voltar a processar e concluir
        resumed = client.post(f"/api/jobs/{job_id}/resume")
        assert resumed.status_code == 200
        job = wait_status(client, job_id, {"completed", "partial", "failed", "cancelled"}, timeout=15)
        assert job["status"] == "completed"
        assert job["items"][0]["status"] == "succeeded"
        assert job["items"][0]["attempts"] >= 2
        # tempo do job recomeça no novo ciclo (não soma a pausa/cancelamento antigo)
        assert job["started_at"] != original_started
        assert job["elapsed_seconds"] is not None and job["elapsed_seconds"] < 5
        outputs = list(paths.compressed_dir.rglob("*.webp"))
        assert len(outputs) == 1
        assert re.search(r"_\d{6}\.webp$", outputs[0].name)  # timestamp abreviado

        # SSE sem `after` em job retomado não pode retornar o ciclo antigo (cancelled)
        with client.stream("GET", f"/api/jobs/{job_id}/events") as response:
            replayed = [
                json.loads(line[6:])
                for line in response.iter_lines()
                if line.startswith("data: ")
            ]
        assert replayed
        assert replayed[-1]["payload"]["job"]["status"] == "completed"
        assert all(
            e["payload"]["job"]["status"] != "cancelled"
            for e in replayed
            if e["type"] == "job"
        )
        assert all(e["seq"] > old_last_seq for e in replayed)

        # SSE a partir do snapshot atual também conclui no ciclo novo
        current = client.get(f"/api/jobs/{job_id}").json()
        with client.stream(
            "GET", f"/api/jobs/{job_id}/events?after={current['last_event_seq']}"
        ) as response:
            tail = [
                json.loads(line[6:])
                for line in response.iter_lines()
                if line.startswith("data: ")
            ]
        assert tail and tail[-1]["payload"]["job"]["status"] == "completed"


def test_force_cancel_resume_and_normal_cancel_do_not_get_stuck(paths, monkeypatch):
    make_solid_image(paths.images_dir / "fluxo.png")
    with slow_client(paths, monkeypatch, delay_ms=600, workers=1) as client:
        job_id = create_job(client, files=["fluxo.png"], params={"type": "color", "color": "white", "tolerance": 15})
        # espera o worker iniciar a primeira tentativa
        deadline = time.time() + 8
        while time.time() < deadline:
            job = client.get(f"/api/jobs/{job_id}").json()
            if job["items"][0].get("worker_pid") is not None:
                break
            time.sleep(0.05)
        assert client.post(f"/api/jobs/{job_id}/cancel", json={"force": True}).status_code == 200
        assert wait_status(client, job_id, {"cancelled"})["status"] == "cancelled"

        assert client.post(f"/api/jobs/{job_id}/resume").status_code == 200
        # espera o novo worker iniciar a tarefa retomada
        deadline = time.time() + 8
        while time.time() < deadline:
            job = client.get(f"/api/jobs/{job_id}").json()
            if job["status"] == "running" and job["items"][0].get("worker_pid") is not None:
                break
            time.sleep(0.05)
        assert job["items"][0].get("worker_pid") is not None

        normal = client.post(f"/api/jobs/{job_id}/cancel", json={})
        assert normal.status_code == 200
        # cancelamento normal não pode ficar preso em 'cancelling'
        job = wait_status(client, job_id, {"cancelled", "completed", "partial", "failed"}, timeout=15)
        assert job["status"] in ("cancelled", "completed")
        assert job["running"] == 0 and job["pending"] == 0

        # cancelamento repetido em job terminal é idempotente (sem 409)
        again = client.post(f"/api/jobs/{job_id}/cancel", json={})
        assert again.status_code == 200
        assert again.json()["status"] == job["status"]
