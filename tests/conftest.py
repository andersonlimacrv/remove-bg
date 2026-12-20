from __future__ import annotations

from pathlib import Path
from typing import Callable

import pytest
from PIL import Image, ImageDraw

from app.config import AppPaths, ensure_dirs, get_paths


def make_paths(root: Path) -> AppPaths:
    paths = get_paths(
        base=root / "app",
        data_dir=root / "data",
        web_dir=root / "web",
    )
    ensure_dirs(paths)
    return paths


def make_solid_image(
    path: Path,
    *,
    size: tuple[int, int] = (120, 90),
    bg: tuple[int, int, int] = (255, 255, 255),
    fg: tuple[int, int, int] = (200, 30, 30),
    shape: str = "rect",
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", size, bg)
    draw = ImageDraw.Draw(img)
    w, h = size
    if shape == "line":
        draw.rectangle(
            [w // 5, h // 5, w * 4 // 5, h * 4 // 5], outline=(0, 0, 0), width=3
        )
    else:
        draw.rectangle([w // 4, h // 4, w * 3 // 4, h * 3 // 4], fill=fg)
    img.save(path)
    return path


def make_noisy_image(path: Path, size: tuple[int, int] = (240, 240)) -> Path:
    """Imagem grande (>50KB) para testar compressão/avatar."""
    import random

    rng = random.Random(42)
    img = Image.new("RGB", size)
    pixels = img.load()
    for y in range(size[1]):
        for x in range(size[0]):
            pixels[x, y] = (
                rng.randint(0, 255),
                rng.randint(0, 255),
                rng.randint(0, 255),
            )
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return path


@pytest.fixture
def paths(tmp_path: Path) -> AppPaths:
    return make_paths(tmp_path)


@pytest.fixture
def image_factory() -> Callable[..., Path]:
    return make_solid_image
