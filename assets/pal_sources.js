// Where items come from Pals: Ranch, hunting (drops) and Alpha Pals. Shared by production.html and farm.html.
//   const PS = PalSources(window.PAL_DATA, "assets/");
//   PS.of(itemId) -> { hunt: [{ pal, rate, min, max }], alpha: [...], ranch: [pal] } or null
//   PS.cell(itemId, max) -> HTML: Ranch line, Hunt line (first `max` Pals + an arrow for the rest), Alpha line
// Sources:
//   Hunt / Alpha: the game's drop table (each Pal's `drops` in data.js).
//   Ranch: not in any game table (it's in each Pal's own blueprint), so it's read from the partner skill sentence
//          that mentions the Ranch, e.g. "Sometimes drops Wool when assigned to Ranch."
// Every list is in Paldeck order (#001 first) so early-game Pals come first; Alphas use their normal Pal's number.
(function () {
  const CSS = `
  .src { display: flex; flex-direction: column; gap: 3px; }
  .src .line { display: flex; align-items: center; gap: 6px; }
  .src .how { flex: none; width: 46px; text-align: center; font-size: 11px; padding: 1px 0; border-radius: 3px; background: #4a2f2a; color: #ffb4a0; }
  .src .how.ranch { background: #2f4a2c; color: #b6f0a8; }
  .src .how.alpha { background: #4a3f22; color: #f2d58b; }
  .src .pals { display: inline-flex; align-items: center; gap: 2px; flex-wrap: wrap; }
  .src a.pal img { width: 28px; height: 28px; object-fit: contain; border-radius: 50%; background: var(--box, #283a48); display: block; }
  .src a.pal:hover img { outline: 2px solid var(--glow, #5fd4c4); }
  .src .more { font-size: 12px; color: var(--muted, #91a6b5); cursor: help; }
  .src .morebtn { padding: 1px 7px; background: var(--box, #283a48); border: 1px solid var(--line, #43596b); border-radius: 10px; font: inherit; font-size: 12px; color: var(--muted, #91a6b5); cursor: pointer; }
  .src .morebtn:hover { color: var(--text, #e2ebf0); border-color: var(--glow, #5fd4c4); }
  .src .rest { display: none; flex-wrap: wrap; gap: 2px; margin-left: 52px; }
  .src .rest.open { display: flex; }`;

  window.PalSources = function (D, BASE = "assets/") {
    if (!document.getElementById("pal-sources-css")) {
      const st = document.createElement("style"); st.id = "pal-sources-css"; st.textContent = CSS; document.head.appendChild(st);
    }
    const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
    const lower = {};
    for (const i of D.items) lower[i.id.toLowerCase()] = i.id;
    const norm = id => lower[String(id).toLowerCase()] || id;   // drop tables sometimes spell ids in another case

    const SRC = {};
    const src = id => SRC[id] || (SRC[id] = { hunt: [], alpha: [], ranch: [] });
    const ALPHAS = D.pals.filter(p => p.kind === "alpha" && !p.unreleased).length;
    const NAMES = D.items.map(i => [i.name, i.id]).filter(([n]) => n && n.length > 2).sort((a, b) => b[0].length - a[0].length);
    for (const p of D.pals) {
      if ((p.kind !== "dex" && p.kind !== "alpha") || p.unreleased) continue;
      for (const d of p.drops || []) src(norm(d.item))[p.kind === "alpha" ? "alpha" : "hunt"].push({ pal: p, rate: d.rate, min: d.min, max: d.max });
      if (p.kind !== "dex" || !p.partner?.groups?.includes("ranch")) continue;
      for (let s of (p.partner.desc || "").split(/(?<=\.)\s+/).filter(s => /Ranch/.test(s))) {
        for (const [n, id] of NAMES) if (s.includes(n)) { src(id).ranch.push(p); s = s.split(n).join("\u0000"); }  // longest names first
      }
    }
    const DEX_NO = {};
    for (const p of D.pals) if (p.kind === "dex" && p.no) DEX_NO[p.tribe || p.id] = DEX_NO[p.tribe || p.id] || p.no;
    const palNo = p => String(p.no || DEX_NO[p.tribe] || DEX_NO[p.id] || "999");
    const byDex = (a, b) => palNo(a).localeCompare(palNo(b), undefined, { numeric: true });
    for (const v of Object.values(SRC)) {
      for (const k of ["hunt", "alpha"]) v[k].sort((a, b) => byDex(a.pal, b.pal));
      v.ranch = [...new Set(v.ranch)].sort(byDex);
      // an Alpha of a species that already drops it adds nothing: keep only the Alphas that are different
      const tribes = new Set(v.hunt.map(h => h.pal.tribe || h.pal.id));
      v.alphaNew = v.alpha.length > ALPHAS / 2 ? v.alpha : v.alpha.filter(a => !tribes.has(a.pal.tribe || a.pal.id));
      // the earliest Pal (Paldeck order) that gives it: used to sort "beginner first"
      v.first = [...v.ranch, ...v.hunt.map(h => h.pal), ...v.alphaNew.map(a => a.pal)].sort(byDex)[0];
    }
    const of = id => { const s = SRC[norm(id)]; return s && (s.hunt.length || s.alpha.length || s.ranch.length) ? s : null; };

    function icon(x) {
      const p = x.pal || x;
      const t = p.name + (x.rate != null ? ` · ${x.rate}% chance, ${x.min === x.max ? x.min : x.min + "–" + x.max}` : "");
      return `<a class="pal" href="index.html#${esc(p.id)}" title="${esc(t)}"><img src="${BASE + p.icon}" alt="${esc(p.name)}" loading="lazy"></a>`;
    }
    // one line of Pals: the first `max`, then a small arrow that opens the rest underneath (same cell)
    function line(tag, cls, list, max) {
      const more = list.length - max;
      return `<div class="line"><span class="how ${cls}">${tag}</span><span class="pals">${list.slice(0, max).map(icon).join("")}</span>`
        + (more > 0 ? `<button class="morebtn" title="Show all ${list.length}">+${more} ▾</button></div><div class="rest">${list.slice(max).map(icon).join("")}</div>` : "</div>");
    }
    function cell(id, max = 8) {
      const s = of(id); if (!s) return "";
      const a = s.alphaNew;
      return `<div class="src">${s.ranch.length ? line("Ranch", "ranch", s.ranch, max) : ""}${s.hunt.length ? line("Hunt", "", s.hunt, max) : ""}${
        a.length > ALPHAS / 2 ? `<div class="line"><span class="how alpha">Alpha</span><span class="more" title="Alpha Pals are the big glowing ones with a name, found at set spots">Most Alpha Pals (${a.length})</span></div>`
        : a.length ? line("Alpha", "alpha", a, max) : ""}</div>`;
    }
    // call once per page: the arrow buttons open / close the rest of a line
    function wire(root) {
      root.addEventListener("click", e => {
        const b = e.target.closest(".src .morebtn"); if (!b) return;
        const r = b.parentElement.nextElementSibling, open = r.classList.toggle("open");
        b.textContent = open ? "less ▴" : `+${r.children.length} ▾`;
        e.stopPropagation();
      });
    }
    return { of, cell, wire, all: SRC, ALPHAS, palNo, byDex };
  };
})();
