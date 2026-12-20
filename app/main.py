"""CLI legado: rmbg, cmpss, anlz-cmpss, fmt-avt e img2svg.

Os comandos continuam funcionando sobre `app/images/` exatamente como antes,
mas agora reutilizam as funções refatoradas (sem prints) de processor/vectorizer.
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from app import vectorizer
from app.fs import (
    SUPPORTED_EXTENSIONS,
    avatar_output_path,
    compressed_output_path,
    ensure_dirs,
    list_valid_images,
    move_original,
    no_bg_output_path,
    unique_path,
    vectorized_output_path,
)
from app.processor import (
    analyze_image,
    compress_image,
    detect_background_color,
    format_avatar,
    looks_like_solid_background,
    parse_color,
    remove_bg_ai,
    remove_bg_color,
)


def _base() -> Path:
    base = Path(__file__).resolve().parent
    ensure_dirs(base)
    return base


def main():
    parser = argparse.ArgumentParser(
        description="Remove image backgrounds using AI or color strategies"
    )
    parser.add_argument(
        "--type",
        choices=["auto", "ai", "color"],
        default="auto",
        help="Background removal strategy (default: auto)",
    )
    parser.add_argument(
        "--color",
        default="auto",
        help="Background color for COLOR strategy (white, black, #ffffff, auto)",
    )
    parser.add_argument(
        "--tolerance",
        type=int,
        default=15,
        help="Color tolerance when using COLOR strategy",
    )
    args = parser.parse_args()

    base = _base()
    images = list_valid_images(base / "images", quiet=False)
    if not images:
        print("⚠️ No valid images found in app/images/")
        return

    print(f"🖼 Found {len(images)} image(s)")
    print(f"⚙ Strategy: {args.type.upper()}")

    for image in images:
        print(f"\n➡ Processing {image.name}")
        try:
            original = move_original(image, base)
            output = no_bg_output_path(base, original.name)

            if args.type == "ai":
                remove_bg_ai(original, output, log=print)
            elif args.type == "color":
                color = (
                    detect_background_color(original, log=print)
                    if args.color == "auto"
                    else parse_color(args.color)
                )
                remove_bg_color(original, output, color, args.tolerance, log=print)
            else:
                print("🧠 AUTO mode enabled")
                if looks_like_solid_background(original, log=print):
                    print("🧠 Solid background detected → COLOR strategy")
                    color = detect_background_color(original, log=print)
                    remove_bg_color(original, output, color, args.tolerance, log=print)
                else:
                    print("🧠 Complex background detected → AI strategy")
                    remove_bg_ai(original, output, log=print)

            print(f"✅ Saved: {output}")
        except Exception as e:
            print(f"❌ Error processing {image.name}")
            print(f"   ↳ {e}")

    print("\n🎉 All images processed successfully")


def main_compress():
    parser = argparse.ArgumentParser(description="Compress and convert images")
    parser.add_argument("--quality", type=int, default=80, help="Quality 0-100 (default: 80)")
    parser.add_argument("--format", help="Force conversion to a specific format (webp, jpeg, png)")
    parser.add_argument("--keep-format", action="store_true", help="Force keeping the original format")
    parser.add_argument("--lossless", action="store_true", help="Force lossless compression (WebP)")
    args = parser.parse_args()

    base = _base()
    images = list_valid_images(base / "images", quiet=False)
    if not images:
        print("⚠️ No valid images found in app/images/")
        return
    print(f"🖼 Found {len(images)} image(s) for compression")

    for image in images:
        print(f"\n➡ Processing {image.name}")
        try:
            original = move_original(image, base)
            ext = f".{args.format}" if args.format else original.suffix
            output = compressed_output_path(base, original.name, ext)
            res = compress_image(
                original,
                output,
                format=args.format,
                quality=args.quality,
                lossless=args.lossless,
                keep_format=args.keep_format,
            )
            if res.get("skipped"):
                print(f"⏭ {res.get('reason', 'Skipping file')}")
                if output.exists():
                    output.unlink()
                output = compressed_output_path(base, original.name, original.suffix)
                shutil.copy2(original, output)
                print(f"✅ Saved original: {output}")
                continue

            final_ext = f".{res['target_format']}"
            if output.suffix.lower() != final_ext:
                new_output = output.with_suffix(final_ext)
                if new_output.exists():
                    new_output = unique_path(new_output)
                output.rename(new_output)
                output = new_output

            orig_kb = res["original_size"] / 1024
            new_kb = res["new_size"] / 1024
            print(f"📦 {original.name} → {output.name}")
            if orig_kb > 1024:
                print(f"📉 {orig_kb / 1024:.1f}MB → {new_kb / 1024:.1f}MB (-{res['reduction_pct']:.0f}%)")
            else:
                print(f"📉 {orig_kb:.1f}KB → {new_kb:.1f}KB (-{res['reduction_pct']:.0f}%)")
            mode_str = "lossless" if res["lossless"] else f"lossy | quality={res['quality']}"
            print(f"⚙️ Mode: {mode_str}")
            print(f"✅ Saved: {output}")
        except Exception as e:
            print(f"❌ Error processing {image.name}")
            print(f"   ↳ {e}")

    print("\n🎉 All images processed successfully")


def main_analyze():
    parser = argparse.ArgumentParser(
        description="Analyze images for compression suggestions without modifying them"
    )
    parser.parse_args()

    base = _base()
    images = list_valid_images(base / "images", quiet=False)
    if not images:
        print("⚠️ No valid images found in app/images/")
        return
    print(f"🖼 Found {len(images)} image(s) for analysis\n")
    for image in images:
        try:
            res = analyze_image(image)
            if "error" in res:
                print(f"🔍 {image.name}\n- Error: {res['error']}\n")
                continue
            print(f"🔍 {image.name}")
            print("- Transparency detected" if res["transparency"] else "- No transparency")
            print(f"- {res['complexity']} complexity")
            if res.get("size_kb", 0) < 50:
                print("→ Suggest: Skip compression")
                print("→ Expected reduction: None (Size < 50KB)")
                print("Trade-offs:")
                print("- None (original preserved)\n")
                continue
            mode_str = (
                "lossless"
                if res["suggested_quality"] == "lossless"
                else f"quality={res['suggested_quality']}"
            )
            print(f"→ Suggest: {res['suggested_format'].upper()} ({mode_str})")
            print(f"→ Expected reduction: {res['expected_reduction']}")
            print("Trade-offs:")
            for to in res["trade_offs"]:
                print(f"- {to}")
            print()
        except Exception as e:
            print(f"❌ Error analyzing {image.name}")
            print(f"   ↳ {e}\n")


def main_format_avatar():
    parser = argparse.ArgumentParser(
        description="Format images to be avatars (< 1MB, standardized)"
    )
    parser.add_argument("--max-size", type=int, default=1000, help="Maximum size in KB (default: 1000)")
    parser.add_argument("--keep-format", action="store_true", help="Force keeping the original format")
    args = parser.parse_args()

    base = _base()
    images = list_valid_images(base / "images", quiet=False)
    if not images:
        print("⚠️ No valid images found in app/images/")
        return
    print(f"🖼 Found {len(images)} image(s) for avatar formatting")

    for image in images:
        print(f"\n➡ Formatting {image.name} as Avatar")
        try:
            original = move_original(image, base)
            ext = original.suffix if args.keep_format else ".webp"
            output = avatar_output_path(base, original.name, ext)
            res = format_avatar(
                original, output, max_size_kb=args.max_size, keep_format=args.keep_format
            )
            final_ext = f".{res['target_format']}"
            if output.suffix.lower() != final_ext:
                new_output = output.with_suffix(final_ext)
                if new_output.exists():
                    new_output = unique_path(new_output)
                output.rename(new_output)
                output = new_output
            orig_kb = res["original_size"] / 1024
            new_kb = res["new_size"] / 1024
            print(f"📦 {original.name} → {output.name}")
            if orig_kb > 1024:
                print(f"📉 {orig_kb / 1024:.1f}MB → {new_kb / 1024:.1f}MB (-{res['reduction_pct']:.0f}%)")
            else:
                print(f"📉 {orig_kb:.1f}KB → {new_kb:.1f}KB (-{res['reduction_pct']:.0f}%)")
            resize_str = " (Resized to max 1024px)" if res["resized"] else ""
            print(f"⚙️ Mode: Avatar Format | quality={res['quality']}{resize_str}")
            print(f"✅ Saved: {output}")
        except Exception as e:
            print(f"❌ Error processing {image.name}")
            print(f"   ↳ {e}")

    print("\n🎉 All avatars formatted successfully")


def main_vectorize():
    parser = argparse.ArgumentParser(
        description="Convert raster images to SVG vectors (vtracer + skeleton)"
    )
    parser.add_argument("input", nargs="?", help="Input image path (optional, defaults to app/images/)")
    parser.add_argument("-o", "--output", help="Output SVG path (only with single input file)")
    parser.add_argument("--mode", choices=["outline", "centerline"], default="outline")
    parser.add_argument("--colormode", choices=["color", "binary"], default="color")
    parser.add_argument("--preset", choices=["excellent", "standard", "draft"], default="excellent")
    parser.add_argument("--hierarchical", choices=["stacked", "cutout"], default="stacked")
    parser.add_argument("--filter-speckle", type=int)
    parser.add_argument("--color-precision", type=int)
    parser.add_argument("--corner-threshold", type=int)
    parser.add_argument("--length-threshold", type=float)
    parser.add_argument("--path-precision", type=int)
    parser.add_argument("--upscale", type=int, default=1)
    parser.add_argument("--threshold", type=int)
    parser.add_argument("--invert", action="store_true")
    parser.add_argument("--stroke-width", type=int, default=3)
    parser.add_argument("--no-preserve-original", action="store_true")
    args = parser.parse_args()

    vectorizer.LOG_SINK = print
    try:
        base = _base()
        images_dir = base / "images"
        images: list[Path] = []
        single_mode = False
        if args.input:
            p = Path(args.input)
            if not p.is_absolute():
                if not p.exists():
                    p2 = base / p
                    if p2.exists():
                        p = p2
                    else:
                        p3 = Path.cwd() / args.input
                        if p3.exists():
                            p = p3
            if not p.exists():
                print(f"❌ Input not found: {args.input}")
                return
            if p.is_file():
                images = [p]
                single_mode = True
            else:
                images = [
                    f
                    for f in p.iterdir()
                    if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS
                ]
        else:
            images = list_valid_images(images_dir)

        if not images:
            print("⚠️ No valid images found in app/images/ (or input path)")
            return

        print(f"🖼 Found {len(images)} image(s) for vectorization")
        print(
            f"⚙ Mode: {args.mode.upper()} | Preset: {args.preset} | "
            f"Color: {args.colormode if args.mode == 'outline' else 'N/A (centerline)'}"
        )

        for image in images:
            print(f"\n➡ Processing {image.name} → SVG")
            try:
                should_move = (
                    not args.no_preserve_original
                    and not single_mode
                    and image.parent.resolve() == images_dir.resolve()
                )
                original = move_original(image, base) if should_move else image

                if single_mode and args.output:
                    output = Path(args.output)
                    if not output.is_absolute():
                        output = Path.cwd() / output
                    output.parent.mkdir(parents=True, exist_ok=True)
                else:
                    output = vectorized_output_path(base, original.name)

                if args.mode == "outline":
                    kwargs = {
                        "colormode": args.colormode,
                        "hierarchical": args.hierarchical,
                        "preset": args.preset,
                        "upscale": args.upscale,
                    }
                    for attr, key in (
                        ("filter_speckle", "filter_speckle"),
                        ("color_precision", "color_precision"),
                        ("corner_threshold", "corner_threshold"),
                        ("length_threshold", "length_threshold"),
                        ("path_precision", "path_precision"),
                    ):
                        value = getattr(args, attr)
                        if value is not None:
                            kwargs[key] = value
                    res = vectorizer.vectorize_image(original, output, mode="outline", **kwargs)
                else:
                    res = vectorizer.vectorize_image(
                        original,
                        output,
                        mode="centerline",
                        threshold=args.threshold,
                        invert=args.invert,
                        stroke_width=args.stroke_width,
                    )

                orig_kb = res.get("original_size", 0) / 1024
                svg_kb = res.get("svg_size", 0) / 1024
                n_paths = res.get("num_paths", res.get("num_strokes", "?"))
                print(f"📦 {original.name} → {output.name}")
                if orig_kb > 1024:
                    print(f"📊 {orig_kb / 1024:.1f}MB → {svg_kb:.1f}KB | Paths: {n_paths}")
                else:
                    print(f"📊 {orig_kb:.1f}KB → {svg_kb:.1f}KB | Paths: {n_paths}")
                if res.get("backend") == "vtracer":
                    print(f"⚙️ Backend: vtracer | Params: {res.get('params')}")
                else:
                    print(f"⚙️ Backend: skeleton | Strokes: {res.get('num_strokes')}")
                print(f"✅ Saved: {output}")
            except Exception as e:
                print(f"❌ Error processing {image.name}")
                print(f"   ↳ {e}")

        print("\n🎉 All images vectorized successfully")
        if not single_mode:
            print(f"📁 Output: {base / 'vectorized'}")
    finally:
        vectorizer.LOG_SINK = None
