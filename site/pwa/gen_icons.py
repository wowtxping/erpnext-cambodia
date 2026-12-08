#!/usr/bin/env python3
"""Generate opaque warm-ivory vector shortcut icons for Knitwear ERP.

The vector master lives in icons/pwa-icon.svg: the pure-vector Knitwear
six-arm crystal (#A98B68) with an "ERP" pill badge (#2B241E) on a solid warm
cashmere-ivory background (#FAF7F2). The site is a home-screen shortcut, not an
installable PWA, so no maskable variant is produced.

Requires rsvg-convert, cairosvg, or headless Chromium + Pillow.
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parent / "icons"
SVG_ANY = OUT / "pwa-icon.svg"
SUPERSAMPLE = 1024


def rasterize_svg(svg_path: Path, dst_png: Path, size: int = SUPERSAMPLE) -> None:
    if shutil.which("rsvg-convert"):
        subprocess.run(
            ["rsvg-convert", "-w", str(size), "-h", str(size), str(svg_path), "-o", str(dst_png)],
            check=True,
        )
        return
    try:
        import cairosvg  # type: ignore

        cairosvg.svg2png(url=str(svg_path), write_to=str(dst_png), output_width=size, output_height=size)
        return
    except ImportError:
        pass

    browser = next(
        (b for b in ("google-chrome", "chromium", "chromium-browser") if shutil.which(b)),
        None,
    )
    if not browser:
        raise RuntimeError("Need rsvg-convert, cairosvg, or chromium/google-chrome to rasterize SVGs")

    with tempfile.TemporaryDirectory() as tmp:
        html_path = Path(tmp) / "render.html"
        html_path.write_text(
            f"<!doctype html><html><body style='margin:0;overflow:hidden;width:{size}px;height:{size}px'>"
            f"<img src='{svg_path.as_uri()}' width='{size}' height='{size}' style='display:block'></body></html>",
            encoding="utf-8",
        )
        subprocess.run(
            [
                browser,
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                "--force-device-scale-factor=1",
                f"--window-size={size},{size}",
                f"--screenshot={dst_png}",
                html_path.as_uri(),
            ],
            check=True,
        )


def save_resized(master_png: Path, out_png: Path, size: int) -> None:
    im = Image.open(master_png).convert("RGB")
    if im.size != (size, size):
        im = im.resize((size, size), Image.LANCZOS)
    im.save(out_png, format="PNG", optimize=True)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        any_master = tmp_dir / "any-1024.png"
        rasterize_svg(SVG_ANY, any_master, SUPERSAMPLE)

        save_resized(any_master, OUT / "pwa-icon-512.png", 512)
        save_resized(any_master, OUT / "pwa-icon-192.png", 192)
        save_resized(any_master, OUT / "pwa-icon-180.png", 180)

    for name in (
        "pwa-icon-180.png",
        "pwa-icon-192.png",
        "pwa-icon-512.png",
    ):
        path = OUT / name
        im = Image.open(path)
        print(path.name, im.mode, im.size, path.stat().st_size)


if __name__ == "__main__":
    main()
