#!/usr/bin/env python3
"""Build rare-item source reference for Melvor2Helper.

Sections:
- tree seeds
- flower seeds
- special maps
- non-combat skill equipment sources
- combat drops with rare items / combat-only combat equipment the save has not acquired yet
- all items with FlatLight and their sources
"""
import math
import re
from collections import defaultdict

from astrology_data import _short as short, _clean, _fmt_value
from mastery_data import parse_stat_dict


STANCE_STYLE = {
    "Stab": "Melee", "Slash": "Melee", "Crush": "Melee", "Block": "Melee",
    "Accurate": "Ranged", "Powerful": "Ranged", "LongRange": "Ranged",
    "Defensive": "Magic", "Offensive": "Magic",
}


def enemy_combat_level(enemy):
    """Melvor Idle 2 怪物战斗等级：按当前姿态的熟练公式计算。"""
    levels = {}
    for row in enemy.get("Levels") or []:
        levels[short(row.get("Key"))] = float(row.get("Value") or 1)
    stances = enemy.get("Stances") or []
    stance = short(stances[0].get("Stance")) if stances else ""
    style = STANCE_STYLE.get(stance, "Melee")
    atk = levels.get("Attack", 1)
    strength = levels.get("Strength", 1)
    defence = levels.get("Defence", 1)
    ranged = levels.get("Ranged", 1)
    magic = levels.get("Magic", 1)
    if style == "Ranged":
        value = 0.4875 * ranged + 0.25 * defence
    elif style == "Magic":
        value = 0.4875 * magic + 0.25 * defence
    else:
        value = 0.325 * atk + 0.325 * strength + 0.25 * defence
    return int(math.floor(value)), style


def light_entries(item):
    """返回物品所有 FlatLight 加成：(ability, capability, entry)。"""
    out = []
    for cap_name, cap in (item.get("Capabilities") or {}).items():
        if not isinstance(cap, dict):
            continue
        for entry in (cap.get("Bonuses") or {}).get("Component") or []:
            if not isinstance(entry, dict):
                continue
            if (entry.get("Stat") or {}).get("Name") == "FlatLight":
                out.append((short(cap_name), cap, entry))
    return out


def _name(objs_by_id, iid, items=None):
    if items and iid in items:
        dn = items[iid].get("DisplayName")
        if isinstance(dn, dict):
            return dn.get("Singular") or dn.get("Plural") or short(iid)
        if isinstance(dn, str) and dn:
            return dn
    o = objs_by_id.get(iid) or {}
    dn = o.get("DisplayName")
    if isinstance(dn, dict):
        return dn.get("Singular") or dn.get("Plural") or short(iid)
    return dn if isinstance(dn, str) and dn else short(iid)


def _level(obj):
    lv = None
    for q in obj.get("Requirements") or []:
        if short(q.get("Type")) == "Level":
            v = (q.get("Data") or {}).get("Level")
            if v is not None:
                lv = max(lv or 0, int(v))
    return lv


def _req_entity(obj):
    for q in obj.get("Requirements") or []:
        if short(q.get("Type")) == "Level":
            ent = short((((q.get("Data") or {}).get("Component") or {}).get("Entity")))
            if ent:
                return ent
    return None


def _pretty(x):
    s = short(x)
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", s)


def _pct(x):
    if x is None:
        return "?"
    x = float(x) * 100.0
    if x >= 1:
        return "%.2f%%" % x
    return "%.3f%%" % x


def build_rare_items_data(b, objs, items, bank, raw=None, non_combat_skills=None):
    by_id = {}
    for arr in objs.values():
        if not isinstance(arr, list):
            continue
        for o in arr:
            if isinstance(o, dict) and o.get("Id"):
                by_id[short(o["Id"])] = o

    # Bonus text renderer (same templates as Astrology catalog)
    name_by_id = {}
    for oid, o in by_id.items():
        dn = o.get("DisplayName")
        if isinstance(dn, dict):
            dn = dn.get("Singular") or dn.get("Plural")
        if isinstance(dn, str) and dn:
            name_by_id.setdefault(oid, dn)
    templates = {}
    for d in (raw or {}).get("ComponentModifierDescriptions", []):
        key = d.get("Key") or {}
        st = key.get("Stat") or {}
        k = (short(st.get("StatsType")), st.get("Name"))
        templates.setdefault(k, []).append(d)

    def ctx_display(ctx, path):
        cur = ctx
        for p in path.split("."):
            if p == "DisplayName":
                if isinstance(cur, str):
                    return name_by_id.get(short(cur), short(cur))
                if isinstance(cur, dict):
                    dn = cur.get("DisplayName")
                    if isinstance(dn, dict):
                        return dn.get("Singular") or dn.get("Plural") or "?"
                    return dn or "?"
                return "?"
            if not isinstance(cur, dict) or p not in cur:
                return "?"
            cur = cur.get(p)
        return str(cur)

    def render_template(tpl, val, ctx):
        s = tpl
        s = re.sub(r"\{Value:cond:[^}]+\}", lambda m: _fmt_value(val, "cond:"), s)
        s = re.sub(r"\{Value:([^}]+)\}", lambda m: _fmt_value(val, m.group(1)), s)
        s = re.sub(r"\{LocalContext\.([^}]+)\}",
                   lambda m: str(ctx_display(ctx, m.group(1))), s)
        return re.sub(r"\s+", " ", s).strip()

    def bonus_text(entry):
        st = entry.get("Stat") or {}
        sname = st.get("Name") or "?"
        stype = short(st.get("StatsType"))
        val = entry.get("Value", 0)
        ctx = entry.get("LocalContext") or {}
        cands = []
        for d in templates.get((stype, sname), []):
            key = d.get("Key") or {}
            comb = key.get("LocalContextObjectCombination") or []
            if all(k in ctx and ctx[k] is not None for k in comb):
                cands.append(d)
        if cands:
            cands.sort(key=lambda d: -len((d.get("Key") or {}).get("LocalContextObjectCombination") or []))
            try:
                txt = render_template(cands[0].get("TemplateString") or "", val, ctx)
                if txt:
                    return txt
            except Exception:
                pass
        ent = short(((ctx.get("Component") or {}).get("Entity")))
        suffix = (" (" + ent + ")") if ent else ""
        return "%s %s%s" % (sname, _fmt_value(val, "+0.##"), suffix)

    non_combat = [s for s in (non_combat_skills or []) if s]
    non_combat_set = set(non_combat)
    skill_bonuses = defaultdict(lambda: defaultdict(list))
    skill_consumable = defaultdict(dict)
    skill_slots = defaultdict(dict)
    equip_targets = set()

    def cap_slot(cap):
        fits = cap.get("FitsInSlot")
        if fits:
            return _pretty(fits)
        slots = cap.get("OccupiesSlots")
        if isinstance(slots, list) and slots:
            return " / ".join(_pretty(s) for s in slots)
        typ = cap.get("Type")
        return _pretty(typ) if typ else "Other"

    # Equipment / Toolbelt items whose bonuses target a non-combat skill
    for iid, it in items.items():
        per_skill = defaultdict(list)
        per_skill_consumable = {}
        per_skill_slot = {}
        for cap in (it.get("Capabilities") or {}).values():
            if not isinstance(cap, dict):
                continue
            bonuses = cap.get("Bonuses")
            if not isinstance(bonuses, dict):
                continue
            consumable = bool(cap.get("ConsumesOn"))
            slot = cap_slot(cap)
            for entry in bonuses.get("Component") or []:
                if not isinstance(entry, dict):
                    continue
                ctx = entry.get("LocalContext") or {}
                ent = short(((ctx.get("Component") or {}).get("Entity")))
                if ent not in non_combat_set:
                    continue
                txt = bonus_text(entry)
                if txt and txt not in per_skill[ent]:
                    per_skill[ent].append(txt)
                if consumable:
                    per_skill_consumable[ent] = True
                per_skill_slot[ent] = slot
        for sk, txts in per_skill.items():
            skill_bonuses[sk][iid] = txts
            skill_consumable[sk][iid] = bool(per_skill_consumable.get(sk))
            skill_slots[sk][iid] = per_skill_slot.get(sk, "Other")
            equip_targets.add(iid)

    target = set()
    tree_ids = sorted(i for i in items if i.endswith("TreeSeed"))
    flower_ids = set()
    for r in objs.get("FarmingRecipe", []):
        if short(r.get("Category")) != "Flowers":
            continue
        for c in (r.get("Ingredients") or {}).get("Items") or []:
            iid = short(c.get("Item"))
            if iid in items and iid.endswith("Seed"):
                flower_ids.add(iid)
    flower_ids = sorted(flower_ids)
    map_ids = ["MapToAshenLands", "MapToDenseCave"]
    target.update(tree_ids)
    target.update(flower_ids)
    target.update(map_ids)
    target.update(equip_targets)
    light_targets = {iid for iid, it in items.items() if light_entries(it)}
    equip_candidates = {
        iid for iid, it in items.items()
        if ("MelvorBase:Equipment" in (it.get("Capabilities") or {})
            or "MelvorBase:Weapon" in (it.get("Capabilities") or {}))
        and "Combat" in {
            short(t.get("BankTag")) for t in it.get("BankTags") or []
        }
    }
    scan_target = target | light_targets | equip_candidates

    found = parse_stat_dict(b, "BankItemFound")
    item_category = {}
    for iid in tree_ids:
        item_category[iid] = "树种"
    for iid in flower_ids:
        item_category[iid] = "花种"
    for iid in map_ids:
        item_category[iid] = "特殊地图"
    for iid in equip_targets:
        item_category.setdefault(iid, "技能装备")

    sources = defaultdict(list)

    def add(iid, typ, source, level, detail):
        if iid not in scan_target:
            return
        ent = {"type": typ, "source": source, "level": level, "detail": detail}
        if ent not in sources[iid]:
            sources[iid].append(ent)

    # Woodcutting tree random drops
    for r in objs.get("WoodcuttingRecipe", []):
        lv = _level(r) or r.get("Level")
        name = r.get("DisplayName") or r.get("Id")
        for field, label in (("RandomProductsPerCut", "每砍伐"),
                             ("RandomProductsPerHit", "每次命中")):
            for p in r.get(field) or []:
                iid = short(p.get("Item"))
                if iid in scan_target:
                    add(iid, "Woodcutting", name, lv,
                        "%s约 %s（产量 %s）" % (label, _pct(p.get("Chance")), p.get("Quantity", 1)))

    # Hunting animal drops
    for r in objs.get("HuntingAnimal", []):
        lv = _level(r)
        name = _name(by_id, short(r.get("Id")), items)
        for p in r.get("Products") or []:
            iid = short(p.get("Item"))
            if iid in scan_target:
                add(iid, "Hunting", name, lv,
                    "每次捕获约 %s（产量 %s）" % (_pct(p.get("Chance")), p.get("Quantity", 1)))

    # Thieving drop tables
    for r in objs.get("ThievingRecipe", []):
        lv = _level(r)
        name = _name(by_id, short(r.get("Id")), items)
        for field, chance_key, label in (("CommonDropTable", "BaseCommonLootChance", "普通掉落"),
                                         ("RareDropTable", "BaseRareLootChance", "稀有掉落")):
            tbl = r.get(field) or []
            total = sum(float(x.get("Weight", 0) or 0) for x in tbl)
            base = float(r.get(chance_key) or 0)
            for p in tbl:
                iid = short(p.get("Item"))
                if iid not in scan_target or total <= 0:
                    continue
                ch = base * float(p.get("Weight", 0) or 0) / total
                add(iid, "Thieving", name, lv,
                    "%s约 %s（每次偷窃）" % (label, _pct(ch)))

    # Enemy drops
    for r in objs.get("Enemy", []):
        name = _name(by_id, short(r.get("Id")), items)
        dr = r.get("Drops") or {}
        for p in dr.get("FixedItems") or []:
            iid = short(p.get("Item"))
            if iid in scan_target:
                add(iid, "Combat", name, None, "固定掉落")
        for tbl in dr.get("ItemTables") or []:
            tchance = float(tbl.get("Chance", 1) or 0)
            table = tbl.get("Table") or []
            total = sum(float(x.get("Weight", 0) or 0) for x in table)
            for p in table:
                iid = short(p.get("Item"))
                if iid not in scan_target or total <= 0:
                    continue
                ch = tchance * float(p.get("Weight", 0) or 0) / total
                add(iid, "Combat", name, None, "每次击杀约 %s" % _pct(ch))

    # Crafting / Artisan recipes
    for r in objs.get("ArtisanRecipe", []):
        lv = _level(r)
        ent = _req_entity(r)
        name = r.get("DisplayName") or r.get("Id")
        for p in r.get("Products") or []:
            iid = short(p.get("Item"))
            if iid in scan_target:
                qty = p.get("Quantity", 1)
                detail = "制作配方%s（产出 %s）" % ((" · " + ent) if ent else "", qty)
                add(iid, "Recipe", name, lv, detail)

    # Firemaking recipes (lit lanterns, etc.)
    for r in objs.get("FiremakingRecipe", []):
        lv = _level(r)
        name = r.get("DisplayName") or r.get("Id")
        ing = [(_name(by_id, short(c.get("Item")), items), c.get("Quantity", 1))
               for c in (r.get("Ingredients") or {}).get("Items") or []]
        for p in r.get("Products") or []:
            iid = short(p.get("Item"))
            if iid not in scan_target:
                continue
            qty = p.get("Quantity", 1)
            detail = "点燃配方"
            if ing:
                detail += "（%s → 产出 %s）" % (
                    " + ".join("%s×%s" % (n, q) for n, q in ing), qty)
            add(iid, "Firemaking", name, lv, detail)

    # Fishing special products
    for r in objs.get("FishingRecipe", []):
        lv = _level(r)
        name = r.get("DisplayName") or r.get("Id")
        for p in r.get("SpecialProducts") or []:
            iid = short(p.get("Item"))
            if iid not in scan_target:
                continue
            add(iid, "Fishing", name, lv,
                "特殊产出约 %s（每次钓鱼，产量 %s）" % (
                    _pct(p.get("Chance", 0)), p.get("Quantity", 1)))

    # Item upgrades
    for r in objs.get("ItemUpgrade", []):
        up = short(r.get("UpgradedItem"))
        if up not in scan_target:
            continue
        lv = _level(r)
        roots = [_name(by_id, short(x), items) for x in r.get("RootItems") or []]
        costs = []
        for c in (r.get("Costs") or {}).get("Items") or []:
            costs.append("%s×%s" % (_name(by_id, short(c.get("Item")), items),
                                     c.get("Quantity", 1)))
        for c in (r.get("Costs") or {}).get("Currencies") or []:
            cur = short(c.get("Currency"))
            label = "GP" if cur == "GoldPieces" else (
                "Slayer Coins" if cur == "SlayerCoins" else cur)
            costs.append("%s×%s" % (label, c.get("Quantity", 1)))
        detail = "升级配方"
        if costs:
            detail += "（%s）" % " + ".join(costs)
        add(up, "Upgrade", " / ".join(roots) or r.get("Id"), lv, detail)

    # Sacrificial Anvil collectable reward pool
    for r in objs.get("SacrificialAnvilRewardMode", []):
        name = r.get("DisplayName") or r.get("Id")
        for p in r.get("Collectables") or []:
            iid = short(p.get("Item"))
            if iid not in scan_target:
                continue
            add(iid, "Anvil", name, None,
                "收集品奖励池（权重 %s）" % p.get("Weight", 1))

    # Openable item drop tables (e.g. Bird Nest)
    for iid, it in items.items():
        cap = (it.get("Capabilities") or {}).get("MelvorBase:Openable")
        if not isinstance(cap, dict):
            continue
        table = cap.get("DropTable") or []
        total = sum(float(x.get("Weight", 0) or 0) for x in table)
        for p in table:
            rid = short(p.get("Item"))
            if rid not in scan_target or total <= 0:
                continue
            add(rid, "Openable", _name(by_id, iid, items), None,
                "开启每个约 %s（数量 %s–%s）" % (
                    _pct(float(p.get("Weight", 0) or 0) / total),
                    p.get("MinQuantity", 1), p.get("MaxQuantity", 1)))

    # Shop provides
    for r in objs.get("ShopPurchase", []):
        for p in ((r.get("Provides") or {}).get("Items") or []):
            iid = short(p.get("Item"))
            if iid in scan_target:
                add(iid, "Shop", r.get("DisplayName") or r.get("Id"), None,
                    "商店可购买（每次 %s）" % p.get("Quantity", 1))

    # Quest rewards
    for r in objs.get("Quest", []):
        for p in (r.get("Rewards") or {}).get("Items") or []:
            iid = short(p.get("Item"))
            if iid in scan_target:
                add(iid, "Quest", r.get("DisplayName") or r.get("Id"), None,
                    "任务奖励 ×%s（一次性）" % p.get("Quantity", 1))

    # Dungeon rewards
    for r in objs.get("Dungeon", []):
        rw = r.get("Rewards") or {}
        for p in rw.get("FixedItems") or []:
            iid = short(p.get("Item"))
            if iid in scan_target:
                add(iid, "Dungeon", r.get("DisplayName") or r.get("Id"), None, "副本固定奖励")
        for tbl in rw.get("ItemTables") or []:
            tchance = float(tbl.get("Chance", 1) or 0)
            table = tbl.get("Table") or []
            total = sum(float(x.get("Weight", 0) or 0) for x in table)
            for p in table:
                iid = short(p.get("Item"))
                if iid not in scan_target or total <= 0:
                    continue
                ch = tchance * float(p.get("Weight", 0) or 0) / total
                add(iid, "Dungeon", r.get("DisplayName") or r.get("Id"), None,
                    "副本奖励约 %s" % _pct(ch))

    # Combat-only combat equipment: combat-tagged gear whose only acquisition
    # path is combat (enemy drops and/or dungeon rewards).
    combat_source_types = {"Combat", "Dungeon"}
    combat_only_targets = set()
    for iid in equip_candidates:
        types = {s["type"] for s in sources.get(iid, [])}
        if types and types <= combat_source_types:
            combat_only_targets.add(iid)
            item_category.setdefault(iid, "战斗装备")
    combat_targets = target | combat_only_targets
    unacquired = {
        iid for iid in combat_targets if found.get(iid, 0) <= 0
    }

    # Map usage from AgilityCourse requirements
    usage = defaultdict(list)
    for c in objs.get("AgilityCourse", []):
        lv = _level(c)
        for q in c.get("Requirements") or []:
            if short(q.get("Type")) == "ItemStatistic":
                iid = short((q.get("Data") or {}).get("Item"))
                if iid in target:
                    usage[iid].append({
                        "course": c.get("DisplayName") or c.get("Id"),
                        "level": lv,
                    })

    def item_entry(iid):
        return {
            "id": iid,
            "name": _name(by_id, iid, items),
            "qty": int(bank.get(iid, 0)),
            "found": bool(found.get(iid, 0) > 0),
            "found_qty": int(found.get(iid, 0) or 0),
            "sources": sorted(sources.get(iid, []),
                              key=lambda s: (s["type"], s["level"] or 0, s["source"])),
            "usage": usage.get(iid, []),
        }

    skill_equipment = []
    for sk in non_combat:
        bonus_map = skill_bonuses.get(sk) or {}
        if not bonus_map:
            continue
        ids = sorted(bonus_map, key=lambda x: _name(by_id, x, items).lower())
        skill_equipment.append({
            "skill": sk,
            "items": [
                {
                    **item_entry(iid),
                    "bonuses": bonus_map[iid],
                    "consumable": bool((skill_consumable.get(sk) or {}).get(iid)),
                    "slot": (skill_slots.get(sk) or {}).get(iid, "Other"),
                }
                for iid in ids
            ],
        })

    # Combat drops: monsters with at least one rare item not yet acquired.
    encounters = defaultdict(list)

    def add_encounter(eid, name, kind):
        eid = short(eid)
        if not eid:
            return
        label = {"name": name, "kind": kind}
        if label not in encounters[eid]:
            encounters[eid].append(label)

    for a in objs.get("CombatArea", []):
        name = a.get("DisplayName") or short(a.get("Id"))
        for ref in a.get("Enemies") or []:
            add_encounter(ref.get("Enemy") if isinstance(ref, dict) else ref,
                          name, "区域")
    for d in objs.get("Dungeon", []):
        name = d.get("DisplayName") or short(d.get("Id"))
        for stage in d.get("Enemies") or []:
            refs = stage.get("Enemies") if isinstance(stage, dict) else stage
            for ref in refs or []:
                add_encounter(ref.get("Enemy") if isinstance(ref, dict) else ref,
                              name, "副本")

    def qty_text(lo, hi):
        lo = int(lo or 1)
        hi = int(hi or lo)
        return "×%s" % lo if lo == hi else "×%s–%s" % (lo, hi)

    def add_drop(out, p, fixed=False, chance=None):
        iid = short(p.get("Item"))
        if iid not in unacquired:
            return
        lo = p.get("MinQuantity", p.get("Quantity", 1)) or 1
        hi = p.get("MaxQuantity", lo) or lo
        ch = 1.0 if fixed else float(chance or 0.0)
        out.append({
            "id": iid,
            "name": _name(by_id, iid, items),
            "category": item_category.get(iid, "稀有物品"),
            "chance": ch,
            "chance_text": "固定掉落" if fixed else "约 %s" % _pct(ch),
            "qty_text": qty_text(lo, hi),
        })

    combat_drops = []
    for e in objs.get("Enemy", []):
        eid = short(e.get("Id"))
        dr = e.get("Drops") or {}
        drops = []
        for p in dr.get("FixedItems") or []:
            add_drop(drops, p, fixed=True)
        for tbl in dr.get("ItemTables") or []:
            table = tbl.get("Table") or []
            total = sum(float(x.get("Weight", 0) or 0) for x in table)
            if total <= 0:
                continue
            tchance = float(tbl.get("Chance", 1) or 0)
            for p in table:
                add_drop(drops, p, chance=tchance * float(p.get("Weight", 0) or 0) / total)
        if not drops:
            continue
        level, style = enemy_combat_level(e)
        combat_drops.append({
            "id": eid,
            "name": _name(by_id, eid, items),
            "combat_level": level,
            "style": style,
            "locations": encounters.get(eid, []),
            "drops": drops,
        })
    combat_drops.sort(key=lambda r: (r["combat_level"], r["name"].lower(), r["id"]))

    light_items = []
    for iid in light_targets:
        it = items.get(iid) or {}
        lights = []
        for cap_name, cap, entry in light_entries(it):
            lights.append({
                "capability": cap_name,
                "slot": cap_slot(cap),
                "value": float(entry.get("Value", 0) or 0),
                "consumable": bool(cap.get("ConsumesOn")),
            })
        row = item_entry(iid)
        row.update({
            "light": sum(x["value"] for x in lights),
            "lights": lights,
            "slot": " / ".join(dict.fromkeys(x["slot"] for x in lights)),
            "consumable": any(x["consumable"] for x in lights),
        })
        light_items.append(row)
    light_items.sort(key=lambda r: (-r["light"], r["name"].lower(), r["id"]))

    return {
        "tree_seeds": [item_entry(i) for i in tree_ids],
        "flower_seeds": [item_entry(i) for i in flower_ids],
        "maps": [item_entry(i) for i in map_ids],
        "skill_equipment": skill_equipment,
        "combat_drops": combat_drops,
        "light_items": light_items,
    }
