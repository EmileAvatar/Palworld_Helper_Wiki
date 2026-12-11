"""Build assets/OodleDecode.js from the ooz-wasm build in vendor/ooz-wasm/.

ooz-wasm (GPL-3.0-or-later, https://github.com/SnosMe/ooz-wasm) is the open-source ooz Kraken
decompressor (powzix/ooz) compiled to WebAssembly. Its build is an ES module, which browsers won't
load from a page opened as a local file (file://). This script turns it into a plain script:

  1. `import.meta.url` is replaced by the script's own URL (document.currentScript), and
  2. `export default Module;` is removed; a small wrapper (based on ooz-wasm's index.js) exposes
     window.OodleDecode = { load(), decompress(data, rawSize) } instead.

Nothing else is changed. The full source is in vendor/ooz-wasm/source/, the licence in vendor/ooz-wasm/LICENSE.
Run from the repo folder:  python tools/build_oodle_decode.py
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, "vendor", "ooz-wasm", "ooz.original.js"), encoding="utf-8").read()
assert src.count("export default Module;") == 1, "unexpected ooz.js build: check the transformation"
body = src.replace("import.meta.url", "__oozUrl").replace("export default Module;", "")

HEADER = """/* OodleDecode.js: Oodle Kraken decompression in the browser, for reading Palworld save files (PlM).
 *
 * Contains ooz-wasm 2.0.0 by Alexander Drozdov (https://github.com/SnosMe/ooz-wasm), the WebAssembly build
 * of ooz, the open-source Kraken decompressor by Powzix (https://github.com/powzix/ooz).
 * Copyright (C) 2016 Powzix; ooz-wasm (C) Alexander Drozdov.
 *
 * This program is free software: you can redistribute it and/or modify it under the terms of the GNU
 * General Public License as published by the Free Software Foundation, either version 3 of the License,
 * or (at your option) any later version. This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A
 * PARTICULAR PURPOSE. See the GNU General Public License for more details: vendor/ooz-wasm/LICENSE
 * or <https://www.gnu.org/licenses/>.
 *
 * Changes (made by tools/build_oodle_decode.py): the ES module build was turned into a plain script
 * (import.meta.url -> the script's URL; the export replaced by window.OodleDecode). Full source code:
 * vendor/ooz-wasm/source/ in this repository.
 */
(function () {
var __oozUrl = (document.currentScript && document.currentScript.src) || location.href;
"""
FOOTER = """
// ---- wrapper, based on ooz-wasm's index.js ----
var OOZ_SAFE_SPACE = 64, inst = null, ready = null;
function load() {
  if (!ready) ready = Module().then(function (m) { inst = m; return m; });
  return ready;
}
// data: Uint8Array (Kraken-compressed), rawSize: the size it unpacks to. Returns a new Uint8Array.
async function decompress(data, rawSize) {
  await load();
  var cPtr = inst._malloc(data.byteLength);
  inst.HEAPU8.set(data, cPtr);
  var dPtr = inst._malloc(rawSize + OOZ_SAFE_SPACE);
  try {
    var res = inst._Kraken_Decompress(cPtr, data.byteLength, dPtr, rawSize);
    if (res < 0) throw new Error("Failed to decode (Oodle Kraken)");
    if (res !== rawSize) throw new Error("Decompressed size is different from expected");
    return inst.HEAPU8.slice(dPtr, dPtr + rawSize);
  } finally { inst._free(cPtr); inst._free(dPtr); }
}
window.OodleDecode = { load: load, decompress: decompress };
})();
"""
with open(os.path.join(ROOT, "assets", "OodleDecode.js"), "w", encoding="utf-8", newline="\n") as f:
    f.write(HEADER + body + FOOTER)
print("wrote assets/OodleDecode.js")
