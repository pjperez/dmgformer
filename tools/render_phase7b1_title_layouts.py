#!/usr/bin/env python3
"""Render the selected title capture beside two low-cost DMG layout studies."""
from __future__ import annotations

from pathlib import Path
import shutil

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "benchmarks/phase7b1/title-layouts"
DMG = (224, 248, 208)
INK = (8, 24, 32)


def font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    path = Path("C:/Windows/Fonts/consola.ttf")
    return ImageFont.truetype(str(path), size) if path.exists() else ImageFont.load_default()


def centered(draw: ImageDraw.ImageDraw, y: int, text: str, size: int = 10) -> None:
    face = font(size)
    box = draw.textbbox((0, 0), text, font=face)
    draw.text(((160 - (box[2] - box[0])) // 2, y), text, font=face, fill=INK)


def base() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", (160, 144), DMG)
    return image, ImageDraw.Draw(image)


def dome_layout() -> Image.Image:
    image, draw = base()
    draw.arc((45, 8, 115, 65), 180, 360, fill=INK, width=3)
    draw.line((45, 37, 115, 37), fill=INK, width=3)
    draw.ellipse((69, 16, 91, 38), outline=INK, width=3)
    draw.rectangle((73, 38, 87, 55), outline=INK, width=3)
    centered(draw, 65, "M O O N  B E L O W", 11)
    centered(draw, 91, "A TRANSFORMER ADVENTURE", 8)
    centered(draw, 120, "PRESS START", 10)
    return image


def reflected_gate_layout() -> Image.Image:
    image, draw = base()
    draw.ellipse((58, 5, 102, 49), outline=INK, width=3)
    draw.line((80, 5, 80, 54), fill=INK, width=3)
    draw.line((50, 54, 110, 54), fill=INK, width=2)
    for offset in (0, 6, 12, 18):
        draw.line((64 + offset // 2, 59 + offset, 96 - offset // 2, 59 + offset),
                  fill=INK, width=2)
    centered(draw, 84, "MOON", 14)
    centered(draw, 100, "BELOW", 14)
    centered(draw, 126, "PRESS START", 9)
    return image


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    selected = ROOT / "benchmarks/phase7b1/screenshots/title.png"
    if not selected.exists():
        raise FileNotFoundError("run the ROM screenshot acceptance before title layout review")
    shutil.copyfile(selected, OUT / "layout-a-selected-eclipse-stairs.png")
    dome_layout().save(OUT / "layout-b-observatory-dome.png")
    reflected_gate_layout().save(OUT / "layout-c-reflected-moon-gate.png")
    print(f"rendered 3 title layouts in {OUT}")


if __name__ == "__main__":
    main()
