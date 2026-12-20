"""Processo trabalhador: executa um item de job e emite eventos de etapa."""

from __future__ import annotations

import os
import shutil
import time
import traceback
from pathlib import Path
from typing import Any

from app import vectorizer
from app.config import MAX_IMAGE_PIXELS, ensure_dirs, get_paths
from app.fs import (
    archive_original,
    avatar_output_path,
    compressed_output_path,
    no_bg_output_path,
    vectorized_output_path,
)
from app.processor import (
    analyze_image,
    compress_image,
    detect_background_color,
    format_avatar,
    looks_like_solid_background,
    parse_color,
    rembg_model_status,
    remove_bg_ai,
    remove_bg_color,
)

TOOL_STEPS: dict[str, list[str]] = {
    "remove_bg": [
        "Recebido",
        "Arquivando original",
        "Analisando fundo",
        "Removendo fundo",
        "Salvando",
    ],
    "compress": [
        "Recebido",
        "Arquivando original",
        "Analisando",
        "Comprimindo",
        "Salvando",
    ],
    "avatar": [
        "Recebido",
        "Arquivando original",
        "Redimensionando",
        "Convertendo",
        "Salvando",
    ],
    "vectorize": [
        "Recebido",
        "Arquivando original",
        "Preparando",
        "Vetorizando",
        "Salvando",
    ],
}

VALID_FORMATS = {"auto", "webp", "jpg", "jpeg", "png"}


class ItemError(Exception):
    pass


def _delay_from_env() -> float:
    raw = os.environ.get("REMOVE_BG_WORKER_DELAY_MS", "")
    try:
        return max(0.0, float(raw) / 1000.0)
    except ValueError:
        return 0.0


def worker_main(task_queue, event_queue) -> None:  # pragma: no cover - multiprocessing
    """Loop principal de um processo trabalhador persistente."""
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

    while True:
        try:
            task = task_queue.get(timeout=0.5)
        except Exception:
            # queue.Empty (ou fila fechada no encerramento)
            if getattr(task_queue, "_closed", False):
                break
            continue
        if task is None:
            break

        task_id = task["task_id"]
        event_queue.put(
            {
                "kind": "started",
                "task_id": task_id,
                "job_id": task["job_id"],
                "item_id": task["item_id"],
                "pid": os.getpid(),
            }
        )

        import threading

        stop_heartbeat = threading.Event()

        def heartbeat() -> None:
            while not stop_heartbeat.wait(1.5):
                try:
                    event_queue.put(
                        {
                            "kind": "heartbeat",
                            "task_id": task_id,
                            "job_id": task["job_id"],
                            "item_id": task["item_id"],
                        }
                    )
                except Exception:
                    return

        hb_thread = threading.Thread(target=heartbeat, daemon=True)
        hb_thread.start()

        try:
            result = process_task(task, event_queue)
            event_queue.put(
                {
                    "kind": "result",
                    "task_id": task_id,
                    "job_id": task["job_id"],
                    "item_id": task["item_id"],
                    "status": "succeeded",
                    "fields": result,
                }
            )
        except Exception as exc:
            message = str(exc) or exc.__class__.__name__
            try:
                event_queue.put(
                    {
                        "kind": "log",
                        "task_id": task_id,
                        "job_id": task["job_id"],
                        "item_id": task["item_id"],
                        "level": "error",
                        "message": f"{exc.__class__.__name__}: {message}",
                    }
                )
                event_queue.put(
                    {
                        "kind": "traceback",
                        "task_id": task_id,
                        "job_id": task["job_id"],
                        "item_id": task["item_id"],
                        "text": traceback.format_exc(),
                    }
                )
            except Exception:
                pass
            try:
                failure_fields = getattr(exc, "_worker_fields", None) or {
                    "error": message,
                    "status": "failed",
                }
                event_queue.put(
                    {
                        "kind": "result",
                        "task_id": task_id,
                        "job_id": task["job_id"],
                        "item_id": task["item_id"],
                        "status": "failed",
                        "fields": failure_fields,
                    }
                )
            except Exception:
                pass
        finally:
            stop_heartbeat.set()
            hb_thread.join(timeout=1.0)


def process_task(task: dict[str, Any], event_queue) -> dict[str, Any]:
    """Executa um item e retorna os campos finais (sem worker_pid etc.)."""
    started = time.monotonic()
    tool = task["tool"]
    params: dict[str, Any] = task.get("params") or {}
    job_id = task["job_id"]
    item_id = task["item_id"]
    task_id = task["task_id"]

    def emit(kind: str, **data: Any) -> None:
        payload = {
            "kind": kind,
            "task_id": task_id,
            "job_id": job_id,
            "item_id": item_id,
            **data,
        }
        event_queue.put(payload)

    def emit_fields(**fields: Any) -> None:
        emit("item", fields=fields)

    def log(message: str, level: str = "info") -> None:
        emit("log", message=message, level=level)

    delay = _delay_from_env()
    if delay:
        time.sleep(delay)

    if tool not in TOOL_STEPS:
        raise ItemError(f"Ferramenta desconhecida: {tool}")

    paths = get_paths(base=task["base"])
    ensure_dirs(paths)
    steps = list(TOOL_STEPS[tool])
    state: dict[str, Any] = {
        "steps": steps,
        "step_total": len(steps),
        "step_index": 0,
        "progress": None,
        "status": "running",
    }
    emit_fields(**state)

    def stage(index: int, caption: str | None = None) -> None:
        state["step_index"] = index
        state["step"] = caption or steps[index]
        state["progress"] = None
        emit_fields(step=state["step"], step_index=index, progress=None)

    def finish_fields(**extra: Any) -> dict[str, Any]:
        duration_ms = int((time.monotonic() - started) * 1000)
        base_fields = {
            "status": "succeeded",
            "step": "Concluído",
            "step_index": len(steps) - 1,
            "progress": 1.0,
            "duration_ms": duration_ms,
        }
        base_fields.update(extra)
        return base_fields

    original: Path | None = None
    try:
        # ---------------------------------------------------------- etapa 0
        stage(0, "Validando arquivo")
        input_path = Path(task["input_path"])
        existing_original = task.get("original_path")
        if existing_original and Path(existing_original).is_file():
            original = Path(existing_original)
        elif input_path.is_file():
            original = None
        else:
            candidates = sorted(
                paths.originals_dir.glob(f"*/{input_path.name}"),
                key=lambda p: p.stat().st_mtime if p.exists() else 0,
                reverse=True,
            )
            if candidates and candidates[0].is_file():
                original = candidates[0]
            else:
                raise ItemError(f"Arquivo de entrada não encontrado: {input_path.name}")

        source_for_check = original or input_path
        ext = source_for_check.suffix.lower()
        if ext not in {".png", ".jpg", ".jpeg", ".webp"}:
            raise ItemError(f"Formato não suportado: {ext or 'sem extensão'}")
        try:
            from PIL import Image

            with Image.open(source_for_check) as im:
                im.verify()
        except Exception as exc:
            raise ItemError(f"Imagem inválida: {exc}") from exc

        # ---------------------------------------------------------- etapa 1
        stage(1, "Arquivando original")
        if original is None:
            original = archive_original(
                input_path,
                paths.base,
                keep_in_inbox=bool(task.get("keep_in_inbox")),
            )
            if task.get("keep_in_inbox"):
                log(f"Original copiado para {paths.relative(original)} (inbox preservada)")
            else:
                log(f"Original arquivado em {paths.relative(original)}")
        else:
            log(f"Reutilizando original arquivado em {paths.relative(original)}")
        emit_fields(original_path=str(original))
        if not original.is_file():
            raise ItemError("Original arquivado não encontrado")

        output_path_value: str | None = task.get("output_path")
        output_path = Path(output_path_value) if output_path_value else None
        metrics: dict[str, Any] = {}
        stage(2)

        # ---------------------------------------------------------- ferramentas
        if tool == "remove_bg":
            bg_type = str(params.get("type", "auto"))
            if bg_type not in ("auto", "ai", "color"):
                raise ItemError(f"Estratégia inválida: {bg_type}")
            color_param = str(params.get("color", "auto"))
            tolerance = int(params.get("tolerance", 15))
            if tolerance < 0 or tolerance > 255:
                raise ItemError("Tolerância deve estar entre 0 e 255")
            if output_path is None:
                output_path = no_bg_output_path(paths.base, original.name)
            emit_fields(output_path=str(output_path))

            strategy = "ai"
            target_color: tuple[int, int, int] | None = None
            if bg_type == "ai":
                log("Estratégia forçada: IA (rembg)")
            elif bg_type == "color":
                stage(2, "Detectando cor de fundo" if color_param == "auto" else "Usando cor informada")
                target_color = (
                    detect_background_color(original, log=log)
                    if color_param == "auto"
                    else parse_color(color_param)
                )
                strategy = "color"
                log(f"Cor alvo: {target_color} (tolerância {tolerance})")
            else:
                log("AUTO mode enabled")
                if looks_like_solid_background(original, log=log):
                    stage(2, "Detectando cor de fundo")
                    target_color = detect_background_color(original, log=log)
                    strategy = "color"
                    log("Fundo sólido/claro detectado → estratégia COLOR")
                else:
                    log("Fundo complexo detectado → estratégia AI")
                    strategy = "ai"

            stage(3, "Removendo fundo com IA (rembg)" if strategy == "ai" else "Removendo fundo por cor")
            if strategy == "ai":
                status = rembg_model_status()
                if not status["model_downloaded"]:
                    log(
                        "Primeira execução de IA: baixando o modelo bria-rmbg (~1 GB) para "
                        f"{status['model_path']} — acompanhe o progresso no terminal do servidor."
                    )
                else:
                    log(f"Modelo de IA em cache: {status['model_name']} ({status['model_path']})")
                extra = remove_bg_ai(original, output_path, log=log)
                metrics = {
                    "strategy": "ai",
                    "background_color": None,
                    "tolerance": tolerance,
                    "original_size": os.path.getsize(original),
                    "output_size": os.path.getsize(output_path),
                    "removed_pixels": None,
                }
            else:
                assert target_color is not None
                extra = remove_bg_color(
                    original, output_path, target_color, tolerance, log=log
                )
                metrics = {
                    "strategy": "color",
                    "background_color": list(target_color),
                    "tolerance": tolerance,
                    "original_size": os.path.getsize(original),
                    "output_size": os.path.getsize(output_path),
                    "removed_pixels": extra.get("removed_pixels"),
                }
            if metrics["original_size"]:
                metrics["reduction_pct"] = (
                    (metrics["original_size"] - metrics["output_size"])
                    / metrics["original_size"]
                    * 100
                )
            stage(4, "Salvando PNG com transparência")
            log(f"Salvo: {paths.relative(output_path)} ({metrics['output_size'] / 1024:.1f} KB)")
            return finish_fields(output_path=str(output_path), metrics=metrics)

        if tool == "compress":
            quality = int(params.get("quality", 80))
            if quality < 0 or quality > 100:
                raise ItemError("Qualidade deve estar entre 0 e 100")
            fmt_raw = params.get("format")
            fmt = str(fmt_raw).lower() if fmt_raw else None
            if fmt and fmt not in VALID_FORMATS:
                raise ItemError(f"Formato inválido: {fmt}")
            if fmt == "auto":
                fmt = None
            if fmt == "jpeg":
                fmt = "jpg"
            keep_format = bool(params.get("keep_format", False))
            lossless = bool(params.get("lossless", False))

            stage(2, "Analisando imagem" if not keep_format and not fmt else "Preparando compressão")
            auto_mode = not keep_format and not fmt
            if auto_mode:
                analysis = analyze_image(original)
                if "error" in analysis:
                    raise ItemError(f"Falha ao analisar: {analysis['error']}")
                log(
                    f"Sugestão: {analysis['suggested_format'].upper()} "
                    f"({analysis['suggested_quality']}) — complexidade {analysis['complexity']}"
                )
            else:
                log(
                    "Modo: "
                    + ("manter formato" if keep_format else f"converter para {fmt}")
                    + (f" | qualidade={quality}" if not lossless else " | lossless")
                )

            if output_path is None:
                if keep_format:
                    ext = original.suffix
                elif fmt:
                    ext = f".{fmt}"
                else:
                    ext = original.suffix
                output_path = compressed_output_path(paths.base, original.name, ext)
            emit_fields(output_path=str(output_path))

            stage(3, "Comprimindo imagem")
            res = compress_image(
                original,
                output_path,
                format=fmt,
                quality=quality,
                lossless=lossless,
                keep_format=keep_format,
            )
            if res.get("skipped"):
                if output_path.exists():
                    output_path.unlink()
                final_output = compressed_output_path(
                    paths.base, original.name, original.suffix
                )
                shutil.copy2(original, final_output)
                output_path = final_output
                emit_fields(output_path=str(output_path))
                log(f"Arquivo pequeno (<50KB): original copiado para {paths.relative(output_path)}")
                metrics = {
                    "skipped": True,
                    "reason": res.get("reason"),
                    "original_size": os.path.getsize(original),
                    "new_size": os.path.getsize(output_path),
                }
            else:
                final_ext = f".{res['target_format']}"
                if output_path.suffix.lower() != final_ext:
                    new_output = output_path.with_suffix(final_ext)
                    if new_output.exists():
                        from app.fs import unique_path

                        new_output = unique_path(new_output)
                    output_path.rename(new_output)
                    output_path = new_output
                    emit_fields(output_path=str(output_path))
                metrics = res
                log(
                    f"{original.name} → {output_path.name}: "
                    f"{res['original_size'] / 1024:.1f}KB → {res['new_size'] / 1024:.1f}KB "
                    f"(-{res['reduction_pct']:.0f}%)"
                )
            stage(4, "Salvando resultado")
            return finish_fields(output_path=str(output_path), metrics=metrics)

        if tool == "avatar":
            max_size = int(params.get("max_size", 1000))
            if max_size < 10 or max_size > 100_000:
                raise ItemError("max_size deve estar entre 10 e 100000 KB")
            keep_format = bool(params.get("keep_format", False))
            if output_path is None:
                ext = original.suffix if keep_format else ".webp"
                output_path = avatar_output_path(paths.base, original.name, ext)
            emit_fields(output_path=str(output_path))

            stage(2, "Redimensionando (máx. 1024px)")
            stage(3, "Convertendo para avatar")

            def on_quality(q: int, size: int) -> None:
                emit_fields(
                    step=f"Ajustando qualidade: {q} ({size / 1024:.0f} KB)",
                    step_index=3,
                    progress=None,
                )
                log(f"Tentativa quality={q} → {size / 1024:.1f} KB (limite {max_size} KB)")

            res = format_avatar(
                original,
                output_path,
                max_size_kb=max_size,
                keep_format=keep_format,
                on_quality=on_quality,
            )
            final_ext = f".{res['target_format']}"
            if output_path.suffix.lower() != final_ext:
                from app.fs import unique_path

                new_output = output_path.with_suffix(final_ext)
                if new_output.exists():
                    new_output = unique_path(new_output)
                output_path.rename(new_output)
                output_path = new_output
                emit_fields(output_path=str(output_path))
            stage(4, "Salvando avatar")
            log(
                f"Avatar salvo: {paths.relative(output_path)} "
                f"({res['new_size'] / 1024:.1f} KB, quality={res['quality']}"
                f"{', redimensionado' if res['resized'] else ''})"
            )
            return finish_fields(output_path=str(output_path), metrics=res)

        if tool == "vectorize":
            mode = str(params.get("mode", "outline"))
            if mode not in ("outline", "centerline"):
                raise ItemError(f"Modo inválido: {mode}")
            if output_path is None:
                output_path = vectorized_output_path(paths.base, original.name)
            emit_fields(output_path=str(output_path))

            previous_sink = vectorizer.LOG_SINK
            vectorizer.LOG_SINK = log
            try:
                if mode == "outline":
                    colormode = str(params.get("colormode", "color"))
                    if colormode not in ("color", "binary"):
                        raise ItemError("colormode deve ser 'color' ou 'binary'")
                    hierarchical = str(params.get("hierarchical", "stacked"))
                    if hierarchical not in ("stacked", "cutout"):
                        raise ItemError("hierarchical deve ser 'stacked' ou 'cutout'")
                    preset = str(params.get("preset", "excellent"))
                    if preset not in ("excellent", "standard", "draft"):
                        raise ItemError("preset inválido")
                    upscale = int(params.get("upscale", 1))
                    if upscale < 1 or upscale > 8:
                        raise ItemError("upscale deve estar entre 1 e 8")

                    def on_step(name: str) -> None:
                        if name == "Preparando imagem":
                            emit_fields(step="Preparando imagem", step_index=2, progress=None)
                        else:
                            emit_fields(step=name, step_index=3, progress=None)

                    stage(2, "Preparando imagem (transparência/upscale)")
                    kwargs: dict[str, Any] = {
                        "colormode": colormode,
                        "hierarchical": hierarchical,
                        "preset": preset,
                        "upscale": upscale,
                        "on_step": on_step,
                    }
                    for key in (
                        "filter_speckle",
                        "color_precision",
                        "corner_threshold",
                        "length_threshold",
                        "path_precision",
                    ):
                        value = params.get(key)
                        if value is not None and value != "":
                            kwargs[key] = int(value) if key in (
                                "filter_speckle",
                                "color_precision",
                                "corner_threshold",
                                "path_precision",
                            ) else float(value)
                    stage(3, "Vetorizando (outline · vtracer)")
                    res = vectorizer.vectorize_image(
                        original, output_path, mode="outline", **kwargs
                    )
                    log(
                        f"Backend: vtracer | preset={preset} | paths={res.get('num_paths')} "
                        f"| {res.get('svg_size', 0) / 1024:.1f} KB"
                    )
                else:
                    threshold_raw = params.get("threshold")
                    threshold = (
                        int(threshold_raw)
                        if threshold_raw is not None and threshold_raw != ""
                        else None
                    )
                    if threshold is not None and not (0 <= threshold <= 255):
                        raise ItemError("threshold deve estar entre 0 e 255")
                    invert = bool(params.get("invert", False))
                    stroke_width = int(params.get("stroke_width", 3))
                    if stroke_width < 1 or stroke_width > 100:
                        raise ItemError("stroke_width deve estar entre 1 e 100")

                    def on_step_cl(name: str) -> None:
                        if name == "Preparando imagem":
                            emit_fields(step="Preparando imagem", step_index=2, progress=None)
                        else:
                            emit_fields(step=name, step_index=3, progress=None)

                    stage(2, "Preparando imagem")
                    kwargs = {
                        "threshold": threshold,
                        "invert": invert,
                        "stroke_width": stroke_width,
                        "on_step": on_step_cl,
                    }
                    stage(3, "Esqueletonizando (centerline)")
                    res = vectorizer.vectorize_image(
                        original, output_path, mode="centerline", **kwargs
                    )
                    log(
                        f"Backend: skeleton | strokes={res.get('num_strokes')} "
                        f"| threshold={res.get('threshold')} | {res.get('svg_size', 0) / 1024:.1f} KB"
                    )
            finally:
                vectorizer.LOG_SINK = previous_sink

            stage(4, "Salvando SVG")
            return finish_fields(output_path=str(output_path), metrics=res)

        raise ItemError(f"Ferramenta não implementada: {tool}")
    except Exception as exc:
        duration_ms = int((time.monotonic() - started) * 1000)
        message = str(exc) or exc.__class__.__name__
        error_fields = {
            "status": "failed",
            "error": message,
            "duration_ms": duration_ms,
            "progress": 0.0,
        }
        if original is not None:
            error_fields["original_path"] = str(original)
        # sinaliza falha lançando uma exceção com campos anexados
        exc._worker_fields = error_fields  # type: ignore[attr-defined]
        raise
