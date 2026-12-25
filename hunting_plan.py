#!/usr/bin/env python3
"""Melvor Idle 2 · Hunting 最快升级规划（含 trapless hunting）

口径：
  * 每次捕获期望时间 = 调查 + 追踪 + 捕获 + 失败后的重新追踪。
  * 常规陷阱按该 TrapType 的基础陷阱计算（默认 +2% 成功率/连续失败）。
  * trapless hunting 满足 TraplessRequirements 后启用：无陷阱消耗，
    并获得动物 TraplessBonuses（通常 FlatTrappingSuccessChance +15%）。
  * 未计装备、诱饵、药水、占星、Mastery Guild 等加成。

用法：
  python -I hunting_plan.py --bin save_decoded.bin
"""
import argparse
import json
import math
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import agility_plan as agi  # noqa: E402
import crafting_plan as cp  # noqa: E402
import decode_save  # noqa: E402

DATA = os.path.join(HERE, "MelvorBase.json")
TARGET = 99
SURVEY_INTERVAL = 4.0
SURVEY_EXPECTED = 1.75  # 50% 找到踪迹，第三次必出


def short(x):
    return x.split(":", 1)[-1] if isinstance(x, str) else x


def _load_world():
    raw = json.load(open(DATA, encoding="utf-8"))
    objs = raw["Objects"]
    return objs


OBJS = _load_world()


def is_quest_animal(animal):
    """任务专属动物（Quests / QuestSaltInTheWind 地点，或 QuestStepActive 显示条件）不参与常规升级规划。"""
    loc = short(animal.get("Location")) or ""
    if loc.startswith("Quest"):
        return True
    for q in animal.get("DisplayRequirements") or []:
        if short(q.get("Type")) == "QuestStepActive":
            return True
    return False


ANIMALS = [a for a in OBJS.get("HuntingAnimal", []) if not is_quest_animal(a)]


def _stat_sum(bonuses, name):
    s = 0.0
    for b in bonuses or []:
        st = b.get("Stat") or {}
        if st.get("Name") == name:
            s += float(b.get("Value") or 0.0)
    return s


def load_basic_traps(objs=None):
    """每个 TrapType 选基础陷阱（优先名字带 Basic，否则最低售价）。"""
    objs = objs or OBJS
    by_type = defaultdict(list)
    for it in objs.get("Item", []):
        cap = (it.get("Capabilities") or {}).get("MelvorBase:HuntingTrap")
        if not isinstance(cap, dict):
            continue
        ttype = short(cap.get("TrapType"))
        if not ttype:
            continue
        dn = it.get("DisplayName")
        if isinstance(dn, dict):
            name = dn.get("Singular") or dn.get("Plural") or it["Id"]
        else:
            name = dn or it["Id"]
        sell = ((it.get("SellsFor") or {}).get("Quantity") or 0)
        by_type[ttype].append({
            "id": short(it["Id"]),
            "name": name,
            "sell": float(sell),
            "flat": _stat_sum(cap.get("TrapBonuses"), "FlatTrappingSuccessChance"),
            "preservation": _stat_sum(cap.get("TrapBonuses"), "PreservationChance"),
            "fail_inc": _stat_sum(cap.get("FailBonuses"), "FlatTrappingSuccessChance"),
        })
    out = {}
    for ttype, arr in by_type.items():
        arr.sort(key=lambda x: x["sell"])
        out[ttype] = next((x for x in arr if x["name"].startswith("Basic")), arr[0])
    return out


BASIC_TRAPS = load_basic_traps()


def expected_attempts(base_chance, fail_inc=0.0, cap=1.0):
    p = max(0.0, min(float(cap), float(base_chance)))
    if p <= 0 and fail_inc <= 0:
        return float("inf")
    e = 0.0
    survive = 1.0
    for _ in range(10000):
        e += survive
        survive *= (1.0 - p)
        if survive < 1e-12:
            break
        p = min(float(cap), p + max(0.0, float(fail_inc)))
    return e


def animal_req_level(animal):
    lv = 1
    for q in animal.get("Requirements") or []:
        if short(q.get("Type")) == "Level":
            d = q.get("Data") or {}
            ent = short(((d.get("Component") or {}).get("Entity")))
            if ent in ("Hunting", None):
                lv = max(lv, int(d.get("Level") or 1))
    return lv


def skill_level(skills, name):
    v = skills.get(name)
    if v is None:
        return 1
    if isinstance(v, (list, tuple)):
        return int(v[1])
    return int(v)


def trapless_reqs(animal):
    return animal.get("TraplessRequirements") or []


def trapless_req_texts(animal):
    out = []
    for q in trapless_reqs(animal):
        typ = short(q.get("Type"))
        d = q.get("Data") or {}
        if typ == "Level":
            ent = short(((d.get("Component") or {}).get("Entity")))
            out.append("%s Lv %s" % (ent, d.get("Level")))
        elif typ == "AgilityNumTechniquesLevel":
            out.append("Agility %s 项技巧 Lv %s+" % (
                d.get("NumTechniques"), d.get("Level")))
        else:
            out.append(typ)
    return out


def trapless_available(animal, hunting_level, skills, tech_levels):
    if not animal.get("EnableTrapless"):
        return False
    for q in trapless_reqs(animal):
        typ = short(q.get("Type"))
        d = q.get("Data") or {}
        if typ == "Level":
            ent = short(((d.get("Component") or {}).get("Entity")))
            need = int(d.get("Level") or 1)
            if ent == "Hunting":
                if hunting_level < need:
                    return False
            else:
                if skill_level(skills, ent) < need:
                    return False
        elif typ == "AgilityNumTechniquesLevel":
            need_n = int(d.get("NumTechniques") or 0)
            need_lv = int(d.get("Level") or 1)
            have = sum(1 for lv in tech_levels.values() if lv >= need_lv)
            if have < need_n:
                return False
        else:
            return False
    return True


def trapless_flat_bonus(animal):
    return _stat_sum(animal.get("TraplessBonuses"), "FlatTrappingSuccessChance")


def trap_flat_bonus(trap_type):
    t = BASIC_TRAPS.get(trap_type) or {}
    return float(t.get("flat") or 0.0), float(t.get("fail_inc") or 0.0), float(t.get("preservation") or 0.0), t.get("name") or "Basic Trap"


def hunt_time(animal, attempts, trap_interval_scale=1.0):
    survey = SURVEY_EXPECTED * SURVEY_INTERVAL
    min_steps = float(animal.get("BaseMinTrackingSteps") or 0)
    max_steps = float(animal.get("BaseMaxTrackingSteps") or 0)
    steps = (min_steps + max_steps) / 2.0
    track_interval = (float(animal.get("BaseMinTrackInterval") or 0)
                      + float(animal.get("BaseMaxTrackInterval") or 0)) / 2000.0
    trap_interval = (float(animal.get("BaseMinTrapInterval") or 0)
                     + float(animal.get("BaseMaxTrapInterval") or 0)) / 2000.0
    # 捕获失败后动物逃跑，回到该动物的最小追踪步数
    track_time = (steps + max(0.0, attempts - 1.0) * min_steps) * track_interval
    trap_time = attempts * trap_interval * trap_interval_scale
    return survey + track_time + trap_time


def animal_methods(animal, skills, tech_levels):
    """返回该动物的常规陷阱方法与 trapless 方法（不检查当前等级，只算数值与解锁条件）。"""
    tp = short(animal.get("TrapType"))
    base = float(animal.get("BaseTrapSuccessChance") or 0.4)
    xp = float(animal.get("BaseExperience") or 0.0)
    flat, fail_inc, pres, trap_name = trap_flat_bonus(tp)
    trap_att = expected_attempts(base + flat, fail_inc)
    trap_sec = hunt_time(animal, trap_att)
    trap_rate = xp / trap_sec * 3600.0 if trap_sec > 0 else 0.0
    trap_traps = trap_att * max(0.0, 1.0 - pres)

    trapless_rate = None
    trapless_sec = None
    trapless_att = None
    if animal.get("EnableTrapless"):
        tflat = trapless_flat_bonus(animal)
        trapless_att = expected_attempts(base + tflat, 0.0)
        trapless_sec = hunt_time(animal, trapless_att)
        trapless_rate = xp / trapless_sec * 3600.0 if trapless_sec > 0 else 0.0
    return {
        "trap": {
            "mode": "trap",
            "rate": trap_rate,
            "seconds": trap_sec,
            "attempts": trap_att,
            "traps_per_catch": trap_traps,
            "trap_name": trap_name,
            "trap_type": tp,
        },
        "trapless": {
            "mode": "trapless",
            "rate": trapless_rate,
            "seconds": trapless_sec,
            "attempts": trapless_att,
            "traps_per_catch": 0.0,
        },
    }


def merge_stages(stages):
    out = []
    for st in stages:
        if out and out[-1]["key"] == st["key"]:
            last = out[-1]
            last["to"] = st["to"]
            last["xp"] += st["xp"]
            last["seconds"] += st["seconds"]
            last["rate"] = last["xp"] / last["seconds"] if last["seconds"] else 0.0
        else:
            out.append(dict(st))
    return out


def build_page_data(b, skills, bank=None, target=TARGET):
    xp = float(skills.get("Hunting", (0.0, 1))[0] if isinstance(skills.get("Hunting"), (list, tuple)) else 0.0)
    level = cp.level_for(xp)
    try:
        tech_xp = agi.parse_techniques(b)
    except Exception:
        tech_xp = {}
    tech_levels = {k: agi.tech_level_for(v) for k, v in tech_xp.items()}

    all_rows = []
    methods = []
    for a in ANIMALS:
        req_lv = animal_req_level(a)
        ms = animal_methods(a, skills, tech_levels)
        tr_supported = bool(a.get("EnableTrapless"))
        tr_texts = trapless_req_texts(a) if tr_supported else []
        tr_avail_now = trapless_available(a, level, skills, tech_levels) if tr_supported else False
        name = a.get("DisplayName") or a.get("Id")
        base = {
            "animal": short(a.get("Id")),
            "name": name,
            "level": req_lv,
            "xp": float(a.get("BaseExperience") or 0.0),
            "location": short(a.get("Location")),
            "trap_type": short(a.get("TrapType")),
            "trapless_supported": tr_supported,
            "trapless_reqs": tr_texts,
            "trapless_available": tr_avail_now,
        }
        all_rows.append({
            **base,
            "trap_rate": ms["trap"]["rate"],
            "trap_seconds": ms["trap"]["seconds"],
            "trap_attempts": ms["trap"]["attempts"],
            "traps_per_catch": ms["trap"]["traps_per_catch"],
            "trap_name": ms["trap"]["trap_name"],
            "trapless_rate": ms["trapless"]["rate"],
            "trapless_seconds": ms["trapless"]["seconds"],
            "trapless_attempts": ms["trapless"]["attempts"],
            "unlocked": req_lv <= level,
        })
        methods.append({
            **base,
            **ms["trap"],
            "key": short(a.get("Id")) + ":trap",
            "mode_label": "陷阱",
        })
        if tr_supported:
            methods.append({
                **base,
                **ms["trapless"],
                "key": short(a.get("Id")) + ":trapless",
                "mode_label": "trapless",
            })

    # 当前等级可用最优
    curr_methods = [m for m in methods
                    if m["level"] <= level and
                    (m["mode"] == "trap" or trapless_available(
                        next((a for a in ANIMALS if short(a.get("Id")) == m["animal"]), {}),
                        level, skills, tech_levels))]
    current_methods = []
    for m in curr_methods:
        if m["rate"] is not None:
            current_methods.append(m)
    current_methods.sort(key=lambda x: x["rate"], reverse=True)
    best = current_methods[0] if current_methods else None
    trap_best = next((m for m in sorted(
        [m for m in methods if m["mode"] == "trap" and m["level"] <= level],
        key=lambda x: x["rate"], reverse=True)), None)
    trapless_best = next((m for m in sorted(
        [m for m in methods if m["mode"] == "trapless" and m["level"] <= level
         and m["rate"] is not None and trapless_available(
             next((a for a in ANIMALS if short(a.get("Id")) == m["animal"]), {}),
             level, skills, tech_levels)],
        key=lambda x: x["rate"], reverse=True)), None)

    # 逐级选择当前最优方式，生成升级路线
    stages = []
    if level < target:
        sim_lv = level
        sim_xp = xp
        while sim_lv < target:
            avail = []
            for m in methods:
                if m["level"] > sim_lv:
                    continue
                if m["mode"] == "trapless":
                    a = next((x for x in ANIMALS if short(x.get("Id")) == m["animal"]), None)
                    if not a or not trapless_available(a, sim_lv, skills, tech_levels):
                        continue
                if m["rate"] is None or m["rate"] <= 0:
                    continue
                avail.append(m)
            if not avail:
                break
            picked = max(avail, key=lambda x: x["rate"])
            next_xp = cp.CURVE[sim_lv]
            need = max(0.0, next_xp - sim_xp)
            if need <= 0:
                sim_lv += 1
                continue
            stages.append({
                "key": picked["key"],
                "from": sim_lv,
                "to": sim_lv + 1,
                "animal": picked["animal"],
                "name": picked["name"],
                "mode": picked["mode"],
                "mode_label": picked["mode_label"],
                "rate": picked["rate"],
                "seconds": need / picked["rate"] * 3600.0,
                "xp": need,
                "attempts": picked["attempts"],
                "traps_per_catch": picked["traps_per_catch"],
            })
            sim_xp = next_xp
            sim_lv += 1
        # 目标等级不是 99 时补足最后一段
        if target < 99 and sim_lv < target:
            target_xp = cp.CURVE[target - 1]
            need = max(0.0, target_xp - sim_xp)
            if need > 0 and avail:
                picked = max(avail, key=lambda x: x["rate"])
                stages.append({
                    "key": picked["key"], "from": sim_lv, "to": target,
                    "animal": picked["animal"], "name": picked["name"],
                    "mode": picked["mode"], "mode_label": picked["mode_label"],
                    "rate": picked["rate"], "seconds": need / picked["rate"] * 3600.0,
                    "xp": need, "attempts": picked["attempts"],
                    "traps_per_catch": picked["traps_per_catch"],
                })

    stages = merge_stages(stages)
    target_xp = cp.CURVE[target - 1] if target - 1 < len(cp.CURVE) else cp.CURVE[-1]
    gain = sum(s["xp"] for s in stages)
    secs = sum(s["seconds"] for s in stages)
    reached = level
    if level < target and gain > 0:
        reached = cp.level_for(xp + gain)
    return {
        "error": None,
        "start_xp": float(xp),
        "start_level": int(level),
        "target": int(target),
        "gain": float(gain),
        "sec": float(secs),
        "reached": int(reached),
        "best": ({
            "animal": best["animal"], "name": best["name"],
            "mode": best["mode"], "mode_label": best["mode_label"],
            "rate": best["rate"], "traps_per_catch": best["traps_per_catch"],
            "xp": best["xp"],
        } if best else None),
        "trap_best_rate": trap_best["rate"] if trap_best else None,
        "trapless_best": ({
            "animal": trapless_best["animal"], "name": trapless_best["name"],
            "rate": trapless_best["rate"],
        } if trapless_best else None),
        "stages": stages,
        "animals": sorted(all_rows, key=lambda x: (x["level"], x["name"])),
    }


def main():
    ap = argparse.ArgumentParser(description="Melvor Idle 2 Hunting 最快升级规划（含 trapless）")
    ap.add_argument("--bin", default=os.path.join(HERE, "save_decoded.bin"))
    args = ap.parse_args()
    b = open(args.bin, "rb").read()
    data = build_page_data(b, decode_save.parse_skills(b), decode_save.parse_bank(b))
    print("Hunting Lv%d / %s XP → Lv%d，路线 %.1f 小时"
          % (data["start_level"], format(int(data["start_xp"]), ","),
             data["reached"], data["sec"] / 3600.0))
    if data.get("best"):
        print("当前最优：%s（%s） %.0f XP/h" % (
            data["best"]["name"], data["best"]["mode_label"], data["best"]["rate"]))
    for st in data["stages"]:
        print("  %s–%s %-24s %-8s %.0f/h %.1fh" % (
            st["from"], st["to"], st["name"], st["mode_label"],
            st["rate"], st["seconds"] / 3600.0))


if __name__ == "__main__":
    main()
