#!/usr/bin/env python3
"""Melvor Idle 2 · Astrology 星座点满时间规划

依赖：
  - MelvorBase.json     静态数据
  - save_decoded.bin    解压后的存档（decode_save.py / decode_save_win.ps1 产物）

用法：
  python -I astrology_plan.py --bin save_decoded.bin
  python -I astrology_plan.py --bin save_decoded.bin --interval 2.91

机制（反编译 Entities/Astrology 确认）：
  * 每个 constellation 固定 16 个 minor node + 4 个 major node。
  * 「研究」每 `BaseInterval`（默认 3000ms）结算一次：
      - 加一次 `AstrologyActionStats.Knowledge`（BaseKnowledge 1 × (1 + ΣPercentKnowledge)）
      - 加一次经验 `AstrologyConstellation.BaseExperience`
  * minor node 的解锁阈值 `MinorNodeUnlockKnowledge`（全部星座相同）：
      12, 66, 178, 290, 582, 1194, 2374, 3554, 5744, 9076, 14426, 19776, 27842,
      38640, 52268, 65896
    达到阈值后「可点」，点一下免费解锁；每解锁 1 个 minor node，该星座研究速度 +2%
    （PerMinorNodeBonuses → PercentKnowledge 0.02，AddMinorNodeUnlockBonus 按已解锁数量叠加）。
  * major node：每解锁 4 个 minor node 自动可点（MinorNodeUnlockCount / 4），也要手动点，
    不额外消耗 knowledge。所以「点满 = 16 minor + 4 major = knowledge 65,896」。
  * 解锁节点是免费的（UnlockMinorNode 只检查 available 和 requirements），
    所以当前「可点未点」的节点应当立刻点掉——它会提高后续速度。
"""
import argparse
import json
import math
import os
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
CONS = RAW["Objects"]["AstrologyConstellation"]
TH = CONS[0]["MinorNodeUnlockKnowledge"]
MAXK = TH[-1]
PCT_PER_NODE = 0.02
MINOR_PER_MAJOR = CONS[0].get("MinorNodesPerMajorNode", 4)


def fmt_time(hours):
    if hours < 1:
        return "%.0f 分" % (hours * 60)
    if hours < 48:
        return "%.1f 小时" % hours
    return "%.2f 天" % (hours / 24.0)


def xp_curve(n=130):
    base = 2 ** (1 / 7)
    out, s = [0], 0.0
    for i in range(1, n):
        s += math.floor(i + 300 * base ** i)
        out.append(math.floor(0.25 * s))
    return out


CURVE = xp_curve()


def level_for(xp):
    for lv in range(min(len(CURVE), 99), 0, -1):
        if xp >= CURVE[lv - 1]:
            return lv
    return 1


# ---------------- 存档解析 ----------------
def _rstr(b, p):
    n = 0
    shift = 0
    while True:
        x = b[p]
        p += 1
        n |= (x & 0x7F) << shift
        if not x & 0x80:
            break
        shift += 7
    return b[p:p + n].decode("utf-8", "replace"), p + n


def parse_constellations(b):
    start = None
    for c in CONS:
        name = "MelvorBase:" + c["Id"]
        pat = b"\x0c\x00\x00\x00" + bytes([len(name)]) + name.encode()
        i = b.find(pat)
        if i >= 0:
            start = i + 4
            break
    if start is None:
        raise SystemExit("没找到 Astrology 星座段")
    p = start
    out = {}
    for _ in range(len(CONS)):
        name, p = _rstr(b, p)
        cid = name.split(":")[-1]
        _region = struct.unpack_from("<i", b, p)[0]
        p += 4
        know = struct.unpack_from("<d", b, p)[0]
        p += 8
        nmin = struct.unpack_from("<i", b, p)[0]
        p += 4
        for _i in range(nmin):
            _s, p = _rstr(b, p)
        nmaj = struct.unpack_from("<i", b, p)[0]
        p += 4
        for _i in range(nmaj):
            _s, p = _rstr(b, p)
        out[cid] = {"know": know, "minors": nmin, "majors": nmaj}
    return out


# ---------------- 计算 ----------------
def available(know):
    return sum(1 for t in TH if int(know) >= t)


def hours_to_max(know, unlocked, interval_s):
    """从当前 knowledge 到 16 个 minor 全解锁所需小时（期间按已解锁数 +2%/个 提速）。"""
    u = max(unlocked, available(know))
    u = min(u, len(TH))
    total_s = 0.0
    prev = max(know, 0.0)
    for j in range(u, len(TH)):
        if TH[j] <= prev:
            continue
        rate = 1.0 + PCT_PER_NODE * j          # knowledge / 动作
        total_s += (TH[j] - prev) / rate * interval_s
        prev = TH[j]
    return total_s / 3600.0


def const_level_req(c):
    lv = 1
    for r in c.get("Requirements") or []:
        if r["Type"].endswith("Level"):
            lv = max(lv, (r.get("Data") or {}).get("Level", 1))
    return lv


def const_secondary(c):
    out = []
    for r in c.get("SecondaryRequirements") or []:
        ent = ((r.get("Data") or {}).get("Component") or {}).get("Entity", "")
        out.append("%s %s" % (ent.split(":")[-1], (r.get("Data") or {}).get("Level")))
    return out


def main():
    ap = argparse.ArgumentParser(description="Melvor Idle 2 Astrology 星座点满时间")
    ap.add_argument("--bin", default=os.path.join(HERE, "save_decoded.bin"))
    ap.add_argument("--interval", type=float, default=3.0,
                    help="每次研究秒数（默认 3.0；有 -3%% 速度药水时可用 2.91）")
    args = ap.parse_args()

    if not os.path.exists(args.bin):
        raise SystemExit("找不到存档：%s" % args.bin)
    if decode_save is None:
        raise SystemExit("无法 import decode_save：%s" % _DECODE_ERR)
    b = open(args.bin, "rb").read()
    header = decode_save.parse_header(b)
    skills = decode_save.parse_skills(b)
    astro_xp, astro_lv = skills.get("Astrology", (0.0, 1))
    state = parse_constellations(b)
    interval = args.interval

    rows = []
    for c in CONS:
        cid = c["Id"]
        st = state.get(cid, {"know": 0.0, "minors": 0, "majors": 0})
        know = st["know"]
        u = st["minors"]
        av = available(know)
        h = hours_to_max(know, u, interval)
        xph = c["BaseExperience"] / interval * 3600
        rows.append({
            "c": c, "know": know, "minors": u, "avail": av,
            "hours": h, "xph": xph, "locked": const_level_req(c) > astro_lv,
            "req": const_level_req(c),
        })

    print("角色：%s   Astrology %d 级   XP %s" % (
        header.get("name", "?"), astro_lv, format(int(astro_xp), ",")))
    if header.get("active"):
        print("当前动作：%s / %s" % (header["active"][0], header["active"][2]))
    print("每次研究 %.2fs，基础 1 knowledge/次，每个已解锁 minor node +2%%" % interval)
    print()

    print("%-9s %4s %11s %6s %6s %10s %10s %9s  %s" % (
        "星座", "需Lv", "knowledge", "已点", "可点", "剩余", "预计耗时", "XP/小时", "状态"))
    print("-" * 108)
    for r in rows:
        remain = max(0.0, MAXK - r["know"])
        st = "等级锁 (Astro %d)" % r["req"] if r["locked"] else ("✓ 快满了" if remain < 10000 else "")
        if r["avail"] > r["minors"]:
            st = (st + " " if st else "") + "还有%d个可点" % (r["avail"] - r["minors"])
        print("%-9s %4d %11.1f %6d %6d %10.0f %10s %9.0f  %s" % (
            r["c"]["Id"], r["req"], r["know"], r["minors"], r["avail"], remain,
            fmt_time(r["hours"]), r["xph"], st))
    print("-" * 108)

    unlocked_rows = [r for r in rows if not r["locked"]]
    print("现在能研究的 %d 个星座全部点满：%s（%.1f 小时）" % (
        len(unlocked_rows), fmt_time(sum(r["hours"] for r in unlocked_rows)),
        sum(r["hours"] for r in unlocked_rows)))
    print("全部 12 个星座点满：%s（%.1f 小时）" % (
        fmt_time(sum(r["hours"] for r in rows)), sum(r["hours"] for r in rows)))
    print()

    # 顺序规划：按需求等级依次点满；等级不够时先刷当前最高 XP/h 的星座
    print("按顺序点满（等级不够就先刷当前可研究的最高 XP/h）：")
    print("%-10s %-24s %10s %14s %8s" % ("阶段", "目标", "耗时", "结束后 Astrology", "累计"))
    xp, lv, total = astro_xp, astro_lv, 0.0
    done = set()
    for r in sorted(rows, key=lambda x: x["req"]):
        c = r["c"]
        cid = c["Id"]
        # 等级不足：刷当前可研究的最高 XP/h（知识已满也无所谓，照样给经验）
        while lv < r["req"]:
            cands = [x for x in rows if x["req"] <= lv]
            best = max(cands, key=lambda x: x["xph"])
            need_xp = CURVE[r["req"] - 1] - xp
            hrs = need_xp / best["xph"]
            xp += need_xp
            total += hrs
            lv = level_for(xp)
            print("%-10s %-24s %10s %14s %8s" % (
                "刷等级", "研究 %s 直到 Lv%d" % (best["c"]["Id"], r["req"]),
                fmt_time(hrs), "Lv%d" % lv, fmt_time(total)))
        # 点满该星座（从当前进度开始）
        st = state.get(cid, {"know": 0.0, "minors": 0})
        hrs = hours_to_max(st["know"], st["minors"], interval)
        xp += hrs * r["xph"]
        total += hrs
        lv = level_for(xp)
        done.add(cid)
        print("%-10s %-24s %10s %14s %8s" % (
            "点满", "%s (Lv%d)" % (cid, r["req"]), fmt_time(hrs),
            "Lv%d" % lv, fmt_time(total)))
    print("-" * 80)
    print("全部点满合计：%s（%.1f 小时）" % (fmt_time(total), total))
    print()


if __name__ == "__main__":
    main()
