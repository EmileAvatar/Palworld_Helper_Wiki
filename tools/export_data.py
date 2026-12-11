"""Build the Palworld Helper Wiki data from the game's own files.

Input:  the UnrealExporter output (JSON data tables + PNG icons), default ..\\..\\game_export
        (see C:\\Exporters_games\\Palworld\\CLAUDE.md for how to make it).
Output: assets/data.js   - window.PAL_DATA = { pals, items, stations, buildings, work, skillGroups, activeSkills, passiveSkills }
        assets/icons/    - only the icons that are used (pals/, items/, buildings/)

Run from the repo folder:  python tools/export_data.py [--game-export DIR] [--out DIR]
Output is identical on every run (sorted, sort_keys) so git only shows real changes.
"""

import argparse
import glob
import json
import os
import re
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--game-export", default=os.path.join(os.path.dirname(ROOT), "game_export"))
ap.add_argument("--out", default=os.path.join(ROOT, "assets"))
ARGS = ap.parse_args()
SRC = os.path.join(os.path.abspath(ARGS.game_export), "Pal", "Content")
OUT = os.path.abspath(ARGS.out)
DT = os.path.join(SRC, "Pal", "DataTable")
TXT = os.path.join(SRC, "L10N", "en", "Pal", "DataTable", "Text")


def rows(path):
    with open(path, encoding="utf-8") as f:
        j = json.load(f)
    return (j[0] if isinstance(j, list) else j).get("Rows") or {}


class TextTable(dict):
    """Text lookup that ignores letter case: the game's keys don't always match its ids
    (e.g. Pal id WindChimes = Hangyu, but its name key is PAL_NAME_Windchimes)."""

    def get(self, key, default=None):
        if key in self:
            return self[key]
        if not hasattr(self, "_lower"):
            self._lower = {k.lower(): v for k, v in sorted(self.items())}
        return self._lower.get(str(key).lower(), default)


def text_table(name):
    """English text: key -> string ('en Text' = unused placeholder). Case-insensitive .get()."""
    out = TextTable()
    for k, v in rows(os.path.join(TXT, name + ".json")).items():
        s = ((v or {}).get("TextData") or {}).get("LocalizedString")
        if s and s.strip() and s.strip().lower() not in ("en text", "en_text"):  # unused placeholder names
            out[k] = s.replace("\r\n", "\n").strip()
    return out


def enum(v):  # "EPalElementType::Fire" -> "Fire"
    return str(v).split("::")[-1] if v else ""


def copy_icon(asset_path, sub):
    """'/Game/Pal/Texture/X/T_a.T_a' -> copy game_export/Pal/Content/Pal/Texture/X/T_a.png to assets/icons/<sub>/T_a.png"""
    if not asset_path or asset_path == "None":
        return None
    rel = asset_path.split(".")[0].replace("/Game/", "", 1)
    src = os.path.join(SRC, rel + ".png")
    if not os.path.isfile(src):
        return None
    name = os.path.basename(rel) + ".png"
    os.makedirs(os.path.join(OUT, "icons", sub), exist_ok=True)
    dest = os.path.join(OUT, "icons", sub, name)
    if not os.path.exists(dest):
        shutil.copyfile(src, dest)
    return f"icons/{sub}/{name}"


# ---------------- text ----------------
PAL_NAME = text_table("DT_PalNameText_Common")
PAL_DESC = text_table("DT_PalLongDescriptionText")
ITEM_NAME = text_table("DT_ItemNameText_Common")
ITEM_DESC = text_table("DT_ItemDescriptionText_Common")
OBJ_NAME = text_table("DT_MapObjectNameText_Common")
UI_TEXT = text_table("DT_UI_Common_Text_Common")
SKILL_NAME = text_table("DT_SkillNameText_Common")
SKILL_DESC = text_table("DT_SkillDescText_Common")
PARTNER_DESC = text_table("DT_PalFirstActivatedInfoText")
PARTNER_APPEND = text_table("DT_PartnerSkillAppendText")


def clean(s):
    """Game text markup -> plain text: <itemName id=|X| .../> -> item name, <characterName/>, <mapObjectName/>,
    <activeSkillName/>, <uiCommon/> -> their English text; images and other tags are dropped."""
    if not s:
        return ""
    look = {
        "characterName": lambda i: PAL_NAME.get("PAL_NAME_" + i, i),
        "itemName": lambda i: ITEM_NAME.get("ITEM_NAME_" + i, i),
        "mapObjectName": lambda i: OBJ_NAME.get("MAPOBJECT_NAME_" + i, i),
        "activeSkillName": lambda i: SKILL_NAME.get("ACTION_SKILL_" + i, i),
        "uiCommon": lambda i: clean(UI_TEXT.get(i, i)),
        "img": lambda i: "",
    }
    s = re.sub(r"<(\w+) id=\|([^|]+)\|[^>]*/>", lambda m: look.get(m.group(1), lambda i: i)(m.group(2)), s)
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"[ \t]+", " ", re.sub(r" *\n *", "\n", s)).strip()


def num(v):
    return f"{v:g}"


# ---------------- Pals ----------------
WORK = [  # game field suffix -> (key, English label)
    ("EmitFlame", "kindling", "Kindling"), ("Watering", "watering", "Watering"), ("Seeding", "planting", "Planting"),
    ("GenerateElectricity", "electricity", "Generating Electricity"), ("Handcraft", "handiwork", "Handiwork"),
    ("Collection", "gathering", "Gathering"), ("Deforest", "lumbering", "Lumbering"), ("Mining", "mining", "Mining"),
    ("OilExtraction", "oil", "Oil Extraction"), ("ProductMedicine", "medicine", "Medicine Production"),
    ("Cool", "cooling", "Cooling"), ("Transport", "transporting", "Transporting"), ("MonsterFarm", "farming", "Farming"),
]
ELEMENT = {"Normal": "Neutral", "Fire": "Fire", "Water": "Water", "Leaf": "Grass", "Electricity": "Electric",
           "Ice": "Ice", "Earth": "Ground", "Dark": "Dark", "Dragon": "Dragon"}

monsters = rows(os.path.join(DT, "Character", "DT_PalMonsterParameter_Common.json"))
pal_icons = rows(os.path.join(DT, "Character", "DT_PalCharacterIconDataTable_Common.json"))
drop_rows = rows(os.path.join(DT, "Character", "DT_PalDropItem_Common.json"))
drops_by_pal = {}
for r in drop_rows.values():
    if r.get("Level", 0) != 0:
        continue
    lst = drops_by_pal.setdefault(r["CharacterID"], [])
    for i in range(1, 11):
        it = r.get(f"ItemId{i}")
        if it and it != "None":
            lst.append({"item": it, "rate": r.get(f"Rate{i}", 0), "min": r.get(f"min{i}", 0), "max": r.get(f"Max{i}", 0)})

# ---------------- skills ----------------
partner_params = rows(os.path.join(DT, "PassiveSkill", "DT_PartnerSkillParameter.json"))
passive_rows = rows(os.path.join(DT, "PassiveSkill", "DT_PassiveSkill_Main_Common.json"))
waza_rows = {enum(r["WazaType"]): r for r in rows(os.path.join(DT, "Waza", "DT_WazaDataTable_Common.json")).values()}
learnset = {}  # Pal id -> [(level, waza id)]
for r in rows(os.path.join(DT, "Waza", "DT_WazaMasterLevel_Common.json")).values():
    learnset.setdefault(r.get("PalId"), []).append((r.get("Level", 0), enum(r.get("WazaID"))))

# Partner-skill groups for the SKILLS bar. A Pal can be in several. Matched on the in-game description
# (the data tables don't say what kind of mount a Pal is). Order = order of the buttons.
SKILL_GROUPS = [
    ("mount_ground", "Ground mount", lambda d: "can be ridden" in d and not re.search(r"\bfl(y|ies|ying|ight)\b|water|swim|surf", d)),
    ("mount_fly", "Flying mount", lambda d: "can be ridden" in d and re.search(r"\bfl(y|ies|ying|ight)\b", d)),
    ("mount_swim", "Water mount", lambda d: "can be ridden" in d and re.search(r"water|swim|surf", d) and not re.search(r"\bfl(y|ies|ying|ight)\b", d)),
    ("glider", "Glider", lambda d: "glider" in d),
    ("weapon", "Weapon / tool", lambda d: re.search(r"\bequips?\b(?!ped glider)|launcher|rifle|flamethrower|shotgun|minigun|missile|grenade|be thrown|becomes a shield|katana|machine gun", d)),
    ("combat", "Fights with you", lambda d: re.search(r"\benem(y|ies)\b|follow up the player's attacks", d) and not re.search(r"detect", d)),
    ("heal", "Heal / revive", lambda d: re.search(r"\bheal|restores?\b|recover|reviv", d)),
    ("buff", "Combat buff", lambda d: re.search(r"increases?.{0,40}\b(attack|defense|damage)\b|\battack (and defense )?increases?|elemental weakness|damage dealt"
                                                 r"|less \w+ damage|buildup|barrier|invincib|bow (damage|charge)|arrows explode|cooldowns?|primal fury", d)),
    ("move", "Movement", lambda d: re.search(r"additional jump|double jump|mid-air dash|climbing speed|dash speed", d)),
    ("gather", "Mining / logging / carry", lambda d: re.search(r"mining|logging|lumbering|carrying capacity|weight of|reduces weight|destroying (stone|rock)|ore\b", d)),
    ("base", "Base / work boost", lambda d: re.search(r"at a base|base pals|work suitability|work speed", d)),
    ("ranch", "Ranch drops", lambda d: "assigned to ranch" in d),
    ("farm", "Farming", lambda d: re.search(r"\bcrops?\b|plantation|planting|harvest", d)),
    ("fishing", "Fishing", lambda d: "fish" in d),
    ("explore", "Detect / explore", lambda d: re.search(r"detect|location of|search|reveal|dungeon|treasure|night vision|stealth|invisible", d)),
    ("loot", "Capture / more items", lambda d: re.search(r"captur|more items|drop rate|drops? more|salvag|meat cleaver|picks up|items obtained|\bexp gained", d)),
]


def _rank_values(param, n, m, reference):
    """{PassiveN_EffectValueM} over the 5 partner-skill ranks -> '10-30' (or '10' when it doesn't change)."""
    if reference:
        ranks = [[x.get("Key") for x in (r.get("PassiveSkillIds") or [])] for r in (param.get("TextReferencePassiveSkills") or [])]
    else:
        ranks = [[x["SkillName"]["Key"] for x in (r.get("SkillAndParametersArray") or [])] for r in (param.get("PassiveSkills") or [])]
    vals = [(passive_rows.get(keys[n - 1]) or {}).get(f"EffectValue{m}", 0) for keys in ranks if len(keys) >= n]
    if not vals:
        return "?"
    return num(vals[0]) if vals[0] == vals[-1] else f"{num(vals[0])}-{num(vals[-1])}"


def _fill_partner(desc, param):
    def rep(mt):
        tok = mt.group(1)
        mm = re.match(r"(Reference)?Passive(\d)_EffectValue(\d)", tok)
        if mm:
            return _rank_values(param, int(mm.group(2)), int(mm.group(3)), bool(mm.group(1)))
        if tok in ("ActiveSkillMainValueByRank", "ActiveSkillOverWriteEffectTime"):
            f = "ActiveSkill_MainValueByRank" if tok == "ActiveSkillMainValueByRank" else "ActiveSkill_OverWriteEffectTimeByRank"
            v = (param.get("ActiveSkill") or {}).get(f) or []
            return f"{num(v[0])}-{num(v[-1])}" if v else "?"
        if tok.startswith("ReferenceMsgId_"):  # an extra sentence from the append table
            t = PARTNER_APPEND.get(tok[len("ReferenceMsgId_"):] + "_1")
            return "(" + clean(t) + ")" if t else ""
        return "?"
    return re.sub(r"\{(\w+)\}", rep, desc)


def partner_skill(key, base, m):
    name_id, desc_id = m.get("OverridePartnerSkillNameTextID"), m.get("OverridePartnerSkillDescTextID")
    name = (SKILL_NAME.get(name_id) if name_id not in (None, "None") else None) \
        or SKILL_NAME.get("PARTNERSKILL_" + key) or SKILL_NAME.get("PARTNERSKILL_" + base)
    desc = (PARTNER_DESC.get(desc_id) if desc_id not in (None, "None") else None) \
        or PARTNER_DESC.get("PAL_FIRST_SPAWN_DESC_" + key) or PARTNER_DESC.get("PAL_FIRST_SPAWN_DESC_" + base) or ""
    if not name:
        return None
    param = partner_params.get(key) or partner_params.get(base) or {}
    desc = re.sub(r"\s+", " ", clean(_fill_partner(desc, param))).strip()
    low = desc.lower()
    gear = [x.get("Key") if isinstance(x, dict) else x for x in (param.get("RestrictionItems") or [])]
    return {"name": name, "desc": desc, "groups": [g for g, _, test in SKILL_GROUPS if test(low)],
            "gear": [g for g in gear if g and g in ITEM_NAME_KEYS]}


ITEM_NAME_KEYS = {k[len("ITEM_NAME_"):] for k in ITEM_NAME}
active_skills, passive_skills = {}, {}


def pal_learnset(key, base):
    out = []
    for lv, wid in sorted(learnset.get(key) or learnset.get(base) or []):
        r = waza_rows.get(wid)
        name = SKILL_NAME.get("ACTION_SKILL_" + wid)
        if not r or not name:
            continue
        active_skills[wid] = {"name": name, "element": ELEMENT.get(enum(r.get("Element")), enum(r.get("Element"))),
                              "category": enum(r.get("Category")), "power": r.get("Power", 0), "cooldown": r.get("CoolTime", 0),
                              "desc": re.sub(r"\s+", " ", clean(SKILL_DESC.get("ACTION_SKILL_" + wid, ""))).strip()}
        out.append({"id": wid, "lv": lv})
    return out


def pal_passives(m):
    out = []
    for i in (1, 2, 3, 4):
        pid = m.get(f"PassiveSkill{i}")
        if not pid or pid == "None" or pid in out:
            continue
        r = passive_rows.get(pid) or {}
        name = SKILL_NAME.get("PASSIVE_" + pid)
        if not name:
            continue
        did = r.get("OverrideDescMsgID")
        desc = SKILL_DESC.get(did) if did not in (None, "None") else None
        desc = desc or SKILL_DESC.get("PASSIVE_" + pid, "")
        desc = re.sub(r"\{EffectValue(\d)\}", lambda mt: num(r.get("EffectValue" + mt.group(1), 0)), desc)
        passive_skills[pid] = {"name": name, "desc": re.sub(r"\s+", " ", clean(desc)).strip(), "rank": r.get("Rank", 0)}
        out.append(pid)
    return out


pals = []
for key, m in monsters.items():
    if not m.get("IsPal"):
        continue
    base = m.get("Tribe", "").split("::")[-1] or key
    name = PAL_NAME.get("PAL_NAME_" + key) or PAL_NAME.get("PAL_NAME_" + base)
    if not name:
        continue
    # Paldeck entry: has a Paldeck number, no special-encounter prefix, and is not a variant the game flags
    # as such - Tower bosses (IsTowerBoss, e.g. LazyDragon_Electric_Tower), and copies that borrow another
    # Pal's name (OverrideNameTextID, e.g. HadesBird_Oilrig, PlantSlime_Flower). Without this, those
    # showed as duplicate normal Pals (two Relaxaurus Lux / Mossanda Lux).
    dex = (m.get("ZukanIndex", 0) > 0
           and not re.match(r"^(BOSS|RAID|GYM|PREDATOR|SUMMON|Quest)_", key, re.I)
           and not m.get("IsBoss") and not m.get("IsTowerBoss")
           and m.get("OverrideNameTextID") in (None, "", "None"))
    kind = "dex" if dex else ("alpha" if key.upper().startswith("BOSS_") else "other")
    def pal_icon(name):
        """Icon from the game's icon table, else the standard file name T_<name>_icon_normal (some Pals,
        e.g. BadCatgirl/Nyafia, have the file but no table row)."""
        row = pal_icons.get(name)
        return (copy_icon(((row or {}).get("Icon") or {}).get("AssetPathName"), "pals") if row else None) \
            or copy_icon(f"/Game/Pal/Texture/PalIcon/Normal/T_{name}_icon_normal.T_{name}_icon_normal", "pals")

    icon, icon_from = pal_icon(key), None
    if not icon:  # no icon of its own (e.g. KingAlpaca_Ice = Kingpaca Cryst): use the base Pal's icon
        cand = re.sub(r"^(BOSS|RAID|GYM|PREDATOR|SUMMON|Quest)_", "", key, flags=re.I)
        while not icon and cand:
            icon = pal_icon(cand)
            if icon:
                icon_from = cand if cand != key else None
            elif "_" in cand:
                cand = cand.rsplit("_", 1)[0]
            else:
                break
        if not icon and "_" in key:  # e.g. Quest_Farmer03_SheepBall -> SheepBall
            icon = pal_icon(key.rsplit("_", 1)[1])
            icon_from = key.rsplit("_", 1)[1] if icon else None
    # Pals with no icon anywhere in the game files are probably not released yet
    elements = [ELEMENT.get(enum(m.get(f"ElementType{i}")), enum(m.get(f"ElementType{i}"))) for i in (1, 2)]
    pals.append({
        "id": key,
        "name": name + (" (Alpha)" if kind == "alpha" else ""),
        "kind": kind,
        "no": f"{m['ZukanIndex']:03d}{m.get('ZukanIndexSuffix', '')}" if m.get("ZukanIndex", 0) > 0 else "",
        "elements": [e for e in elements if e and e != "None"],
        "rarity": m.get("Rarity", 0),
        "size": enum(m.get("Size")),
        "desc": clean(PAL_DESC.get("PAL_LONG_DESC_" + key) or PAL_DESC.get("PAL_LONG_DESC_" + base) or ""),
        "icon": icon,
        "iconFrom": icon_from,  # set when the icon is borrowed from the base Pal
        "unreleased": not icon,  # no icon anywhere in the game files: probably not in the game yet
        "stats": {k: m.get(f) for k, f in [("hp", "Hp"), ("melee", "MeleeAttack"), ("shot", "ShotAttack"), ("defense", "Defense"),
                                            ("support", "Support"), ("craftSpeed", "CraftSpeed"), ("stamina", "Stamina"),
                                            ("walk", "WalkSpeed"), ("run", "RunSpeed"), ("rideSprint", "RideSprintSpeed")]},
        "work": {k: m[f"WorkSuitability_{f}"] for f, k, _ in WORK if m.get(f"WorkSuitability_{f}", 0) > 0},
        "food": m.get("FoodAmount", 0),
        "nocturnal": bool(m.get("Nocturnal")),
        "breedRank": m.get("CombiRank", 0),
        # breeding: tie-breaker when two Pals have the same rank (lower wins), "only from special pairs", male chance %
        "breedPriority": m.get("CombiDuplicatePriority", 0),
        "tribe": enum(m.get("Tribe")) or key,   # species for breeding (an Alpha breeds as its normal Pal)
        "breedIgnore": bool(m.get("IgnoreCombi")),
        "maleChance": m.get("MaleProbability", 50),
        "price": m.get("Price", 0),
        "drops": drops_by_pal.get(key) or drops_by_pal.get(base) or [],
        "partner": partner_skill(key, base, m),   # {name, desc, groups, gear} or None
        "skills": pal_learnset(key, base),        # active skills by level: [{id, lv}]
        "passives": pal_passives(m),              # fixed passive skills (ids)
    })
pals.sort(key=lambda p: (p["kind"] != "dex", p["no"] or "999", p["name"], p["id"]))

# ---------------- stations (crafting buildings) ----------------
master = rows(os.path.join(DT, "MapObject", "DT_MapObjectMasterDataTable_Common.json"))
build_rows = rows(os.path.join(DT, "MapObject", "Building", "DT_BuildObjectDataTable_Common.json"))
build_icons = rows(os.path.join(DT, "MapObject", "Building", "DT_BuildObjectIconDataTable_Common.json"))
converter_by_bp = {}
for f in glob.glob(os.path.join(SRC, "Pal", "Blueprint", "MapObject", "BuildObject", "BP_BuildObject_*.json")):
    with open(f, encoding="utf-8") as fh:
        for o in json.load(fh):
            p = o.get("Properties") or {}
            if "TargetTypesB" in p:
                converter_by_bp[os.path.basename(f)[:-5]] = {
                    "typesA": sorted({enum(t) for t in (p.get("TargetTypesA") or [])}),
                    "typesB": sorted({enum(t) for t in (p.get("TargetTypesB") or [])}),
                    "rankMax": p.get("TargetRankMax", 0),
                }
stations = []
for bid, b in build_rows.items():
    bp = (master.get(bid) or {}).get("BlueprintClassName")
    conv = converter_by_bp.get(bp)
    name = OBJ_NAME.get("MAPOBJECT_NAME_" + bid)
    if not conv or not name or "test" in bid.lower():
        continue
    stations.append({
        "id": bid, "name": name, **conv,
        "icon": copy_icon(((build_icons.get(bid) or {}).get("SoftIcon") or {}).get("AssetPathName"), "buildings"),
        "category": enum(b.get("TypeA")),
    })
stations.sort(key=lambda s: (s["rankMax"], s["name"], s["id"]))


def stations_for(item):
    """Every station whose converter accepts the item's types, with rank max >= item rank (earliest first)."""
    a, b, rank = enum(item.get("TypeA")), enum(item.get("TypeB")), item.get("Rank", 0)
    return [s["id"] for s in stations if (not s["typesA"] or a in s["typesA"]) and b in s["typesB"] and rank <= s["rankMax"]]


# ---------------- items + recipes ----------------
item_rows = rows(os.path.join(DT, "Item", "DT_ItemDataTable_Common.json"))
item_icons = rows(os.path.join(DT, "Item", "DT_ItemIconDataTable_Common.json"))
recipe_rows = rows(os.path.join(DT, "Item", "DT_ItemRecipeDataTable_Common.json"))
recipes = {}
for r in recipe_rows.values():
    pid = r.get("Product_Id")
    if not pid or pid == "None" or pid in recipes:
        continue
    inputs = {r[f"Material{i}_Id"]: r[f"Material{i}_Count"] for i in range(1, 6)
              if r.get(f"Material{i}_Id") not in (None, "None") and r.get(f"Material{i}_Count", 0) > 0}
    recipes[pid] = {"inputs": inputs, "amount": r.get("Product_Count", 1), "work": r.get("WorkAmount", 0)}

SKIP_TYPES = {"Blueprint", "MonsterEquipWeapon"}
items = []
for iid, it in item_rows.items():
    name = ITEM_NAME.get("ITEM_NAME_" + iid) or ITEM_NAME.get("ITEM_NAME_" + str(it.get("OverrideName")))
    if not name or enum(it.get("TypeA")) in SKIP_TYPES or not it.get("bLegalInGame", True):
        continue
    icon_key = it.get("IconName") or iid
    e = {
        "id": iid, "name": name,
        "desc": clean(ITEM_DESC.get("ITEM_DESC_" + iid) or ITEM_DESC.get("ITEM_DESC_" + str(it.get("OverrideDescription"))) or ""),
        "typeA": enum(it.get("TypeA")), "typeB": enum(it.get("TypeB")),
        "rank": it.get("Rank", 0), "rarity": it.get("Rarity", 0), "weight": it.get("Weight", 0),
        "price": it.get("Price", 0), "stack": it.get("MaxStackCount", 0), "sort": it.get("SortId", 0),
        "icon": copy_icon(((item_icons.get(icon_key) or item_icons.get(iid) or {}).get("Icon") or {}).get("AssetPathName"), "items"),
    }
    if iid in recipes:
        e["recipe"] = {**recipes[iid], "stations": stations_for(it), "handcraft": bool(it.get("bEnableHandcraft"))}
    items.append(e)
items.sort(key=lambda i: (i["typeA"], i["sort"], i["name"], i["id"]))

# ---------------- buildings ----------------
CAT_TEXT = text_table("DT_BuildObjectCategoryText")
BUILD_DESC = text_table("DT_BuildObjectDescText_Common")
tech_rows = rows(os.path.join(DT, "Technology", "DT_TechnologyRecipeUnlock_Common.json")) \
    or rows(os.path.join(DT, "Technology", "DT_TechnologyRecipeUnlock.json"))
LAB_TEXT = text_table("DT_LabResearchText")
lab_rows = rows(os.path.join(DT, "Lab", "DT_LabResearchDataTable.json"))


def tech_locks(t):
    """What else a tech needs besides level + points: a tower boss, a lab research, an earlier tech."""
    out = {}
    boss = enum(t.get("RequireDefeatTowerBoss"))
    if boss and boss != "None":
        out["boss"] = {"tower": UI_TEXT.get("BOSS_BATTLE_NAME_" + boss) or words_(boss),
                       # the name table spells two of them differently
                       "leader": PAL_NAME.get("PAL_NAME_" + {"DesertBoss": "DessertBoss", "ElectricBoss": "VolcanoBoss"}.get(boss, boss))}
        out["boss"] = {k: v for k, v in out["boss"].items() if v}
    res = t.get("RequireResearchId")
    if res and res != "None":
        out["research"] = LAB_TEXT.get(((lab_rows.get(res) or {}).get("TextId")) or "") or LAB_TEXT.get("NAME_" + res.upper()) or res
    req = t.get("RequireTechnology")
    if req and req != "None" and (tech_rows.get(req) or {}).get("UnlockBuildObjects"):
        out["after"] = tech_rows[req]["UnlockBuildObjects"][0]
    return out


def words_(s):
    return re.sub(r"([a-z])([A-Z])", r"\1 \2", s)


tech_of = {}
for tid, t in sorted(tech_rows.items()):
    for b in t.get("UnlockBuildObjects") or []:
        # lower case: the tech table says "Workbench", the building is "WorkBench"
        tech_of.setdefault(b.lower(), {"lv": t.get("LevelCap", 0), "points": t.get("Cost", 0), "ancient": bool(t.get("IsBossTechnology")),
                                       **tech_locks(t)})
station_ids = {s["id"] for s in stations}
# Storage slots: each storage blueprint (BuildObject/ and BuildObject/Furniture/) has an item-chest component;
# its SlotNum is set there, or left out = the game's built-in default of 10 (Wooden Chest; checked on paldb.cc).
DEFAULT_CHEST_SLOTS = 10
SLOTS_NOT_IN_DATA = {  # (slots, source: a page, or "in-game" when checked in the game)
    "GuildChest": (54, "https://palworld.wiki.gg/wiki/Guild_Chest"),
    "PalFoodBox": (6, "in-game"),   # Feed Box: its blueprint uses a code default (not 10); checked in game 2026-12-05
}
# (The Item Retrieval Machine has no slots of its own: it fetches from every storage in the base.)
slots_by_bp = {}
for f in sorted(glob.glob(os.path.join(SRC, "Pal", "Blueprint", "MapObject", "BuildObject", "**", "BP_BuildObject_*.json"), recursive=True)):
    with open(f, encoding="utf-8") as fh:
        for o in json.load(fh):
            p, t = o.get("Properties") or {}, str(o.get("Type", ""))
            if "SlotNum" in p:
                slots_by_bp[os.path.basename(f)[:-5]] = p["SlotNum"]
            elif t == "PalMapObjectItemChestParameterComponent":
                slots_by_bp.setdefault(os.path.basename(f)[:-5], DEFAULT_CHEST_SLOTS)
# The game's building descriptions say which Pal work runs them ("Requires a Fire Pal to light a flame.").
PAL_WORK_PHRASES = [  # (regex on a description sentence that mentions Pals, work keys)
    (r"work with their hands|Handiwork", ["handiwork"]), (r"Fire Pal|Kindling", ["kindling"]),
    (r"plant seeds, water, and harvest", ["planting", "watering", "gathering"]),
    (r"Planting", ["planting"]), (r"Watering", ["watering"]), (r"Harvesting", ["gathering"]),
    (r"(?i)\bmining\b", ["mining"]), (r"(?i)\blogging\b|Lumbering", ["lumbering"]),
    (r"Ice Pal|Cooling", ["cooling"]), (r"Generating Electricity", ["electricity"]),
    (r"make medicine|Medicine Production|pharmacy", ["medicine"]),
]
# Fallback for stations whose description doesn't say: PalSphere's station list (credited on the site as the source)
PALSPHERE = os.path.join(os.path.dirname(ROOT), "palsphere-data", "data", "recipes.json")
station_work = {}
if os.path.isfile(PALSPHERE):
    with open(PALSPHERE, encoding="utf-8") as fh:
        for r in json.load(fh).get("recipes") or []:
            for s in r.get("stations") or []:
                if s.get("workType"):
                    station_work[s["displayName"].replace("-", " ").lower()] = s["workType"]


def pal_work_from_desc(desc):
    keys = set()
    for line in desc.split("\n"):
        if re.search(r"\bPals?\b", line) and not re.search(r"no ammunition or Pal assignment", line):
            for rx, ks in PAL_WORK_PHRASES:
                if re.search(rx, line):
                    keys.update(ks)
    return [k for _, k, _ in WORK if k in keys]  # in the game's work order

buildings = []
for bid, b in build_rows.items():
    name = OBJ_NAME.get("MAPOBJECT_NAME_" + bid)
    if not name or "test" in bid.lower() or bid.lower().endswith("_old"):
        continue
    a, ui = enum(b.get("TypeA")), enum(b.get("TypeUIDisplay"))
    desc_key = b.get("OverrideDescMsgID") if b.get("OverrideDescMsgID") not in (None, "None") else "BUILDOBJECT_DESC_" + bid
    electric = enum(b.get("RequiredEnergyType")) == "Electric"
    e = {
        "id": bid, "name": name, "desc": clean(BUILD_DESC.get(desc_key) or ""),
        "cat": a, "catName": CAT_TEXT.get("CATEGORY_TYPE_A_" + a) or a,
        "type": ui, "typeName": (lambda t: t if t and t != "-" else ui)(CAT_TEXT.get("CATEGORY_TYPE_UI_" + ui)),
        "sort": b.get("SortId", 0),
        "cost": {b[f"Material{i}_Id"]: b[f"Material{i}_Count"] for i in range(1, 6)
                 if b.get(f"Material{i}_Id") not in (None, "None") and b.get(f"Material{i}_Count", 0) > 0},
        "work": b.get("RequiredBuildWorkAmount", 0),
        "power": b.get("ConsumeEnergySpeed", 0) if electric else 0,
        "electric": electric,
        "tech": tech_of.get(bid.lower()),
        "icon": copy_icon(((build_icons.get(bid) or {}).get("SoftIcon") or {}).get("AssetPathName"), "buildings"),
    }
    if b.get("BlueprintItemID") not in (None, "None"):
        e["blueprint"] = b["BlueprintItemID"]
    if b.get("bIsInstallOnlyOnBase"):
        e["baseOnly"] = True
    if b.get("bIsInstallOnlyInDoor"):
        e["indoorOnly"] = True
    slots = slots_by_bp.get((master.get(bid) or {}).get("BlueprintClassName"))
    if slots:
        e["slots"] = slots
    elif bid in SLOTS_NOT_IN_DATA:   # set in game code, not data: value + source from a community wiki
        e["slots"], e["slotsFrom"] = SLOTS_NOT_IN_DATA[bid]
    if b.get("InstallMaxNumInBaseCamp", 0) > 0:
        e["maxPerBase"] = b["InstallMaxNumInBaseCamp"]
    work_needed = pal_work_from_desc(e["desc"])
    if bid in station_ids:
        e["station"] = True
        if not work_needed:
            label = station_work.get(name.replace("-", " ").lower())
            work_needed = [k for _, k, n in WORK if n == label]
            if work_needed:
                e["palWorkFrom"] = "PalSphere"
    if work_needed:
        e["palWork"] = work_needed
    buildings.append(e)
buildings.sort(key=lambda x: (x["cat"], x["sort"], x["name"], x["id"]))

# ---------------- breeding: special parent pairs (override the breeding-rank rule) ----------------
# DT_PalCombiUnique: parents are species ("tribes"), optionally with a gender; the child is a Pal id.
# It also holds "X + X = X" rows: the only way to breed Pals flagged IgnoreCombi (e.g. Jetragon).
GENDER = {"Male": "m", "Female": "f"}
breed_unique = []
for _, u in sorted(rows(os.path.join(DT, "Character", "DT_PalCombiUnique.json")).items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else 0):
    pair = {"a": enum(u.get("ParentTribeA")), "b": enum(u.get("ParentTribeB")), "child": u.get("ChildCharacterID")}
    for side in ("A", "B"):
        g = GENDER.get(enum(u.get(f"ParentGender{side}")))
        if g:
            pair["g" + side.lower()] = g
    breed_unique.append(pair)

# ---------------- write ----------------
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "data.js"), "w", encoding="utf-8", newline="\n") as f:
    f.write("window.PAL_DATA = ")
    json.dump({"pals": pals, "items": items, "stations": stations, "buildings": buildings,
               "work": [{"key": k, "name": n} for _, k, n in WORK],
               "skillGroups": [{"key": k, "name": n} for k, n, _ in SKILL_GROUPS],
               "activeSkills": active_skills, "passiveSkills": passive_skills,
               "breedUnique": breed_unique}, f, indent=1, sort_keys=True, ensure_ascii=False)
    f.write(";\n")
icons = sum(len(files) for _, _, files in os.walk(os.path.join(OUT, "icons")))
print(f"pals {len(pals)} ({sum(p['kind'] == 'dex' for p in pals)} Paldeck) | items {len(items)} "
      f"({sum('recipe' in i for i in items)} craftable) | stations {len(stations)} | buildings {len(buildings)} "
      f"({sum(bool(b['tech']) for b in buildings)} in tech tree, {sum('palWork' in b for b in buildings)} with Pal work) | icons {icons} -> {OUT}")
