"""Cut the game's world map image into zoom tiles for map.html.

Input:  game_export/Pal/Content/Pal/Texture/UI/Map/T_WorldMap.png (8192 x 8192, from UnrealExporter)
Output: assets/map/tiles/<z>/<x>_<y>.webp, 256 x 256 each. z = 0 is the whole map in one tile, z = 5 is full size.
        Tiles that are one flat colour (empty sea outside the map) are left out; map.html fills them with BG below.

Needs Pillow.  Run from the repo folder:  python tools/build_map_tiles.py
"""

import argparse
import os

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--game-export", default=os.path.join(os.path.dirname(ROOT), "game_export"))
ap.add_argument("--out", default=os.path.join(ROOT, "assets", "map", "tiles"))
ap.add_argument("--quality", type=int, default=82)
ARGS = ap.parse_args()

TILE = 256
Image.MAX_IMAGE_PIXELS = None
src = Image.open(os.path.join(ARGS.game_export, "Pal", "Content", "Pal", "Texture", "UI", "Map", "T_WorldMap.png")).convert("RGB")
size = src.width
levels = (size // TILE).bit_length() - 1  # 8192 -> 5
print("map", src.size, "zoom levels 0 ..", levels, "| corner colour (BG):", "#%02x%02x%02x" % src.getpixel((0, 0)))

written = skipped = 0
for z in range(levels, -1, -1):
    img = src if z == levels else src.resize((TILE << z, TILE << z), Image.LANCZOS)
    n = 1 << z
    os.makedirs(os.path.join(ARGS.out, str(z)), exist_ok=True)
    for x in range(n):
        for y in range(n):
            t = img.crop((x * TILE, y * TILE, (x + 1) * TILE, (y + 1) * TILE))
            lo, hi = zip(*t.getextrema())
            if max(h - l for l, h in zip(lo, hi)) <= 2:  # flat colour: skip
                skipped += 1
                continue
            t.save(os.path.join(ARGS.out, str(z), f"{x}_{y}.webp"), "WEBP", quality=ARGS.quality, method=6)
            written += 1
    print(f"  z{z}: {n}x{n}")
print(f"wrote {written} tiles, skipped {skipped} flat ones")
