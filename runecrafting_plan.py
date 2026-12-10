#!/usr/bin/env python3
"""Melvor Idle 2 · Runecrafting 升级路线规划器

依赖：
  - MelvorBase.json     静态数据
  - save_decoded.bin    解压后的存档（decode_save.py / decode_save_win.ps1 产物）

用法：
  python -I runecrafting_plan.py --bin save_decoded.bin
  python -I runecrafting_plan.py --bin save_decoded.bin --target 80
  python -I runecrafting_plan.py --bin save_decoded.bin --top 25 --assume-ranks

机制（反编译 Components/ArtisanAction 确认）：
  * Runecrafting 用的是通用 ArtisanRecipe；一次制作 = `Steps` 个 tick，每 tick `BaseInterval`ms
    （RecipeHealth 初值 = Steps，每 tick 扣 1，扣到 0 才出货）。
  * 出货时结算一次 `BaseExperience`（AddRecipeRewards → AddStatsXp），材料只扣一次。
  * 因此：XP/小时 = BaseExperience / (Steps × BaseInterval / 1000) × 3600。
  * 没有成功率；PreservationChance / SkipStepChance 默认 0，只会更快。

注意：本工具只算 Runecrafting 本身的经验，不把「挖 RuneEssence / 搓 UnpoweredOrb /
牧场 Silk / 战斗掉符文」的时间摊进来——那部分单独在 md 里说明。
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

# 材料来源提示（只做展示用）
SOURCE_HINT = {
    "RuneEssence": "Mining 挖（每次 2 个）",
    "PureEssence": "Mining 挖（每次 2 个）",
    "UnpoweredOrb": "Crafting Lv5（3 MoltenGlass）",
    "MoltenGlass": "Smithing/挖矿",
    "Silk": "牧场 Silkworm（Ranching 45）",
    "Wool": "牧场 Sheep",
    "NightreedBraid": "Crafting Lv45（1 Nightreed）",
    "Nightreed": "采集/掉落",
    "AstralRune": "Runecrafting 75（PureEssence + Stardust）",
    "Stardust": "Mining FallenStar",
    "BloodRune": "Runecrafting 85（2 PureEssence）",
    "SoulRune": "Runecrafting 95（2 PureEssence）",
    "MeteoriteRod": "Smithing Lv75（MeteoriteBar）",
    "RefinedMeteoriteRod": "Smithing Lv94",
    "HardOakLog": "Woodcutting",
    "YewLog": "Woodcutting",
    "TeakLog": "Woodcutting",
    "WillowLog": "Woodcutting",
}


def short(x):
    return x.split(":", 1)[-1] if isinstance(x, str) else x


def fmt_time(hours):
    seconds = hours * 3600
    if seconds < 60:
        return "%.0f 秒" % seconds
    if seconds < 3600:
        return "%.1f 分" % (seconds / 60)
    if seconds < 86400:
        return "%.1f 小时" % (seconds / 3600)
    return "%.2f 天" % (seconds / 86400)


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


# ---------------- 配方 ----------------
def load_recipes():
    out = []
    seen = set()
    for r in OBJ["ArtisanRecipe"]:
        sub = (r.get("Subcategory") or "").split(":")[-1]
        cat = (r.get("Category") or "").split(":")[-1]
        if not (sub.startswith("Runecrafting") or cat in ("StandardRunes", "CombinationRunes")):
            continue
        if r["Id"] in seen:
            continue
        seen.add(r["Id"])
        lv, gates = 1, []
        for q in r.get("Requirements") or []:
            t = short(q.get("Type"))
            if t == "Level":
                lv = max(lv, (q.get("Data") or {}).get("Level", 1))
            else:
                gates.append(t)
        secs = r["BaseInterval"] * r.get("Steps", 1) / 1000.0
        out.append({
            "id": r["Id"],
            "lv": lv,
            "xp": r["BaseExperience"],
            "secs": secs,
            "steps": r.get("Steps", 1),
            "xph": r["BaseExperience"] / secs * 3600,
            "ings": [(short(i["Item"]), i["Quantity"]) for i in r["Ingredients"]["Items"]],
            "gates": gates,
            "cat": cat,
            "sub": sub,
        })
    out.sort(key=lambda x: -x["xph"])
    return out


RECIPES = load_recipes()


def crafts_left(rec, bank):
    best = None
    for item, qty in rec["ings"]:
        c = bank.get(item, 0) // qty
        best = c if best is None else min(best, c)
    return 10 ** 9 if best is None else best


def availability(rec, level, allow_ranks):
    if rec["lv"] > level:
        return "需 Lv%d" % rec["lv"]
    if rec["gates"] and not allow_ranks:
        return "需 " + "/".join(rec["gates"])
    return ""


# ---------------- 模拟 ----------------
def theory_route(xp, level, target):
    """假设材料无限，按当前等级能做的最高 XP/h 排。"""
    segs = []
    for lv in range(level, target):
        cands = [r for r in RECIPES if r["lv"] <= lv and not r["gates"]]
        if not cands:
            break
        best = max(cands, key=lambda r: r["xph"])
        need = max(0.0, CURVE[lv] - xp)
        if need <= 0:
            continue
        hours = need / best["xph"]
        if segs and segs[-1]["rec"]["id"] == best["id"]:
            segs[-1]["end"] = lv + 1
            segs[-1]["hours"] += hours
            segs[-1]["xp"] += need
        else:
            segs.append({"start": lv, "end": lv + 1, "rec": best, "hours": hours, "xp": need})
        xp = CURVE[lv]
    return segs


def stock_route(xp, level, bank, target, allow_ranks):
    """按当前库存贪心：每次选「现有材料能做一次」的最高 XP/h。"""
    bank = dict(bank)
    segs = []
    stuck = None
    guard = 0
    while level < target and guard < 5000:
        guard += 1
        cands = [r for r in RECIPES
                 if not availability(r, level, allow_ranks) and crafts_left(r, bank) > 0]
        if not cands:
            stuck = level
            break
        best = max(cands, key=lambda r: r["xph"])
        n = crafts_left(best, bank)
        need = max(0, CURVE[level] - xp)
        n = min(n, max(1, int(need // best["xp"]) + 1))
        gained = n * best["xp"]
        hours = n * best["secs"] / 3600
        for item, qty in best["ings"]:
            bank[item] = bank.get(item, 0) - qty * n
        xp += gained
        new_lv = level_for(xp)
        if segs and segs[-1]["rec"]["id"] == best["id"]:
            segs[-1]["end"] = max(segs[-1]["end"], new_lv)
            segs[-1]["hours"] += hours
            segs[-1]["xp"] += gained
        else:
            segs.append({"start": level, "end": max(level, new_lv), "rec": best,
                         "hours": hours, "xp": gained})
        level = new_lv
    return segs, level, xp, stuck, bank


# ---------------- 输出 ----------------
def print_state(header, xp, level):
    print("角色：%s   Runecrafting %d 级   XP %s" % (
        header.get("name", "?"), level, format(int(xp), ",")))
    if level < 99:
        print("距 %d 级：%s XP    距 99 级：%s XP" % (
            level + 1, format(int(CURVE[level] - xp), ","),
            format(int(CURVE[98] - xp), ",")))
    if header.get("active"):
        print("当前动作：%s / %s" % (header["active"][0], header["active"][2]))
    print()


def print_table(bank, level, allow_ranks, top):
    rows = []
    for r in RECIPES:
        reason = availability(r, level, allow_ranks)
        left = crafts_left(r, bank)
        rows.append((r, reason, left))
    rows.sort(key=lambda x: -x[0]["xph"])
    print("%-30s %3s %6s %6s %9s %10s %9s  %s" % (
        "Recipe", "Lv", "XP", "秒/次", "XP/小时", "库存可做", "可做时长", "状态"))
    print("-" * 132)
    for r, reason, left in rows[:top]:
        stock = "-" if left >= 10 ** 9 else "%d 次" % left
        hrs = "-" if left >= 10 ** 9 else fmt_time(left * r["secs"] / 3600)
        mats = " + ".join("%s×%d" % (i, q) for i, q in r["ings"])
        print("%-30s %3d %6d %6.1f %9.0f %10s %9s  %s" % (
            r["id"], r["lv"], r["xp"], r["secs"], r["xph"], stock, hrs, reason or "✓"))
        print("%34s%s" % ("", mats))
    print()


def print_route(segs, title, end_level=None):
    print(title)
    print("%-10s %-30s %7s %10s %10s %12s" % ("等级段", "Recipe", "秒/次", "XP/次", "本段经验", "本段耗时"))
    print("-" * 96)
    total = 0.0
    for s in segs:
        total += s["hours"]
        label = "%d-%d" % (s["start"], s["end"])
        xp = s.get("xp")
        print("%-10s %-30s %7.1f %10d %10s %12s" % (
            label, s["rec"]["id"], s["rec"]["secs"], s["rec"]["xp"],
            "-" if xp is None else format(int(xp), ","), fmt_time(s["hours"])))
    print("-" * 96)
    print("合计：%s" % fmt_time(total))
    print()


def print_missing(bank, level, allow_ranks, top=12):
    """库存路线卡住时，列出「差一点就能做」的材料。"""
    rows = []
    for r in RECIPES:
        if availability(r, level, allow_ranks):
            continue
        if not r["ings"]:
            continue
        gaps = [(i, q, bank.get(i, 0)) for i, q in r["ings"] if bank.get(i, 0) < q]
        if gaps:
            rows.append((r, gaps))
    rows.sort(key=lambda x: -x[0]["xph"])
    print("卡住时最接近可用的配方（只差这些材料）：")
    for r, gaps in rows[:top]:
        print("  %-30s Lv%-2d %7.0f XP/h  缺 %s" % (
            r["id"], r["lv"], r["xph"],
            ", ".join("%s %d/%d" % (i, have, q) for i, q, have in gaps)))
    print()


def main():
    ap = argparse.ArgumentParser(description="Melvor Idle 2 Runecrafting 升级路线规划")
    ap.add_argument("--bin", default=os.path.join(HERE, "save_decoded.bin"),
                    help="解压后的存档（默认 save_decoded.bin）")
    ap.add_argument("--target", type=int, default=99, help="目标等级（默认 99）")
    ap.add_argument("--top", type=int, default=18, help="配方表条数（默认 18）")
    ap.add_argument("--assume-ranks", action="store_true",
                    help="假设 MasteryGuild 等级要求已满足（符文包配方）")
    args = ap.parse_args()

    if not os.path.exists(args.bin):
        raise SystemExit("找不到存档：%s" % args.bin)
    if decode_save is None:
        raise SystemExit("无法 import decode_save：%s" % _DECODE_ERR)
    b = open(args.bin, "rb").read()
    header = decode_save.parse_header(b)
    skills = decode_save.parse_skills(b)
    xp, level = skills.get("Runecrafting", (0.0, 1))
    bank = decode_save.parse_bank(b)

    print_state(header, xp, level)
    print_table(bank, level, args.assume_ranks, args.top)

    segs = theory_route(xp, level, args.target)
    print_route(segs, "理论最快（假设材料无限，→ %d 级）：" % args.target)

    segs, end_lv, end_xp, stuck, left = stock_route(xp, level, bank, args.target, args.assume_ranks)
    print_route(segs, "按当前库存贪心（→ %d 级）：" % args.target)
    print("库存能到：%d 级（%s XP），合计约 %s" % (
        end_lv, format(int(end_xp), ","),
        fmt_time(sum(s["hours"] for s in segs))))
    if stuck:
        print("之后库存不足，最快可做的配方都缺材料。")
        print()
        print_missing(left, stuck, args.assume_ranks)
    print()


if __name__ == "__main__":
    main()
