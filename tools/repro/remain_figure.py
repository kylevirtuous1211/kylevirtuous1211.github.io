"""Render REMAIN's method figure from its PDF with every embedded video frame fully blurred.

The frames come from the TeleEgo benchmark, whose data is for research use only and shows real people. The asset
manifest's `blur` boxes fade in over a ring at each box's edge, which leaves a frame's border sharp; here each frame is
blurred to its exact bounds at full strength, so no edge survives and the figure's text beside the frames stays crisp.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pymupdf
from PIL import Image, ImageFilter


def render_with_frames_blurred(pdf: Path, width: int) -> tuple[Image.Image, int]:
    page = pymupdf.open(pdf)[0]
    zoom = width / page.rect.width
    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
    figure = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
    placements = page.get_image_info()
    for placement in placements:
        left, top, right, bottom = (round(coordinate * zoom) for coordinate in placement["bbox"])
        frame = figure.crop((left, top, right, bottom))
        radius = max(frame.size) / 4
        figure.paste(frame.filter(ImageFilter.GaussianBlur(radius)), (left, top))
    return figure, len(placements)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, required=True, help="the paper's method figure as a one-page PDF")
    parser.add_argument("--out", type=Path, required=True, help="directory for pipeline.png")
    parser.add_argument("--width", type=int, default=3200)
    parser.add_argument("--frames", type=int, required=True, help="how many embedded frames the figure must hold")
    arguments = parser.parse_args()
    figure, blurred = render_with_frames_blurred(arguments.pdf, arguments.width)
    if blurred != arguments.frames:
        raise SystemExit(f"expected {arguments.frames} embedded frames, found {blurred}")
    arguments.out.mkdir(parents=True, exist_ok=True)
    destination = arguments.out / "pipeline.png"
    figure.save(destination)
    print(f"wrote {destination} ({figure.width}x{figure.height}, {blurred} frames blurred)")


if __name__ == "__main__":
    main()
