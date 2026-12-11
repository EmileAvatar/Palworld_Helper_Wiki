// Palworld breeding, from the game's own data (window.PAL_DATA from assets/data.js).
// Works in the browser (window.PalBreeding) and in Node (module.exports), so the site and the
// check script use exactly the same code.
//
// The rule (game data: DT_PalMonsterParameter_Common + DT_PalCombiUnique):
//  1. Special pairs (breedUnique) win. A few need a male / female parent (Katress x Wixen).
//  2. (Two of the same species give that species only through the special pairs, or because the rank rule
//     lands on it; there is no separate rule. Panthalus + Panthalus gives Aegidron.)
//  3. Otherwise: target = floor((rank A + rank B + 1) / 2); the child is the breedable Pal whose
//     breeding rank is closest to it. Ties: lower breedPriority wins.
//     Not breedable this way: Pals flagged breedIgnore (they only come from special pairs).
(function (root) {
  function PalBreeding(D, opt = {}) {
    const byId = Object.fromEntries(D.pals.map(p => [p.id, p]));
    const dex = D.pals.filter(p => p.kind === "dex");
    const byTribe = {};
    for (const p of dex) byTribe[p.tribe || p.id] = p;
    const tribeOf = id => byId[id]?.tribe || id;
    const rankOf = id => (byTribe[tribeOf(id)] || byId[id])?.breedRank || 0;
    // children of special pairs that never come from the rank rule (option, to match the game)
    const uniqueChildren = new Set(D.breedUnique.filter(u => u.a !== u.b).map(u => u.child));
    const pool = dex.filter(p => !p.breedIgnore && p.breedRank > 0 && byId[p.id]
      && !(opt.excludeUniqueChildren && uniqueChildren.has(p.id)))
      .sort((a, b) => a.breedRank - b.breedRank || a.breedPriority - b.breedPriority);

    // special pairs by "tribeA|tribeB" (both orders), with the gender each parent needs
    const uniq = new Map();
    for (const u of D.breedUnique) {
      if (!byId[u.child]) continue;                       // child not in the game data (unreleased)
      for (const [x, y, gx, gy] of [[u.a, u.b, u.ga, u.gb], [u.b, u.a, u.gb, u.ga]]) {
        const k = x + "|" + y;
        if (!uniq.has(k)) uniq.set(k, []);
        if (!uniq.get(k).some(e => e.child === u.child && e.ga === gx && e.gb === gy)) uniq.get(k).push({ child: u.child, ga: gx, gb: gy });
      }
    }

    function byRank(target) {
      let best = null, bd = Infinity;
      for (const p of pool) {
        const d = Math.abs(p.breedRank - target);
        if (d < bd || (d === bd && p.breedPriority < best.breedPriority)) { best = p; bd = d; }
      }
      return best;
    }

    // child of A x B. ga / gb: "m", "f" or undefined (unknown).
    // Returns { child, how: "unique" | "same" | "rank", gender?: {a, b} }, or for a gender-dependent pair
    // with unknown genders: { options: [{child, gender: {a, b}}], how: "unique" }.
    function child(a, b, ga, gb) {
      if (!byId[a] || !byId[b]) return null;
      const ta = tribeOf(a), tb = tribeOf(b), hits = uniq.get(ta + "|" + tb) || [];
      if (hits.length) {
        const fit = hits.filter(h => (!h.ga || !ga || h.ga === ga) && (!h.gb || !gb || h.gb === gb));
        const gendered = fit.filter(h => h.ga || h.gb), plain = fit.filter(h => !h.ga && !h.gb);
        if (gendered.length && (!ga || !gb) && gendered.some(h => (h.ga && !ga) || (h.gb && !gb)))
          return { how: "unique", options: fit.map(h => ({ child: h.child, gender: { a: h.ga, b: h.gb } })) };
        const h = gendered[0] || plain[0];
        if (h) return { child: h.child, how: "unique", gender: h.ga || h.gb ? { a: h.ga, b: h.gb } : undefined };
      }
      // no general "same species -> same species" rule: the game only does that through the special-pair
      // table (X + X rows). Two of a Pal that isn't in it (e.g. Panthalus, Astralym) follow the rank rule.
      // Checked against paldb.gg for all 288 Pals (2026-12-11).
      const c = byRank(Math.floor((rankOf(a) + rankOf(b) + 1) / 2));
      return c ? { child: c.id, how: ta === tb && c.id === (byTribe[ta] || byId[a]).id ? "same" : "rank" } : null;
    }

    // every unordered pair of Paldeck Pals -> its child (or each gender option). Cached.
    let table = null;
    function allPairs() {
      if (table) return table;
      table = [];
      const ids = dex.map(p => p.id);
      for (let i = 0; i < ids.length; i++) for (let j = i; j < ids.length; j++) {
        const r = child(ids[i], ids[j]);
        if (!r) continue;
        if (r.options) for (const o of r.options) table.push({ a: ids[i], b: ids[j], child: o.child, how: "unique", gender: o.gender });
        else table.push({ a: ids[i], b: ids[j], child: r.child, how: r.how, gender: r.gender });
      }
      return table;
    }
    // every pair that makes this child
    const parentsOf = id => allPairs().filter(t => t.child === id);

    // 288 x 288 table of children (as Paldeck indexes), built once: makes the path finder fast enough
    // to try it once per Pal you could catch (the "catch one of these" suggestions)
    const dexIds = dex.map(p => p.id), idx = new Map(dexIds.map((id, i) => [id, i]));
    let M = null;
    function matrix() {
      if (M) return M;
      M = dexIds.map(() => new Array(dexIds.length));
      for (let i = 0; i < dexIds.length; i++) for (let j = i; j < dexIds.length; j++) {
        const r = child(dexIds[i], dexIds[j]);
        const outs = (r ? (r.options ? r.options.map(o => o.child) : [r.child]) : []).map(c => idx.get(c)).filter(x => x != null);
        M[i][j] = M[j][i] = outs;
      }
      return M;
    }
    const dexIndex = id => idx.get(byTribe[tribeOf(id)]?.id || id);

    // fewest generations from the Pals you have to a target. have: Pal ids (any amount of each).
    // Breadth first: each generation adds every child two owned Pals can make (only new pairs are
    // tried). Returns the steps [{a, b, child, gen}] that lead to the target, or null.
    function path(have, target, maxGen = 8) {
      const m = matrix(), t = idx.get(target);
      if (t == null) return null;
      const from = new Map();                                // dex index -> step that made it (null = owned)
      for (const h of have) { const i = dexIndex(h); if (i != null) from.set(i, null); }
      if (from.has(t)) return [];
      let fresh = [...from.keys()];
      for (let gen = 1; gen <= maxGen && fresh.length; gen++) {
        const owned = [...from.keys()], add = new Map();
        for (const a of fresh) for (const b of owned) for (const c of m[a][b])
          if (!from.has(c) && !add.has(c)) add.set(c, { a: dexIds[a], b: dexIds[b], child: dexIds[c], gen });
        for (const [c, s] of add) from.set(c, s);
        if (from.has(t)) {                                   // walk back to list only the steps that matter
          const steps = [], need = [t], seen = new Set();
          while (need.length) {
            const n = need.pop(), s = from.get(n);
            if (!s || seen.has(n)) continue;
            seen.add(n); steps.push(s); need.push(idx.get(s.a), idx.get(s.b));
          }
          return steps.sort((x, y) => x.gen - y.gen);
        }
        fresh = [...add.keys()];
      }
      return null;
    }

    // target can't be reached: which single Pal, if caught, would make it reachable?
    // Best first: fewest generations, then easier to catch (lower rarity), then fewest breedings.
    function suggest(have, target, max = 12) {
      const owned = new Set(have.map(dexIndex));
      const out = [];
      for (const p of dex) {
        if (p.breedIgnore || owned.has(idx.get(p.id)) || p.id === target) continue;
        const steps = path([...have, p.id], target);
        if (steps) out.push({ id: p.id, gens: Math.max(0, ...steps.map(s => s.gen)), steps, rarity: p.rarity || 0 });
      }
      return out.sort((a, b) => a.gens - b.gens || a.rarity - b.rarity || a.steps.length - b.steps.length).slice(0, max);
    }

    return { child, parentsOf, allPairs, path, suggest, pool, byId, tribeOf };
  }
  if (typeof module === "object" && module.exports) module.exports = PalBreeding;
  else root.PalBreeding = PalBreeding;
})(typeof window !== "undefined" ? window : globalThis);
