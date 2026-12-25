#!/usr/bin/env python3
"""Melvor Idle 2 · Smithing 升级路线规划器（当前库存 + 熔炼）

依赖：
  - MelvorBase.json          静态数据
  - save_decoded.bin         解压后的存档（decode_save.py 的解压产物）

用法：
  python3 -I smithing_plan.py
  python3 -I smithing_plan.py --target 70
  python3 -I smithing_plan.py --no-smelt      # 只用库存锭，不用矿石现熔
  python3 -I smithing_plan.py --all

机制（反编译 Artisan/CraftingAction 确认）：
  * 一次制作耗时 = BaseInterval × Steps；完成后给 BaseExperience，材料只扣一次。
  * SkipStepChance：期望步数 × (1 - SkipStepChance)。
  * PreservationChance：期望材料消耗 × (1 - PreservationChance)。
  * DoublingChance：期望产物 × (1 + DoublingChance)（只影响产出，不影响 XP）。
  * PercentXPGained：每件 XP × (1 + PercentXPGained)。
"""
import argparse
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
ITEMS = {o["Id"]: o for o in OBJ["Item"]}
PETS = {o["Id"]: o for o in OBJ.get("Pet", [])}
ASTRO = {o["Id"]: o for o in OBJ.get("AstrologyNode", [])}
SHOP = {o["Id"]: o for o in OBJ.get("ShopPurchase", [])}
TOOLBELT_ITEMS = {
    o["Id"] for o in OBJ["Item"]
    if isinstance(o.get("Capabilities"), dict)
    and "MelvorBase:Toolbelt" in o["Capabilities"]
}
RAW_RECIPES = {o["Id"]: o for o in OBJ["ArtisanRecipe"]}


def short(x):
    return x.split(":", 1)[-1] if isinstance(x, str) else x


def load_recipes():
    ec = RAW["EntityConfig"]["MelvorBase:Smithing"]
    out = {}
    for ref in ec["Recipes"]:
        rid = short(ref["Id"])
        r = RAW_RECIPES.get(rid)
        if not r:
            continue
        out[rid] = r
    return out


RECIPES = load_recipes()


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
    s = s.encode() if isinstance(s, str) else s
    return len(s) < 128 and bytes([len(s)]) + s in blob


def parse_state(b):
    if decode_save is None:
        raise SystemExit("无法 import decode_save：%s" % _DECODE_ERR)

    header = decode_save.parse_header(b)
    skills = decode_save.parse_skills(b)
    bank = decode_save.parse_bank(b)

    # Smithing 工具带
    start = b.find(b"MelvorBase:SmithingHelmet")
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

    # 占星已激活节点（IridanMajor2 等条件）
    astro = {
        i for i in ASTRO
        if has_lp(b, "MelvorBase:" + i)
    }

    # 宠物
    pets = set()
    if start >= 0:
        anchor = b.find(b"ToolbeltEquipping", start)
        p = b.find(b"\x04Pets", anchor) if anchor >= 0 else -1
        if p >= 0:
            preg = b[p:p + 800]
            pets = {i for i in PETS if has_lp(preg, "MelvorBase:" + i)}

    return header, skills, bank, equipped, purchases, pets, astro


# ---------------- 加成解析 ----------------
def stat_mods(obj):
    out = []

    def walk(x):
        if isinstance(x, dict):
            st = x.get("Stat")
            if isinstance(st, dict) and st.get("StatsType") in (
                    "MelvorBase:ArtisanAction", "MelvorBase:Experience"):
                lc = x.get("LocalContext") or {}
                out.append({
                    "type": st.get("StatsType"),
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


def active_sources(state):
    _h, _s, _bank, equipped, purchases, pets, astro = state
    sources = []
    for i in sorted(equipped):
        if i in ITEMS:
            sources.append((i, stat_mods(ITEMS[i])))
    for i in sorted(purchases):
        # 只取 Smithing / 全局 XP 相关升级；避免 Crafting/Beastcrafting 站串味
        if "Anvil" in i or "FirePit" in i or "Smithing" in i:
            if i in SHOP:
                sources.append((i, stat_mods(SHOP[i])))
    for i in sorted(pets):
        if i in PETS:
            sources.append((i, stat_mods(PETS[i])))
    for i in sorted(astro):
        if i in ASTRO:
            sources.append((i, stat_mods(ASTRO[i])))
    return sources


def mod_applies(mod, recipe):
    if mod["recipe"] is not None:
        return mod["recipe"] == recipe["Id"]
    if mod["category"] is not None:
        return mod["category"] == short(recipe.get("Category"))
    return True


def recipe_mods(recipe, sources):
    skip = pres = doubling = xp_pct = flat_i = pct_i = 0.0
    for _name, mods in sources:
        for m in mods:
            if not mod_applies(m, recipe):
                continue
            if m["type"] == "MelvorBase:ArtisanAction":
                if m["stat"] == "SkipStepChance":
                    skip += m["value"]
                elif m["stat"] == "PreservationChance":
                    pres += m["value"]
                elif m["stat"] == "DoublingChance":
                    doubling += m["value"]
                elif m["stat"] == "FlatInterval":
                    flat_i += m["value"]
                elif m["stat"] == "PercentInterval":
                    pct_i += m["value"]
            elif m["type"] == "MelvorBase:Experience" and m["stat"] == "PercentXPGained":
                xp_pct += m["value"]
    return min(skip, 0.95), min(pres, 0.95), doubling, xp_pct, flat_i, pct_i


def req_level(r):
    lv = 1
    for q in r.get("Requirements") or []:
        if short(q.get("Type")) == "Level":
            lv = max(lv, q.get("Data", {}).get("Level", 1))
    return lv


def requirements_met(r, level, state):
    _h, _s, _bank, equipped, _pur, _pets, astro = state
    if level < req_level(r):
        return False, "需要 %d 级" % req_level(r)
    for q in r.get("Requirements") or []:
        typ = short(q.get("Type"))
        data = q.get("Data") or {}
        if typ == "Level":
            continue
        if typ == "AstrologyMajorNodeUnlocked":
            node = short(data.get("MajorNode"))
            if node not in astro:
                return False, "需要占星 %s" % node
        elif typ == "ToolbeltItemEquipped":
            item = short(data.get("Item"))
            if item not in equipped:
                return False, "需要装备 %s" % item
        else:
            return False, "未知要求 %s" % typ
    return True, ""


def recipe_info(rid, level, sources):
    r = RECIPES[rid]
    skip, pres, doubling, xp_pct, flat_i, pct_i = recipe_mods(r, sources)
    steps = r.get("Steps") or 1
    base_ms = r.get("BaseInterval") or 2000
    time_s = max(0.001, base_ms * steps * (1 - skip) / 1000.0 + flat_i / 1000.0)
    if pct_i:
        time_s *= (1 + pct_i)
    xp = r["BaseExperience"] * (1 + xp_pct)
    out_mult = 1 + doubling
    return {
        "rid": rid,
        "level": req_level(r),
        "xp": xp,
        "base_xp": r["BaseExperience"],
        "steps": steps,
        "time_s": time_s,
        "preservation": pres,
        "out_mult": out_mult,
        "xph": xp / time_s * 3600,
        "recipe": r,
    }


# ---------------- 生产链 ----------------
def build_producers():
    prod = {}
    for rid, r in RECIPES.items():
        for p in r.get("Products") or []:
            if p.get("Chance", 1) < 0.999:
                continue
            item = short(p["Item"])
            prod.setdefault(item, []).append((rid, p.get("Quantity", 1)))
    return prod


PRODUCERS = build_producers()


def choose_producer(item, level, sources, state):
    best = None
    for rid, qty in PRODUCERS.get(item, []):
        ok, _reason = requirements_met(RECIPES[rid], level, state)
        if not ok:
            continue
        info = recipe_info(rid, level, sources)
        out = qty * info["out_mult"]
        rate = out / info["time_s"] if info["time_s"] > 0 else 0
        if best is None or rate > best[0]:
            best = (rate, rid, qty, info)
    return None if best is None else (best[1], best[2], best[3])


class PlanFail(Exception):
    pass


def available_item(item, stock, level, sources, state, smelt, depth=0):
    if depth > 6:
        return stock.get(item, 0)
    have = stock.get(item, 0)
    if not smelt:
        return have
    method = choose_producer(item, level, sources, state)
    if not method:
        return have
    rid, qty, info = method
    eff = 1 - info["preservation"]
    count = 10 ** 12
    for c in info["recipe"]["Ingredients"]["Items"]:
        it, q = short(c["Item"]), c["Quantity"] * eff
        count = min(count, int(available_item(it, stock, level, sources, state, smelt, depth + 1) // q))
    return have + count * qty * info["out_mult"]


def plan_production(item, need, stock, level, sources, state, smelt, depth=0):
    if need <= 0:
        return 0.0, 0.0
    have = stock.get(item, 0)
    if have >= need:
        stock[item] = have - need
        return 0.0, 0.0
    missing = need - have
    method = choose_producer(item, level, sources, state) if smelt else None
    if not method:
        raise PlanFail("no producer: " + item)
    rid, qty, info = method
    out = qty * info["out_mult"]
    crafts = math.ceil(missing / out)
    time_h = xp = 0.0
    eff = 1 - info["preservation"]
    for c in info["recipe"]["Ingredients"]["Items"]:
        t, x = plan_production(short(c["Item"]), c["Quantity"] * eff * crafts,
                               stock, level, sources, state, smelt, depth + 1)
        time_h += t
        xp += x
    time_h += crafts * info["time_s"] / 3600.0
    xp += crafts * info["xp"]
    stock[item] = have + crafts * out
    stock[item] -= need
    if stock[item] < -1e-9:
        raise PlanFail("negative: " + item)
    return time_h, xp


def try_actions(rid, actions, stock0, level, sources, state, smelt):
    stock = dict(stock0)
    info = recipe_info(rid, level, sources)
    r = info["recipe"]
    eff = 1 - info["preservation"]
    time_h = xp = 0.0
    for c in r["Ingredients"]["Items"]:
        t, x = plan_production(short(c["Item"]), c["Quantity"] * eff * actions,
                               stock, level, sources, state, smelt)
        time_h += t
        xp += x
    time_h += actions * info["time_s"] / 3600.0
    xp += actions * info["xp"]
    return time_h, xp, stock


def max_actions(rid, stock, level, sources, state, smelt):
    info = recipe_info(rid, level, sources)
    eff = 1 - info["preservation"]
    best = 10 ** 12
    for c in info["recipe"]["Ingredients"]["Items"]:
        it, q = short(c["Item"]), c["Quantity"] * eff
        av = available_item(it, stock, level, sources, state, smelt)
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
    return "%.1f 天" % (seconds / 86400)


def print_setup(state, sources):
    _h, _s, _bank, equipped, purchases, pets, astro = state
    smith_shop = sorted(i for i in purchases
                        if "Anvil" in i or "FirePit" in i or "Smithing" in i)
    print("Smithing 工具带：%s" % (", ".join(sorted(equipped)) or "（空）"))
    if smith_shop:
        print("已购 Smithing/熔炉升级：%s" % ", ".join(smith_shop))
    if pets:
        print("宠物：%s" % ", ".join(sorted(pets)))
    iridan = sorted(i for i in astro if i.startswith("Iridan"))
    if iridan:
        print("占星 Iridan：%s" % ", ".join(iridan))

    # 汇总当前生效的 Smithing 相关加成（用任意代表性配方）
    dummy = next(iter(RECIPES.values()))
    skip, pres, doubling, xp_pct, _fi, _pi = recipe_mods(dummy, sources)
    print("当前加成：SkipStep +%.0f%%，Preservation +%.0f%%，Doubling +%.0f%%，XP +%.0f%%" % (
        skip * 100, pres * 100, doubling * 100, xp_pct * 100))
    print()


def print_recipe_table(state, sources, smelt, args):
    _h, skills, bank, _eq, _pur, _pets, _astro = state
    cur_xp, cur_level = skills["Smithing"]
    rows = []
    for rid in RECIPES:
        if not smelt and short(RECIPES[rid].get("Category")) == "Smelting":
            continue
        ok, _reason = requirements_met(RECIPES[rid], cur_level, state)
        if not ok:
            continue
        info = recipe_info(rid, cur_level, sources)
        n = max_actions(rid, bank, cur_level, sources, state, smelt)
        if n <= 0:
            continue
        sample = min(n, 50)
        try:
            t, x, _s = try_actions(rid, sample, bank, cur_level, sources, state, smelt)
        except PlanFail:
            continue
        rate = x / t if t > 0 else 0
        rows.append((rate, rid, info, n))
    rows.sort(key=lambda x: -x[0])
    limit = len(rows) if args.all else min(20, len(rows))
    print("当前等级可用配方（按含备料 XP/h 排序，前 %d 个）：" % limit)
    print("%-28s %4s %5s %7s %10s %12s" % (
        "配方", "需Lv", "XP", "步数", "可做次数", "含备料XP/h"))
    print("-" * 80)
    for rate, rid, info, n in rows[:limit]:
        print("%-28s %4d %5.0f %7d %10d %12.0f" % (
            rid, info["level"], info["xp"], info["steps"], n, rate))
    print("注：共享材料/高级锭的“可做次数”是上限；路线中的实际次数以规划为准。")
    print()


def run_plan(state, sources, args):
    header, skills, bank, _eq, _pur, _pets, _astro = state
    cur_xp, cur_level = skills["Smithing"]
    initial = dict(bank)
    stock = dict(bank)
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
            if not args.smelt and short(RECIPES[rid].get("Category")) == "Smelting":
                continue
            ok, _reason = requirements_met(RECIPES[rid], level, state)
            if not ok:
                continue
            n = max_actions(rid, stock, level, sources, state, args.smelt)
            if n <= 0:
                continue
            sample = min(n, 50)
            try:
                t, x, _s = try_actions(rid, sample, stock, level, sources, state, args.smelt)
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

        planned = None
        while n > 0:
            try:
                planned = try_actions(rid, n, stock, level, sources, state, args.smelt)
                break
            except PlanFail:
                n = int(n * 0.8)
        if not planned:
            stopped = "plan-fail"
            break

        time_h, gained, stock = planned
        xp += gained
        end_level = level_for(xp)
        rows.append((rid, n, gained, time_h, level, end_level))
        level = end_level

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
    print("最快路线（%d → %d）：" % (cur_level, args.target))
    print("%-10s %-28s %8s %10s %12s %14s" % (
        "等级段", "做法", "次数", "XP", "XP/小时", "耗时"))
    print("-" * 96)
    for rid, n, gained, time_h, start, end in agg:
        label = "%d-%d" % (start, end)
        print("%-10s %-28s %8d %10.0f %12.0f %14s" % (
            label, rid, n, gained,
            gained / time_h if time_h > 0 else 0, fmt_time(time_h)))
    print("-" * 96)
    print("合计：%s XP，%s（约 %.1f 小时），结束 %d 级（%.0f XP/h）" % (
        format(int(total_xp), ","), fmt_time(total_time), total_time, level,
        total_xp / total_time if total_time > 0 else 0))
    print()

    if stopped == "no-recipe":
        print("库存/可生产材料已不足，规划停止。")
    elif stopped == "min-rate":
        print("剩余配方低于 --min-rate=%d，规划停止。" % args.min_rate)
    elif stopped == "plan-fail":
        print("规划失败：材料链无法满足。")

    # 净消耗/产出
    deltas = []
    for k in initial:
        d = stock.get(k, 0) - initial[k]
        if abs(d) > 1e-9:
            deltas.append((d, k))
    deltas.extend((stock.get(k, 0), k) for k in stock if k not in initial and stock[k] > 0)
    deltas.sort()
    consumed = [(d, k) for d, k in deltas if d < 0][:15]
    produced = [(d, k) for d, k in deltas if d > 0][:10]
    if consumed:
        print("主要消耗：")
        for d, k in consumed:
            print("  %-26s %s" % (k, format(int(-d), ",")))
    if produced:
        print("主要产出：")
        for d, k in produced:
            print("  %-26s %s" % (k, format(int(d), ",")))
    print()


def load_page_recipes(path=DATA):
    """Smithing 配方（供页面综合最优路线使用）。"""
    raw = json.load(open(path, encoding="utf-8"))
    objs = raw["Objects"]
    cfg = raw["EntityConfig"]["MelvorBase:Smithing"]
    by_id = {short(r["Id"]): r for r in objs.get("ArtisanRecipe", [])}
    recs = {}
    for ref in cfg.get("Recipes", []):
        rid = short(ref.get("Id"))
        r = by_id.get(rid)
        if not r:
            continue
        level = 1
        for q in r.get("Requirements") or []:
            if short(q.get("Type")) == "Level":
                level = max(level, int((q.get("Data") or {}).get("Level") or 1))
        steps = r.get("Steps") or 1
        interval = r.get("BaseInterval") or 2000
        recs[rid] = {
            "id": rid,
            "level": level,
            "xp": r.get("BaseExperience") or 0,
            "steps": steps,
            "seconds": steps * interval / 1000.0,
            "ing": [(short(i["Item"]), i["Quantity"])
                    for i in (r.get("Ingredients") or {}).get("Items") or []],
            "prod": [(short(p["Item"]), p.get("Quantity") or 1)
                     for p in r.get("Products") or []],
        }
    return recs


def _merge_page_stages(stages):
    out = []
    for st in stages:
        if out and out[-1]["name"] == st["name"]:
            last = out[-1]
            last["to"] = st["to"]
            last["times"] += st["times"]
            last["xp"] += st["xp"]
            last["seconds"] += st["seconds"]
            last["rate"] = last["xp"] / last["seconds"] if last["seconds"] else 0.0
        else:
            out.append(dict(st))
    return out


def build_page_data(b, skills, bank, with_astral=False, target=99):
    """供给 melvor2helper.py：Smithing 综合最优路线 + 库存加速。"""
    import crafting_integrated as ci
    import crafting_plan as cp

    recs = load_page_recipes()
    skill_xp = {
        k: float(v[0] if isinstance(v, (list, tuple)) else v)
        for k, v in skills.items()
    }
    xp = skill_xp.get("Smithing", 0.0)
    level = cp.level_for(xp)
    world = ci.load_world()
    mat_times, mat_desc, levels, sources = ci.build_material_times(
        world, skill_xp, with_astral=with_astral)
    rates, best_names = ci.integrated_rates(
        recs, mat_times, level, target, with_astral=with_astral)
    plan = ci.make_integrated_plan(
        recs, bank, xp, target, mat_times, start_level=level, with_astral=with_astral)
    boost = ci.inventory_boost_opportunities(
        recs, bank, mat_times, rates, level, with_astral=with_astral)
    return {
        "error": None,
        "start_xp": float(xp),
        "start_level": int(level),
        "target": int(target),
        "gain": float(plan["gain"]),
        "sec": float(plan["seconds"]),
        "reached": int(plan["reached"]),
        "stages": _merge_page_stages(plan["stages"]),
        "boost": boost[:20],
    }


def main():
    ap = argparse.ArgumentParser(description="Melvor Idle 2 Smithing 升级路线规划")
    ap.add_argument("--bin", default=os.path.join(HERE, "save_decoded.bin"),
                    help="解压后的存档（默认 save_decoded.bin）")
    ap.add_argument("--target", type=int, default=99, help="目标等级（默认 99）")
    ap.add_argument("--min-rate", type=int, default=40000,
                    help="低于该含备料 XP/h 就停止（默认 40000；想清低 XP 库存用 0）")
    ap.add_argument("--max-batch", type=int, default=2000,
                    help="单次最多连续做多少次（默认 2000）")
    ap.add_argument("--no-smelt", dest="smelt", action="store_false",
                    help="不自动熔炼：既不用矿石给其他配方备锭，也不把熔炼作为 XP 动作")
    ap.add_argument("--all", action="store_true", help="打印全部可用配方")
    args = ap.parse_args()

    if not os.path.exists(args.bin):
        raise SystemExit("找不到存档文件：%s\n请先用 decode_save.py / decode_save_win.ps1 生成 save_decoded.bin。" % args.bin)
    b = open(args.bin, "rb").read()
    state = parse_state(b)
    header, skills, bank, equipped, purchases, pets, astro = state
    cur_xp, cur_level = skills["Smithing"]
    sources = active_sources(state)

    print("角色：%s  Smithing %d 级  XP %s" % (
        header.get("name", "?"), cur_level, format(int(cur_xp), ",")))
    if cur_level < 99:
        print("距 %d 级：%s XP" % (cur_level + 1, format(CURVE[cur_level] - int(cur_xp), ",")))
    print()
    print_setup(state, sources)
    print_recipe_table(state, sources, args.smelt, args)
    run_plan(state, sources, args)


if __name__ == "__main__":
    main()
