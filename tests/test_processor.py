from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from app.processor import (
    analyze_image,
    compress_image,
    detect_background_color,
    format_avatar,
    looks_like_solid_background,
    parse_color,
    rembg_model_status,
    remove_bg_color,
)
from tests.conftest import make_noisy_image, make_solid_image


def test_parse_color_variants():
    assert parse_color("white") == (255, 255, 255)
    assert parse_color("black") == (0, 0, 0)
    assert parse_color("#f5f5f5") == (245, 245, 245)
    assert parse_color("#abc") == (170, 187, 204)
    with pytest.raises(ValueError):
        parse_color("banana")


def test_detect_and_solid_background(tmp_path: Path):
    image_path = make_solid_image(tmp_path / "white.png")
    assert detect_background_color(image_path) == (255, 255, 255)
    assert looks_like_solid_background(image_path) is True

    dark = make_solid_image(
        tmp_path / "dark.png", bg=(10, 20, 30), fg=(255, 0, 0)
    )
    assert looks_like_solid_background(dark) is False


def test_remove_bg_color_alpha(tmp_path: Path):
    src = make_solid_image(tmp_path / "src.png")
    out = tmp_path / "out.png"
    result = remove_bg_color(src, out, (255, 255, 255), 15)
    assert result["strategy"] == "color"
    assert result["removed_pixels"] > 0
    with Image.open(out) as im:
        assert im.mode == "RGBA"
        assert im.getpixel((0, 0))[3] == 0
        assert im.getpixel((im.width // 2, im.height // 2))[3] == 255


def test_analyze_image(tmp_path: Path):
    transparent = tmp_path / "logo.png"
    img = Image.new("RGBA", (40, 40), (0, 0, 0, 0))
    img.save(transparent)
    result = analyze_image(transparent)
    assert result["transparency"] is True
    assert result["complexity"] == "Low"
    assert result["suggested_format"] == "png"
    assert result["suggested_quality"] == "lossless"


def test_compress_skips_small_files(tmp_path: Path):
    src = make_solid_image(tmp_path / "small.png")
    out = tmp_path / "small.webp"
    result = compress_image(src, out, format="webp")
    assert result["skipped"] is True
    assert not out.exists()


def test_compress_forced_formats_and_keep_format(tmp_path: Path):
    src = make_noisy_image(tmp_path / "big.png")
    out = tmp_path / "big.webp"
    result = compress_image(src, out, format="webp", quality=70)
    assert result["skipped"] is False
    assert result["target_format"] == "webp"
    assert out.is_file()

    out_png = tmp_path / "big_keep.png"
    result = compress_image(src, out_png, keep_format=True)
    assert result["target_format"] == "png"
    assert out_png.is_file()

    # RGBA (>50KB) para JPG achata sobre branco
    import random

    rgba_img = Image.new("RGBA", (240, 240))
    rng = random.Random(7)
    rgba_img.putdata(
        [(rng.randint(0, 255), rng.randint(0, 255), rng.randint(0, 255), 160) for _ in range(240 * 240)]
    )
    rgba = tmp_path / "alpha.png"
    rgba_img.save(rgba)
    jpg = tmp_path / "alpha.jpg"
    res = compress_image(rgba, jpg, format="jpg", quality=80)
    assert res["target_format"] == "jpg"
    with Image.open(jpg) as im:
        assert im.mode == "RGB"


def test_compress_invalid_format(tmp_path: Path):
    src = make_noisy_image(tmp_path / "big2.png")
    with pytest.raises(ValueError):
        compress_image(src, tmp_path / "x.bmp", format="bmp")


def test_format_avatar_resizes_and_reduces_quality(tmp_path: Path):
    src = make_noisy_image(tmp_path / "avatar.png", size=(1400, 1200))
    out = tmp_path / "avatar.webp"
    result = format_avatar(src, out, max_size_kb=40)
    assert result["resized"] is True
    assert result["target_format"] == "webp"
    assert result["new_size"] <= 40 * 1024 or result["quality"] == 10
    with Image.open(out) as im:
        assert max(im.size) <= 1024


def test_format_avatar_keep_format_jpg_rgba(tmp_path: Path):
    src = tmp_path / "alpha.png"
    Image.new("RGBA", (2000, 500), (0, 128, 255, 255)).save(src)
    out = tmp_path / "alpha.jpg"
    result = format_avatar(src, out, max_size_kb=1000, keep_format=True)
    # formato original é png, então mantém png
    assert result["target_format"] == "png"
    assert result["resized"] is True


def test_rembg_model_status_detects_bria(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    # No Windows, pathlib.Path.home() usa USERPROFILE em vez de HOME.
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.delenv("U2NET_HOME", raising=False)
    assert rembg_model_status()["model_downloaded"] is False
    model = tmp_path / ".rembg" / "models" / "bria-rmbg" / "bria-rmbg.onnx"
    model.parent.mkdir(parents=True)
    model.write_bytes(b"fake-model")
    status = rembg_model_status()
    assert status["model_downloaded"] is True
    assert status["model_name"] == "bria-rmbg.onnx"
    assert status["model_path"] == str(model)
