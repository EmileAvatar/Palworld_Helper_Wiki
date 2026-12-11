# ooz-wasm (third-party, GPL-3.0-or-later)

Used to read Palworld save files in the browser: since game version 0.6 the saves are packed with
Oodle Kraken ("PlM" in the file header), which browsers can't unpack on their own.

| | |
|---|---|
| Project | ooz-wasm 2.0.0 by Alexander Drozdov: https://github.com/SnosMe/ooz-wasm (npm: `ooz-wasm`) |
| Based on | ooz by Powzix (© 2016): https://github.com/powzix/ooz, an open-source Kraken / Mermaid / Selkie / Leviathan / LZNA / Bitknit decompressor |
| Licence | GNU General Public License, version 3 or (at your option) any later version: [LICENSE](LICENSE) |
| Source used | ooz-wasm git commit `ebed82851988add824e092dc4db320c8fa39aaca` (2023-11-14) |

Files:
- `ooz.original.js`: the build as published on npm (`build/ooz.js`; the WebAssembly is embedded as base64).
- `source/`: the complete source code of that build (C++ in `source/lib/`, the CMake build file, the JS wrapper).
- `LICENSE`: the GPL v3 text.

How the site uses it: `tools/build_oodle_decode.py` turns `ooz.original.js` into `assets/OodleDecode.js`, a plain
script instead of an ES module (so it also works when `index.html` is opened as a local file). Only that wrapping
changes; the decoder itself is untouched. To rebuild the WebAssembly from source, see `source/README.md`
(Emscripten + CMake).
