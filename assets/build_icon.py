# -*- coding: utf-8 -*-
"""Build bilidrop.ico, a 512px preview PNG and a small contact sheet from the rendered master."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ASSETS = Path(__file__).resolve().parent
SIZES = [256, 128, 64, 48, 32, 24, 16]


def main() -> None:
    master = Image.open(ASSETS / "icon-master.png").convert("RGBA")
    assert master.size == (1024, 1024), master.size
    ico_path = ASSETS / "bilidrop.ico"
    master.save(ico_path, format="ICO", sizes=[(size, size) for size in SIZES])
    master.resize((512, 512), Image.Resampling.LANCZOS).save(ASSETS / "bilidrop-icon.png")

    ico = Image.open(ico_path)
    print("ICO entries:", sorted((w, h) for w, h in ico.ico.sizes()))

    # Contact sheet: light and dark surface rows so the icon's edges are easy to judge.
    padding, gap, label_h = 28, 24, 22
    widths = [s + gap for s in SIZES]
    sheet_w = padding * 2 + 24 + sum(SIZES) + gap * (len(SIZES) - 1)
    row_h = max(SIZES) + label_h + padding
    sheet = Image.new("RGB", (sheet_w, row_h * 2 + padding), "#FFFFFF")
    draw = ImageDraw.Draw(sheet)
    surfaces = ["#F7F7F5", "#1F1D3D"]
    for row, surface in enumerate(surfaces):
        top = padding + row * row_h
        draw.rounded_rectangle((padding, top, sheet_w - padding, top + max(SIZES) + label_h + 16), radius=24, fill=surface)
        x = padding + 12
        base = top + 16 + max(SIZES)
        for size in SIZES:
            icon = master.resize((size, size), Image.Resampling.LANCZOS)
            sheet.paste(icon, (x, base - size), icon)
            color = "#000000" if row == 0 else "#FFFFFF"
            draw.text((x, base + 12), str(size), fill=color)
            x += size + gap
    sheet.save(ASSETS / "icon-preview.png")
    print("Sheet:", sheet.size)


if __name__ == "__main__":
    main()
