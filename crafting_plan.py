#!/usr/bin/env python3
"""Melvor Idle 2 · Crafting 升级路线规划（通用）

依赖：
  - MelvorBase.json         静态数据（extract_melvor_data.py 提取，或从 Melvor2.exe 直接提取）
  - save_decoded.bin        解压后的存档（decode_save.py 的解压产物；Windows 用 decode_save_win.ps1）

用法：
  python -I crafting_plan.py --bin save_decoded.bin --target 60
  python -I crafting_plan.py --bin save_decoded.bin --target 60 --with-astral

机制（已由 DLL 反编译 + 存档统计交叉验证）：
  * 一次制作耗时 = BaseInterval × Steps（RecipeHealth 初始值 = Steps，每 tick 扣 1，扣到 0 才出货）
  * 每次出货给 BaseExperience 点经验，材料只扣一次
  * 因此：XP/秒 = BaseExperience / (Steps × BaseInterval / 1000)
"""
import argparse
import json
import math
import os
import re
import struct
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "MelvorBase.json")

# 需要 Astrology 节点才解锁的配方前缀（默认排除）
LOCKED_PREFIXES = ("Astral",)

# 可现场制作的中间材料：item -> (配方 Id, 每次产出)
PRODUCE = {
    "Leather": ("Leather", 2),
    "Topaz": ("Topaz", 1),
    "Ruby": ("Ruby", 1),
    "Rope": ("Rope", 3),
    "String": ("String", 3),
    "ReinforcedString": ("ReinforcedString", 3),
    "EmptyVial": ("EmptyVial", 20),
    "GlassJar": ("GlassJar", 1),
}


def short(x):
    return x.split(":", 1)[1] if ":" in x else x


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


# ---------------- 数据 ----------------
def load_recipes(path=DATA):
    obj = json.load(open(path, encoding="utf-8"))
    items = {short(i["Id"]): i for i in obj["Objects"]["Item"]}
    raw = {short(r["Id"]): r for r in obj["Objects"]["ArtisanRecipe"]}
    recs = {}
    for ref in obj["EntityConfig"]["MelvorBase:Crafting"]["Recipes"]:
        rid = short(ref["Id"])
        r = raw[rid]
        lv = 1
        for req in r.get("Requirements") or []:
            if str(req.get("Type", "")).endswith(":Level"):
                lv = req["Data"].get("Level", 1)
        steps = r.get("Steps") or 1
        interval = r.get("BaseInterval") or 2000
        recs[rid] = {
            "id": rid,
            "level": lv,
            "xp": r.get("BaseExperience") or 0,
            "steps": steps,
            "seconds": steps * interval / 1000.0,
            "ing": [(short(i["Item"]), i["Quantity"]) for i in (r.get("Ingredients") or {}).get("Items") or []],
            "prod": [(short(p["Item"]), p.get("Quantity") or 1) for p in r.get("Products") or []],
        }
    return recs, items


# ---------------- 存档 ----------------
def _rstr(b, p):
    if p >= len(b):
        return None, p
    n = sh = 0
    while True:
        if p >= len(b):
            return None, p
        x = b[p]
        p += 1
        n |= (x & 0x7F) << sh
        if not x & 0x80:
            break
        sh += 7
        if sh > 28:
            return None, p
    return b[p:p + n], p + n


def parse_skills(b):
    """按"组件 = [u8 名字长度][名字][u32 长度][u32 字段数][字段...]"结构解析技能经验。"""
    n = len(b)
    skills = {}

    def rstr(p):
        if p < 0 or p >= n:
            return None, p
        ln = b[p]
        if not (0 < ln < 120) or p + 1 + ln > n:
            return None, p
        try:
            t = b[p + 1:p + 1 + ln].decode("ascii")
        except Exception:
            return None, p
        if any(ord(c) < 32 for c in t):
            return None, p
        return t, p + 1 + ln

    for i in range(1, n - 8):
        ln = b[i]
        if not (12 < ln < 40) or b[i + 1:i + 12] != b"MelvorBase:":
            continue
        try:
            tid = b[i + 1:i + 1 + ln].decode("ascii")
        except Exception:
            continue
        p = i + 1 + ln
        size = int.from_bytes(b[p:p + 4], "little")
        cnt = int.from_bytes(b[p + 4:p + 8], "little")
        if not (0 < size < 3_000_000 and 0 < cnt < 40):
            continue
        q, fields, ok = p + 8, [], True
        for _ in range(cnt):
            name, q2 = rstr(q)
            if name is None:
                ok = False
                break
            ds = int.from_bytes(b[q2:q2 + 4], "little")
            fields.append((name, q2 + 4, ds))
            q = q2 + 4 + ds
        if not ok or abs(q - (p + 8) - size) > 8:
            continue
        for name, off, ds in fields:
            if name == "Experience" and ds == 8:
                xp = struct.unpack_from("<d", b, off)[0]
                if 0 <= xp < 1e9:
                    skills.setdefault(tid.split(":", 1)[1], xp)
    return skills


def parse_bank(b, items, span=200_000):
    """银行每格: [数量 int32][bool 占位][bool 锁定][物品 ID]，用相邻条目校验。"""
    start = b.find(b"MelvorBase:Bank")
    if start < 0:
        return {}
    names = {("MelvorBase:" + k).encode(): k for k in items}

    def entry(p):
        if p + 8 >= len(b) or b[p + 4] not in (0, 1) or b[p + 5] not in (0, 1):
            return None
        s, end = _rstr(b, p + 6)
        if not s or s not in names:
            return None
        qty = struct.unpack_from("<i", b, p)[0]
        if qty < 0 or qty > 10 ** 9:
            return None
        return s, qty, end

    found = []
    for p in range(start, min(len(b), start + span)):
        e = entry(p)
        if e:
            found.append((e[0], e[1], p, e[2]))
    starts = {p for _, _, p, _ in found}
    ends = {end for _, _, _, end in found}
    bank = {}
    for name, qty, p, end in found:
        if p in ends or end in starts:
            key = names[name]
            bank[key] = bank.get(key, 0) + qty
    return bank


# ---------------- 规划 ----------------
def feasible(recs, name, stock):
    r = recs[name]
    if not r["ing"]:
        return 0
    return min(stock.get(it, 0) // q for it, q in r["ing"])


def prod_chain(recs, item, depth=0):
    """item 的可生产链：返回 (基础物品, 每次产出, 生产配方)，深度最多 2 层。"""
    if item not in PRODUCE or depth > 2:
        return None
    rid, per = PRODUCE[item]
    r = recs[rid]
    if len(r["ing"]) == 1:
        base, base_q = r["ing"][0]
        return (base, base_q, per, rid)
    return None


def available(recs, item, stock):
    """当前库存 + 可现场生产出来的上限（一层）。"""
    have = stock.get(item, 0)
    ch = prod_chain(recs, item)
    if not ch:
        return have
    base, base_q, per, rid = ch
    return have + (stock.get(base, 0) // base_q) * per


def max_batch(recs, name, stock):
    r = recs[name]
    if not r["ing"]:
        return 0
    return min(available(recs, it, stock) // q for it, q in r["ing"])


def plan_batch(recs, name, n, stock):
    """返回 (生产动作数, 生产经验, 生产秒数)，并把生产结果计入 stock。"""
    r = recs[name]
    acts = xp = sec = 0.0
    for it, q in r["ing"]:
        have = stock.get(it, 0)
        need = q * n
        if have >= need:
            continue
        ch = prod_chain(recs, it)
        if not ch:
            continue
        base, base_q, per, rid = ch
        k = math.ceil((need - have) / per)
        pr = recs[rid]
        stock[base] = stock.get(base, 0) - base_q * k
        stock[it] = have + per * k
        acts += k
        xp += k * pr["xp"]
        sec += k * pr["seconds"]
    return acts, xp, sec


def apply(recs, name, times, stock):
    for it, q in recs[name]["ing"]:
        stock[it] = stock.get(it, 0) - q * times
    for p, q in recs[name]["prod"]:
        stock[p] = stock.get(p, 0) + q * times


def make_plan(recs, bank, cur_xp, target, with_astral=False):
    need = CURVE[target - 1] - cur_xp
    stock = dict(bank)
    steps = []
    xp = 0.0
    sec = 0.0

    def batch_cost(name, n):
        r = recs[name]
        pacts = pxp = psec = 0.0
        for it, q in r["ing"]:
            have = stock.get(it, 0)
            if have >= q * n:
                continue
            ch = prod_chain(recs, it)
            if not ch:
                return None
            base, base_q, per, rid = ch
            k = math.ceil((q * n - have) / per)
            pacts += k
            pxp += k * recs[rid]["xp"]
            psec += k * recs[rid]["seconds"]
        return pacts, pxp, psec

    while xp < need - 1e-9:
        lv = level_for(cur_xp + xp)
        best = None
        for name, r in recs.items():
            if r["level"] > lv or not r["ing"]:
                continue
            if not with_astral and name.startswith(LOCKED_PREFIXES):
                continue
            direct = min(stock.get(it, 0) // q for it, q in r["ing"])
            if direct > 0:
                n = min(direct, math.ceil((need - xp) / r["xp"]))
                rate = r["xp"] / r["seconds"]
                cand = (rate, name, n, 0.0, 0.0, 0.0)
            else:
                full = max_batch(recs, name, stock)
                if full <= 0:
                    continue
                n = min(full, math.ceil((need - xp) / r["xp"]))
                cost = batch_cost(name, n)
                if cost is None:
                    continue
                pacts, pxp, psec = cost
                total_sec = n * r["seconds"] + psec
                if total_sec <= 0:
                    continue
                rate = (n * r["xp"] + pxp) / total_sec
                cand = (rate, name, n, pacts, pxp, psec)
            if best is None or cand[0] > best[0]:
                best = cand
        if best is None:
            break
        rate, name, n, pacts, pxp, psec = best
        r = recs[name]
        if pacts:
            pb = plan_batch(recs, name, n, stock)
            xp += pb[1]
            sec += pb[2]
            steps.append({"name": name + " (备料)", "times": int(pb[0]), "per": pb[1] / max(pb[0], 1),
                          "gain": pb[1], "sec": pb[2]})
        apply(recs, name, n, stock)
        xp += n * r["xp"]
        sec += n * r["seconds"]
        steps.append({"name": name, "times": n, "per": r["xp"], "gain": n * r["xp"], "sec": n * r["seconds"]})
    return steps, xp, sec, stock


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=os.path.join(HERE, "save_decoded.bin"))
    ap.add_argument("--target", type=int, default=0, help="目标等级；默认当前等级 +5")
    ap.add_argument("--with-astral", action="store_true", help="包含需要 Astrology 解锁的星光配方")
    ap.add_argument("--bank", action="store_true", help="打印完整银行库存")
    ap.add_argument("--items", default="", help="只打印这些物品的数量，逗号分隔")
    ap.add_argument("--csv", default="", help="把全部 Crafting 配方导出为 CSV")
    args = ap.parse_args()

    recs, items = load_recipes()
    b = open(args.bin, "rb").read()
    skills = parse_skills(b)
    bank = parse_bank(b, items)
    cur = skills.get("Crafting", 0)
    lv = level_for(cur)
    target = args.target or min(99, lv + 5)

    if args.bank:
        print(f"银行库存（{len(bank)} 种）:")
        for k, v in sorted(bank.items(), key=lambda x: -x[1]):
            print(f"  {k:28s} {v:>10,}")
        return
    if args.items:
        print("指定物品:")
        for k in [x.strip() for x in args.items.split(",") if x.strip()]:
            print(f"  {k:28s} {bank.get(k, 0):>10,}")
        return

    if args.csv:
        import csv
        with open(args.csv, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["level", "recipe", "xp", "steps", "seconds", "xp_per_hour",
                        "ingredients", "products"])
            for name, r in sorted(recs.items(), key=lambda kv: (kv[1]["level"], -kv[1]["xp"])):
                w.writerow([r["level"], name, r["xp"], r["steps"], f"{r['seconds']:.0f}",
                            f"{r['xp'] / r['seconds'] * 3600:.0f}",
                            " ".join(f"{i}x{q}" for i, q in r["ing"]),
                            " ".join(f"{p}x{q}" for p, q in r["prod"])])
        print(f"已写入 {args.csv}（{len(recs)} 条 Crafting 配方）")
        return

    print(f"当前 Crafting: {cur:,.0f} XP → 等级 {lv}")
    print(f"目标 {target} 级: 需要 {CURVE[target-1]:,} XP，还差 {CURVE[target-1]-cur:,.0f} XP\n")

    steps, xp, sec, left = make_plan(recs, bank, cur, target, args.with_astral)
    print("推荐顺序（XP/秒 = BaseExperience ÷ (Steps × 间隔)）:")
    cum = cur
    for st in steps:
        cum += st["gain"]
        print(f"  {st['name']:26s} x{st['times']:>5}  {st['per']:>5.1f}XP  {st['sec']/60:>7.1f}分"
              f"  共{st['gain']:>8,.0f}XP  → {cum:>10,.0f} XP (Lv{level_for(cum)})")
    total_acts = sum(st["times"] for st in steps)
    print(f"\n合计：{total_acts:,} 次动作，{sec/3600:.2f} 小时，{xp:,.0f} XP → 等级 {level_for(cur+xp)}")


if __name__ == "__main__":
    main()
