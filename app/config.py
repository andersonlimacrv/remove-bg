"""Configuração central: caminhos, limites e constantes do aplicativo."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "remove-bg"
APP_VERSION = "0.2.0"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8010

SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
IMAGE_CATEGORIES = ("originals", "no-bg", "compressed", "avatars", "vectorized")
JOBS_TOOLS = ("remove_bg", "compress", "avatar", "vectorize")

MAX_UPLOAD_MB = 50
MAX_IMAGE_PIXELS = 80_000_000

# Limite de concorrência por "lane" (ferramenta). O scheduler aplica min(limite, workers).
TOOL_CONCURRENCY = {
    "remove_bg_ai": 1,
    "vectorize": 2,
    "vectorize_centerline": 2,
    "remove_bg": 4,
    "compress": 4,
    "avatar": 4,
}

SETTING_KEYS = {"theme", "color_mode", "keep_in_inbox"}


def default_workers() -> int:
    cpu = os.cpu_count() or 2
    return max(1, min(4, cpu - 1))


@dataclass(frozen=True)
class AppPaths:
    """Caminhos absolutos usados pela aplicação."""

    base: Path
    data_dir: Path
    db_path: Path
    web_dir: Path

    @property
    def images_dir(self) -> Path:
        return self.base / "images"

    @property
    def originals_dir(self) -> Path:
        return self.base / "originals"

    @property
    def no_bg_dir(self) -> Path:
        return self.base / "no-bg"

    @property
    def compressed_dir(self) -> Path:
        return self.base / "compressed"

    @property
    def avatars_dir(self) -> Path:
        return self.base / "avatars"

    @property
    def vectorized_dir(self) -> Path:
        return self.base / "vectorized"

    @property
    def tmp_dir(self) -> Path:
        return self.data_dir / "tmp"

    def category_dir(self, category: str) -> Path:
        if category not in (*IMAGE_CATEGORIES, "inbox"):
            raise ValueError(f"Categoria inválida: {category}")
        if category == "inbox":
            return self.images_dir
        return self.base / category

    def relative(self, path: Path) -> str:
        try:
            return path.resolve().relative_to(self.base.resolve()).as_posix()
        except ValueError:
            return str(path)


def default_base() -> Path:
    return Path(__file__).resolve().parent


def get_paths(
    base: Path | str | None = None,
    data_dir: Path | str | None = None,
    web_dir: Path | str | None = None,
) -> AppPaths:
    """Resolve os caminhos da aplicação.

    - base: diretório que contém images/, originals/, no-bg/, compressed/, vectorized/.
      Padrão: ``app/`` (compatível com o CLI legado).
    - data_dir: diretório do banco SQLite e temporários. Padrão: ``<repo>/data``.
    - web_dir: diretório com o build do frontend. Padrão: ``<repo>/web/dist``.
    """
    base_path = Path(base).expanduser().resolve() if base else default_base()
    repo_root = base_path.parent if base_path.name == "app" else base_path
    data_path = (
        Path(data_dir).expanduser().resolve() if data_dir else repo_root / "data"
    )
    web_path = Path(web_dir).expanduser().resolve() if web_dir else repo_root / "web" / "dist"
    return AppPaths(
        base=base_path,
        data_dir=data_path,
        db_path=data_path / "remove_bg.db",
        web_dir=web_path,
    )


def ensure_dirs(paths: AppPaths) -> None:
    for directory in (
        paths.images_dir,
        paths.originals_dir,
        paths.no_bg_dir,
        paths.compressed_dir,
        paths.avatars_dir,
        paths.vectorized_dir,
        paths.data_dir,
        paths.tmp_dir,
    ):
        directory.mkdir(parents=True, exist_ok=True)
