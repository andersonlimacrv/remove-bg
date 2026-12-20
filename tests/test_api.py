from __future__ import annotations

import io
import json
import time
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.server import create_app
from tests.conftest import make_noisy_image, make_solid_image


@contextmanager
def client_for(paths, *, workers=1):
    app = create_app(paths=paths, workers=workers)
    with TestClient(app) as client:
        yield client


def wait_job(client: TestClient, job_id: int, timeout: float = 25.0) -> dict:
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        last = client.get(f"/api/jobs/{job_id}").json()
        if last["status"] in ("completed", "partial", "failed", "cancelled"):
            return last
        time.sleep(0.1)
    raise AssertionError(f"Job {job_id} não terminou: {last}")


def png_bytes(size=(80, 60), color=(200, 30, 30), mode="RGB") -> bytes:
    buf = io.BytesIO()
    Image.new(mode, size, color).save(buf, format="PNG")
    return buf.getvalue()


def test_health_inbox_upload_analyze_delete(paths):
    img = make_solid_image(paths.images_dir / "existing.png")
    with client_for(paths) as client:
        health = client.get("/api/health").json()
        assert health["name"] == "remove-bg"
        assert health["scheduler"]["max_workers"] == 1
        assert health["tools"] == ["remove_bg", "compress", "avatar", "vectorize"]

        inbox = client.get("/api/inbox").json()
        assert [f["name"] for f in inbox["files"]] == ["existing.png"]
        assert inbox["files"][0]["width"] == 120

        upload = client.post(
            "/api/uploads",
            files=[
                ("files", ("novo.png", png_bytes(), "image/png")),
                ("files", ("ruim.txt", b"abc", "text/plain")),
                ("files", ("falsa.png", b"not an image", "image/png")),
            ],
        )
        assert upload.status_code == 200
        body = upload.json()
        assert [u["name"] for u in body["uploaded"]] == ["novo.png"]
        assert len(body["errors"]) == 2

        # upload duplicado ganha sufixo
        again = client.post(
            "/api/uploads",
            files=[("files", ("novo.png", png_bytes(), "image/png"))],
        )
        assert again.json()["uploaded"][0]["name"] == "novo-1.png"

        analysis = client.post("/api/analyze", json={"files": ["novo.png"]}).json()
        assert analysis["count"] == 1
        assert analysis["results"][0]["skip_suggested"] is True

        assert client.get("/api/inbox/novo.png").status_code == 200
        assert client.delete("/api/inbox/novo.png").status_code == 200
        assert client.get("/api/inbox/novo.png").status_code == 404
        assert img.exists()


def test_settings_and_param_validation(paths):
    make_solid_image(paths.images_dir / "a.png")
    with client_for(paths) as client:
        settings = client.get("/api/settings").json()["settings"]
        assert settings == {
            "theme": "default",
            "color_mode": "dark",
            "keep_in_inbox": True,
        }
        updated = client.put(
            "/api/settings",
            json={"theme": "catppuccin", "color_mode": "light", "keep_in_inbox": True},
        ).json()["settings"]
        assert updated["theme"] == "catppuccin"
        assert updated["color_mode"] == "light"
        assert updated["keep_in_inbox"] is True
        assert client.put("/api/settings", json={"color_mode": "blue"}).status_code == 400
        assert client.put("/api/settings", json={"theme": "bad theme!"}).status_code == 400

        assert client.post("/api/jobs", json={"tool": "nope", "params": {}}).status_code == 400
        assert (
            client.post(
                "/api/jobs", json={"tool": "remove_bg", "params": {"type": "x"}}
            ).status_code
            == 400
        )
        assert (
            client.post(
                "/api/jobs",
                json={"tool": "vectorize", "params": {"mode": "outline", "colormode": "x"}},
            ).status_code
            == 400
        )
        assert (
            client.post(
                "/api/jobs",
                json={"tool": "compress", "params": {"quality": 999}},
            ).status_code
            == 400
        )
        assert (
            client.post("/api/jobs", json={"tool": "compress", "files": ["../a.png"]}).status_code
            == 400
        )
        assert client.get("/api/jobs/999").status_code == 404
        assert client.post("/api/jobs/999/pause").status_code == 404
        assert client.get("/api/files?category=evil").status_code == 400


def test_jobs_remove_bg_compress_avatar_vectorize(paths):
    make_solid_image(paths.images_dir / "a.png")
    make_solid_image(paths.images_dir / "b.png")
    make_noisy_image(paths.images_dir / "big.png")
    with client_for(paths, workers=2) as client:
        # remove_bg color
        job = client.post(
            "/api/jobs",
            json={
                "tool": "remove_bg",
                "params": {"type": "color", "color": "white", "tolerance": 10},
                "files": ["a.png", "b.png"],
                "keep_in_inbox": True,
            },
        )
        assert job.status_code == 202
        done = wait_job(client, job.json()["id"])
        assert done["status"] == "completed"
        assert done["succeeded"] == 2
        assert done["percent"] == 100.0
        item = done["items"][0]
        assert item["metrics"]["strategy"] == "color"
        assert item["output_url"].startswith("/api/files/no-bg/")
        # keep_in_inbox preservou a inbox
        assert (paths.images_dir / "a.png").is_file()
        preview = client.get(item["output_url"])
        assert preview.status_code == 200
        with Image.open(io.BytesIO(preview.content)) as im:
            assert im.mode == "RGBA"
            assert im.getpixel((0, 0))[3] == 0
        # original arquivado
        archived = Path(item["original_path"])
        assert archived.is_file()
        assert "originals" in archived.parts

        # compress auto
        job = client.post(
            "/api/jobs",
            json={
                "tool": "compress",
                "params": {"quality": 70},
                "files": ["big.png"],
            },
        )
        done = wait_job(client, job.json()["id"])
        assert done["status"] == "completed"
        comp_item = done["items"][0]
        assert comp_item["output_file"]["category"] == "compressed"
        assert client.get(comp_item["output_url"]).status_code == 200
        assert "reduction_pct" in comp_item["metrics"]

        # avatar
        make_noisy_image(paths.images_dir / "avatar.png", size=(1200, 900))
        job = client.post(
            "/api/jobs",
            json={
                "tool": "avatar",
                "params": {"max_size": 80},
                "files": ["avatar.png"],
            },
        )
        done = wait_job(client, job.json()["id"])
        assert done["status"] == "completed"
        avatar_item = done["items"][0]
        assert avatar_item["metrics"]["target_format"] == "webp"
        assert avatar_item["metrics"]["resized"] is True

        # vectorize centerline
        make_solid_image(paths.images_dir / "line.png", shape="line")
        job = client.post(
            "/api/jobs",
            json={
                "tool": "vectorize",
                "params": {"mode": "centerline", "threshold": 128, "stroke_width": 3},
                "files": ["line.png"],
            },
        )
        done = wait_job(client, job.json()["id"])
        assert done["status"] == "completed"
        vec_item = done["items"][0]
        assert vec_item["output_path"].endswith(".svg")
        svg = client.get(vec_item["output_url"])
        assert svg.status_code == 200
        assert "image/svg+xml" in svg.headers["content-type"]
        assert "sandbox" in svg.headers.get("content-security-policy", "")
        assert "pathLength" in svg.text

        # vectorize outline
        make_solid_image(paths.images_dir / "shape.png", shape="line")
        job = client.post(
            "/api/jobs",
            json={
                "tool": "vectorize",
                "params": {"mode": "outline", "colormode": "binary", "preset": "draft"},
                "files": ["shape.png"],
            },
        )
        done = wait_job(client, job.json()["id"])
        assert done["status"] == "completed"
        assert done["items"][0]["metrics"]["backend"] == "vtracer"

        # lista de jobs, ativo e download zip
        jobs = client.get("/api/jobs").json()
        assert len(jobs["jobs"]) >= 5
        assert client.get("/api/jobs/active").json()["job"] is None
        zip_resp = client.get(f"/api/jobs/{done['id']}/download")
        assert zip_resp.status_code == 200
        assert zip_resp.headers["content-type"].startswith("application/zip")
        assert zip_resp.content[:2] == b"PK"

        # galeria
        gallery = client.get("/api/files?category=no-bg").json()
        assert gallery["date"] and len(gallery["files"]) == 2
        assert gallery["files"][0]["url"].startswith("/api/files/no-bg/")
        assert client.get(gallery["files"][0]["url"]).status_code == 200
        assert client.get(gallery["files"][0]["download_url"]).status_code == 200
        assert client.get("/api/files?category=vectorized").json()["files"]
        assert client.get("/api/files/no-bg/2026-01-01/nada.png").status_code == 404


def test_sse_replay_and_static_fallback(tmp_path, paths):
    (paths.web_dir / "assets").mkdir(parents=True)
    (paths.web_dir / "index.html").write_text("<html>app</html>")
    (paths.web_dir / "assets" / "main.js").write_text("console.log('ok')")
    make_solid_image(paths.images_dir / "a.png")
    with client_for(paths) as client:
        assert client.get("/").text == "<html>app</html>"
        assert client.get("/assets/main.js").text == "console.log('ok')"
        assert client.get("/assets/missing.js").status_code == 404
        assert client.get("/qualquer/rota").text == "<html>app</html>"
        assert client.get("/api/desconhecida").status_code == 404

        job = client.post(
            "/api/jobs",
            json={
                "tool": "remove_bg",
                "params": {"type": "color", "color": "white"},
                "files": ["a.png"],
            },
        )
        job_id = job.json()["id"]
        done = wait_job(client, job_id)
        assert done["status"] == "completed"

        with client.stream("GET", f"/api/jobs/{job_id}/events") as response:
            assert response.status_code == 200
            assert response.headers["content-type"].startswith("text/event-stream")
            events = []
            for line in response.iter_lines():
                if line.startswith("data: "):
                    events.append(json.loads(line[6:]))
        assert events
        assert events[0]["type"] == "job"
        assert any(e["type"] == "item" for e in events)
        assert any(e["type"] == "log" for e in events)
        assert events[-1]["payload"]["job"]["status"] == "completed"

        # replay parcial com after
        seq_before_last = events[-2]["seq"]
        with client.stream(
            "GET", f"/api/jobs/{job_id}/events?after={seq_before_last}"
        ) as response:
            partial = [
                json.loads(line[6:])
                for line in response.iter_lines()
                if line.startswith("data: ")
            ]
        assert all(e["seq"] > seq_before_last for e in partial)


def test_path_traversal_rejected(paths):
    (paths.base / "secret.txt").write_text("segredo")
    make_solid_image(paths.images_dir / "ok.png")
    with client_for(paths) as client:
        for url in (
            "/api/inbox/..%2Fsecret.txt",
            "/api/inbox/%2e%2e%2fsecret.txt",
            "/api/files/no-bg/2026-01-01/..%2F..%2F..%2Fsecret.txt",
            "/api/files/no-bg/..%2F2026-01-01/ok.png",
        ):
            response = client.get(url)
            assert response.status_code in (400, 404), (url, response.status_code)
            assert "segredo" not in response.text


def test_delete_gallery_file(paths):
    day = paths.no_bg_dir / "2026-01-02"
    make_solid_image(day / "a.png")
    secret = paths.base / "secret.txt"
    secret.write_text("segredo")
    with client_for(paths) as client:
        listing = client.get("/api/files?category=no-bg&date=2026-01-02").json()
        assert [f["name"] for f in listing["files"]] == ["a.png"]

        response = client.delete("/api/files/no-bg/2026-01-02/a.png")
        assert response.status_code == 200
        assert response.json()["deleted"] == "no-bg/2026-01-02/a.png"
        assert not (day / "a.png").exists()
        assert not day.exists()  # diretório do dia vazio é removido
        assert client.delete("/api/files/no-bg/2026-01-02/a.png").status_code == 404

        # valida categoria/data/extensão e path traversal
        assert client.delete("/api/files/evil/2026-01-02/a.png").status_code == 404
        assert client.delete("/api/files/no-bg/2026-13-99/a.png").status_code == 404
        assert client.delete("/api/files/no-bg/2026-01-02/a.txt").status_code == 404
        assert (
            client.delete("/api/files/no-bg/2026-01-02/..%2F..%2Fsecret.txt").status_code
            in (400, 404, 405)
        )
        assert secret.exists()


def test_avatar_gallery_links_and_delete(paths):
    make_noisy_image(paths.images_dir / "avatar.png", size=(1200, 900))
    with client_for(paths, workers=1) as client:
        response = client.post(
            "/api/jobs",
            json={
                "tool": "avatar",
                "params": {"max_size": 80},
                "files": ["avatar.png"],
                "keep_in_inbox": True,
            },
        )
        job_id = response.json()["id"]
        done = wait_job(client, job_id)
        assert done["status"] == "completed"
        item = done["items"][0]
        assert item["output_file"]["category"] == "avatars"
        assert Path(item["output_path"]).parent.parent.name == "avatars"
        assert item["output_url"].startswith("/api/files/avatars/")
        assert client.get(item["output_url"]).status_code == 200

        gallery = client.get("/api/files?category=avatars").json()
        assert len(gallery["files"]) == 1
        entry = gallery["files"][0]
        assert entry["job_id"] == job_id
        assert entry["item_id"] == item["id"]
        assert entry["tool"] == "avatar"

        originals = client.get("/api/files?category=originals").json()["files"]
        assert originals[0]["job_id"] == job_id
        assert originals[0]["tool"] == "avatar"

        # arquivo manual na categoria não tem vínculo com atividade
        manual_day = paths.avatars_dir / "2026-01-05"
        make_solid_image(manual_day / "manual.png")
        listed = client.get("/api/files?category=avatars&date=2026-01-05").json()
        manual = listed["files"][0]
        assert manual["job_id"] is None and manual["item_id"] is None

        # exclusão funciona na nova categoria
        deleted = client.delete(
            f"/api/files/avatars/{entry['date']}/{entry['name']}"
        )
        assert deleted.status_code == 200
        remaining = client.get("/api/files?category=avatars").json()
        assert all(f["name"] != entry["name"] for f in remaining["files"])
        assert client.get(
            f"/api/files?category=avatars&date={entry['date']}"
        ).json()["files"] == []


def test_migrate_legacy_avatar_outputs_on_startup(paths):
    from app.db import Database
    from app.server import create_app

    db = Database(paths.db_path)
    db.initialize()
    img = make_solid_image(paths.images_dir / "legado.png")
    job_id = db.create_job("avatar", {"max_size": 1000}, [img])
    item = db.list_items(job_id)[0]
    legacy_dir = paths.compressed_dir / "2026-01-04"
    legacy_dir.mkdir(parents=True)
    legacy_file = legacy_dir / "legado.webp"
    legacy_file.write_bytes(b"fake-webp")
    db.update_item(
        item["id"],
        status="succeeded",
        output_path=str(legacy_file),
        original_path=str(paths.originals_dir / "2026-01-04" / "legado.png"),
    )

    # criar a app dispara a migração idempotente
    create_app(paths=paths, workers=1)
    target = paths.avatars_dir / "2026-01-04" / "legado.webp"
    assert target.is_file()
    assert not legacy_file.exists()
    assert not legacy_dir.exists()
    refreshed = db.get_item(item["id"])
    assert refreshed["output_path"] == str(target.resolve())

    # idempotente em um segundo boot
    create_app(paths=paths, workers=1)
    assert target.is_file()
    assert db.get_item(item["id"])["output_path"] == str(target.resolve())


def test_cancel_terminal_job_is_idempotent(paths):
    make_solid_image(paths.images_dir / "a.png")
    with client_for(paths, workers=1) as client:
        job_id = client.post(
            "/api/jobs",
            json={
                "tool": "compress",
                "params": {"quality": 80, "format": "webp"},
                "files": ["a.png"],
            },
        ).json()["id"]
        done = wait_job(client, job_id)
        assert done["status"] == "completed"
        response = client.post(f"/api/jobs/{job_id}/cancel", json={"force": True})
        assert response.status_code == 200
        assert response.json()["status"] == "completed"
