#!/usr/bin/env python3
"""Melvor Idle 2 · Mining 升级路线规划器（通用）

依赖：
  - MelvorBase.json          静态数据
  - save_decoded.bin         解压后的存档（decode_save.py 的解压产物）

用法：
  python3 -I mining_plan.py --bin save_decoded.bin
  python3 -I mining_plan.py --bin save_decoded.bin --target 99
  python3 -I mining_plan.py --bin save_decoded.bin --densecoal   # 假设 DenseCoal 已解锁

机制（反编译 MiningActionComponent 确认）：
  * 所有矿点 BaseInterval = 1500ms。
  * XP 只在岩石破碎时结算（AddStatsXp 在 broken 分支里），未破不给经验。
  * 破岩率 p = BaseProductChance × (1 + Σ PercentIncreaseRockBreakChance)，夹在 [0,1]。
  * 进度条：每次未破 progress += p，progress >= 0.9999 必破。
    期望动作数 E = Σ_{j=0..K-1}(1-p)^j，K = ceil((0.9999 - MinimumProspecting) / p)。
  * XP/小时 = BaseExperience / E × 3600 / (Interval/1000)。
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

# decode_save.py 与 MelvorBase.json 同目录
if HERE not in sys.path:
    sys.path.insert(0, HERE)
try:
    import decode_save
    _DECODE_ERR = None
except Exception as exc:  # pragma: no cover
    decode_save = None
    _DECODE_ERR = exc


def short(x):
    return x.split(":", 1)[-1] if isinstance(x, str) else x


RAW = json.load(open(DATA, encoding="utf-8"))
OBJ = RAW["Objects"]
RECIPES = OBJ["MiningRecipe"]
ITEMS = {o["Id"]: o for o in OBJ["Item"]}
SHOP = {o["Id"]: o for o in OBJ["ShopPurchase"]}
PETS = {o["Id"]: o for o in OBJ.get("Pet", [])}
ASTRO = {o["Id"]: o for o in OBJ.get("AstrologyNode", [])}
TOOLBELT_ITEMS = {
    o["Id"] for o in OBJ["Item"]
    if isinstance(o.get("Capabilities"), dict)
    and "MelvorBase:Toolbelt" in o["Capabilities"]
}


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
def has_lp_str(blob, s):
    """blob 中是否存在长度前缀字符串 s（1 字节长度，<128）。"""
    if isinstance(s, str):
        s = s.encode()
    if len(s) >= 128:
        return False
    return bytes([len(s)]) + s in blob


def parse_save_state(b):
    if decode_save is None:
        raise SystemExit("无法 import decode_save：%s" % _DECODE_ERR)

    header = decode_save.parse_header(b)
    skills = decode_save.parse_skills(b)   # {skill: (xp, level)}
    bank = decode_save.parse_bank(b)

    # Mining 工具带：从 MiningHelmet 槽到 ToolbeltEquipping 组件
    start = b.find(b"MelvorBase:MiningHelmet")
    end = b.find(b"ToolbeltEquipping", start) if start >= 0 else -1
    toolbelt_region = b[start:end] if start >= 0 and end >= 0 else b""
    equipped = {
        i for i in TOOLBELT_ITEMS
        if has_lp_str(toolbelt_region, "MelvorBase:" + i)
    }

    # 商店已购列表
    s = b.find(b"MelvorBase:Shop")
    e = b.find(b"Statistics", s) if s >= 0 else -1
    shop_region = b[s:e] if s >= 0 and e >= 0 else b""
    purchases = {
        i for i in SHOP
        if has_lp_str(shop_region, "MelvorBase:" + i)
    }

    # Mining 实体的 Pets 段（Stanley 是挖矿宠物）
    pets = set()
    if start >= 0:
        anchor = b.find(b"ToolbeltEquipping", start)
        p = b.find(b"\x04Pets", anchor) if anchor >= 0 else -1
        if p >= 0:
            pets_region = b[p:p + 800]
            pets = {
                i for i in PETS
                if has_lp_str(pets_region, "MelvorBase:" + i)
            }

    # 占星已激活节点（只有 Terra 影响 Mining 破岩率）
    astro = {
        i for i in ASTRO
        if has_lp_str(b, "MelvorBase:" + i)
    }

    return header, skills, bank, equipped, purchases, pets, astro


# ---------------- 加成解析 ----------------
def mining_mods(obj):
    """提取对象里所有 MiningAction 加成。"""
    out = []

    def walk(x):
        if isinstance(x, dict):
            st = x.get("Stat")
            if isinstance(st, dict) and st.get("StatsType") == "MelvorBase:MiningAction":
                lc = x.get("LocalContext") or {}
                out.append({
                    "stat": st.get("Name"),
                    "value": float(x.get("Value") or 0),
                    "category": short(lc.get("Category")),
                    "recipe": short(lc.get("Recipe")),
                })
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(obj)
    return out


def active_sources(state):
    _header, _skills, _bank, equipped, purchases, pets, astro = state
    sources = []
    for i in sorted(equipped):
        if i in ITEMS:
            sources.append((i, mining_mods(ITEMS[i])))
    for i in sorted(purchases):
        if i in SHOP:
            sources.append((i, mining_mods(SHOP[i])))
    for i in sorted(pets):
        if i in PETS:
            sources.append((i, mining_mods(PETS[i])))
    for i in sorted(astro):
        if i in ASTRO:
            sources.append((i, mining_mods(ASTRO[i])))
    return sources


def mod_applies(mod, recipe):
    if mod["recipe"] is not None:
        return mod["recipe"] == recipe["Id"]
    if mod["category"] is not None:
        return mod["category"] == short(recipe["Category"])
    return True


def recipe_stats(recipe, sources):
    pct = flat_interval = pct_interval = min_prospecting = 0.0
    for _name, mods in sources:
        for m in mods:
            if not mod_applies(m, recipe):
                continue
            stat = m["stat"]
            if stat == "PercentIncreaseRockBreakChance":
                pct += m["value"]
            elif stat == "FlatInterval":
                flat_interval += m["value"]
            elif stat == "PercentInterval":
                pct_interval += m["value"]
            elif stat == "FlatMinimumProspecting":
                min_prospecting += m["value"]

    p = min(1.0, max(0.0, recipe["BaseProductChance"] * (1 + pct)))
    interval_ms = math.floor((recipe["BaseInterval"] + flat_interval) * (1 + pct_interval))
    if interval_ms <= 0:
        interval_ms = recipe["BaseInterval"]

    if p <= 0:
        expected_actions = float("inf")
    else:
        k = max(1, math.ceil((0.9999 - min_prospecting) / p))
        expected_actions = sum((1 - p) ** j for j in range(k))

    xp_action = recipe["BaseExperience"] / expected_actions if expected_actions else 0.0
    xph = xp_action * 3600 / (interval_ms / 1000.0)
    return {
        "p": p,
        "expected_actions": expected_actions,
        "interval_ms": interval_ms,
        "xp_action": xp_action,
        "xph": xph,
        "min_prospecting": min_prospecting,
    }


# ---------------- 可用性 ----------------
def recipe_availability(recipe, level, equipped, bank, args):
    for req in recipe.get("Requirements") or []:
        typ = short(req.get("Type"))
        data = req.get("Data") or {}
        if typ == "Level":
            need = data.get("Level", 1)
            if level < need:
                return False, "需要 %d 级" % need
        elif typ == "ToolbeltItemEquipped":
            item = short(data.get("Item"))
            if item not in equipped:
                return False, "需要装备 %s" % item
        elif typ == "AgilityCourseStatistic":
            if not args.densecoal:
                return False, "需要 Agility 80 + MapToDenseCave + 50 次 DenseCaveTrail"
            # --densecoal：直接假设该统计要求已满足（含 Agility 80 / Map / 50 次）
        else:
            return False, "未知要求 %s" % typ
    return True, ""


def best_at(level, sources, state, args):
    _header, _skills, bank, equipped, _purchases, _pets, _astro = state
    best = None
    for r in RECIPES:
        ok, _reason = recipe_availability(r, level, equipped, bank, args)
        if not ok:
            continue
        stats = recipe_stats(r, sources)
        if best is None or stats["xph"] > best[1]["xph"]:
            best = (r, stats)
    return best


# ---------------- 路线 ----------------
def compute_route(cur_xp, target, sources, state, args):
    cur_level = level_for(cur_xp)
    if cur_level >= target:
        return [], 0.0, cur_level

    segments = []
    total = 0.0
    xp = cur_xp
    for lv in range(cur_level, target):
        lo = max(xp, CURVE[lv - 1])
        hi = CURVE[lv]
        need = hi - lo
        if need <= 0:
            continue
        best = best_at(lv, sources, state, args)
        if best is None:
            break
        recipe, stats = best
        hours = need / stats["xph"] if stats["xph"] > 0 else 0.0
        total += hours
        if segments and segments[-1]["recipe"]["Id"] == recipe["Id"] and segments[-1]["end"] == lv - 1:
            segments[-1]["end"] = lv
            segments[-1]["need"] += need
            segments[-1]["hours"] += hours
        else:
            segments.append({
                "start": lv, "end": lv, "recipe": recipe,
                "stats": stats, "need": need, "hours": hours,
            })
        xp = hi
    return segments, total, cur_level


def fmt_time(hours):
    seconds = hours * 3600
    if seconds < 60:
        return "%.0f 秒" % seconds
    if seconds < 3600:
        return "%.1f 分" % (seconds / 60)
    if seconds < 86400:
        return "%.1f 小时" % (seconds / 3600)
    return "%.2f 天" % (seconds / 86400)


# ---------------- 输出 ----------------
def print_sources(sources):
    print("激活的 Mining 破岩加成：")
    any_source = False
    for name, mods in sources:
        br = [m for m in mods if m["stat"] == "PercentIncreaseRockBreakChance"]
        if not br:
            continue
        any_source = True
        parts = []
        for m in br:
            scope = m["recipe"] or m["category"] or "全局"
            parts.append("%s +%.0f%%" % (scope, m["value"] * 100))
        print("  %-30s %s" % (name, ", ".join(parts)))
    if not any_source:
        print("  （无）")
    print()
    print("按分类汇总倍率（全局 + 分类；配方专属见上）：")
    for cat in ("Ore", "Gem", "Essence", "Quests"):
        total = 0.0
        for _name, mods in sources:
            for m in mods:
                if (m["stat"] == "PercentIncreaseRockBreakChance"
                        and m["recipe"] is None
                        and (m["category"] is None or m["category"] == cat)):
                    total += m["value"]
        print("  %-8s ×%.2f（+%.0f%%）" % (cat, 1 + total, total * 100))
    print()


def print_table(sources, state, args):
    _header, skills, bank, equipped, _purchases, _pets, _astro = state
    cur_xp = skills.get("Mining", (0, 1))[0]
    cur_level = level_for(cur_xp)
    rows = []
    for r in RECIPES:
        stats = recipe_stats(r, sources)
        ok, reason = recipe_availability(r, cur_level, equipped, bank, args)
        rows.append((stats["xph"], r, stats, ok, reason))
    rows.sort(key=lambda x: -x[0])

    print("%-20s %4s %8s %7s %9s %9s %10s  %s" % (
        "矿点", "需Lv", "分类", "基础p", "E[动作]", "XP/次", "XP/小时", "状态"))
    print("-" * 105)
    for _xph, r, stats, ok, reason in rows:
        status = "✓" if ok else reason
        print("%-20s %4d %8s %6.2f%% %9.2f %9d %10.0f  %s" % (
            r["Id"], max_level_req(r), short(r["Category"]),
            stats["p"] * 100, stats["expected_actions"],
            r["BaseExperience"], stats["xph"], status))
    print()


def max_level_req(recipe):
    lv = 1
    for req in recipe.get("Requirements") or []:
        if short(req.get("Type")) == "Level":
            lv = max(lv, req.get("Data", {}).get("Level", 1))
    return lv


def print_route(segments, total, cur_level, target):
    print("最快路线（%d → %d）：" % (cur_level, target))
    print("%-10s %-20s %8s %9s %10s %12s %14s" % (
        "等级段", "矿点", "有效破岩", "XP/次", "XP/小时", "本段经验", "本段耗时"))
    print("-" * 100)
    for s in segments:
        stats = s["stats"]
        effective = (1.0 / stats["expected_actions"]) if stats["expected_actions"] else 0.0
        label = "%d-%d" % (s["start"], s["end"])
        print("%-10s %-20s %7.2f%% %9d %10.0f %12.0f %14s" % (
            label, s["recipe"]["Id"], effective * 100,
            s["recipe"]["BaseExperience"], stats["xph"], s["need"], fmt_time(s["hours"])))
    print("-" * 100)
    print("总计：%s（约 %.1f 小时）" % (fmt_time(total), total))


def main():
    ap = argparse.ArgumentParser(description="Melvor Idle 2 Mining 升级路线规划")
    ap.add_argument("--bin", default=os.path.join(HERE, "save_decoded.bin"),
                    help="解压后的存档（默认 save_decoded.bin）")
    ap.add_argument("--target", type=int, default=99, help="目标等级（默认 99）")
    ap.add_argument("--densecoal", action="store_true",
                    help="假设 DenseCoal 已解锁（Agility 80 + MapToDenseCave + 50 次 DenseCaveTrail）")
    args = ap.parse_args()

    if not os.path.exists(args.bin):
        raise SystemExit("找不到存档文件：%s\n请先用 decode_save.py / decode_save_win.ps1 生成 save_decoded.bin。" % args.bin)
    b = open(args.bin, "rb").read()
    state = parse_save_state(b)
    header, skills, _bank, _equipped, purchases, _pets, _astro = state

    cur_xp, cur_level = skills.get("Mining", (0, 1))
    sources = active_sources(state)

    print("角色：%s  Mining %d 级  XP %s" % (
        header.get("name", "?"), cur_level, format(int(cur_xp), ",")))
    if cur_level < 99:
        print("距 %d 级：%s XP" % (cur_level + 1, format(CURVE[cur_level] - int(cur_xp), ",")))
    print()

    print_sources(sources)
    print_table(sources, state, args)

    segments, total, cur_level = compute_route(cur_xp, args.target, sources, state, args)
    print_route(segments, total, cur_level, args.target)
    print()

    dense = next((r for r in RECIPES if r["Id"] == "DenseCoal"), None)
    if dense is not None and not args.densecoal:
        dstats = recipe_stats(dense, sources)
        print("注意：DenseCoal 理论 %.0f XP/h，但当前按未解锁处理；"
              "解锁条件为 Agility 80 + MapToDenseCave + 50 次 DenseCaveTrail。"
              "用 --densecoal 可查看解锁后的路线。" % dstats["xph"])
    elif dense is not None and args.densecoal:
        print("已按 --densecoal 假设 DenseCoal 解锁。")

    if ("DawnsteelPickaxeHead" not in purchases
            and "DawnsteelPickaxeHead" in SHOP
            and "RunePickaxeHead" in purchases
            and cur_level >= 70):
        extra = [("DawnsteelPickaxeHead(假设)", mining_mods(SHOP["DawnsteelPickaxeHead"]))]
        _segs2, total2, _lv2 = compute_route(cur_xp, args.target, sources + extra, state, args)
        if total2:
            print("可选：购买 DawnsteelPickaxeHead（Ore +50%%，需 Mining 70 + 150 DawnsteelBar + 500k GP）"
                  "后总耗时约 %.1f 小时，节省约 %.1f 小时（未计练 Smithing/熔炼时间）。"
                  % (total2, total - total2))
    print()


if __name__ == "__main__":
    main()
