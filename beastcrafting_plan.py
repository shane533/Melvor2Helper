#!/usr/bin/env python3
"""Melvor Idle 2 — Beastcrafting 33 -> 45 最快路径规划

机制来源（反编译 GamesByMalcs.Melvor2.dll 确认）：
  * 制作耗时 = BaseInterval × Steps（RecipeHealth 初始值 = Steps，每次动作扣 1）
  * 每次完成制作给 BaseExperience 经验，材料只扣一次
  * 狩猎：调查(4s, 成功0.5, 两次失败必成) -> 追踪 N 步 -> 放陷阱(成功0.4, 每失败+0.02)
         陷阱每次尝试消耗 1 个；只有成功那次给经验和产物
  * 经验曲线 StandardExperienceTable，技能上限 99
"""
import json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(HERE, "MelvorBase.json")))
A = {a['Id']: a for a in D['Objects']['HuntingAnimal']}

# ---------- 经验曲线 ----------
def xp_curve(n=99):
    b = 2 ** (1/7); cache = [0.0]; s = 0.0
    for i in range(1, n):
        s += math.floor(i + 300 * b ** i)
        cache.append(math.floor(0.25 * s))
    return cache
XP = xp_curve()
def xp_between(a, b): return XP[b-1] - XP[a-1]

# ---------- 狩猎 ----------
def trap_attempts(base=0.4, inc=0.02, cap=1.0):
    p, E, s = base, 0.0, 1.0
    while s > 1e-12:
        E += s; s *= 1 - p; p = min(cap, p + inc)
    return E
EA = trap_attempts()

def hunt(aid):
    a = A[aid]
    steps = (a['BaseMinTrackingSteps'] + a['BaseMaxTrackingSteps']) / 2
    tr = (a['BaseMinTrackInterval'] + a['BaseMaxTrackInterval']) / 2000
    tp = (a['BaseMinTrapInterval'] + a['BaseMaxTrapInterval']) / 2000
    t = 1.75 * 4 + (steps + (EA - 1) * a['BaseMinTrackingSteps']) * tr + EA * tp
    prods = {p['Item'].split(':')[-1]: p['Quantity'] * p['Chance'] for p in a['Products']}
    return dict(time=t, traps=EA, xp=a['BaseExperience'], prods=prods)

H = {k: hunt(k) for k in ['ScampToad', 'GreenToad', 'SwampSnake', 'WildElk']}
CRAFT_PER_UNIT = {'String': 2/3, 'Leather': 2/2, 'ReinforcedString': 2/3,
                  'IronBar': 2.5, 'SilverBar': 2.5, 'AdamantiteBar': 2.5, 'MindRune': 2}

# ---------- 配方总耗时 ----------
def craft_time(xp, base_ms, steps): return base_ms * steps / 1000
def unit_cost(item):
    if item in CRAFT_PER_UNIT: return CRAFT_PER_UNIT[item]
    for aid, h in H.items():
        if item in h['prods'] and h['prods'][item] > 0:
            return h['time'] / h['prods'][item]
    return 0.0  # 视为库存/采集无成本

RECIPES = {
 'TrackersBandI':      dict(level=22, xp=36, base=3000, steps=6, mats={'ScampToadskin':1,'SilverBar':1,'Topaz':1}, topaz=True),
 'ToadskinTrapGloves': dict(level=22, xp=34, base=3000, steps=5, mats={'ScampToadskin':1,'IronBar':1,'String':3}),
 'ToadskinAmulet':     dict(level=40, xp=76, base=3000, steps=7, mats={'ScampToadskin':1,'GreenToadskin':1,'SilverBar':1,'ReinforcedString':1}),
}
def recipe_time(name):
    r = RECIPES[name]
    return craft_time(r['xp'], r['base'], r['steps']) + sum(unit_cost(k)*v for k,v in r['mats'].items())
def recipe_xph(name):
    return RECIPES[name]['xp'] / recipe_time(name) * 3600

def plan(name, xp_need):
    r = RECIPES[name]
    crafts = xp_need / r['xp']
    t_craft = crafts * craft_time(r['xp'], r['base'], r['steps'])
    need = {k: v*crafts for k,v in r['mats'].items()}
    t_hunt = 0.0; traps = 0.0; hunts = {}
    for item, qty in need.items():
        src = next((aid for aid,h in H.items() if h['prods'].get(item,0) > 0), None)
        if src:
            catches = qty / H[src]['prods'][item]
            t_hunt += catches * H[src]['time']
            traps += catches * H[src]['traps']
            hunts[src] = hunts.get(src,0) + catches
    t_inter = 0.0
    for item, qty in need.items():
        if item in CRAFT_PER_UNIT: t_inter += qty * CRAFT_PER_UNIT[item]
    total = t_craft + t_hunt + t_inter
    return dict(name=name, crafts=crafts, xp_need=xp_need, t_craft=t_craft, t_hunt=t_hunt,
                t_inter=t_inter, total=total, traps=traps, need=need, hunts=hunts,
                xph=xp_need/total*3600)

def hm(sec):
    return f"{sec/3600:.2f}h"

if __name__ == '__main__':
    xp1 = xp_between(33, 40); xp2 = xp_between(40, 45)
    print(f"XP: 33->40 = {xp1}, 40->45 = {xp2}, 合计 {xp1+xp2}")
    p1 = plan('ToadskinTrapGloves', xp1)
    p2 = plan('ToadskinAmulet', xp2)
    for tag,p in [('阶段1 33->40 Toadskin Trap Gloves',p1),('阶段2 40->45 Toadskin Amulet',p2)]:
        print(f"\n{tag}")
        print(f"  制作 {p['crafts']:.0f} 次 | 狩猎 {', '.join(f'{k} {v:.0f}次' for k,v in p['hunts'].items())}")
        print(f"  材料 {', '.join(f'{k} {v:.0f}' for k,v in p['need'].items())}")
        print(f"  时间: 狩猎 {hm(p['t_hunt'])} + 制作 {hm(p['t_craft'])} + 中间品 {hm(p['t_inter'])} = {hm(p['total'])}  ({p['xph']:.0f} XP/h)")
        print(f"  陷阱消耗 {p['traps']:.0f}")
    T= p1['total']+p2['total']
    print(f"\n合计: {hm(T)}  陷阱 {p1['traps']+p2['traps']:.0f} 个")

    # 备选阶段1：TrackersBandI（需要 Topaz）
    alt1 = plan('TrackersBandI', xp1)
    print(f"\n备选阶段1 Trackers Band I: {hm(alt1['total'])} (需 Topaz {alt1['need']['Topaz']:.0f})，合计 {hm(alt1['total']+p2['total'])}")

    # 资源清单（含取整）
    import math as _m
    c1=_m.ceil(p1['crafts']); c2=_m.ceil(p2['crafts'])
    scamp_catches=_m.ceil((c1+c2)/3); green_catches=_m.ceil(c2/10)
    traps=round((scamp_catches+green_catches)*EA)
    print("\n=== 材料/消耗清单（按向上取整）===")
    print(f"  制作次数: 阶段1 {c1} + 阶段2 {c2} = {c1+c2}")
    print(f"  Scamp Toad 狩猎 {scamp_catches} 次 -> ScampToadskin {scamp_catches*3}")
    print(f"  Green Toad 狩猎 {green_catches} 次 -> GreenToadskin {green_catches*10}")
    print(f"  需要 ScampToadskin {c1+c2} / GreenToadskin {c2}")
    print(f"  IronBar {c1} (IronOre {c1}) / SilverBar {c2} (SilverOre {c2})")
    print(f"  String {c1*3} (Flax {c1}) / ReinforcedString {c2} (Flax {c2})")
    print(f"  BasicNet 约 {traps} 个 -> 商店 {traps*65} 金；或自做(Stick {traps*2}, Rope {traps}, String {traps*3})")
    print("\n备选配方 XP/h:")
    for n in RECIPES:
        print(f"  {n:22}{recipe_xph(n):7.0f}")
