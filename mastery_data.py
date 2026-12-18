#!/usr/bin/env python3
"""Runecrafting Mastery Guild task planner.

Reads RunecraftingItemGained statistics and Runecrafting MasteryGuild tasks.
Finds the fastest set of rune/equipment tasks to reach the next point target.
"""
import math
import re
import struct
from collections import defaultdict

from astrology_data import _short as short


def _read_lp(b, p):
    n = 0
    sh = 0
    while True:
        x = b[p]
        p += 1
        n |= (x & 0x7F) << sh
        if not x & 0x80:
            break
        sh += 7
        if sh > 28:
            return None, p
    return b[p:p + n], p + n


def parse_stat_dict(b, stat_name):
    """Parse a saved per-item statistic dictionary.

    The save stores entries as [double value][length-prefixed key] x count.
    """
    key = ("MelvorBase:" + stat_name).encode()
    pos = b.find(key)
    while pos != -1:
        if pos > 0 and b[pos - 1] == len(key):
            break
        pos = b.find(key, pos + 1)
    if pos < 0:
        return {}
    p = pos + len(key)
    if p + 8 > len(b):
        return {}
    size, count = struct.unpack_from("<ii", b, p)
    p += 8
    if count < 0 or count > 10000:
        return {}
    out = {}
    for _ in range(count):
        if p + 8 > len(b):
            break
        val = struct.unpack_from("<d", b, p)[0]
        p += 8
        s, p2 = _read_lp(b, p)
        if s is None:
            break
        p = p2
        out[short(s.decode("utf-8", "replace"))] = val
    return out


def _pretty(s):
    s = short(s)
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", s)
    return s


def build_mastery_plan(b, raw, objs, items, bank, mat_times=None, target_points=None,
                       current_hint=21, skill_level=99):
    tasks = [t for t in objs.get("MasteryGuildTask", [])
             if t.get("Id", "").startswith("RunecraftingTask")]
    cats = {o["Id"]: o for o in objs.get("MasteryGuildCategory", [])}
    stats = parse_stat_dict(b, "RunecraftingItemGained")

    def points_for(t):
        c = cats.get(short(t.get("Category"))) or {}
        return int(c.get("BasePoints") or 1)

    total_possible = sum(points_for(t) for t in tasks)
    # Runecrafting rank entries are a contiguous block after RunecraftingInitiate
    rc_ranks = []
    active = False
    for rank in objs.get("MasteryGuildRank", []):
        rid = rank.get("Id") or ""
        if rid == "RunecraftingInitiate":
            active = True
        elif active and rid.endswith("Initiate"):
            break
        if active:
            rc_ranks.append(rank)
    targets = sorted({
        int(round(total_possible * float(r.get("PointPercentRequired") or 0)))
        for r in rc_ranks
        if float(r.get("PointPercentRequired") or 0) > 0
    })

    def iname(iid):
        it = items.get(iid) or {}
        dn = it.get("DisplayName")
        if isinstance(dn, dict):
            return dn.get("Singular") or dn.get("Plural") or iid
        if isinstance(dn, str) and dn:
            return dn
        return iid

    # Build Runecrafting recipe catalog
    recipes = []
    for r in objs.get("ArtisanRecipe", []):
        cat = short(r.get("Category"))
        sub = short(r.get("Subcategory"))
        goals = {short(x) for x in (r.get("GoalCategories") or [])}
        is_rc = (cat in ("StandardRunes", "CombinationRunes")
                 or (sub or "").startswith("Runecrafting")
                 or any((g or "").startswith("Runecrafting") for g in goals))
        if not is_rc:
            continue
        secs = (r.get("BaseInterval") or 2000) * (r.get("Steps") or 1) / 1000.0
        ings = [(short(c["Item"]), int(c.get("Quantity") or 1))
                for c in (r.get("Ingredients") or {}).get("Items") or []]
        prods = [(short(p["Item"]), max(1, int(p.get("Quantity") or 1)))
                 for p in r.get("Products") or []]
        lv = 0
        locked = False
        for q in r.get("Requirements") or []:
            typ = short(q.get("Type"))
            if typ == "Level":
                lv = max(lv, int((q.get("Data") or {}).get("Level") or 0))
            else:
                # 例如 Rune Pack 需要 MasteryGuildRank；未达 rank 的配方不参与统计
                locked = True
        if locked:
            continue
        recipes.append({
            "id": short(r.get("Id")),
            "category": cat,
            "subcategory": sub,
            "goal_cats": goals,
            "secs": secs,
            "ings": ings,
            "products": prods,
            "level": lv,
        })

    def recipe_matches(r, typ, d):
        if typ == "ArtisanCreateRecipe":
            rid = short(d.get("Recipe"))
            cat = short(d.get("Category"))
            sub = short(d.get("Subcategory"))
            if rid and r["id"] != rid:
                return False
            if cat and r["category"] != cat:
                return False
            if sub and r["subcategory"] != sub:
                return False
            return bool(rid or cat or sub)
        gc = short(d.get("GoalCategory"))
        return gc in r["goal_cats"] or gc == r["subcategory"] or gc == r["category"]

    def recipe_time_for_crafts(rec, crafts):
        secs = crafts * rec["secs"]
        if mat_times:
            for ing, q in rec["ings"]:
                need = q * crafts
                have = float(bank.get(ing, 0))
                miss = max(0.0, need - have)
                t = mat_times.get(ing)
                if t and math.isfinite(t):
                    secs += miss * float(t)
        return secs

    def recipes_progress(recs, use_output=False):
        total = 0.0
        for rec in recs:
            if use_output:
                for item, qty in rec["products"]:
                    if item in stats:
                        total += float(stats[item])
            else:
                vals = []
                for item, qty in rec["products"]:
                    if item in stats:
                        vals.append(float(stats[item]) / max(1, qty))
                if vals:
                    total += max(vals)
        return total

    # Group tasks that share the same progress source
    groups = {}
    for t in tasks:
        goal = t.get("ConditionGoal") or t.get("Goal")
        if not goal:
            continue
        typ = short(goal.get("Type"))
        d = goal.get("Data") or {}
        entry = {
            "id": t["Id"],
            "points": points_for(t),
            "category": short(t.get("Category")),
        }
        if typ == "ItemStatistic":
            if short(d.get("Statistic")) != "RunecraftingItemGained":
                continue
            item = short(d.get("Item"))
            if not item:
                continue
            key = ("item", item)
            g = groups.setdefault(key, {
                "kind": "item", "item": item, "label": iname(item),
                "match": None, "tasks": [],
            })
            entry["threshold"] = int(d.get("Value") or 0)
            g["tasks"].append(entry)
        elif typ in ("ArtisanCreateRecipe", "ArtisanCreateRecipeGoalCategory"):
            target = (short(d.get("Recipe")) or short(d.get("Category"))
                      or short(d.get("Subcategory")) or short(d.get("GoalCategory")))
            if not target:
                continue
            use_output = bool(d.get("UseOutputQuantity"))
            key = ("artisan", typ, target, use_output)
            g = groups.setdefault(key, {
                "kind": "artisan", "label": _pretty(target),
                "match": (typ, d), "use_output": use_output, "tasks": [],
            })
            entry["threshold"] = int(d.get("MaxProgress") or 0)
            g["tasks"].append(entry)

    # Prepare each group's current progress and available recipes
    prepared = []
    completed_points = 0
    for g in groups.values():
        if g["kind"] == "item":
            item = g["item"]
            all_recs = [r for r in recipes if any(p[0] == item for p in r["products"])]
            avail_recs = [r for r in all_recs if r["level"] <= skill_level]
            g["current"] = float(stats.get(item, 0.0))
            g["bank"] = int(bank.get(item, 0))
            g["all_recs"] = all_recs
            g["avail_recs"] = avail_recs

            def qty_for(rec, item=item):
                return max(1, sum(q for it, q in rec["products"] if it == item))

            g["qty_for"] = qty_for
        else:
            typ, d = g["match"]
            all_recs = [r for r in recipes if recipe_matches(r, typ, d)]
            avail_recs = [r for r in all_recs if r["level"] <= skill_level]
            g["current"] = recipes_progress(all_recs, g.get("use_output", False))
            prods = {p[0] for r in all_recs for p in r["products"]}
            g["bank"] = int(sum(bank.get(p, 0) for p in prods))
            g["all_recs"] = all_recs
            g["avail_recs"] = avail_recs
            g["qty_for"] = lambda rec: 1

        cur = g["current"]
        for t in g["tasks"]:
            if cur >= t["threshold"]:
                completed_points += t["points"]

        prepared.append(g)

    current_points = max(completed_points, int(current_hint or 0))
    if target_points is None:
        nxt = [t for t in targets if t > current_points]
        target_points = min(nxt) if nxt else (max(targets) if targets else current_points)

    def time_for_group_to(g, target):
        recs = g["avail_recs"]
        if not recs:
            return None
        cur = g["current"]
        remaining = max(0.0, target - cur)
        if remaining <= 0:
            return 0.0
        if g["kind"] == "item":
            item = g["item"]

            def unit_time(rec):
                qty = g["qty_for"](rec)
                return recipe_time_for_crafts(rec, 1) / max(1, qty)
            best = min(recs, key=unit_time)
            qty = g["qty_for"](best)
            crafts = math.ceil(remaining / max(1, qty))
            return recipe_time_for_crafts(best, crafts)
        else:
            if g.get("use_output"):
                def out_qty(rec):
                    return max(1, sum(q for _, q in rec["products"]))

                def unit_time(rec):
                    return recipe_time_for_crafts(rec, 1) / out_qty(rec)
                best = min(recs, key=unit_time)
                qty = out_qty(best)
                crafts = math.ceil(remaining / max(1, qty))
                return recipe_time_for_crafts(best, crafts)
            best = min(recs, key=lambda r: recipe_time_for_crafts(r, 1))
            crafts = math.ceil(remaining)
            return recipe_time_for_crafts(best, crafts)

    options = []
    for g in prepared:
        arr = sorted(g["tasks"], key=lambda x: x["threshold"])
        cur = g["current"]
        cum_pts = 0
        opts = []
        for t in arr:
            if cur >= t["threshold"]:
                continue
            cum_pts += t["points"]
            secs = time_for_group_to(g, t["threshold"])
            if secs is None:
                continue
            opts.append({
                "item": g.get("item"),
                "item_name": g["label"],
                "kind": g["kind"],
                "threshold": t["threshold"],
                "points": cum_pts,
                "seconds": secs,
                "tasks": [x["id"] for x in arr if cur < x["threshold"] <= t["threshold"]],
                "current": cur,
                "bank": g["bank"],
            })
        if opts:
            options.append(opts)

    need = max(0, target_points - current_points)
    dp = [None] * (need + 1)
    dp[0] = (0.0, [])
    if need == 0:
        return {
            "current_points": current_points, "target_points": target_points,
            "need": 0, "gain": 0, "seconds": 0.0, "steps": [],
        }
    for opts in options:
        ndp = list(dp)
        for got in range(need + 1):
            if dp[got] is None:
                continue
            for o in opts:
                ng = min(need, got + o["points"])
                cand_t = dp[got][0] + o["seconds"]
                if ndp[ng] is None or cand_t < ndp[ng][0]:
                    ndp[ng] = (cand_t, dp[got][1] + [o])
        dp = ndp
    if dp[need] is None:
        return {
            "current_points": current_points, "target_points": target_points,
            "need": need, "gain": 0, "seconds": 0.0, "steps": [],
            "error": "Runecrafting 任务不足以达到目标点数",
        }
    best_t, steps = dp[need]
    steps = sorted(steps, key=lambda x: x["seconds"])
    return {
        "current_points": current_points,
        "target_points": target_points,
        "need": need,
        "gain": sum(s["points"] for s in steps),
        "seconds": best_t,
        "steps": steps,
    }
