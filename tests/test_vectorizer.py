from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from app.vectorizer import vectorize_image
from tests.conftest import make_solid_image


def test_outline_binary_creates_svg(tmp_path: Path):
    src = make_solid_image(tmp_path / "shape.png", size=(100, 100), shape="line")
    out = tmp_path / "shape.svg"
    result = vectorize_image(
        src, out, mode="outline", colormode="binary", preset="draft"
    )
    assert out.is_file()
    content = out.read_text()
    assert "<svg" in content
    assert "<path" in content
    assert result["backend"] == "vtracer"
    assert result["num_paths"] >= 1
    assert result["original_size"] > 0
    assert result["svg_size"] > 0


def test_outline_preserves_transparency(tmp_path: Path):
    src = tmp_path / "logo.png"
    img = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse([15, 15, 65, 65], fill=(20, 120, 200, 255))
    img.save(src)
    out = tmp_path / "logo.svg"
    result = vectorize_image(src, out, mode="outline", preset="draft")
    content = out.read_text().lower()
    assert "<path" in content
    assert "#ff00ff" not in content
    assert result["num_paths"] >= 1


def test_centerline_creates_strokes(tmp_path: Path):
    src = make_solid_image(tmp_path / "line.png", size=(140, 100), shape="line")
    out = tmp_path / "line.svg"
    steps: list[str] = []
    result = vectorize_image(
        src,
        out,
        mode="centerline",
        threshold=128,
        stroke_width=4,
        on_step=steps.append,
    )
    assert out.is_file()
    content = out.read_text()
    assert "stroke" in content
    assert 'pathLength="1"' in content
    assert result["backend"] == "skeleton"
    assert result["num_strokes"] >= 1
    assert "Preparando imagem" in steps
