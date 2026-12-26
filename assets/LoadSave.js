/* LoadSave.js: read the Pals out of Palworld save files, in the browser. Nothing is uploaded.
 *
 * Works with Level.sav (the world: your Palbox, party and base Pals) and GlobalPalStorage.sav
 * (the global Palbox). Uses OodleDecode.js (GPL, ooz) for the "PlM" (Oodle) saves the game writes
 * since 0.6, and the browser's own zlib for older "PlZ" saves.
 *
 * Save file layout:
 *   bytes 0-3  size unpacked, 4-7 size packed, 8-10 "PlM" (Oodle) or "PlZ" (zlib), 11 "1" (or "2" = zlib twice)
 *   then the packed data -> an Unreal "GVAS" save. Each Pal is stored with tagged fields
 *   (name, type, size, value): CharacterID (NameProperty), Gender (EnumProperty), Level (ByteProperty).
 *   We look those tags up directly instead of parsing the whole save.
 *
 * API: LoadSave.pick()            -> File[] (opens the file dialog; remembers the save folder)
 *      LoadSave.read(file)         -> { file, pals: [{ id, gender: "m"|"f"|null, level }] }
 *      LoadSave.gvas(file)         -> Uint8Array, the unpacked save (for reading other fields)
 *      LoadSave.palsOf(gvasBytes)  -> the same Pal list as read(), from bytes you already unpacked
 *                                     (each Pal may have add: { kindling: 1, ... } = work levels from items)
 *      LoadSave.storePals(file, pals) / storedPals() / forgetPals()
 *                                  -> "My Pals" in localStorage, shared by map.html and production.html
 *      LoadSave.SAVE_FOLDER        -> where the saves are, to paste into the file dialog
 */
(function () {
  const SAVE_FOLDER = "%LOCALAPPDATA%\\Pal\\Saved\\SaveGames";

  // Open the file dialog. Where the browser supports it (Chrome, Edge), the dialog is given an id so it
  // reopens in the folder used last time: after the first pick, it opens straight in the save folder.
  // Browsers can't open a folder by path themselves, so the first time the user pastes SAVE_FOLDER into
  // the dialog's address bar.
  async function pick() {
    if (window.showOpenFilePicker) {
      try {
        const hs = await showOpenFilePicker({ id: "palworld-saves", multiple: true,
          types: [{ description: "Palworld save (.sav)", accept: { "application/octet-stream": [".sav"] } }] });
        return Promise.all(hs.map(h => h.getFile()));
      } catch (e) {
        if (e.name === "AbortError") return [];          // cancelled
        // some browsers refuse on file:// pages: fall back to a plain file input
      }
    }
    return new Promise(resolve => {
      const inp = document.createElement("input");
      inp.type = "file"; inp.accept = ".sav"; inp.multiple = true;
      inp.onchange = () => resolve([...inp.files]);
      inp.click();
    });
  }

  async function unzlib(bytes) {
    const s = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate"));
    return new Uint8Array(await new Response(s).arrayBuffer());
  }
  // the save's packed data -> GVAS bytes
  async function unpack(buf) {
    const v = new DataView(buf.buffer, buf.byteOffset, buf.byteLength);
    const raw = v.getUint32(0, true), magic = String.fromCharCode(buf[8], buf[9], buf[10]), type = buf[11];
    const data = buf.subarray(12);
    if (magic === "PlM") {
      if (!window.OodleDecode) throw new Error("the Oodle decoder (OodleDecode.js) didn't load");
      return OodleDecode.decompress(data, raw);
    }
    if (magic === "PlZ") {
      let out = await unzlib(data);
      if (type === 0x32) out = await unzlib(out);       // "2": zlib inside zlib
      return out;
    }
    if (String.fromCharCode(buf[0], buf[1], buf[2], buf[3]) === "GVAS") return buf;   // already unpacked
    throw new Error("this doesn't look like a Palworld save (expected PlM or PlZ)");
  }

  // ---- reading tagged fields straight out of the GVAS bytes ----
  const latin1 = new TextDecoder("latin1"), utf16 = new TextDecoder("utf-16le");
  function fstring(s) {                                   // how Unreal writes a short ASCII string
    const b = new Uint8Array(4 + s.length + 1);
    new DataView(b.buffer).setInt32(0, s.length + 1, true);
    for (let i = 0; i < s.length; i++) b[4 + i] = s.charCodeAt(i);
    return b;
  }
  function indexOfBytes(hay, needle, from) {
    const first = needle[0], last = hay.length - needle.length;
    outer: for (let i = hay.indexOf(first, from); i !== -1 && i <= last; i = hay.indexOf(first, i + 1)) {
      for (let j = 1; j < needle.length; j++) if (hay[i + j] !== needle[j]) continue outer;
      return i;
    }
    return -1;
  }
  function parse(b) {
    const v = new DataView(b.buffer, b.byteOffset, b.byteLength);
    const readStr = p => {
      const n = v.getInt32(p, true);
      if (n >= 0) return [latin1.decode(b.subarray(p + 4, p + 4 + Math.max(0, n - 1))), p + 4 + n];
      return [utf16.decode(b.subarray(p + 4, p + 4 - n * 2 - 2)), p + 4 - n * 2];
    };
    const tags = name => {                                 // every "name" field: position + where its value starts
      const key = fstring(name), out = [];
      for (let i = indexOfBytes(b, key, 0); i !== -1; i = indexOfBytes(b, key, i + key.length)) {
        try { const [type, p] = readStr(i + key.length); out.push({ at: i, type, p: p + 8 }); } catch { }
      }
      return out;
    };
    const tagCache = {};
    tags.cache = name => tagCache[name] || (tagCache[name] = tags(name));
    const ids = tags("CharacterID").filter(t => t.type === "NameProperty");
    const gs = tags("Gender").filter(t => t.type === "EnumProperty"), lvs = tags("Level").filter(t => t.type === "ByteProperty");
    // fields of one Pal sit between its CharacterID and the next one (or just before it)
    const near = (list, k) => {
      const a = ids[k].at, z = ids[k + 1]?.at ?? b.length, prev = ids[k - 1]?.at ?? 0;
      return list.find(t => t.at > a && t.at < z) || [...list].reverse().find(t => t.at < a && t.at > prev);
    };
    // work levels a Pal got on top of its species' (work-skill items): GotWorkSuitabilityAddRankList =
    // array of { WorkSuitability (enum), Rank (int) }. It sits after the Pal's CharacterID.
    const adds = tags("GotWorkSuitabilityAddRankList").filter(t => t.type === "ArrayProperty").map(t => {
      const end = t.p + v.getInt32(t.p - 8, true) + 64, add = {}, ws = [], rk = [];
      const inRange = (name, type) => tags.cache(name).filter(x => x.type === type && x.at > t.at && x.at < end);
      for (const e of inRange("WorkSuitability", "EnumProperty")) { const [, p] = readStr(e.p); ws.push(readStr(p + 1)[0].split("::").pop()); }
      for (const r of inRange("Rank", "IntProperty")) rk.push(v.getInt32(r.p + 1, true));
      ws.forEach((w, i) => { const k = WORK_KEY[w]; if (k && rk[i]) add[k] = (add[k] || 0) + rk[i]; });
      return { at: t.at, add };
    });
    const pals = [];
    ids.forEach((t, k) => {
      const id = readStr(t.p + 1)[0];
      if (!id || id === "None") return;
      let gender = null, level = null;
      const g = near(gs, k), l = near(lvs, k);
      if (g) { const [, p] = readStr(g.p); const s = readStr(p + 1)[0]; gender = /Female/.test(s) ? "f" : /Male/.test(s) ? "m" : null; }
      if (l) { const [, p] = readStr(l.p); level = b[p + 1]; }
      const z = ids[k + 1]?.at ?? b.length, a = adds.find(x => x.at > t.at && x.at < z);
      pals.push(a && Object.keys(a.add).length ? { id, gender, level, add: a.add } : { id, gender, level });
    });
    return pals;
  }
  // the save's work names -> the keys data.js uses for Pal work (kindling, handiwork, ...)
  const WORK_KEY = { EmitFlame: "kindling", Watering: "watering", Seeding: "planting", GenerateElectricity: "electricity",
    Handcraft: "handiwork", Collection: "gathering", Deforest: "lumbering", Mining: "mining", ProductMedicine: "medicine",
    Cool: "cooling", Transport: "transporting", MonsterFarm: "farming", OilExtraction: "oil" };

  async function read(file) {
    const buf = new Uint8Array(await file.arrayBuffer());
    if (buf.length < 16) throw new Error(`${file.name} is too small to be a save`);
    return { file: file.name, pals: parse(await unpack(buf)) };
  }

  // the unpacked GVAS bytes of a save, for pages that read other things than Pals (e.g. map.html: base positions)
  async function gvas(file) {
    const buf = new Uint8Array(await file.arrayBuffer());
    if (buf.length < 16) throw new Error(`${file.name} is too small to be a save`);
    return unpack(buf);
  }

  // "My Pals", shared by the pages (map.html and production.html): kept in this browser only, and loading
  // another save replaces it. Only what the pages use is kept: species, level and extra work levels.
  // (not "palworldHelper.myPals": index.html's Breeding page keeps its own tick list of species there)
  const PALSTORE = "palworldHelper.savePals";
  function storePals(file, pals) {
    localStorage.setItem(PALSTORE, JSON.stringify({ file, at: Date.now(),
      pals: pals.map(p => p.add ? { id: p.id, level: p.level, add: p.add } : { id: p.id, level: p.level }) }));
  }
  function storedPals() {
    try { const s = JSON.parse(localStorage.getItem(PALSTORE) || "null"); return s && Array.isArray(s.pals) ? s : null; }
    catch { return null; }
  }
  function forgetPals() { localStorage.removeItem(PALSTORE); }
  // Clean-up: an early test build saved {file, at, pals} under "palworldHelper.myPals", which breaks the
  // Breeding page (it expects an array). Move it to the right key.
  try {
    const OLD = "palworldHelper.myPals", o = JSON.parse(localStorage.getItem(OLD) || "null");
    if (o && !Array.isArray(o)) {
      if (Array.isArray(o.pals) && !storedPals()) localStorage.setItem(PALSTORE, JSON.stringify(o));
      localStorage.removeItem(OLD);
    }
  } catch { }

  window.LoadSave = { pick, read, gvas, palsOf: parse, storePals, storedPals, forgetPals, SAVE_FOLDER };
})();
