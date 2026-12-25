#!/usr/bin/env python3
"""Crafting integrated planning helper.

按“材料获取时间 + 制作时间”计算综合 XP/h，不再默认清空库存优先。

口径（2026-12-15 确认）：
  * 材料按当前存档技能等级可获取的最高档；等级不够的来源不可用。
  * 使用基础动作时间（BaseInterval / Steps / 基础概率 / 基础产出），
    不计当前装备、药水、占星、Mastery Guild 加成。
  * Farming / Ranching 按单个生产位的 ProductInterval 估算；实际多块地/多只动物会更快。
  * 配方制作仍使用 Steps × BaseInterval。
"""
import collections
import json
import math
import os

import crafting_plan as cp

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "MelvorBase.json")


def _short(x):
    return x.split(":", 1)[-1] if isinstance(x, str) else x


def _level_req(obj):
    """返回 (skill, level) 或 (None, None)。"""
    for q in obj.get("Requirements") or []:
        if _short(q.get("Type")) == "Level":
            d = q.get("Data") or {}
            return (_short((d.get("Component") or {}).get("Entity")),
                    int(d.get("Level", 1)))
    return None, None


def load_world():
    raw = json.load(open(DATA, encoding="utf-8"))
    objs = raw["Objects"]
    return objs


def expected_attempts(p):
    p = max(1e-9, min(1.0, float(p)))
    if p >= 0.9999:
        return 1.0
    K = int(math.ceil(0.9999 / p))
    return sum((1.0 - p) ** j for j in range(K))


def hunt_time(animal):
    # 与 beastcrafting_plan.py 相同的期望狩猎时间公式
    EA = 2.35
    steps = (animal["BaseMinTrackingSteps"] + animal["BaseMaxTrackingSteps"]) / 2
    tr = (animal["BaseMinTrackInterval"] + animal["BaseMaxTrackInterval"]) / 2000
    tp = (animal["BaseMinTrapInterval"] + animal["BaseMaxTrapInterval"]) / 2000
    return 1.75 * 4 + (steps + (EA - 1) * animal["BaseMinTrackingSteps"]) * tr + EA * tp


def build_material_times(objs, skill_xp, craft_level=None, with_astral=False, skip_extra_reqs=False):
    """返回 item -> (秒/个, 描述) 和一份未解析来源计数。"""
    levels = {k: cp.level_for(v) for k, v in skill_xp.items()}
    if craft_level is not None:
        levels["Crafting"] = craft_level
    sources = collections.defaultdict(list)

    def add(item, skill, level, kind, data):
        if not item:
            return
        sources[item].append({"skill": skill, "level": level, "kind": kind, "data": data})

    # Artisan recipes (Smithing / Crafting / Fletching / Runecrafting / ...)
    for r in objs.get("ArtisanRecipe", []):
        cat = _short(r.get("Category"))
        if not with_astral and cat == "AstralJewellery":
            # Astral Jewellery 需要 Astrology Hyden Major2，数据里没有 Level 门槛；
            # 未解锁时排除，已解锁时允许作为配方/来源。
            continue
        if skip_extra_reqs and any(_short(q.get("Type")) != "Level"
                                   for q in r.get("Requirements") or []):
            continue
        sk, lv = _level_req(r)
        if sk is None:
            continue
        ings = [(_short(c["Item"]), c["Quantity"]) for c in (r.get("Ingredients") or {}).get("Items") or []]
        out = 1
        for p in r.get("Products") or []:
            out = max(1, int(p.get("Quantity") or 1))
            break
        seconds = (r.get("Steps") or 1) * (r.get("BaseInterval") or 2000) / 1000.0
        for p in r.get("Products") or []:
            add(_short(p["Item"]), sk, lv, "recipe",
                {"seconds": seconds, "ings": ings, "out": out, "source": r["Id"]})

    for r in objs.get("MiningRecipe", []):
        sk, lv = _level_req(r)
        if sk is None:
            sk, lv = "Mining", r.get("Level", 1)
        p = r.get("Product")
        if not p:
            continue
        pch = r.get("BaseProductChance") or 1.0
        qty = max(1, int(p.get("Quantity") or 1))
        attempts = expected_attempts(pch)
        t = attempts * (r.get("BaseInterval") or 1500) / 1000.0 / qty
        add(_short(p["Item"]), sk, lv, "gather", {"time": t, "source": r["Id"]})

    for r in objs.get("WoodcuttingRecipe", []):
        sk, lv = _level_req(r)
        if sk is None:
            sk, lv = "Woodcutting", r.get("Level", 1)
        p = r.get("Product")
        if not p:
            continue
        qty = max(1, int(p.get("Quantity") or 1))
        t = (r.get("BaseInterval") or 1000) / 1000.0 / qty
        add(_short(p["Item"]), sk, lv, "gather", {"time": t, "source": r["Id"]})

    for r in objs.get("FarmingRecipe", []):
        sk, lv = _level_req(r)
        if sk is None:
            sk, lv = "Farming", 1
        p = r.get("Product")
        if not p:
            continue
        qty = max(1, int(p.get("Quantity") or 1))
        t = (r.get("BaseInterval") or 0) / 1000.0 / qty
        add(_short(p["Item"]), sk, lv, "gather", {"time": t, "source": r["Id"]})

    for r in objs.get("RanchingAnimal", []):
        sk, lv = _level_req(r)
        if sk is None:
            sk, lv = "Ranching", 1
        for p in r.get("Products") or []:
            qty = max(1, int(p.get("Quantity") or 1))
            t = (r.get("ProductInterval") or 0) / 1000.0 / qty
            add(_short(p["Item"]), sk, lv, "gather", {"time": t, "source": r["Id"]})

    for r in objs.get("HuntingAnimal", []):
        loc = _short(r.get("Location")) or ""
        if loc.startswith("Quest") or any(
                _short(q.get("Type")) == "QuestStepActive"
                for q in r.get("DisplayRequirements") or []):
            continue
        sk, lv = _level_req(r)
        if sk is None:
            sk, lv = "Hunting", 1
        ht = hunt_time(r)
        for p in r.get("Products") or []:
            qty = float(p.get("Quantity") or 0) * float(p.get("Chance") or 1)
            if qty <= 0:
                continue
            add(_short(p["Item"]), sk, lv, "gather", {"time": ht / qty, "source": r["Id"]})

    for r in objs.get("HerbloreRecipe", []):
        sk, lv = _level_req(r)
        if sk is None:
            sk, lv = "Herblore", 1
        ings = [(_short(c["Item"]), c["Quantity"]) for c in (r.get("Ingredients") or {}).get("Items") or []]
        seconds = sum(r.get(k) or 0 for k in (
            "BasePreparingInterval", "BaseHeatingInterval", "BaseStirringInterval", "BaseBottlingInterval")) / 1000.0
        for p in r.get("Products") or []:
            qty = max(1, int(p.get("Quantity") or 1))
            add(_short(p["Item"]), sk, lv, "recipe",
                {"seconds": seconds, "ings": ings, "out": qty, "source": r["Id"]})

    for r in objs.get("CookingRecipe", []):
        sk, lv = _level_req(r)
        if sk is None:
            sk, lv = "Cooking", 1
        ings = [(_short(c["Item"]), c["Quantity"]) for c in (r.get("Ingredients") or {}).get("Items") or []]
        seconds = (r.get("BaseInterval") or 0) / 1000.0
        for p in r.get("Products") or []:
            qty = max(1, int(p.get("Quantity") or 1))
            add(_short(p["Item"]), sk, lv, "recipe",
                {"seconds": seconds, "ings": ings, "out": qty, "source": r["Id"]})

    memo = {}
    INF = float("inf")

    def resolve(item, depth=0):
        if item in memo:
            return memo[item]
        if depth > 10:
            return INF
        best = INF
        best_desc = "—"
        for src in sources.get(item, []):
            sk, lv = src["skill"], src["level"] or 1
            if sk and levels.get(sk, 1) < lv:
                continue
            if src["kind"] == "gather":
                t = src["data"]["time"]
            else:
                d = src["data"]
                t = d["seconds"]
                ok = True
                for ing, q in d["ings"]:
                    mt = resolve(ing, depth + 1)
                    if not math.isfinite(mt):
                        ok = False
                        break
                    t += mt * q
                if not ok:
                    continue
                t /= max(1, d["out"])
            if t < best:
                best = t
                best_desc = "%s Lv %s（%s）" % (sk or "?", lv, src["kind"])
        memo[item] = best
        if best < INF:
            memo_desc[item] = best_desc
        return best

    memo_desc = {}
    for item in list(sources):
        resolve(item)
    return memo, memo_desc, levels, sources


def integrated_rates(recs, material_times, start_level, target, with_astral=False):
    """每个 Crafting 等级下，综合 XP/h 最高的配方速率。"""
    INF = float("inf")
    out = {}
    best_names = {}
    for lv in range(start_level, target + 1):
        best = (0.0, None)
        for name, r in recs.items():
            if r["level"] > lv:
                continue
            t = r["seconds"]
            ok = True
            for ing, q in r["ing"]:
                mt = material_times.get(ing, INF)
                if not math.isfinite(mt):
                    ok = False
                    break
                t += mt * q
            if not ok or t <= 0:
                continue
            rate = r["xp"] / t
            if rate > best[0]:
                best = (rate, name)
        out[lv] = best[0]
        best_names[lv] = best[1]
    return out, best_names


def make_integrated_plan(recs, bank, cur_xp, target, material_times, start_level=None, with_astral=False):
    """不考虑库存的“综合最优”路线：按材料获取+制作总时间选 XP/h 最高的配方。"""
    start_level = start_level or cp.level_for(cur_xp)
    xp = cur_xp
    level = start_level
    stages = []
    INF = float("inf")

    while xp < cp.CURVE[target - 1] - 1e-9:
        candidates = []
        for name, r in recs.items():
            if r["level"] > level:
                continue
            t = r["seconds"]
            ok = True
            for ing, q in r["ing"]:
                mt = material_times.get(ing, INF)
                if not math.isfinite(mt):
                    ok = False
                    break
                t += mt * q
            if not ok or t <= 0:
                continue
            candidates.append((r["xp"] / t, name, t))
        if not candidates:
            break
        candidates.sort(reverse=True)
        rate, name, per_time = candidates[0]
        r = recs[name]
        if level < target:
            need = cp.CURVE[level] - xp
            n = max(1, int(math.ceil(need / max(1e-9, r["xp"]))))
        else:
            need = cp.CURVE[target - 1] - xp
            n = max(1, int(math.ceil(need / max(1e-9, r["xp"]))))
        gain = n * r["xp"]
        t = n * per_time
        start = level
        xp += gain
        level = min(target, cp.level_for(xp))
        stages.append({
            "name": name, "from": start, "to": level,
            "times": n, "xp": gain, "seconds": t,
            "rate": rate, "per_time": per_time,
            "base_rate": r["xp"] / r["seconds"],
            "material_time": max(0.0, per_time - r["seconds"]),
        })
    return {
        "start_xp": cur_xp, "start_level": start_level, "target": target,
        "stages": stages, "gain": sum(s["xp"] for s in stages),
        "seconds": sum(s["seconds"] for s in stages),
        "reached": cp.level_for(cur_xp + sum(s["xp"] for s in stages)),
    }


def inventory_boost_opportunities(recs, bank, material_times, integrated_by_level, cur_level, with_astral=False):
    """找出“直接用现有库存做”时，单次综合 XP/h 高于综合最优的配方。"""
    out = []
    for name, r in recs.items():
        if r["level"] > 99:
            continue
        batch = 10 ** 12
        has_stock = False
        for ing, q in r["ing"]:
            have = int(bank.get(ing, 0))
            if have > 0:
                has_stock = True
            batch = min(batch, have // q)
        if not has_stock or batch <= 0:
            continue
        stock_rate = r["xp"] / r["seconds"]
        base_lv = max(cur_level, r["level"])
        baseline = integrated_by_level.get(base_lv, 0) or 0
        if stock_rate <= baseline:
            continue
        integrated_time_per_craft = r["xp"] / baseline if baseline > 0 else 0
        out.append({
            "name": name, "level": r["level"], "batch": batch,
            "stock_rate": stock_rate, "integrated_rate": baseline,
            "xp": batch * r["xp"], "seconds": batch * r["seconds"],
            "saving": batch * max(0.0, integrated_time_per_craft - r["seconds"]),
        })
    out.sort(key=lambda x: -x["saving"])
    return out
