#!/usr/bin/env python3
"""Melvor Idle 2 · Agility 升级路线规划器

依赖：
  - MelvorBase.json          静态数据
  - save_decoded.bin         解压后的存档（decode_save.py / decode_save_win.ps1 产物）

用法：
  python3 -I agility_plan.py --bin save_decoded.bin
  python3 -I agility_plan.py --bin save_decoded.bin --target 99 --all
  python3 -I agility_plan.py --bin save_decoded.bin --top 15

机制（反编译 Entities/Agility 确认）：
  * 一个 course 有若干 path，每个 path 是 N 个 obstacle 的序列。
  * 计时器每 BaseInterval 毫秒结算一个 obstacle（ActiveAgilityCoursePath.AttemptObstacle）。
  * 经验只在 **走完整条 path** 时结算一次（OnPathCompletion → AddStatsXp(Stats.Experience)），
    数值 = path.BaseExperience；中途失败不给经验。
  * 失败判定：`RepeatFailedObstacleChance` 命中 → 重试当前 obstacle；
    否则 CurrentObstacleIndex = 0 且重新 Start()，**整条 path 从头再来**。
  * 单个 obstacle 成功率（ActiveAgilityObstacle.GetSuccessChance）：
      - 已建 shortcut            → 1.0
      - IsTrap                   → TrapSuccessChance = clamp(0.8 + flat, 0, 0.95)
      - Technique == null        → 0.6
      - 否则 d = ObstacleDifficulty - TechniqueLevel + 1
            d <= 0 → 1.0
            d >  0 → clamp(0.95 ** (d / 2), 0, 1)
  * 技术等级经验表 AgilityTechniqueExperienceTable：
      XP(L) = floor( (1/6) · ((L² - L) + 600·(2^(L/3.25) - 2^(4/13))) / (2^(4/13) - 1) )
    每走完一条 path，path 里出现的每种 technique 都得分；
    占比最高的 technique（PrimaryTechnique）拿满 BaseTechniqueExperience，其余 ×0.25。
  * 期望一圈耗时（含失败重来）：
      E = Σ_i t_i / Π_{j>=i} s_j
    考虑 Climbing 的 DifficultyMetBonus（+20% 重试当前障碍）时为：
      E_i = [t_i + s_i·E_{i+1}] / [1 - (1-s_i)·r_i]，E_n = 0

  * DifficultyMetBonuses（障碍难度 <= 对应技术等级时生效）已计入：
      - Climbing：RepeatFailedObstacleChance +20%
      - Jumping：FlatObstacleRewardQuantity +1（按当前 path 的 Mark 概率折算）
      - Evading：当前 Evading 障碍 interval -8%
      - Balancing：Trap 障碍成功率 +15%（上限 0.95）
      - Rappelling：当前 Rappelling 障碍 +10% 跳过概率（跳过不计耗时/失败）
  * 仍未建模：shortcut（要材料）、Agility Marks 商店 / 占星 / 宠物的全局经验与 interval 加成。

Agility Mark 产出：
  * `RandomObstacleProducts` 在完成整条 path 时结算，Quantity 是触发时数量，
    Chance 是每次完成 path 的触发概率；失败重来不给。
  * 每圈期望 Marks = Σ(Quantity × Chance) + Jumping DifficultyMetBonus 的额外数量期望；
    期望 Marks/小时 = 每圈期望 × 完成圈数/小时。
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
OBSTACLES = {o["Id"]: o for o in OBJ["AgilityObstacle"]}
PATHS = {o["Id"]: o for o in OBJ["AgilityCoursePath"]}
COURSES = OBJ["AgilityCourse"]
TECHNIQUES = {o["Id"]: o for o in OBJ["AgilityTechnique"]}

TECH_CAP = max(t["LevelCap"] for t in TECHNIQUES.values())
TRAP_BASE = 0.8
TRAP_CAP = 0.95

# 训练场地（基础游戏可去的地点）；其它地点需要任务 / 占星 / 特殊道具
BASE_LOCATIONS = {"ClimbTraining", "JumpTraining", "EvadeTraining",
                  "BalanceTraining", "RappellTraining"}
GATED_LOCATIONS = {
    "Arenas": "需要 ArenaEntryTicket（起始券）",
    "UniqueTrails": "需要对应 ItemStatistic（特殊道具）+ 等级",
    "NightSprints": "需要占星 KoMajor4 节点",
    "AbyssalVault": "需要 MQ12 第 3 步进行中",
    "TheSunkenTower": "需要 MQ17 第 3 步进行中",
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


# ---------------- 技术等级 ----------------
TECH_DIV = 2 ** (4 / 13) - 1


def tech_xp_for_level(lv):
    if lv < 1:
        return 0.0
    return math.floor((1 / 6) * ((lv * lv - lv) + 600 * (2 ** (lv / 3.25) - 2 ** (4 / 13))) / TECH_DIV)


TECH_CURVE = [tech_xp_for_level(lv) for lv in range(1, TECH_CAP + 3)]
CAP_XP = TECH_CURVE[TECH_CAP - 1]          # 达到 CAP 所需累计经验


def tech_level_for(xp):
    lv = 1
    while lv < TECH_CAP and TECH_CURVE[lv] <= xp:   # TECH_CURVE[lv] == XP(L=lv+1)
        lv += 1
    return lv


def tech_next_xp(lv):
    if lv >= TECH_CAP:
        return None
    return TECH_CURVE[lv]          # 升到 lv+1 所需累计经验


# ---------------- 存档解析 ----------------
def parse_techniques(b):
    """从存档中解析 5 个 technique 的累计经验。"""
    pos = b.find(b"Techniques")
    if pos < 0:
        return {}
    p = pos + len(b"Techniques") + 4          # 跳过 4 字节段长度
    count = struct.unpack_from("<i", b, p)[0]
    p += 4
    out = {}
    for _ in range(count):
        n = 0
        sh = 0
        while True:
            x = b[p]
            p += 1
            n |= (x & 0x7F) << sh
            if not x & 0x80:
                break
            sh += 7
        name = b[p:p + n].decode("utf-8", "replace")
        p += n
        size = struct.unpack_from("<i", b, p)[0]
        p += 4
        if size != 8:
            break
        xp = struct.unpack_from("<d", b, p)[0]
        p += 8
        out[short(name)] = xp
    return out


# ---------------- 数据模型 ----------------
def path_obstacles(path):
    out = []
    for ref in path["Obstacles"]:
        ob = OBSTACLES[short(ref)]
        out.append({
            "id": ob["Id"],
            "interval": ob["BaseInterval"] / 1000.0,
            "difficulty": ob["Difficulty"],
            "damage": ob["Damage"],
            "tech": short(ob["Technique"]) if ob["Technique"] else None,
            "trap": ob["IsTrap"],
            "tech_bonus": TECHNIQUES[short(ob["Technique"])]["DifficultyMetBonuses"]
            if ob["Technique"] else [],
        })
    return out


for _c in COURSES:
    _c["_req_level"] = 1
    for _r in _c.get("Requirements") or []:
        if short(_r.get("Type")) == "Level":
            _c["_req_level"] = max(_c["_req_level"], (_r.get("Data") or {}).get("Level", 1))
    _c["_loc"] = short(_c["Location"])
    for _p in _c["Paths"]:
        _path = PATHS[short(_p)]
        _path["_obs"] = path_obstacles(_path)
        # PrimaryTechnique = 障碍里出现次数最多的 technique
        _cnt = {}
        for _o in _path["_obs"]:
            if _o["tech"]:
                _cnt[_o["tech"]] = _cnt.get(_o["tech"], 0) + 1
        _path["_primary"] = max(_cnt, key=_cnt.get) if _cnt else None


def tech_bonus_value(tech, stat):
    """读取技术的 DifficultyMetBonuses 数值；没有则返回 0。"""
    if not tech or tech not in TECHNIQUES:
        return 0.0
    for b in TECHNIQUES[tech].get("DifficultyMetBonuses") or []:
        if b.get("Stat", {}).get("Name") == stat:
            return float(b.get("Value", 0.0))
    return 0.0


def success_chance(ob, tech_levels):
    if ob["trap"]:
        s = TRAP_BASE
        # Balancing: Trap success +15% if Obstacle Difficulty <= Balancing Technique Level
        if tech_levels.get("Balancing", 1) >= ob["difficulty"]:
            s += tech_bonus_value("Balancing", "FlatTrapSuccessChance")
        return max(0.0, min(TRAP_CAP, s))
    if not ob["tech"]:
        return 0.6
    lv = tech_levels.get(ob["tech"], 1)
    d = ob["difficulty"] - lv + 1
    if d <= 0:
        return 1.0
    return max(0.0, min(1.0, 0.95 ** (d / 2.0)))


def repeat_chance(ob, tech_levels):
    """Climbing 在 technique 等级 >= 障碍难度时 +20% 重试当前障碍。"""
    if ob["tech"] != "Climbing":
        return 0.0
    if tech_levels.get("Climbing", 1) >= ob["difficulty"]:
        return tech_bonus_value("Climbing", "RepeatFailedObstacleChance")
    return 0.0


def skip_chance(ob, tech_levels):
    """Rappelling 在难度达标时 +10% 跳过当前障碍。"""
    if ob["tech"] != "Rappelling":
        return 0.0
    if tech_levels.get("Rappelling", 1) >= ob["difficulty"]:
        return max(0.0, tech_bonus_value("Rappelling", "SkipObstacleChance"))
    return 0.0


def obstacle_interval(ob, tech_levels):
    """Evading 在难度达标时减少当前障碍 interval。"""
    t = ob["interval"]
    if ob["tech"] == "Evading" and tech_levels.get("Evading", 1) >= ob["difficulty"]:
        t *= 1.0 + tech_bonus_value("Evading", "PercentInterval")
    return max(0.0, t)


def path_stats(path, tech_levels):
    obs = path["_obs"]
    n = len(obs)
    ss = [success_chance(o, tech_levels) for o in obs]
    rs = [repeat_chance(o, tech_levels) for o in obs]
    qs = [skip_chance(o, tech_levels) for o in obs]
    ts = [obstacle_interval(o, tech_levels) for o in obs]
    # 有 SkipObstacleChance 时：跳过障碍不耗时、不计失败，直接前进
    # E_i = (1-q)t + (1-q)(1-s)[(1-r)E0 + rEi] + [q+(1-q)s]E_{i+1}
    ss_eff = [qs[i] + (1.0 - qs[i]) * ss[i] for i in range(n)]
    a = b = 0.0
    for i in range(n - 1, -1, -1):
        q = qs[i]
        s = ss[i]
        denom = 1.0 - (1.0 - q) * (1.0 - s) * rs[i]
        a = ((1.0 - q) * ts[i] + ss_eff[i] * a) / denom
        b = ((1.0 - q) * (1.0 - s) * (1.0 - rs[i]) + ss_eff[i] * b) / denom
    e = a / (1.0 - b) if b < 1.0 else float("inf")
    if not math.isfinite(e):
        e = 1e12
    xp = path["BaseExperience"]
    laps_per_h = 3600.0 / e if e > 0 else 0.0
    txp = path["BaseTechniqueExperience"]

    # Jumping: 每个达标 Jumping 障碍让 Agility Mark 基础数量 +1（按当前 path 的 Mark 概率折算）
    jump_count = sum(
        1 for o in obs
        if o["tech"] == "Jumping" and tech_levels.get("Jumping", 1) >= o["difficulty"]
    )
    mark_chance = sum(
        float(p.get("Chance", 0.0))
        for p in path.get("RandomObstacleProducts") or []
        if short(p.get("Item")) == "AgilityMark"
    )
    jump_bonus = jump_count * mark_chance * tech_bonus_value("Jumping", "FlatObstacleRewardQuantity")

    return {
        "E": e,
        "total_interval": sum(ts),
        "success": ss,
        "overall": math.prod(ss_eff),
        "xph": xp * laps_per_h,
        "txp_per_lap": txp,
        "txph": txp * laps_per_h,
        "laps_per_h": laps_per_h,
        "damage": max(o["damage"] for o in obs),
        "laps_to_complete_p": math.prod(ss_eff),
        "jump_mark_bonus": jump_bonus,
        "balancing_trap_bonus": [
            tech_levels.get("Balancing", 1) >= o["difficulty"]
            for o in obs if o["trap"]
        ],
        "evading_interval_bonus": [
            o["tech"] == "Evading" and tech_levels.get("Evading", 1) >= o["difficulty"]
            for o in obs
        ],
        "rappelling_skip_bonus": [
            o["tech"] == "Rappelling" and tech_levels.get("Rappelling", 1) >= o["difficulty"]
            for o in obs
        ],
    }


def path_mark_products(path):
    """完成整条 path 时 Agility Mark 的期望产出。"""
    out = 0.0
    for prod in path.get("RandomObstacleProducts") or []:
        if short(prod.get("Item")) != "AgilityMark":
            continue
        out += float(prod.get("Quantity", 0)) * float(prod.get("Chance", 0))
    return out


def mark_stats(path, tech_levels):
    """在 path_stats 基础上补上每圈期望与每小时期望 Agility Marks。"""
    st = path_stats(path, tech_levels)
    st["marks_per_lap"] = path_mark_products(path) + st.get("jump_mark_bonus", 0.0)
    st["marks_per_h"] = st["marks_per_lap"] * st["laps_per_h"]
    return st


# ---------------- 可用性 ----------------
def course_lock_reason(course, agi_level, allow_all):
    if course["_req_level"] > agi_level:
        return "需 Lv%d" % course["_req_level"]
    loc = course["_loc"]
    if loc in GATED_LOCATIONS and not allow_all:
        return GATED_LOCATIONS[loc]
    if loc not in BASE_LOCATIONS and loc not in GATED_LOCATIONS:
        return "地点未开放"
    if not allow_all:
        for r in course.get("Requirements") or []:
            t = short(r.get("Type"))
            if t != "Level":
                return "额外要求 %s" % t
    return ""


def best_path(agi_level, tech_levels, allow_all):
    best = None
    for c in COURSES:
        if course_lock_reason(c, agi_level, allow_all):
            continue
        for pid in c["Paths"]:
            path = PATHS[short(pid)]
            st = path_stats(path, tech_levels)
            if st["xph"] <= 0:
                continue
            if best is None or st["xph"] > best[2]["xph"]:
                best = (c, path, st)
    return best


# ---------------- 模拟 ----------------
def plan_route(agi_xp, tech_xp, target, allow_all, max_years=5.0):
    agi_level = level_for(agi_xp)
    tech_levels = {k: tech_level_for(v) for k, v in tech_xp.items()}
    hours = 0.0
    segments = []
    guard = 0
    while agi_level < target and hours < max_years * 8760 and guard < 20000:
        guard += 1
        pick = best_path(agi_level, tech_levels, allow_all)
        if pick is None:
            break
        course, path, st = pick
        # 到下一次事件（升级 / 技术升级）的时间
        dt = (CURVE[agi_level] - agi_xp) / st["xph"] if st["xph"] > 0 else 1e9
        for t in tech_xp:
            lv = tech_levels.get(t, 1)
            nxt = tech_next_xp(lv)
            if nxt is None:
                continue
            rate = st["txph"] if t == path["_primary"] else st["txph"] * 0.25
            if t not in [o["tech"] for o in path["_obs"]]:
                continue
            if rate > 0 and tech_xp[t] < nxt:
                dt = min(dt, (nxt - tech_xp[t]) / rate)
        if dt <= 0 or dt > 1e8:
            break
        dt = min(dt, 24.0)                      # 每小时刷新一次，避免事件过密
        gained = st["xph"] * dt
        agi_xp += gained
        for t in tech_xp:
            if t in [o["tech"] for o in path["_obs"]]:
                rate = st["txph"] if t == path["_primary"] else st["txph"] * 0.25
                tech_xp[t] = min(tech_xp[t] + rate * dt, CAP_XP)
        hours += dt
        tech_levels = {k: tech_level_for(v) for k, v in tech_xp.items()}
        new_level = level_for(agi_xp)
        if segments and segments[-1]["path"]["Id"] == path["Id"]:
            seg = segments[-1]
            seg["end"] = max(seg["end"], new_level)
            seg["hours"] += dt
            seg["xp"] += gained
        else:
            segments.append({
                "start": agi_level, "end": max(agi_level, new_level),
                "course": course, "path": path, "stats": st,
                "hours": dt, "xp": gained,
            })
        agi_level = new_level
    # 合并相邻同 path 段
    merged = []
    for seg in segments:
        if merged and merged[-1]["path"]["Id"] == seg["path"]["Id"]:
            merged[-1]["end"] = seg["end"]
            merged[-1]["hours"] += seg["hours"]
            merged[-1]["xp"] += seg["xp"]
        else:
            merged.append(seg)
    return merged, hours, agi_level, tech_levels


# ---------------- 输出 ----------------
def print_state(header, agi_xp, tech_xp):
    lv = level_for(agi_xp)
    print("角色：%s   Agility %d 级   XP %s" % (
        header.get("name", "?"), lv, format(int(agi_xp), ",")))
    if lv < 99:
        print("距 %d 级：%s XP" % (lv + 1, format(int(CURVE[lv] - agi_xp), ",")))
    if header.get("active"):
        print("当前动作：%s / %s" % (header["active"][0], header["active"][2]))
    print()
    print("技术等级（上限 %d）：" % TECH_CAP)
    for t in TECHNIQUES:
        xp = tech_xp.get(t, 0.0)
        tl = tech_level_for(xp)
        nxt = tech_next_xp(tl)
        pct = "" if nxt is None else "（下一级 %s / %s）" % (
            format(int(xp), ","), format(int(nxt), ","))
        print("  %-11s Lv%-3d XP %10s %s" % (t, tl, format(int(xp), ","), pct))
    print()


def print_table(agi_level, tech_levels, allow_all, top):
    rows, locked = [], []
    for c in COURSES:
        reason = course_lock_reason(c, agi_level, allow_all)
        for pid in c["Paths"]:
            path = PATHS[short(pid)]
            st = path_stats(path, tech_levels)
            (locked if reason else rows).append((st["xph"], c, path, st, reason))
    rows.sort(key=lambda x: -x[0])
    locked.sort(key=lambda x: -x[0])
    print("%-22s %-34s %3s %7s %6s %7s %10s %9s  %s" % (
        "Course", "Path", "Lv", "一圈耗时", "成功率", "XP/圈", "XP/小时", "技术XP/h", "状态"))
    print("-" * 130)
    for xph, c, path, st, _r in rows[:top]:
        print("%-22s %-34s %3d %6.1fs %5.1f%% %7d %10.0f %9.0f  ✓" % (
            c["Id"], path["Id"], c["_req_level"], st["E"], st["overall"] * 100,
            path["BaseExperience"], st["xph"], st["txph"]))
    print("-" * 130)
    print("尚未开放但理论更高的：")
    for xph, c, path, st, reason in locked[:5]:
        print("%-22s %-34s %3d %6.1fs %5.1f%% %7d %10.0f %9.0f  %s" % (
            c["Id"], path["Id"], c["_req_level"], st["E"], st["overall"] * 100,
            path["BaseExperience"], st["xph"], st["txph"], reason))
    print()


def print_route(segments, hours, target):
    print("最快路线（→ %d 级）：" % target)
    print("%-10s %-22s %-34s %10s %12s %12s" % (
        "等级段", "Course", "Path", "XP/小时", "本段经验", "本段耗时"))
    print("-" * 108)
    for s in segments:
        label = "%d-%d" % (s["start"], min(s["end"], target))
        rate = s["xp"] / s["hours"] if s["hours"] else 0.0
        print("%-10s %-22s %-34s %10.0f %12.0f %12s" % (
            label, s["course"]["Id"], s["path"]["Id"], rate, s["xp"], fmt_time(s["hours"])))
    print("-" * 108)
    print("总计：%s（约 %.1f 小时 / %.1f 天）" % (
        fmt_time(hours), hours, hours / 24.0))


def main():
    ap = argparse.ArgumentParser(description="Melvor Idle 2 Agility 升级路线规划")
    ap.add_argument("--bin", default=os.path.join(HERE, "save_decoded.bin"),
                    help="解压后的存档（默认 save_decoded.bin）")
    ap.add_argument("--target", type=int, default=99, help="目标等级（默认 99）")
    ap.add_argument("--top", type=int, default=10, help="表格显示条数（默认 10）")
    ap.add_argument("--all", action="store_true",
                    help="假设任务/占星/券类地点全部开放（含 Sinew Chasm、Arena、Night Sprints 等）")
    args = ap.parse_args()

    if not os.path.exists(args.bin):
        raise SystemExit("找不到存档：%s\n先运行 decode_save_win.ps1 生成 save_decoded.bin。" % args.bin)
    b = open(args.bin, "rb").read()

    if decode_save is None:
        raise SystemExit("无法 import decode_save：%s" % _DECODE_ERR)
    header = decode_save.parse_header(b)
    agi_xp, agi_level = decode_save.parse_skills(b).get("Agility", (0.0, 1))
    tech_xp = parse_techniques(b)
    tech_levels = {k: tech_level_for(v) for k, v in tech_xp.items()}

    print_state(header, agi_xp, tech_xp)
    print_table(agi_level, tech_levels, args.all, args.top)

    pick = best_path(agi_level, tech_levels, args.all)
    if pick:
        c, path, st = pick
        print("当前最优：%s / %s  约 %.0f XP/小时（成功率 %.1f%%，一圈 %.1fs，%d XP/圈）"
              % (c["Id"], path["Id"], st["xph"], st["overall"] * 100, st["E"],
                 path["BaseExperience"]))
        print()

    segments, hours, end_level, end_tech = plan_route(agi_xp, tech_xp, args.target, args.all)
    print_route(segments, hours, args.target)
    print()
    print("结束时技术等级：" + ", ".join(
        "%s Lv%d" % (t, end_tech.get(t, 1)) for t in TECHNIQUES))
    print()

    if not args.all:
        sunken = next((c for c in COURSES if c["Id"] == "SinewChasm"), None)
        if sunken:
            st = path_stats(PATHS[short(sunken["Paths"][0])], tech_levels)
            print("未计入：Sunken Tower（MQ17 第 3 步）的 Sinew Chasm，"
                  "当前技术等级下约 %.0f XP/小时；用 --all 查看含任务地点的路线。" % st["xph"])
    print()


if __name__ == "__main__":
    main()
