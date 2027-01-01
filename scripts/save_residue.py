#!/usr/bin/env python3
"""List what Ghost Core Arena left in a save, to check that it loads without the mod.

    python3 scripts/save_residue.py              # newest save in $STARSECTOR_DIR/saves
    python3 scripts/save_residue.py <save dir>   # a given save folder (holding campaign.xml)

Exit code 1 when something is left; 0 otherwise.
The mod's own entry in the save's mod list (modPluginClassName) is ignored: the game only warns.
"""
import os
import re
import sys

RESIDUE = {
    "saved class (GCA_ alias)": r"<GCA__\w+",
    "saved class (package)": r"com\.ghostcorearena\.[\w.$]+",
    "id or memory key": r"\$?\bgca_\w+",
}
MOD_LIST_ENTRY = re.compile(r"<modPluginClassName>com\.ghostcorearena\.[\w.]+</modPluginClassName>")


def newest_save():
    root = os.path.join(os.environ.get("STARSECTOR_DIR", os.path.expanduser("~/Downloads/starsector")), "saves")
    saves = [os.path.join(root, d) for d in os.listdir(root) if d.startswith("save_")]
    if not saves:
        sys.exit("no save in " + root)
    return max(saves, key=lambda d: os.path.getmtime(os.path.join(d, "campaign.xml")))


def main():
    save = sys.argv[1] if len(sys.argv) > 1 else newest_save()
    with open(os.path.join(save, "campaign.xml"), encoding="utf-8", errors="replace") as f:
        text = MOD_LIST_ENTRY.sub("", f.read())
    print("save:", save)
    left = False
    for label, pattern in RESIDUE.items():
        hits = [m.group(0) for m in re.finditer(pattern, text)]
        if hits:
            left = True
            print("  %-26s %5d  %s" % (label, len(hits), ", ".join(sorted(set(hits))[:8])))
    print("NOT ready: something of the mod is left" if left else "OK: nothing of the mod is left")
    return 1 if left else 0


if __name__ == "__main__":
    sys.exit(main())
