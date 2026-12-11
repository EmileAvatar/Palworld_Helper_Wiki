// Compare our breeding calculator (assets/breeding.js) with the local copy of paldb.gg's answers
// (tools/paldb_cache/breeding/*.json, made by fetch_paldb_breeding.py). No network use.
// Run from the repo folder:  node tools/check_breeding.js [--exclude-unique-children] [--show N]
const fs = require("fs"), path = require("path");
const ROOT = path.join(__dirname, "..");
global.window = {};
require(path.join(ROOT, "assets", "data.js"));
const D = window.PAL_DATA, PalBreeding = require(path.join(ROOT, "assets", "breeding.js"));
const args = process.argv.slice(2), show = +(args[args.indexOf("--show") + 1] || 5);
const B = PalBreeding(D, { excludeUniqueChildren: args.includes("--exclude-unique-children") });
const name = id => B.byId[id]?.name || id;

const dir = path.join(ROOT, "tools", "paldb_cache", "breeding");
const files = fs.existsSync(dir) ? fs.readdirSync(dir).filter(f => f.endsWith(".json")) : [];
if (!files.length) { console.log("No cached answers yet: run python tools/fetch_paldb_breeding.py first."); process.exit(1); }

// our table: child -> set of "a|b" (sorted ids)
const ours = new Map();
for (const t of B.allPairs()) {
  const k = [t.a, t.b].sort().join("|");
  if (!ours.has(t.child)) ours.set(t.child, new Set());
  ours.get(t.child).add(k);
}
let same = 0, diff = 0, pairsOk = 0, pairsTotal = 0;
const report = [];
for (const f of files) {
  const c = JSON.parse(fs.readFileSync(path.join(dir, f), "utf8"));
  const theirs = new Set([...c.pairs, ...c.unique].map(p => [...p].sort().join("|")));
  const mine = ours.get(c.child) || new Set();
  const missing = [...theirs].filter(k => !mine.has(k)), extra = [...mine].filter(k => !theirs.has(k));
  pairsTotal += theirs.size; pairsOk += theirs.size - missing.length;
  if (!missing.length && !extra.length) { same++; continue; }
  diff++;
  report.push({ child: c.child, missing, extra });
}
console.log(`Checked ${files.length} Pals against paldb.gg (game build ${JSON.parse(fs.readFileSync(path.join(dir, files[0]), "utf8")).gameVersion}).`);
console.log(`Same parent pairs: ${same} Pals. Different: ${diff}. Pairs we also have: ${pairsOk} / ${pairsTotal}.`);
for (const r of report.slice(0, show)) {
  const fmt = l => l.slice(0, 6).map(k => k.split("|").map(name).join(" + ")).join("; ") + (l.length > 6 ? ` … (${l.length})` : "");
  console.log(`\n${name(r.child)} (${r.child})`);
  if (r.missing.length) console.log(`  paldb only (${r.missing.length}): ${fmt(r.missing)}`);
  if (r.extra.length) console.log(`  ours only  (${r.extra.length}): ${fmt(r.extra)}`);
}
