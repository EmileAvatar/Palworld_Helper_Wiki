"""slim_cells.py: copy the world partition cells, keeping only what tools/export_map.py needs.

Also run it on the main level file (PL_MainWorld5.json, always-loaded actors), which holds ~110 more rock
spawners in box placement groups (e.g. the Pure Quartz / Ore patch at map 33, -50):
    python tools/slim_cells.py --src ..\\game_export_other
The full cell export (game_export_cells, ~3.7 GB) is mostly meshes, lights and landscape. export_map.py only
reads spawner actors, oil fields, their root components and the parents those components are attached to
(box placement groups). This keeps exactly those objects, in the same folder layout and JSON shape, so
export_map.py runs unchanged:  python tools/export_map.py --cells ..\\game_export_cells_slim

    python tools/slim_cells.py [--src ..\\..\\game_export_cells] [--dst ..\\..\\game_export_cells_slim]
"""
import argparse, glob, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--src", default=os.path.join(os.path.dirname(ROOT), "game_export_cells"),
                help="folder with the exported cells and/or the main level Pal/Content/Pal/Maps/MainWorld_5/PL_MainWorld5.json")
ap.add_argument("--dst", default=os.path.join(os.path.dirname(ROOT), "game_export_cells_slim"))
a = ap.parse_args()
NEEDLE = re.compile(r"MapObjectSpawner_|LevelObject_OilField")
REF = re.compile(r"PersistentLevel\.([^'.]+)\.([^']+)'")

files = sorted(glob.glob(os.path.join(a.src, "**", "*.json"), recursive=True))
kept_files = kept_objs = 0
for path in files:
    text = open(path, encoding="utf-8").read()
    if not NEEDLE.search(text):
        continue
    objs = json.loads(text)
    by = {(o.get("Outer") or "") + "." + o.get("Name", ""): o for o in objs}
    keep = {}

    def add_comp(ref, depth=0):
        m = REF.search(ref or "")
        c = m and by.get(m.group(1) + "." + m.group(2))
        if not c or depth > 8:
            return
        keep[id(c)] = c
        add_comp(((c.get("Properties") or {}).get("AttachParent") or {}).get("ObjectName"), depth + 1)

    for o in objs:
        if NEEDLE.search(o.get("Type") or ""):
            keep[id(o)] = o
            add_comp(((o.get("Properties") or {}).get("RootComponent") or {}).get("ObjectName"))
    out = [o for o in objs if id(o) in keep]        # same order as the original
    rel = os.path.relpath(path, a.src)
    dst = os.path.join(a.dst, rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    kept_files += 1
    kept_objs += len(out)
print(f"kept {kept_objs} objects from {kept_files} of {len(files)} cells -> {a.dst}")
