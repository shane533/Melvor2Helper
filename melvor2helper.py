#!/usr/bin/env python3
"""生成 Melvor2Helper 交互式单文件 HTML（技能/背包、任务、规划、专精规划与 Shop 升级）。

用法：
  python3 -I melvor2helper.py
  python3 -I melvor2helper.py --bin save_decoded.bin --out melvor2helper.html

只统计一次性永久升级；排除可重复购买的 resource/item 与装备/外观/任务奖励类商店。
"""
import argparse
import collections
import json
import math
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "MelvorBase.json")
VERSION = open(os.path.join(HERE, "VERSION"), encoding="utf-8").read().strip()

if HERE not in sys.path:
    sys.path.insert(0, HERE)
import decode_save


FUNC_CATS = {
    "BankCapacity",
    "AstrologyGeneralUpgrades", "BeastcraftingGeneralUpgrades", "CraftingGeneralUpgrades",
    "FletchingGeneralUpgrades", "RunecraftingGeneralUpgrades", "RanchingGeneralUpgrades",
    "CookingTools", "FarmingGrainMill", "FarmingTools", "FiremakingGeneralUpgrades",
    "FiremakingTools", "FishingTools", "GeneralCombatUpgrades", "HerbloreResearch",
    "HerbloreTools", "HuntingTools", "MiningTools", "SlayerAreaRemoval",
    "SlayerGeneralUpgrades", "SlayerPermits", "SmithingTools", "ThievingDistractions",
    "ThievingGeneralUpgrades", "WoodcuttingTools",
}

GROUP_ORDER = [
    ("银行", {"BankCapacity"}),
    ("工具", {"WoodcuttingTools", "MiningTools", "FishingTools", "SmithingTools",
             "CookingTools", "FiremakingTools", "FarmingTools", "HuntingTools", "HerbloreTools"}),
    ("站点/通用", {"AstrologyGeneralUpgrades", "BeastcraftingGeneralUpgrades",
                  "CraftingGeneralUpgrades", "FletchingGeneralUpgrades",
                  "RunecraftingGeneralUpgrades", "RanchingGeneralUpgrades"}),
    ("农场", {"FarmingGrainMill"}),
    ("Slayer", {"SlayerAreaRemoval", "SlayerPermits", "SlayerGeneralUpgrades"}),
    ("偷窃", {"ThievingDistractions", "ThievingGeneralUpgrades"}),
    ("其他", {"GeneralCombatUpgrades", "HerbloreResearch", "FiremakingGeneralUpgrades"}),
]

SKILL_LABEL = {
    "BankCapacity": "Bank",
    "WoodcuttingTools": "Woodcutting",
    "MiningTools": "Mining",
    "FishingTools": "Fishing",
    "SmithingTools": "Smithing",
    "CookingTools": "Cooking",
    "FiremakingTools": "Firemaking",
    "FarmingTools": "Farming",
    "HuntingTools": "Hunting",
    "HerbloreTools": "Herblore",
    "AstrologyGeneralUpgrades": "Astrology",
    "BeastcraftingGeneralUpgrades": "Beastcrafting",
    "CraftingGeneralUpgrades": "Crafting",
    "FletchingGeneralUpgrades": "Fletching",
    "RunecraftingGeneralUpgrades": "Runecrafting",
    "RanchingGeneralUpgrades": "Ranching",
    "FarmingGrainMill": "Farming",
    "SlayerAreaRemoval": "Slayer",
    "SlayerPermits": "Slayer",
    "SlayerGeneralUpgrades": "Slayer",
    "ThievingDistractions": "Thieving",
    "ThievingGeneralUpgrades": "Thieving",
    "GeneralCombatUpgrades": "Combat",
    "HerbloreResearch": "Herblore",
    "FiremakingGeneralUpgrades": "Firemaking",
}

GROUP_OF = {cat: name for name, cats in GROUP_ORDER for cat in cats}
GROUP_RANK = {name: i for i, (name, _cats) in enumerate(GROUP_ORDER)}
GROUP_ORDER_FALLBACK = len(GROUP_RANK)

# 基础工具（Axe / Pickaxe / FishingRod）在存档里不一定单独记录 ShopPurchase；
# 当前游戏实际购买的是同阶部件（Head / Reel）。这里用部件推导基础工具已购买。
TOOL_TIERS = ["Copper", "Iron", "Steel", "Mithril", "Adamant", "Rune", "Dawnsteel", "Dragon"]
TOOL_BASE_TO_COMP = {}
for tier in TOOL_TIERS:
    TOOL_BASE_TO_COMP[tier + "Axe"] = tier + "AxeHead"
    TOOL_BASE_TO_COMP[tier + "Pickaxe"] = tier + "PickaxeHead"
    TOOL_BASE_TO_COMP[tier + "FishingRod"] = tier + "Reel"


def short(x):
    return x.split(":", 1)[-1] if isinstance(x, str) else x


def clean_desc(s):
    if not s:
        return ""
    s = str(s).replace("\\n", " ").replace("\n", " ")
    s = re.sub(r"\[br\]", " ", s, flags=re.I)
    s = re.sub(r"\[/?[^\]]+\]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def item_name(items, iid):
    it = items.get(iid) or {}
    dn = it.get("DisplayName")
    if isinstance(dn, dict):
        return dn.get("Singular") or dn.get("Plural") or short(iid)
    if isinstance(dn, str) and dn:
        return dn
    return short(iid)


def build_agility_plan(b, skills, bank):
    """当前存档下 Agility Mark 的最快刷取路径与可选路径榜。"""
    import agility_plan as agi

    agi_xp, agi_level = skills.get("Agility", (0.0, 1))
    tech_xp = agi.parse_techniques(b)
    tech_levels = {k: agi.tech_level_for(v) for k, v in tech_xp.items()}
    locations = {short(x["Id"]): x for x in agi.OBJ.get("AgilityLocation", [])}

    all_rows = []
    for course in agi.COURSES:
        if agi.course_lock_reason(course, agi_level, False):
            continue
        loc = locations.get(course.get("_loc")) or {}
        for pid in course["Paths"]:
            path = agi.PATHS[short(pid)]
            st = agi.mark_stats(path, tech_levels)
            if st["marks_per_h"] <= 0:
                continue
            drops = []
            for prod in path.get("RandomObstacleProducts") or []:
                if short(prod.get("Item")) != "AgilityMark":
                    continue
                drops.append("%s × %g%%" % (
                    format(float(prod.get("Quantity", 0)), "g"),
                    float(prod.get("Chance", 0)) * 100))
            all_rows.append({
                "course": course.get("DisplayName") or course["Id"],
                "course_id": course["Id"],
                "path": path.get("DisplayName") or path["Id"],
                "path_id": path["Id"],
                "location": loc.get("DisplayName") or course.get("_loc") or "",
                "marks_per_h": float(st["marks_per_h"]),
                "marks_per_lap": float(st["marks_per_lap"]),
                "drop_text": " / ".join(drops),
                "lap_seconds": float(st["E"]),
                "laps_per_h": float(st["laps_per_h"]),
                "success": float(st["overall"]),
                "xp_per_h": float(st["xph"]),
            })

    all_rows.sort(key=lambda r: (-r["marks_per_h"], r["course_id"], r["path_id"]))
    for i, row in enumerate(all_rows, 1):
        row["rank"] = i

    techniques = []
    for tid in agi.TECHNIQUES:
        xp = float(tech_xp.get(tid, 0.0))
        techniques.append({
            "id": tid,
            "name": (agi.TECHNIQUES[tid].get("DisplayName") or tid),
            "level": agi.tech_level_for(xp),
            "xp": xp,
            "cap": agi.TECH_CAP,
        })

    # 快速升级路线（与技术等级成长一起模拟；传副本避免 plan_route 改动 Mark 技术数据）
    level_pick = agi.best_path(agi_level, tech_levels, False)
    level_current = None
    if level_pick:
        c, p, st = level_pick
        level_current = {
            "course": c["Id"], "path": p["Id"],
            "xph": float(st["xph"]), "success": float(st["overall"]),
            "lap": float(st["E"]), "lap_xp": int(p["BaseExperience"]),
        }
    lv_segments, lv_hours, lv_end_level, lv_end_tech = agi.plan_route(
        agi_xp, dict(tech_xp), 99, False)
    level_segments = [{
        "start": s["start"], "end": s["end"],
        "course": s["course"]["Id"], "path": s["path"]["Id"],
        "xph": float(s["stats"]["xph"]), "xp": float(s["xp"]),
        "hours": float(s["hours"]), "success": float(s["stats"]["overall"]),
        "lap": float(s["stats"]["E"]), "lap_xp": int(s["path"]["BaseExperience"]),
    } for s in lv_segments]

    return {
        "error": None,
        "start_xp": float(agi_xp),
        "start_level": int(agi_level),
        "marks_owned": int(bank.get("AgilityMark", 0)),
        "best": all_rows[0] if all_rows else None,
        "rows": all_rows[:12],
        "eligible": len(all_rows),
        "techniques": techniques,
        "level": {
            "current": level_current,
            "segments": level_segments,
            "hours": float(lv_hours),
            "end_level": int(lv_end_level),
            "end_tech": [{"name": t, "level": lv_end_tech.get(t, 1)} for t in agi.TECHNIQUES],
        },
    }


def xp_curve(n=100):
    base = 2 ** (1 / 7)
    out, s = [0], 0.0
    for i in range(1, n):
        s += math.floor(i + 300 * base ** i)
        out.append(math.floor(0.25 * s))
    return out


def main():
    ap = argparse.ArgumentParser(description="生成 Shop 升级交互原型 HTML")
    ap.add_argument("--bin", default=os.path.join(HERE, "save_decoded.bin"))
    ap.add_argument("--out", default=os.path.join(HERE, "melvor2helper.html"))
    args = ap.parse_args()

    raw = json.load(open(DATA, encoding="utf-8"))
    objs = raw["Objects"]
    shop = {o["Id"]: o for o in objs["ShopPurchase"]}
    items = {o["Id"]: o for o in objs["Item"]}

    b = open(args.bin, "rb").read()
    skills = decode_save.parse_skills(b)
    bank = decode_save.parse_bank(b)
    header = decode_save.parse_header(b)

    # 已购买的 ShopPurchase：从 Shop 状态区取 length-prefixed 字符串
    s = b.find(b"MelvorBase:Shop")
    e = b.find(b"Statistics", s) if s >= 0 else -1
    reg = b[s:e] if s >= 0 and e >= 0 else b""
    purchased_ids = set()
    i = 0
    while i < len(reg):
        n = reg[i]
        if 1 <= n < 80 and i + 1 + n <= len(reg):
            try:
                t = reg[i + 1:i + 1 + n].decode("ascii")
                if t.startswith("MelvorBase:"):
                    purchased_ids.add(t.split(":")[-1])
                    i += 1 + n
                    continue
            except Exception:
                pass
        i += 1

    def is_alpha(o):
        return any(short(q.get("Type")) == "DemoLocked"
                   for q in (o.get("DisplayRequirements") or []))

    def req_text(q):
        typ = short(q.get("Type"))
        d = q.get("Data") or {}
        if typ == "Level":
            ent = short((d.get("Component") or {}).get("Entity"))
            return "Lv %s %s" % (d.get("Level", 1), ent)
        if typ == "ShopPurchase":
            rid = short(d.get("ShopPurchase"))
            ro = shop.get(rid) or {}
            return "先购买 %s" % (ro.get("DisplayName") or rid)
        if typ == "DungeonStatistic":
            return "完成 %s 副本 ×%s" % (short(d.get("Dungeon")), d.get("Value"))
        if typ == "SlayerMasterStatistic":
            return "%s 任务 ×%s" % (short(d.get("Master")), d.get("Value"))
        if typ == "QuestComplete":
            return "完成任务 %s" % short(d.get("Quest"))
        return typ

    rows = []
    for o in shop.values():
        cat = short(o.get("Subcategory"))
        if cat not in FUNC_CATS or is_alpha(o):
            continue
        rid = o["Id"]
        reqs = []
        prereq_ids = []
        level = 0
        for q in o.get("Requirements") or []:
            reqs.append(req_text(q))
            typ = short(q.get("Type"))
            if typ == "Level":
                level = max(level, int((q.get("Data") or {}).get("Level", 1)))
            elif typ == "ShopPurchase":
                prereq_ids.append(short((q.get("Data") or {}).get("ShopPurchase")))

        costs_items = []
        for c in (o.get("Costs") or {}).get("Items", []):
            costs_items.append([item_name(items, short(c["Item"])), int(c["Quantity"])])
        costs_cur = []
        for c in (o.get("Costs") or {}).get("Currencies", []):
            cur = short(c["Currency"])
            label = "GP" if cur == "GoldPieces" else ("Slayer Coins" if cur == "SlayerCoins" else cur)
            costs_cur.append([label, int(c["Quantity"])])

        name = o.get("DisplayName") or rid
        desc = clean_desc(o.get("Description") or "")
        group = GROUP_OF.get(cat, "其他")
        rows.append({
            "id": rid,
            "name": name,
            "desc": desc,
            "category": cat,
            "cat": SKILL_LABEL.get(cat, cat),
            "group": group,
            "groupRank": GROUP_RANK.get(group, GROUP_ORDER_FALLBACK),
            "level": level,
            "reqs": reqs,
            "reqText": "；".join(reqs) if reqs else "无",
            "prereqIds": prereq_ids,
            "costsItems": costs_items,
            "costsCur": costs_cur,
            "purchased": (rid in purchased_ids) or (TOOL_BASE_TO_COMP.get(rid) in purchased_ids),
        })

    rows.sort(key=lambda r: (r["groupRank"], r["level"], r["name"].lower()))

    # 只嵌入材料成本会用到的银行库存（成本里存的是显示名，银行键是物品 ID）
    need_items = {name for r in rows for name, _q in r["costsItems"]}
    bank_by_name = {}
    for iid, it in items.items():
        nm = item_name(items, iid)
        bank_by_name[nm] = max(bank_by_name.get(nm, 0), int(bank.get(iid, 0)))
    bank_small = {k: bank_by_name.get(k, 0) for k in need_items}


    # ---- 材料 → 获取技能/等级 ----
    def req_skill_level(reqs):
        best = None
        for q in reqs or []:
            if short(q.get("Type")) == "Level":
                lv = int((q.get("Data") or {}).get("Level", 1))
                if best is None or lv < best:
                    best = lv
        return best

    src = {}

    def add_src(iid, skill, level, kind, source):
        if not iid:
            return
        src.setdefault(iid, []).append({"skill": skill, "level": level, "kind": kind, "source": source})

    for r in objs["ArtisanRecipe"]:
        lv = req_skill_level(r.get("Requirements"))
        skill = "—"
        for q in r.get("Requirements") or []:
            if short(q.get("Type")) == "Level":
                skill = short(((q.get("Data") or {}).get("Component") or {}).get("Entity"))
                break
        for p in r.get("Products") or []:
            add_src(short(p["Item"]), skill, lv, "recipe", r["Id"])

    for r in objs.get("WoodcuttingRecipe", []):
        lv = req_skill_level(r.get("Requirements")) or r.get("Level")
        p = r.get("Product")
        if p:
            add_src(short(p["Item"]), "Woodcutting", lv, "gather", r["Id"])

    for r in objs.get("MiningRecipe", []):
        lv = req_skill_level(r.get("Requirements")) or r.get("Level")
        p = r.get("Product")
        if p:
            add_src(short(p["Item"]), "Mining", lv, "gather", r["Id"])

    for r in objs.get("FishingRecipe", []):
        lv = req_skill_level(r.get("Requirements"))
        for p in r.get("RandomProducts") or []:
            add_src(short(p["Item"]), "Fishing", lv, "gather", r["Id"])

    for r in objs.get("FarmingRecipe", []):
        lv = req_skill_level(r.get("Requirements"))
        p = r.get("Product")
        if p:
            add_src(short(p["Item"]), "Farming", lv, "grow", r["Id"])

    for r in objs.get("HerbloreRecipe", []):
        lv = req_skill_level(r.get("Requirements"))
        for p in r.get("Products") or []:
            add_src(short(p["Item"]), "Herblore", lv, "brew", r["Id"])

    for r in objs.get("CookingRecipe", []):
        lv = req_skill_level(r.get("Requirements"))
        for p in r.get("Products") or []:
            add_src(short(p["Item"]), "Cooking", lv, "cook", r["Id"])

    for r in objs.get("FiremakingRecipe", []):
        lv = req_skill_level(r.get("Requirements"))
        for p in r.get("Products") or []:
            add_src(short(p["Item"]), "Firemaking", lv, "burn", r["Id"])

    for r in objs.get("ThievingRecipe", []):
        lv = req_skill_level(r.get("Requirements"))
        for tbl in ("CommonDropTable", "RareDropTable", "CompletionDropTable"):
            for p in r.get(tbl) or []:
                add_src(short(p["Item"]), "Thieving", lv, "steal", r["Id"])

    for r in objs.get("HuntingAnimal", []):
        lv = req_skill_level(r.get("Requirements"))
        for p in r.get("Products") or []:
            add_src(short(p["Item"]), "Hunting", lv, "hunt", r["Id"])

    for r in objs.get("RanchingAnimal", []):
        lv = req_skill_level(r.get("Requirements"))
        for p in r.get("Products") or []:
            add_src(short(p["Item"]), "Ranching", lv, "ranch", r["Id"])

    for r in objs.get("ShopPurchase", []):
        for p in ((r.get("Provides") or {}).get("Items") or []):
            add_src(short(p["Item"]), "—", None, "shop", r["Id"])

    for r in objs.get("Enemy", []):
        dr = r.get("Drops") or {}
        ids = [p["Item"] for p in dr.get("FixedItems") or []]
        for t in dr.get("ItemTables") or []:
            ids += [p["Item"] for p in t.get("Table") or []]
        for iid in ids:
            add_src(short(iid), "—", None, "monster", r["Id"])

    by_name = {}
    for iid, arr in src.items():
        nm = item_name(items, iid)
        by_name.setdefault(nm, []).extend(arr)

    PROD_KINDS = {"recipe", "gather", "grow", "brew", "cook", "burn", "hunt", "ranch"}
    CRAFT_GATHER = {"recipe", "gather", "grow", "brew", "cook", "burn"}
    PREF_SKILL = {
        "MoltenGlass": "Smithing", "EmptyLantern": "Crafting", "Diamond": "Crafting",
        "Duskleaf": "Woodcutting", "SmallRedDragonscale": "Ranching",
        "SpectreEctoplasm": "Hunting", "CombinationPizza": "Cooking",
        "RanchingPotionP2A": "Herblore", "SuperSlowPotionP2A": "Herblore",
        "HeadlessArrows": "Fletching", "DragonSpear": "Fletching",
    }

    def min_level(xs):
        vals = [x["level"] for x in xs if x["level"] is not None]
        return min(vals) if vals else None

    def pick_primary(name, arr):
        pref = None
        if name.endswith("Log"):
            pref = "Woodcutting"
        elif name.endswith("Bar"):
            pref = "Smithing"
        elif name.endswith("Leather") or name.endswith("String"):
            pref = "Crafting"
        elif "Potion" in name:
            pref = "Herblore"
        elif name in ("Soot", "Charcoal", "Cinder"):
            pref = "Firemaking"
        else:
            pref = PREF_SKILL.get(name)
        if pref:
            cand = [x for x in arr if x["skill"] == pref and x["level"] is not None]
            if cand:
                mn = min_level(cand)
                return [x for x in cand if x["level"] == mn]
        cg = [x for x in arr if x["kind"] in CRAFT_GATHER and x["level"] is not None]
        if cg:
            mn = min_level(cg)
            return [x for x in cg if x["level"] == mn]
        sk = [x for x in arr if x["kind"] in (PROD_KINDS | {"steal"}) and x["level"] is not None]
        if sk:
            mn = min_level(sk)
            return [x for x in sk if x["level"] == mn]
        return []

    mat_meta = {}
    for name in need_items:
        arr = by_name.get(name, [])
        prim = pick_primary(name, arr)
        prim_pair = None
        if prim:
            prim_pair = (prim[0]["skill"], prim[0]["level"])
        # 每个技能只保留最低等级作为备选
        best_by_skill = {}
        for x in arr:
            if x["skill"] == "—" or x["level"] is None:
                continue
            k = x["skill"]
            if k == (prim_pair[0] if prim_pair else None):
                continue
            if k not in best_by_skill or x["level"] < best_by_skill[k]:
                best_by_skill[k] = x["level"]
        alts = sorted(([k, v] for k, v in best_by_skill.items()), key=lambda z: (z[1], z[0]))
        mat_meta[name] = {
            "primary": ({"skill": prim_pair[0], "level": prim_pair[1]} if prim_pair else None),
            "alts": [{"skill": k, "level": v} for k, v in alts[:4]],
            "monster": any(x["kind"] == "monster" for x in arr),
            "shop": any(x["kind"] == "shop" for x in arr),
        }

    # ---- 技能 / 背包（第一个页签） ----
    COMBAT_SKILLS = {"Attack", "Strength", "Defence", "Hitpoints",
                     "Ranged", "Magic", "Prayer", "Slayer"}
    skill_rows = []
    for name, (xp, level) in skills.items():
        skill_rows.append({
            "name": name,
            "xp": round(float(xp), 2),
            "level": int(level),
            "combat": name in COMBAT_SKILLS,
        })
    non_combat_skill_names = [r["name"] for r in skill_rows if not r["combat"]]

    bank_items = []
    for iid, qty in bank.items():
        if int(qty) <= 0:
            continue
        it = items.get(iid) or {}
        tags = sorted({short(t.get("BankTag")) for t in it.get("BankTags") or [] if t.get("BankTag")})
        bank_items.append({
            "id": iid,
            "name": item_name(items, iid),
            "qty": int(qty),
            "tags": tags,
        })
    bank_items.sort(key=lambda x: x["name"].lower())

    # ---- 主线任务 MQ1–MQ17 ----
    def display(obj, fallback=None):
        if not obj:
            return fallback or "?"
        dn = obj.get("DisplayName")
        if isinstance(dn, dict):
            return dn.get("Singular") or dn.get("Plural") or fallback or obj.get("Id", "?")
        return dn or fallback or obj.get("Id", "?")

    def level_skill(obj):
        for q in obj.get("Requirements") or []:
            if short(q.get("Type")) == "Level":
                d = q.get("Data") or {}
                return (short((d.get("Component") or {}).get("Entity")),
                        int(d.get("Level", 1)))
        lv = obj.get("Level")
        return (None, int(lv) if lv is not None else None)

    def parse_quest_states(b):
        start = -1
        for m in re.finditer(b"MelvorBase:Quests", b):
            if b.find(b"MelvorBase:MQ1", m.start(), m.start() + 3000) >= 0:
                start = m.start()
                break
        out = {}
        if start < 0:
            return out
        for m in re.finditer(rb"MelvorBase:(MQ\d+)", b[start:start + 30000]):
            pos = start + m.start()
            if b[pos - 1] != len(m.group(0)):
                continue
            p = start + m.end()
            ln = struct.unpack_from("<i", b, p)[0]
            if ln < 4:
                continue
            state = struct.unpack_from("<i", b, p + 4)[0]
            if state in (0, 1, 2, 3):
                out[m.group(1).decode()] = state
        return out

    quest_states = parse_quest_states(b)
    qmap = {short(q["Id"]): q for q in objs["Quest"]}
    artisan = {short(r["Id"]): r for r in objs["ArtisanRecipe"]}
    woodcut = {short(r["Id"]): r for r in objs.get("WoodcuttingRecipe", [])}
    mining = {short(r["Id"]): r for r in objs.get("MiningRecipe", [])}
    firemaking = {short(r["Id"]): r for r in objs.get("FiremakingRecipe", [])}
    farming = {short(r["Id"]): r for r in objs.get("FarmingRecipe", [])}
    thieving = {short(r["Id"]): r for r in objs.get("ThievingRecipe", [])}
    hunting = {short(r["Id"]): r for r in objs.get("HuntingAnimal", [])}
    courses = {short(r["Id"]): r for r in objs.get("AgilityCourse", [])}
    enemies = {short(r["Id"]): r for r in objs.get("Enemy", [])}
    dungeons = {short(r["Id"]): r for r in objs.get("Dungeon", [])}
    events = {short(r["Id"]): r for r in objs.get("AstrologyObservationEvent", [])}
    techniques = {short(r["Id"]): r for r in objs.get("AgilityTechnique", [])}
    constellations = {short(r["Id"]): r for r in objs.get("AstrologyConstellation", [])}
    recipe_lookup = {}
    for coll in ("ArtisanRecipe", "HerbloreRecipe", "CookingRecipe"):
        for r in objs.get(coll, []):
            recipe_lookup[short(r["Id"])] = r

    def skill_req(obj, skill=None):
        s, lv = level_skill(obj)
        return s or skill, lv

    def source_text(nm):
        arr = by_name.get(nm, [])
        prim = pick_primary(nm, arr)
        if prim:
            return "%s Lv %s" % (prim[0]["skill"], prim[0]["level"])
        if any(x["kind"] == "monster" for x in arr):
            return "怪物掉落"
        if any(x["kind"] == "shop" for x in arr):
            return "商店"
        return "—"

    def recipe_materials(rid, count=1):
        r = recipe_lookup.get(rid)
        if not r:
            return []
        prod = 1
        for p in r.get("Products") or []:
            if p.get("Quantity"):
                prod = max(1, int(p["Quantity"]))
                break
        crafts = max(1, (int(count) + prod - 1) // prod)
        out = []
        for c in ((r.get("Ingredients") or {}).get("Items") or []):
            nm = item_name(items, short(c["Item"]))
            out.append({"name": nm, "qty": int(c["Quantity"]) * crafts,
                        "source": source_text(nm)})
        return out

    def item_req(text, iid, qty, expand=False):
        nm = item_name(items, iid)
        out = {"text": "%s %s ×%s" % (text, nm, qty)}
        arr = by_name.get(nm, [])
        prim = pick_primary(nm, arr)
        if prim:
            out["skill"] = prim[0]["skill"]
            out["level"] = prim[0]["level"]
        if expand:
            for x in prim:
                if x["kind"] in ("recipe", "brew", "cook") and x["source"] in recipe_lookup:
                    out["materials"] = recipe_materials(x["source"], qty)
                    break
        return out

    def goal_req(g):
        typ = short(g.get("Type"))
        d = g.get("Data") or {}
        mx = d.get("MaxProgress", 1)
        if typ == "ActionGainItem":
            return item_req("获取", short(d.get("Item")), mx, expand=True)
        if typ == "CombatKillEnemy":
            name = display(enemies.get(short(d.get("Enemy"))), short(d.get("Enemy")))
            style = short(d.get("PlayerCombatStyle"))
            return {"text": "击杀 %s ×%s%s" % (name, mx, ("（%s）" % style if style else ""))}
        if typ == "ArtisanCreateRecipe":
            rid = short(d.get("Recipe")); r = artisan.get(rid)
            name = display(r, rid); sk, lv = skill_req(r) if r else (None, None)
            return {"text": "制作 %s ×%s" % (name, mx), "skill": sk, "level": lv,
                    "materials": recipe_materials(rid, mx)}
        if typ == "FiremakingBurnRecipe":
            rid = short(d.get("Recipe")); r = firemaking.get(rid)
            name = display(r, rid); sk, lv = skill_req(r, "Firemaking") if r else ("Firemaking", None)
            return {"text": "燃烧 %s ×%s" % (name, mx), "skill": sk, "level": lv}
        if typ == "WoodcuttingCutTree":
            rid = short(d.get("Recipe")); r = woodcut.get(rid)
            name = display(r, rid); sk, lv = skill_req(r, "Woodcutting") if r else ("Woodcutting", None)
            return {"text": "砍 %s ×%s" % (name, mx), "skill": sk, "level": lv}
        if typ == "MiningMineRock":
            rid = short(d.get("Recipe")); r = mining.get(rid)
            name = display(r, rid); sk, lv = skill_req(r, "Mining") if r else ("Mining", None)
            return {"text": "挖 %s ×%s" % (name, mx), "skill": sk, "level": lv}
        if typ == "ThievingPickpocketTarget":
            rid = short(d.get("Target")); r = thieving.get(rid)
            name = display(r, rid); sk, lv = skill_req(r, "Thieving") if r else ("Thieving", None)
            return {"text": "偷窃 %s ×%s" % (name, mx), "skill": sk, "level": lv}
        if typ == "HuntingTrapAnimal":
            rid = short(d.get("Animal")); r = hunting.get(rid)
            name = display(r, rid); sk, lv = skill_req(r, "Hunting") if r else ("Hunting", None)
            return {"text": "捕获 %s ×%s" % (name, mx), "skill": sk, "level": lv}
        if typ == "AgilityCompleteCourse":
            rid = short(d.get("Course")); r = courses.get(rid)
            name = display(r, rid); sk, lv = skill_req(r, "Agility") if r else ("Agility", None)
            return {"text": "完成 %s ×%s" % (name, mx), "skill": sk, "level": lv}
        if typ == "FarmingPlantRecipe":
            rid = short(d.get("Recipe")); r = farming.get(rid)
            name = display(r, rid); sk, lv = skill_req(r, "Farming") if r else ("Farming", None)
            return {"text": "种植 %s ×%s" % (name, mx), "skill": sk, "level": lv}
        if typ == "AstrologyObserveEvent":
            name = display(events.get(short(d.get("Event"))), short(d.get("Event")))
            return {"text": "观测 %s ×%s" % (name, mx)}
        if typ == "CompleteDungeon":
            name = display(dungeons.get(short(d.get("Dungeon"))), short(d.get("Dungeon")))
            return {"text": "通关副本 %s" % name}
        if typ == "AgilityTechniqueLevel":
            name = display(techniques.get(short(d.get("Technique"))), short(d.get("Technique")))
            return {"text": "%s 技术等级 %s" % (name, d.get("Level")), "skill": "Agility", "level": d.get("Level")}
        if typ == "AstrologyMajorNodeUnlockCount":
            name = display(constellations.get(short(d.get("Constellation"))), short(d.get("Constellation")))
            return {"text": "%s 大节点 ×%s" % (name, d.get("Count"))}
        return {"text": typ}

    def costs_reqs(t):
        out = []
        c = t.get("Costs") or {}
        for it in c.get("Items") or []:
            out.append(item_req("提交", short(it["Item"]), it["Quantity"]))
        for cur in c.get("Currencies") or []:
            curid = short(cur["Currency"])
            label = "GP" if curid == "GoldPieces" else ("Slayer Coins" if curid == "SlayerCoins" else curid)
            out.append({"text": "提交 %s ×%s" % (label, cur["Quantity"])})
        return out

    quests = []
    for n in range(1, 18):
        qid = "MQ%d" % n
        q = qmap[qid]
        steps = []
        level_map = {}
        for st in q.get("Steps") or []:
            tasks = []
            for t in st.get("TasksInOrder") or []:
                reqs = [goal_req(g) for g in (t.get("Goals") or [])]
                reqs += [goal_req(g) for g in (t.get("ConditionGoals") or [])]
                reqs += costs_reqs(t)
                for r in reqs:
                    if r.get("skill") and r.get("level"):
                        level_map[r["skill"]] = max(level_map.get(r["skill"], 0), r["level"])
                tasks.append({"id": t.get("Id"), "reqs": reqs})
            steps.append({"desc": clean_desc(st.get("Description") or ""), "tasks": tasks})
        rewards = q.get("Rewards") or {}
        reward_items = [[item_name(items, short(x["Item"])), x["Quantity"]] for x in rewards.get("Items") or []]
        reward_cur = []
        for c in rewards.get("Currency") or []:
            cur = short(c["Currency"])
            label = "GP" if cur == "GoldPieces" else ("Slayer Coins" if cur == "SlayerCoins" else cur)
            reward_cur.append([label, c["Quantity"]])
        chain = []
        for i in range(1, n + 1):
            qq = qmap["MQ%d" % i]
            chain.append({"id": "MQ%d" % i, "name": qq.get("DisplayName"),
                          "status": quest_states.get("MQ%d" % i, 0)})
        state = quest_states.get(qid, 0)
        quests.append({
            "id": qid,
            "num": n,
            "name": q.get("DisplayName"),
            "chapter": short(q.get("Category")),
            "description": clean_desc(q.get("Description") or ""),
            "state": state,
            "status": "completed" if state == 3 else ("current" if state == 1 else "not_started"),
            "chain": chain,
            "steps": steps,
            "levels": [{"skill": k, "level": v} for k, v in sorted(level_map.items(), key=lambda x: (-x[1], x[0]))],
            "rewardItems": reward_items,
            "rewardCur": reward_cur,
            "rewardCustom": rewards.get("CustomRewards"),
        })

    quest_completed = sum(1 for q in quests if q["status"] == "completed")
    quest_current = next((q for q in quests if q["status"] == "current"), None)

    # ---- Crafting 升级规划（先综合最优，再评估库存加速） ----
    crafting_plan_data = {"error": None, "stages": [], "boost": [], "start_xp": 0,
                          "start_level": 1, "target": 99, "gain": 0, "sec": 0,
                          "reached": 1}
    try:
        import crafting_plan as cp
        import crafting_integrated as ci
        crecs, citems = cp.load_recipes()
        cbank = cp.parse_bank(b, citems)
        cskills = cp.parse_skills(b)
        cxp = cskills.get("Crafting", 0.0)
        start_level = cp.level_for(cxp)
        astral_unlocked = b.find(b"MelvorBase:HydenMajor2") >= 0
        if not astral_unlocked:
            crecs = {k: v for k, v in crecs.items() if not k.startswith("Astral")}
        world = ci.load_world()
        mat_times, mat_desc, levels, sources = ci.build_material_times(
            world, cskills, craft_level=start_level, with_astral=astral_unlocked)
        rates, best_names = ci.integrated_rates(
            crecs, mat_times, start_level, 99, with_astral=astral_unlocked)
        plan = ci.make_integrated_plan(
            crecs, cbank, cxp, 99, mat_times, start_level=start_level,
            with_astral=astral_unlocked)
        boost = ci.inventory_boost_opportunities(
            crecs, cbank, mat_times, rates, start_level,
            with_astral=astral_unlocked)
        crafting_plan_data.update({
            "start_xp": float(cxp),
            "start_level": start_level,
            "target": 99,
            "gain": float(plan["gain"]),
            "sec": float(plan["seconds"]),
            "reached": plan["reached"],
            "stages": plan["stages"],
            "boost": boost[:20],
            "best_by_level": {str(k): v for k, v in rates.items()},
        })
    except Exception as exc:
        crafting_plan_data["error"] = str(exc)

    # ---- Agility Mark 刷取规划 ----
    agility_plan_data = {
        "error": None, "start_xp": 0.0, "start_level": 1, "marks_owned": 0,
        "best": None, "rows": [], "eligible": 0, "techniques": [],
    }
    try:
        agility_plan_data = build_agility_plan(b, skills, bank)
    except Exception as exc:
        agility_plan_data["error"] = str(exc)

    # ---- Runecrafting 升级规划（综合最优优先，不默认清库存） ----
    runecrafting_plan_data = {
        "error": None, "stages": [], "boost": [], "start_xp": 0.0,
        "start_level": 1, "target": 99, "gain": 0.0, "sec": 0.0,
        "reached": 1,
    }
    try:
        import runecrafting_plan as rp
        import crafting_plan as cp
        import crafting_integrated as ci
        rc_xp, rc_level = skills.get("Runecrafting", (0.0, 1))
        skill_xp = {k: v[0] for k, v in skills.items()}
        astral_unlocked = b.find(b"MelvorBase:HydenMajor2") >= 0
        world = ci.load_world()
        mat_times, mat_desc, levels, sources = ci.build_material_times(
            world, skill_xp, craft_level=cp.level_for(skill_xp.get("Crafting", 0.0)),
            with_astral=astral_unlocked, skip_extra_reqs=True)
        rc_recs = {}
        for r in rp.RECIPES:
            if r["gates"]:
                continue
            rc_recs[r["id"]] = {
                "level": r["lv"], "xp": r["xp"], "seconds": r["secs"],
                "ing": r["ings"], "gates": r["gates"],
            }
        rates, _best = ci.integrated_rates(rc_recs, mat_times, rc_level, 99, with_astral=True)
        plan = ci.make_integrated_plan(
            rc_recs, bank, rc_xp, 99, mat_times, start_level=rc_level, with_astral=True)
        boost = ci.inventory_boost_opportunities(
            rc_recs, bank, mat_times, rates, rc_level, with_astral=True)
        runecrafting_plan_data.update({
            "start_xp": float(rc_xp),
            "start_level": int(rc_level),
            "target": 99,
            "gain": float(plan["gain"]),
            "sec": float(plan["seconds"]),
            "reached": plan["reached"],
            "stages": plan["stages"],
            "boost": boost[:20],
        })
        try:
            import mastery_data as md
            runecrafting_plan_data["mastery"] = md.build_mastery_plan(
                b, raw, objs, items, bank, mat_times=mat_times,
                skill_level=rc_level)
        except Exception as exc:
            runecrafting_plan_data["mastery"] = {"error": str(exc)}
    except Exception as exc:
        runecrafting_plan_data["error"] = str(exc)

    # ---- Herblore 升级规划（当前库存路线 + 材料充足参考路线） ----
    herblore_plan_data = {
        "error": None, "start_xp": 0.0, "start_level": 1, "target": 99,
        "gold": 0,
        "stock": {"steps": [], "xp": 0.0, "seconds": 0.0, "reached": 1,
                  "complete": False, "gold_left": 0},
        "theory": {"steps": [], "xp": 0.0, "seconds": 0.0, "reached": 1,
                   "complete": False},
        "recipes": [], "recipe_total": 0,
    }
    try:
        import herblore_plan as hp
        hb_xp = skills.get("Herblore", (0.0, 1))[0]
        herblore_plan_data = hp.build_page_data(
            b, hp.load_recipes(), bank, header.get("gp", 0), hb_xp,
            purchased_ids, target=99, top=20)
    except Exception as exc:
        herblore_plan_data["error"] = str(exc)

    # ---- Fletching 升级规划（综合最优优先，不默认清库存） ----
    fletching_plan_data = {
        "error": None, "stages": [], "boost": [], "start_xp": 0.0,
        "start_level": 1, "target": 99, "gain": 0.0, "sec": 0.0,
        "reached": 1,
    }
    try:
        import fletching_plan as fp
        fletching_plan_data = fp.build_page_data(
            b, skills, bank,
            with_astral=b.find(b"MelvorBase:HydenMajor2") >= 0)
    except Exception as exc:
        fletching_plan_data["error"] = str(exc)

    # ---- Hunting 升级规划（常规陷阱 + trapless hunting） ----
    hunting_plan_data = {
        "error": None, "start_xp": 0.0, "start_level": 1, "target": 99,
        "gain": 0.0, "sec": 0.0, "reached": 1, "best": None,
        "trap_best_rate": None, "trapless_best": None,
        "stages": [], "animals": [],
    }
    try:
        import hunting_plan as hup
        hunting_plan_data = hup.build_page_data(b, skills, bank)
    except Exception as exc:
        hunting_plan_data["error"] = str(exc)

    # ---- Beastcrafting 升级规划（综合最优优先，计入材料获取） ----
    beastcrafting_plan_data = {
        "error": None, "stages": [], "boost": [], "start_xp": 0.0,
        "start_level": 1, "target": 99, "gain": 0.0, "sec": 0.0,
        "reached": 1,
    }
    try:
        import beastcrafting_plan as bcp
        beastcrafting_plan_data = bcp.build_page_data(
            b, skills, bank,
            with_astral=b.find(b"MelvorBase:HydenMajor2") >= 0)
    except Exception as exc:
        beastcrafting_plan_data["error"] = str(exc)

    # ---- Smithing 升级规划（综合最优优先，计入材料获取） ----
    smithing_plan_data = {
        "error": None, "stages": [], "boost": [], "start_xp": 0.0,
        "start_level": 1, "target": 99, "gain": 0.0, "sec": 0.0,
        "reached": 1,
    }
    try:
        import smithing_plan as smp
        smithing_plan_data = smp.build_page_data(
            b, skills, bank,
            with_astral=b.find(b"MelvorBase:HydenMajor2") >= 0)
    except Exception as exc:
        smithing_plan_data["error"] = str(exc)

    # ---- 星座图鉴（全部星座 / Minor / Major 节点） ----
    astrology_catalog = {"error": None, "constellations": [], "total_nodes": 0,
                         "unlocked_nodes": 0, "minor_nodes": 0, "major_nodes": 0}
    try:
        import astrology_data as ad
        astrology_catalog = ad.build_astrology_data(b, raw, objs, items)
    except Exception as exc:
        astrology_catalog["error"] = str(exc)

    # ---- 稀有物品来源（树种 / 花种 / 地图） ----
    rare_items = {"error": None, "tree_seeds": [], "flower_seeds": [], "maps": [],
                  "skill_equipment": []}
    try:
        import rare_items_data as rd
        rare_items = rd.build_rare_items_data(
            b, objs, items, bank, raw=raw, non_combat_skills=non_combat_skill_names)
    except Exception as exc:
        rare_items["error"] = str(exc)

    # ---- 专精规划（Mastery Guild 节点路径） ----
    mastery_plan_data = {"error": None, "skills": []}
    try:
        import mastery_plan as mp
        mastery_plan_data = mp.build_mastery_plan(
            b, raw, objs, items, bank, purchased_ids=purchased_ids)
    except Exception as exc:
        mastery_plan_data["error"] = str(exc)

    meta = {
        "save_name": header.get("name", "?"),
        "gp": int(header.get("gp", 0)),
        "slayer": int(header.get("slayer_coins", 0)),
        "generated": "2026-12-20",
        "version": VERSION,
        "total": len(rows),
        "purchased": sum(1 for r in rows if r["purchased"]),
        "missing": sum(1 for r in rows if not r["purchased"]),
        "total_level": sum(r["level"] for r in skill_rows),
        "bank_count": len(bank_items),
        "bank_qty": sum(r["qty"] for r in bank_items),
        "quest_total": len(quests),
        "quest_completed": quest_completed,
        "quest_current": quest_current["id"] if quest_current else None,
        "quest_current_name": quest_current["name"] if quest_current else None,
        "crafting_level": crafting_plan_data["start_level"],
        "crafting_xp": crafting_plan_data["start_xp"],
        "crafting_target": 99,
        "agility_level": agility_plan_data["start_level"],
        "agility_xp": agility_plan_data["start_xp"],
        "agility_best": (agility_plan_data["best"] or {}).get("path_id"),
        "runecrafting_level": runecrafting_plan_data["start_level"],
        "runecrafting_xp": runecrafting_plan_data["start_xp"],
        "herblore_level": herblore_plan_data["start_level"],
        "herblore_xp": herblore_plan_data["start_xp"],
        "fletching_level": fletching_plan_data["start_level"],
        "fletching_xp": fletching_plan_data["start_xp"],
        "hunting_level": hunting_plan_data["start_level"],
        "hunting_xp": hunting_plan_data["start_xp"],
        "beastcrafting_level": beastcrafting_plan_data["start_level"],
        "beastcrafting_xp": beastcrafting_plan_data["start_xp"],
        "smithing_level": smithing_plan_data["start_level"],
        "smithing_xp": smithing_plan_data["start_xp"],
    }

    data_json = json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")
    bank_json = json.dumps(bank_small, ensure_ascii=False).replace("</", "<\\/")
    matmeta_json = json.dumps(mat_meta, ensure_ascii=False).replace("</", "<\\/")
    meta_json = json.dumps(meta, ensure_ascii=False)
    skills_json = json.dumps(skill_rows, ensure_ascii=False).replace("</", "<\\/")
    bankitems_json = json.dumps(bank_items, ensure_ascii=False).replace("</", "<\\/")
    curve_json = json.dumps(xp_curve(100))
    quests_json = json.dumps(quests, ensure_ascii=False).replace("</", "<\\/")
    crafting_json = json.dumps(crafting_plan_data, ensure_ascii=False).replace("</", "<\\/")
    agility_json = json.dumps(agility_plan_data, ensure_ascii=False).replace("</", "<\\/")
    runecrafting_json = json.dumps(runecrafting_plan_data, ensure_ascii=False).replace("</", "<\\/")
    herblore_json = json.dumps(herblore_plan_data, ensure_ascii=False).replace("</", "<\\/")
    fletching_json = json.dumps(fletching_plan_data, ensure_ascii=False).replace("</", "<\\/")
    hunting_json = json.dumps(hunting_plan_data, ensure_ascii=False).replace("</", "<\\/")
    beastcrafting_json = json.dumps(beastcrafting_plan_data, ensure_ascii=False).replace("</", "<\\/")
    smithing_json = json.dumps(smithing_plan_data, ensure_ascii=False).replace("</", "<\\/")
    astrology_json = json.dumps(astrology_catalog, ensure_ascii=False).replace("</", "<\\/")
    rare_items_json = json.dumps(rare_items, ensure_ascii=False).replace("</", "<\\/")
    mastery_json = json.dumps(mastery_plan_data, ensure_ascii=False).replace("</", "<\\/")

    html = (TEMPLATE.replace("__DATA__", data_json)
            .replace("__BANK__", bank_json)
            .replace("__MATMETA__", matmeta_json)
            .replace("__SKILLS__", skills_json)
            .replace("__BANKITEMS__", bankitems_json)
            .replace("__CURVE__", curve_json)
            .replace("__QUESTS__", quests_json)
            .replace("__CRAFTING__", crafting_json)
            .replace("__AGILITY__", agility_json)
            .replace("__RUNECRAFTING__", runecrafting_json)
            .replace("__HERBLORE__", herblore_json)
            .replace("__FLETCHING__", fletching_json)
            .replace("__HUNTING__", hunting_json)
            .replace("__BEASTCRAFTING__", beastcrafting_json)
            .replace("__SMITHING__", smithing_json)
            .replace("__ASTROLOGY__", astrology_json)
            .replace("__RAREITEMS__", rare_items_json)
            .replace("__MASTERY__", mastery_json)
            .replace("__META__", meta_json))
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(html)

    # 初始统计（方便校验）
    gp = sl = pieces = 0
    mats = collections.Counter()
    for r in rows:
        if r["purchased"]:
            continue
        for label, q in r["costsCur"]:
            if label == "GP":
                gp += q
            elif label == "Slayer Coins":
                sl += q
        for name, q in r["costsItems"]:
            mats[name] += q
            pieces += q
    print("Melvor2Helper v%s 已写入：%s" % (VERSION, args.out))
    print("技能：%d / 背包：%d 种" % (len(skill_rows), len(bank_items)))
    print("升级项：%d（已购 %d，缺失 %d）" % (meta["total"], meta["purchased"], meta["missing"]))
    print("缺失材料：%d 种 / %s 件" % (len(mats), format(pieces, ",")))
    print("缺失货币：GP %s / Slayer Coins %s" % (format(gp, ","), format(sl, ",")))


TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Melvor2Helper</title>
<style>
  :root {
    --bg: #f6f7f9; --card: #ffffff; --line: #e3e6ea; --text: #1f2937;
    --muted: #6b7280; --accent: #2563eb; --accent-soft: #eff6ff;
    --ok: #047857; --ok-soft: #ecfdf5; --warn: #b45309; --warn-soft: #fffbeb;
    --missing: #b91c1c;
  }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--bg); color: var(--text);
    font: 14px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, "PingFang SC", "Microsoft YaHei", sans-serif; }
  .wrap { max-width: 1500px; margin: 0 auto; padding: 24px 22px 60px; }
  header.top { display: flex; flex-wrap: wrap; gap: 14px; align-items: flex-end; justify-content: space-between; margin-bottom: 18px; }
  h1 { font-size: 24px; margin: 0 0 4px; letter-spacing: -.02em; }
  .sub { color: var(--muted); font-size: 13px; }
  .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin: 16px 0 20px; }
  .card { background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px; }
  .card .k { font-size: 12px; color: var(--muted); }
  .card .v { font-size: 20px; font-weight: 650; margin-top: 2px; font-variant-numeric: tabular-nums; }
  .card .v.compact { font-size: 16px; }
  .card.warn .v { color: var(--warn); }
  section { background: var(--card); border: 1px solid var(--line); border-radius: 12px; margin-top: 18px; overflow: hidden; }
  .sec-head { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; justify-content: space-between;
    padding: 14px 16px; border-bottom: 1px solid var(--line); }
  .sec-head h2 { margin: 0; font-size: 17px; }
  .toolbar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  input[type="search"], select { border: 1px solid var(--line); background: #fff; color: var(--text);
    border-radius: 8px; padding: 7px 9px; font: inherit; }
  input[type="search"] { min-width: 250px; }
  button { border: 1px solid var(--line); background: #fff; color: var(--text); border-radius: 8px;
    padding: 7px 10px; font: inherit; cursor: pointer; }
  button:hover { background: #f3f4f6; }
  .tablewrap { overflow: auto; max-height: 72vh; }
  table { border-collapse: collapse; width: 100%; }
  th, td { border-bottom: 1px solid var(--line); padding: 8px 10px; vertical-align: top; text-align: left; }
  th { position: sticky; top: 0; z-index: 2; background: #fafbfc; font-size: 12px; color: #4b5563; white-space: nowrap; }
  tr.purchased td { background: var(--ok-soft); }
  tr.purchased td:first-child { box-shadow: inset 3px 0 0 var(--ok); }
  tr.hidden { display: none; }
  td.cb { width: 38px; text-align: center; }
  input[type="checkbox"] { width: 16px; height: 16px; accent-color: var(--accent); cursor: pointer; }
  .name { font-weight: 650; }
  .catcell { white-space: nowrap; }
  .cat { display: inline-block; border: 1px solid #dbeafe; background: #eff6ff; color: #1d4ed8;
    border-radius: 6px; padding: 2px 7px; font-size: 12px; font-weight: 600; }
  .desc { color: var(--muted); font-size: 12.5px; margin-top: 2px; max-width: 620px; }
  .meta { color: #9ca3af; font-size: 11.5px; margin-top: 4px; }
  .idtag { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; color: #9ca3af; }
  .pill { display: inline-block; border: 1px solid var(--line); background: #f9fafb; color: #4b5563;
    border-radius: 999px; padding: 1px 7px; margin: 1px 2px 1px 0; font-size: 11.5px; white-space: nowrap; }
  .pill.cost { background: #f8fafc; }
  .pill.req { background: #f5f3ff; border-color: #e9e4ff; color: #5b21b6; }
  .pill.warn { background: var(--warn-soft); border-color: #fde68a; color: var(--warn); }
  .muted { color: var(--muted); }
  .num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .lvl { white-space: nowrap; font-variant-numeric: tabular-nums; }
  .srcmain { font-weight: 600; color: #374151; }
  .srcalts { color: #9ca3af; font-size: 11.5px; margin-top: 2px; }
  .foot { padding: 10px 16px; color: var(--muted); font-size: 12.5px; border-top: 1px solid var(--line); }
  .note { background: #fff; border: 1px solid var(--line); border-radius: 10px; padding: 10px 14px; color: var(--muted); font-size: 12.5px; margin-top: 14px; }
  .flexline { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  @media (max-width: 820px) {
    .desc { max-width: none; }
    th:nth-child(3), td:nth-child(3) { min-width: 180px; }
    th:nth-child(4), td:nth-child(4) { min-width: 180px; }
    th:nth-child(5), td:nth-child(5) { min-width: 220px; }
  }

  .version { font-size: 12px; font-weight: 600; color: var(--accent); background: var(--accent-soft);
    border: 1px solid #dbeafe; border-radius: 999px; padding: 2px 8px; vertical-align: middle; margin-left: 6px; }
  .tabs { display: flex; gap: 4px; border-bottom: 1px solid var(--line); margin: 0 0 18px; }
  .tab-btn { border: 0; border-bottom: 2px solid transparent; border-radius: 0; background: transparent;
    padding: 10px 14px; color: var(--muted); font-weight: 600; }
  .tab-btn:hover { background: #f3f4f6; }
  .tab-btn.active { color: var(--accent); border-bottom-color: var(--accent); }
  .tab-panel { display: none; }
  .tab-panel.active { display: block; }
  .shop-head { display: flex; flex-wrap: wrap; gap: 12px; align-items: flex-end; justify-content: space-between; margin: 4px 0 0; }
  .skill-groups { padding: 14px 16px 4px; }
  .skill-group { margin-bottom: 16px; }
  .skill-group h3 { margin: 0 0 8px; font-size: 13px; color: var(--muted); letter-spacing: .04em; text-transform: uppercase; }
  .skill-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(215px, 1fr)); gap: 10px; }
  .skill-card { border: 1px solid var(--line); border-radius: 10px; padding: 10px 12px; background: #fff; }
  .skill-top { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; }
  .skill-name { font-weight: 650; }
  .skill-lv { font-variant-numeric: tabular-nums; font-weight: 700; color: var(--accent); }
  .skill-xp { color: var(--muted); font-size: 12px; margin-top: 4px; font-variant-numeric: tabular-nums; }
  .progress { height: 6px; background: #edf0f3; border-radius: 99px; overflow: hidden; margin-top: 8px; }
  .progress > i { display: block; height: 100%; background: var(--accent); border-radius: 99px; }
  .skill-next { color: #9ca3af; font-size: 11.5px; margin-top: 5px; font-variant-numeric: tabular-nums; }
  .bank-tags .pill { margin-bottom: 0; }

  .quest-list { padding: 0 16px 16px; display: flex; flex-direction: column; gap: 10px; }
  .quest-card { border: 1px solid var(--line); border-radius: 10px; background: #fff; overflow: hidden; }
  .quest-card > summary { cursor: pointer; padding: 11px 14px; display: flex; align-items: center; gap: 10px; list-style: none; }
  .quest-card > summary::-webkit-details-marker { display: none; }
  .quest-card[open] > summary { background: #fafbfc; border-bottom: 1px solid var(--line); }
  .quest-title { font-weight: 650; }
  .quest-meta { color: var(--muted); font-size: 12px; }
  .qbadge { border-radius: 999px; padding: 2px 8px; font-size: 11.5px; font-weight: 650; white-space: nowrap; }
  .qdone { color: var(--ok); background: var(--ok-soft); border: 1px solid #a7f3d0; }
  .qcurrent { color: var(--accent); background: var(--accent-soft); border: 1px solid #bfdbfe; }
  .qlocked { color: var(--muted); background: #f3f4f6; border: 1px solid var(--line); }
  .quest-body { padding: 12px 14px 15px; }
  .quest-desc { color: #4b5563; font-size: 13px; max-width: 1000px; }
  .qsection { margin-top: 12px; }
  .qsection h4 { margin: 0 0 6px; font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; }
  .chain { display: flex; flex-wrap: wrap; gap: 3px; align-items: center; }
  .chain .pill { margin: 0; }
  .qstep { margin-top: 10px; padding-left: 10px; border-left: 3px solid #e5e7eb; }
  .qstep-desc { font-weight: 600; font-size: 13px; }
  .reqlist { margin: 5px 0 0; padding-left: 18px; }
  .reqlist li { margin: 3px 0; }
  .qrewards { display: flex; flex-wrap: wrap; gap: 2px; }
  .qcustom { color: var(--muted); font-size: 12.5px; margin-top: 4px; }
  .qmats { margin-top: 4px; padding: 5px 7px; background: #f8fafc; border: 1px solid #eef2f7; border-radius: 7px; font-size: 12px; }
  .qmats .lbl { color: var(--muted); margin-right: 5px; }
  .qmat { display: inline-block; margin: 1px 4px 1px 0; white-space: nowrap; }
  .qmsrc { color: #9ca3af; font-size: 11px; }
  .plan-layout { display: grid; grid-template-columns: 190px minmax(0, 1fr); gap: 16px; align-items: start; }
  .plan-side { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 8px; position: sticky; top: 12px; }
  .plan-side-title { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: .06em; padding: 6px 9px; }
  .plan-entry { display: block; width: 100%; text-align: left; border: 0; background: transparent; border-radius: 8px;
    padding: 9px 10px; font-weight: 600; color: #4b5563; }
  .plan-entry:hover { background: #f3f4f6; }
  .plan-entry.active { background: var(--accent-soft); color: var(--accent); }
  .plan-entry small { display: block; font-weight: 400; color: var(--muted); font-size: 11px; margin-top: 2px; }
  .plan-pane { display: none; }
  .plan-pane.active { display: block; }
  .plan-subtabs { display: flex; gap: 6px; margin: 0 0 12px; flex-wrap: wrap; }
  .plan-subtab { border: 1px solid var(--line); background: #fff; border-radius: 8px; padding: 6px 11px; font-weight: 600; color: #4b5563; }
  .plan-subtab.active { background: var(--accent-soft); border-color: #bfdbfe; color: var(--accent); }
  .plan-subpane { display: none; }
  .plan-subpane.active { display: block; }
  .astro-layout { display: grid; grid-template-columns: 200px minmax(0, 1fr); gap: 16px; align-items: start; }
  .astro-side { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 8px; position: sticky; top: 12px; max-height: 78vh; overflow: auto; }
  .astro-entry { display: block; width: 100%; text-align: left; border: 0; background: transparent; border-radius: 8px;
    padding: 8px 9px; color: #4b5563; font-weight: 600; }
  .astro-entry:hover { background: #f3f4f6; }
  .astro-entry.active { background: var(--accent-soft); color: var(--accent); }
  .astro-entry small { display: block; font-weight: 400; color: var(--muted); font-size: 11px; margin-top: 2px; }
  .astro-nodes { padding: 0 16px 16px; }
  .astro-section-title { margin: 14px 0 8px; font-size: 13px; color: var(--muted); text-transform: uppercase; letter-spacing: .05em; }
  .astro-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 10px; }
  .astro-node-card { border: 1px solid var(--line); border-radius: 10px; padding: 11px 12px; background: #fff; }
  .astro-node-card.unlocked { border-color: #a7f3d0; background: #f6fefb; }
  .astro-node-head { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
  .astro-node-name { font-weight: 650; }
  .astro-id { color: #9ca3af; font-size: 11px; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
  .astro-badge { border-radius: 999px; padding: 1px 7px; font-size: 11px; border: 1px solid var(--line); background: #f9fafb; color: #4b5563; }
  .astro-badge.major { background: #f5f3ff; border-color: #ddd6fe; color: #6d28d9; }
  .astro-badge.ok { background: var(--ok-soft); border-color: #a7f3d0; color: var(--ok); }
  .astro-badge.no { background: #f3f4f6; color: var(--muted); }
  .astro-desc { color: #4b5563; font-size: 12.5px; margin-top: 5px; }
  .astro-bonus-list { margin: 7px 0 0; padding-left: 17px; color: #374151; font-size: 12.5px; }
  .astro-bonus-list li { margin: 2px 0; }
  .astro-req { color: var(--muted); font-size: 11.5px; margin-top: 6px; }
  .rare-section { margin-top: 18px; }
  .rare-section h2 { margin: 0 0 8px; font-size: 17px; }
  .rare-list { display: grid; grid-template-columns: repeat(auto-fill, minmax(360px, 1fr)); gap: 10px; }
  .rare-card { border: 1px solid var(--line); border-radius: 10px; background: #fff; padding: 11px 12px; }
  .rare-head { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }
  .rare-name { font-weight: 650; }
  .rare-stock { color: var(--muted); font-size: 12px; margin-left: auto; }
  .rare-state-owned { color: var(--ok); font-weight: 600; }
  .rare-state-missing { color: var(--muted); }
  .card .k.status-owned { color: var(--ok); }
  .rare-sources { margin: 8px 0 0; padding-left: 17px; }
  .rare-sources li { margin: 4px 0; font-size: 12.5px; color: #374151; }
  .rare-type { display: inline-block; border: 1px solid var(--line); background: #f9fafb; color: #4b5563;
    border-radius: 999px; padding: 1px 7px; font-size: 11px; margin-right: 4px; }
  .light-badge { display: inline-block; border: 1px solid #fde68a; background: #fffbeb; color: var(--warn);
    border-radius: 999px; padding: 1px 7px; font-size: 11px; font-weight: 650; margin-right: 4px; }
  .rare-use { color: var(--muted); font-size: 11.5px; margin-top: 6px; }
  .rare-bonus { color: #374151; font-size: 12px; margin-top: 7px; line-height: 1.5; }
  .rare-slot { margin: 12px 0 6px; font-size: 14px; color: #374151; }
  .rare-layout { display: grid; grid-template-columns: 190px minmax(0, 1fr); gap: 16px; align-items: start; }
  .rare-side { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 8px; position: sticky; top: 12px; }
  .rare-entry { display: block; width: 100%; text-align: left; border: 0; background: transparent; border-radius: 8px;
    padding: 8px 9px; cursor: pointer; font: inherit; color: #1f2937; font-weight: 600; font-size: 13px; }
  .rare-entry:hover { background: #f3f4f6; }
  .rare-entry.active { background: var(--accent-soft); color: var(--accent); }
  .rare-entry small { display: block; font-weight: 400; color: var(--muted); font-size: 11px; margin-top: 2px; }
  .rare-pane { display: none; }
  .rare-pane.active { display: block; }
  @media (max-width: 760px) { .rare-layout { grid-template-columns: 1fr; } .rare-side { position: static; } }
  .astro-meta { color: var(--muted); font-size: 12px; }
  @media (max-width: 820px) {
    .astro-layout { grid-template-columns: 1fr; }
    .astro-side { position: static; max-height: none; }
  }
  .plan-title { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 8px; margin: 2px 0 10px; }
  .plan-title h2 { margin: 0; font-size: 19px; }
  .plan-hint { color: var(--muted); font-size: 12.5px; }
  .plan-table-wrap { overflow: auto; }
  .plan-note { background: #fff; border: 1px solid var(--line); border-radius: 10px; padding: 10px 14px;
    color: var(--muted); font-size: 12.5px; margin-top: 12px; }
  .plan-pad { padding: 12px 16px; }
  @media (max-width: 820px) {
    .plan-layout { grid-template-columns: 1fr; }
    .plan-side { position: static; }
  }
.mastery-tabs { margin-bottom: 14px; }
.mastery-group-tabs { margin-bottom: 8px; }
.mastery-group-tabs .plan-subtab { background: #f9fafb; }
.mastery-group-tabs .plan-subtab.active { background: var(--accent-soft); }
.mastery-model-note, .mastery-blocker-note { margin: 8px 0; }
.mastery-blocker-note { border-left: 3px solid #fca5a5; padding-left: 9px; color: #7f1d1d; }
.mastery-blocked-details { margin: 10px 0 12px; border: 1px dashed var(--line); border-radius: 9px; padding: 9px 11px; background: #fcfcfd; }
.mastery-blocked-details summary { cursor: pointer; color: #374151; font-weight: 600; font-size: 12.5px; }
.mastery-blocked-wrap { overflow: auto; margin-top: 8px; }
.mastery-blocked-table { font-size: 12px; min-width: 760px; }
.mastery-blocked-table th, .mastery-blocked-table td { padding: 6px 8px; border-top: 1px solid var(--line); vertical-align: top; }
.mastery-blocked-table th { background: #f9fafb; color: var(--muted); font-weight: 600; text-align: left; white-space: nowrap; }
.mastery-blocked-table .theory { color: #374151; }
.mastery-skill-pane { display: none; }
  .mastery-skill-pane.active { display: block; }
  .mastery-skill-head { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 8px; margin: 2px 0 10px; }
  .mastery-skill-head h2 { margin: 0; font-size: 19px; }
  .mastery-node-list { display: grid; gap: 10px; }
  .mastery-node { background: #fff; border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px; }
  .mastery-node.current { border-color: #93c5fd; background: var(--accent-soft); }
  .mastery-node.reached { border-color: #a7f3d0; }
  .mastery-node.next { border-color: #60a5fa; box-shadow: 0 0 0 1px rgba(59,130,246,.08); }
  .mastery-node.unreachable { border-color: #fecaca; }
  .mastery-node-top { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .mastery-node-name { font-weight: 650; font-size: 15px; }
  .mastery-node-pct { color: var(--muted); font-size: 12px; font-variant-numeric: tabular-nums; }
  .mastery-badge { margin-left: auto; border-radius: 999px; padding: 2px 8px; font-size: 11.5px; font-weight: 600; white-space: nowrap; }
  .mastery-badge.current { background: #dbeafe; color: #1d4ed8; }
  .mastery-badge.reached { background: var(--ok-soft); color: var(--ok); }
  .mastery-badge.next { background: var(--accent-soft); color: var(--accent); }
  .mastery-badge.future { background: #f3f4f6; color: #4b5563; }
  .mastery-badge.unreachable { background: #fef2f2; color: var(--missing); }
  .mastery-bonus { margin-top: 6px; display: flex; flex-wrap: wrap; gap: 5px; }
  .mastery-bonus-pill { background: #f9fafb; border: 1px solid var(--line); border-radius: 999px; padding: 2px 8px; font-size: 12px; color: #4b5563; }
  .mastery-node-meta { margin-top: 7px; color: var(--muted); font-size: 12.5px; }
  .mastery-node-error { margin-top: 6px; color: var(--missing); font-size: 12.5px; }
  .mastery-route-details { margin-top: 9px; border-top: 1px dashed var(--line); padding-top: 8px; }
  .mastery-route-details summary { cursor: pointer; color: #374151; font-size: 12.5px; font-weight: 600; }
  .mastery-path-wrap { overflow: auto; margin-top: 8px; }
  .mastery-path-table { font-size: 12px; min-width: 760px; }
  .mastery-path-table th, .mastery-path-table td { padding: 6px 8px; border-top: 1px solid var(--line); vertical-align: top; }
.mastery-path-table th { background: #f9fafb; color: var(--muted); font-weight: 600; text-align: left; white-space: nowrap; }
.mastery-synergy-title { font-size: 13px; font-weight: 700; color: #374151; margin: 16px 0 6px; }
.mastery-synergy-table { min-width: 1040px; }
.mastery-synergy-group { margin: 8px 0 10px; }
  .mastery-path-task { line-height: 1.5; }
  .mastery-path-note { margin-top: 8px; color: var(--muted); font-size: 12px; }
  .mastery-source { margin-top: 10px; color: var(--muted); font-size: 12px; }
  @media (max-width: 820px) {
    .mastery-skill-head h2 { font-size: 18px; }
    .mastery-path-table { min-width: 620px; }
  }
</style>
</head>
<body>
<div class="wrap">
  <header class="top">
    <div>
      <h1>Melvor2Helper <span class="version" id="appVersion"></span></h1>
      <div class="sub">存档：<span id="saveName"></span> · 技能/背包 · 主线任务 · 升级规划 · 专精规划 · Shop 升级</div>
    </div>
    <div class="flexline">
      <button id="updateBtn" type="button">更新存档信息</button>
    </div>
  </header>

  <nav class="tabs">
    <button class="tab-btn active" type="button" data-tab="overview">技能与背包</button>
    <button class="tab-btn" type="button" data-tab="quests">主线任务</button>
    <button class="tab-btn" type="button" data-tab="astrology">星座图鉴</button>
    <button class="tab-btn" type="button" data-tab="rare">稀有物品来源</button>
    <button class="tab-btn" type="button" data-tab="planning">升级规划</button>
    <button class="tab-btn" type="button" data-tab="mastery">专精规划</button>
    <button class="tab-btn" type="button" data-tab="shop">Shop 升级</button>
  </nav>

  <div id="tab-overview" class="tab-panel active">
    <div class="cards">
      <div class="card"><div class="k">总等级</div><div class="v" id="ovTotalLevel">—</div></div>
      <div class="card"><div class="k">技能</div><div class="v" id="ovSkillCount">—</div></div>
      <div class="card"><div class="k">金币</div><div class="v" id="ovGP">—</div></div>
      <div class="card"><div class="k">Slayer Coins</div><div class="v" id="ovSC">—</div></div>
      <div class="card"><div class="k">背包物品种类</div><div class="v" id="ovBankKinds">—</div></div>
      <div class="card"><div class="k">背包总数量</div><div class="v" id="ovBankQty">—</div></div>
    </div>

    <section>
      <div class="sec-head">
        <div>
          <h2>技能状态</h2>
          <div class="sub">等级、当前 XP 与距下一级进度；满级 99。</div>
        </div>
      </div>
      <div class="skill-groups" id="skillGroups"></div>
    </section>

    <section>
      <div class="sec-head">
        <div>
          <h2>背包库存</h2>
          <div class="sub">全部持有物品；支持搜索、排序和按类别筛选。</div>
        </div>
        <div class="toolbar">
          <input id="bankSearch" type="search" placeholder="搜索物品 / ID / 类别…">
          <select id="bankSort">
            <option value="qty-desc">数量：多→少</option>
            <option value="name-asc">名称：A→Z</option>
            <option value="name-desc">名称：Z→A</option>
            <option value="qty-asc">数量：少→多</option>
          </select>
          <select id="bankTag">
            <option value="all">全部类别</option>
          </select>
        </div>
      </div>
      <div class="tablewrap">
        <table id="bankTable">
          <thead><tr>
            <th>物品</th>
            <th class="num">数量</th>
            <th>类别</th>
          </tr></thead>
          <tbody></tbody>
        </table>
      </div>
      <div class="foot" id="bankFoot"></div>
    </section>
  </div>


  <div id="tab-quests" class="tab-panel">
    <div class="cards">
      <div class="card"><div class="k">主线任务</div><div class="v" id="qTotal">—</div></div>
      <div class="card"><div class="k">已完成</div><div class="v" id="qDone">—</div></div>
      <div class="card"><div class="k">进行中</div><div class="v" id="qCurrentCount">—</div></div>
      <div class="card"><div class="k">当前任务</div><div class="v" id="qCurrent">—</div></div>
    </div>

    <section>
      <div class="sec-head">
        <div>
          <h2>主线任务</h2>
          <div class="sub">MQ1–MQ17；显示任务链、目标需求、消耗与奖励。已完成任务默认折叠。</div>
        </div>
        <div class="toolbar">
          <input id="questSearch" type="search" placeholder="搜索任务 / 目标 / 材料…">
          <select id="questFilter">
            <option value="all">全部状态</option>
            <option value="current">进行中</option>
            <option value="not_started">未开始</option>
            <option value="completed">已完成</option>
          </select>
        </div>
      </div>
      <div id="questList" class="quest-list"></div>
      <div class="foot" id="questFoot"></div>
    </section>
  </div>

  <div id="tab-astrology" class="tab-panel">
    <div class="astro-layout">
      <aside class="astro-side">
        <div class="plan-side-title">星座</div>
        <div id="astroConstellations"></div>
      </aside>
      <div class="astro-content">
        <div class="plan-title">
          <h2 id="astroTitle">星座图鉴</h2>
          <span class="plan-hint" id="astroReq"></span>
        </div>
        <div class="cards">
          <div class="card"><div class="k">星座</div><div class="v" id="astroTotal">—</div></div>
          <div class="card"><div class="k">Minor Nodes</div><div class="v" id="astroMinor">—</div></div>
          <div class="card"><div class="k">Major Nodes</div><div class="v" id="astroMajor">—</div></div>
          <div class="card"><div class="k">已解锁节点</div><div class="v" id="astroUnlocked">—</div></div>
        </div>
        <div class="toolbar" style="margin: 8px 0 10px;">
          <input id="astroSearch" type="search" placeholder="搜索节点 / 效果 / 条件…">
          <select id="astroFilter">
            <option value="all">全部节点</option>
            <option value="unlocked">只看已解锁</option>
            <option value="locked">只看未解锁</option>
          </select>
        </div>
        <div id="astroNodeList" class="astro-nodes"></div>
        <div class="foot" id="astroFoot"></div>
      </div>
    </div>
  </div>

  <div id="tab-rare" class="tab-panel">
    <div class="plan-title">
      <h2>稀有物品来源</h2>
      <span class="plan-hint">种子、花种、特殊地图、非战斗技能装备、战斗掉落与光照物品来源。</span>
    </div>
    <div class="rare-layout">
      <aside class="rare-side">
        <div class="plan-side-title">稀有物品来源</div>
        <button class="rare-entry active" type="button" data-rare="overview">种子与特殊地图<small>树种 / 花种 / 地图</small></button>
        <button class="rare-entry" type="button" data-rare="combat">战斗掉落<small>技能 / 战斗装备 · 战斗等级</small></button>
        <button class="rare-entry" type="button" data-rare="light">光照物品<small>FlatLight / 全部来源</small></button>
        <div class="plan-side-title" style="margin-top:8px;">非战斗技能装备</div>
        <div id="rareSkillEntries"></div>
      </aside>
      <div>
        <div id="rarePaneOverview" class="rare-pane active">
          <div class="cards">
            <div class="card"><div class="k">树种</div><div class="v" id="rareTreeCount">—</div></div>
            <div class="card"><div class="k">花种</div><div class="v" id="rareFlowerCount">—</div></div>
            <div class="card"><div class="k">特殊地图</div><div class="v" id="rareMapCount">—</div></div>
            <div class="card"><div class="k">当前银行种子/地图</div><div class="v" id="rareStockTotal">—</div></div>
          </div>
          <div class="toolbar" style="margin: 8px 0 10px;">
            <input id="rareSearch" type="search" placeholder="搜索物品 / 来源 / 掉落…">
          </div>
          <section class="rare-section">
            <h2>树种来源</h2>
            <div id="rareTrees" class="rare-list"></div>
          </section>
          <section class="rare-section">
            <h2>花种来源</h2>
            <div id="rareFlowers" class="rare-list"></div>
          </section>
          <section class="rare-section">
            <h2>特殊地图来源</h2>
            <div id="rareMaps" class="rare-list"></div>
          </section>
          <div class="plan-note" id="rareFoot"></div>
        </div>
        <div id="rarePaneCombat" class="rare-pane">
          <div class="plan-title">
            <h2>战斗掉落</h2>
            <span class="plan-hint">按战斗等级升序；列出掉落中含未获取稀有物品的怪物，含仅能通过战斗获取的战斗装备。</span>
          </div>
          <div class="cards">
            <div class="card"><div class="k">符合条件的怪物</div><div class="v" id="rareCombatMonsterCount">—</div></div>
            <div class="card"><div class="k">涉及的未获取稀有物品</div><div class="v" id="rareCombatItemCount">—</div></div>
            <div class="card"><div class="k">最低战斗等级</div><div class="v" id="rareCombatMinLevel">—</div></div>
            <div class="card"><div class="k">最高战斗等级</div><div class="v" id="rareCombatMaxLevel">—</div></div>
          </div>
          <div class="toolbar" style="margin: 8px 0 10px;">
            <input id="rareCombatSearch" type="search" placeholder="搜索怪物 / 稀有物品 / 区域…">
          </div>
          <div class="plan-table-wrap">
            <table id="rareCombatTable">
              <thead><tr>
                <th class="num">战斗等级</th><th>怪物</th><th>出现区域 / 副本</th><th>未获取的稀有掉落</th>
              </tr></thead>
              <tbody></tbody>
            </table>
          </div>
          <div class="foot" id="rareCombatFoot"></div>
          <div class="plan-note">
            “未获取”按存档的 BankItemFound 累计获得统计判断，不是当前银行库存；已获得后消耗或种植的物品仍算已获取。
            “战斗装备”仅纳入来源只有战斗掉落/副本奖励、且没有制作、商店、偷窃、狩猎等非战斗来源的 Combat 装备。
            战斗等级按怪物姿态计算：近战 = floor(0.325×Attack + 0.325×Strength + 0.25×Defence)，
            远程 = floor(0.4875×Ranged + 0.25×Defence)，魔法 = floor(0.4875×Magic + 0.25×Defence)。
            掉率为每次击杀的稀有物品掉率。
          </div>
        </div>
        <div id="rarePaneLight" class="rare-pane">
          <div class="plan-title">
            <h2>光照物品</h2>
            <span class="plan-hint">全部带 FlatLight 加成的物品，按光照强度降序；显示全部来源。</span>
          </div>
          <div class="cards">
            <div class="card"><div class="k">光照物品</div><div class="v" id="rareLightCount">—</div></div>
            <div class="card"><div class="k status-owned">已获取</div><div class="v" id="rareLightOwned">—</div></div>
            <div class="card"><div class="k">未获取</div><div class="v" id="rareLightMissing">—</div></div>
            <div class="card"><div class="k">最高光照</div><div class="v" id="rareLightMax">—</div></div>
          </div>
          <div class="toolbar" style="margin: 8px 0 10px;">
            <input id="rareLightSearch" type="search" placeholder="搜索物品 / 槽位 / 来源…">
          </div>
          <div id="rareLightList" class="rare-list"></div>
          <div class="plan-note" id="rareLightFoot"></div>
        </div>
        <div id="rarePaneSkill" class="rare-pane">
          <div class="sec-head">
            <div>
              <h2 id="rareSkillTitle">技能装备</h2>
              <div class="sub" id="rareSkillSub"></div>
            </div>
          </div>
          <div class="toolbar" style="margin: 8px 0 10px;">
            <input id="rareEquipSearch" type="search" placeholder="搜索装备 / 加成 / 来源…">
          </div>
          <div id="rareSkillList"></div>
          <div class="plan-note" id="rareSkillFoot"></div>
        </div>
      </div>
    </div>
  </div>

  <div id="tab-planning" class="tab-panel">
    <div class="plan-layout">
      <aside class="plan-side">
        <div class="plan-side-title">升级规划</div>
        <button class="plan-entry active" type="button" data-plan="crafting">
          Crafting
          <small>当前 → 99</small>
        </button>
        <button class="plan-entry" type="button" data-plan="agility">
          Agility
          <small>快速升级 / Mark 刷取</small>
        </button>
        <button class="plan-entry" type="button" data-plan="runecrafting">
          Runecrafting
          <small>当前 → 99</small>
        </button>
        <button class="plan-entry" type="button" data-plan="herblore">
          Herblore
          <small>库存路线 / 材料充足路线</small>
        </button>
        <button class="plan-entry" type="button" data-plan="fletching">
          Fletching
          <small>弓匠 / 当前 → 99</small>
        </button>
        <button class="plan-entry" type="button" data-plan="hunting">
          Hunting
          <small>陷阱 / trapless</small>
        </button>
        <button class="plan-entry" type="button" data-plan="beastcrafting">
          Beastcrafting
          <small>综合路线 / 库存加速</small>
        </button>
        <button class="plan-entry" type="button" data-plan="smithing">
          Smithing
          <small>综合路线 / 库存加速</small>
        </button>
      </aside>
      <div class="plan-content">
        <div id="plan-crafting" class="plan-pane active">
          <div class="plan-title">
            <h2>Crafting 升级规划</h2>
            <span class="plan-hint">按当前存档库存规划；库存用尽后参考下方可持续阶段。</span>
          </div>
          <div class="cards">
            <div class="card"><div class="k">当前等级</div><div class="v" id="cpLevel">—</div></div>
            <div class="card"><div class="k">当前 XP</div><div class="v" id="cpXp">—</div></div>
            <div class="card"><div class="k">距 99 级</div><div class="v" id="cpRemain">—</div></div>
            <div class="card"><div class="k">综合路线 XP</div><div class="v" id="cpBurst">—</div></div>
            <div class="card"><div class="k">综合路线耗时</div><div class="v" id="cpBurstTime">—</div></div>
            <div class="card"><div class="k">综合路线到达</div><div class="v" id="cpReached">—</div></div>
          </div>

          <section>
            <div class="sec-head">
              <div>
                <h2>综合最优路线（计入材料获取）</h2>
                <div class="sub">按当前存档采集技能等级与基础动作时间估算；基础 XP/h 只算制作，综合 XP/h 含材料准备。两者差距就是库存可抵消的空间。</div>
              </div>
            </div>
            <div class="plan-table-wrap">
              <table id="craftingBestTable">
                <thead><tr>
                  <th>等级段</th><th>配方</th><th class="num">次数</th><th class="num">基础 XP/h</th><th class="num">材料准备时长</th><th class="num">综合 XP/h</th><th class="num">XP 合计</th><th class="num">耗时</th>
                </tr></thead>
                <tbody></tbody>
              </table>
            </div>
            <div class="foot" id="craftingBestFoot"></div>
          </section>

          <section>
            <div class="sec-head">
              <div>
                <h2>库存加速评估</h2>
                <div class="sub">只列出“直接用现有库存做”时单次 XP/h 高于综合最优的配方；不为了清库存而做低效项。</div>
              </div>
            </div>
            <div class="plan-table-wrap">
              <table id="craftingBoostTable">
                <thead><tr>
                  <th>解锁等级</th><th>配方</th><th class="num">库存可做</th><th class="num">库存 XP/h</th><th class="num">综合 XP/h</th><th class="num">预计省时</th>
                </tr></thead>
                <tbody></tbody>
              </table>
            </div>
            <div class="foot" id="craftingBoostFoot"></div>
          </section>

          <section>
            <div class="sec-head">
              <div>
                <h2>候选配方参考</h2>
                <div class="sub">按等级解锁列出常见配方；仅作对照，不代替上方综合最优路线。</div>
              </div>
            </div>
            <div class="plan-table-wrap">
              <table>
                <thead><tr>
                  <th>等级段</th><th>推荐配方</th><th>单次 XP / 耗时</th><th class="num">制作 XP/h</th><th>材料 / 来源</th>
                </tr></thead>
                <tbody>
                  <tr><td>65–73</td><td><b>BasicLargeBirdNet</b>（53）</td><td>55 / 2s</td><td class="num">99,000</td><td>MahoganyLog（WC 55）、RuniteBar（Smithing 55）、String / Rope（Crafting）；当前库存可先做一批</td></tr>
                  <tr><td>65–73</td><td><b>ElkLeather → HardElkLeather</b>（55–73）</td><td>42–336 / 2–18s</td><td class="num">55k–75.6k</td><td>Cowhide + ElkHide（Hunting WildElk 47 / Ranching）；ElkLeather 为 75.6k/h</td></tr>
                  <tr><td>73–75</td><td><b>ReinforcedLargeBirdNet</b>（73）</td><td>118 / 4s</td><td class="num">106,200</td><td>MagicLog（WC 75）、ReinforcedString（Crafting 44）、Rope（Crafting 23）、DawnsteelBar（Smithing 70）</td></tr>
                  <tr><td>75–86</td><td><b>SilverBlackOpalAmulet / Ring</b>（75，库存过渡）</td><td>288 / 267 / 12s</td><td class="num">86.4k / 80.1k</td><td>SilverBar（Smithing 18）、BlackOpal（Mining / Thieving）</td></tr>
                  <tr><td>75–86</td><td><b>GoldBlackOpalAmulet / Ring</b>（86）</td><td>358 / 333 / 14s</td><td class="num">92.1k / 85.6k</td><td>GoldBar（Smithing 38）、BlackOpal（Mining / Thieving）</td></tr>
                  <tr><td>84–86</td><td><b>BlackSpiritBox</b>（84）</td><td>201 / 4s</td><td class="num">180,900</td><td>BlackOpal、HardOakLog（WC 85）、AstralRune ×15（Runecrafting）</td></tr>
                  <tr><td>85–95</td><td><b>CaribouLeather</b>（85）→ Caribou 装备</td><td>151 / 2s</td><td class="num">271,800</td><td>Cowhide + CaribouHide ×3（Ranching Caribou 80）；装备 85–95 约 47.6k–78.3k/h</td></tr>
                  <tr><td>85–95</td><td><b>StuddedElkLeatherBody</b>（85）</td><td>624 / 22s</td><td class="num">102,109</td><td>ElkLeather ×5 + AdamantiteBar ×4（Smithing 45）</td></tr>
                  <tr><td>90–99</td><td><b>Basic / Reinforced / Fortified ToragTrap</b>（90 / 94 / 97）</td><td>267 / 298 / 373 / 2s</td><td class="num">480.6k / 536.4k / 671.4k</td><td>BloodhawkSpike（Hunting BloodHawk 78）、MagicLog / RedwoodLog、AmbervineLeaf / Duskleaf、RuniteBar / DawnsteelBar / DragoniteBar、String / Rope / FortifiedString</td></tr>
                  <tr><td>90–99</td><td><b>ToragLeather</b>（90）</td><td>160 / 2s</td><td class="num">288,000</td><td>Cowhide + ToragHide ×3（Hunting BelraTorag 90）</td></tr>
                  <tr><td>92–99</td><td><b>SandWurmLeather</b>（92）</td><td>295 / 2s</td><td class="num">531,000</td><td>Cowhide + SandWurmHide ×3（WurmHunt 副本奖励）</td></tr>
                  <tr><td>92–99</td><td><b>StormLynxLeather</b>（92）</td><td>199 / 2s</td><td class="num">358,200</td><td>Cowhide + StormLynxHide ×3（StormLynx 怪物掉落）</td></tr>
                </tbody>
              </table>
            </div>
            <div class="foot">“制作 XP/h”只按配方耗时计算；采集/狩猎/副本时间另计。75–86 BlackOpal 首饰是库存过渡，不是相对 73–75 的速率升级；材料充足时 ReinforcedLargeBirdNet（106.2k/h）更快。</div>
          </section>

          <div class="plan-note">
            规划口径：先按“材料获取 + 制作”计算综合最优路线，再检查现有库存能否让某配方超过综合最优；不会为了清空库存而优先做低效配方。
            材料按当前采集技能等级判断，使用基础动作时间，未计装备/药水/占星/精通加成；Farming/Ranching 按单个生产位估算。
          </div>
        </div>
        <div id="plan-agility" class="plan-pane">
          <div class="plan-title">
            <h2>Agility 升级规划</h2>
            <span class="plan-hint" id="apLevelHint">—</span>
          </div>
          <div class="plan-subtabs">
            <button class="plan-subtab active" type="button" data-agility-pane="level">快速升级</button>
            <button class="plan-subtab" type="button" data-agility-pane="mark">Agility Mark 刷取</button>
          </div>

          <div id="agility-pane-level" class="plan-subpane active">
            <div class="cards">
              <div class="card"><div class="k">当前等级</div><div class="v" id="agiLevel">—</div></div>
              <div class="card"><div class="k">当前 XP</div><div class="v" id="agiXp">—</div></div>
              <div class="card"><div class="k">当前最优</div><div class="v compact" id="agiBest">—</div></div>
              <div class="card"><div class="k">当前最优 XP/h</div><div class="v" id="agiBestRate">—</div></div>
              <div class="card"><div class="k">→ 99 预计耗时</div><div class="v" id="agiHours">—</div></div>
              <div class="card"><div class="k">预计到达</div><div class="v" id="agiEndLevel">—</div></div>
            </div>
            <section>
              <div class="sec-head">
                <div>
                  <h2>快速升级路线</h2>
                  <div class="sub">每小时重算最优 path，技术等级随训练成长；成功率含失败重来。</div>
                </div>
              </div>
              <div class="plan-table-wrap">
                <table id="agilityRouteTable">
                  <thead><tr>
                    <th>等级段</th><th>Course</th><th>Path</th><th class="num">成功率</th><th class="num">一圈</th><th class="num">XP/圈</th><th class="num">XP/h</th><th class="num">本段 XP</th><th class="num">耗时</th>
                  </tr></thead>
                  <tbody></tbody>
                </table>
              </div>
              <div class="foot" id="agilityFoot"></div>
            </section>
            <section>
              <div class="sec-head">
                <div>
                  <h2>当前技术等级</h2>
                  <div class="sub">技术等级影响障碍成功率；上限 40。</div>
                </div>
              </div>
              <div class="plan-table-wrap">
                <table id="agilityTechTable">
                  <thead><tr><th>技术</th><th>等级</th><th class="num">当前 XP</th><th>上限</th></tr></thead>
                  <tbody></tbody>
                </table>
              </div>
              <div class="foot" id="agilityTechFoot"></div>
            </section>
            <div class="plan-note">
              未建模：Evading 的 −8% interval、Rappelling 的 +10% 跳障碍、shortcut 材料、Agility Marks 商店、占星/宠物全局加成。
              任务地点（如 MQ17 的 Sinew Chasm）与 Arena/占星地点未纳入默认路线。
            </div>
          </div>

          <div id="agility-pane-mark" class="plan-subpane">
          <div class="cards">
            <div class="card"><div class="k">最快路径</div><div class="v compact" id="apBest">—</div></div>
            <div class="card"><div class="k">期望 Marks/h</div><div class="v" id="apMarksRate">—</div></div>
            <div class="card"><div class="k">每圈期望 Marks</div><div class="v" id="apMarksLap">—</div></div>
            <div class="card"><div class="k">期望单圈耗时</div><div class="v" id="apLapTime">—</div></div>
            <div class="card"><div class="k">整圈完成率</div><div class="v" id="apSuccess">—</div></div>
            <div class="card"><div class="k">当前 Agility Marks</div><div class="v" id="apOwned">—</div></div>
          </div>

          <section>
            <div class="sec-head">
              <div>
                <h2>当前可刷路径榜</h2>
                <div class="sub">按期望 Agility Marks/h 降序；仅列当前 Agility 等级可进入的训练场路径。</div>
              </div>
            </div>
            <div class="plan-table-wrap">
              <table id="agilityMarkTable">
                <thead><tr>
                  <th>#</th><th>课程 / 路径</th><th class="num">期望 Marks/h</th><th class="num">每圈期望</th><th>单圈掉落</th><th class="num">期望单圈耗时</th><th class="num">整圈完成率</th><th class="num">Agility XP/h</th>
                </tr></thead>
                <tbody></tbody>
              </table>
            </div>
            <div class="foot" id="agilityMarkFoot"></div>
          </section>

          <section>
            <div class="sec-head">
              <div>
                <h2>当前技术等级</h2>
                <div class="sub">技术等级决定各障碍成功率；耗时与掉落均已按当前技术等级折算。</div>
              </div>
            </div>
            <div class="plan-pad"><div class="chain" id="agilityTech"></div></div>
          </section>

          <div class="plan-note">
            口径：Marks 在完成整条 path 时按“数量 × 概率”结算，失败重来的一圈不产出；期望 Marks/h = 每圈期望 × 完成圈数/h。
            单圈耗时包含失败重来，完成率是当前技术等级下整条 path 的成功率。未计装备/药水/占星/宠物等全局加成；
            Arena、Unique Trails、Night Sprints、任务地点等特殊地点需要额外条件，未计入当前榜单。
          </div>
          </div>
        </div>

        <div id="plan-runecrafting" class="plan-pane">
          <div class="plan-title">
            <h2>Runecrafting 升级规划</h2>
            <span class="plan-hint">与 Crafting 相同口径：先算材料获取 + 制作综合最优，再看库存能否加速。</span>
          </div>
          <div class="cards">
            <div class="card"><div class="k">当前等级</div><div class="v" id="rcLevel">—</div></div>
            <div class="card"><div class="k">当前 XP</div><div class="v" id="rcXp">—</div></div>
            <div class="card"><div class="k">距 99 级</div><div class="v" id="rcRemain">—</div></div>
            <div class="card"><div class="k">综合路线 XP</div><div class="v" id="rcBurst">—</div></div>
            <div class="card"><div class="k">综合路线耗时</div><div class="v" id="rcBurstTime">—</div></div>
            <div class="card"><div class="k">综合路线到达</div><div class="v" id="rcReached">—</div></div>
          </div>

          <section>
            <div class="sec-head">
              <div>
                <h2>综合最优路线（计入材料获取）</h2>
                <div class="sub">基础 XP/h 只算符文制作；材料准备时长包含符文/精华/宝珠/装备材料的获取。两者差距即库存可抵消空间。</div>
              </div>
            </div>
            <div class="plan-table-wrap">
              <table id="runecraftingBestTable">
                <thead><tr>
                  <th>等级段</th><th>配方</th><th class="num">次数</th><th class="num">基础 XP/h</th><th class="num">材料准备时长</th><th class="num">综合 XP/h</th><th class="num">XP 合计</th><th class="num">耗时</th>
                </tr></thead>
                <tbody></tbody>
              </table>
            </div>
            <div class="foot" id="runecraftingBestFoot"></div>
          </section>

          <section>
            <div class="sec-head">
              <div>
                <h2>库存加速评估</h2>
                <div class="sub">只列出直接用现有库存做时，单次 XP/h 高于综合最优的配方；不以清库存为目标。</div>
              </div>
            </div>
            <div class="plan-table-wrap">
              <table id="runecraftingBoostTable">
                <thead><tr>
                  <th>解锁等级</th><th>配方</th><th class="num">库存可做</th><th class="num">库存 XP/h</th><th class="num">综合 XP/h</th><th class="num">预计省时</th>
                </tr></thead>
                <tbody></tbody>
              </table>
            </div>
            <div class="foot" id="runecraftingBoostFoot"></div>
          </section>

          <section>
            <div class="sec-head">
              <div>
                <h2>Mastery Guild：达到下一目标</h2>
                <div class="sub">下一目标点数按 MasteryGuildRank 门槛与 Task 总点数动态计算；同时纳入符文累计获取（ItemStatistic）和装备/配方制作（ArtisanCreateRecipe / GoalCategory）任务，按累计阈值选择最快组合。</div>
              </div>
            </div>
            <div class="cards">
              <div class="card"><div class="k">当前 Mastery 点数</div><div class="v" id="rcMasteryCurrent">—</div></div>
              <div class="card"><div class="k">下一目标</div><div class="v" id="rcMasteryTarget">—</div></div>
              <div class="card"><div class="k">还差</div><div class="v" id="rcMasteryNeed">—</div></div>
              <div class="card"><div class="k">预计耗时</div><div class="v" id="rcMasteryTime">—</div></div>
            </div>
            <div class="plan-table-wrap">
              <table id="runecraftingMasteryTable">
                <thead><tr>
                  <th>物品 / 配方目标</th><th class="num">任务进度（累计获得）</th><th class="num">银行库存</th><th class="num">目标阈值</th><th class="num">可获得点数</th><th class="num">预计耗时</th><th>任务</th>
                </tr></thead>
                <tbody></tbody>
              </table>
            </div>
            <div class="foot" id="runecraftingMasteryFoot"></div>
          </section>

          <div class="plan-note">
            口径：材料按当前采集技能等级可获取的最高档递归计算；使用基础动作时间，未计装备/药水/占星/精通加成。
            Runecrafting 的 MasteryGuild rank 门槛配方默认未纳入；任务/特殊地点配方同样未纳入。
          </div>
        </div>
        <div id="plan-herblore" class="plan-pane">
          <div class="plan-title">
            <h2>Herblore 升级规划</h2>
            <span class="plan-hint">库存路线使用当前银行；材料充足路线只看配方速度。</span>
          </div>
          <div class="cards">
            <div class="card"><div class="k">当前等级</div><div class="v" id="hbLevel">—</div></div>
            <div class="card"><div class="k">当前 XP</div><div class="v" id="hbXp">—</div></div>
            <div class="card"><div class="k">距 99 级</div><div class="v" id="hbRemain">—</div></div>
            <div class="card"><div class="k">库存路线到达</div><div class="v" id="hbStockReached">—</div></div>
            <div class="card"><div class="k">库存路线耗时</div><div class="v" id="hbStockTime">—</div></div>
            <div class="card"><div class="k">材料充足路线耗时</div><div class="v" id="hbTheoryTime">—</div></div>
          </div>

          <section>
            <div class="sec-head">
              <div>
                <h2>当前库存路线</h2>
                <div class="sub">使用当前库存、金币补 Pack of Vials 与现磨骨粉；按 XP/灌装贪心选择已解锁配方，材料用尽处停止。</div>
              </div>
            </div>
            <div class="plan-table-wrap">
              <table id="herbloreStockTable">
                <thead><tr>
                  <th>等级段</th><th>配方</th><th class="num">灌装</th><th class="num">XP/灌</th><th class="num">本段 XP/h</th><th class="num">补瓶/磨骨</th><th class="num">本段 XP</th><th class="num">耗时</th>
                </tr></thead>
                <tbody></tbody>
              </table>
            </div>
            <div class="foot" id="herbloreStockFoot"></div>
          </section>

          <section>
            <div class="sec-head">
              <div>
                <h2>材料充足时的路线（仅计酿造）</h2>
                <div class="sub">忽略库存与材料采集时间，按当前解锁条件模拟；用于确定材料补齐后优先做什么。</div>
              </div>
            </div>
            <div class="plan-table-wrap">
              <table id="herbloreTheoryTable">
                <thead><tr>
                  <th>等级段</th><th>配方</th><th class="num">灌装</th><th class="num">XP/灌</th><th class="num">XP/h</th><th class="num">本段 XP</th><th class="num">耗时</th>
                </tr></thead>
                <tbody></tbody>
              </table>
            </div>
            <div class="foot" id="herbloreTheoryFoot"></div>
          </section>

          <section>
            <div class="sec-head">
              <div>
                <h2>当前已解锁配方</h2>
                <div class="sub">已满足等级、累计获得统计与已购研究；按 XP/h 排序，显示前 20。</div>
              </div>
            </div>
            <div class="plan-table-wrap">
              <table id="herbloreRecipeTable">
                <thead><tr>
                  <th>Lv</th><th>配方</th><th class="num">XP/灌</th><th class="num">秒/灌</th><th class="num">XP/h</th><th class="num">库存可灌装</th><th>材料</th>
                </tr></thead>
                <tbody></tbody>
              </table>
            </div>
            <div class="foot" id="herbloreRecipeFoot"></div>
          </section>

          <div class="plan-note">
            口径：每次灌装结算一次 BaseExperience；每批最多 10 次灌装，所以每次灌装摊时 = (Preparing + Heating + Stirring + 10 × Bottling) / 10。
            库存路线会按需用金币补 Pack of Vials（每批 20 包、10 金、8 秒），并把 BigBone / Bone / LargeBone 磨成 CrushedBone；
            未计入装备、药水、占星、精通等全局加成。配方解锁同时检查 Herblore 等级、累计获得统计与已购买研究。
          </div>
        </div>
        <div id="plan-fletching" class="plan-pane">
          <div class="plan-title">
            <h2>Fletching（弓匠）升级规划</h2>
            <span class="plan-hint">与 Crafting 相同口径：先算材料获取 + 制作综合最优，再看库存能否加速。</span>
          </div>
          <div class="cards">
            <div class="card"><div class="k">当前等级</div><div class="v" id="flLevel">—</div></div>
            <div class="card"><div class="k">当前 XP</div><div class="v" id="flXp">—</div></div>
            <div class="card"><div class="k">距 99 级</div><div class="v" id="flRemain">—</div></div>
            <div class="card"><div class="k">综合路线 XP</div><div class="v" id="flBurst">—</div></div>
            <div class="card"><div class="k">综合路线耗时</div><div class="v" id="flBurstTime">—</div></div>
            <div class="card"><div class="k">综合路线到达</div><div class="v" id="flReached">—</div></div>
          </div>

          <section>
            <div class="sec-head">
              <div>
                <h2>综合最优路线（计入材料获取）</h2>
                <div class="sub">按当前存档技能等级与基础动作时间估算；基础 XP/h 只算制作，综合 XP/h 含材料获取。连续同配方阶段已合并。</div>
              </div>
            </div>
            <div class="plan-table-wrap">
              <table id="fletchingBestTable">
                <thead><tr>
                  <th>等级段</th><th>配方</th><th class="num">次数</th><th class="num">基础 XP/h</th><th class="num">材料准备/次</th><th class="num">综合 XP/h</th><th class="num">XP 合计</th><th class="num">耗时</th>
                </tr></thead>
                <tbody></tbody>
              </table>
            </div>
            <div class="foot" id="fletchingBestFoot"></div>
          </section>

          <section>
            <div class="sec-head">
              <div>
                <h2>库存加速评估</h2>
                <div class="sub">只列出直接用现有库存做时，单次综合 XP/h 高于综合最优的配方；不以清库存为目标。</div>
              </div>
            </div>
            <div class="plan-table-wrap">
              <table id="fletchingBoostTable">
                <thead><tr>
                  <th>解锁等级</th><th>配方</th><th class="num">库存可做</th><th class="num">库存 XP/h</th><th class="num">综合 XP/h</th><th class="num">预计省时</th>
                </tr></thead>
                <tbody></tbody>
              </table>
            </div>
            <div class="foot" id="fletchingBoostFoot"></div>
          </section>

          <div class="plan-note">
            口径：Fletching（弓匠）配方覆盖弓、弩、箭、弩箭、标枪、长矛、回旋镖等；材料按当前采集技能等级可获取的最高档递归计算，使用基础动作时间，未计装备、药水、占星、精通加成。
            综合 XP/h 已含材料获取；库存加速只评估现有库存能直接做的配方。
          </div>
        </div>
        <div id="plan-hunting" class="plan-pane">
          <div class="plan-title">
            <h2>Hunting 升级规划</h2>
            <span class="plan-hint">同时比较常规陷阱与 trapless hunting；trapless 满足 Hunting / Strength / Agility 技巧要求后无陷阱消耗。</span>
          </div>
          <div class="cards">
            <div class="card"><div class="k">当前等级</div><div class="v" id="hunLevel">—</div></div>
            <div class="card"><div class="k">当前 XP</div><div class="v" id="hunXp">—</div></div>
            <div class="card"><div class="k">当前最优方式</div><div class="v compact" id="hunBest">—</div></div>
            <div class="card"><div class="k">当前最优 XP/h</div><div class="v" id="hunBestRate">—</div></div>
            <div class="card"><div class="k">常规陷阱最优 XP/h</div><div class="v" id="hunTrapBest">—</div></div>
            <div class="card"><div class="k">trapless 最优 XP/h</div><div class="v compact" id="hunTraplessBest">—</div></div>
            <div class="card"><div class="k">路线到 99 耗时</div><div class="v" id="hunHours">—</div></div>
          </div>

          <section>
            <div class="sec-head">
              <div>
                <h2>升级路线（含 trapless）</h2>
                <div class="sub">逐级选择当前可用最高 XP/h 的动物与方式；连续相同方式会合并。常规陷阱按基础陷阱估算，trapless 无陷阱消耗。</div>
              </div>
            </div>
            <div class="plan-table-wrap">
              <table id="huntingRouteTable">
                <thead><tr>
                  <th>等级段</th><th>动物</th><th>方式</th><th class="num">期望尝试</th><th class="num">陷阱消耗/次</th><th class="num">XP/h</th><th class="num">阶段 XP 合计</th><th class="num">耗时</th>
                </tr></thead>
                <tbody></tbody>
              </table>
            </div>
            <div class="foot" id="huntingRouteFoot"></div>
          </section>

          <section>
            <div class="sec-head">
              <div>
                <h2>动物与 trapless 对比</h2>
                <div class="sub">常规陷阱 XP/h、trapless 理论 XP/h 与解锁要求；未满足 trapless 要求时显示限制条件。</div>
              </div>
            </div>
            <div class="plan-table-wrap">
              <table id="huntingAnimalsTable">
                <thead><tr>
                  <th>解锁等级</th><th>动物</th><th class="num">每次 XP</th><th class="num">陷阱 XP/h</th><th class="num">陷阱消耗/次</th><th class="num">trapless XP/h</th><th>trapless 状态 / 要求</th>
                </tr></thead>
                <tbody></tbody>
              </table>
            </div>
            <div class="foot" id="huntingAnimalsFoot"></div>
          </section>

          <div class="plan-note">
            口径：调查按 4s 间隔、50% 发现踪迹、第三次必出，期望 1.75 次；追踪用平均步数与平均间隔；捕获失败后按最小追踪步数重追。
            常规陷阱使用对应 TrapType 的基础陷阱（默认每次失败 +2% 成功率）；trapless 使用动物 BaseTrapSuccessChance + TraplessBonuses，不消耗陷阱且不累计失败加成。
            未计装备、诱饵、药水、占星、Mastery Guild 加成；trapless 的 Agility 技巧要求按当前存档技巧等级判断。
            任务专属动物（Quests / QuestSaltInTheWind，或需要 QuestStepActive）已排除。路线表中的「阶段 XP 合计」是该等级段累计经验，不是单次捕获经验。
          </div>
        </div>
        <div id="plan-beastcrafting" class="plan-pane">
          <div class="plan-title">
            <h2>Beastcrafting 升级规划</h2>
            <span class="plan-hint">与 Crafting 相同口径：先算材料获取 + 制作综合最优，再看当前库存能否加速。</span>
          </div>
          <div class="cards">
            <div class="card"><div class="k">当前等级</div><div class="v" id="bcLevel">—</div></div>
            <div class="card"><div class="k">当前 XP</div><div class="v" id="bcXp">—</div></div>
            <div class="card"><div class="k">距 99 级</div><div class="v" id="bcRemain">—</div></div>
            <div class="card"><div class="k">综合路线 XP</div><div class="v" id="bcBurst">—</div></div>
            <div class="card"><div class="k">综合路线耗时</div><div class="v" id="bcBurstTime">—</div></div>
            <div class="card"><div class="k">综合路线到达</div><div class="v" id="bcReached">—</div></div>
          </div>

          <section>
            <div class="sec-head">
              <div>
                <h2>综合最优路线（计入材料获取）</h2>
                <div class="sub">按当前存档技能等级与基础动作时间估算；基础 XP/h 只算制作，综合 XP/h 含材料获取。连续同配方阶段已合并。</div>
              </div>
            </div>
            <div class="plan-table-wrap">
              <table id="beastcraftingBestTable">
                <thead><tr>
                  <th>等级段</th><th>配方</th><th class="num">次数</th><th class="num">基础 XP/h</th><th class="num">材料准备/次</th><th class="num">综合 XP/h</th><th class="num">XP 合计</th><th class="num">耗时</th>
                </tr></thead>
                <tbody></tbody>
              </table>
            </div>
            <div class="foot" id="beastcraftingBestFoot"></div>
          </section>

          <section>
            <div class="sec-head">
              <div>
                <h2>库存加速评估</h2>
                <div class="sub">只列出直接用现有库存做时，单次综合 XP/h 高于综合最优的配方；不以清库存为目标。</div>
              </div>
            </div>
            <div class="plan-table-wrap">
              <table id="beastcraftingBoostTable">
                <thead><tr>
                  <th>解锁等级</th><th>配方</th><th class="num">库存可做</th><th class="num">库存 XP/h</th><th class="num">综合 XP/h</th><th class="num">预计省时</th>
                </tr></thead>
                <tbody></tbody>
              </table>
            </div>
            <div class="foot" id="beastcraftingBoostFoot"></div>
          </section>

          <div class="plan-note">
            口径：Beastcrafting 配方来自 EntityConfig.MelvorBase:Beastcrafting.Recipes；材料按当前采集/制作技能等级递归估算可获得时间，使用基础动作时间，未计装备、药水、占星、精通加成。
            综合 XP/h 已含材料获取；库存加速只评估现有库存能直接做的配方。
          </div>
        </div>
        <div id="plan-smithing" class="plan-pane">
          <div class="plan-title">
            <h2>Smithing 升级规划</h2>
            <span class="plan-hint">与 Crafting 相同口径：先算材料获取 + 制作综合最优，再看当前库存能否加速。</span>
          </div>
          <div class="cards">
            <div class="card"><div class="k">当前等级</div><div class="v" id="smLevel">—</div></div>
            <div class="card"><div class="k">当前 XP</div><div class="v" id="smXp">—</div></div>
            <div class="card"><div class="k">距 99 级</div><div class="v" id="smRemain">—</div></div>
            <div class="card"><div class="k">综合路线 XP</div><div class="v" id="smBurst">—</div></div>
            <div class="card"><div class="k">综合路线耗时</div><div class="v" id="smBurstTime">—</div></div>
            <div class="card"><div class="k">综合路线到达</div><div class="v" id="smReached">—</div></div>
          </div>

          <section>
            <div class="sec-head">
              <div>
                <h2>综合最优路线（计入材料获取）</h2>
                <div class="sub">按当前存档技能等级与基础动作时间估算；基础 XP/h 只算制作，综合 XP/h 含材料获取（含矿石/煤等）。连续同配方阶段已合并。</div>
              </div>
            </div>
            <div class="plan-table-wrap">
              <table id="smithingBestTable">
                <thead><tr>
                  <th>等级段</th><th>配方</th><th class="num">次数</th><th class="num">基础 XP/h</th><th class="num">材料准备/次</th><th class="num">综合 XP/h</th><th class="num">XP 合计</th><th class="num">耗时</th>
                </tr></thead>
                <tbody></tbody>
              </table>
            </div>
            <div class="foot" id="smithingBestFoot"></div>
          </section>

          <section>
            <div class="sec-head">
              <div>
                <h2>库存加速评估</h2>
                <div class="sub">只列出直接用现有库存做时，单次综合 XP/h 高于综合最优的配方；不以清库存为目标。</div>
              </div>
            </div>
            <div class="plan-table-wrap">
              <table id="smithingBoostTable">
                <thead><tr>
                  <th>解锁等级</th><th>配方</th><th class="num">库存可做</th><th class="num">库存 XP/h</th><th class="num">综合 XP/h</th><th class="num">预计省时</th>
                </tr></thead>
                <tbody></tbody>
              </table>
            </div>
            <div class="foot" id="smithingBoostFoot"></div>
          </section>

          <div class="plan-note">
            口径：Smithing 配方来自 EntityConfig.MelvorBase:Smithing.Recipes；材料按当前采集/制作技能等级递归估算可获得时间，使用基础动作时间，未计装备、药水、占星、精通加成。
            综合 XP/h 已含材料获取；库存加速只评估现有库存能直接做的配方。
          </div>
        </div>
      </div>
    </div>
  </div>

  <div id="tab-mastery" class="tab-panel">
    <div class="plan-title">
      <h2>专精规划</h2>
      <span class="plan-hint">Mastery Guild 节点与最快推进路线；覆盖全部 25 个技能（含战斗）。</span>
    </div>
    <div id="masteryGroupTabs" class="plan-subtabs mastery-group-tabs"></div>
    <div id="masterySkillTabs" class="plan-subtabs mastery-tabs"></div>
    <div id="masterySkillPanes"></div>
    <div class="plan-note">
      节点门槛使用当前存档的任务总点数与 ceil(总点数 × 百分比) 计算；当前点数、任务进度来自 MasteryGuild 实际任务状态。
      采集三技能（Woodcutting / Fishing / Mining）使用事件贪心并模拟等级解锁、专精阶级加成与多任务并行；其余技能使用逐项估算。
      战斗技能使用当前存档装备与等级逐项估算，并过滤当前未解锁区域/地下城和任务专属区域/地下城；地下城敌人按完整跑本轮次折算。灰色“存在阻塞”节点表示至少有一个任务缺少前置、未解锁或装备不足；节点会列出前几项阻塞任务，并可展开阻塞任务详情与理论参考。
      所有时间均为期望值估算；未计未来换装、购买商店升级、调整占星、临时任务动作与游戏机制演出。
    </div>
  </div>

  <div id="tab-shop" class="tab-panel">
    <div class="shop-head">
      <div>
        <h2 style="margin:0 0 4px;font-size:19px;">Shop 升级</h2>
        <div class="sub">勾选 = 已购买；基础工具（Axe/Pickaxe/FishingRod）按同阶 Head/Reel 推导；取消勾选会自动计入缺失材料。</div>
      </div>
    </div>

    <div class="cards">
    <div class="card"><div class="k">升级项</div><div class="v" id="statTotal">—</div></div>
    <div class="card"><div class="k">已勾选 / 已购买</div><div class="v" id="statBought">—</div></div>
    <div class="card warn"><div class="k">未勾选 / 缺失</div><div class="v" id="statMissing">—</div></div>
    <div class="card"><div class="k">缺失材料</div><div class="v" id="statMats">—</div></div>
    <div class="card"><div class="k">缺失 GP</div><div class="v" id="statGP">—</div></div>
    <div class="card"><div class="k">缺失 Slayer Coins</div><div class="v" id="statSC">—</div></div>
  </div>

  <section>
    <div class="sec-head">
      <div>
        <h2>升级项</h2>
        <div class="sub">已购买的会预先勾选，可手动改；未勾选项会计入下方缺失材料。</div>
      </div>
      <div class="toolbar">
        <input id="search" type="search" placeholder="搜索升级 / 前置 / 材料…">
        <select id="catFilter">
          <option value="all">全部类别</option>
        </select>
        <select id="filter">
          <option value="all">全部状态</option>
          <option value="missing">只看未购买</option>
          <option value="bought">只看已购买</option>
        </select>
      </div>
    </div>
    <div class="tablewrap">
      <table id="upgradeTable">
        <thead><tr>
          <th class="cb">已购</th>
          <th>类别</th>
          <th>升级描述</th>
          <th>前置需求</th>
          <th>消耗材料</th>
        </tr></thead>
        <tbody></tbody>
      </table>
    </div>
    <div class="foot" id="tableFoot"></div>
  </section>

  <section>
    <div class="sec-head">
      <div>
        <h2>缺失材料</h2>
        <div class="sub">按“主要获取技能等级”升序；同材料多来源时在下方列出备选，不按数量。</div>
      </div>
      <div class="toolbar">
        <label class="flexline muted"><input id="onlyGap" type="checkbox"> 只看银行不足</label>
      </div>
    </div>
    <div class="tablewrap">
      <table id="matTable">
        <thead><tr>
          <th>材料</th>
          <th>来源等级</th>
          <th class="num">需求</th>
          <th class="num">银行现有</th>
          <th class="num">缺口</th>
        </tr></thead>
        <tbody></tbody>
      </table>
    </div>
    <div class="foot" id="matFoot"></div>
  </section>

  <div class="note">
    口径：仅统计一次性永久升级；排除可重复购买的 resource/item，以及 AgilityMark 套装/手套、Arena 奖励、QuestRewards、Slayer 补给等装备/外观/任务奖励类商店。
    “来源等级”指获取该材料本身的主要技能等级（如 SteelBar → Smithing 25）；同一材料有多个获取方式时会在下方列出备选。
    不折算矿石/原木，直接按商店扣除的材料统计。
  </div>
  </div>
</div>

<script>
const DATA = __DATA__;
const BANK = __BANK__;
const MATMETA = __MATMETA__;
const META = __META__;
const SKILLS = __SKILLS__;
const BANK_ITEMS = __BANKITEMS__;
const XP_CURVE = __CURVE__;
const QUESTS = __QUESTS__;
const CRAFTING_PLAN = __CRAFTING__;
const AGILITY_PLAN = __AGILITY__;
const RUNECRAFTING_PLAN = __RUNECRAFTING__;
const HERBLORE_PLAN = __HERBLORE__;
const FLETCHING_PLAN = __FLETCHING__;
const HUNTING_PLAN = __HUNTING__;
const BEASTCRAFTING_PLAN = __BEASTCRAFTING__;
const SMITHING_PLAN = __SMITHING__;
const ASTROLOGY = __ASTROLOGY__;
const RARE_ITEMS = __RAREITEMS__;
const MASTERY_PLAN = __MASTERY__;
const STORAGE_KEY = "melvor2helper_shop_v1_0_1";
const TAB_KEY = "melvor2helper_tab";
const SHOP_CAT_KEY = "melvor2helper_shop_cat";
const PLAN_ENTRY_KEY = "melvor2helper_plan_entry";
const AGILITY_SUBTAB_KEY = "melvor2helper_agility_subtab";
const MASTERY_SKILL_KEY = "melvor2helper_mastery_skill";
const MASTERY_GROUP_KEY = "melvor2helper_mastery_group";
const MASTERY_GROUPS = [
  { key: "gather", label: "采集", skills: ["Woodcutting", "Fishing", "Mining", "Hunting", "Thieving"] },
  { key: "artisan", label: "制作", skills: ["Firemaking", "Cooking", "Smithing", "Fletching", "Crafting", "Runecrafting", "Herblore", "Beastcrafting"] },
  { key: "support", label: "支援", skills: ["Astrology", "Agility", "Farming", "Ranching"] },
  { key: "combat", label: "战斗", skills: ["Attack", "Strength", "Defence", "Hitpoints", "Ranged", "Magic", "Prayer", "Slayer"] },
];

const $ = (s) => document.querySelector(s);
const fmt = (n) => Number(n || 0).toLocaleString("en-US");
const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
}[c]));

const initial = Object.fromEntries(DATA.map(r => [r.id, !!r.purchased]));
let state = Object.assign({}, initial);
try {
  const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
  if (saved && typeof saved === "object") {
    for (const id of Object.keys(state)) if (id in saved) state[id] = !!saved[id];
  }
} catch (e) {}

function saveState() {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); } catch (e) {}
}

function costHtml(r) {
  const out = [];
  for (const [name, q] of r.costsItems) out.push(`<span class="pill cost">${esc(name)} ×${fmt(q)}</span>`);
  for (const [name, q] of r.costsCur) out.push(`<span class="pill cost">${esc(name)} ×${fmt(q)}</span>`);
  return out.length ? out.join("") : '<span class="muted">—</span>';
}

function reqHtml(r) {
  if (!r.reqs.length) return '<span class="muted">无</span>';
  let html = r.reqs.map(x => `<span class="pill req">${esc(x)}</span>`).join("");
  const missingPre = r.prereqIds.filter(id => !state[id]);
  if (state[r.id] && missingPre.length) {
    html += `<span class="pill warn">前置未勾选：${missingPre.map(esc).join(", ")}</span>`;
  }
  return html;
}

function rowSearch(r) {
  return [r.id, r.name, r.desc, r.reqText, r.category, r.cat, r.group,
    ...r.costsItems.map(x => x[0]), ...r.costsCur.map(x => x[0])].join(" ").toLowerCase();
}

function buildTable() {
  const tbody = $("#upgradeTable tbody");
  tbody.innerHTML = DATA.map((r, idx) => {
    const checked = state[r.id] ? "checked" : "";
    return `<tr data-id="${esc(r.id)}" data-cat="${esc(r.cat)}" data-search="${esc(rowSearch(r))}" class="${state[r.id] ? "purchased" : ""}">
      <td class="cb"><input type="checkbox" data-id="${esc(r.id)}" ${checked}></td>
      <td class="catcell"><span class="cat">${esc(r.cat)}</span></td>
      <td>
        <div class="name">${esc(r.name)}</div>
        ${r.desc ? `<div class="desc">${esc(r.desc)}</div>` : ""}
        <div class="meta">${esc(r.group)}${r.level ? ` · Lv ${r.level}` : ""} · <span class="idtag">${esc(r.id)}</span></div>
      </td>
      <td>${reqHtml(r)}</td>
      <td>${costHtml(r)}</td>
    </tr>`;
  }).join("");

  tbody.addEventListener("change", (ev) => {
    const cb = ev.target.closest('input[type="checkbox"][data-id]');
    if (!cb) return;
    const id = cb.dataset.id;
    state[id] = cb.checked;
    const tr = cb.closest("tr");
    tr.classList.toggle("purchased", cb.checked);
    // 所有行的前置警告都可能变化（勾选/取消前置会影响依赖项）
    for (const r of DATA) {
      const row = document.querySelector(`#upgradeTable tr[data-id="${CSS.escape(r.id)}"]`);
      if (row) row.children[3].innerHTML = reqHtml(r);
    }
    saveState();
    applyFilter();
    renderSummary();
    renderMaterials();
  });
}

function applyFilter() {
  const q = ($("#search").value || "").trim().toLowerCase();
  const mode = $("#filter").value;
  const cat = $("#catFilter").value;
  let visible = 0;
  document.querySelectorAll("#upgradeTable tbody tr").forEach(tr => {
    const id = tr.dataset.id;
    const bought = !!state[id];
    const modeOk = mode === "all" || (mode === "missing" && !bought) || (mode === "bought" && bought);
    const catOk = cat === "all" || tr.dataset.cat === cat;
    const qOk = !q || (tr.dataset.search || "").includes(q);
    const show = modeOk && catOk && qOk;
    tr.classList.toggle("hidden", !show);
    if (show) visible++;
  });
  $("#tableFoot").textContent = `显示 ${visible} / ${DATA.length} 项`;
}

function totals() {
  let gp = 0, sc = 0, pieces = 0, missing = 0, bought = 0;
  const mats = {};
  for (const r of DATA) {
    if (state[r.id]) { bought++; continue; }
    missing++;
    for (const [name, q] of r.costsItems) {
      if (!mats[name]) mats[name] = { qty: 0, levels: new Set(), sources: [] };
      mats[name].qty += q;
      mats[name].levels.add(r.level || 0);
      mats[name].sources.push({ name: r.name, level: r.level || 0 });
      pieces += q;
    }
    for (const [name, q] of r.costsCur) {
      if (name === "GP") gp += q;
      else if (name === "Slayer Coins") sc += q;
    }
  }
  return { gp, sc, pieces, missing, bought, mats };
}

function renderSummary() {
  const t = totals();
  $("#statTotal").textContent = fmt(DATA.length);
  $("#statBought").textContent = fmt(t.bought);
  $("#statMissing").textContent = fmt(t.missing);
  $("#statMats").textContent = `${fmt(Object.keys(t.mats).length)} 种 / ${fmt(t.pieces)} 件`;
  $("#statGP").textContent = fmt(t.gp);
  $("#statSC").textContent = fmt(t.sc);
}

function sourceCell(name) {
  const m = MATMETA[name] || { primary: null, alts: [], monster: false, shop: false };
  const main = m.primary ? `${esc(m.primary.skill)} Lv ${m.primary.level}` : (m.monster ? "怪物掉落" : (m.shop ? "商店" : "—"));
  const alts = [];
  for (const a of m.alts) alts.push(`${a.skill} Lv ${a.level}`);
  if (m.primary && m.monster) alts.push("怪物掉落");
  if (m.primary && m.shop) alts.push("商店");
  const altText = alts.length ? `<div class="srcalts">另：${alts.map(esc).join(" / ")}</div>` : "";
  return `<div class="srcmain">${main}</div>${altText}`;
}

function renderMaterials() {
  const t = totals();
  const rows = Object.entries(t.mats).map(([name, m]) => {
    const meta = MATMETA[name] || { primary: null, alts: [], monster: false, shop: false };
    const minLevel = meta.primary ? meta.primary.level : Number.POSITIVE_INFINITY;
    const bank = Number(BANK[name] || 0);
    const gap = Math.max(0, m.qty - bank);
    const full = [];
    if (meta.primary) full.push(`${meta.primary.skill} Lv ${meta.primary.level}`);
    for (const a of meta.alts) full.push(`${a.skill} Lv ${a.level}`);
    if (meta.monster) full.push("怪物掉落");
    if (meta.shop) full.push("商店");
    return { name, m, minLevel, bank, gap, full: full.join(" / ") };
  });
  rows.sort((a, b) => (a.minLevel === b.minLevel ? 0 : (a.minLevel < b.minLevel ? -1 : 1)) || a.name.localeCompare(b.name));

  const onlyGap = $("#onlyGap").checked;
  const shown = rows.filter(r => !onlyGap || r.gap > 0);
  const tbody = $("#matTable tbody");
  tbody.innerHTML = shown.map(r => {
    return `<tr>
      <td class="name" title="${esc(r.full)}">${esc(r.name)}</td>
      <td class="lvl" title="${esc(r.full)}">${sourceCell(r.name)}</td>
      <td class="num">${fmt(r.m.qty)}</td>
      <td class="num muted">${fmt(r.bank)}</td>
      <td class="num ${r.gap ? "missing" : "muted"}">${fmt(r.gap)}</td>
    </tr>`;
  }).join("");

  const totalGap = rows.reduce((a, r) => a + r.gap, 0);
  $("#matFoot").innerHTML = `显示 ${shown.length} / ${rows.length} 种 · 需求 ${fmt(t.pieces)} 件 · 银行缺口 ${fmt(totalGap)} 件 · GP ${fmt(t.gp)} · Slayer Coins ${fmt(t.sc)}`;
}

function buildCategoryFilter() {
  const sel = $("#catFilter");
  const seen = [];
  for (const r of DATA) if (!seen.includes(r.cat)) seen.push(r.cat);
  for (const c of seen) {
    const opt = document.createElement("option");
    opt.value = c;
    opt.textContent = c;
    sel.appendChild(opt);
  }
  try {
    const saved = localStorage.getItem(SHOP_CAT_KEY);
    if (saved && Array.from(sel.options).some(o => o.value === saved)) sel.value = saved;
  } catch (e) {}
}


function activateTab(name) {
  const valid = ["overview", "quests", "astrology", "rare", "planning", "mastery", "shop"].includes(name) ? name : "overview";
  document.querySelectorAll(".tab-btn").forEach(b => b.classList.toggle("active", b.dataset.tab === valid));
  document.querySelectorAll(".tab-panel").forEach(p => p.classList.toggle("active", p.id === "tab-" + valid));
  try { localStorage.setItem(TAB_KEY, valid); } catch (e) {}
}

function renderOverview() {
  $("#ovTotalLevel").textContent = fmt(META.total_level);
  $("#ovSkillCount").textContent = fmt(SKILLS.length);
  $("#ovGP").textContent = fmt(META.gp);
  $("#ovSC").textContent = fmt(META.slayer);
  $("#ovBankKinds").textContent = fmt(META.bank_count);
  $("#ovBankQty").textContent = fmt(META.bank_qty);

  const groups = [
    ["战斗技能", SKILLS.filter(s => s.combat)],
    ["非战斗技能", SKILLS.filter(s => !s.combat)],
  ];
  $("#skillGroups").innerHTML = groups.map(([title, items]) => {
    const cards = items.map(s => {
      const cur = Number(XP_CURVE[s.level - 1] || 0);
      const next = s.level < 99 ? Number(XP_CURVE[s.level]) : null;
      const pct = next ? Math.max(0, Math.min(100, (s.xp - cur) / (next - cur) * 100)) : 100;
      const nextText = next ? `距 Lv ${s.level + 1} 还需 ${fmt(Math.max(0, Math.ceil(next - s.xp)))} XP` : "MAX";
      return `<div class="skill-card">
        <div class="skill-top"><span class="skill-name">${esc(s.name)}</span><span class="skill-lv">Lv ${s.level}</span></div>
        <div class="skill-xp">XP ${fmt(Math.floor(s.xp))}</div>
        <div class="progress"><i style="width:${pct.toFixed(2)}%"></i></div>
        <div class="skill-next">${nextText}</div>
      </div>`;
    }).join("");
    return `<div class="skill-group"><h3>${title}</h3><div class="skill-grid">${cards}</div></div>`;
  }).join("");
}

function bankTagsHtml(item) {
  if (!item.tags.length) return '<span class="muted">—</span>';
  const shown = item.tags.slice(0, 3).map(t => `<span class="pill">${esc(t)}</span>`).join("");
  const more = item.tags.length > 3 ? `<span class="pill">+${item.tags.length - 3}</span>` : "";
  return `<span class="bank-tags" title="${esc(item.tags.join(" / "))}">${shown}${more}</span>`;
}

function buildBankTagFilter() {
  const sel = $("#bankTag");
  const tags = [];
  for (const it of BANK_ITEMS) for (const t of it.tags) if (!tags.includes(t)) tags.push(t);
  tags.sort((a, b) => a.localeCompare(b));
  for (const t of tags) {
    const opt = document.createElement("option");
    opt.value = t;
    opt.textContent = t;
    sel.appendChild(opt);
  }
}

function renderBank() {
  const q = ($("#bankSearch").value || "").trim().toLowerCase();
  const tag = $("#bankTag").value;
  const sort = $("#bankSort").value;
  let rows = BANK_ITEMS.filter(it => {
    const tagOk = tag === "all" || it.tags.includes(tag);
    const qOk = !q || [it.id, it.name, ...it.tags].join(" ").toLowerCase().includes(q);
    return tagOk && qOk;
  });
  rows = rows.slice().sort((a, b) => {
    if (sort === "name-asc") return a.name.localeCompare(b.name);
    if (sort === "name-desc") return b.name.localeCompare(a.name);
    if (sort === "qty-asc") return (a.qty - b.qty) || a.name.localeCompare(b.name);
    return (b.qty - a.qty) || a.name.localeCompare(b.name);
  });
  $("#bankTable tbody").innerHTML = rows.map(it => `<tr>
    <td class="name" title="${esc(it.id)}">${esc(it.name)}</td>
    <td class="num">${fmt(it.qty)}</td>
    <td>${bankTagsHtml(it)}</td>
  </tr>`).join("");
  const shownQty = rows.reduce((a, it) => a + it.qty, 0);
  $("#bankFoot").textContent = `显示 ${fmt(rows.length)} / ${fmt(BANK_ITEMS.length)} 种 · 合计 ${fmt(shownQty)} 件`;
}


const QSTATUS = { completed: "已完成", current: "进行中", not_started: "未开始" };
const QCLASS = { completed: "qdone", current: "qcurrent", not_started: "qlocked" };

function questReqHtml(r) {
  const lv = (r.skill && r.level) ? `<span class="pill req">${esc(r.skill)} Lv ${r.level}</span>` : "";
  let mats = "";
  if (r.materials && r.materials.length) {
    mats = `<div class="qmats"><span class="lbl">生产材料（合计）：</span>${r.materials.map(m =>
      `<span class="qmat">${esc(m.name)} ×${fmt(m.qty)} <span class="qmsrc">[${esc(m.source)}]</span></span>`).join("")}</div>`;
  }
  return `<div>${esc(r.text)} ${lv}</div>${mats}`;
}

function questText(q) {
  const parts = [q.id, q.name, q.description, q.chapter];
  for (const st of q.steps) {
    parts.push(st.desc);
    for (const t of st.tasks) for (const r of t.reqs) parts.push(r.text);
  }
  return parts.join(" ").toLowerCase();
}

function renderQuests() {
  const total = QUESTS.length;
  const done = QUESTS.filter(q => q.status === "completed").length;
  const current = QUESTS.filter(q => q.status === "current");
  $("#qTotal").textContent = fmt(total);
  $("#qDone").textContent = fmt(done);
  $("#qCurrentCount").textContent = fmt(current.length);
  $("#qCurrent").textContent = current.length ? `${current[0].id} · ${current[0].name}` : "—";

  const q = ($("#questSearch").value || "").trim().toLowerCase();
  const f = $("#questFilter").value;
  const rows = QUESTS.filter(quest => {
    const statusOk = f === "all" || quest.status === f;
    const qOk = !q || questText(quest).includes(q);
    return statusOk && qOk;
  });

  $("#questList").innerHTML = rows.map(quest => {
    const open = quest.status === "current" ? " open" : "";
    const chain = quest.chain.map(c => {
      const cls = QCLASS[c.status === 3 ? "completed" : (c.status === 1 ? "current" : "not_started")];
      return `<span class="pill ${cls}" title="${esc(c.name)}">${esc(c.id)}</span>`;
    }).join("");
    const levels = quest.levels.length
      ? quest.levels.map(l => `<span class="pill req">${esc(l.skill)} Lv ${l.level}</span>`).join("")
      : '<span class="muted">—</span>';
    const steps = quest.steps.map((st, i) => {
      const tasks = st.tasks.map((t, ti) => {
        const lines = t.reqs.length ? t.reqs.map(r => `<li>${questReqHtml(r)}</li>`).join("") : '<li class="muted">无具体目标</li>';
        return `<ul class="reqlist">${lines}</ul>`;
      }).join("");
      return `<div class="qstep"><div class="qstep-desc">Step ${i + 1} · ${esc(st.desc)}</div>${tasks}</div>`;
    }).join("");
    const rewards = [
      ...quest.rewardItems.map(([n, qty]) => `<span class="pill cost">${esc(n)} ×${fmt(qty)}</span>`),
      ...quest.rewardCur.map(([n, qty]) => `<span class="pill cost">${esc(n)} ×${fmt(qty)}</span>`),
    ].join("");
    const custom = quest.rewardCustom ? `<div class="qcustom">${esc(quest.rewardCustom)}</div>` : "";
    return `<details class="quest-card" data-status="${quest.status}" data-search="${esc(questText(quest))}"${open}>
      <summary>
        <span class="qbadge ${QCLASS[quest.status]}">${QSTATUS[quest.status]}</span>
        <span class="quest-title">${esc(quest.id)} · ${esc(quest.name)}</span>
        <span class="quest-meta">${esc(quest.chapter)} · ${quest.steps.length} steps</span>
      </summary>
      <div class="quest-body">
        ${quest.description ? `<div class="quest-desc">${esc(quest.description)}</div>` : ""}
        <div class="qsection"><h4>任务链（含本任务）</h4><div class="chain">${chain}</div></div>
        <div class="qsection"><h4>关键技能等级</h4><div class="chain">${levels}</div></div>
        <div class="qsection"><h4>目标与需求</h4>${steps}</div>
        <div class="qsection"><h4>奖励</h4><div class="qrewards">${rewards || '<span class="muted">—</span>'}</div>${custom}</div>
      </div>
    </details>`;
  }).join("");

  $("#questFoot").textContent = `显示 ${fmt(rows.length)} / ${fmt(total)} 个主线任务`;
}

function fmtDur(sec) {
  if (sec < 60) return `${sec.toFixed(0)} 秒`;
  if (sec < 3600) return `${(sec / 60).toFixed(1)} 分`;
  return `${(sec / 3600).toFixed(2)} 小时`;
}

function renderCraftingPlan() {
  const p = CRAFTING_PLAN || {};
  const startXp = Number(p.start_xp || 0);
  const targetXp = Number(XP_CURVE[98] || 0);
  const remain = Math.max(0, targetXp - startXp);
  $("#cpLevel").textContent = `Lv ${p.start_level || "—"}`;
  $("#cpXp").textContent = fmt(Math.floor(startXp));
  $("#cpRemain").textContent = fmt(Math.ceil(remain));
  $("#cpBurst").textContent = fmt(Math.floor(p.gain || 0));
  $("#cpBurstTime").textContent = fmtDur(Number(p.sec || 0));
  $("#cpReached").textContent = `Lv ${p.reached || "—"}`;

  const tbody = $("#craftingBestTable tbody");
  if (p.error) {
    tbody.innerHTML = `<tr><td colspan="8" class="muted">Crafting 综合规划计算失败：${esc(p.error)}</td></tr>`;
    $("#craftingBestFoot").textContent = "请检查 crafting_integrated.py 与存档。";
    return;
  }
  const stages = p.stages || [];
  tbody.innerHTML = stages.length ? stages.map(st => `<tr>
    <td>${st.from}–${st.to}</td>
    <td class="name">${esc(st.name)}</td>
    <td class="num">${fmt(st.times)}</td>
    <td class="num">${fmt(Math.round((st.base_rate || 0) * 3600))}</td>
    <td class="num">${fmtDur(Number(st.material_time || 0))}</td>
    <td class="num">${fmt(Math.round((st.rate || 0) * 3600))}</td>
    <td class="num">${fmt(Math.floor(st.xp || 0))}</td>
    <td class="num">${fmtDur(Number(st.seconds || 0))}</td>
  </tr>`).join("") : '<tr><td colspan="8" class="muted">当前采集等级下没有可计算综合路线的 Crafting 配方。</td></tr>';
  const left = Math.max(0, targetXp - (startXp + Number(p.gain || 0)));
  $("#craftingBestFoot").textContent = `综合路线：${fmt(Math.floor(p.gain || 0))} XP / ${fmtDur(Number(p.sec || 0))} → Lv ${p.reached || "—"}；距 99 级还差 ${fmt(Math.ceil(left))} XP。基础 XP/h 与综合 XP/h 的差距来自材料准备；库存可抵消对应材料时间。`;

  const boost = p.boost || [];
  $("#craftingBoostTable tbody").innerHTML = boost.length ? boost.map(b => `<tr>
    <td>Lv ${b.level}</td>
    <td class="name">${esc(b.name)}</td>
    <td class="num">${fmt(b.batch)}</td>
    <td class="num">${fmt(Math.round((b.stock_rate || 0) * 3600))}</td>
    <td class="num">${fmt(Math.round((b.integrated_rate || 0) * 3600))}</td>
    <td class="num">${fmtDur(Number(b.saving || 0))}</td>
  </tr>`).join("") : '<tr><td colspan="6" class="muted">当前库存中没有单次 XP/h 超过综合最优的配方。</td></tr>';
  $("#craftingBoostFoot").textContent = `库存加速候选 ${boost.length} 项；按预计省时排序。`;
}

function renderFletchingPlan() {
  const p = FLETCHING_PLAN || {};
  if (p.error) {
    for (const id of ["#flLevel", "#flXp", "#flRemain", "#flBurst", "#flBurstTime", "#flReached"]) {
      $(id).textContent = "—";
    }
    $("#fletchingBestTable tbody").innerHTML = `<tr><td colspan="8" class="muted">Fletching 综合规划计算失败：${esc(p.error)}</td></tr>`;
    $("#fletchingBoostTable tbody").innerHTML = '<tr><td colspan="6" class="muted">—</td></tr>';
    $("#fletchingBestFoot").textContent = "请检查 fletching_plan.py 与存档。";
    $("#fletchingBoostFoot").textContent = "";
    return;
  }
  const startXp = Number(p.start_xp || 0);
  const targetXp = Number(XP_CURVE[98] || 0);
  const remain = Math.max(0, targetXp - startXp);
  $("#flLevel").textContent = `Lv ${p.start_level || "—"}`;
  $("#flXp").textContent = fmt(Math.floor(startXp));
  $("#flRemain").textContent = fmt(Math.ceil(remain));
  $("#flBurst").textContent = fmt(Math.floor(p.gain || 0));
  $("#flBurstTime").textContent = fmtDur(Number(p.sec || 0));
  $("#flReached").textContent = `Lv ${p.reached || "—"}`;

  const stages = p.stages || [];
  $("#fletchingBestTable tbody").innerHTML = stages.length ? stages.map(st => `<tr>
    <td>${st.from}–${st.to}</td>
    <td class="name">${esc(st.name)}</td>
    <td class="num">${fmt(st.times)}</td>
    <td class="num">${fmt(Math.round((st.base_rate || 0) * 3600))}</td>
    <td class="num">${fmtDur(Number(st.material_time || 0))}</td>
    <td class="num">${fmt(Math.round((st.rate || 0) * 3600))}</td>
    <td class="num">${fmt(Math.floor(st.xp || 0))}</td>
    <td class="num">${fmtDur(Number(st.seconds || 0))}</td>
  </tr>`).join("") : '<tr><td colspan="8" class="muted">当前等级下没有可计算综合路线的 Fletching 配方。</td></tr>';
  const left = Math.max(0, targetXp - (startXp + Number(p.gain || 0)));
  $("#fletchingBestFoot").textContent = `综合路线：${fmt(Math.floor(p.gain || 0))} XP / ${fmtDur(Number(p.sec || 0))} → Lv ${p.reached || "—"}；距 99 级还差 ${fmt(Math.ceil(left))} XP。基础 XP/h 与综合 XP/h 的差距来自材料获取；库存可抵消对应材料时间。`;

  const boost = p.boost || [];
  $("#fletchingBoostTable tbody").innerHTML = boost.length ? boost.map(b => `<tr>
    <td>Lv ${b.level}</td>
    <td class="name">${esc(b.name)}</td>
    <td class="num">${fmt(b.batch)}</td>
    <td class="num">${fmt(Math.round((b.stock_rate || 0) * 3600))}</td>
    <td class="num">${fmt(Math.round((b.integrated_rate || 0) * 3600))}</td>
    <td class="num">${fmtDur(Number(b.saving || 0))}</td>
  </tr>`).join("") : '<tr><td colspan="6" class="muted">当前库存中没有单次 XP/h 超过综合最优的 Fletching 配方。</td></tr>';
  $("#fletchingBoostFoot").textContent = `库存加速候选 ${boost.length} 项；按预计省时排序。`;
}

function renderBeastcraftingPlan() {
  const p = BEASTCRAFTING_PLAN || {};
  if (p.error) {
    for (const id of ["#bcLevel", "#bcXp", "#bcRemain", "#bcBurst", "#bcBurstTime", "#bcReached"]) {
      $(id).textContent = "—";
    }
    $("#beastcraftingBestTable tbody").innerHTML = `<tr><td colspan="8" class="muted">Beastcrafting 规划计算失败：${esc(p.error)}</td></tr>`;
    $("#beastcraftingBoostTable tbody").innerHTML = '<tr><td colspan="6" class="muted">—</td></tr>';
    $("#beastcraftingBestFoot").textContent = "请检查 beastcrafting_plan.py 与存档。";
    $("#beastcraftingBoostFoot").textContent = "";
    return;
  }
  const startXp = Number(p.start_xp || 0);
  const targetXp = Number(XP_CURVE[98] || 0);
  const remain = Math.max(0, targetXp - startXp);
  $("#bcLevel").textContent = `Lv ${p.start_level || "—"}`;
  $("#bcXp").textContent = fmt(Math.floor(startXp));
  $("#bcRemain").textContent = fmt(Math.ceil(remain));
  $("#bcBurst").textContent = fmt(Math.floor(Number(p.gain || 0)));
  $("#bcBurstTime").textContent = fmtDur(Number(p.sec || 0));
  $("#bcReached").textContent = `Lv ${p.reached || "—"}`;

  const stages = p.stages || [];
  $("#beastcraftingBestTable tbody").innerHTML = stages.length ? stages.map(st => `<tr>
    <td>${st.from}–${st.to}</td>
    <td class="name">${esc(st.name)}</td>
    <td class="num">${fmt(st.times)}</td>
    <td class="num">${fmt(Math.round(Number(st.base_rate || 0) * 3600))}</td>
    <td class="num">${fmtDur(Number(st.material_time || 0))}</td>
    <td class="num">${fmt(Math.round(Number(st.rate || 0) * 3600))}</td>
    <td class="num">${fmt(Math.floor(Number(st.xp || 0)))}</td>
    <td class="num">${fmtDur(Number(st.seconds || 0))}</td>
  </tr>`).join("") : '<tr><td colspan="8" class="muted">当前等级下没有可计算综合路线的 Beastcrafting 配方。</td></tr>';
  const left = Math.max(0, targetXp - (startXp + Number(p.gain || 0)));
  $("#beastcraftingBestFoot").textContent = `综合路线：${fmt(Math.floor(Number(p.gain || 0)))} XP / ${fmtDur(Number(p.sec || 0))} → Lv ${p.reached || "—"}；距 99 级还差 ${fmt(Math.ceil(left))} XP。基础 XP/h 与综合 XP/h 的差距来自材料获取；库存可抵消对应材料时间。`;

  const boost = p.boost || [];
  $("#beastcraftingBoostTable tbody").innerHTML = boost.length ? boost.map(b => `<tr>
    <td>Lv ${b.level}</td>
    <td class="name">${esc(b.name)}</td>
    <td class="num">${fmt(b.batch)}</td>
    <td class="num">${fmt(Math.round(Number(b.stock_rate || 0) * 3600))}</td>
    <td class="num">${fmt(Math.round(Number(b.integrated_rate || 0) * 3600))}</td>
    <td class="num">${fmtDur(Number(b.saving || 0))}</td>
  </tr>`).join("") : '<tr><td colspan="6" class="muted">当前库存中没有单次 XP/h 超过综合最优的 Beastcrafting 配方。</td></tr>';
  $("#beastcraftingBoostFoot").textContent = `库存加速候选 ${boost.length} 项；按预计省时排序。`;
}

function renderSmithingPlan() {
  const p = SMITHING_PLAN || {};
  if (p.error) {
    for (const id of ["#smLevel", "#smXp", "#smRemain", "#smBurst", "#smBurstTime", "#smReached"]) {
      $(id).textContent = "—";
    }
    $("#smithingBestTable tbody").innerHTML = `<tr><td colspan="8" class="muted">Smithing 规划计算失败：${esc(p.error)}</td></tr>`;
    $("#smithingBoostTable tbody").innerHTML = '<tr><td colspan="6" class="muted">—</td></tr>';
    $("#smithingBestFoot").textContent = "请检查 smithing_plan.py 与存档。";
    $("#smithingBoostFoot").textContent = "";
    return;
  }
  const startXp = Number(p.start_xp || 0);
  const targetXp = Number(XP_CURVE[98] || 0);
  const remain = Math.max(0, targetXp - startXp);
  $("#smLevel").textContent = `Lv ${p.start_level || "—"}`;
  $("#smXp").textContent = fmt(Math.floor(startXp));
  $("#smRemain").textContent = fmt(Math.ceil(remain));
  $("#smBurst").textContent = fmt(Math.floor(Number(p.gain || 0)));
  $("#smBurstTime").textContent = fmtDur(Number(p.sec || 0));
  $("#smReached").textContent = `Lv ${p.reached || "—"}`;

  const stages = p.stages || [];
  $("#smithingBestTable tbody").innerHTML = stages.length ? stages.map(st => `<tr>
    <td>${st.from}–${st.to}</td>
    <td class="name">${esc(st.name)}</td>
    <td class="num">${fmt(st.times)}</td>
    <td class="num">${fmt(Math.round(Number(st.base_rate || 0) * 3600))}</td>
    <td class="num">${fmtDur(Number(st.material_time || 0))}</td>
    <td class="num">${fmt(Math.round(Number(st.rate || 0) * 3600))}</td>
    <td class="num">${fmt(Math.floor(Number(st.xp || 0)))}</td>
    <td class="num">${fmtDur(Number(st.seconds || 0))}</td>
  </tr>`).join("") : '<tr><td colspan="8" class="muted">当前等级下没有可计算综合路线的 Smithing 配方。</td></tr>';
  const left = Math.max(0, targetXp - (startXp + Number(p.gain || 0)));
  $("#smithingBestFoot").textContent = `综合路线：${fmt(Math.floor(Number(p.gain || 0)))} XP / ${fmtDur(Number(p.sec || 0))} → Lv ${p.reached || "—"}；距 99 级还差 ${fmt(Math.ceil(left))} XP。基础 XP/h 与综合 XP/h 的差距来自材料获取；库存可抵消对应材料时间。`;

  const boost = p.boost || [];
  $("#smithingBoostTable tbody").innerHTML = boost.length ? boost.map(b => `<tr>
    <td>Lv ${b.level}</td>
    <td class="name">${esc(b.name)}</td>
    <td class="num">${fmt(b.batch)}</td>
    <td class="num">${fmt(Math.round(Number(b.stock_rate || 0) * 3600))}</td>
    <td class="num">${fmt(Math.round(Number(b.integrated_rate || 0) * 3600))}</td>
    <td class="num">${fmtDur(Number(b.saving || 0))}</td>
  </tr>`).join("") : '<tr><td colspan="6" class="muted">当前库存中没有单次 XP/h 超过综合最优的 Smithing 配方。</td></tr>';
  $("#smithingBoostFoot").textContent = `库存加速候选 ${boost.length} 项；按预计省时排序。`;
}

function renderHuntingPlan() {
  const p = HUNTING_PLAN || {};
  if (p.error) {
    for (const id of ["#hunLevel", "#hunXp", "#hunBest", "#hunBestRate", "#hunTrapBest", "#hunTraplessBest", "#hunHours"]) {
      $(id).textContent = "—";
    }
    $("#huntingRouteTable tbody").innerHTML = `<tr><td colspan="8" class="muted">Hunting 规划计算失败：${esc(p.error)}</td></tr>`;
    $("#huntingAnimalsTable tbody").innerHTML = '<tr><td colspan="7" class="muted">—</td></tr>';
    $("#huntingRouteFoot").textContent = "请检查 hunting_plan.py 与存档。";
    $("#huntingAnimalsFoot").textContent = "";
    return;
  }
  $("#hunLevel").textContent = `Lv ${p.start_level || "—"}`;
  $("#hunXp").textContent = fmt(Math.floor(Number(p.start_xp || 0)));
  const best = p.best;
  $("#hunBest").textContent = best ? `${best.name}（${best.mode_label}）` : "—";
  $("#hunBestRate").textContent = best ? `${fmt(Math.round(Number(best.rate || 0)))} /h` : "—";
  $("#hunTrapBest").textContent = p.trap_best_rate != null ? `${fmt(Math.round(Number(p.trap_best_rate)))} /h` : "—";
  const tb = p.trapless_best;
  $("#hunTraplessBest").textContent = tb ? `${tb.name} · ${fmt(Math.round(Number(tb.rate || 0)))} /h` : "—";
  $("#hunHours").textContent = fmtDur(Number(p.sec || 0));

  const stages = p.stages || [];
  $("#huntingRouteTable tbody").innerHTML = stages.length ? stages.map(st => `<tr>
    <td>${st.from}–${st.to}</td>
    <td class="name">${esc(st.name)}</td>
    <td>${st.mode === "trapless" ? '<span class="rare-type">trapless</span>' : esc(st.mode_label || "陷阱")}</td>
    <td class="num">${Number(st.attempts || 0).toFixed(2)}</td>
    <td class="num">${Number(st.traps_per_catch || 0).toFixed(2)}</td>
    <td class="num">${fmt(Math.round(Number(st.rate || 0)))}</td>
    <td class="num">${fmt(Math.floor(Number(st.xp || 0)))}</td>
    <td class="num">${fmtDur(Number(st.seconds || 0))}</td>
  </tr>`).join("") : '<tr><td colspan="8" class="muted">当前等级没有可计算的 Hunting 路线。</td></tr>';
  $("#huntingRouteFoot").textContent = `路线合计 ${fmt(Math.floor(Number(p.gain || 0)))} XP / ${fmtDur(Number(p.sec || 0))} → Lv ${p.reached || "—"}；当前最优方式：${best ? `${best.name}（${best.mode_label}）` : "—"}。`;

  const animals = p.animals || [];
  $("#huntingAnimalsTable tbody").innerHTML = animals.length ? animals.map(a => {
    let tr;
    if (!a.trapless_supported) {
      tr = '<span class="muted">不支持</span>';
    } else if (!a.trapless_available) {
      tr = `理论 ${fmt(Math.round(Number(a.trapless_rate || 0)))} /h<br><span class="muted">未解锁：${esc((a.trapless_reqs || []).join(" / "))}</span>`;
    } else {
      tr = `${fmt(Math.round(Number(a.trapless_rate || 0)))} /h`;
    }
    return `<tr class="${a.unlocked ? "" : "muted"}">
      <td>Lv ${a.level}</td>
      <td class="name">${esc(a.name)}</td>
      <td class="num">${fmt(Math.floor(Number(a.xp || 0)))}</td>
      <td class="num">${fmt(Math.round(Number(a.trap_rate || 0)))}</td>
      <td class="num">${Number(a.traps_per_catch || 0).toFixed(2)}</td>
      <td class="num">${a.trapless_supported ? fmt(Math.round(Number(a.trapless_rate || 0))) : "—"}</td>
      <td>${tr}</td>
    </tr>`;
  }).join("") : '<tr><td colspan="7" class="muted">没有 HuntingAnimal 数据。</td></tr>';
  $("#huntingAnimalsFoot").textContent = `共 ${animals.length} 种动物；常规陷阱按基础陷阱估算，trapless 当前可用 ${animals.filter(a => a.trapless_available).length} 种。`;
}

function renderAgilityLevelPlan() {
  const p = AGILITY_PLAN || {};
  const lv = p.level || {};
  $("#agiLevel").textContent = `Lv ${p.start_level || "—"}`;
  $("#agiXp").textContent = fmt(Math.floor(p.start_xp || 0));
  const cur = lv.current;
  $("#agiBest").textContent = cur ? `${cur.course} / ${cur.path}` : "—";
  $("#agiBestRate").textContent = cur ? `${fmt(Math.round(cur.xph || 0))} /h` : "—";
  $("#agiHours").textContent = fmtDur(Number(lv.hours || 0) * 3600);
  $("#agiEndLevel").textContent = `Lv ${lv.end_level || "—"}`;

  if (p.error) {
    $("#agilityRouteTable tbody").innerHTML = `<tr><td colspan="9" class="muted">Agility 规划计算失败：${esc(p.error)}</td></tr>`;
    $("#agilityFoot").textContent = "请检查 agility_plan.py 与存档。";
    return;
  }
  const segs = lv.segments || [];
  $("#agilityRouteTable tbody").innerHTML = segs.length ? segs.map(s => `<tr>
    <td>${s.start}–${s.end}</td>
    <td>${esc(s.course)}</td>
    <td>${esc(s.path)}</td>
    <td class="num">${(Number(s.success || 0) * 100).toFixed(1)}%</td>
    <td class="num">${Number(s.lap || 0).toFixed(1)}s</td>
    <td class="num">${fmt(s.lap_xp || 0)}</td>
    <td class="num">${fmt(Math.round(s.xph || 0))}</td>
    <td class="num">${fmt(Math.floor(s.xp || 0))}</td>
    <td class="num">${fmtDur(Number(s.hours || 0) * 3600)}</td>
  </tr>`).join("") : '<tr><td colspan="9" class="muted">当前没有可计算的 Agility 路线。</td></tr>';
  const endTech = (lv.end_tech || []).map(x => `${x.name} Lv${x.level}`).join(" / ");
  $("#agilityFoot").textContent = `总计 ${fmtDur(Number(lv.hours || 0) * 3600)}（${(Number(lv.hours || 0) / 24).toFixed(1)} 天）→ Lv ${lv.end_level || "—"}；结束技术：${endTech || "—"}`;

  const tech = p.techniques || [];
  $("#agilityTechTable tbody").innerHTML = tech.map(t => `<tr>
    <td class="name">${esc(t.name)}</td>
    <td>Lv ${t.level}</td>
    <td class="num">${fmt(Math.floor(t.xp || 0))}</td>
    <td>Lv ${t.cap || 40}</td>
  </tr>`).join("");
  $("#agilityTechFoot").textContent = `技术等级上限 ${tech.length && tech[0].cap ? tech[0].cap : 40}；成功率按当前技术等级计算。`;
}

function renderAgilityPlan() {
  const p = AGILITY_PLAN || {};
  const best = p.best || null;
  $("#apLevelHint").textContent = `当前 Agility Lv ${p.start_level || "—"} · 仅统计当前可进入的训练场路径`;
  $("#apOwned").textContent = fmt(p.marks_owned || 0);

  const tech = p.techniques || [];
  $("#agilityTech").innerHTML = tech.length
    ? tech.map(t => `<span class="pill">${esc(t.name)} Lv ${t.level}</span>`).join("")
    : '<span class="muted">—</span>';

  const tbody = $("#agilityMarkTable tbody");
  if (p.error || !best) {
    const msg = p.error
      ? `Agility 计算失败：${esc(p.error)}`
      : "当前没有可统计的 Agility Mark 路径。";
    tbody.innerHTML = `<tr><td colspan="8" class="muted">${msg}</td></tr>`;
    for (const id of ["#apBest", "#apMarksRate", "#apMarksLap", "#apLapTime", "#apSuccess"]) {
      $(id).textContent = "—";
    }
    $("#agilityMarkFoot").textContent = "请检查 agility_plan.py 与存档。";
    return;
  }

  $("#apBest").textContent = `${best.course} · ${best.path}`;
  $("#apMarksRate").textContent = fmt(Number(best.marks_per_h.toFixed(1)));
  $("#apMarksLap").textContent = Number(best.marks_per_lap).toFixed(2);
  $("#apLapTime").textContent = fmtDur(Number(best.lap_seconds));
  $("#apSuccess").textContent = `${(Number(best.success) * 100).toFixed(1)}%`;

  const rows = p.rows || [];
  tbody.innerHTML = rows.length ? rows.map(r => `<tr>
    <td class="num">${r.rank}</td>
    <td class="name">${esc(r.course)} · ${esc(r.path)}<div class="meta">${esc(r.location)} · ${esc(r.path_id)}</div></td>
    <td class="num"><b>${fmt(Number(r.marks_per_h.toFixed(1)))}</b></td>
    <td class="num">${Number(r.marks_per_lap).toFixed(2)}</td>
    <td>${esc(r.drop_text || "—")}</td>
    <td class="num">${fmtDur(Number(r.lap_seconds))}</td>
    <td class="num">${(Number(r.success) * 100).toFixed(1)}%</td>
    <td class="num">${fmt(Math.round(Number(r.xp_per_h || 0)))}</td>
  </tr>`).join("") : '<tr><td colspan="8" class="muted">暂无当前可统计的路径。</td></tr>';
  $("#agilityMarkFoot").textContent = `显示前 ${rows.length} / ${p.eligible || 0} 条当前可用路径；期望值按当前技术等级、忽略全局加成。`;
}

function renderRunecraftingPlan() {
  const p = RUNECRAFTING_PLAN || {};
  const startXp = Number(p.start_xp || 0);
  const targetXp = Number(XP_CURVE[98] || 0);
  const remain = Math.max(0, targetXp - startXp);
  $("#rcLevel").textContent = `Lv ${p.start_level || "—"}`;
  $("#rcXp").textContent = fmt(Math.floor(startXp));
  $("#rcRemain").textContent = fmt(Math.ceil(remain));
  $("#rcBurst").textContent = fmt(Math.floor(p.gain || 0));
  $("#rcBurstTime").textContent = fmtDur(Number(p.sec || 0));
  $("#rcReached").textContent = `Lv ${p.reached || "—"}`;
  if (p.error) {
    $("#runecraftingBestTable tbody").innerHTML = `<tr><td colspan="8" class="muted">Runecrafting 综合规划计算失败：${esc(p.error)}</td></tr>`;
    $("#runecraftingBestFoot").textContent = "请检查 runecrafting_plan.py / crafting_integrated.py 与存档。";
    return;
  }
  const stages = p.stages || [];
  $("#runecraftingBestTable tbody").innerHTML = stages.length ? stages.map(st => `<tr>
    <td>${st.from}–${st.to}</td>
    <td class="name">${esc(st.name)}</td>
    <td class="num">${fmt(st.times)}</td>
    <td class="num">${fmt(Math.round((st.base_rate || 0) * 3600))}</td>
    <td class="num">${fmtDur(Number(st.material_time || 0))}</td>
    <td class="num">${fmt(Math.round((st.rate || 0) * 3600))}</td>
    <td class="num">${fmt(Math.floor(st.xp || 0))}</td>
    <td class="num">${fmtDur(Number(st.seconds || 0))}</td>
  </tr>`).join("") : '<tr><td colspan="8" class="muted">当前采集等级下没有可计算综合路线的 Runecrafting 配方。</td></tr>';
  const left = Math.max(0, targetXp - (startXp + Number(p.gain || 0)));
  $("#runecraftingBestFoot").textContent = `综合路线：${fmt(Math.floor(p.gain || 0))} XP / ${fmtDur(Number(p.sec || 0))} → Lv ${p.reached || "—"}；距 99 级还差 ${fmt(Math.ceil(left))} XP。`;

  const boost = p.boost || [];
  $("#runecraftingBoostTable tbody").innerHTML = boost.length ? boost.map(b => `<tr>
    <td>Lv ${b.level}</td>
    <td class="name">${esc(b.name)}</td>
    <td class="num">${fmt(b.batch)}</td>
    <td class="num">${fmt(Math.round((b.stock_rate || 0) * 3600))}</td>
    <td class="num">${fmt(Math.round((b.integrated_rate || 0) * 3600))}</td>
    <td class="num">${fmtDur(Number(b.saving || 0))}</td>
  </tr>`).join("") : '<tr><td colspan="6" class="muted">当前库存中没有单次 XP/h 超过综合最优的 Runecrafting 配方。</td></tr>';
  $("#runecraftingBoostFoot").textContent = `库存加速候选 ${boost.length} 项；按预计省时排序。`;
}

function renderHerblorePlan() {
  const p = HERBLORE_PLAN || {};
  const stock = p.stock || {};
  const theory = p.theory || {};
  const startXp = Number(p.start_xp || 0);
  const targetXp = Number(XP_CURVE[98] || 0);
  const remain = Math.max(0, targetXp - startXp);
  $("#hbLevel").textContent = `Lv ${p.start_level || "—"}`;
  $("#hbXp").textContent = fmt(Math.floor(startXp));
  $("#hbRemain").textContent = fmt(Math.ceil(remain));
  $("#hbStockReached").textContent = stock.reached != null ? `Lv ${stock.reached}` : "—";
  $("#hbStockTime").textContent = fmtDur(Number(stock.seconds || 0));
  $("#hbTheoryTime").textContent = fmtDur(Number(theory.seconds || 0));

  if (p.error) {
    for (const id of ["#hbLevel", "#hbXp", "#hbRemain", "#hbStockReached", "#hbStockTime", "#hbTheoryTime"]) {
      $(id).textContent = "—";
    }
    $("#herbloreStockTable tbody").innerHTML = `<tr><td colspan="8" class="muted">Herblore 规划计算失败：${esc(p.error)}</td></tr>`;
    $("#herbloreTheoryTable tbody").innerHTML = '<tr><td colspan="7" class="muted">—</td></tr>';
    $("#herbloreRecipeTable tbody").innerHTML = '<tr><td colspan="7" class="muted">—</td></tr>';
    $("#herbloreStockFoot").textContent = "请检查 herblore_plan.py 与存档。";
    $("#herbloreTheoryFoot").textContent = "";
    $("#herbloreRecipeFoot").textContent = "";
    return;
  }

  const levelRange = (a, b) => a === b ? `${a}` : `${a}–${b}`;
  const stockSteps = stock.steps || [];
  $("#herbloreStockTable tbody").innerHTML = stockSteps.length ? stockSteps.map(s => `<tr>
    <td>${levelRange(s.start, s.end)}</td>
    <td class="name">${esc(s.name || s.recipe)}<div class="meta">${esc(s.recipe)}</div></td>
    <td class="num">${fmt(s.times)}</td>
    <td class="num">${fmt(s.xp_per)}</td>
    <td class="num">${fmt(Math.round(s.xph || 0))}</td>
    <td class="num">${fmtDur(Number(s.prep_seconds || 0))}</td>
    <td class="num">${fmt(Math.floor(s.gain || 0))}</td>
    <td class="num">${fmtDur(Number(s.total_seconds || 0))}</td>
  </tr>`).join("") : '<tr><td colspan="8" class="muted">当前库存不足以支撑任何已解锁配方；可参考下方材料充足路线。</td></tr>';
  const stockLeft = Math.max(0, targetXp - (startXp + Number(stock.xp || 0)));
  const stockHead = stock.complete
    ? `库存路线完成：${fmt(Math.floor(stock.xp || 0))} XP / ${fmtDur(Number(stock.seconds || 0))} → Lv ${stock.reached || "—"}`
    : `库存路线：${fmt(Math.floor(stock.xp || 0))} XP / ${fmtDur(Number(stock.seconds || 0))} → Lv ${stock.reached || "—"}；材料用尽，距 99 还差 ${fmt(Math.ceil(stockLeft))} XP`;
  $("#herbloreStockFoot").textContent = `${stockHead}。金币剩余 ${fmt(stock.gold_left || 0)}；已过滤尚未解锁的配方。`;

  const theorySteps = theory.steps || [];
  $("#herbloreTheoryTable tbody").innerHTML = theorySteps.length ? theorySteps.map(s => `<tr>
    <td>${levelRange(s.start, s.end)}</td>
    <td class="name">${esc(s.name || s.recipe)}<div class="meta">${esc(s.recipe)}</div></td>
    <td class="num">${fmt(s.times)}</td>
    <td class="num">${fmt(s.xp_per)}</td>
    <td class="num">${fmt(Math.round(s.xph || 0))}</td>
    <td class="num">${fmt(Math.floor(s.gain || 0))}</td>
    <td class="num">${fmtDur(Number(s.total_seconds || 0))}</td>
  </tr>`).join("") : '<tr><td colspan="7" class="muted">当前没有可用的 Herblore 路线。</td></tr>';
  const theoryLeft = Math.max(0, targetXp - (startXp + Number(theory.xp || 0)));
  $("#herbloreTheoryFoot").textContent = theory.complete
    ? `材料充足路线：${fmtDur(Number(theory.seconds || 0))} → Lv ${theory.reached || "—"}；仅计酿造，未计材料采集/备料时间。`
    : `材料充足路线到达 Lv ${theory.reached || "—"}；距 99 还差 ${fmt(Math.ceil(theoryLeft))} XP。`;

  const recipes = p.recipes || [];
  $("#herbloreRecipeTable tbody").innerHTML = recipes.length ? recipes.map(r => `<tr>
    <td>Lv ${r.level}</td>
    <td class="name">${esc(r.name || r.id)}<div class="meta">${esc(r.id)}</div></td>
    <td class="num">${fmt(r.xp)}</td>
    <td class="num">${Number(r.seconds || 0).toFixed(1)}s</td>
    <td class="num">${fmt(Math.round(r.xph || 0))}</td>
    <td class="num">${fmt(r.stock || 0)}</td>
    <td>${(r.ings || []).map(([name, qty]) => `<span class="qmat">${esc(name)} ×${fmt(qty)}</span>`).join("")}</td>
  </tr>`).join("") : '<tr><td colspan="7" class="muted">当前没有已解锁配方。</td></tr>';
  $("#herbloreRecipeFoot").textContent = `显示前 ${recipes.length} / ${p.recipe_total || 0} 个已解锁配方；库存可灌装按当前银行、金币可补的 Pack of Vials 与可磨的骨头折算。`;
}

let astroSelectedId = null;

function astroNodeCard(n, titlePrefix) {
  const bonusHtml = (n.bonuses || []).length
    ? `<ul class="astro-bonus-list">${n.bonuses.map(b => `<li>${esc(b)}</li>`).join("")}</ul>`
    : "";
  const desc = n.description ? `<div class="astro-desc">${esc(n.description)}</div>` : "";
  const req = (n.requirements || []).length
    ? `<div class="astro-req">解锁条件：${n.requirements.map(esc).join(" / ")}</div>`
    : `<div class="astro-req">解锁条件：—</div>`;
  return `<div class="astro-node-card ${n.unlocked ? "unlocked" : ""}">
    <div class="astro-node-head">
      <span class="astro-node-name">${esc(titlePrefix || "")}${esc(n.name)}</span>
      <span class="astro-badge ${n.type === "Major" ? "major" : ""}">${esc(n.type)}</span>
      <span class="astro-badge ${n.unlocked ? "ok" : "no"}">${n.unlocked ? "已解锁" : "未解锁"}</span>
    </div>
    <div class="astro-id">${esc(n.id)}</div>
    ${desc}
    ${bonusHtml}
    ${req}
  </div>`;
}

function renderAstroNodes() {
  const c = (ASTROLOGY.constellations || []).find(x => x.id === astroSelectedId) || (ASTROLOGY.constellations || [])[0];
  if (!c) {
    $("#astroNodeList").innerHTML = '<div class="muted">没有星座数据。</div>';
    return;
  }
  astroSelectedId = c.id;
  $("#astroTitle").textContent = `${c.name} · 节点效果`;
  $("#astroReq").textContent = (c.requirements || []).length
    ? `星座条件：${c.requirements.join(" / ")}`
    : "无额外星座条件";
  const q = ($("#astroSearch").value || "").trim().toLowerCase();
  const f = $("#astroFilter").value;
  const matches = n => {
    const okStatus = f === "all" || (f === "unlocked" && n.unlocked) || (f === "locked" && !n.unlocked);
    const hay = [n.name, n.id, n.type, n.description, ...(n.bonuses || []), ...(n.requirements || [])].join(" ").toLowerCase();
    return okStatus && (!q || hay.includes(q));
  };
  const major = (c.major || []).filter(matches);
  const minor = (c.minor || []).filter(matches);
  let html = "";
  if (major.length) html += `<div class="astro-section-title">Major Nodes</div><div class="astro-grid">${major.map(n => astroNodeCard(n, "Major · ")).join("")}</div>`;
  if (minor.length) html += `<div class="astro-section-title">Minor Nodes</div><div class="astro-grid">${minor.map(n => astroNodeCard(n, "")).join("")}</div>`;
  if (!html) html = '<div class="muted" style="padding:14px 0;">没有匹配的节点。</div>';
  $("#astroNodeList").innerHTML = html;
  $("#astroFoot").textContent = `${c.name}：显示 Major ${major.length} / ${(c.major || []).length}，Minor ${minor.length} / ${(c.minor || []).length}，已解锁 ${c.unlocked} / ${c.total}。`;
}

function renderAstrology() {
  const p = ASTROLOGY || {};
  if (p.error) {
    $("#astroNodeList").innerHTML = `<div class="muted">星座数据生成失败：${esc(p.error)}</div>`;
    return;
  }
  $("#astroTotal").textContent = fmt((p.constellations || []).length);
  $("#astroMinor").textContent = fmt(p.minor_nodes || 0);
  $("#astroMajor").textContent = fmt(p.major_nodes || 0);
  $("#astroUnlocked").textContent = `${fmt(p.unlocked_nodes || 0)} / ${fmt(p.total_nodes || 0)}`;
  const side = $("#astroConstellations");
  side.innerHTML = (p.constellations || []).map(c => `<button class="astro-entry ${c.id === astroSelectedId ? "active" : ""}" type="button" data-astro="${esc(c.id)}">
    ${esc(c.name)}
    <small>已解锁 ${c.unlocked} / ${c.total}</small>
  </button>`).join("");
  side.querySelectorAll(".astro-entry").forEach(b => b.addEventListener("click", () => {
    astroSelectedId = b.dataset.astro;
    side.querySelectorAll(".astro-entry").forEach(x => x.classList.toggle("active", x === b));
    renderAstroNodes();
  }));
  if (!astroSelectedId && (p.constellations || []).length) astroSelectedId = p.constellations[0].id;
  renderAstroNodes();
}

function rareSourceList(it) {
  const srcs = (it.sources || []).map(s => {
    const lvl = s.level ? ` Lv ${s.level}` : "";
    return `<li><span class="rare-type">${esc(s.type)}</span>${esc(s.source)}${lvl} · ${esc(s.detail || "")}</li>`;
  }).join("");
  return srcs ? `<ul class="rare-sources">${srcs}</ul>` : '<div class="rare-use">暂无来源数据</div>';
}

function rareCard(it) {
  const use = (it.usage || []).length
    ? `<div class="rare-use">用途：${it.usage.map(u => `${esc(u.course)}${u.level ? `（Agility Lv ${u.level}）` : ""}`).join(" / ")}</div>`
    : "";
  const search = [it.name, it.id, ...(it.sources || []).map(s => `${s.type} ${s.source} ${s.detail || ""}`)].join(" ").toLowerCase();
  return `<div class="rare-card" data-search="${esc(search)}">
    <div class="rare-head">
      <span class="rare-name">${esc(it.name)}</span>
      <span class="astro-id">${esc(it.id)}</span>
      <span class="rare-stock">库存 ${fmt(it.qty || 0)}</span>
    </div>
    ${rareSourceList(it)}
    ${use}
  </div>`;
}

function rareEquipCard(it) {
  const bonuses = (it.bonuses || []).map(b => `<div>• ${esc(b)}</div>`).join("");
  const search = [it.name, it.id, it.slot || "", ...(it.bonuses || []),
    ...(it.sources || []).map(s => `${s.type} ${s.source} ${s.detail || ""}`)].join(" ").toLowerCase();
  return `<div class="rare-card" data-search="${esc(search)}">
    <div class="rare-head">
      <span class="rare-name">${esc(it.name)}</span>
      ${it.slot ? `<span class="rare-type">${esc(it.slot)}</span>` : ""}
      <span class="astro-id">${esc(it.id)}</span>
      <span class="rare-stock">库存 ${fmt(it.qty || 0)}</span>
    </div>
    ${bonuses ? `<div class="rare-bonus">${bonuses}</div>` : ""}
    ${rareSourceList(it)}
  </div>`;
}

function lightCard(it) {
  const search = [
    it.name, it.id, it.slot || "", it.light || 0,
    ...(it.sources || []).map(s => `${s.type} ${s.source} ${s.detail || ""}`),
  ].join(" ").toLowerCase();
  return `<div class="rare-card" data-search="${esc(search)}">
    <div class="rare-head">
      <span class="rare-name">${esc(it.name)}</span>
      <span class="light-badge">光照 +${fmt(it.light || 0)}</span>
      ${it.slot ? `<span class="rare-type">${esc(it.slot)}</span>` : ""}
      <span class="astro-id">${esc(it.id)}</span>
      <span class="rare-stock"><span class="${it.found ? "rare-state-owned" : "rare-state-missing"}">${it.found ? "已获取" : "未获取"}</span> · 库存 ${fmt(it.qty || 0)}</span>
    </div>
    ${rareSourceList(it)}
  </div>`;
}

function rareFilterSkill() {
  const q = ($("#rareEquipSearch").value || "").trim().toLowerCase();
  document.querySelectorAll("#rareSkillList .rare-card").forEach(el => {
    el.style.display = (!q || (el.dataset.search || "").includes(q)) ? "" : "none";
  });
}

function renderRareSkill(skill) {
  const p = RARE_ITEMS || {};
  const group = (p.skill_equipment || []).find(g => g.skill === skill);
  if (!group) return;
  const items = group.items || [];
  $("#rareSkillTitle").textContent = `${skill} 装备来源`;
  $("#rareSkillSub").textContent = `共 ${items.length} 件对该技能提供加成的装备（只列非战斗技能），分为不消耗与消耗品。`;
  const perma = items.filter(it => !it.consumable);
  const cons = items.filter(it => it.consumable);
  const bySlot = arr => {
    const m = new Map();
    arr.forEach(it => {
      const slot = it.slot || "Other";
      if (!m.has(slot)) m.set(slot, []);
      m.get(slot).push(it);
    });
    return [...m.keys()].sort().map(slot => `<h3 class="rare-slot">${esc(slot)}</h3>
      <div class="rare-list">${m.get(slot).map(rareEquipCard).join("")}</div>`).join("");
  };
  const section = (title, arr, empty) => `<section class="rare-section">
    <h2>${title}</h2>
    ${arr.length ? bySlot(arr) : `<div class="muted">${empty}</div>`}
  </section>`;
  $("#rareSkillList").innerHTML = items.length
    ? section("不消耗", perma, "暂无该技能的永久装备") + section("消耗品", cons, "暂无该技能的消耗品")
    : '<div class="muted">暂无数据</div>';
  $("#rareSkillFoot").textContent = "装备来源按当前数据扫描（Recipe / Combat / Thieving / Shop / Quest / Dungeon / Openable 等）。";
  rareFilterSkill();
}

function rareSelect(value) {
  document.querySelectorAll(".rare-entry").forEach(x => x.classList.toggle("active", x.dataset.rare === value));
  const overview = value === "overview";
  const combat = value === "combat";
  const light = value === "light";
  $("#rarePaneOverview").classList.toggle("active", overview);
  $("#rarePaneSkill").classList.toggle("active", !overview && !combat && !light);
  $("#rarePaneCombat").classList.toggle("active", combat);
  $("#rarePaneLight").classList.toggle("active", light);
  if (combat) renderRareCombat();
  else if (light) renderRareLight();
  else if (!overview) renderRareSkill(value);
}

function renderRareCombat() {
  const p = RARE_ITEMS || {};
  const rows = p.combat_drops || [];
  if (p.error) {
    $("#rareCombatMonsterCount").textContent = "—";
    $("#rareCombatItemCount").textContent = "—";
    $("#rareCombatMinLevel").textContent = "—";
    $("#rareCombatMaxLevel").textContent = "—";
    $("#rareCombatTable tbody").innerHTML = `<tr><td colspan="4" class="muted">稀有物品数据生成失败：${esc(p.error)}</td></tr>`;
    $("#rareCombatFoot").textContent = "";
    return;
  }
  const itemIds = new Set();
  rows.forEach(r => (r.drops || []).forEach(d => itemIds.add(d.id)));
  const levels = rows.map(r => Number(r.combat_level)).filter(Number.isFinite);
  $("#rareCombatMonsterCount").textContent = fmt(rows.length);
  $("#rareCombatItemCount").textContent = fmt(itemIds.size);
  $("#rareCombatMinLevel").textContent = levels.length ? fmt(Math.min(...levels)) : "—";
  $("#rareCombatMaxLevel").textContent = levels.length ? fmt(Math.max(...levels)) : "—";

  const q = ($("#rareCombatSearch").value || "").trim().toLowerCase();
  const visible = rows.filter(r => {
    if (!q) return true;
    const hay = [
      r.name, r.id, r.style,
      ...(r.locations || []).flatMap(l => [l.name, l.kind]),
      ...(r.drops || []).flatMap(d => [d.name, d.id, d.category, d.chance_text, d.qty_text]),
    ].join(" ").toLowerCase();
    return hay.includes(q);
  });
  $("#rareCombatTable tbody").innerHTML = visible.length ? visible.map(r => `<tr>
    <td class="num"><b>${fmt(r.combat_level)}</b></td>
    <td class="name">${esc(r.name)}<div class="meta">${esc(r.id)} · ${esc(r.style || "?")}</div></td>
    <td>${(r.locations || []).map(l => `<span class="pill">${esc(l.kind)} · ${esc(l.name)}</span>`).join("") || '<span class="muted">—</span>'}</td>
    <td>${(r.drops || []).map(d => `<div class="rare-head" style="margin:4px 0;align-items:baseline;">
      <span class="rare-name">${esc(d.name)}</span>
      <span class="rare-type">${esc(d.category || "稀有物品")}</span>
      <span class="rare-stock">${esc(d.chance_text || "")}${d.qty_text ? ` · ${esc(d.qty_text)}` : ""}</span>
    </div>`).join("")}</td>
  </tr>`).join("") : '<tr><td colspan="4" class="muted">当前没有符合条件的怪物。</td></tr>';
  $("#rareCombatFoot").textContent = `显示 ${visible.length} / ${rows.length} 只怪物，涉及 ${itemIds.size} 件当前尚未获取的稀有物品；按战斗等级升序。`;
}

function renderRareLight() {
  const p = RARE_ITEMS || {};
  const items = p.light_items || [];
  if (p.error) {
    for (const id of ["#rareLightCount", "#rareLightOwned", "#rareLightMissing", "#rareLightMax"]) {
      $(id).textContent = "—";
    }
    $("#rareLightList").innerHTML = `<div class="muted">光照物品数据生成失败：${esc(p.error)}</div>`;
    $("#rareLightFoot").textContent = "";
    return;
  }
  const owned = items.filter(it => it.found).length;
  $("#rareLightCount").textContent = fmt(items.length);
  $("#rareLightOwned").textContent = fmt(owned);
  $("#rareLightMissing").textContent = fmt(items.length - owned);
  $("#rareLightMax").textContent = items.length
    ? fmt(Math.max(...items.map(it => Number(it.light) || 0)))
    : "—";

  const q = ($("#rareLightSearch").value || "").trim().toLowerCase();
  const visible = items.filter(it => {
    if (!q) return true;
    const hay = [
      it.name, it.id, it.slot || "", it.light || 0, it.found ? "已获取" : "未获取",
      ...(it.sources || []).map(s => `${s.type} ${s.source} ${s.detail || ""}`),
    ].join(" ").toLowerCase();
    return hay.includes(q);
  });
  $("#rareLightList").innerHTML = visible.length
    ? visible.map(lightCard).join("")
    : '<div class="muted">当前没有符合条件的光照物品。</div>';
  $("#rareLightFoot").innerHTML = `显示 ${visible.length} / ${items.length} 件光照物品；<span class="rare-state-owned">已获取 ${owned}</span>，<span class="rare-state-missing">未获取 ${items.length - owned}</span>。口径：光照强度为 FlatLight 加成之和；来源按游戏数据扫描（制作、点燃、升级、战斗、偷窃、狩猎、钓鱼、任务、赏金铁砧等）。`;
}

function renderRareItems() {
  const p = RARE_ITEMS || {};
  if (p.error) {
    $("#rareTrees").innerHTML = `<div class="muted">稀有物品数据生成失败：${esc(p.error)}</div>`;
    return;
  }
  const trees = p.tree_seeds || [];
  const flowers = p.flower_seeds || [];
  const maps = p.maps || [];
  $("#rareTreeCount").textContent = fmt(trees.length);
  $("#rareFlowerCount").textContent = fmt(flowers.length);
  $("#rareMapCount").textContent = fmt(maps.length);
  const allItems = [...trees, ...flowers, ...maps];
  $("#rareStockTotal").textContent = fmt(allItems.reduce((a, it) => a + (it.qty || 0), 0));
  $("#rareTrees").innerHTML = trees.map(rareCard).join("");
  $("#rareFlowers").innerHTML = flowers.map(rareCard).join("");
  $("#rareMaps").innerHTML = maps.map(rareCard).join("");
  const skillEquip = p.skill_equipment || [];
  $("#rareSkillEntries").innerHTML = skillEquip.length
    ? skillEquip.map(g => `<button class="rare-entry" type="button" data-rare="${esc(g.skill)}">${esc(g.skill)}<small>${(g.items || []).length} 件装备</small></button>`).join("")
    : '<div class="muted" style="padding:4px 8px;font-size:12px;">暂无数据</div>';
  document.querySelectorAll(".rare-entry").forEach(b => b.addEventListener("click", () => rareSelect(b.dataset.rare)));
  const q = ($("#rareSearch").value || "").trim().toLowerCase();
  document.querySelectorAll("#rarePaneOverview .rare-card").forEach(el => {
    el.style.display = (!q || (el.dataset.search || "").includes(q)) ? "" : "none";
  });
  $("#rareFoot").textContent = `共 ${allItems.length} 项稀有物品；来源按当前数据扫描（Woodcutting / Thieving / Hunting / Combat / Recipe / Shop / Openable / Quest / Dungeon）。`;
}

function renderRunecraftingMastery() {
  const m = (RUNECRAFTING_PLAN || {}).mastery || {};
  const tbody = $("#runecraftingMasteryTable tbody");
  if (m.error) {
    tbody.innerHTML = `<tr><td colspan="6" class="muted">Mastery 规划计算失败：${esc(m.error)}</td></tr>`;
    $("#runecraftingMasteryFoot").textContent = "请检查 mastery_data.py 与存档。";
    return;
  }
  $("#rcMasteryCurrent").textContent = fmt(m.current_points || 0);
  $("#rcMasteryTarget").textContent = m.target_points != null ? fmt(m.target_points) : "—";
  $("#rcMasteryNeed").textContent = fmt(m.need || 0);
  $("#rcMasteryTime").textContent = fmtDur(Number(m.seconds || 0));
  const steps = m.steps || [];
  tbody.innerHTML = steps.length ? steps.map(s => `<tr>
    <td class="name">${s.kind === "artisan" ? '<span class="rare-type">配方</span>' : ""}${esc(s.item_name || s.item)}</td>
    <td class="num">${fmt(Math.floor(s.current || 0))}</td>
    <td class="num muted">${fmt(s.bank || 0)}</td>
    <td class="num">${fmt(s.threshold || 0)}</td>
    <td class="num">${fmt(s.points || 0)}</td>
    <td class="num">${fmtDur(Number(s.seconds || 0))}</td>
    <td><span class="astro-id">${esc((s.tasks || []).join(", "))}</span></td>
  </tr>`).join("") : '<tr><td colspan="7" class="muted">当前已满足目标点数，或没有可用的 Runecrafting 任务。</td></tr>';
  const targetTxt = m.target_points != null ? fmt(m.target_points) : "—";
  $("#runecraftingMasteryFoot").textContent = `当前 ${fmt(m.current_points || 0)} / ${targetTxt} 分；本组合预计获得 ${fmt(m.gain || 0)} 分，预计耗时 ${fmtDur(Number(m.seconds || 0))}。任务进度来自 RunecraftingItemGained（累计获得，符文按物品、装备按配方产品累计），不是银行库存；银行库存单独列在右侧。`;
}

function fmtMasteryDur(sec) {
  sec = Math.max(0, Number(sec || 0));
  if (sec < 60) return `${sec.toFixed(0)} 秒`;
  if (sec < 3600) return `${(sec / 60).toFixed(1)} 分`;
  if (sec < 86400) return `${(sec / 3600).toFixed(1)} 小时`;
  return `${(sec / 86400).toFixed(1)} 天`;
}

function masteryNodeStatus(node) {
  if (node.is_current) return ["current", "当前"];
  if (node.reached_now) return ["reached", "已达成"];
  if (node.error) return ["unreachable", "存在阻塞"];
  if (node.is_next) return ["next", "下一节点"];
  return ["future", "可抵达"];
}

function masteryNodeHtml(plan, node) {
  const [cls, statusText] = masteryNodeStatus(node);
  const bonuses = (node.bonus || []).map(b => `<span class="mastery-bonus-pill">${esc(b)}</span>`).join("");
  let meta = [];
  if (node.is_current) {
    meta.push("当前专精阶级");
  } else if (node.reached_now) {
    meta.push("已经在当前存档达到");
  } else {
    meta.push(`从当前还需 ${fmt(Math.max(0, node.target_points - plan.current_points))} 点`);
    if (node.end_event != null) meta.push(`预计 ${fmtMasteryDur(node.seconds)}`);
    else if (node.partial_end) meta.push(`可先推进 ${fmt(node.partial_points || 0)} 点`);
  }
  let details = "";
  const routeEnd = node.end_event != null && node.end_event > 0 ? node.end_event : (node.partial_end || 0);
  if (routeEnd > 0) {
    const summary = node.error
      ? `查看可先行推进的路径（${routeEnd} 步）`
      : `查看抵达路径（${routeEnd} 步）`;
    details = `<details class="mastery-route-details" data-mastery-skill="${esc(plan.skill)}" data-end="${routeEnd}"${node.is_next ? " open" : ""}>
      <summary>${summary}</summary>
      <div class="mastery-path-host"></div>
    </details>`;
  }
  return `<div class="mastery-node ${cls}">
    <div class="mastery-node-top">
      <span class="mastery-node-name">${esc(node.name)}</span>
      <span class="mastery-node-pct">${fmt(node.target_points)} 点 · ${(Number(node.percent || 0) * 100).toFixed(0)}%</span>
      <span class="mastery-badge ${cls}">${statusText}</span>
    </div>
    <div class="mastery-bonus">${bonuses || '<span class="muted">—</span>'}</div>
    <div class="mastery-node-meta">${esc(meta.join(" · "))}</div>
    ${node.error ? `<div class="mastery-node-error">${esc(node.error)}</div>` : ""}
    ${details}
  </div>`;
}

function masteryPathTable(plan, endEvent) {
  const events = (plan.route || []).slice(0, endEvent);
  if (!events.length) return '<div class="muted">当前没有可展示的推进事件。</div>';
  const rows = events.map((ev, index) => {
    const tasks = (ev.tasks || []).map(t => {
      const hasProgress = t.current != null && t.target != null;
      const progress = hasProgress ? `（还差 ${fmt(Math.max(0, Number(t.target) - Number(t.current)))}）` : "";
      return `<div class="mastery-path-task">${esc(t.label)}${progress} <span class="muted">+${fmt(t.points)}</span></div>`;
    }).join("");
    const taskCell = tasks || `<span class="muted">升级至 Lv ${esc(ev.level)}</span>`;
    return `<tr>
      <td class="num">${index + 1}</td>
      <td>${esc(ev.action)}${ev.level_up && !(ev.tasks || []).length ? '<div class="muted">升级 / 解锁</div>' : ""}</td>
      <td class="num">${fmtMasteryDur(ev.seconds)}</td>
      <td>${taskCell}</td>
      <td class="num">+${fmt(ev.points || 0)}</td>
      <td class="num">${fmt(ev.cum_points || 0)}</td>
      <td class="num">${fmtMasteryDur(ev.cum_seconds || 0)}</td>
    </tr>`;
  }).join("");
  return `<div class="mastery-path-wrap"><table class="mastery-path-table">
    <thead><tr><th>#</th><th>动作</th><th class="num">耗时</th><th>完成的 Mastery 任务</th><th class="num">点数</th><th class="num">累计点数</th><th class="num">累计时间</th></tr></thead>
    <tbody>${rows}</tbody>
  </table></div>
  <div class="mastery-path-note">时间为该步事件推进的模拟耗时；累计点数与累计时间均从当前存档状态开始计算。升级解锁步显示为“升级 / 解锁”。</div>`;
}

function masteryBlockedHtml(plan) {
  const blocked = (plan.tasks || []).filter(task => !task.done && task.seconds == null);
  if (!blocked.length) return "";
  const rows = blocked
    .sort((a, b) => {
      const at = a.theory_seconds != null ? 1 : 0;
      const bt = b.theory_seconds != null ? 1 : 0;
      if (at !== bt) return bt - at;
      return Number(b.points || 0) - Number(a.points || 0);
    })
    .map(task => {
      const remaining = Math.max(0, Number(task.target || 0) - Number(task.current || 0));
      const theory = task.theory_seconds != null
        ? `<span class="theory">${fmtMasteryDur(task.theory_seconds)}</span>${task.theory_action ? `<div class="muted">${esc(task.theory_action)}</div>` : ""}`
        : '<span class="muted">—</span>';
      return `<tr>
        <td>${esc(task.label)}</td>
        <td class="num">${fmt(remaining)}</td>
        <td>${esc(task.blocker || "")}</td>
        <td class="num">${theory}</td>
      </tr>`;
    }).join("");
  return `<details class="mastery-blocked-details">
    <summary>查看阻塞任务与理论参考（${blocked.length} 项）</summary>
    <div class="mastery-blocked-wrap"><table class="mastery-blocked-table">
      <thead><tr><th>Mastery 任务</th><th class="num">还差</th><th>当前阻塞原因</th><th class="num">理论参考</th></tr></thead>
      <tbody>${rows}</tbody>
    </table></div>
    <div class="mastery-path-note">“理论参考”仅在当前没有符合条件的已解锁敌人时，用当前装备等级对可用敌人（含尚未解锁区域）做的初步估算；不会进入可执行路径，也不代表当前可以直接完成。</div>
  </details>`;
}

function populateMasteryPath(details) {
  if (!details.open) return;
  const host = details.querySelector(".mastery-path-host");
  if (!host || host.dataset.loaded === "1") return;
  const plan = (MASTERY_PLAN.skills || []).find(p => p.skill === details.dataset.masterySkill);
  if (!plan) {
    host.textContent = "数据缺失。";
    host.dataset.loaded = "1";
    return;
  }
  host.innerHTML = masteryPathTable(plan, Number(details.dataset.end || 0));
  host.dataset.loaded = "1";
}

function masterySkillPaneHtml(plan) {
  const id = `mastery-pane-${esc(plan.skill)}`;
  if (plan.error) {
    return `<div id="${id}" class="mastery-skill-pane">
      <div class="mastery-skill-head"><h2>${esc(plan.label || plan.skill)}</h2></div>
      <div class="plan-note">专精规划计算失败：${esc(plan.error)}</div>
    </div>`;
  }
  const nodes = plan.nodes || [];
  const next = nodes.find(n => n.is_next);
  const nextNeed = next ? Math.max(0, next.target_points - plan.current_points) : null;
  const nextTime = next && next.end_event != null ? fmtMasteryDur(next.seconds) : (next && next.error ? "存在阻塞" : "—");
  const cards = [
    ["当前阶级", plan.current_rank || "—", true],
    ["当前点数", `${fmt(plan.current_points)} / ${fmt(plan.total_points)}`, false],
    ["下一节点", next ? next.name : "已全部达成", true],
    ["距下一节点", nextNeed != null ? fmt(nextNeed) : "—", false],
    ["预计耗时", nextTime, false],
    ["当前技能等级", `Lv ${plan.level}`, false],
  ].map(([k, v, compact]) => `<div class="card"><div class="k">${esc(k)}</div><div class="v${compact ? " compact" : ""}">${esc(v)}</div></div>`).join("");
  const nodeHtml = nodes.map(node => masteryNodeHtml(plan, node)).join("");
  const modelText = plan.model === "event" ? "事件模拟" : "逐项估算";
  const modelNote = plan.model_note ? `<div class="plan-note mastery-model-note">${esc(plan.model_note)}</div>` : "";
  const blockerNote = plan.blocked_examples && plan.blocked_examples.length
    ? `<div class="plan-note mastery-blocker-note">尚有 ${fmt(plan.blockers || plan.blocked_examples.length)} 项任务不在当前可执行路径中（缺少前置、未解锁或装备不足），例如：${esc(plan.blocked_examples.join("、"))}。</div>`
    : "";
  const blockedHtml = masteryBlockedHtml(plan);
  const sourceText = plan.model === "event"
    ? "来源：当前装备、已购商店升级、宠物、占星节点、装备套装；当前专精阶级加成随路线推进自动更新。"
    : "来源：当前存档装备/工具带、已购商店升级、宠物、占星节点、装备套装、当前专精阶级；逐项估算不会随路线自动更新阶级或换装。";
  return `<div id="${id}" class="mastery-skill-pane">
    <div class="mastery-skill-head">
      <h2>${esc(plan.label || plan.skill)} Mastery 节点</h2>
      <span class="plan-hint">${modelText} · ${nodes.length} 个节点 · 当前 ${fmt(plan.current_points)} / ${fmt(plan.total_points)} 点</span>
    </div>
    <div class="cards">${cards}</div>
    ${modelNote}
    ${blockerNote}
    ${blockedHtml}
    <div class="mastery-node-list">${nodeHtml}</div>
    <div class="mastery-source">${esc(sourceText)}</div>
  </div>`;
}

function synergyXpText(xp) {
  return ((xp || []).map(item => esc(item.label || item.skill)).join("、")) || "—";
}

function synergySkillsText(skills) {
  return ((skills || []).map(item => `${esc(item.label || item.skill)} ${fmt(item.count)}项/${fmt(item.points)}点`).join("；")) || "—";
}

function synergyTargetHtml(target) {
  if (!target) return "—";
  const style = target.style ? `［${esc(target.style)}］` : "";
  return `${esc(target.name)}${style}<br><span class="muted">${esc(target.source || "")}</span>`;
}

function synergyFlags(group) {
  const flags = [];
  if (group.needs_prayer) flags.push("需祈祷");
  if (group.needs_slayer) flags.push("需 Slayer 任务");
  if (group.unknown_time) flags.push("含未建模时间");
  return flags.length ? ` <span class="muted">（${esc(flags.join("，"))}）</span>` : "";
}

function combatRouteTableHtml(steps) {
  const rows = (steps || []).map(step => {
    const tasks = (step.tasks || []).map(task => `<div title="${esc(task.conditions || "")}">${esc(task.skill_label || task.skill)} · ${esc(task.label)}${task.category ? ` <span class="muted">[${esc(task.category)}]</span>` : ""}</div>`).join("");
    return `<tr>
      <td><b>${fmt(step.index)}. ${esc(step.stance)}</b><br><span class="muted">${esc(step.style)}</span><br>${synergyTargetHtml(step.target)}<br><span class="muted">同时 ${fmt(step.group_skill_count)} 个技能</span></td>
      <td>${synergyXpText(step.xp_skills)}</td>
      <td class="num">${fmtMasteryDur(step.seconds)}</td>
      <td>${tasks || "—"}</td>
      <td class="num">${fmt(step.points)}</td>
      <td class="num">${fmt(step.cum_points)}</td>
      <td class="num">${fmtMasteryDur(step.cum_seconds)}</td>
    </tr>`;
  }).join("");
  return `<div class="mastery-path-wrap"><table class="mastery-path-table mastery-synergy-table">
    <thead><tr><th>姿态 / 目标</th><th>技能经验</th><th class="num">耗时</th><th>完成的专精任务</th><th class="num">点数</th><th class="num">累计点数</th><th class="num">累计时间</th></tr></thead>
    <tbody>${rows || '<tr><td colspan="7" class="muted">没有路线步骤。</td></tr>'}</tbody>
  </table></div>`;
}

function combatRouteSectionHtml(route) {
  if (!route) return "";
  if (route.error) {
    return `<h3 class="mastery-synergy-title">联合顺序路线</h3>
      <div class="plan-note">路线生成失败：${esc(route.error)}</div>`;
  }
  const steps = route.steps || [];
  const preview = steps.slice(0, 20);
  const previewNote = steps.length > preview.length
    ? `当前只显示前 ${fmt(preview.length)} 步，完整路线可在下方展开。`
    : "";
  const stopMap = {
    all_done: "全部可计时任务完成",
    no_joint_group: "剩余任务无法组成至少 2 个技能的共同组",
    no_completion: "没有可完成的任务",
    step_limit: "达到步数上限",
  };
  const stopText = stopMap[route.stop_reason] || route.stop_reason || "—";
  const done = Math.max(0, Number(route.start_tasks || 0) - Number(route.remaining_tasks || 0));
  const cards = [
    ["完整步骤", fmt(route.total_steps || 0), false],
    ["已完成任务", `${fmt(done)} / ${fmt(route.start_tasks || 0)}`, false],
    ["合计点", fmt(route.total_points || 0), false],
    ["预计总时间", fmtMasteryDur(route.total_seconds || 0), false],
    ["剩余未入组", fmt(route.remaining_tasks || 0), false],
  ].map(([k, v, compact]) => `<div class="card"><div class="k">${esc(k)}</div><div class="v${compact ? " compact" : ""}">${esc(v)}</div></div>`).join("");
  const full = steps.length > preview.length
    ? `<details class="mastery-blocked-details"><summary>展开完整路线（${fmt(steps.length)} 步）</summary>${combatRouteTableHtml(steps)}</details>`
    : "";
  const remaining = route.remaining || [];
  const remainingHtml = remaining.length
    ? `<details class="mastery-blocked-details"><summary>剩余未入组任务（${fmt(remaining.length)} 项）</summary>
      <div class="mastery-blocked-wrap"><table class="mastery-blocked-table">
        <thead><tr><th>技能</th><th>专精任务</th><th>条件</th><th class="num">还差</th></tr></thead>
        <tbody>${remaining.map(task => `<tr>
          <td>${esc(task.skill_label || task.skill)}</td>
          <td>${esc(task.label)}${task.category ? ` <span class="muted">[${esc(task.category)}]</span>` : ""}</td>
          <td>${esc(task.conditions || "—")}</td>
          <td class="num">${fmt(Math.ceil(task.remaining || 0))}</td>
        </tr>`).join("")}</tbody>
      </table></div>
    </details>`
    : "";
  return `<div id="combatSynergyRoute"><h3 class="mastery-synergy-title">联合顺序路线</h3>
    <div class="plan-note">${esc(route.note || "")}</div>
    <div class="cards">${cards}</div>
    <div class="plan-note">完整路线结束原因：${esc(stopText)}。${esc(previewNote)}</div>
    ${preview.length ? combatRouteTableHtml(preview) : '<div class="plan-note">当前没有可排列的联合路线。</div>'}
    ${full}
    ${remainingHtml}</div>`;
}

function combatSynergyPaneHtml() {
  const data = MASTERY_PLAN && MASTERY_PLAN.combat_synergy;
  if (!data) return "";
  if (data.error) {
    return `<div id="mastery-pane-__combat_synergy" class="mastery-skill-pane">
      <div class="mastery-skill-head"><h2>战斗联合训练</h2></div>
      <div class="plan-note">战斗联合训练数据生成失败：${esc(data.error)}</div>
    </div>`;
  }
  const stances = data.stances || [];
  const groups = data.groups || [];
  const stanceRows = stances.map(stance => {
    const group = stance.group;
    if (!group) {
      return `<tr>
        <td><b>${esc(stance.stance)}</b><br><span class="muted">${esc(stance.style)}</span></td>
        <td>${synergyXpText(stance.xp_skills)}</td>
        <td>—</td><td>—</td><td class="num">—</td><td class="num">—</td><td class="num">—</td>
      </tr>`;
    }
    return `<tr>
      <td><b>${esc(stance.stance)}</b><br><span class="muted">${esc(stance.style)}</span></td>
      <td>${synergyXpText(stance.xp_skills)}</td>
      <td>${synergySkillsText(group.skills)}${synergyFlags(group)}</td>
      <td>${synergyTargetHtml(group.target)}</td>
      <td class="num">${fmt(group.points)}</td>
      <td class="num">${fmt(Math.round(group.point_rate || 0))}</td>
      <td class="num">${group.seconds != null ? fmtMasteryDur(group.seconds) : "—"}${group.unknown_time ? '<br><span class="muted">未含未建模任务</span>' : ""}</td>
    </tr>`;
  }).join("");
  const groupDetails = groups.map(group => {
    const taskRows = (group.tasks || []).map(task => `<tr>
      <td>${esc(task.skill_label || task.skill)}</td>
      <td>${esc(task.label)}${task.category ? ` <span class="muted">[${esc(task.category)}]</span>` : ""}</td>
      <td>${esc(task.conditions || "—")}</td>
      <td class="num">${fmt(Math.ceil(task.remaining || 0))}</td>
      <td class="num">${task.seconds == null ? "未建模" : fmtMasteryDur(task.seconds)}</td>
    </tr>`).join("");
    const summary = `${group.stance}（${group.style}）· ${group.target.name} · ${fmt(group.skill_count)} 个专精 / ${fmt(group.points)} 点 · 当前 ${fmt(Math.round(group.point_rate || 0))} 点/时`;
    return `<details class="mastery-blocked-details mastery-synergy-group">
      <summary>${esc(summary)}</summary>
      <div class="plan-note" style="margin:6px 0;">技能经验：${synergyXpText(group.xp_skills)}；可推进专精：${synergySkillsText(group.skills)}${synergyFlags(group)}<br>目标：${synergyTargetHtml(group.target)}</div>
      <div class="mastery-blocked-wrap"><table class="mastery-blocked-table">
        <thead><tr><th>技能</th><th>专精任务</th><th>条件</th><th class="num">还差</th><th class="num">预计耗时</th></tr></thead>
        <tbody>${taskRows}</tbody>
      </table></div>
    </details>`;
  }).join("");
  return `<div id="mastery-pane-__combat_synergy" class="mastery-skill-pane">
    <div class="mastery-skill-head">
      <h2>战斗联合训练</h2>
      <span class="plan-hint">${fmt(stances.length)} 个攻击姿态 · 当前可同时推进的专精任务</span>
    </div>
    <div class="plan-note">${esc(data.note || "")}</div>
    <h3 class="mastery-synergy-title">各姿态协同</h3>
    <div class="mastery-path-wrap"><table class="mastery-path-table mastery-synergy-table">
      <thead><tr><th>姿态</th><th>技能经验</th><th>可推进专精任务</th><th>推荐目标</th><th class="num">合计点</th><th class="num">当前点/时</th><th class="num">全部完成</th></tr></thead>
      <tbody>${stanceRows || '<tr><td colspan="7" class="muted">当前没有可同时推进的战斗专精任务。</td></tr>'}</tbody>
    </table></div>
    ${combatRouteSectionHtml(data.route)}
    <h3 class="mastery-synergy-title">推荐联合目标</h3>
    ${groupDetails || '<div class="plan-note">当前没有两个以上专精可同时推进的目标。</div>'}
  </div>`;
}

function activateMasterySkill(skill) {
  document.querySelectorAll(".mastery-skill-btn").forEach(b => b.classList.toggle("active", b.dataset.masterySkill === skill));
  document.querySelectorAll(".mastery-skill-pane").forEach(p => p.classList.toggle("active", p.id === "mastery-pane-" + skill));
  if (skill !== "__combat_synergy") {
    try { localStorage.setItem(MASTERY_SKILL_KEY, skill); } catch (e) {}
  }
}

function masteryGroupOf(skill) {
  return MASTERY_GROUPS.find(group => group.skills.includes(skill)) || null;
}

function renderMasterySkillTabs(groupKey, preferredSkill) {
  const tabs = $("#masterySkillTabs");
  const plans = (MASTERY_PLAN && MASTERY_PLAN.skills) || [];
  const bySkill = Object.fromEntries(plans.map(p => [p.skill, p]));
  const group = MASTERY_GROUPS.find(item => item.key === groupKey) || MASTERY_GROUPS[0];
  const skills = group.skills.filter(skill => bySkill[skill]);
  const synergyTab = group.key === "combat" && MASTERY_PLAN && MASTERY_PLAN.combat_synergy
    ? `<button class="plan-subtab mastery-skill-btn${preferredSkill === "__combat_synergy" ? " active" : ""}" type="button" data-mastery-skill="__combat_synergy">联合训练</button>`
    : "";
  tabs.innerHTML = synergyTab + skills.map(skill => {
    const plan = bySkill[skill];
    return `<button class="plan-subtab mastery-skill-btn${skill === preferredSkill ? " active" : ""}" type="button" data-mastery-skill="${esc(skill)}">${esc(plan.label || skill)}</button>`;
  }).join("");
  tabs.querySelectorAll(".mastery-skill-btn").forEach(btn => {
    btn.addEventListener("click", () => activateMasterySkill(btn.dataset.masterySkill));
  });
}

function activateMasteryGroup(groupKey, preferredSkill) {
  const group = MASTERY_GROUPS.find(item => item.key === groupKey) || MASTERY_GROUPS[0];
  document.querySelectorAll(".mastery-group-btn").forEach(btn => btn.classList.toggle("active", btn.dataset.masteryGroup === group.key));
  const plans = (MASTERY_PLAN && MASTERY_PLAN.skills) || [];
  const available = group.skills.filter(skill => plans.some(p => p.skill === skill));
  let skill = preferredSkill && available.includes(preferredSkill) ? preferredSkill : null;
  if (!skill) {
    try {
      const savedSkill = localStorage.getItem(MASTERY_SKILL_KEY);
      if (savedSkill && available.includes(savedSkill)) skill = savedSkill;
    } catch (e) {}
  }
  if (!skill) skill = available[0] || "";
  renderMasterySkillTabs(group.key, skill);
  if (skill) activateMasterySkill(skill);
  try { localStorage.setItem(MASTERY_GROUP_KEY, group.key); } catch (e) {}
}

function renderMasteryPlan() {
  const groupTabs = $("#masteryGroupTabs");
  const tabs = $("#masterySkillTabs");
  const panes = $("#masterySkillPanes");
  const plans = (MASTERY_PLAN && MASTERY_PLAN.skills) || [];
  if ((MASTERY_PLAN && MASTERY_PLAN.error) || !plans.length) {
    groupTabs.innerHTML = "";
    tabs.innerHTML = "";
    panes.innerHTML = `<div class="plan-note">专精规划数据生成失败：${esc((MASTERY_PLAN && MASTERY_PLAN.error) || "没有可用技能")}</div>`;
    return;
  }
  groupTabs.innerHTML = MASTERY_GROUPS
    .filter(group => group.skills.some(skill => plans.some(plan => plan.skill === skill)))
    .map(group => `<button class="plan-subtab mastery-group-btn" type="button" data-mastery-group="${esc(group.key)}">${esc(group.label)}</button>`)
    .join("");
  groupTabs.querySelectorAll(".mastery-group-btn").forEach(btn => {
    btn.addEventListener("click", () => activateMasteryGroup(btn.dataset.masteryGroup));
  });
  panes.innerHTML = plans.map(p => masterySkillPaneHtml(p)).join("") + combatSynergyPaneHtml();
  panes.querySelectorAll("details.mastery-route-details").forEach(d => {
    d.addEventListener("toggle", () => {
      if (d.open) populateMasteryPath(d);
    });
    if (d.open) populateMasteryPath(d);
  });
  let initialGroup = MASTERY_GROUPS[0].key;
  let initialSkill = plans[0].skill;
  try {
    const saved = localStorage.getItem(MASTERY_SKILL_KEY);
    if (saved && plans.some(p => p.skill === saved)) {
      initialSkill = saved;
      const group = masteryGroupOf(saved);
      if (group) initialGroup = group.key;
    }
    const savedGroup = localStorage.getItem(MASTERY_GROUP_KEY);
    if (savedGroup && MASTERY_GROUPS.some(group => group.key === savedGroup)) {
      const savedGroupObj = MASTERY_GROUPS.find(group => group.key === savedGroup);
      if (savedGroupObj.skills.some(skill => plans.some(plan => plan.skill === skill))) {
        if (!masteryGroupOf(initialSkill) || masteryGroupOf(initialSkill).key !== savedGroup) {
          initialGroup = savedGroup;
          initialSkill = savedGroupObj.skills.find(skill => plans.some(plan => plan.skill === skill));
        }
      }
    }
  } catch (e) {}
  activateMasteryGroup(initialGroup, initialSkill);
}

$("#appVersion").textContent = "v" + META.version;
$("#saveName").textContent = META.save_name;
$("#filter").value = "missing";
$("#questFilter").value = "current";
renderOverview();
renderQuests();
renderCraftingPlan();
renderAgilityPlan();
renderAgilityLevelPlan();
renderRunecraftingPlan();
renderRunecraftingMastery();
renderMasteryPlan();
renderHerblorePlan();
renderFletchingPlan();
renderBeastcraftingPlan();
renderSmithingPlan();
renderHuntingPlan();
renderAstrology();
renderRareItems();
renderRareCombat();
renderRareLight();
buildBankTagFilter();
renderBank();
buildCategoryFilter();
buildTable();
renderSummary();
renderMaterials();
applyFilter();

$("#search").addEventListener("input", applyFilter);
$("#filter").addEventListener("change", applyFilter);
$("#catFilter").addEventListener("change", () => {
  try { localStorage.setItem(SHOP_CAT_KEY, $("#catFilter").value); } catch (e) {}
  applyFilter();
});
$("#onlyGap").addEventListener("change", renderMaterials);
async function updateSave() {
  const btn = $("#updateBtn");
  const oldText = btn.textContent;
  btn.disabled = true;
  btn.textContent = "更新中…";
  try {
    const res = await fetch("/api/update", { method: "POST" });
    const data = await res.json().catch(() => ({ ok: false, message: "服务器返回异常" }));
    if (!res.ok || !data.ok) throw new Error(data.message || ("HTTP " + res.status));
    try { localStorage.removeItem(STORAGE_KEY); } catch (e) {}
    btn.textContent = "已更新，正在刷新…";
    location.reload();
  } catch (e) {
    btn.disabled = false;
    btn.textContent = oldText;
    alert("更新失败：" + e.message + "\n\n请先运行：python3 -I melvor2helper_server.py\n然后用它打开的本地地址访问页面。");
  }
}
$("#updateBtn").addEventListener("click", updateSave);
$("#bankSearch").addEventListener("input", renderBank);
$("#bankSort").addEventListener("change", renderBank);
$("#bankTag").addEventListener("change", renderBank);
$("#questSearch").addEventListener("input", renderQuests);
$("#questFilter").addEventListener("change", renderQuests);
$("#astroSearch").addEventListener("input", renderAstroNodes);
$("#astroFilter").addEventListener("change", renderAstroNodes);
$("#rareSearch").addEventListener("input", renderRareItems);
$("#rareEquipSearch").addEventListener("input", rareFilterSkill);
$("#rareCombatSearch").addEventListener("input", renderRareCombat);
$("#rareLightSearch").addEventListener("input", renderRareLight);
document.querySelectorAll(".plan-entry").forEach(b => b.addEventListener("click", () => {
  document.querySelectorAll(".plan-entry").forEach(x => x.classList.toggle("active", x === b));
  document.querySelectorAll(".plan-pane").forEach(p => p.classList.toggle("active", p.id === "plan-" + b.dataset.plan));
  try { localStorage.setItem(PLAN_ENTRY_KEY, b.dataset.plan); } catch (e) {}
}));
document.querySelectorAll(".plan-subtab").forEach(b => b.addEventListener("click", () => {
  const pane = b.closest(".plan-pane");
  if (!pane) return;
  pane.querySelectorAll(".plan-subtab").forEach(x => x.classList.toggle("active", x === b));
  pane.querySelectorAll(".plan-subpane").forEach(p => p.classList.toggle("active", p.id === "agility-pane-" + b.dataset.agilityPane));
  try { localStorage.setItem(AGILITY_SUBTAB_KEY, b.dataset.agilityPane); } catch (e) {}
}));
document.querySelectorAll(".tab-btn").forEach(b => b.addEventListener("click", () => activateTab(b.dataset.tab)));
try {
  const savedPlan = localStorage.getItem(PLAN_ENTRY_KEY);
  if (savedPlan) {
    const btn = document.querySelector(`.plan-entry[data-plan="${CSS.escape(savedPlan)}"]`);
    if (btn) btn.click();
  }
  const savedSub = localStorage.getItem(AGILITY_SUBTAB_KEY);
  if (savedSub) {
    const btn = document.querySelector(`.plan-subtab[data-agility-pane="${CSS.escape(savedSub)}"]`);
    if (btn) btn.click();
  }
} catch (e) {}
activateTab(localStorage.getItem(TAB_KEY) || "overview");
</script>
</body>
</html>
"""


if __name__ == "__main__":
    main()
