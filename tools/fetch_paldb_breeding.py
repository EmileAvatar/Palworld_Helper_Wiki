"""Make a local copy of paldb.gg's breeding answers, to check our own breeding calculator against.

For every Paldeck Pal in assets/data.js it asks paldb.gg once: "which parent pairs make this Pal?"
(GET https://paldb.gg/api/v1/breeding/parents/?child=<id>/) and saves the answer in
tools/paldb_cache/breeding/<id>.json (only the parent ids are kept).

- Polite: one request every 13 s (about 270 an hour; paldb.gg allows 300 an hour without a key).
- Resumable: Pals already in the cache are skipped, so just run it again to continue.
- Stops at once if paldb.gg says "too many requests" (HTTP 429).
- The cache is for checking only: it is not published (tools/paldb_cache/ is in .gitignore).
  Data from paldb.gg (https://paldb.gg), extracted from Palworld's game files.

Run from the repo folder:  python tools/fetch_paldb_breeding.py [--limit N]
"""
import argparse, json, os, re, sys, time, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "tools", "paldb_cache", "breeding")
URL = "https://paldb.gg/api/v1/breeding/parents/?child={}"
DELAY = 13

ap = argparse.ArgumentParser()
ap.add_argument("--limit", type=int, default=0, help="stop after this many requests (0 = all)")
args = ap.parse_args()

text = open(os.path.join(ROOT, "assets", "data.js"), encoding="utf-8").read()
data = json.loads(re.sub(r"^window\.PAL_DATA = |;\s*$", "", text.strip()))
ids = [p["id"] for p in data["pals"] if p["kind"] == "dex"]
os.makedirs(CACHE, exist_ok=True)
todo = [i for i in ids if not os.path.exists(os.path.join(CACHE, i + ".json"))]
print(f"{len(ids)} Paldeck Pals, {len(ids) - len(todo)} already cached, {len(todo)} to fetch", flush=True)

done = 0
for i, pal in enumerate(todo):
    if args.limit and done >= args.limit:
        break
    if done:
        time.sleep(DELAY)
    req = urllib.request.Request(URL.format(pal), headers={"User-Agent": "PalworldHelperWiki-breeding-check/1.0", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            j = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 429:
            print("paldb.gg says too many requests: stopping. Run again later to continue.", flush=True)
            sys.exit(1)
        print(f"{pal}: HTTP {e.code}, skipped", flush=True)
        done += 1
        continue
    except Exception as e:  # network trouble: stop, keep what we have
        print(f"{pal}: {e}; stopping", flush=True)
        sys.exit(1)
    d = j.get("data") or {}
    out = {
        "child": pal,
        "gameVersion": j.get("gameVersion"),
        "unique": [[u.get("parentA", {}).get("id"), u.get("parentB", {}).get("id")] for u in d.get("unique") or []],
        "pairs": sorted({tuple(sorted((p["parentA"]["id"], p["parentB"]["id"]))) for p in d.get("pairs") or []}),
        "raw_unique": d.get("unique") or [],   # kept as given (may carry gender)
    }
    with open(os.path.join(CACHE, pal + ".json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, sort_keys=True)
    done += 1
    print(f"[{len(ids) - len(todo) + done}/{len(ids)}] {pal}: {len(out['pairs'])} pairs, {len(out['unique'])} unique", flush=True)
print("done", flush=True)
