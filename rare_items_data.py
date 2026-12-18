#!/usr/bin/env python3
"""Build rare-item source reference for Melvor2Helper.

Sections:
- tree seeds
- flower seeds
- special maps
- non-combat skill equipment sources
"""
import re
from collections import defaultdict

from astrology_data import _short as short, _clean, _fmt_value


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

    sources = defaultdict(list)

    def add(iid, typ, source, level, detail):
        if iid not in target:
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
                if iid in target:
                    add(iid, "Woodcutting", name, lv,
                        "%s约 %s（产量 %s）" % (label, _pct(p.get("Chance")), p.get("Quantity", 1)))

    # Hunting animal drops
    for r in objs.get("HuntingAnimal", []):
        lv = _level(r)
        name = _name(by_id, short(r.get("Id")), items)
        for p in r.get("Products") or []:
            iid = short(p.get("Item"))
            if iid in target:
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
                if iid not in target or total <= 0:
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
            if iid in target:
                add(iid, "Combat", name, None, "固定掉落")
        for tbl in dr.get("ItemTables") or []:
            tchance = float(tbl.get("Chance", 1) or 0)
            table = tbl.get("Table") or []
            total = sum(float(x.get("Weight", 0) or 0) for x in table)
            for p in table:
                iid = short(p.get("Item"))
                if iid not in target or total <= 0:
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
            if iid in target:
                qty = p.get("Quantity", 1)
                detail = "制作配方%s（产出 %s）" % ((" · " + ent) if ent else "", qty)
                add(iid, "Recipe", name, lv, detail)

    # Openable item drop tables (e.g. Bird Nest)
    for iid, it in items.items():
        cap = (it.get("Capabilities") or {}).get("MelvorBase:Openable")
        if not isinstance(cap, dict):
            continue
        table = cap.get("DropTable") or []
        total = sum(float(x.get("Weight", 0) or 0) for x in table)
        for p in table:
            rid = short(p.get("Item"))
            if rid not in target or total <= 0:
                continue
            add(rid, "Openable", _name(by_id, iid, items), None,
                "开启每个约 %s（数量 %s–%s）" % (
                    _pct(float(p.get("Weight", 0) or 0) / total),
                    p.get("MinQuantity", 1), p.get("MaxQuantity", 1)))

    # Shop provides
    for r in objs.get("ShopPurchase", []):
        for p in ((r.get("Provides") or {}).get("Items") or []):
            iid = short(p.get("Item"))
            if iid in target:
                add(iid, "Shop", r.get("DisplayName") or r.get("Id"), None,
                    "商店可购买（每次 %s）" % p.get("Quantity", 1))

    # Quest rewards
    for r in objs.get("Quest", []):
        for p in (r.get("Rewards") or {}).get("Items") or []:
            iid = short(p.get("Item"))
            if iid in target:
                add(iid, "Quest", r.get("DisplayName") or r.get("Id"), None,
                    "任务奖励 ×%s（一次性）" % p.get("Quantity", 1))

    # Dungeon rewards
    for r in objs.get("Dungeon", []):
        rw = r.get("Rewards") or {}
        for p in rw.get("FixedItems") or []:
            iid = short(p.get("Item"))
            if iid in target:
                add(iid, "Dungeon", r.get("DisplayName") or r.get("Id"), None, "副本固定奖励")
        for tbl in rw.get("ItemTables") or []:
            tchance = float(tbl.get("Chance", 1) or 0)
            table = tbl.get("Table") or []
            total = sum(float(x.get("Weight", 0) or 0) for x in table)
            for p in table:
                iid = short(p.get("Item"))
                if iid not in target or total <= 0:
                    continue
                ch = tchance * float(p.get("Weight", 0) or 0) / total
                add(iid, "Dungeon", r.get("DisplayName") or r.get("Id"), None,
                    "副本奖励约 %s" % _pct(ch))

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

    return {
        "tree_seeds": [item_entry(i) for i in tree_ids],
        "flower_seeds": [item_entry(i) for i in flower_ids],
        "maps": [item_entry(i) for i in map_ids],
        "skill_equipment": skill_equipment,
    }
