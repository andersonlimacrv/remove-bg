"""Helpers de filesystem: inbox, arquivo de originais e saídas por data."""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

from app.config import SUPPORTED_EXTENSIONS, ensure_dirs

__all__ = [
    "SUPPORTED_EXTENSIONS",
    "ensure_dirs",
    "today_folder",
    "timestamp_token",
    "list_valid_images",
    "unique_path",
    "archive_original",
    "move_original",
    "no_bg_output_path",
    "compressed_output_path",
    "avatar_output_path",
    "vectorized_output_path",
]


def today_folder() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def timestamp_token() -> str:
    """Timestamp curto (HHMMSS) para nomes de saída sem colisão no mesmo dia."""
    return datetime.now().strftime("%H%M%S")


def list_valid_images(images_dir: Path, *, quiet: bool = True) -> list[Path]:
    if not images_dir.is_dir():
        return []
    valid: list[Path] = []
    for file in sorted(images_dir.iterdir(), key=lambda p: p.name.lower()):
        if not file.is_file() or file.name.startswith("."):
            continue
        if file.suffix.lower() in SUPPORTED_EXTENSIONS:
            valid.append(file)
        elif not quiet:
            print(f"⏭ Skipping non-image file: {file.name}")
    return valid


def unique_path(path: Path) -> Path:
    """Retorna um caminho livre: ``nome.ext``, ``nome-1.ext``, ``nome-2.ext``..."""
    if not path.exists():
        return path
    stem, suffix = path.stem, path.suffix
    counter = 1
    while True:
        candidate = path.with_name(f"{stem}-{counter}{suffix}")
        if not candidate.exists():
            return candidate
        counter += 1


def archive_original(
    image_path: Path, base: Path, *, keep_in_inbox: bool = False
) -> Path:
    """Arquiva o original em ``originals/AAAA-MM-DD/`` sem sobrescrever.

    Se ``keep_in_inbox`` for True, copia o arquivo e mantém a inbox intacta;
    caso contrário, move o arquivo.
    """
    date = today_folder()
    target_dir = base / "originals" / date
    target_dir.mkdir(parents=True, exist_ok=True)
    target = unique_path(target_dir / image_path.name)
    if keep_in_inbox:
        shutil.copy2(image_path, target)
    else:
        shutil.move(str(image_path), str(target))
    return target


def move_original(image_path: Path, base: Path) -> Path:
    return archive_original(image_path, base, keep_in_inbox=False)


def output_no_bg_name(original_name: str, token: str | None = None) -> str:
    stamp = token or timestamp_token()
    return f"{Path(original_name).stem}_{stamp}_NO_BG.png"


def no_bg_output_path(base: Path, original_name: str) -> Path:
    date = today_folder()
    target_dir = base / "no-bg" / date
    target_dir.mkdir(parents=True, exist_ok=True)
    return unique_path(target_dir / output_no_bg_name(original_name))


def compressed_output_path(base: Path, original_name: str, ext: str) -> Path:
    date = today_folder()
    target_dir = base / "compressed" / date
    target_dir.mkdir(parents=True, exist_ok=True)
    stem = Path(original_name).stem
    stamp = timestamp_token()
    suffix = ext if ext.startswith(".") else f".{ext}"
    return unique_path(target_dir / f"{stem}_{stamp}{suffix}")


def avatar_output_path(base: Path, original_name: str, ext: str = ".webp") -> Path:
    date = today_folder()
    target_dir = base / "avatars" / date
    target_dir.mkdir(parents=True, exist_ok=True)
    stem = Path(original_name).stem
    stamp = timestamp_token()
    suffix = ext if ext.startswith(".") else f".{ext}"
    return unique_path(target_dir / f"{stem}_{stamp}{suffix}")


def vectorized_output_path(base: Path, original_name: str) -> Path:
    date = today_folder()
    target_dir = base / "vectorized" / date
    target_dir.mkdir(parents=True, exist_ok=True)
    stem = Path(original_name).stem
    stamp = timestamp_token()
    return unique_path(target_dir / f"{stem}_{stamp}.svg")
