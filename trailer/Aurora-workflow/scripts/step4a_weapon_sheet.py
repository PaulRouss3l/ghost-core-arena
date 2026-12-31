"""Step 4a - Pictures to choose the weapons: map of the slots, and every weapon of the game that fits.

  python scripts/step4a_weapon_sheet.py --game ~/Downloads/starsector

Output (game sprites, never versioned): output/step4/4a_sheet/{slots,small,medium}.png
"""
import argparse
import csv
import json
import os
import re

from PIL import Image, ImageDraw, ImageFont

p = argparse.ArgumentParser()
p.add_argument("--game", default=os.path.expanduser("~/Downloads/starsector"))
p.add_argument("--outdir", default="output/step4/4a_sheet")
a = p.parse_args()
os.makedirs(a.outdir, exist_ok=True)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
font = lambda s: ImageFont.truetype(FONT, s)
BG, INK, DIM = (24, 26, 34), (240, 240, 240), (165, 172, 188)
KIND = {"ENERGY": (90, 190, 255), "MISSILE": (120, 225, 120), "SYNERGY": (255, 190, 70)}


def load(path):
    """the game's loose json: comments, bare words, 1f, trailing commas"""
    t = re.sub(r"#.*", "", open(path, encoding="utf8", errors="replace").read())
    out = []
    for i, s in enumerate(re.split(r'("(?:[^"\\]|\\.)*")', t)):
        if not i % 2:
            s = re.sub(r"(\d)f\b", r"\1", s)
            s = re.sub(r"(?<![\w.])(\.\d)", r"0\1", s)
            s = s.replace(";", ",")
            s = re.sub(r"\b(?!true\b|false\b|null\b)([A-Za-z_]\w*)\b", r'"\1"', s)
        out.append(s)
    t = re.sub(r",(\s*[}\]])", r"\1", re.sub(r",\s*,", ",", "".join(out)))
    return json.JSONDecoder(strict=False).raw_decode(t.strip())[0]


# ------------------------------------------------------------ map of the slots
K = 7
ship, sprite = load("reference/aurora.ship"), Image.open("reference/aurora.png").convert("RGBA")
w, h = sprite.size
im = Image.new("RGB", (w * K + 620, h * K + 40), BG)
big = sprite.resize((w * K, h * K), Image.NEAREST)
big.putalpha(big.getchannel("A").point(lambda v: v * 6 // 10))
im.paste(big, (300, 20), big)
d = ImageDraw.Draw(im)
slots = [s for s in ship["weaponSlots"] if s["type"] != "SYSTEM"]
where = {s["id"]: (300 + (70 - s["locations"][1]) * K, 20 + (157 - s["locations"][0]) * K) for s in slots}
for side in (0, 1):
    ids = sorted((s for s in slots if (where[s["id"]][0] > 300 + w * K / 2) == bool(side)), key=lambda s: where[s["id"]][1])
    last = -99
    for s in ids:
        x, y = where[s["id"]]
        c, r = KIND[s["type"]], 40 if s["size"] == "MEDIUM" else 24
        last = ty = max(y - 28, last + 92)
        tx = 14 if not side else 300 + w * K + 50
        d.line([(tx + (215 if not side else -8), ty + 28), (x, y)], fill=c, width=3)
        d.ellipse([x - r, y - r, x + r, y + r], outline=c, width=6)
        n = str(int(s["id"][3:]))
        d.text((x, y), n, font=font(34), fill=INK, anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))
        d.text((tx, ty), f"{n}  {'moyen' if s['size'] == 'MEDIUM' else 'petit'}", font=font(28), fill=c)
        d.text((tx, ty + 34), ("tourelle" if s["mount"] == "TURRET" else "fixe avant"), font=font(22), fill=DIM)
for i, (k, t) in enumerate((("ENERGY", "bleu : énergie"), ("SYNERGY", "orange : énergie ou missile"))):
    d.text((14, h * K - 50 + i * 36), t, font=font(20), fill=KIND[k])
im.save(f"{a.outdir}/slots.png")

# ---------------------------------------------------------------- catalogue
found = {"SMALL": [], "MEDIUM": []}
data = os.path.join(a.game, "data/weapons")
skipped = []
for r in csv.DictReader(open(f"{data}/weapon_data.csv", encoding="utf8", errors="replace")):
    f = f"{data}/{r['id']}.wpn"
    if not r["id"] or not os.path.exists(f) or not r["OPs"]:
        continue
    try:
        q = load(f)
    except ValueError as e:
        skipped.append(f"{r['id']}: {e}")
        continue
    bad = ("restricted", "no_drop")
    if q.get("size") in found and q.get("type") in ("ENERGY", "MISSILE") and not any(b in r["tags"] for b in bad) and "SYSTEM" not in r["hints"]:
        found[q["size"]].append((q["type"], r, q))
print("QA unreadable weapon files:", skipped or "none")
for size, items in found.items():
    items.sort(key=lambda t: (t[0], int(float(t[1]["OPs"])), t[1]["name"]))
    cols, cw, ch = 5, 380, 250
    im = Image.new("RGB", (cols * cw, 20 + ch * -(-len(items) // cols)), BG)
    d = ImageDraw.Draw(im)
    for i, (kind, r, q) in enumerate(items):
        x, y = i % cols * cw, 10 + i // cols * ch
        d.rounded_rectangle([x + 6, y + 6, x + cw - 6, y + ch - 6], 12, outline=KIND[kind], width=3)
        base = Image.new("RGBA", (128, 128))
        keys = ["turretUnderSprite", "turretSprite", "turretGunSprite"]
        if "RENDER_BARREL_BELOW" in str(q.get("renderHints")):
            keys = ["turretUnderSprite", "turretGunSprite", "turretSprite"]
        for k in keys:
            if q.get(k):
                s = Image.open(os.path.join(a.game, q[k])).convert("RGBA")
                base.alpha_composite(s, ((128 - s.width) // 2, (128 - s.height) // 2))
        box = base.getbbox()
        if box:
            s = base.crop(box)
            z = min(4, 150 / s.height, 330 / s.width)
            s = s.resize((round(s.width * z), round(s.height * z)), Image.NEAREST)
            im.paste(s, (x + (cw - s.width) // 2, y + 14 + (150 - s.height) // 2), s)
        name = r["name"]
        fs = 24
        while d.textlength(name, font(fs)) > cw - 30:
            fs -= 1
        d.text((x + cw / 2, y + 186), name, font=font(fs), fill=INK, anchor="mm")
        d.text((x + cw / 2, y + 216), f"{'énergie' if kind == 'ENERGY' else 'missile'}  portée {int(float(r['range'] or 0))}", font=font(18), fill=KIND[kind], anchor="mm")
    im.save(f"{a.outdir}/{size.lower()}.png")
    print("QA", size, len(items), [t[1]["id"] for t in items])
