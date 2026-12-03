#!/usr/bin/env python3
"""Render an image-only cached PDF for visual (vision) reading: one PNG per school with
page N in full plus the top part of page N+1 (where the BASE paragraph usually sits).

Usage: python3 scripts/render.py <unitid> [first_page] [dpi] [next_frac]
Writes $OUT/<unitid>.png (OUT defaults to /tmp/fa_render). Needs pdftoppm (poppler); Pillow
is used to stitch if available, otherwise the page PNGs are left separate.
"""
import os, pathlib, subprocess, sys
from common import DOCS

OUT = pathlib.Path(os.environ.get("OUT", "/tmp/fa_render"))


def main():
    u = sys.argv[1]
    first = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    dpi = sys.argv[3] if len(sys.argv) > 3 else "75"
    frac = float(sys.argv[4]) if len(sys.argv) > 4 else 0.45
    OUT.mkdir(parents=True, exist_ok=True)
    pdf = DOCS / f"{u}.pdf"
    stem = OUT / f"{u}_p"
    subprocess.run(["pdftoppm", "-f", str(first), "-l", str(first + 1), "-r", dpi, "-png", str(pdf), str(stem)],
                   check=True)
    pngs = sorted(OUT.glob(f"{u}_p-*.png"))
    try:
        from PIL import Image
    except ImportError:
        print("\n".join(map(str, pngs)))
        return
    ims = [Image.open(p) for p in pngs]
    parts = [ims[0]]
    if len(ims) > 1:
        parts.append(ims[1].crop((0, 0, ims[1].width, int(ims[1].height * frac))))
    w = max(p.width for p in parts)
    canvas = Image.new("RGB", (w, sum(p.height for p in parts)), "white")
    y = 0
    for p in parts:
        canvas.paste(p, (0, y))
        y += p.height
    out = OUT / f"{u}.png"
    canvas.save(out)
    for p in pngs:
        p.unlink()
    print(out)


if __name__ == "__main__":
    main()
