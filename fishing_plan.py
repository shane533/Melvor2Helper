#!/usr/bin/env python3
"""Melvor Idle 2 离线钓鱼规划器。

数据来源: Melvor2.pck -> Data/Packages/MelvorBase.json
机制来源(反编译 GamesByMalcs.Melvor2.dll):
  - 每次动作固定获得 BaseExperience, 与是否上鱼无关 (AddStatsXp 无条件调用)
  - 动作间隔 = RNG.NextDouble(BaseMinInterval, BaseMaxInterval), 均匀分布
  - 技能等级上限 99, 经验曲线见 StandardExperienceTable
"""
import json, math, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, "MelvorBase.json")))
OBJ = DATA["Objects"]

# ---- 标准技能经验曲线 (StandardExperienceTable) ----
def xp_curve(max_level=99):
    base = 2 ** (1/7)
    scaling, exp_scaling = 0.25, 300
    cache, xp_sum = [0.0], 0.0
    for i in range(1, max_level):
        xp_sum += math.floor(i + exp_scaling * base ** i)
        cache.append(math.floor(scaling * xp_sum))
    return cache  # xp_to_reach[level-1] = 到达该等级所需累计经验

XP = xp_curve(99)
MAX_LEVEL = 99

def req_level(reqs):
    lv = 1
    for r in (reqs or []):
        if r.get("Type", "").endswith("Level"):
            lv = max(lv, r["Data"].get("Level", 1))
    return lv

# ---- 钓鱼点 ----
loc_lv = {}
for loc in OBJ["FishingLocation"]:
    loc_lv[loc["Id"]] = req_level(loc.get("Requirements"))

spots = []
for r in OBJ["FishingRecipe"]:
    loc_id = r["Location"].split(":")[-1]
    lv = max(req_level(r.get("Requirements")), loc_lv.get(loc_id, 1))
    mn, mx = r["BaseMinInterval"], r["BaseMaxInterval"]
    avg_s = (mn + mx) / 2000.0
    xph = r["BaseExperience"] / avg_s * 3600
    spots.append({
        "id": r["Id"], "name": r["DisplayName"], "loc": loc_id,
        "level": lv, "xp": r["BaseExperience"],
        "min_ms": mn, "max_ms": mx, "avg_s": avg_s, "xph": xph,
        "fish_chance": r.get("FishChance"),
    })
spots.sort(key=lambda s: (s["level"], s["id"]))

def best_at(level):
    avail = [s for s in spots if s["level"] <= level]
    return max(avail, key=lambda s: s["xph"]) if avail else None

def print_table():
    print(f"{'Id':20}{'名称':24}{'地点':14}{'需Lv':>4}{'XP':>6}{'均耗时(s)':>11}{'XP/小时':>10}")
    print("-" * 90)
    for s in sorted(spots, key=lambda x: -x["xph"]):
        print(f"{s['id']:20}{s['name']:24}{s['loc']:14}{s['level']:>4}{s['xp']:>6}{s['avg_s']:>11.1f}{s['xph']:>10.0f}")

def print_route():
    print("\n最优升级路线（每级选当前可用 XP/小时 最高的点）")
    print(f"{'等级区间':>10}{'推荐钓鱼点':24}{'XP/小时':>10}{'本级经验':>12}{'本级耗时':>12}")
    print("-" * 72)
    def fmt_time(h):
        s = h * 3600
        if s < 60: return f"{s:.0f}秒"
        if s < 3600: return f"{s/60:.1f}分"
        if s < 86400: return f"{s/3600:.1f}小时"
        return f"{s/86400:.2f}天"
    total = 0.0
    # 按"当前最优点的变化"聚合成区段
    segs = []  # (start_level, end_level, spot, levels_xp, hours)
    for lv in range(1, MAX_LEVEL):
        spot = best_at(lv)
        need = XP[lv] - XP[lv - 1]
        t = need / spot["xph"]
        total += t
        if segs and segs[-1][2]["id"] == spot["id"] and segs[-1][1] == lv - 1:
            segs[-1][1] = lv
            segs[-1][3] += need
            segs[-1][4] += t
        else:
            segs.append([lv, lv, spot, need, t])
    for start, end, spot, need, hours in segs:
        label = f"{start}-{end}级" + ("" if start == end else "")
        print(f"{label:>9}{spot['name']+' ('+spot['id']+')':28}{spot['xph']:>9.0f}{need:>12.0f}{fmt_time(hours):>12}")
    print("-" * 72)
    print(f"1 级到 99 级总耗时（无任何加成）: {fmt_time(total)} (约 {total:.1f} 小时)")

def export_csv(path=os.path.join(HERE, "fishing_spots.csv")):
    import csv
    with open(path, "w", newline="") as fp:
        w = csv.writer(fp)
        w.writerow(["Id", "DisplayName", "Location", "RequiredLevel",
                    "BaseXP", "MinInterval_ms", "MaxInterval_ms",
                    "AvgSeconds", "XPPerHour", "FishChance"])
        for s in sorted(spots, key=lambda x: -x["xph"]):
            w.writerow([s["id"], s["name"], s["loc"], s["level"], s["xp"],
                        s["min_ms"], s["max_ms"], f"{s['avg_s']:.2f}",
                        f"{s['xph']:.0f}", s["fish_chance"]])
    print(f"written {path}")

if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "table":
        print_table()
    elif arg == "route":
        print_route()
    elif arg == "csv":
        export_csv()
    elif arg == "check":
        lv = int(sys.argv[2])
        s = best_at(lv)
        print(f"{lv} 级最优: {s['name']} ({s['id']})  {s['xph']:.0f} XP/小时")
    else:
        print_table(); print_route()
