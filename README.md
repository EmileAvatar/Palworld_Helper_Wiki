# Palworld Helper Wiki (unofficial)

### 👉 Open the site: **[emileavatar.github.io/Palworld_Helper_Wiki](https://emileavatar.github.io/Palworld_Helper_Wiki/)**

> **Unofficial fan tool. Not an official Palworld product.**
> This is a free, non-commercial reference tool. It is not affiliated with, endorsed or sponsored by Pocketpair, Inc.
>
> *Palworld* and all game data, text, icons and images in this repository (`assets/`) are © Pocketpair, Inc. All rights belong to their respective owners. The data was read from the game's own files in a legally purchased copy of the game, for reference only.
>
> If you are a rights holder and want anything changed or removed, please get in touch and it will be done promptly.
>
> Built with the help of AI (Claude, by Anthropic). See [AI disclosure](#ai-disclosure).

A single-page reference for Palworld Pals and crafting:

- **Pals** (top-right tab): every Paldeck Pal, filterable by **element**, **work suitability** (best Pals first) and **partner-skill group** (mounts, gliders, combat buffs, ranch drops and more). Alphas and variants can be shown too.
  - **Right side:** description, work levels, stats, the **partner skill** (with rank 1–5 values and the gear it needs), fixed **passive skills**, **active skills** by level, and drops.
- **Items** (top-right tab): every item in **crafting order** (an item never appears above something it's made from), by category and type.
  - **Right side:** the total base resources, the **production chain** from raw material to finished item with the crafting station for each step, which Pals drop it, and what it's used in.
- **Buildings** (top-right tab): every building, by build-menu category and type, plus an **Ancient Technology** group; ordered by tech level or name. Storage shows its slot count.
  - **Right side:** build cost and base resources, tech level and points, power use, the **Pal work** it needs, what has to be done first (tower boss, lab research, earlier tech), and for crafting stations everything made there.
- **Breeding** (top-right tab), using the game's own breeding data (breeding power, tie-breakers and the special parent pairs):
  - **Calculator:** Parent A + Parent B = child (with ♂/♀ for the pairs where gender matters). Click any Pal to see every pair that makes it, the ones you can breed now first.
  - **Path finder:** the fewest generations from the Pals you have to a target. If it can't be reached yet, it suggests Pals to catch.
  - **My Pals:** tick the Pals you have (saved in your browser only), or **import them from your save file**: pick `Level.sav` (and `GlobalPalStorage.sav` for the global Palbox) from `%LOCALAPPDATA%\Pal\Saved\SaveGames\<SteamID>\<world>\`. The save is read on your own PC; nothing is uploaded. **Special pairs:** every combination that overrides the normal rule.
  - Every Pal's info box also has a **Breed** tab listing the pairs that make it.
- **Search** jumps to any Pal, item or building.

Technology and a Map are planned.

## Links

- [Palworld Wiki](https://palworld.wiki.gg/): the main community wiki for the game
- [Palworld Tools](https://www.palworld.tools/): community tools for the game
- [Palworld on Steam](https://store.steampowered.com/app/1623730/Palworld/): buy and play the game
- [Official site](https://www.pocketpair.jp/palworld)

## Using it

Open `index.html` in a browser. There's no server or build step, and it works offline.

## Repository layout

```
index.html              the whole site (HTML, CSS and JS in one file)
assets/data.js          generated game data: Pals, items, stations, skills
assets/breeding.js      the breeding calculator (game rule), used by the site and the check script
assets/LoadSave.js      reads the Pals out of a Palworld save file (in the browser)
assets/OodleDecode.js   Oodle (Kraken) decoder for the saves: ooz-wasm, GPL-3.0-or-later (built by tools/build_oodle_decode.py)
assets/icons/           Pal, item and building icons used by the site
vendor/ooz-wasm/        ooz-wasm: licence (GPL v3), full source code and the original build
tools/export_data.py    rebuilds assets/ from a local export of the game files
tools/check_breeding.js   checks assets/breeding.js against a local copy of paldb.gg's breeding answers
tools/fetch_paldb_breeding.py  makes that local copy (slowly, once per Pal; not published)
```

## Refreshing the data after a game update

1. Export the game's data tables and icons with [UnrealExporter](https://github.com/whotookzakum/UnrealExporter) into `..\game_export` (raw game files are never committed).
2. Run `python tools/export_data.py`. The output is identical on every run, so git only shows real changes.

## Third-party code

- **ooz-wasm** by Alexander Drozdov (https://github.com/SnosMe/ooz-wasm), the WebAssembly build of **ooz** by Powzix (https://github.com/powzix/ooz), an open-source Oodle Kraken decompressor. Licence: **GNU General Public License v3 or later** ([vendor/ooz-wasm/LICENSE](vendor/ooz-wasm/LICENSE)). Used, unchanged except for being turned into a plain script, in `assets/OodleDecode.js` to read Palworld save files. Full source code: [vendor/ooz-wasm/source/](vendor/ooz-wasm/source/).

## AI disclosure

This site was built with the help of AI (Claude, by Anthropic), directed and reviewed by EmileAvatar. The game data and images are not AI-generated: they come straight from the game files. AI can make mistakes, so check in-game if something looks wrong.
