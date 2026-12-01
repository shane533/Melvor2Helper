#!/usr/bin/env python3
"""Melvor Idle 2 · Herblore 升级路线规划

机制（2026-12 修正，已用存档统计 + 游戏内表现交叉验证）：
  * 一批（brew）= Preparing + Heating + Stirring 各一次，然后连续 **灌装 N 次**（N ≤ 10）
  * **每次灌装都给一次 BaseExperience**，并且各消耗 1 套材料、产出配方的 Products（15 份）
  * 所以一批的 XP = N × BaseExperience；耗时 = (Prep+Heat+Stir) + N × BottlingInterval
  * 折算到每次灌装：XP/h = BaseExperience ÷ ((Prep+Heat+Stir + 10×Bottling)/10) × 3600

存档交叉验证（2026-12-01 快照）：
  7,564 次灌装（按产物 15/次折算）× BaseExperience = 128,624，实际 124,086（差 3.7%）
  按「每批 phases + 10×bottling」算总时长 11.9h，实际记录 10.8h
  —— 若按"每批只给一次经验"则只会有 12.9k XP / 53h，与存档完全不符。

用法：
  python -I herblore_plan.py --target 60
  python -I herblore_plan.py --table
"""
import argparse
import json
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from crafting_plan import CURVE, level_for, parse_bank, parse_skills  # noqa: E402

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


def load_recipes():
    obj = json.load(open(DATA, encoding="utf-8"))
    recs = {}
    for r in obj["Objects"]["HerbloreRecipe"]:
        lv = 1
        for q in r.get("Requirements") or []:
            if str(q.get("Type", "")).endswith(":Level"):
                lv = q["Data"].get("Level", 1)
        phases = (r["BasePreparingInterval"] + r["BaseHeatingInterval"] +
                  r["BaseStirringInterval"]) / 1000.0
        bott = r["BaseBottlingInterval"] / 1000.0
        # 一批 10 次灌装的总耗时，折算成"每次灌装"的秒数
        per_bottle_s = (phases + MAX_BOTTLED * bott) / MAX_BOTTLED
        recs[short(r["Id"])] = {
            "id": short(r["Id"]),
            "level": lv,
            "xp": r["BaseExperience"],          # 每次灌装的经验
            "seconds": per_bottle_s,            # 每次灌装摊到的秒数
            "ing": [(short(i["Item"]), i["Quantity"]) for i in (r.get("Ingredients") or {}).get("Items") or []],
            "prod": [(short(p["Item"]), p.get("Quantity") or 1) for p in r.get("Products") or []],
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


def plan(recs, stock, gold, cur_xp, target):
    need_xp = CURVE[target - 1] - cur_xp
    bank = dict(stock)
    steps = []
    xp = 0.0
    sec = 0.0
    while xp < need_xp - 1e-9:
        lv = level_for(cur_xp + xp)
        best = None
        for name, r in recs.items():
            if r["level"] > lv:
                continue
            n = 10 ** 9
            for it, q in r["ing"]:
                if it == "EmptyVial":
                    avail = vial_avail(bank, gold)
                elif it == "CrushedBone":
                    avail = bone_avail(bank)
                else:
                    avail = bank.get(it, 0)
                n = min(n, avail // q)
            if n <= 0:
                continue
            rate = r["xp"] / r["seconds"]
            if best is None or rate > best[0]:
                best = (rate, name, n)
        if best is None:
            break
        rate, name, n = best
        r = recs[name]
        nxt = CURVE[lv] if lv < target else CURVE[target - 1]
        n = max(1, min(n, math.ceil((nxt - (cur_xp + xp)) / r["xp"])))
        for it, q in r["ing"]:
            need = q * n
            if it == "EmptyVial":
                gold, ds = take_vials(bank, gold, need)
                sec += ds
            elif it == "CrushedBone":
                sec += take_bones(bank, need)
            else:
                bank[it] = bank.get(it, 0) - need
        for p, q in r["prod"]:
            bank[p] = bank.get(p, 0) + q * n
        gain = n * r["xp"]
        xp += gain
        sec += n * r["seconds"]
        steps.append((lv, name, n, r["xp"], n * r["seconds"], gain))
    return steps, xp, sec, gold


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=os.path.join(HERE, "save_decoded.bin"))
    ap.add_argument("--target", type=int, default=0)
    ap.add_argument("--table", action="store_true")
    args = ap.parse_args()

    recs = load_recipes()
    b = open(args.bin, "rb").read()
    skills = parse_skills(b)
    obj = json.load(open(DATA, encoding="utf-8"))
    items = {short(i["Id"]) for i in obj["Objects"]["Item"]}
    bank = parse_bank(b, items)

    cur = skills.get("Herblore", 0)
    lv = level_for(cur)
    target = args.target or min(99, lv + 8)

    p = 4 + 16

    def rstr(pp):
        n = sh = 0
        while True:
            x = b[pp]
            pp += 1
            n |= (x & 0x7F) << sh
            if not x & 0x80:
                break
            sh += 7
        return b[pp:pp + n].decode("utf-8", "replace"), pp + n

    _, p = rstr(p)
    _, p = rstr(p)
    p += 8
    for _ in range(4):
        _, p = rstr(p)
    p += 4
    gold = struct.unpack_from("<q", b, p)[0]

    print(f"当前 Herblore: {cur:,.0f} XP → 等级 {lv} | 金币 {gold:,}")
    print(f"目标 {target} 级需要 {CURVE[target-1]:,} XP，还差 {CURVE[target-1]-cur:,.0f}")
    print("（每次灌装 BaseExperience；每批最多 10 次灌装）\n")

    if args.table:
        rows = sorted((r for r in recs.values() if r["level"] <= lv),
                      key=lambda r: -r["xp"] / r["seconds"] * 3600)
        for r in rows[:20]:
            print(f"  L{r['level']:>2} {r['id']:26s} {r['xp']:>3}XP/灌  {r['seconds']:>4.1f}s  "
                  f"{r['xp']/r['seconds']*3600:>7.0f}/h  {r['ing']}")
        return

    steps, xp, sec, gold_left = plan(recs, bank, gold, cur, target)
    cum = cur
    for l, name, n, per, s, gain in steps:
        cum += gain
        print(f"  L{l} → {name:26s} x{n:>5} 灌  {per:>3}XP  {s/3600:>5.2f}h  "
              f"共{gain:>8,.0f}XP → {cum:>10,.0f} (Lv{level_for(cum)})")
    print(f"\n合计 {sec/3600:.1f} 小时，{xp:,.0f} XP → 等级 {level_for(cur+xp)}；金币剩余 {gold_left:,.0f}")


if __name__ == "__main__":
    main()
