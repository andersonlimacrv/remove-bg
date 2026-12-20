"""Migrações idempotentes de dados/arquivos entre versões."""

from __future__ import annotations

import shutil
from pathlib import Path

from app.config import AppPaths
from app.db import Database
from app.fs import unique_path


def migrate_avatar_outputs(paths: AppPaths, db: Database) -> int:
    """Move avatares antigos de compressed/ para avatars/ e atualiza o banco.

    Idempotente: itens já em avatars/ (ou arquivos ausentes) são ignorados.
    """
    moved = 0
    compressed_root = (paths.base / "compressed").resolve()
    for item in db.list_avatar_output_items():
        raw = item.get("output_path")
        if not raw:
            continue
        source = Path(raw)
        try:
            relative = source.resolve().relative_to(compressed_root)
        except ValueError:
            continue
        if not source.is_file():
            continue
        target = paths.avatars_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target = unique_path(target)
        shutil.move(str(source), str(target))
        db.update_item(item["id"], output_path=str(target.resolve()))
        try:
            parent = source.parent
            while (
                parent != compressed_root
                and parent.is_dir()
                and not any(parent.iterdir())
            ):
                parent.rmdir()
                parent = parent.parent
        except OSError:
            pass
        moved += 1
    return moved
