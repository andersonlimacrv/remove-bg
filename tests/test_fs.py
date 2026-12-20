from __future__ import annotations

from pathlib import Path

from app.fs import (
    archive_original,
    avatar_output_path,
    compressed_output_path,
    list_valid_images,
    no_bg_output_path,
    unique_path,
    vectorized_output_path,
)
from tests.conftest import make_solid_image


def test_unique_path(tmp_path: Path):
    base = tmp_path / "file.txt"
    assert unique_path(base) == base
    base.write_text("a")
    one = unique_path(base)
    assert one.name == "file-1.txt"
    one.write_text("b")
    assert unique_path(base).name == "file-2.txt"


def test_archive_original_move_and_keep(tmp_path: Path):
    base = tmp_path / "app"
    img1 = make_solid_image(base / "images" / "a.png")
    archived = archive_original(img1, base, keep_in_inbox=False)
    assert archived.is_file()
    assert not img1.exists()
    assert archived.parent.parent.name == "originals"

    img2 = make_solid_image(base / "images" / "a.png")
    archived2 = archive_original(img2, base, keep_in_inbox=True)
    assert img2.is_file()
    assert archived2.is_file()
    assert archived2.name == "a-1.png"


def test_output_paths_dedupe_and_list_valid(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("app.fs.timestamp_token", lambda: "143025")
    base = tmp_path / "app"
    (base / "images").mkdir(parents=True)
    make_solid_image(base / "images" / "b.png")
    make_solid_image(base / "images" / "a.jpg")
    (base / "images" / "note.txt").write_text("x")
    (base / "images" / ".hidden.png").write_text("x")
    names = [p.name for p in list_valid_images(base / "images")]
    assert names == ["a.jpg", "b.png"]

    first = no_bg_output_path(base, "b.png")
    first.write_text("x")
    second = no_bg_output_path(base, "b.png")
    assert first.name == "b_143025_NO_BG.png"
    assert second.name == "b_143025_NO_BG-1.png"

    comp = compressed_output_path(base, "b.png", ".webp")
    assert comp.name == "b_143025.webp"
    comp.write_text("x")
    assert compressed_output_path(base, "b.png", ".webp").name == "b_143025-1.webp"

    avatar = avatar_output_path(base, "b.png", ".webp")
    assert avatar.parent.parent.name == "avatars"
    assert avatar.name == "b_143025.webp"
    avatar.write_text("x")
    assert avatar_output_path(base, "b.png", ".webp").name == "b_143025-1.webp"

    vec = vectorized_output_path(base, "b.png")
    assert vec.name == "b_143025.svg"
    vec.write_text("x")
    assert vectorized_output_path(base, "b.png").name == "b_143025-1.svg"
