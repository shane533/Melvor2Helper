#!/usr/bin/env python3
"""Melvor Idle 2 · Cooking 升级路线规划器（当前库存 + 商店转换）

依赖：
  - MelvorBase.json          静态数据
  - save_decoded.bin         解压后的存档（decode_save.py 的解压产物）

用法：
  python3 -I cooking_plan.py --bin save_decoded.bin
  python3 -I cooking_plan.py --bin save_decoded.bin --target 99 --min-rate 15000
  python3 -I cooking_plan.py --bin save_decoded.bin --no-shop
  python3 -I cooking_plan.py --bin save_decoded.bin --no-buy-water

机制（反编译 CookingActionComponent 确认）：
  * 每次动作固定 BaseInterval（当前全部 3s）。
  * XP 只在成功时结算：BaseExperience × SuccessChance。
  * SuccessChance = clamp((69 + Proficiency) / (69 + Difficulty), 0, 1)。
  * Proficiency = Cooking 等级 + Σ FlatProficiency（全局/分类匹配）。
  * XP/小时 = BaseExperience × SuccessChance × 3600 / Interval。
  * PreservationChance 只影响材料消耗，不影响 XP。

假设：
  * 商店 CookingItemsMaterials 转换（Bread/SweetDough/SoupBase/SushiBase/CakeBase/
    Cheese/BasicDough）已解锁（Cooking MasteryGuild ≥ SkilledChef）。用 --no-shop 关闭。
  * BucketofWater 可用 5 GP/桶购买。用 --no-buy-water 关闭。
  * 当前 CookingPotion 槽为空时，自动假设装备背包里“长期收益最高”的 Cooking 药水；
    用 --no-potion 关闭。
"""
import argparse
import copy
import json
import math
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "MelvorBase.json")

if HERE not in sys.path:
    sys.path.insert(0, HERE)
try:
    import decode_save
    _DECODE_ERR = None
except Exception as exc:  # pragma: no cover
    decode_save = None
    _DECODE_ERR = exc

RAW = json.load(open(DATA, encoding="utf-8"))
OBJ = RAW["Objects"]
RECIPES = {o["Id"]: o for o in OBJ["CookingRecipe"]}
ITEMS = {o["Id"]: o for o in OBJ["Item"]}
SHOP = {o["Id"]: o for o in OBJ["ShopPurchase"]}
PETS = {o["Id"]: o for o in OBJ.get("Pet", [])}
ASTRO = {o["Id"]: o for o in OBJ.get("AstrologyNode", [])}
TOOLBELT_ITEMS = {
    o["Id"] for o in OBJ["Item"]
    if isinstance(o.get("Capabilities"), dict)
    and "MelvorBase:Toolbelt" in o["Capabilities"]
}
SHOP_BASE_ITEMS = {
    i for i, s in SHOP.items()
    if s.get("Subcategory") == "MelvorBase:CookingItemsMaterials"
    and len((s.get("Provides") or {}).get("Items") or []) == 1
}


def short(x):
    return x.split(":", 1)[-1] if isinstance(x, str) else x


# ---------------- 经验曲线 ----------------
def xp_curve(n=130):
    base = 2 ** (1 / 7)
    out, s = [0], 0.0
    for i in range(1, n):
        s += math.floor(i + 300 * base ** i)
        out.append(math.floor(0.25 * s))
    return out


CURVE = xp_curve()


def level_for(xp):
    for lv in range(len(CURVE), 0, -1):
        if xp >= CURVE[lv - 1]:
            return lv
    return 1


# ---------------- 存档解析 ----------------
def has_lp(blob, s):
    """blob 中是否存在长度前缀字符串 s（1 字节长度，<128）。"""
    s = s.encode() if isinstance(s, str) else s
    return len(s) < 128 and bytes([len(s)]) + s in blob


def parse_state(b):
    if decode_save is None:
        raise SystemExit("无法 import decode_save：%s" % _DECODE_ERR)

    header = decode_save.parse_header(b)
    skills = decode_save.parse_skills(b)   # {skill: (xp, level)}
    bank = decode_save.parse_bank(b)

    # Cooking 工具带
    start = b.find(b"MelvorBase:CookingHelmet")
    end = b.find(b"ToolbeltEquipping", start) if start >= 0 else -1
    region = b[start:end] if start >= 0 and end >= 0 else b""
    equipped = {
        i for i in TOOLBELT_ITEMS
        if has_lp(region, "MelvorBase:" + i)
    }

    # 已购商店升级
    s = b.find(b"MelvorBase:Shop")
    e = b.find(b"Statistics", s) if s >= 0 else -1
    shop_region = b[s:e] if s >= 0 and e >= 0 else b""
    purchases = {
        i for i in SHOP
        if has_lp(shop_region, "MelvorBase:" + i)
    }

    # Cooking 实体的 Pets 段
    pets = set()
    if start >= 0:
        anchor = b.find(b"ToolbeltEquipping", start)
        p = b.find(b"\x04Pets", anchor) if anchor >= 0 else -1
        if p >= 0:
            pets_region = b[p:p + 800]
            pets = {
                i for i in PETS
                if has_lp(pets_region, "MelvorBase:" + i)
            }

    # 占星已激活节点（Vale 影响 Cooking）
    astro = {
        i for i in ASTRO
        if has_lp(b, "MelvorBase:" + i)
    }

    return header, skills, bank, equipped, purchases, pets, astro


# ---------------- 加成解析 ----------------
def cooking_mods(obj):
    out = []

    def walk(x):
        if isinstance(x, dict):
            st = x.get("Stat")
            if isinstance(st, dict) and st.get("StatsType") == "MelvorBase:CookingAction":
                lc = x.get("LocalContext") or {}
                out.append({
                    "stat": st.get("Name"),
                    "value": float(x.get("Value") or 0),
                    "category": short(lc.get("Category")),
                    "recipe": short(lc.get("Recipe")),
                    "item": short(lc.get("Item")),
                })
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(obj)
    return out


def item_slot(item):
    cap = item.get("Capabilities") if isinstance(item, dict) else None
    tb = cap.get("MelvorBase:Toolbelt") if isinstance(cap, dict) else None
    return short(tb.get("FitsInSlot")) if tb else None


def auto_equip(state, use_potion):
    """空槽位自动选择背包里最好的 Cooking 装备，返回 [(slot, item, qty, mods)]。"""
    _h, _s, bank, equipped, _pur, _pets, _astro = state
    used_slots = set()
    for i in equipped:
        item = ITEMS.get(i)
        if item:
            slot = item_slot(item)
            if slot:
                used_slots.add(slot)

    best_by_slot = {}
    for i, qty in bank.items():
        if qty <= 0 or i not in ITEMS:
            continue
        item = ITEMS[i]
        slot = item_slot(item)
        if not slot or slot in used_slots:
            continue
        if slot == "CookingPotion" and not use_potion:
            continue
        mods = cooking_mods(item)
        flat = sum(m["value"] for m in mods if m["stat"] == "FlatProficiency")
        pres = sum(m["value"] for m in mods if m["stat"] == "PreservationChance")
        if flat <= 0 and pres <= 0:
            continue
        # 药水按“效果 × 剂量”粗估，装备按效果
        score = flat + pres * 20
        if slot == "CookingPotion":
            score *= min(qty, 100000)
        if slot not in best_by_slot or score > best_by_slot[slot][0]:
            best_by_slot[slot] = (score, i, qty, mods)

    out = []
    for slot, (score, i, qty, mods) in best_by_slot.items():
        out.append((slot, i, qty, mods))
    return out


def active_sources(state, use_potion=True):
    _h, _s, bank, equipped, purchases, pets, astro = state
    sources = []
    for i in sorted(equipped):
        if i in ITEMS:
            sources.append((i, cooking_mods(ITEMS[i])))
    for i in sorted(purchases):
        if i in SHOP:
            sources.append((i, cooking_mods(SHOP[i])))
    for i in sorted(pets):
        if i in PETS:
            sources.append((i, cooking_mods(PETS[i])))
    for i in sorted(astro):
        if i in ASTRO:
            sources.append((i, cooking_mods(ASTRO[i])))

    auto = auto_equip(state, use_potion)
    for slot, i, qty, mods in auto:
        sources.append((i, mods))
    return sources


def mod_applies(mod, recipe):
    if mod["recipe"] is not None:
        return mod["recipe"] == recipe["Id"]
    if mod["category"] is not None:
        return mod["category"] == short(recipe["Category"])
    return True


def recipe_info(rid, level, sources):
    r = RECIPES[rid]
    prof = diff = pres = flat_i = pct_i = 0.0
    for _name, mods in sources:
        for m in mods:
            if not mod_applies(m, r):
                continue
            st = m["stat"]
            if st == "FlatProficiency":
                prof += m["value"]
            elif st == "FlatDifficulty":
                diff += m["value"]
            elif st == "PreservationChance":
                pres += m["value"]
            elif st == "FlatInterval":
                flat_i += m["value"]
            elif st == "PercentInterval":
                pct_i += m["value"]

    proficiency = max(0.0, level + prof)
    difficulty = max(0.0, r["Difficulty"] + diff)
    success = min(1.0, max(0.0, (69 + proficiency) / (69 + difficulty)))
    interval = max(1, math.floor(r["BaseInterval"] * (1 + pct_i) + flat_i))
    xp = r["BaseExperience"] * success
    return {
        "rid": rid,
        "level": max_level_req(r),
        "category": short(r["Category"]),
        "base_xp": r["BaseExperience"],
        "xp": xp,
        "success": success,
        "preservation": min(0.99, pres),
        "interval": interval,
        "xph": xp * 3600 / (interval / 1000.0),
        "recipe": r,
    }


def max_level_req(r):
    lv = 1
    for req in r.get("Requirements") or []:
        if short(req.get("Type")) == "Level":
            lv = max(lv, req.get("Data", {}).get("Level", 1))
    return lv


# ---------------- 生产链 ----------------
def build_producers():
    producers = {}
    for r in RECIPES.values():
        products = r.get("Products") or []
        if len(products) == 1 and products[0].get("Chance", 1) >= 0.999:
            item = short(products[0]["Item"])
            producers.setdefault(item, []).append(("cook", r["Id"], products[0].get("Quantity", 1)))
    for i in SHOP_BASE_ITEMS:
        provides = SHOP[i]["Provides"]["Items"]
        if len(provides) == 1:
            item = short(provides[0]["Item"])
            producers.setdefault(item, []).append(("shop", i, provides[0].get("Quantity", 1)))
    return producers


PRODUCERS = build_producers()


def choose_method(item, use_shop):
    methods = PRODUCERS.get(item, [])
    if not methods:
        return None
    if use_shop:
        for m in methods:
            if m[0] == "shop":
                return m
    cooks = [m for m in methods if m[0] == "cook"]
    if not cooks:
        return None
    # 所有 Cooking 动作都是同一间隔；选单次产出最多的
    return max(cooks, key=lambda m: m[2])


class PlanFail(Exception):
    pass


def available_item(item, stock, level, sources, use_shop, buy_water, gold, depth=0):
    if depth > 6:
        return stock.get(item, 0)
    if item == "BucketofWater" and buy_water:
        return stock.get(item, 0) + gold // 5
    have = stock.get(item, 0)
    method = choose_method(item, use_shop)
    if not method:
        return have
    typ, mid, out_qty = method
    if typ == "shop":
        s = SHOP[mid]
        count = 10 ** 12
        for c in s["Costs"]["Items"]:
            it, q = short(c["Item"]), c["Quantity"]
            count = min(count, available_item(it, stock, level, sources, use_shop, buy_water, gold, depth + 1) // q)
        return have + count * out_qty
    r = RECIPES[mid]
    info = recipe_info(mid, level, sources)
    eff = 1 - info["preservation"]
    count = 10 ** 12
    for c in r["Ingredients"]["Items"]:
        it, q = short(c["Item"]), c["Quantity"] * eff
        count = min(count, int(available_item(it, stock, level, sources, use_shop, buy_water, gold, depth + 1) // q))
    return have + count * out_qty


def plan_production(item, need, stock, level, sources, use_shop, buy_water, gold, depth=0):
    if need <= 0:
        return 0.0, 0.0
    if item == "BucketofWater" and buy_water:
        if gold[0] < 5 * need:
            raise PlanFail("gold")
        gold[0] -= 5 * need
        return 0.0, 0.0

    have = stock.get(item, 0)
    if have >= need:
        stock[item] = have - need
        return 0.0, 0.0

    missing = need - have
    method = choose_method(item, use_shop)
    if not method:
        raise PlanFail("no producer: " + item)
    typ, mid, out_qty = method
    crafts = math.ceil(missing / out_qty)
    time_h = xp = 0.0

    if typ == "shop":
        s = SHOP[mid]
        for c in s["Costs"]["Items"]:
            t, x = plan_production(short(c["Item"]), c["Quantity"] * crafts,
                                   stock, level, sources, use_shop, buy_water, gold, depth + 1)
            time_h += t
            xp += x
        stock[item] = have + crafts * out_qty
    else:
        r = RECIPES[mid]
        info = recipe_info(mid, level, sources)
        eff = 1 - info["preservation"]
        for c in r["Ingredients"]["Items"]:
            t, x = plan_production(short(c["Item"]), c["Quantity"] * eff * crafts,
                                   stock, level, sources, use_shop, buy_water, gold, depth + 1)
            time_h += t
            xp += x
        time_h += crafts * info["interval"] / 3600000.0
        xp += crafts * info["xp"]
        stock[item] = have + crafts * out_qty

    stock[item] -= need
    if stock[item] < -1e-9:
        raise PlanFail("negative: " + item)
    return time_h, xp


def try_actions(rid, actions, stock0, level, sources, use_shop, buy_water, gold0):
    stock = dict(stock0)
    gold = [gold0]
    info = recipe_info(rid, level, sources)
    r = info["recipe"]
    eff = 1 - info["preservation"]

    time_h = xp = 0.0
    for c in r["Ingredients"]["Items"]:
        t, x = plan_production(short(c["Item"]), c["Quantity"] * eff * actions,
                               stock, level, sources, use_shop, buy_water, gold)
        time_h += t
        xp += x
    time_h += actions * info["interval"] / 3600000.0
    xp += actions * info["xp"]
    return time_h, xp, stock, gold[0]


def max_actions(rid, stock, level, sources, use_shop, buy_water, gold):
    info = recipe_info(rid, level, sources)
    r = info["recipe"]
    eff = 1 - info["preservation"]
    best = 10 ** 12
    for c in r["Ingredients"]["Items"]:
        it, q = short(c["Item"]), c["Quantity"] * eff
        av = available_item(it, stock, level, sources, use_shop, buy_water, gold)
        best = min(best, int(av // q))
    return max(0, best)


# ---------------- 输出 ----------------
def fmt_time(hours):
    seconds = hours * 3600
    if seconds < 60:
        return "%.0f 秒" % seconds
    if seconds < 3600:
        return "%.1f 分" % (seconds / 60)
    if seconds < 86400:
        return "%.1f 小时" % (seconds / 3600)
    return "%.2f 天" % (seconds / 86400)


def print_setup(state, use_shop, buy_water, use_potion):
    _header, _skills, _bank, equipped, purchases, pets, astro = state
    print("装备/工具带：%s" % (", ".join(sorted(equipped)) or "（空）"))
    cook = sorted(i for i in purchases if "Cookstation" in i)
    if cook:
        print("已购 Cookstation：%s" % ", ".join(cook))
    print("宠物：%s" % (", ".join(sorted(pets)) or "（无）"))
    vales = sorted(i for i in astro if i.startswith("Vale"))
    print("占星（Vale）：%s" % (", ".join(vales) or "（无）"))

    auto = auto_equip(state, use_potion)
    if auto:
        best = sorted(auto, key=lambda x: x[0])
        print("建议装备（背包里可用，规划已计入）：")
        for slot, i, qty, _mods in best:
            print("  %-16s %-28s x%d" % (slot, i, qty))
    else:
        print("建议装备：（无）")

    print("商店转换：%s；水：%s" % (
        "启用（假设 SkilledChef）" if use_shop else "关闭",
        "5 GP/桶购买" if buy_water else "仅用库存"))
    print()


def print_recipe_table(state, sources, use_shop, buy_water, args):
    _h, skills, bank, _eq, _pur, _pets, _astro = state
    cur_xp, cur_level = skills["Cooking"]
    rows = []
    for rid in RECIPES:
        info = recipe_info(rid, cur_level, sources)
        if info["level"] > cur_level:
            continue
        n = max_actions(rid, bank, cur_level, sources, use_shop, buy_water, _h["gp"])
        if n <= 0:
            continue
        sample = min(n, 50)
        try:
            t, x, _s, _g = try_actions(rid, sample, bank, cur_level, sources, use_shop, buy_water, _h["gp"])
        except PlanFail:
            continue
        rate = x / t if t > 0 else 0
        rows.append((rate, rid, info, n))
    rows.sort(key=lambda x: -x[0])
    limit = len(rows) if args.all else min(20, len(rows))
    print("当前等级可用菜谱（按含备料 XP/h 排序，前 %d 个）：" % limit)
    print("%-24s %4s %8s %7s %8s %10s %12s" % (
        "菜谱", "需Lv", "分类", "成功率", "XP/次", "可做次数(上限)", "含备料XP/h"))
    print("-" * 90)
    for rate, rid, info, n in rows[:limit]:
        print("%-24s %4d %8s %6.1f%% %8.1f %10d %12.0f" % (
            rid, info["level"], info["category"], info["success"] * 100,
            info["xp"], n, rate))
    print("注：共享材料的菜谱（如 ReliefRationsMeat）实际可做次数可能更少；路线中的次数以规划为准。")
    print()


def run_plan(state, sources, args):
    header, skills, bank, _eq, _pur, _pets, _astro = state
    cur_xp, cur_level = skills["Cooking"]
    stock = dict(bank)
    gold = header["gp"]
    xp = cur_xp
    level = cur_level
    rows = []
    stopped = None

    for _step in range(500):
        if level >= args.target:
            break
        need_xp = CURVE[level] - xp
        cands = []
        for rid in RECIPES:
            info = recipe_info(rid, level, sources)
            if info["level"] > level:
                continue
            n = max_actions(rid, stock, level, sources, args.shop, args.buy_water, gold)
            if n <= 0:
                continue
            sample = min(n, 50)
            try:
                t, x, _s, _g = try_actions(rid, sample, stock, level, sources, args.shop, args.buy_water, gold)
            except PlanFail:
                continue
            if t <= 0:
                continue
            rate = x / t
            cands.append((rate, rid, n, t, x))

        if not cands:
            stopped = "no-recipe"
            break
        cands.sort(key=lambda x: -x[0])
        rate, rid, n, _t, _x = cands[0]
        if rate < args.min_rate:
            stopped = "min-rate"
            break

        info = recipe_info(rid, level, sources)
        actions_to_level = math.ceil(need_xp / info["xp"]) if info["xp"] > 0 else n
        n = min(n, actions_to_level, args.max_batch)

        # 共享材料可能让 max_actions 偏大；逐步缩小直到 plan 成功
        planned = None
        while n > 0:
            try:
                planned = try_actions(rid, n, stock, level, sources, args.shop, args.buy_water, gold)
                break
            except PlanFail:
                n = int(n * 0.8)
        if not planned:
            stopped = "plan-fail"
            break

        time_h, gained, stock, gold = planned
        xp += gained
        end_level = level_for(xp)
        rows.append((rid, n, gained, time_h, level, end_level))
        level = end_level

    # 聚合连续同一菜谱
    agg = []
    for rid, n, gained, time_h, start, end in rows:
        if agg and agg[-1][0] == rid:
            agg[-1][1] += n
            agg[-1][2] += gained
            agg[-1][3] += time_h
            agg[-1][5] = end
        else:
            agg.append([rid, n, gained, time_h, start, end])

    total_time = sum(r[3] for r in rows)
    total_xp = xp - cur_xp
    print("最快路线（%d → %d）：" % (level_for(cur_xp), args.target))
    print("%-10s %-24s %8s %10s %12s %14s" % (
        "等级段", "做法", "次数", "XP", "XP/小时", "耗时"))
    print("-" * 90)
    for rid, n, gained, time_h, start, end in agg:
        label = "%d-%d" % (start, end)
        print("%-10s %-24s %8d %10.0f %12.0f %14s" % (
            label, rid, n, gained, gained / time_h if time_h > 0 else 0, fmt_time(time_h)))
    print("-" * 90)
    print("合计：%s XP，%s（约 %.1f 小时），结束 %d 级（%.0f XP/h）" % (
        format(int(total_xp), ","), fmt_time(total_time), total_time, level,
        total_xp / total_time if total_time > 0 else 0))
    print()

    if stopped == "min-rate":
        print("已停止：剩余菜谱的含备料 XP/h 低于 --min-rate=%d。" % args.min_rate)
        print("库存高 XP 菜已用尽；后续可再生路线见 cooking_plan.md。")
    elif stopped == "no-recipe":
        print("库存已不足以继续；后续可再生路线见 cooking_plan.md。")
    elif stopped == "plan-fail":
        print("规划失败：材料链无法满足；可尝试 --no-shop 或检查库存。")
    print()


def main():
    ap = argparse.ArgumentParser(description="Melvor Idle 2 Cooking 升级路线规划")
    ap.add_argument("--bin", default=os.path.join(HERE, "save_decoded.bin"),
                    help="解压后的存档（默认 save_decoded.bin）")
    ap.add_argument("--target", type=int, default=99, help="目标等级（默认 99）")
    ap.add_argument("--min-rate", type=int, default=15000,
                    help="低于该含备料 XP/h 就停止（默认 15000）")
    ap.add_argument("--max-batch", type=int, default=2000,
                    help="单次最多连续做多少次（默认 2000）")
    ap.add_argument("--no-shop", dest="shop", action="store_false",
                    help="不使用商店 CookingItemsMaterials 转换")
    ap.add_argument("--no-buy-water", dest="buy_water", action="store_false",
                    help="不购买 BucketofWater，只用库存")
    ap.add_argument("--no-potion", dest="potion", action="store_false",
                    help="不自动假设装备背包里的 Cooking 药水")
    ap.add_argument("--all", action="store_true", help="打印全部可用菜谱")
    args = ap.parse_args()

    if not os.path.exists(args.bin):
        raise SystemExit("找不到存档文件：%s\n请先用 decode_save.py / decode_save_win.ps1 生成 save_decoded.bin。" % args.bin)
    b = open(args.bin, "rb").read()
    state = parse_state(b)
    header, skills, bank, equipped, purchases, pets, astro = state
    cur_xp, cur_level = skills["Cooking"]

    sources = active_sources(state, args.potion)

    print("角色：%s  Cooking %d 级  XP %s" % (
        header.get("name", "?"), cur_level, format(int(cur_xp), ",")))
    if cur_level < 99:
        print("距 %d 级：%s XP" % (cur_level + 1, format(CURVE[cur_level] - int(cur_xp), ",")))
    print()
    print_setup(state, args.shop, args.buy_water, args.potion)
    print_recipe_table(state, sources, args.shop, args.buy_water, args)
    run_plan(state, sources, args)


if __name__ == "__main__":
    main()
