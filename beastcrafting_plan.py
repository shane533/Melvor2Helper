#!/usr/bin/env python3
"""Melvor Idle 2 · Beastcrafting 最快升级规划（综合最优优先）

口径与 Crafting / Fletching / Runecrafting 一致：
  * 先按“材料获取 + 制作”计算综合最优路线，再评估现有库存能否加速。
  * 配方来自 EntityConfig.MelvorBase:Beastcrafting.Recipes。
  * 制作时间按 Steps × BaseInterval；材料时间由 crafting_integrated 递归解析
    （Hunting / Ranching / Smithing / Crafting / Artisan 配方等）。
  * 未计装备、药水、占星、Mastery Guild 加成。

用法：
  python -I beastcrafting_plan.py --bin save_decoded.bin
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
    return x.split(":", 1)[-1] if isinstance(x, str) else x


def load_recipes(path=DATA):
    raw = json.load(open(path, encoding="utf-8"))
    objs = raw["Objects"]
    cfg = raw["EntityConfig"]["MelvorBase:Beastcrafting"]
    by_id = {short(r["Id"]): r for r in objs.get("ArtisanRecipe", [])}
    recs = {}
    for ref in cfg.get("Recipes", []):
        rid = short(ref.get("Id"))
        r = by_id.get(rid)
        if not r:
            continue
        level = 1
        for q in r.get("Requirements") or []:
            if short(q.get("Type")) == "Level":
                level = max(level, int((q.get("Data") or {}).get("Level") or 1))
        steps = r.get("Steps") or 1
        interval = r.get("BaseInterval") or 3000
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
    xp = skill_xp.get("Beastcrafting", 0.0)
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
    ap = argparse.ArgumentParser(description="Melvor Idle 2 Beastcrafting 最快升级规划")
    ap.add_argument("--bin", default=os.path.join(HERE, "save_decoded.bin"))
    ap.add_argument("--target", type=int, default=TARGET)
    args = ap.parse_args()
    b = open(args.bin, "rb").read()
    data = build_page_data(
        b, decode_save.parse_skills(b), decode_save.parse_bank(b),
        with_astral=b.find(b"MelvorBase:HydenMajor2") >= 0,
        target=args.target)
    print("Beastcrafting Lv%d / %s XP → Lv%d，综合路线 %.1f 小时"
          % (data["start_level"], format(int(data["start_xp"]), ","),
             data["reached"], data["sec"] / 3600.0))
    for st in data["stages"]:
        print("  %s–%s %-30s x%s  %s/h  %.1fh" % (
            st["from"], st["to"], st["name"], format(st["times"], ","),
            format(int(st["rate"] * 3600), ","), st["seconds"] / 3600.0))


if __name__ == "__main__":
    main()
