"""Step 2a - Blender cannot choose the weight of a variable font: one file per weight.  $PY scripts/step2a_font.py"""
import os

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

os.makedirs("output/step2/2a_font", exist_ok=True)
for name, w in (("title", 700), ("arena", 600)):
    instantiateVariableFont(TTFont("fonts/Oxanium.ttf"), {"wght": w}).save(f"output/step2/2a_font/{name}.ttf")
