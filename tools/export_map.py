"""Build the map layers (resource nodes) for map.html from the game's own world files.

Input:
  --cells        the world partition cells exported as JSON (default ..\\..\\game_export_cells):
                 UnrealExporter ... -e "Pal/Content/Pal/Maps/MainWorld_5/PL_MainWorld5/_Generated_/MainGrid_.*\\.umap:json"
                 (about 7,500 files, 3.7 GB, 9 minutes; run UnrealExporter from Bash, not PowerShell)
  --game-export  the normal export (default ..\\..\\game_export), which also needs
                 Pal/Blueprint/MapObject/Spawner/BP_PalMapObjectSpawner_*, Object/BP_MapObject_* and
                 Object/LevelObject/BP_LevelObject_OilField as JSON
                 (see C:\\Exporters_games\\Palworld\\CLAUDE.md, "Map / resource locations").
  assets/data.js item names and icons (made by tools/export_data.py).
Output: assets/map/resources.js - window.PAL_MAP = { size, groups: [{ id, name, layers: [...] }] }
        Points are map pixels on the 8192 x 8192 world map image, as a flat [x, y, x, y, ...] list.

How a point gets its item: spawner actor in a cell -> spawner blueprint's map object id (e.g. DamagableRock0002)
-> DT_MapObjectMasterDataTable -> that object's blueprint -> its DropItems. The first drop names the layer.
Oil fields (BP_LevelObject_OilField) give Crude Oil to an extractor built on them.

Run from the repo folder:  python tools/export_map.py
Output is identical on every run (sorted) so git only shows real changes.
"""

import argparse
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--cells", default=os.path.join(os.path.dirname(ROOT), "game_export_cells"))
ap.add_argument("--game-export", default=os.path.join(os.path.dirname(ROOT), "game_export"))
ap.add_argument("--out", default=os.path.join(ROOT, "assets", "map"))
ARGS = ap.parse_args()
SRC = os.path.join(os.path.abspath(ARGS.game_export), "Pal", "Content")
CELLS = os.path.join(os.path.abspath(ARGS.cells), "Pal", "Content", "Pal", "Maps", "MainWorld_5", "PL_MainWorld5", "_Generated_")
BP = os.path.join(SRC, "Pal", "Blueprint", "MapObject")

# Resource layers, in list order. Key = the item a node gives first. Colours are picked to stay apart on the map.
RESOURCES = [
    ("CopperOre", "#ff5a3c"),
    ("Coal", "#2b2b2b"),
    ("Sulfur", "#ffe14d"),
    ("Quartz", "#ffffff"),
    ("Pal_crystal_S", "#3ad7ff"),
    ("RainbowCrystal", "#d38cff"),
    ("Chromium", "#34d17a"),
    ("SkyIslandOre", "#ff9f1c"),
    ("WorldTreeOre", "#a6e22e"),
    ("Lava_Ancient", "#ff3d9a"),
    ("Stone", "#9aa3ab"),
    ("CrudeOil", "#8b5a2b"),
]

# The world map (DT_WorldMapUIData row MainMap): world X runs bottom -> top, Y left -> right.
MAP = json.load(open(os.path.join(SRC, "Pal", "DataTable", "WorldMapUIData", "DT_WorldMapUIData.json"), encoding="utf-8"))[0]["Rows"]["MainMap"]
MIN, MAX = MAP["landScapeRealPositionMin"], MAP["landScapeRealPositionMax"]
SIZE = int(MAP["minMapTextureBlockSize"]["X"])


def to_map(x, y):
    """World position -> pixel on the SIZE x SIZE map image, or None if outside the main map."""
    u = (y - MIN["Y"]) / (MAX["Y"] - MIN["Y"])
    v = (MAX["X"] - x) / (MAX["X"] - MIN["X"])
    if not (0 <= u <= 1 and 0 <= v <= 1):
        return None
    return round(u * SIZE, 1), round(v * SIZE, 1)


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ---------------- items (names + icons from the site's data.js) ----------------
with open(os.path.join(ROOT, "assets", "data.js"), encoding="utf-8") as f:
    DATA = json.loads(f.read().split("=", 1)[1].strip().rstrip(";"))
ITEMS = {i["id"]: i for i in DATA["items"]}

# ---------------- spawner class -> drops ----------------
MASTER = load(os.path.join(SRC, "Pal", "DataTable", "MapObject", "DT_MapObjectMasterDataTable_Common.json"))[0]["Rows"]


def drops_of(object_bp):
    path = os.path.join(BP, "Object", object_bp + ".json")
    if not os.path.isfile(path):
        path = next(iter(glob.glob(os.path.join(BP, "Object", "**", object_bp + ".json"), recursive=True)), None)
    if not path:
        return []
    for o in load(path):
        d = (o.get("Properties") or {}).get("DropItems")
        if d:
            return [(x["StaticItemId"]["Key"], x["Num"]) for x in d]
    return []


CLASS_DROPS = {}  # actor class (no _C) -> [(item, num), ...]
for path in sorted(glob.glob(os.path.join(BP, "Spawner", "BP_PalMapObjectSpawner_*.json"))):
    cls = os.path.basename(path)[:-5]
    m = re.search(r'"Key":\s*"([^"]+)"', open(path, encoding="utf-8").read())
    row = m and MASTER.get(m.group(1))
    if row:
        CLASS_DROPS[cls] = drops_of(row["BlueprintClassName"])
oil = os.path.join(BP, "Object", "LevelObject", "BP_LevelObject_OilField.json")
if os.path.isfile(oil) and '"CrudeOil"' in open(oil, encoding="utf-8").read():
    CLASS_DROPS["BP_LevelObject_OilField"] = [("CrudeOil", 0)]

WANT = {k for k, _ in RESOURCES}
LAYER_OF = {cls: d[0][0] for cls, d in CLASS_DROPS.items() if d and d[0][0] in WANT}

# ---------------- scan the cells ----------------
NEEDLE = re.compile(r"MapObjectSpawner_|LevelObject_OilField")
points = {k: set() for k in WANT}
kinds = {k: {} for k in WANT}  # layer -> {class: count}
files = sorted(glob.glob(os.path.join(CELLS, "*.json")))
if not files:
    raise SystemExit(f"No cells in {CELLS}. Export them first (see the top of this file).")
for n, path in enumerate(files):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if not NEEDLE.search(text):
        continue
    objs = json.loads(text)
    comps = {}
    for o in objs:
        if o.get("Outer") and o.get("Outer") != "PersistentLevel":
            comps[o["Outer"] + "." + o["Name"]] = o
    for a in objs:
        cls = (a.get("Type") or "")[:-2]
        layer = LAYER_OF.get(cls)
        if not layer or a.get("Outer") != "PersistentLevel":
            continue
        root = (((a.get("Properties") or {}).get("RootComponent") or {}).get("ObjectName") or "")
        m = re.search(r"PersistentLevel\.([^'.]+)\.([^']+)'", root)
        loc = m and ((comps.get(m.group(1) + "." + m.group(2)) or {}).get("Properties") or {}).get("RelativeLocation")
        p = loc and to_map(loc["X"], loc["Y"])
        if p:
            points[layer].add(p)
            kinds[layer][cls] = kinds[layer].get(cls, 0) + 1
    if n % 1000 == 0:
        print(f"  {n}/{len(files)} cells")

# ---------------- write ----------------
layers = []
for key, colour in RESOURCES:
    pts = sorted(points[key])
    if not pts:
        print("  no points for", key)
        continue
    it = ITEMS.get(key, {})
    # what one node gives, per kind of node (e.g. big and small Paldium crystals)
    gives = sorted({tuple(CLASS_DROPS[c]) for c in kinds[key]}, key=lambda d: -d[0][1])
    layers.append({
        "id": key, "name": it.get("name", key), "icon": it.get("icon"), "color": colour, "count": len(pts),
        "gives": [[{"id": i, "name": ITEMS.get(i, {}).get("name", i), "num": num} for i, num in d] for d in gives],
        "pts": [c for p in pts for c in p],
    })
    print(f"  {key:15} {len(pts):6} points  from {', '.join(sorted(kinds[key]))}")

out = {"size": SIZE, "groups": [{"id": "resources", "name": "Resources", "layers": layers}]}
os.makedirs(ARGS.out, exist_ok=True)
with open(os.path.join(ARGS.out, "resources.js"), "w", encoding="utf-8", newline="\n") as f:
    f.write("// Made by tools/export_map.py from the game's world files. Do not edit.\n")
    f.write("window.PAL_MAP = " + json.dumps(out, separators=(",", ":"), sort_keys=True) + ";\n")
print("wrote", os.path.join(ARGS.out, "resources.js"))
