"""Step 1b - The four best serious ideas with the title in Oxanium, to choose one. Images of step 1, not the final logo."""
import sys

from PIL import Image, ImageDraw, ImageFont

PICKS = [("A", "helm_s2"), ("B", "echo_s2"), ("C", "eclipse_s2"), ("D", "reactor_s1")]
BONE, STEEL, TEAL = (226, 230, 228), (150, 160, 164), (120, 205, 192)


def font(size, weight):
    f = ImageFont.truetype("fonts/Oxanium.ttf", size)
    f.set_variation_by_axes([weight])
    return f


def line(d, text, f, gap, x, y, colour):
    """centred on x, fixed spacing. Returns the half width"""
    w = sum(f.getlength(c) + gap for c in text) - gap
    u = x - w / 2
    for c in text:
        d.text((u, y), c, font=f, fill=colour, anchor="ls")
        u += f.getlength(c) + gap
    return w / 2


W, H = 1200, 1160
sheet = Image.new("RGB", (2 * W, 2 * H))
for i, (key, name) in enumerate(PICKS):
    im = Image.new("RGB", (W, H), (2, 3, 4))
    im.paste(Image.open(f"output/step1/{name}.png").convert("RGB").resize((800, 800), Image.LANCZOS), (200, 20))
    d = ImageDraw.Draw(im)
    line(d, "GHOST CORE", font(128, 700), 14, W / 2, 940, BONE)
    h = line(d, "ARENA", font(60, 500), 54, W / 2, 1040, TEAL)
    for s in (-1, 1):
        d.line([(W / 2 + s * (h + 40), 1019), (W / 2 + s * 455, 1019)], fill=STEEL, width=2)
    d.text((40, 90), key, font=font(76, 800), fill=(255, 150, 60), anchor="ls")
    sheet.paste(im, (i % 2 * W, i // 2 * H))
sheet.save(sys.argv[1] if len(sys.argv) > 1 else "output/step1/lockups.png")
