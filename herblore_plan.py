#!/usr/bin/env python3
"""Melvor Idle 2 · Herblore 升级路线规划

机制（2026-12 修正，已用存档统计 + 游戏内表现交叉验证）：
  * 一批（brew）= Preparing + Heating + Stirring 各一次，然后连续 **灌装 N 次**（N ≤ 10）
  * **每次灌装都给一次 BaseExperience**，并且各消耗 1 套材料、产出配方的 Products
  * 所以一批的 XP = N × BaseExperience；耗时 = (Prep+Heat+Stir) + N × BottlingInterval
  * 折算到每次灌装：XP/h = BaseExperience ÷ ((Prep+Heat+Stir + 10×Bottling)/10) × 3600

配方解锁：
  * Level：Herblore 等级
  * ItemStatistic：需要累计获得指定药水（HerbloreItemGained）
  * ShopPurchase：需要先购买对应研究（例如 SuperPotionResearch）

规划口径：
  * 库存路线：只使用当前银行库存；EmptyVial 可用金币按批补，CrushedBone 可现磨。
    按 XP/灌装贪心选当前已解锁、库存可做的配方，材料用尽处停止。
  * 材料充足路线：忽略库存与材料获取时间，只比较配方 XP/灌装，
    同样检查当前解锁条件，并按路线中产出的药水继续模拟 ItemStatistic 解锁。

用法：
  python -I herblore_plan.py --target 60
  python -I herblore_plan.py --table
"""
import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import decode_save  # noqa: E402
from crafting_plan import CURVE, level_for, parse_skills  # noqa: E402
from mastery_data import parse_stat_dict  # noqa: E402

DATA = os.path.join(HERE, "MelvorBase.json")
MAX_BOTTLED = 10

# 中间材料：EmptyVial 由沙→玻璃→瓶子；CrushedBone 由骨头磨
VIAL_PER_BATCH = 20
VIAL_GOLD = 10.0
VIAL_SECONDS = 8.0
BONE_SOURCES = [("BigBone", 10), ("Bone", 5), ("LargeBone", 20)]
BONE_SECONDS = 4.0


def short(x):
    return x.split(":", 1)[1] if ":" in x else x


def _display_name(obj, fallback):
    if not obj:
        return fallback
    dn = obj.get("DisplayName")
    if isinstance(dn, dict):
        return dn.get("Singular") or dn.get("Plural") or fallback
    return dn or fallback


def parse_shop_purchases(b):
    """从存档 Shop 区域读取已购买的 ShopPurchase ID。"""
    start = b.find(b"MelvorBase:Shop")
    end = b.find(b"Statistics", start) if start >= 0 else -1
    reg = b[start:end] if start >= 0 and end >= 0 else b""
    out = set()
    i = 0
    while i < len(reg):
        n = reg[i]
        if 1 <= n < 80 and i + 1 + n <= len(reg):
            try:
                t = reg[i + 1:i + 1 + n].decode("ascii")
                if t.startswith("MelvorBase:"):
                    out.add(t.split(":")[-1])
                    i += 1 + n
                    continue
            except Exception:
                pass
        i += 1
    return out


def load_recipes():
    raw = json.load(open(DATA, encoding="utf-8"))
    objs = raw["Objects"]
    items = {o["Id"]: o for o in objs.get("Item", [])}
    shops = {o["Id"]: o for o in objs.get("ShopPurchase", [])}
    recs = {}
    for r in objs["HerbloreRecipe"]:
        lv = 1
        gates = []
        for q in r.get("Requirements") or []:
            typ = short(q.get("Type"))
            data = q.get("Data") or {}
            if typ == "Level":
                lv = max(lv, int(data.get("Level") or 1))
            elif typ == "ItemStatistic":
                iid = short(data.get("Item"))
                gates.append({
                    "type": typ,
                    "stat": short(data.get("Statistic")),
                    "item": iid,
                    "name": _display_name(items.get(iid), iid),
                    "value": float(data.get("Value") or 0),
                })
            elif typ == "ShopPurchase":
                sid = short(data.get("ShopPurchase"))
                gates.append({
                    "type": typ,
                    "id": sid,
                    "name": _display_name(shops.get(sid), sid),
                })
            else:
                gates.append({"type": typ})
        phases = (r["BasePreparingInterval"] + r["BaseHeatingInterval"] +
                  r["BaseStirringInterval"]) / 1000.0
        bott = r["BaseBottlingInterval"] / 1000.0
        # 一批 10 次灌装的总耗时，折算成"每次灌装"的秒数
        per_bottle_s = (phases + MAX_BOTTLED * bott) / MAX_BOTTLED
        ing = [(short(i["Item"]), i["Quantity"])
               for i in (r.get("Ingredients") or {}).get("Items") or []]
        prod = [(short(p["Item"]), p.get("Quantity") or 1)
                for p in r.get("Products") or []]
        ing_text = [[_display_name(items.get(iid), iid), qty] for iid, qty in ing]
        recs[short(r["Id"])] = {
            "id": short(r["Id"]),
            "name": _display_name(r, short(r["Id"])),
            "level": lv,
            "xp": r["BaseExperience"],          # 每次灌装的经验
            "seconds": per_bottle_s,            # 每次灌装摊到的秒数
            "ing": ing,
            "prod": prod,
            "ing_text": ing_text,
            "gates": gates,
        }
    return recs


def vial_avail(bank, gold):
    return bank.get("EmptyVial", 0) + VIAL_PER_BATCH * int(gold // VIAL_GOLD)


def bone_avail(bank):
    return bank.get("CrushedBone", 0) + sum(bank.get(b, 0) * n for b, n in BONE_SOURCES)


def take_vials(bank, gold, need):
    have = bank.get("EmptyVial", 0)
    if have >= need:
        bank["EmptyVial"] = have - need
        return gold, 0.0
    short_need = need - have
    batches = (short_need + VIAL_PER_BATCH - 1) // VIAL_PER_BATCH
    gold -= batches * VIAL_GOLD
    bank["EmptyVial"] = have + batches * VIAL_PER_BATCH - need
    return gold, batches * VIAL_SECONDS


def take_bones(bank, need):
    have = bank.get("CrushedBone", 0)
    if have >= need:
        bank["CrushedBone"] = have - need
        return 0.0
    short_need = need - have
    bank["CrushedBone"] = 0
    sec = 0.0
    for bone, per in BONE_SOURCES:
        if short_need <= 0:
            break
        n = min(bank.get(bone, 0), math.ceil(short_need / per))
        if n <= 0:
            continue
        bank[bone] -= n
        sec += n * BONE_SECONDS
        short_need -= n * per
    if short_need < 0:
        bank["CrushedBone"] = -short_need
    return sec


def recipe_available(rec, level, stats, purchased):
    """等级、累计获得统计、已购研究全部满足才可酿造。"""
    if rec["level"] > level:
        return False
    stats = stats or {}
    purchased = purchased or set()
    for g in rec.get("gates") or []:
        typ = g.get("type")
        if typ == "ItemStatistic":
            if g.get("stat") not in (None, "HerbloreItemGained"):
                return False
            if float(stats.get(g.get("item"), 0.0)) < float(g.get("value") or 0):
                return False
        elif typ == "ShopPurchase":
            if g.get("id") not in purchased:
                return False
        else:
            return False
    return True


def max_bottlings(rec, bank, gold):
    limit = 10 ** 12
    for item, qty in rec["ing"]:
        if qty <= 0:
            continue
        if item == "EmptyVial":
            have = vial_avail(bank, gold)
        elif item == "CrushedBone":
            have = bone_avail(bank)
        else:
            have = bank.get(item, 0)
        limit = min(limit, int(have) // qty)
    return int(limit)


def _aggregate_route(steps):
    merged = []
    for s in steps:
        if merged and merged[-1]["recipe"] == s["recipe"]:
            last = merged[-1]
            last["end"] = s["end"]
            last["times"] += s["times"]
            last["gain"] += s["gain"]
            last["seconds"] += s["seconds"]
            last["prep_seconds"] += s["prep_seconds"]
        else:
            merged.append(dict(s))
    for s in merged:
        total = s["seconds"] + s["prep_seconds"]
        s["total_seconds"] = total
        s["xph"] = s["gain"] / total * 3600.0 if total > 0 else 0.0
        s["base_xph"] = s["xp_per"] / s["seconds"] * 3600.0 if s["seconds"] > 0 else 0.0
    return merged


def stock_route(recs, stock, gold, cur_xp, target, stats=None, purchased=None):
    """当前银行库存可执行的路线；材料用尽处停止。"""
    stats = dict(stats or {})
    purchased = set(purchased or ())
    bank = dict(stock)
    gold = int(gold)
    need_xp = max(0.0, CURVE[target - 1] - cur_xp)
    xp = 0.0
    seconds = 0.0
    steps = []
    guard = 0
    while xp < need_xp - 1e-9 and guard < 20000:
        guard += 1
        lv = level_for(cur_xp + xp)
        candidates = []
        for r in recs.values():
            if not recipe_available(r, lv, stats, purchased):
                continue
            n = max_bottlings(r, bank, gold)
            if n <= 0:
                continue
            candidates.append((r["xp"] / r["seconds"], r["xp"], r["id"], r, n))
        if not candidates:
            break
        candidates.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
        _, _, _, r, n = candidates[0]
        nxt_xp = CURVE[lv] if lv < target else CURVE[target - 1]
        n = max(1, min(n, math.ceil((nxt_xp - (cur_xp + xp)) / r["xp"])))
        prep_seconds = 0.0
        for item, qty in r["ing"]:
            need = qty * n
            if item == "EmptyVial":
                gold, extra = take_vials(bank, gold, need)
                prep_seconds += extra
            elif item == "CrushedBone":
                prep_seconds += take_bones(bank, need)
            else:
                bank[item] = bank.get(item, 0) - need
        for item, qty in r["prod"]:
            bank[item] = bank.get(item, 0) + qty * n
            stats[item] = stats.get(item, 0.0) + qty * n
        gain = n * r["xp"]
        xp += gain
        seconds += n * r["seconds"] + prep_seconds
        steps.append({
            "start": lv,
            "end": level_for(cur_xp + xp),
            "recipe": r["id"],
            "name": r["name"],
            "times": n,
            "xp_per": r["xp"],
            "gain": gain,
            "seconds": n * r["seconds"],
            "prep_seconds": prep_seconds,
        })
    end_level = level_for(cur_xp + xp)
    return {
        "steps": _aggregate_route(steps),
        "xp": xp,
        "seconds": seconds,
        "reached": end_level,
        "target": target,
        "complete": end_level >= target,
        "gold_left": int(gold),
    }


def theory_route(recs, cur_xp, target, stats=None, purchased=None):
    """材料充足时的贪心路线：忽略库存/采集时间，但检查全部解锁条件。"""
    stats = dict(stats or {})
    purchased = set(purchased or ())
    need_xp = max(0.0, CURVE[target - 1] - cur_xp)
    xp = 0.0
    seconds = 0.0
    steps = []
    guard = 0
    while xp < need_xp - 1e-9 and guard < 20000:
        guard += 1
        lv = level_for(cur_xp + xp)
        candidates = [r for r in recs.values()
                      if recipe_available(r, lv, stats, purchased)]
        if not candidates:
            break
        candidates.sort(key=lambda r: (r["xp"] / r["seconds"], r["xp"], r["id"]),
                        reverse=True)
        r = candidates[0]
        nxt_xp = CURVE[lv] if lv < target else CURVE[target - 1]
        n = max(1, math.ceil((nxt_xp - (cur_xp + xp)) / r["xp"]))
        for item, qty in r["prod"]:
            stats[item] = stats.get(item, 0.0) + qty * n
        gain = n * r["xp"]
        xp += gain
        seconds += n * r["seconds"]
        steps.append({
            "start": lv,
            "end": level_for(cur_xp + xp),
            "recipe": r["id"],
            "name": r["name"],
            "times": n,
            "xp_per": r["xp"],
            "gain": gain,
            "seconds": n * r["seconds"],
            "prep_seconds": 0.0,
        })
    end_level = level_for(cur_xp + xp)
    return {
        "steps": _aggregate_route(steps),
        "xp": xp,
        "seconds": seconds,
        "reached": end_level,
        "target": target,
        "complete": end_level >= target,
    }


def available_recipes(recs, bank, gold, level, stats, purchased, limit=20):
    """当前所有已解锁配方，按 XP/小时降序。"""
    rows = []
    for r in recs.values():
        if not recipe_available(r, level, stats, purchased):
            continue
        rows.append({
            "id": r["id"],
            "name": r["name"],
            "level": r["level"],
            "xp": r["xp"],
            "seconds": r["seconds"],
            "xph": r["xp"] / r["seconds"] * 3600.0,
            "stock": max_bottlings(r, bank, gold),
            "ings": r["ing_text"],
        })
    rows.sort(key=lambda r: (-r["xph"], r["id"]))
    return rows[:limit], len(rows)


def build_page_data(b, recs, bank, gold, cur_xp, purchased_ids, target=99, top=20):
    """生成 Melvor2Helper「升级规划 → Herblore」所需数据。"""
    stats = parse_stat_dict(b, "HerbloreItemGained")
    start_level = level_for(cur_xp)
    stock = stock_route(recs, bank, gold, cur_xp, target,
                        stats=stats, purchased=purchased_ids)
    theory = theory_route(recs, cur_xp, target,
                          stats=stats, purchased=purchased_ids)
    rows, total = available_recipes(
        recs, bank, gold, start_level, stats, purchased_ids, limit=top)
    return {
        "error": None,
        "start_xp": float(cur_xp),
        "start_level": int(start_level),
        "target": int(target),
        "gold": int(gold),
        "stock": stock,
        "theory": theory,
        "recipes": rows,
        "recipe_total": total,
    }


def main():
    ap = argparse.ArgumentParser(description="Melvor Idle 2 Herblore 升级路线规划")
    ap.add_argument("--bin", default=os.path.join(HERE, "save_decoded.bin"),
                    help="解压后的存档（默认 save_decoded.bin）")
    ap.add_argument("--target", type=int, default=0)
    ap.add_argument("--table", action="store_true")
    args = ap.parse_args()

    recs = load_recipes()
    b = open(args.bin, "rb").read()
    skills = parse_skills(b)
    bank = decode_save.parse_bank(b)
    header = decode_save.parse_header(b)
    purchased = parse_shop_purchases(b)
    stats = parse_stat_dict(b, "HerbloreItemGained")
    cur = skills.get("Herblore", 0.0)
    lv = level_for(cur)
    target = args.target or min(99, lv + 8)

    print(f"当前 Herblore: {cur:,.0f} XP → 等级 {lv} | 金币 {header.get('gp', 0):,}")
    print(f"目标 {target} 级需要 {CURVE[target-1]:,} XP，还差 {CURVE[target-1]-cur:,.0f}")
    print("（每次灌装 BaseExperience；每批最多 10 次灌装）\n")

    if args.table:
        rows, total = available_recipes(
            recs, bank, header.get("gp", 0), lv, stats, purchased)
        for r in rows:
            print("  L%2d %-26s %3dXP/灌 %4.1fs %7.0f/h  库存可灌 %s  %s" % (
                r["level"], r["id"], r["xp"], r["seconds"], r["xph"],
                r["stock"], " + ".join("%s×%s" % (n, q) for n, q in r["ings"])))
        print(f"\n显示 {len(rows)} / {total} 个已解锁配方。")
        return

    data = build_page_data(b, recs, bank, header.get("gp", 0), cur,
                           purchased, target=target)
    stock = data["stock"]
    print("当前库存路线（含补瓶/磨骨）：")
    for s in stock["steps"]:
        print("  L%s→%s %-28s x%5s灌 %3dXP/灌 %7.0fXP/h %8.2fh" % (
            s["start"], s["end"], s["recipe"], format(int(s["times"]), ","),
            s["xp_per"], s["xph"], s["total_seconds"] / 3600.0))
    print(f"  合计 {stock['seconds'] / 3600.0:.2f} 小时，{stock['xp']:,.0f} XP "
          f"→ 等级 {stock['reached']}；金币剩余 {stock['gold_left']:,}\n")

    theory = data["theory"]
    print("材料充足时的最快路线（仅计酿造，检查解锁条件）：")
    for s in theory["steps"]:
        print("  L%s→%s %-28s x%5s灌 %3dXP/灌 %7.0fXP/h %8.2fh" % (
            s["start"], s["end"], s["recipe"], format(int(s["times"]), ","),
            s["xp_per"], s["xph"], s["total_seconds"] / 3600.0))
    print(f"  合计 {theory['seconds'] / 3600.0:.2f} 小时，{theory['xp']:,.0f} XP "
          f"→ 等级 {theory['reached']}")


if __name__ == "__main__":
    main()
