#!/usr/bin/env python3
"""Melvor Idle 2 · Fletching（弓匠）最快升级规划

口径与 Crafting / Runecrafting 一致：
  * 先按“材料获取 + 制作”计算综合最优路线，再评估现有库存能否加速。
  * 配方列表来自 EntityConfig.Fletching.Recipes，而不是 Crafting 的配方列表。
  * 材料按当前存档技能等级可获取的最高档递归计算，使用基础动作时间；
    不计装备、药水、占星、精通等加成。
  * 当前库存路线直接选用库存能支撑的配方，连续同配方阶段会合并显示。

用法：
  python -I fletching_plan.py --bin save_decoded.bin
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import crafting_integrated as ci  # noqa: E402
import crafting_plan as cp  # noqa: E402
import decode_save  # noqa: E402

DATA = os.path.join(HERE, "MelvorBase.json")
TARGET = 99


def short(x):
    return x.split(":", 1)[-1] if ":" in x else x


def load_recipes(path=DATA):
    raw = json.load(open(path, encoding="utf-8"))
    objs = raw["Objects"]
    cfg = raw["EntityConfig"]["MelvorBase:Fletching"]
    by_id = {short(r["Id"]): r for r in objs.get("ArtisanRecipe", [])}
    recs = {}
    for ref in cfg.get("Recipes", []):
        rid = short(ref.get("Id"))
        r = by_id.get(rid)
        if not r:
            continue
        level = 1
        for q in r.get("Requirements") or []:
            if str(q.get("Type", "")).endswith(":Level"):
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


def merge_stages(stages):
    """合并相邻且同配方的阶段，减少逐级重复行。"""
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


def build_page_data(b, skills, bank, with_astral=False, target=TARGET):
    recs = load_recipes()
    skill_xp = {
        k: float(v[0] if isinstance(v, (list, tuple)) else v)
        for k, v in skills.items()
    }
    xp = skill_xp.get("Fletching", 0.0)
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
        "stages": merge_stages(plan["stages"]),
        "boost": boost[:20],
    }


def main():
    ap = argparse.ArgumentParser(description="Melvor Idle 2 Fletching 最快升级规划")
    ap.add_argument("--bin", default=os.path.join(HERE, "save_decoded.bin"))
    args = ap.parse_args()
    b = open(args.bin, "rb").read()
    data = build_page_data(
        b, decode_save.parse_skills(b), decode_save.parse_bank(b),
        with_astral=b.find(b"MelvorBase:HydenMajor2") >= 0)
    print("Fletching Lv%d / %s XP → Lv%d，综合路线 %.1f 小时"
          % (data["start_level"], format(int(data["start_xp"]), ","),
             data["reached"], data["sec"] / 3600.0))
    for st in data["stages"]:
        print("  %s–%s %-26s x%s  %s/h  %.1fh" % (
            st["from"], st["to"], st["name"], format(st["times"], ","),
            format(int(st["rate"] * 3600), ","), st["seconds"] / 3600.0))


if __name__ == "__main__":
    main()
