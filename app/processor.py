"""Operações de imagem: remoção de fundo, análise, compressão e avatar.

As funções não imprimem na saída padrão: retornam dicionários estruturados e
aceitam callbacks opcionais (``log``/``on_quality``) para quem quiser logs.
"""

from __future__ import annotations

import importlib.util
import os
from collections import Counter
from pathlib import Path
from typing import Any, Callable

import numpy as np
from PIL import Image

LogFn = Callable[[str], None]


def rembg_model_status() -> dict[str, Any]:
    """Detecta o modelo padrão do rembg (2.x usa bria-rmbg em ~/.rembg/models).

    Retorna também compatibilidade com o modelo legado ``u2net`` em ``~/.u2net``
    ou em ``U2NET_HOME``.
    """
    available = importlib.util.find_spec("rembg") is not None
    roots: list[Path] = []
    env_home = os.environ.get("U2NET_HOME")
    if env_home:
        roots.append(Path(env_home).expanduser())
    roots.append(Path.home() / ".rembg" / "models")
    roots.append(Path.home() / ".rembg")
    roots.append(Path.home() / ".u2net")
    found: list[Path] = []
    for root in roots:
        if root.is_dir():
            found.extend(sorted(p for p in root.rglob("*.onnx") if p.is_file()))
    preferred = next((p for p in found if p.name == "bria-rmbg.onnx"), None) or next(
        (p for p in found if p.name == "u2net.onnx"), None
    )
    model = preferred or (found[0] if found else None)
    default_path = Path.home() / ".rembg" / "models" / "bria-rmbg" / "bria-rmbg.onnx"
    return {
        "available": available,
        "model_downloaded": model is not None,
        "model_path": str(model or default_path),
        "model_name": model.name if model else "bria-rmbg.onnx",
        "models_found": [str(p) for p in found[:10]],
    }


def remove_bg_ai(
    input_path: Path,
    output_path: Path,
    *,
    log: LogFn | None = None,
) -> dict:
    from rembg import remove

    if log:
        log("🤖 Using AI background removal (rembg)")
    data = input_path.read_bytes()
    result = remove(data)
    output_path.write_bytes(result)
    return {"strategy": "ai", "original_size": len(data), "output_size": len(result)}


def parse_color(color: str) -> tuple[int, int, int]:
    color = color.strip().lower()

    if color == "white":
        return (255, 255, 255)
    if color == "black":
        return (0, 0, 0)
    if color.startswith("#"):
        value = color.lstrip("#")
        if len(value) == 3:
            value = "".join(ch * 2 for ch in value)
        if len(value) != 6:
            raise ValueError(f"Unsupported color format: {color}")
        return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]

    raise ValueError(f"Unsupported color format: {color}")


def detect_background_color(
    image_path: Path, samples: int = 80, *, log: LogFn | None = None
) -> tuple[int, int, int]:
    img = Image.open(image_path).convert("RGB")
    w, h = img.size

    border_pixels = []
    for x in range(0, w, max(1, w // samples)):
        border_pixels.append(img.getpixel((x, 0)))
        border_pixels.append(img.getpixel((x, h - 1)))
    for y in range(0, h, max(1, h // samples)):
        border_pixels.append(img.getpixel((0, y)))
        border_pixels.append(img.getpixel((w - 1, y)))

    color = Counter(border_pixels).most_common(1)[0][0]
    if log:
        log(f"🎯 Detected background color: {color}")
    return color


def remove_bg_color(
    input_path: Path,
    output_path: Path,
    target_color: tuple[int, int, int],
    tolerance: int = 15,
    *,
    log: LogFn | None = None,
) -> dict:
    if log:
        log(f"🎨 Removing color background {target_color} (tolerance={tolerance})")

    img = Image.open(input_path).convert("RGBA")
    arr = np.array(img, dtype=np.int16)
    target = np.array(target_color, dtype=np.int16)
    mask = np.all(np.abs(arr[..., :3] - target) <= int(tolerance), axis=-1)
    arr[..., 3] = np.where(mask, 0, arr[..., 3])
    out = Image.fromarray(arr.astype(np.uint8), mode="RGBA")
    out.save(output_path)
    return {
        "strategy": "color",
        "target_color": list(target_color),
        "tolerance": tolerance,
        "removed_pixels": int(mask.sum()),
    }


def looks_like_solid_background(
    image_path: Path, sample: int = 200, *, log: LogFn | None = None
) -> bool:
    img = Image.open(image_path).convert("RGB")
    pixels = list(img.getdata())[:sample]
    if not pixels:
        return False
    bright = sum(1 for r, g, b in pixels if r > 240 and g > 240 and b > 240)
    ratio = bright / len(pixels)
    if log:
        log(f"🔍 Bright background ratio: {ratio:.2f}")
    return ratio > 0.65


def analyze_image(image_path: Path) -> dict:
    original_size = os.path.getsize(image_path)
    try:
        with Image.open(image_path) as img:
            mode = img.mode
            transparency = mode in ("RGBA", "LA") or (
                img.info.get("transparency", None) is not None
            )
            w, h = img.size
        pixels = w * h
        bpp = (original_size * 8) / pixels if pixels > 0 else 0

        if bpp > 5.0:
            complexity = "High"
        elif bpp > 2.0:
            complexity = "Medium"
        else:
            complexity = "Low"

        suggested_format = "webp"
        suggested_quality: int | str = 80
        if transparency:
            if complexity == "Low":
                suggested_format = "png"
                suggested_quality = "lossless"
                reason = "Transparency with low complexity (likely logo/icon)"
            else:
                reason = "Transparency with high/medium complexity"
        else:
            if complexity == "Low":
                suggested_format = "webp"
                suggested_quality = "lossless"
                reason = "No transparency, low complexity (flat colors/smooth gradients)"
            else:
                reason = "No transparency, medium/high complexity (photo/AI)"

        expected_reduction = (
            "~60-80%" if suggested_format == "webp" else "~10-30%"
        )
        trade_offs = []
        if suggested_quality != "lossless":
            trade_offs.append("Slight loss in sharp edges possible")
        trade_offs.append("Much smaller size")

        return {
            "name": image_path.name,
            "transparency": transparency,
            "complexity": complexity,
            "suggested_format": suggested_format,
            "suggested_quality": suggested_quality,
            "reason": reason,
            "expected_reduction": expected_reduction,
            "trade_offs": trade_offs,
            "size_kb": original_size / 1024,
        }
    except Exception as e:  # pragma: no cover - espelha comportamento legado
        return {"error": str(e)}


def _flatten_to_rgb(img: Image.Image) -> Image.Image:
    if img.mode in ("RGBA", "LA") or (
        img.mode == "P" and "transparency" in img.info
    ):
        rgba = img.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.split()[3])
        return background
    return img


def compress_image(
    input_path: Path,
    output_path: Path,
    format: str | None = None,
    quality: int = 80,
    lossless: bool = False,
    keep_format: bool = False,
) -> dict:
    original_size = os.path.getsize(input_path)

    if original_size < 50 * 1024:
        return {"skipped": True, "reason": "Skipping small file (already optimized)"}

    img = Image.open(input_path)
    orig_format = (
        img.format.lower() if img.format else input_path.suffix.lstrip(".").lower()
    )
    if orig_format == "jpeg":
        orig_format = "jpg"

    if keep_format:
        target_format = orig_format
    elif format:
        target_format = format.lower()
        if target_format == "jpeg":
            target_format = "jpg"
    else:
        analysis = analyze_image(input_path)
        target_format = analysis.get("suggested_format", "webp")
        if target_format == "webp" and analysis.get("suggested_quality") == "lossless":
            lossless = True

    if target_format not in ("jpg", "webp", "png"):
        raise ValueError(f"Formato de saída não suportado: {target_format}")

    if target_format == "jpg":
        img = _flatten_to_rgb(img)

    save_kwargs: dict = {}
    if target_format == "jpg":
        save_kwargs["quality"] = int(quality)
        save_kwargs["optimize"] = True
    elif target_format == "webp":
        save_kwargs["quality"] = int(quality)
        save_kwargs["lossless"] = bool(lossless)
        if lossless:
            save_kwargs["method"] = 6
    elif target_format == "png":
        save_kwargs["optimize"] = True

    img.save(
        output_path,
        format="jpeg" if target_format == "jpg" else target_format,
        **save_kwargs,
    )
    new_size = os.path.getsize(output_path)

    return {
        "skipped": False,
        "original_size": original_size,
        "new_size": new_size,
        "reduction_pct": (
            ((original_size - new_size) / original_size) * 100
            if original_size > 0
            else 0
        ),
        "target_format": target_format,
        "lossless": bool(lossless),
        "quality": int(quality),
        "orig_format": orig_format,
    }


def format_avatar(
    input_path: Path,
    output_path: Path,
    max_size_kb: int = 1000,
    keep_format: bool = False,
    on_quality: Callable[[int, int], None] | None = None,
) -> dict:
    original_size = os.path.getsize(input_path)
    img = Image.open(input_path)

    orig_format = (
        img.format.lower() if img.format else input_path.suffix.lstrip(".").lower()
    )
    if orig_format == "jpeg":
        orig_format = "jpg"

    max_dim = 1024
    w, h = img.size
    resized = False
    if w > max_dim or h > max_dim:
        img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        resized = True

    target_format = orig_format if keep_format else "webp"
    if target_format not in ("jpg", "webp", "png"):
        target_format = "png" if keep_format else "webp"

    if target_format == "jpg":
        img = _flatten_to_rgb(img)

    quality = 90
    while True:
        save_kwargs: dict = {"quality": quality}
        if target_format == "webp":
            save_kwargs["method"] = 4
        img.save(
            output_path,
            format="jpeg" if target_format == "jpg" else target_format,
            **save_kwargs,
        )
        new_size = os.path.getsize(output_path)
        if on_quality:
            on_quality(quality, new_size)
        if new_size <= max_size_kb * 1024 or quality <= 10:
            break
        quality -= 10

    return {
        "original_size": original_size,
        "new_size": new_size,
        "reduction_pct": (
            ((original_size - new_size) / original_size) * 100
            if original_size > 0
            else 0
        ),
        "target_format": target_format,
        "quality": quality,
        "resized": resized,
        "max_size_kb": max_size_kb,
    }
