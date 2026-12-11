#!/usr/bin/env python3
"""Melvor Idle 2 · Beastcrafting 当前存档 → 目标等级 路线规划

机制（反编译 DLL 确认）：
  * 制作耗时 = BaseInterval × Steps（RecipeHealth 初始值 = Steps）
  * 每次完成制作给 BaseExperience，材料只扣一次
  * SkipStepChance 缩短期望步数；PreservationChance 减少材料；DoublingChance 只影响产出
  * 狩猎：调查(4s,成功0.5,连续失败2次必成) -> 追踪 -> 放陷阱(成功0.4,每次失败+0.02)
  * 经验曲线 StandardExperienceTable，上限 99

用法：
  python3 -I beastcrafting_plan.py --bin save_decoded.bin --target 60
"""
import argparse, json, math, os, sys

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
except Exception as exc:
    decode_save = None
    _DECODE_ERR = exc

RAW = json.load(open(DATA, encoding="utf-8"))
OBJ = RAW["Objects"]
ITEMS = {o["Id"]: o for o in OBJ["Item"]}
PETS = {o["Id"]: o for o in OBJ.get("Pet", [])}
ASTRO = {o["Id"]: o for o in OBJ.get("AstrologyNode", [])}
SHOP = {o["Id"]: o for o in OBJ.get("ShopPurchase", [])}
ALL_RECIPES = {o["Id"]: o for o in OBJ["ArtisanRecipe"]}
ANIMALS = {o["Id"]: o for o in OBJ["HuntingAnimal"]}


def short(x):
    return x.split(":", 1)[-1] if isinstance(x, str) else x


def has_lp(blob, s):
    s = s.encode() if isinstance(s, str) else s
    return len(s) < 128 and bytes([len(s)]) + s in blob


# ---------------- Beastcrafting 配方 ----------------
EC = RAW["EntityConfig"]["MelvorBase:Beastcrafting"]
RECIPES = {}
for ref in EC["Recipes"]:
    rid = short(ref["Id"])
    if rid in ALL_RECIPES:
        RECIPES[rid] = ALL_RECIPES[rid]


def req_level(r):
    lv = 1
    for q in r.get("Requirements") or []:
        if short(q.get("Type")) == "Level":
            lv = max(lv, q.get("Data", {}).get("Level", 1))
    return lv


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


# ---------------- 狩猎 ----------------
def trap_attempts(base=0.4, inc=0.02, cap=1.0):
    p, E, s = base, 0.0, 1.0
    while s > 1e-12:
        E += s
        s *= 1 - p
        p = min(cap, p + inc)
    return E


EA = trap_attempts()


def hunt_info(aid):
    a = ANIMALS[aid]
    steps = (a["BaseMinTrackingSteps"] + a["BaseMaxTrackingSteps"]) / 2
    tr = (a["BaseMinTrackInterval"] + a["BaseMaxTrackInterval"]) / 2000
    tp = (a["BaseMinTrapInterval"] + a["BaseMaxTrapInterval"]) / 2000
    t = 1.75 * 4 + (steps + (EA - 1) * a["BaseMinTrackingSteps"]) * tr + EA * tp
    prods = {short(p["Item"]): p["Quantity"] * p.get("Chance", 1)
             for p in a.get("Products", [])}
    return {"time": t, "traps": EA, "xp": a.get("BaseExperience", 0),
            "prods": prods}


HUNTS = {aid: hunt_info(aid) for aid in ANIMALS}
# 当前 45→60 路线只值得为 Harpy / BlackFangSpider 现打；低阶 Scamp/GreenToad
# 的材料直接用库存，避免为了几十张皮去跑低效狩猎。
HUNT_ANIMALS = {"Harpy", "BlackFangSpider"}


# ---------------- 中间品生产 ----------------
# 只列当前路线会用到的；时间按基础值，Smithing 的 Skip 用 0.78 近似。
EXTRA = {
    "RuneCrossbowHead": dict(base=2000, steps=8, mats={"RuniteBar": 3}, skill="Smithing"),
    "IronsteelSpike": dict(base=2000, steps=3, mats={"IronsteelBar": 1}, skill="Smithing"),
    "IronsteelBar": dict(base=2500, steps=1, mats={"IronOre": 3, "Coal": 1}, skill="Smithing"),
    "AdamantiteBar": dict(base=2500, steps=1, mats={"AdamantiteOre": 1, "Coal": 4}, skill="Smithing"),
    "RuniteBar": dict(base=2500, steps=1, mats={"RuniteOre": 1, "Coal": 6}, skill="Smithing"),
    "GreenDragonhideLeather": dict(base=2000, steps=1, mats={"Cowhide": 1, "GreenDragonhide": 1}, skill="Crafting"),
    "ElkLeather": dict(base=2000, steps=1, mats={"Cowhide": 1, "ElkHide": 2}, skill="Crafting"),
    "Leather": dict(base=2000, steps=1, mats={"Cowhide": 1}, skill="Crafting"),
    "ReinforcedString": dict(base=2000, steps=1, mats={"Flax": 3}, skill="Crafting"),
    "Bowstring": dict(base=2000, steps=1, mats={"Flax": 1}, skill="Crafting"),
}
SMITHING_SKIP = 0.22   # 当前存档 Smithing 工具带/升级
CRAFTING_SKIP = 0.0    # 未从存档解析，保守按 0


def build_producers():
    prod = {}
    for rid, r in RECIPES.items():
        for p in r.get("Products") or []:
            if p.get("Chance", 1) < 0.999:
                continue
            prod.setdefault(short(p["Item"]), []).append(("beast", rid, p.get("Quantity", 1)))
    for item, d in EXTRA.items():
        prod.setdefault(item, []).append(("extra", item, 1))
    for aid in HUNT_ANIMALS:
        h = HUNTS[aid]
        for item, q in h["prods"].items():
            if q > 0:
                prod.setdefault(item, []).append(("hunt", aid, q))
    return prod


PRODUCERS = build_producers()


def recipe_info(rid):
    r = RECIPES[rid]
    return {
        "rid": rid,
        "xp": r.get("BaseExperience", 0),
        "base": r.get("BaseInterval", 3000),
        "steps": r.get("Steps", 1),
        "mats": {short(c["Item"]): c["Quantity"]
                 for c in (r.get("Ingredients") or {}).get("Items", [])},
        "level": req_level(r),
    }


def extra_info(item):
    d = EXTRA[item]
    return {"xp": 0, "base": d["base"], "steps": d["steps"],
            "mats": d["mats"], "level": 1, "skill": d["skill"]}


# ---------------- 存档解析 ----------------
def stat_mods(obj):
    out = []

    def walk(x):
        if isinstance(x, dict):
            st = x.get("Stat")
            if isinstance(st, dict) and st.get("StatsType") in (
                    "MelvorBase:ArtisanAction", "MelvorBase:Experience"):
                lc = x.get("LocalContext") or {}
                comp = lc.get("Component") or {}
                out.append({
                    "type": st.get("StatsType"),
                    "stat": st.get("Name"),
                    "value": float(x.get("Value") or 0),
                    "category": short(lc.get("Category")),
                    "recipe": short(lc.get("Recipe")),
                    "entity": short(comp.get("Entity")),
                })
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(obj)
    return out


def parse_state(b):
    if decode_save is None:
        raise SystemExit("无法 import decode_save：%s" % _DECODE_ERR)
    header = decode_save.parse_header(b)
    skills = decode_save.parse_skills(b)
    bank = decode_save.parse_bank(b)

    # 技能状态区（不是最前面的技能列表）
    start = b.find(b"Beastcrafting@")
    end = b.find(b"ToolbeltEquipping", start) if start >= 0 else -1
    region = b[start:end] if start >= 0 and end >= 0 else b""
    equipped = {
        i for i in ITEMS
        if isinstance(ITEMS[i].get("Capabilities"), dict)
        and "MelvorBase:Toolbelt" in ITEMS[i]["Capabilities"]
        and has_lp(region, "MelvorBase:" + i)
    }

    s = b.find(b"MelvorBase:Shop")
    e = b.find(b"Statistics", s) if s >= 0 else -1
    shop_region = b[s:e] if s >= 0 and e >= 0 else b""
    purchases = {i for i in SHOP if has_lp(shop_region, "MelvorBase:" + i)}

    pets = set()
    if start >= 0:
        p = b.find(b"\x04Pets", start)
        if p >= 0:
            preg = b[p:p + 1000]
            pets = {i for i in PETS if has_lp(preg, "MelvorBase:" + i)}

    astro = {i for i in ASTRO if has_lp(b, "MelvorBase:" + i)}
    return header, skills, bank, equipped, purchases, pets, astro


def active_sources(state):
    _h, _s, _bank, equipped, purchases, pets, astro = state
    sources = []
    for i in sorted(equipped):
        if i in ITEMS:
            sources.append((i, stat_mods(ITEMS[i])))
    for i in sorted(purchases):
        # 只取 Beastcrafting 相关商店升级，避免 Smithing/Crafting 串味
        if "BeastcraftingStation" in i and i in SHOP:
            sources.append((i, stat_mods(SHOP[i])))
    for i in sorted(pets):
        if i in PETS:
            sources.append((i, stat_mods(PETS[i])))
    for i in sorted(astro):
        if i in ASTRO:
            sources.append((i, stat_mods(ASTRO[i])))
    return sources


def context_applies(m):
    if m["entity"] and m["entity"] != "Beastcrafting":
        return False
    if m["category"] and m["category"] != "Beastcrafting":
        # 某些 LocalContext.Category 是配方类别（BeastArmour 等），不是技能名
        return m["category"] in {
            "BeastArmour", "BeastAccessory", "BeastCrafts", "BeastConsumables",
            "BeastWeapons", "HuntingAccessory", "HuntingGear", "CrushedBones",
            "Quests",
        }
    return True


def summarize_mods(sources):
    skip = pres = doubling = xp_pct = 0.0
    for _name, mods in sources:
        for m in mods:
            if not context_applies(m):
                continue
            if m["type"] == "MelvorBase:ArtisanAction":
                if m["stat"] == "SkipStepChance":
                    skip += m["value"]
                elif m["stat"] == "PreservationChance":
                    pres += m["value"]
                elif m["stat"] == "DoublingChance":
                    doubling += m["value"]
            elif m["type"] == "MelvorBase:Experience" and m["stat"] == "PercentXPGained":
                xp_pct += m["value"]
    return min(skip, 0.95), min(pres, 0.95), doubling, xp_pct


# ---------------- 规划器 ----------------
class Planner:
    def __init__(self, bank, level, xp, skip, pres, xp_pct, hunt=True):
        self.stock = dict(bank)
        self.level = level
        self.xp = xp
        self.skip = skip
        self.pres = pres
        self.xp_pct = xp_pct
        self.hunt = hunt
        self.hunt_catches = {}
        self.route = []

    def clone(self):
        c = Planner(self.stock, self.level, self.xp, self.skip, self.pres, self.xp_pct, self.hunt)
        c.hunt_catches = {}
        return c

    def beast_time(self, inf):
        return inf["base"] * inf["steps"] / 1000 * (1 - self.skip)

    def beast_xp(self, inf):
        return inf["xp"] * (1 + self.xp_pct)

    def producer_time(self, kind, key, inf):
        if kind == "beast":
            return self.beast_time(inf)
        if kind == "hunt":
            return HUNTS[key]["time"]
        sk = SMITHING_SKIP if inf.get("skill") == "Smithing" else CRAFTING_SKIP
        return inf["base"] * inf["steps"] / 1000 * (1 - sk)

    def avail(self, item, depth=0):
        if depth > 10:
            return self.stock.get(item, 0)
        have = self.stock.get(item, 0)
        best = 0
        for kind, key, qty in PRODUCERS.get(item, []):
            if kind == "hunt":
                if self.hunt:
                    return max(have, 10 ** 7)
                continue
            inf = recipe_info(key) if kind == "beast" else extra_info(key)
            n = 10 ** 12
            for m, q in inf["mats"].items():
                n = min(n, self.avail(m, depth + 1) // q)
            if n > 0:
                best = max(best, n * qty)
        return have + best

    def max_crafts(self, rid):
        inf = recipe_info(rid)
        n = 10 ** 12
        eff = 1 - self.pres
        for m, q in inf["mats"].items():
            n = min(n, self.avail(m) // (q * eff))
        return max(0, min(n, 10 ** 6))

    def produce(self, item, need, depth=0):
        if need <= 0:
            return 0.0, 0.0
        have = self.stock.get(item, 0)
        if have >= need:
            self.stock[item] = have - need
            return 0.0, 0.0
        missing = need - have
        best = None
        for kind, key, qty in PRODUCERS.get(item, []):
            if kind == "hunt":
                if not self.hunt:
                    continue
                inf, n = None, 10 ** 7
                t = HUNTS[key]["time"]
                xp = 0.0
            else:
                inf = recipe_info(key) if kind == "beast" else extra_info(key)
                n = 10 ** 12
                for m, q in inf["mats"].items():
                    n = min(n, self.avail(m, depth + 1) // q)
                if n <= 0:
                    continue
                t = self.producer_time(kind, key, inf)
                xp = self.beast_xp(inf) if kind == "beast" else 0.0
            if t <= 0:
                continue
            if best is None:
                best = (kind, key, qty, inf, t, xp, n)
            else:
                # Beastcrafting 中间品按 XP/h 选；其他按单位时间选
                b_xp, b_t = best[5], best[4]
                c_xp, c_t = xp, t
                b_rate = b_xp / b_t if b_t else 0
                c_rate = c_xp / c_t if c_t else 0
                if (c_rate > b_rate) or (c_rate == b_rate and c_t < b_t):
                    best = (kind, key, qty, inf, t, xp, n)
        if best is None:
            raise RuntimeError("没有可用生产方式：%s" % item)
        kind, key, qty, inf, t, xp, n = best
        crafts = math.ceil(missing / qty)
        if crafts > n:
            raise RuntimeError("材料不足：%s 需要 %s，最多 %s" % (item, missing, n * qty))
        tm = xx = 0.0
        if kind == "hunt":
            self.hunt_catches[key] = self.hunt_catches.get(key, 0) + crafts
            for it, q in HUNTS[key]["prods"].items():
                self.stock[it] = self.stock.get(it, 0) + crafts * q
            tm += crafts * t
        else:
            eff = 1 - self.pres if kind == "beast" else 1.0
            for m, q in inf["mats"].items():
                a, b = self.produce(m, q * eff * crafts, depth + 1)
                tm += a
                xx += b
            tm += crafts * t
            if kind == "beast":
                xx += crafts * xp
            self.stock[item] = self.stock.get(item, 0) + crafts * qty
        self.stock[item] = self.stock.get(item, 0) - need
        if self.stock[item] < -1e-9:
            raise RuntimeError("负库存：%s" % item)
        return tm, xx

    def try_craft(self, rid, n):
        inf = recipe_info(rid)
        tm = xx = 0.0
        eff = 1 - self.pres
        for m, q in inf["mats"].items():
            a, b = self.produce(m, q * eff * n, 0)
            tm += a
            xx += b
        tm += n * self.beast_time(inf)
        xx += n * self.beast_xp(inf)
        return tm, xx

    def plan(self, target, max_batch=5000):
        while self.level < target:
            need = CURVE[self.level] - self.xp
            cands = []
            for rid in RECIPES:
                if self.level < req_level(RECIPES[rid]):
                    continue
                n = self.max_crafts(rid)
                if n <= 0:
                    continue
                sample = min(n, 500)
                try:
                    t, x = self.clone().try_craft(rid, sample)
                except Exception:
                    continue
                if t <= 0:
                    continue
                cands.append((x / t, rid, n, x / sample, t / sample))
            if not cands:
                return "no-recipe"
            cands.sort(key=lambda z: -z[0])
            rate, rid, n, x1, t1 = cands[0]
            inf = recipe_info(rid)
            acts = min(n, max_batch, math.ceil(need / self.beast_xp(inf)))
            if acts <= 0:
                return "no-progress"
            while acts > 0:
                try:
                    t, x = self.try_craft(rid, acts)
                    break
                except Exception:
                    acts = int(acts * 0.8)
            else:
                return "plan-fail"
            start = self.level
            self.xp += x
            self.level = level_for(self.xp)
            self.route.append((rid, acts, x, t, start, self.level))
        return "ok"


def fmt_time(hours):
    sec = hours * 3600
    if sec < 60:
        return "%.0f 秒" % sec
    if sec < 3600:
        return "%.1f 分" % (sec / 60)
    return "%.2f 小时" % (sec / 3600)


def main():
    ap = argparse.ArgumentParser(description="Melvor Idle 2 Beastcrafting 当前存档路线规划")
    ap.add_argument("--bin", default=os.path.join(HERE, "save_decoded.bin"))
    ap.add_argument("--target", type=int, default=60)
    ap.add_argument("--no-hunt", dest="hunt", action="store_false", help="只用库存，不估算狩猎")
    ap.add_argument("--max-batch", type=int, default=5000)
    args = ap.parse_args()

    if not os.path.exists(args.bin):
        raise SystemExit("找不到存档：%s" % args.bin)
    b = open(args.bin, "rb").read()
    state = parse_state(b)
    header, skills, bank, equipped, purchases, pets, astro = state
    cur_xp, cur_level = skills["Beastcrafting"]
    sources = active_sources(state)
    skip, pres, doubling, xp_pct = summarize_mods(sources)

    print("角色：%s  Beastcrafting %d 级  XP %s" % (
        header.get("name", "?"), cur_level, format(int(cur_xp), ",")))
    if cur_level < 99:
        print("距 %d 级：%s XP" % (cur_level + 1, format(CURVE[cur_level] - int(cur_xp), ",")))
    print("当前加成：SkipStep +%.0f%%，Preservation +%.0f%%，Doubling +%.0f%%，XP +%.0f%%" % (
        skip * 100, pres * 100, doubling * 100, xp_pct * 100))
    print("工具带：%s" % (", ".join(sorted(equipped)) or "（空）"))
    print()

    p = Planner(bank, cur_level, cur_xp, skip, pres, xp_pct, hunt=args.hunt)
    status = p.plan(args.target, args.max_batch)

    print("路线（%d → %d，%s）：" % (cur_level, args.target,
                                    "含狩猎" if args.hunt else "仅库存"))
    print("%-8s %-32s %8s %10s %12s %12s" % (
        "等级段", "制作", "次数", "XP", "XP/小时", "耗时"))
    print("-" * 90)
    for rid, n, x, t, start, end in p.route:
        print("%-8s %-32s %8d %10.0f %12.0f %12s" % (
            "%d-%d" % (start, end), rid, n, x,
            x / t * 3600 if t else 0, fmt_time(t / 3600)))
    print("-" * 90)
    total_t = sum(r[3] for r in p.route)
    total_x = p.xp - cur_xp
    print("合计：%s XP，%s（约 %.2f 小时），结束 %d 级（%.0f XP/h）" % (
        format(int(total_x), ","), fmt_time(total_t / 3600), total_t / 3600,
        p.level, total_x / total_t * 3600 if total_t else 0))
    if p.hunt_catches:
        print()
        print("狩猎（期望值）：")
        for aid, n in sorted(p.hunt_catches.items()):
            print("  %-18s %d 次  (%.2f 小时)" % (aid, n, n * HUNTS[aid]["time"] / 3600))
    if status != "ok":
        print()
        print("规划停止：%s（库存/可生产材料不足，或无法继续提升）" % status)
    print()
    print("注：Doubling 只影响产出，未计入 XP；Preservation 已按当前加成扣减材料；")
    print("    狩猎产物按期望值计算；实际会受成功率/批次取整影响。")


if __name__ == "__main__":
    main()
