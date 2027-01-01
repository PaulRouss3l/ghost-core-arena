#!/usr/bin/env python3
"""Forum signature card of the mod, in the style of the Crew Stations and Slay the Sector ones (crew-stations/art/signature.py).

Usage: python3 scripts/signature.py [--logo icon.png] [--out card.png]
Writes docs/assets/signature/ghost-core-arena.png, 150x100 (the forum allows up to 150x256). Needs Pillow, the logo without
its title (local only, see trailer/Logo-workflow) and Orbitron (SIL OFL), read from where TriOS installs it.
"""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = Path.home() / "Downloads/TriOS/data/flutter_assets/assets/fonts"
SIZE = (150, 100)
LOGO_HEIGHT = 88


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--logo", default=str(ROOT / "trailer/Logo-workflow/output/step2/2c_export/icon.png"))
    ap.add_argument("--out", default=str(ROOT / "docs/assets/signature/ghost-core-arena.png"))
    a = ap.parse_args()

    img = Image.new("RGB", SIZE, (8, 13, 18))
    logo = Image.open(a.logo).convert("RGBA")
    logo = logo.crop(logo.getbbox())
    logo = logo.resize((round(logo.width * LOGO_HEIGHT / logo.height), LOGO_HEIGHT), Image.LANCZOS)
    img.paste(logo, ((SIZE[0] - logo.width) // 2, 5), logo)

    # Darken the bottom so the text reads; the core of the logo stays clear.
    shade = Image.new("L", SIZE, 0)
    d = ImageDraw.Draw(shade)
    for y in range(52, SIZE[1]):
        d.line([(0, y), (SIZE[0], y)], fill=min(225, (y - 52) * 16))
    img = Image.composite(Image.new("RGB", SIZE, (4, 7, 10)), img, shade)

    d = ImageDraw.Draw(img)
    for text, font, size, y, color in (("GHOST CORE", "Orbitron-Bold.ttf", 15, 64, (232, 246, 255)),
                                       ("A R E N A", "Orbitron-Bold.ttf", 9, 84, (116, 210, 196))):
        f = ImageFont.truetype(str(FONTS / font), size)
        width = d.textbbox((0, 0), text, font=f)[2]
        if width > SIZE[0] - 8:
            raise SystemExit("too wide: %s, %d px" % (text, width))
        d.text(((SIZE[0] - width) // 2, y), text, font=f, fill=color)
    d.rectangle([0, 0, SIZE[0] - 1, SIZE[1] - 1], outline=(43, 101, 117), width=2)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, optimize=True)
    print("%s, %d bytes" % (out, out.stat().st_size))


if __name__ == "__main__":
    main()
