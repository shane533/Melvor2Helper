#!/usr/bin/env python3
"""专精规划：Woodcutting / Fishing / Mining 的 Mastery Guild 节点路径。

实现要点：
  * 从存档读取 MasteryGuild 的当前任务列表与任务进度；
  * 当前点数、当前阶级按存档中的任务完成状态计算，等级门槛按 ceil(总点数 * 百分比)；
  * 读取当前装备、已购商店升级、宠物、占星节点、装备套装与当前专精阶级加成；
  * 使用“事件推进”贪心：每次选当前单位时间 Mastery 点数最高的动作，推进到下一个
    任务阈值或动作解锁等级，自动处理等级解锁、专精阶级加成变化与多任务同时推进。

这是对游戏机制的期望值模拟，不是游戏内实时收益的精确值；稀有物品按掉落期望计算。
"""
import collections
import json
import math
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "MelvorBase.json")
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import decode_save
from mastery_data import parse_stat_dict

RAW = json.load(open(DATA, encoding="utf-8"))
OBJ = RAW["Objects"]
ITEMS = {o["Id"]: o for o in OBJ.get("Item", [])}
ENEMIES = {o["Id"]: o for o in OBJ.get("Enemy", [])}
SHOP = {o["Id"]: o for o in OBJ.get("ShopPurchase", [])}
PETS = {o["Id"]: o for o in OBJ.get("Pet", [])}
ASTRO = {o["Id"]: o for o in OBJ.get("AstrologyNode", [])}
RANKS = {o["Id"]: o for o in OBJ.get("MasteryGuildRank", [])}
CATEGORIES = {o["Id"]: o for o in OBJ.get("MasteryGuildCategory", [])}
BONUSES = [o for o in OBJ.get("MasteryGuildBonus", [])]
SET_BONUSES = [o for o in OBJ.get("EquipmentSetBonus", [])]
MASTERY_TASKS = {o["Id"]: o for o in OBJ.get("MasteryGuildTask", [])}


def _pet_trigger_skill(pet):
    for key in ("Trigger", "Goal"):
        goal = pet.get(key) or {}
        data = goal.get("Data") or {}
        comp = data.get("Component") or {}
        entity = comp.get("Entity") or data.get("Entity")
        if entity:
            return str(entity).split(":")[-1]
    return None


PET_SKILL = {pid: _pet_trigger_skill(pet) for pid, pet in PETS.items()}

SKILLS = ("Woodcutting", "Fishing", "Mining")
SKILL_MARKERS = {
    "Woodcutting": b"MelvorBase:WoodcuttingHelmet",
    "Fishing": b"MelvorBase:FishingHelmet",
    "Mining": b"MelvorBase:MiningHelmet",
}
SKILL_ACTION_TYPES = {
    "Attack": "Character",
    "Strength": "Character",
    "Defence": "Character",
    "Hitpoints": "Character",
    "Ranged": "Character",
    "Magic": "Character",
    "Woodcutting": "WoodcuttingAction",
    "Firemaking": "FiremakingAction",
    "Fishing": "FishingAction",
    "Cooking": "CookingAction",
    "Mining": "MiningAction",
    "Smithing": "ArtisanAction",
    "Fletching": "ArtisanAction",
    "Crafting": "ArtisanAction",
    "Runecrafting": "ArtisanAction",
    "Thieving": "ThievingAction",
    "Hunting": "HuntingAction",
    "Beastcrafting": "ArtisanAction",
    "Farming": "FarmingAction",
    "Ranching": "RanchingAction",
    "Herblore": "HerbloreAction",
    "Agility": "Agility",
    "Astrology": "AstrologyAction",
    "Slayer": "Character",
    "Prayer": "Character",
}
SKILL_RECIPE_TYPES = {
    "Woodcutting": "WoodcuttingRecipe",
    "Fishing": "FishingRecipe",
    "Mining": "MiningRecipe",
}
SKILL_LABELS = {
    "Attack": "Attack 攻击",
    "Strength": "Strength 力量",
    "Defence": "Defence 防御",
    "Hitpoints": "Hitpoints 生命值",
    "Ranged": "Ranged 远程",
    "Magic": "Magic 魔法",
    "Woodcutting": "Woodcutting 伐木",
    "Firemaking": "Firemaking 生火",
    "Fishing": "Fishing 钓鱼",
    "Cooking": "Cooking 烹饪",
    "Mining": "Mining 采矿",
    "Smithing": "Smithing 锻造",
    "Fletching": "Fletching 制弓",
    "Crafting": "Crafting 制作",
    "Runecrafting": "Runecrafting 符文制作",
    "Thieving": "Thieving 偷窃",
    "Hunting": "Hunting 狩猎",
    "Beastcrafting": "Beastcrafting 异兽制作",
    "Farming": "Farming 农耕",
    "Ranching": "Ranching 牧场",
    "Herblore": "Herblore 草药",
    "Agility": "Agility 敏捷",
    "Astrology": "Astrology 占星",
    "Slayer": "Slayer 屠杀",
    "Prayer": "Prayer 祈祷",
}

TOOLBELT_ITEMS = {
    o["Id"] for o in ITEMS.values()
    if isinstance(o.get("Capabilities"), dict)
    and "MelvorBase:Toolbelt" in o["Capabilities"]
}

SKILL_NAMES = [
    "Attack", "Strength", "Defence", "Hitpoints", "Ranged", "Magic",
    "Woodcutting", "Firemaking", "Fishing", "Cooking", "Mining", "Smithing",
    "Fletching", "Crafting", "Runecrafting", "Thieving", "Hunting",
    "Beastcrafting", "Farming", "Ranching", "Herblore", "Agility",
    "Astrology", "Slayer", "Prayer",
]
ALL_SKILLS = tuple(SKILL_NAMES)


def short(value):
    if isinstance(value, str):
        return value.split(":")[-1]
    return value


PET_TRIGGER_SCALE = {}
for _pid, _pet in PETS.items():
    _trigger = _pet.get("Trigger") or {}
    if short(_trigger.get("Type")) == "ChancePerExperience":
        _data = _trigger.get("Data") or {}
        PET_TRIGGER_SCALE[_pid] = float(_data.get("ScaleFactor") or 0)


def _skill_pet(skill):
    """该技能用于 PetUnlocked 任务的普通宠物（非 MasterPet）。"""
    for pet_id in sorted(PETS):
        if pet_id.endswith("MasterPet") or PET_SKILL.get(pet_id) != skill:
            continue
        if PET_TRIGGER_SCALE.get(pet_id):
            return pet_id
    return None


def _display(obj, fallback=""):
    if not isinstance(obj, dict):
        return fallback
    dn = obj.get("DisplayName")
    if isinstance(dn, dict):
        return dn.get("Singular") or dn.get("Plural") or obj.get("Id") or fallback
    if isinstance(dn, str) and dn:
        return dn
    return obj.get("Id") or fallback


def _item_name(item_id):
    return _display(ITEMS.get(item_id) or {}, item_id)


_DISPLAY_CACHE = {}


def _obj_display(object_type, object_id):
    key = (object_type, object_id)
    if key in _DISPLAY_CACHE:
        return _DISPLAY_CACHE[key]
    name = object_id
    for obj in OBJ.get(object_type, []):
        if obj.get("Id") == object_id:
            name = _display(obj, object_id)
            break
    _DISPLAY_CACHE[key] = name
    return name


def _recipe_display(recipe_id):
    for object_type in (
        "CookingRecipe", "FiremakingRecipe", "ArtisanRecipe", "HerbloreRecipe",
        "FarmingRecipe", "ThievingRecipe", "HuntingAnimal", "AgilityCourse",
        "WoodcuttingRecipe", "FishingRecipe", "MiningRecipe",
    ):
        name = _obj_display(object_type, recipe_id)
        if name != recipe_id:
            return name
    return _item_name(recipe_id)


def _item_price(item_id):
    item = ITEMS.get(item_id) or {}
    sf = item.get("SellsFor") or {}
    if short(sf.get("Currency")) != "GoldPieces":
        return 0.0
    return max(0.0, float(sf.get("Quantity") or 0))


def _clamp(value, lo=0.0, hi=1.0):
    return max(lo, min(hi, float(value)))


def _fmt_pct(value):
    value = float(value or 0)
    return ("%+.2f%%" % (value * 100)).replace(".00%", "%").replace("+0%", "0%")


def _fmt_number(value):
    value = float(value or 0)
    if abs(value - round(value)) < 1e-9:
        return format(int(round(value)), ",")
    return ("{:,.2f}".format(value)).rstrip("0").rstrip(".")


def _translate_custom(text):
    text = re.sub(r"\[[^\]]*\]", "", text or "")
    text = re.sub(r"res://\S+", "", text)
    text = text.replace("\r", " ").replace("\n", " ").strip()
    text = " ".join(text.split())
    replacements = {
        "Unlocks an extra Toolbelt Slot for this Skill": "解锁该技能额外 Toolbelt 槽位",
        "Unlocks the Priority Fishing mechanic.": "解锁 Priority Fishing 机制",
        "Coming Soon - Unlocks the Secret Cove Fishing Location": "Secret Cove 钓鱼地点后续开放",
        "Unlocks Finn's Fletching Factorium in the Shop (Fletching)":
            "解锁商店（制弓）中的 Finn's Fletching Factorium",
        "Unlocks Cedric's Crafting Counter in the Shop (Crafting)":
            "解锁商店（制作）中的 Cedric's Crafting Counter",
        "Unlocks Tan's Tanning Emporium in the Shop (Crafting)":
            "解锁商店（制作）中的 Tan's Tanning Emporium",
        "Unlocks Higrad's Hunting Hall in the Shop (Hunting)":
            "解锁商店（狩猎）中的 Higrad's Hunting Hall",
        "You can now create Rune Packs": "现在可以制作 Rune Packs",
        "Recipe Bases can now be purchased from the Shop.": "可在商店购买 Recipe Bases",
        "Coming Soon - Unlocks Potion Decanter": "Potion Decanter 后续开放",
        "Coming Soon - Unlocks Potion Purifier": "Potion Purifier 后续开放",
        "You gain the ability to observe rare Aurora events while training Combat or Non-Combat Skills, excluding Farming and Ranching.":
            "训练战斗或非战斗技能（Farming、Ranching 除外）时，可观测稀有 Aurora 事件",
        "(COMING SOON) You gain access to Superior Slayer Enemies which grant much larger Slayer rewards.":
            "后续开放：可遇到 Superior Slayer Enemies，提供更多 Slayer 奖励",
        "All Slayer Masters gain an extra Task Blocking slot. Another bonus coming soon.":
            "所有 Slayer Master 额外增加一个任务格挡槽位；更多奖励后续开放",
        "Another bonus coming soon.": "更多奖励后续开放",
        "Another bonus coming soon": "更多奖励后续开放",
        "Coming Soon": "后续开放",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    text = text.replace("Unlocks ", "解锁 ")
    text = text.replace("机制 Secret Cove", "机制；Secret Cove")
    text = text.replace("槽位 解锁", "槽位；解锁")
    text = text.replace("槽位 后续", "槽位；后续")
    text = text.replace("槽位 Potion", "槽位；Potion")
    text = text.replace("槽位 更多", "槽位；更多")
    return " ".join(text.split())


_CURVE = decode_save.xp_curve(130)


def level_for_xp(xp):
    for lv in range(len(_CURVE), 0, -1):
        if xp >= _CURVE[lv - 1]:
            return lv
    return 1


def xp_for_level(level):
    level = int(level)
    if level <= 1:
        return 0.0
    return float(_CURVE[min(level, len(_CURVE)) - 1])


# ---------------------------------------------------------------------------
# 存档解析
# ---------------------------------------------------------------------------

def _read_lp(data, pos):
    n = 0
    shift = 0
    while True:
        if pos >= len(data):
            return None, pos
        byte = data[pos]
        pos += 1
        n |= (byte & 0x7F) << shift
        if not byte & 0x80:
            break
        shift += 7
        if shift > 28:
            return None, pos
    return data[pos:pos + n], pos + n


def _read_lp_str(data, pos):
    raw, pos = _read_lp(data, pos)
    if raw is None:
        return None, pos
    return raw.decode("utf-8", "replace"), pos


def _has_lp(blob, value):
    if isinstance(value, str):
        value = value.encode()
    return bytes([len(value)]) + value in blob


def parse_mastery_components(data):
    """解析每个技能实体的 MasteryGuild 组件。"""
    out = {}
    for match in re.finditer(b"\x0cMasteryGuild", data):
        p = match.end()
        if p + 4 > len(data):
            continue
        region_len = struct.unpack_from("<i", data, p)[0]
        p += 4
        if region_len < 0 or p + region_len > len(data):
            continue
        end = p + region_len
        try:
            has_selected = data[p]
            p += 1
            selected = None
            if has_selected:
                selected, p = _read_lp_str(data, p)
            count = struct.unpack_from("<i", data, p)[0]
            p += 4
            if count < 0 or count > 1000:
                continue
            tasks = {}
            for _ in range(count):
                task_key, p = _read_lp_str(data, p)
                sub_len = struct.unpack_from("<i", data, p)[0]
                p += 4
                if sub_len < 0 or p + sub_len > len(data):
                    raise ValueError("task region")
                tasks[task_key.split(":")[-1]] = data[p:p + sub_len]
                p += sub_len
            if p != end:
                raise ValueError("mastery region length")
        except Exception:
            continue
        first = next(iter(tasks), "")
        skill = next((s for s in SKILL_NAMES if first.startswith(s)), None)
        if skill:
            out[skill] = {
                "selected": selected,
                "tasks": tasks,
                "pos": match.start(),
                "end": end,
            }
    return out


def _parse_task_region(data):
    """返回 (has_goal, goal_id, progress, complete, active, trigger_flag)。"""
    if not data:
        return False, None, None, False, False, False
    p = 0
    has_goal = bool(data[p])
    p += 1
    goal_id = None
    progress = None
    complete = False
    active = False
    if has_goal:
        goal_id, p = _read_lp_str(data, p)
        if p + 4 > len(data):
            return False, goal_id, None, False, False, False
        region_len = struct.unpack_from("<i", data, p)[0]
        p += 4
        goal_data = data[p:p + region_len]
        p += region_len
        if len(goal_data) >= 10:
            progress, complete_i, active_i = struct.unpack_from("<dBB", goal_data, 0)
            complete = bool(complete_i)
            active = bool(active_i)
    trigger = bool(data[p]) if p < len(data) else False
    return True, goal_id, progress, complete, active, trigger


def _parse_shop_owned(data):
    start = data.find(b"MelvorBase:Shop")
    if start < 0:
        return set()
    end = data.find(b"Statistics", start)
    region = data[start:end] if end >= 0 else data[start:]
    owned = set()
    for i in range(len(region)):
        n = region[i]
        if not (1 <= n < 80) or i + 1 + n > len(region):
            continue
        raw = region[i + 1:i + 1 + n]
        try:
            value = raw.decode("ascii")
        except Exception:
            continue
        if value.startswith("MelvorBase:"):
            owned.add(value.split(":")[-1])
    return owned


def _parse_quest_progress(data):
    start = -1
    for match in re.finditer(b"MelvorBase:Quests", data):
        if data.find(b"MelvorBase:MQ1", match.start(), match.start() + 3000) >= 0:
            start = match.start()
            break
    if start < 0:
        return {}
    out = {}
    for match in re.finditer(rb"MelvorBase:(MQ\d+)", data[start:start + 40000]):
        pos = start + match.start()
        if pos <= 0 or data[pos - 1] != len(match.group(0)):
            continue
        qid = match.group(1).decode()
        p = start + match.end()
        if p + 12 > len(data):
            continue
        region_length = struct.unpack_from("<i", data, p)[0]
        if region_length < 4:
            continue
        state = struct.unpack_from("<i", data, p + 4)[0]
        if state not in (0, 1, 2, 3):
            continue
        count = struct.unpack_from("<i", data, p + 8)[0]
        count = max(0, min(count, 100))
        offset = p + 12
        steps = set()
        try:
            for _ in range(count):
                step, offset = _read_lp_str(data, offset)
                if offset + 4 > len(data):
                    break
                step_region = struct.unpack_from("<i", data, offset)[0]
                offset += 4 + max(0, step_region)
                if offset > len(data):
                    break
                steps.add(step)
        except Exception:
            pass
        if qid not in out:
            out[qid] = {"state": state, "active_steps": steps}
    return out


def _parse_equipped(data, skill):
    marker = SKILL_MARKERS.get(skill)
    if not marker:
        return set()
    start = data.find(marker)
    if start < 0:
        return set()
    end = data.find(b"ToolbeltEquipping", start)
    region = data[start:end] if end >= 0 else data[start:start + 4000]
    return {
        item_id for item_id in TOOLBELT_ITEMS
        if _has_lp(region, "MelvorBase:" + item_id)
    }


def _parse_all_equipment(data, components):
    item_skill = {}
    skill_slots = {}
    for item_id in TOOLBELT_ITEMS:
        item = ITEMS.get(item_id) or {}
        tb = ((item.get("Capabilities") or {}).get("MelvorBase:Toolbelt") or {})
        slot = short(tb.get("FitsInSlot")) or ""
        skill = next((s for s in sorted(ALL_SKILLS, key=len, reverse=True)
                      if slot.startswith(s)), None)
        if not skill:
            continue
        item_skill[item_id] = skill
        if slot:
            skill_slots.setdefault(skill, set()).add(slot)
    ordered = sorted(
        ((component.get("pos", 0), component.get("end", 0), skill)
         for skill, component in components.items()),
        key=lambda row: row[0],
    )
    out = {skill: set() for skill in ALL_SKILLS}
    for index, (pos, _end, skill) in enumerate(ordered):
        start = ordered[index - 1][1] if index > 0 else 0
        first = None
        for slot in skill_slots.get(skill, ()):
            name = "MelvorBase:" + slot
            needle = bytes([len(name)]) + name.encode()
            found = data.find(needle, start, pos)
            if found >= 0 and (first is None or found < first):
                first = found
        if first is None:
            continue
        toolbelt_end = data.find(b"ToolbeltEquipping", first, pos)
        region_end = toolbelt_end if toolbelt_end >= 0 else pos
        region = data[first:region_end]
        out[skill] = {
            item_id for item_id, item_skill_id in item_skill.items()
            if item_skill_id == skill and _has_lp(region, "MelvorBase:" + item_id)
        }
    return out


def _parse_owned_pets(data):
    unlocked = set()
    for pet_id in PETS:
        name = "MelvorBase:" + pet_id
        needle = bytes([len(name)]) + name.encode()
        pos = data.find(needle)
        if pos < 0:
            continue
        p = pos + len(needle)
        if p + 4 > len(data):
            continue
        region_len = struct.unpack_from("<i", data, p)[0]
        p += 4
        if region_len <= 0 or p + region_len > len(data):
            continue
        if data[p]:
            unlocked.add(pet_id)
    return unlocked


def _parse_skill_pets(data, skill, component_pos=None):
    return {
        pet_id for pet_id in _parse_owned_pets(data)
        if PET_SKILL.get(pet_id) == skill
    }


def _parse_active_astro(data):
    return {
        node_id for node_id in ASTRO
        if _has_lp(data, "MelvorBase:" + node_id)
    }


def _hunting_xp_for_level(level):
    if level <= 1:
        return 0
    return math.floor(
        (1.0 / 12.0) * (
            level * level - level
            + 100.0 * (2 ** (level / 3.5) - 1.0) / (2 ** (1.0 / 7.0) - 1.0)
        )
    )


def _hunting_level_from_xp(xp):
    level = 1
    while level < 200 and xp > _hunting_xp_for_level(level + 1):
        level += 1
    return level


def _parse_hunting_journal(data):
    """解析 Hunting Journal 的动物经验、稀有物种与收藏品计数。"""
    pos = data.find(b"\x07Journal")
    if pos < 0:
        return {"entries": {}, "rare_found": 0, "collectables_found": 0}
    try:
        p = pos + 8
        region_len = struct.unpack_from("<i", data, p)[0]
        p += 4
        end = p + region_len
        count = struct.unpack_from("<i", data, p)[0]
        p += 4
        entries = {}
        for _ in range(count):
            key, p = _read_lp_str(data, p)
            sub_len = struct.unpack_from("<i", data, p)[0]
            p += 4
            sub = data[p:p + sub_len]
            p += sub_len
            if len(sub) >= 9:
                entries[short(key)] = {
                    "discovered": bool(sub[0]),
                    "xp": struct.unpack_from("<d", sub, 1)[0],
                }
        if end - p >= 8:
            rare, collectables = struct.unpack_from("<ii", data, p)
        else:
            rare, collectables = 0, 0
        return {
            "entries": entries,
            "rare_found": rare,
            "collectables_found": collectables,
        }
    except Exception:
        return {"entries": {}, "rare_found": 0, "collectables_found": 0}


def _astro_node_constellation(node_id):
    for constellation in OBJ.get("AstrologyConstellation", []):
        cid = constellation.get("Id") or ""
        if cid and node_id.startswith(cid):
            return cid
    return None


def _all_stat(ctx, statistic):
    key = short(statistic)
    cache = ctx["stat_cache"]
    if key not in cache:
        cache[key] = parse_stat_dict(ctx["data"], key)
    return cache[key]


def _build_all_context(data, components, skills, bank=None, owned=None):
    ctx = {
        "data": data,
        "components": components,
        "skills": skills,
        "bank": bank if bank is not None else decode_save.parse_bank(data),
        "owned": _parse_shop_owned(data) if owned is None else owned,
        "owned_pets": _parse_owned_pets(data),
        "astro": _parse_active_astro(data),
        "equipped": _parse_all_equipment(data, components),
        "stat_cache": {},
        "astro_counts": {},
        "hunting": _parse_hunting_journal(data),
        "agility_tech_xp": {},
        "agility_tech_levels": {},
        "agility_courses": {},
        "astro_events": {},
        "astro_state": {},
        "astro_thresholds": [],
        "astro_minor_per_major": 4,
        "astro_pct_per_node": 0.02,
    }
    for node_id in ctx["astro"]:
        node = ASTRO.get(node_id)
        if not node:
            continue
        cid = _astro_node_constellation(node_id)
        if cid:
            key = (cid, node.get("NodeType"))
            ctx["astro_counts"][key] = ctx["astro_counts"].get(key, 0) + 1
    try:
        import agility_plan as ap
        tech_xp = ap.parse_techniques(data)
        ctx["agility_tech_xp"] = tech_xp
        ctx["agility_tech_levels"] = {
            technique: ap.tech_level_for(xp)
            for technique, xp in tech_xp.items()
        }
    except Exception:
        tech_xp = {}
    ctx["agility_tech_levels"] = ctx.get("agility_tech_levels") or {
        short(k): 1 for k in (OBJ.get("AgilityTechnique") or [])
    }
    ctx["agility_tech_xp"] = ctx.get("agility_tech_xp") or {}
    try:
        import astrology_plan as ast
        ctx["astro_state"] = ast.parse_constellations(data)
        ctx["astro_thresholds"] = list(ast.TH)
        ctx["astro_minor_per_major"] = int(ast.MINOR_PER_MAJOR)
        ctx["astro_pct_per_node"] = float(ast.PCT_PER_NODE)
    except Exception:
        pass
    ctx["agility_courses"] = _all_stat(ctx, "AgilityCourseCompleted")
    ctx["astro_events"] = _all_stat(ctx, "AstrologyTimesEventObserved")
    ctx["enemy_kills"] = _all_stat(ctx, "CombatEnemyKilled")
    ctx["dungeon_completed"] = _all_stat(ctx, "CombatDungeonCompleted")
    ctx["slayer_master"] = _all_stat(ctx, "SlayerMasterTasksCompleted")
    ctx["quest_progress"] = _parse_quest_progress(data)
    return ctx


def _condition_goal_progress(ctx, skill, typ, data):
    """把 ConditionGoal 换算成 (current, target, done, label)。"""
    if typ == "ItemStatistic":
        item = short(data.get("Item"))
        current = float(_all_stat(ctx, data.get("Statistic")).get(item, 0.0))
        target = float(data.get("Value") or 0)
        return current, target, current >= target, "累计获得 %s" % _item_name(item)
    if typ == "Level":
        current = float(ctx["skills"].get(skill, (0, 1))[1])
        target = float(data.get("Level") or 0)
        return current, target, current >= target, "达到 Lv"
    if typ == "PetUnlocked":
        pet = short(data.get("Pet"))
        current = 1.0 if pet in ctx["owned_pets"] else 0.0
        return current, 1.0, current >= 1.0, "解锁宠物 %s" % _display(PETS.get(pet) or {}, pet)
    if typ == "RanchingAnimalStatistic":
        animal = short(data.get("Animal"))
        current = float(_all_stat(ctx, data.get("Statistic")).get(animal, 0.0))
        target = float(data.get("Value") or 0)
        return current, target, current >= target, "%s 存活统计" % _display(
            next((a for a in OBJ.get("RanchingAnimal", []) if a["Id"] == animal), {}), animal)
    if typ in ("AstrologyMajorNodeUnlockCount", "AstrologyMinorNodeUnlockCount"):
        cid = short(data.get("Constellation"))
        node_type = "Major" if typ == "AstrologyMajorNodeUnlockCount" else "Minor"
        current = float(ctx["astro_counts"].get((cid, node_type), 0))
        target = float(data.get("Count") or 0)
        return current, target, current >= target, "%s %s 节点" % (
            cid, "Major" if node_type == "Major" else "Minor")
    if typ == "AstrologyEventStatistic":
        event = short(data.get("Event"))
        current = float(_all_stat(ctx, data.get("Statistic")).get(event, 0.0))
        target = float(data.get("Value") or 1)
        return current, target, current >= target, "观测 %s" % event
    if typ == "ValueStatistic":
        stat_name = short(data.get("Statistic"))
        if stat_name == "AstrologyTotalMajorNodesUnlocked":
            current = float(sum(v for (_, t), v in ctx["astro_counts"].items() if t == "Major"))
            label = "全部 Major 节点"
        elif stat_name == "AstrologyTotalMinorNodesUnlocked":
            current = float(sum(v for (_, t), v in ctx["astro_counts"].items() if t == "Minor"))
            label = "全部 Minor 节点"
        else:
            current = 0.0
            label = stat_name
        target = float(data.get("Value") or 0)
        return current, target, current >= target, label
    if typ == "SlayerMasterStatistic":
        master = short(data.get("Master"))
        current = float(_all_stat(ctx, data.get("Statistic")).get(master, 0.0))
        target = float(data.get("Value") or 0)
        return current, target, current >= target, "%s 任务完成数" % master
    if typ == "AgilityTechniqueLevel":
        technique = short(data.get("Technique"))
        current = float(ctx["agility_tech_levels"].get(technique, 1))
        target = float(data.get("Level") or 0)
        return current, target, current >= target, "%s 技巧等级" % technique
    if typ == "AgilityNumTechniquesLevel":
        target_level = int(data.get("Level") or 0)
        current = float(sum(
            1 for level in ctx["agility_tech_levels"].values()
            if level >= target_level
        ))
        target = float(data.get("NumTechniques") or 0)
        return current, target, current >= target, "达到 Lv%s 的技巧数" % target_level
    if typ == "AgilityCourseStatistic":
        course = short(data.get("Course"))
        current = float(ctx["agility_courses"].get(course, 0.0))
        target = float(data.get("Value") or 0)
        return current, target, current >= target, "完成 %s" % course
    if typ == "HuntingMaxLevelAnimals":
        level_req = int(data.get("Level") or 0)
        current = float(sum(
            1 for entry in ctx["hunting"]["entries"].values()
            if _hunting_level_from_xp(entry.get("xp", 0.0)) >= level_req
        ))
        target = float(data.get("Count") or 0)
        return current, target, current >= target, "达到 Lv%s 的动物数" % level_req
    if typ == "HuntingUniqueRareSpeciesFound":
        current = float(ctx["hunting"]["rare_found"])
        target = float(data.get("Count") or 0)
        return current, target, current >= target, "稀有物种发现数"
    if typ == "HuntingUniqueCollectablesFound":
        current = float(ctx["hunting"]["collectables_found"])
        target = float(data.get("Count") or 0)
        return current, target, current >= target, "收藏品发现数"
    if typ == "HuntingAnimalSpecies":
        species = short(data.get("Species"))
        current = float(_all_stat(ctx, data.get("Statistic")).get(species, 0.0))
        target = float(data.get("Value") or 0)
        return current, target, current >= target, "捕获物种 %s" % species
    return 0.0, 1.0, False, str(typ)


def _rank_info(skill):
    """按 PointPercentRequired 排序返回该技能的 MasteryGuildRank 列表。"""
    initiate_prefix = "Melee" if skill == "Attack" else skill
    rank_ids = {initiate_prefix + "Initiate"}
    for bonus in BONUSES:
        for req in bonus.get("Requirements") or []:
            if not (req.get("Type") or "").endswith("MasteryGuildRank"):
                continue
            data = req.get("Data") or {}
            comp = data.get("Component") or {}
            if short(comp.get("Entity")) == skill:
                rank_ids.add(short(data.get("Rank")))
    ranks = [RANKS[r] for r in rank_ids if r in RANKS]
    # 如果某技能没有 bonus（理论上不会），用连续区段兜底。
    if len(ranks) < 2:
        active = False
        ranks = []
        for rank in OBJ.get("MasteryGuildRank", []):
            rid = rank.get("Id") or ""
            if rid == skill + "Initiate":
                active = True
            elif active and rid.endswith("Initiate"):
                break
            if active:
                ranks.append(rank)
    ranks.sort(key=lambda r: float(r.get("PointPercentRequired") or 0))
    return ranks


def _rank_bonuses_for(skill):
    """{rank_id: [MasteryGuildBonus, ...]}，包含空奖励的阶级。"""
    ranks = _rank_info(skill)
    mapping = {r["Id"]: [] for r in ranks}
    for bonus in BONUSES:
        for req in bonus.get("Requirements") or []:
            if not (req.get("Type") or "").endswith("MasteryGuildRank"):
                continue
            data = req.get("Data") or {}
            comp = data.get("Component") or {}
            if short(comp.get("Entity")) == skill:
                rid = short(data.get("Rank"))
                if rid in mapping:
                    mapping[rid].append(bonus)
    return mapping


_BONUS_LABELS = {
    ("Experience", "PercentXPGained"): "经验",
    ("ArtisanAction", "FlatProductQuantity"): "产物数量",
    ("ArtisanAction", "DoublingChance"): "制作产量翻倍几率",
    ("ArtisanAction", "PreservationChance"): "制作材料保存几率",
    ("ArtisanAction", "PercentInterval"): "制作间隔",
    ("Character", "PercentCombatStatValue"): "战斗属性",
    ("Character", "PercentEvasionRating"): "闪避等级",
    ("Character", "PercentPowerRating"): "威力等级",
    ("Character", "PercentAccuracyRating"): "命中等级",
    ("Character", "PercentProtectionRating"): "保护等级",
    ("Character", "PercentMaxHit"): "最大伤害",
    ("Character", "MinHitBasedOnMaxHit"): "最小伤害",
    ("Character", "FlatCombatStatValue"): "战斗属性",
    ("CookingAction", "FlatProficiency"): "烹饪熟练度",
    ("RanchingAction", "DoublingChance"): "牧场产量翻倍几率",
    ("RanchingAction", "PercentMaintenanceInterval"): "牧场维护间隔",
    ("RanchingAction", "PercentFoodConsumptionInterval"): "牧场食物消耗间隔",
    ("RanchingAction", "PercentLifespanInterval"): "牧场动物寿命",
    ("HuntingAction", "FlatTrappingSuccessChance"): "狩猎捕获成功率",
    ("HuntingAction", "PercentSurveyInterval"): "狩猎调查间隔",
    ("HuntingAction", "PreservationChance"): "狩猎保存几率",
    ("HuntingAction", "DoublingChance"): "狩猎产量翻倍几率",
    ("ThievingAction", "FlatStealth"): "潜行",
    ("ThievingAction", "FlatFortune"): "幸运",
    ("ThievingAction", "PercentRareLootChance"): "稀有战利品几率",
    ("HerbloreAction", "DoublingChance"): "草药产量翻倍几率",
    ("HerbloreAction", "PreservationChance"): "草药保存几率",
    ("Agility", "SkipObstacleChance"): "跳过障碍几率",
    ("CombatFood", "FoodPreservationChance"): "食物保存几率",
    ("AmmoConsumption", "AmmoPreservationChance"): "弹药保存几率",
    ("MagicSpell", "RunePreservationChance"): "符文保存几率",
    ("Prayer", "CostPreservationChance"): "祈祷消耗保存几率",
    ("ItemBurying", "PercentReward"): "埋葬奖励",
    ("FiremakingAction", "DoublingChance"): "燃烧产量翻倍几率",
    ("FiremakingAction", "PreservationChance"): "燃烧保存几率",
    ("FarmingAction", "PercentProductQuantity"): "农作物产量",
    ("AstrologyAction", "PercentEventChance"): "占星事件几率",
    ("WoodcuttingAction", "DoubleDamageChance"): "双倍伤害几率",
    ("WoodcuttingAction", "InstantCutChance"): "立即砍伐几率",
    ("WoodcuttingAction", "PercentMaxHealth"): "树木最大生命",
    ("FishingAction", "DoublingChance"): "产量翻倍几率",
    ("FishingAction", "IncreasedSpecialProductChance"): "特殊产物几率",
    ("FishingAction", "FlatFishChance"): "钓鱼成功率",
    ("MiningAction", "DoublingChance"): "产量翻倍几率",
    ("MiningAction", "PercentIncreaseRockBreakChance"): "破岩几率",
}


def _fmt_signed(value):
    return ("+%s" % _fmt_number(value)) if value >= 0 else _fmt_number(value)


def _bonus_mod_text(mod):
    name = mod.get("name") or "?"
    if name == "FlatOnHitItemQuantity" and mod.get("item"):
        return "命中时 %s 掉落数量 %s" % (
            _item_name(mod["item"]), _fmt_signed(mod["value"]))
    label = _BONUS_LABELS.get((mod.get("type"), name), name)
    if name.startswith("Percent") or "Chance" in name or name == "MinHitBasedOnMaxHit":
        return "%s %s" % (label, _fmt_pct(mod["value"]))
    return "%s %s" % (label, _fmt_signed(mod["value"]))


def _rank_bonus_texts(skill):
    mapping = _rank_bonuses_for(skill)
    out = {}
    for rank in _rank_info(skill):
        texts = []
        for bonus in mapping.get(rank["Id"], []):
            custom = bonus.get("CustomDescription")
            if custom:
                custom = _translate_custom(custom)
                texts.append(custom)
            mods = _collect_mods(bonus)
            for mod in mods:
                texts.append(_bonus_mod_text(mod))
        # 单一描述/单一效果去重并保持顺序。
        clean = []
        for text in texts:
            if text and text not in clean:
                clean.append(text)
        if not clean:
            clean = ["起始节点"] if float(rank.get("PointPercentRequired") or 0) == 0 else ["后续开放"]
        out[rank["Id"]] = clean
    return out


# ---------------------------------------------------------------------------
# 加成来源
# ---------------------------------------------------------------------------

def _collect_mods(obj):
    out = []

    def walk(value):
        if isinstance(value, dict):
            stat = value.get("Stat")
            if isinstance(stat, dict) and "StatsType" in stat and "Name" in stat:
                stype = short(stat.get("StatsType"))
                lc = value.get("LocalContext") or {}
                comp = lc.get("Component") or {}
                out.append({
                    "type": stype,
                    "name": stat.get("Name"),
                    "value": float(value.get("Value") or 0),
                    "entity": short(comp.get("Entity")),
                    "component": short(comp.get("Component")),
                    "recipe": short(lc.get("Recipe")),
                    "recipe_type": short(lc.get("RecipeType")),
                    "category": short(lc.get("Category")),
                    "item": short(lc.get("Item")),
                    "location": short(lc.get("Location")),
                    "subcategory": short(lc.get("Subcategory")),
                    "animal": short(lc.get("Animal")),
                    "tool": short(lc.get("Tool")),
                    "trap_type": short(lc.get("TrapType")),
                    "effect": short(lc.get("Effect")),
                    "combat_stat": short(lc.get("CombatStat")),
                    "combat_style": short(lc.get("CombatStyle")),
                    "attack_stance": short(lc.get("AttackStance")),
                    "damage_type": short(lc.get("DamageType")),
                    "element": short(lc.get("Element")),
                    "product": short(lc.get("Product")),
                })
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(obj)
    return out


def _set_bonus_mods(equipped):
    out = []
    for set_bonus in SET_BONUSES:
        set_items = [short(i) for i in (set_bonus.get("Items") or [])]
        count = len(set(set_items) & equipped)
        if count <= 0:
            continue
        for entry in set_bonus.get("Bonuses") or []:
            if count < int(entry.get("ItemCount") or 1):
                continue
            out.extend(_collect_mods(entry.get("Modifiers") or {}))
    return out


def _build_static_mods(owned, equipped, pets, astro):
    """当前装备/商店/宠物/占星/装备套装的固定加成。"""
    mods = []
    for item_id in sorted(equipped):
        item = ITEMS.get(item_id)
        if item:
            mods.extend(_collect_mods(item))
    for purchase in sorted(owned):
        obj = SHOP.get(purchase)
        if obj:
            mods.extend(_collect_mods(obj))
    for pet_id in sorted(pets):
        obj = PETS.get(pet_id)
        if obj:
            mods.extend(_collect_mods(obj))
    for node_id in sorted(astro):
        obj = ASTRO.get(node_id)
        if obj:
            mods.extend(_collect_mods(obj))
    mods.extend(_set_bonus_mods(equipped))
    return mods


def _rank_mods(skill, rank_idx):
    mapping = _rank_bonuses_for(skill)
    ranks = _rank_info(skill)
    mods = []
    for rank in ranks[:rank_idx + 1]:
        for bonus in mapping.get(rank["Id"], []):
            mods.extend(_collect_mods(bonus))
    return mods


def _mod_applies(mod, action_type, skill, recipe=None, item=None):
    if mod["type"] != action_type:
        return False
    if mod.get("entity") and mod["entity"] != skill:
        return False
    if recipe is not None:
        rid = recipe.get("Id")
        cat = short(recipe.get("Category"))
        loc = short(recipe.get("Location"))
        if mod.get("recipe") and mod["recipe"] != rid:
            return False
        if mod.get("category") and mod["category"] != cat:
            return False
        if mod.get("location") and mod["location"] != loc:
            return False
    else:
        if mod.get("recipe") or mod.get("category") or mod.get("location"):
            return False
    if item is not None:
        if mod.get("item") and mod["item"] != item:
            return False
    elif mod.get("item"):
        return False
    return True


def _stat_sum(mods, action_type, skill, stat, recipe=None, item=None):
    total = 0.0
    for mod in mods:
        if mod["name"] != stat:
            continue
        if _mod_applies(mod, action_type, skill, recipe, item):
            total += mod["value"]
    return total


def _xp_sum(mods, skill):
    total = 0.0
    for mod in mods:
        if mod["type"] != "Experience" or mod["name"] != "PercentXPGained":
            continue
        entity = mod.get("entity")
        if entity and entity != skill:
            continue
        total += mod["value"]
    return total


def _source_counts(owned, equipped, pets, astro):
    return {
        "equipment": len(equipped),
        "shop": len(owned),
        "pets": len(pets),
        "astrology_nodes": len(astro),
    }


# ---------------------------------------------------------------------------
# 任务组
# ---------------------------------------------------------------------------

GROUP_FIELDS = ("key", "kind", "target", "label", "tasks", "current")


def _task_info(task):
    goal = task.get("Goal")
    cond = task.get("ConditionGoal")
    source = goal or cond
    if not source:
        return None
    typ = short(source.get("Type"))
    data = source.get("Data") or {}
    return goal is not None, typ, data


def _condition_value(skill, typ, data, item_stats, level, pets):
    if typ == "ItemStatistic":
        return float(item_stats.get(short(data.get("Item")), 0.0))
    if typ == "Level":
        return float(level)
    if typ == "PetUnlocked":
        return 1.0 if short(data.get("Pet")) in pets else 0.0
    return 0.0


def _condition_done(skill, typ, data, item_stats, level, pets):
    if typ == "ItemStatistic":
        return item_stats.get(short(data.get("Item")), 0.0) >= float(data.get("Value") or 0)
    if typ == "Level":
        return level >= int(data.get("Level") or 0)
    if typ == "PetUnlocked":
        return short(data.get("Pet")) in pets
    return False


def _task_group_key(skill, has_goal, typ, data, task):
    if typ in ("WoodcuttingCutTree", "FishingFishRecipe", "MiningMineRock"):
        recipe = short(data.get("Recipe"))
        kind = {
            "WoodcuttingCutTree": "cut",
            "FishingFishRecipe": "fish",
            "MiningMineRock": "mine",
        }[typ]
        return (kind, recipe), kind, recipe
    if typ == "WoodcuttingDamageTree":
        return ("damage", None), "damage", None
    if typ == "WoodcuttingInstantCut":
        return ("instant", None), "instant", None
    if typ == "MiningEarlyBreak":
        return ("early", None), "early", None
    if typ == "ActionGainItemValue":
        return ("value", None), "value", None
    if typ == "Level":
        return ("level", None), "level", None
    if typ == "ItemStatistic":
        item = short(data.get("Item"))
        return ("item", item), "item", item
    if typ == "PetUnlocked":
        pet = short(data.get("Pet"))
        return ("pet", pet), "pet", pet
    return None


def _task_threshold(typ, data):
    if typ == "Level":
        return float(data.get("Level") or 0)
    if typ == "ItemStatistic":
        return float(data.get("Value") or 0)
    if typ == "PetUnlocked":
        return 1.0
    return float(data.get("MaxProgress") or 0)


def _action_group_label(skill, kind, recipe_id):
    if skill == "Woodcutting" and kind == "cut":
        return _display(next((r for r in OBJ.get("WoodcuttingRecipe", []) if r["Id"] == recipe_id), {}), recipe_id)
    if skill == "Fishing" and kind == "fish":
        return _display(next((r for r in OBJ.get("FishingRecipe", []) if r["Id"] == recipe_id), {}), recipe_id)
    if skill == "Mining" and kind == "mine":
        return _display(next((r for r in OBJ.get("MiningRecipe", []) if r["Id"] == recipe_id), {}), recipe_id)
    return _display({}, recipe_id)


def _group_label(skill, kind, target):
    if kind in ("cut", "fish", "mine"):
        return _action_group_label(skill, kind, target)
    if kind == "item":
        return _item_name(target)
    if kind == "level":
        return "技能等级"
    if kind == "damage":
        return "%s 总伤害" % skill
    if kind == "instant":
        return "立即砍伐"
    if kind == "early":
        return "提前破岩"
    if kind == "value":
        return "%s 行动物品价值" % skill
    if kind == "pet":
        return "宠物 %s" % _display(PETS.get(target) or {}, target)
    return str(kind)


def _group_rate_key(kind, target):
    if kind in ("cut", "fish", "mine"):
        return "%s:%s" % (kind, target)
    if kind == "item":
        return "item:%s" % target
    if kind == "pet":
        return "pet:%s" % target
    if kind == "level":
        return None
    return kind


def _task_label(skill, group, task, typ, data, threshold):
    kind = group["kind"]
    label = group["label"]
    if kind in ("cut", "fish", "mine"):
        verb = {"cut": "砍伐", "fish": "钓获", "mine": "开采"}[kind]
        return "%s · %s %s" % (label, verb, _fmt_number(threshold))
    if kind == "item":
        return "%s 累计获得 %s" % (label, _fmt_number(threshold))
    if kind == "level":
        return "达到 Lv %s" % _fmt_number(threshold)
    if kind == "damage":
        return "%s 累计造成 %s 伤害" % (label, _fmt_number(threshold))
    if kind == "instant":
        return "累计立即砍伐 %s 次" % _fmt_number(threshold)
    if kind == "early":
        return "累计提前破岩 %s 次" % _fmt_number(threshold)
    if kind == "value":
        return "%s 达到 %s" % (label, _fmt_number(threshold))
    if kind == "pet":
        return "解锁%s" % label
    return "%s %s" % (label, _fmt_number(threshold))


def _build_groups(skill, component, level, item_stats, pets):
    groups = {}
    active_ids = component.get("tasks") or {}
    total_points = 0
    completed_points = 0
    for task_id, raw in active_ids.items():
        task = MASTERY_TASKS.get(task_id)
        if not task or not task_id.startswith(skill):
            continue
        info = _task_info(task)
        if not info:
            continue
        has_goal, typ, data = info
        group_info = _task_group_key(skill, has_goal, typ, data, task)
        if not group_info:
            continue
        key, kind, target = group_info
        threshold = _task_threshold(typ, data)
        category = short(task.get("Category"))
        points = int((CATEGORIES.get(category) or {}).get("BasePoints") or 1)
        saved = _parse_task_region(raw)
        saved_progress = saved[2]
        if has_goal:
            done = bool(saved[3])
        else:
            done = _condition_done(skill, typ, data, item_stats, level, pets)
        task_entry = {
            "id": task_id,
            "points": points,
            "threshold": float(threshold),
            "category": category,
            "completed": done,
            "label": None,
            "typ": typ,
        }
        total_points += points
        group = groups.get(key)
        if not group:
            group = {
                "key": key,
                "kind": kind,
                "target": target,
                "label": _group_label(skill, kind, target),
                "rate_key": _group_rate_key(kind, target),
                "tasks": [],
                "current": 0.0,
                "saved_progress": [],
            }
            groups[key] = group
        group["tasks"].append(task_entry)
        if saved_progress is not None:
            group["saved_progress"].append(float(saved_progress))
    # 当前进度
    for (kind, target), group in list(groups.items()):
        if kind == "level":
            current = float(level)
        elif kind == "item":
            current = float(item_stats.get(target, 0.0))
        elif kind == "pet":
            current = 1.0 if target in pets else 0.0
        else:
            current = max(group["saved_progress"] or [0.0])
        group["current"] = max(0.0, float(current))
        # 给任务补标签；同时把已越过阈值的任务视为完成（存档更新前可能发生）。
        for task in group["tasks"]:
            task["label"] = _task_label(skill, group, task, task["typ"],
                                       (MASTERY_TASKS[task["id"]].get("Goal")
                                        or MASTERY_TASKS[task["id"]].get("ConditionGoal") or {}).get("Data") or {},
                                       task["threshold"])
            if group["current"] >= task["threshold"]:
                task["completed"] = True
            if task["completed"]:
                completed_points += task["points"]

    # 给仍为空标签的任务补全（例如 Level / ItemStatistic 已在上方处理）。
    for group in groups.values():
        for task in group["tasks"]:
            if not task["label"]:
                task["label"] = "%s %s" % (group["label"], _fmt_number(task["threshold"]))
    return groups, total_points, completed_points


# ---------------------------------------------------------------------------
# 动作与速率
# ---------------------------------------------------------------------------

def _requirements_for_recipe(skill, recipe, equipped, owned, agility_stats, astro_events):
    reqs = list(recipe.get("Requirements") or [])
    if skill == "Woodcutting" and recipe.get("Level") is not None:
        reqs.append({
            "Type": "MelvorBase:Level",
            "Data": {"Level": int(recipe.get("Level") or 1)},
        })
    if skill == "Fishing":
        loc = next((x for x in OBJ.get("FishingLocation", []) if x["Id"] == short(recipe.get("Location"))), None)
        if loc:
            reqs.extend(loc.get("Requirements") or [])
    level_req = 1
    # 任务/剧情临时动作（例如 Damaged Fortress Wall）不属于稳定的专精收益路线。
    other_ok = short(recipe.get("Category")) != "Quests"
    for req in reqs:
        typ = short(req.get("Type"))
        data = req.get("Data") or {}
        if typ == "Level":
            level_req = max(level_req, int(data.get("Level") or 1))
        elif typ == "ToolbeltItemEquipped":
            item = short(data.get("Item"))
            if item not in equipped:
                other_ok = False
        elif typ == "ShopPurchase":
            # 商店升级为当前是否已购；不模拟未来购买。
            if short(data.get("ShopPurchase")) not in owned:
                other_ok = False
        elif typ in ("AgilityCourseStatistic", "AstrologyEventStatistic"):
            if typ == "AgilityCourseStatistic":
                course = short(data.get("Course"))
                ok = agility_stats.get(course, 0.0) >= float(data.get("Value") or 1)
            else:
                event = short(data.get("Event"))
                ok = astro_events.get(event, 0.0) >= float(data.get("Value") or 1)
            if not ok:
                other_ok = False
        else:
            other_ok = False
    return level_req, other_ok


def _actions_for_skill(skill, equipped, owned, agility_stats, astro_events):
    out = []
    recipes = OBJ.get(SKILL_RECIPE_TYPES[skill], [])
    for recipe in recipes:
        level_req, other_ok = _requirements_for_recipe(
            skill, recipe, equipped, owned, agility_stats, astro_events)
        out.append({
            "id": recipe["Id"],
            "name": _display(recipe, recipe["Id"]),
            "kind": {"Woodcutting": "cut", "Fishing": "fish", "Mining": "mine"}[skill],
            "recipe": recipe,
            "required_level": level_req,
            "other_ok": other_ok,
        })
    out.sort(key=lambda a: (a["required_level"], a["name"]))
    return out


def _fishing_interval(recipe, mods, skill):
    action_type = SKILL_ACTION_TYPES[skill]
    base_min = float(recipe.get("BaseMinInterval") or 0)
    base_max = float(recipe.get("BaseMaxInterval") or base_min)
    lo = math.floor((
        base_min + _stat_sum(mods, action_type, skill, "FlatMinInterval", recipe)
    ) * (1 + _stat_sum(mods, action_type, skill, "PercentMinInterval", recipe)))
    hi = math.floor((
        base_max + _stat_sum(mods, action_type, skill, "FlatMaxInterval", recipe)
    ) * (1 + _stat_sum(mods, action_type, skill, "PercentMaxInterval", recipe)))
    hi = max(hi, lo)
    return max(0.001, (lo + hi) / 2000.0)


def _xp_mult(mods, skill):
    return max(0.0, 1.0 + _xp_sum(mods, skill))


def _chance_quantity(base_chance, base_qty, mods, action_type, skill, recipe, item, window, stat_flat, stat_pct, stat_qty):
    flat = _stat_sum(mods, action_type, skill, stat_flat, recipe, item)
    pct = _stat_sum(mods, action_type, skill, stat_pct, recipe, item)
    qty_flat = _stat_sum(mods, action_type, skill, stat_qty, recipe, item) if stat_qty else 0.0
    chance = max(0.0, (float(base_chance) + flat) * (1.0 + pct))
    qty = max(0.0, float(base_qty) + qty_flat)
    return chance, qty


def _woodcut_expectation(hp, instant, weak, double, max_hp):
    """期望命中次数、造成伤害、立即砍伐次数（每次树木被伐倒）。"""
    memo = {}

    def rec(h):
        if h <= 0:
            return 0.0, 0.0, 0.0
        if h in memo:
            return memo[h]
        if h <= 1:
            memo[h] = (1.0, 1.0, 0.0)
            return memo[h]
        hits = 0.0
        damage = 0.0
        inst = 0.0
        # 立即砍伐
        if instant > 1e-15:
            hits += instant
            damage += instant * h
            inst += instant
        remain = 1.0 - instant
        if remain > 0:
            # 弱点
            weak_damage = 3 + int(0.1 * max_hp)
            for is_weak, prob in ((False, 1.0 - weak), (True, weak)):
                if prob <= 0:
                    continue
                base_damage = weak_damage if is_weak else 1
                for is_double, dprob in ((False, 1.0 - double), (True, double)):
                    if dprob <= 0:
                        continue
                    dealt = base_damage * (2 if is_double else 1)
                    nh = max(0, h - dealt)
                    h2, d2, i2 = rec(nh)
                    weight = remain * prob * dprob
                    hits += weight * (1.0 + h2)
                    damage += weight * (dealt + d2)
                    inst += weight * i2
        memo[h] = (hits, damage, inst)
        return memo[h]

    return rec(max(1, int(hp)))


def _woodcut_profile(action, mods, groups, skill):
    recipe = action["recipe"]
    action_type = SKILL_ACTION_TYPES[skill]
    interval = max(0.001, math.floor((
        float(recipe.get("BaseInterval") or 1000)
        + _stat_sum(mods, action_type, skill, "FlatInterval", recipe)
    ) * (1.0 + _stat_sum(mods, action_type, skill, "PercentInterval", recipe))) / 1000.0)
    max_hp = max(1, math.ceil((
        float(recipe.get("BaseMaxHealth") or 1)
        + _stat_sum(mods, action_type, skill, "FlatMaxHealth", recipe)
    ) * (1.0 + _stat_sum(mods, action_type, skill, "PercentMaxHealth", recipe))))
    instant = _clamp(_stat_sum(mods, action_type, skill, "InstantCutChance", recipe))
    double = _clamp(_stat_sum(mods, action_type, skill, "DoubleDamageChance", recipe))
    weak = _clamp(_stat_sum(mods, action_type, skill, "WeakSpotChance", recipe))
    e_hits, e_damage, e_instant = _woodcut_expectation(max_hp, instant, weak, double, max_hp)
    cut_rate = 1.0 / max(1e-9, e_hits * interval)
    hit_rate = 1.0 / interval
    instant_rate = e_instant * cut_rate
    damage_rate = e_damage * cut_rate
    xp_rate = float(recipe.get("BaseExperience") or 0) * _xp_mult(mods, skill) * cut_rate
    doubling = _clamp(_stat_sum(mods, action_type, skill, "DoublingChance", recipe))
    item_rates = collections.defaultdict(float)

    product = recipe.get("Product") or {}
    if product.get("Item"):
        item_id = short(product["Item"])
        qty = max(0.0, float(product.get("Quantity") or 1)
                  + _stat_sum(mods, action_type, skill, "FlatProductQuantity", recipe, item_id))
        item_rates[item_id] += cut_rate * qty * (1.0 + doubling)

    for field_name, per_cut in (("RandomProductsPerHit", False), ("RandomProductsPerCut", True)):
        for entry in recipe.get(field_name) or []:
            item_id = short(entry.get("Item"))
            if not item_id:
                continue
            if per_cut:
                chance_mods = ("FlatOnCutItemChance", "PercentOnCutItemChance", "FlatOnCutItemQuantity")
            else:
                chance_mods = ("FlatOnHitItemChance", "PercentOnHitItemChance", "FlatOnHitItemQuantity")
            chance, qty = _chance_quantity(
                entry.get("Chance") or 0, entry.get("Quantity") or 1,
                mods, action_type, skill, recipe, item_id,
                None, chance_mods[0], chance_mods[1], chance_mods[2])
            rate_base = cut_rate if per_cut else hit_rate
            item_rates[item_id] += rate_base * chance * qty * (1.0 + doubling)

    rates = {
        "cut:" + recipe["Id"]: cut_rate,
        "damage": damage_rate,
        "instant": instant_rate,
    }
    for item_id, rate in item_rates.items():
        rates["item:" + item_id] = rate
    rates["value"] = sum(rate * _item_price(item_id) for item_id, rate in item_rates.items())
    return {
        "id": action["id"], "name": action["name"], "kind": "cut",
        "rates": rates, "xp_rate": xp_rate, "interval": interval,
    }


def _fishing_profile(action, mods, groups, skill):
    recipe = action["recipe"]
    action_type = SKILL_ACTION_TYPES[skill]
    interval = _fishing_interval(recipe, mods, skill)
    fish_chance = _clamp(float(recipe.get("FishChance") or 0)
                          + _stat_sum(mods, action_type, skill, "FlatFishChance", recipe))
    reroll = _clamp(_stat_sum(mods, action_type, skill, "JunkRerollChance", recipe))
    fish_chance = 1.0 - (1.0 - fish_chance) * (1.0 - reroll)
    doubling = _clamp(_stat_sum(mods, action_type, skill, "DoublingChance", recipe))
    special_mod = _stat_sum(mods, action_type, skill, "IncreasedSpecialProductChance", recipe)
    second_special = _clamp(_stat_sum(mods, action_type, skill, "SecondSpecialItemChance", recipe))
    xp_rate = float(recipe.get("BaseExperience") or 0) * _xp_mult(mods, skill) / interval
    item_rates = collections.defaultdict(float)
    value_rate = 0.0

    random_products = recipe.get("RandomProducts") or []
    total_weight = sum(float(p.get("Weight") or 0) for p in random_products)
    if fish_chance > 0 and random_products and total_weight > 0:
        for prod in random_products:
            item_id = short(prod.get("Item"))
            if not item_id:
                continue
            p = float(prod.get("Weight") or 0) / total_weight
            qty = (float(prod.get("MinQuantity") or 1) + float(prod.get("MaxQuantity") or 1)) / 2.0
            rate = fish_chance * p * qty * (1.0 + doubling) / interval
            item_rates[item_id] += rate
            value_rate += rate * _item_price(item_id)

    specials = recipe.get("SpecialProducts") or []
    for prod in specials:
        item_id = short(prod.get("Item"))
        if not item_id:
            continue
        chance = _clamp(float(prod.get("Chance") or 0) * (1.0 + special_mod))
        qty = float(prod.get("Quantity") or 1)
        rate = chance * qty * (1.0 + doubling) * (1.0 + second_special) / interval
        item_rates[item_id] += rate
        value_rate += rate * _item_price(item_id)

    # 未上鱼时的垃圾物品通常价值极低；只有转换为 GP 的垃圾不计入物品产值。
    junk_item = short(recipe.get("JunkItem"))
    junk_chance = max(0.0, 1.0 - fish_chance)
    if junk_item and junk_chance > 0:
        junk_rate = junk_chance * (1.0 + doubling) / interval
        junk_to_gp = _stat_sum(mods, action_type, skill, "JunkToGP", recipe)
        if junk_to_gp <= 0:
            value_rate += junk_rate * _item_price(junk_item)

    rates = {"fish:" + recipe["Id"]: fish_chance / interval, "value": value_rate}
    for item_id, rate in item_rates.items():
        rates["item:" + item_id] = rate
    return {
        "id": action["id"], "name": action["name"], "kind": "fish",
        "rates": rates, "xp_rate": xp_rate, "interval": interval,
    }


def _mining_profile(action, mods, groups, skill):
    recipe = action["recipe"]
    action_type = SKILL_ACTION_TYPES[skill]
    interval = max(0.001, math.floor((
        float(recipe.get("BaseInterval") or 1500)
        + _stat_sum(mods, action_type, skill, "FlatInterval", recipe)
    ) * (1.0 + _stat_sum(mods, action_type, skill, "PercentInterval", recipe))) / 1000.0)
    pct_break = _stat_sum(mods, action_type, skill, "PercentIncreaseRockBreakChance", recipe)
    p = _clamp(float(recipe.get("BaseProductChance") or 0) * (1.0 + pct_break))
    min_prospect = max(0.0, min(0.9999, _stat_sum(mods, action_type, skill, "FlatMinimumProspecting", recipe)))
    if p <= 0:
        expected_hits = float("inf")
        break_rate = 0.0
        early_prob = 0.0
    else:
        k = max(1, math.ceil((0.9999 - min_prospect) / p))
        expected_hits = sum((1.0 - p) ** j for j in range(k))
        break_rate = 1.0 / max(1e-9, expected_hits * interval)
        early_prob = 1.0 - (1.0 - p) ** k
    early_rate = break_rate * early_prob
    shatter = _clamp(_stat_sum(mods, action_type, skill, "ShatterChance", recipe))
    xp_per_break = float(recipe.get("BaseExperience") or 0) * _xp_mult(mods, skill) * (1.0 + shatter)
    xp_rate = xp_per_break * break_rate
    doubling = _clamp(_stat_sum(mods, action_type, skill, "DoublingChance", recipe))
    add_qty = _clamp(_stat_sum(mods, action_type, skill, "AdditionalProductQuantityChance", recipe))
    hit_rate = 1.0 / interval
    item_rates = collections.defaultdict(float)
    value_rate = 0.0

    product = recipe.get("Product") or {}
    item_id = short(product.get("Item"))
    if item_id and break_rate > 0:
        qty = max(0.0, float(product.get("Quantity") or 1)
                  + _stat_sum(mods, action_type, skill, "FlatProductQuantity", recipe, item_id))
        qty = (qty + add_qty) * (1.0 + doubling) * (1.0 + 2.0 * shatter)
        item_rates[item_id] += break_rate * qty
        value_rate += break_rate * qty * _item_price(item_id)

    for entry in recipe.get("RandomProductsPerHit") or []:
        item_id = short(entry.get("Item"))
        if not item_id:
            continue
        chance, qty = _chance_quantity(
            entry.get("Chance") or 0, entry.get("Quantity") or 1, mods,
            action_type, skill, recipe, item_id, None,
            "FlatOnHitItemChance", "PercentOnHitItemChance", "FlatOnHitItemQuantity")
        rate = hit_rate * chance * qty * (1.0 + doubling)
        item_rates[item_id] += rate
        value_rate += rate * _item_price(item_id)

    # 石头/精华类 on-hit 产出按当前已解锁物品近似；目前只影响估值，不影响节点任务。
    # 如需更精确可在后续版本接入 MiningEntityConfig 的 StoneItems / EssenceItems。

    rates = {
        "mine:" + recipe["Id"]: break_rate,
        "early": early_rate,
        "value": value_rate,
    }
    for item_id, rate in item_rates.items():
        rates["item:" + item_id] = rate
    return {
        "id": action["id"], "name": action["name"], "kind": "mine",
        "rates": rates, "xp_rate": xp_rate, "interval": interval,
    }


def _profile_for_skill(skill, action, mods, groups):
    if skill == "Woodcutting":
        profile = _woodcut_profile(action, mods, groups, skill)
    elif skill == "Fishing":
        profile = _fishing_profile(action, mods, groups, skill)
    elif skill == "Mining":
        profile = _mining_profile(action, mods, groups, skill)
    else:
        raise ValueError(skill)
    pet = _skill_pet(skill)
    scale = PET_TRIGGER_SCALE.get(pet)
    if pet and scale:
        profile["rates"]["pet:" + pet] = profile["xp_rate"] / scale
    return profile


# ---------------------------------------------------------------------------
# 规划
# ---------------------------------------------------------------------------

def _next_unlock_level(actions, level, cap=99):
    levels = sorted({
        int(a["required_level"]) for a in actions
        if a.get("other_ok") and int(a["required_level"]) > level <= cap
    })
    return levels[0] if levels else None


def _simulate(skill, groups, actions, static_mods, xp, level, current_rank_idx,
              rank_targets, total_points):
    """事件贪心模拟：每次选择“下一个任务阈值”点数/时间最高的动作。

    动作推进过程中会同时推进所有相关任务组；若下一次升级会解锁新动作，
    则只推进到解锁等级后重新评估。
    """
    points = _sum_points(groups)
    current_rank = current_rank_idx
    route = []
    cumulative_seconds = 0.0
    while points < total_points:
        current_mods = list(static_mods)
        if current_rank >= 0:
            current_mods.extend(_rank_mods(skill, current_rank))
        available = [
            a for a in actions
            if a.get("other_ok") and level >= int(a["required_level"])
        ]
        if not available:
            break

        # 先为每个动作找出“下一个任务事件”，按点数/时间评分。
        candidates = []
        for action in available:
            profile = _profile_for_skill(skill, action, current_mods, groups)
            next_event = None
            for key, group in groups.items():
                nxt = None
                for task in sorted(group["tasks"], key=lambda t: t["threshold"]):
                    if not task["completed"] and task["threshold"] > group["current"] + 1e-12:
                        nxt = task
                        break
                if nxt is None:
                    continue
                if group["kind"] == "level":
                    rate = profile["xp_rate"]
                    if rate <= 0:
                        continue
                    dt = max(0.0, (xp_for_level(nxt["threshold"]) - xp) / rate)
                else:
                    rate = profile["rates"].get(group.get("rate_key"), 0.0)
                    if rate <= 0:
                        continue
                    dt = max(0.0, (nxt["threshold"] - group["current"]) / rate)
                if next_event is None or dt < next_event:
                    next_event = dt
            if next_event is None or next_event <= 0:
                continue
            gain = _event_gain(profile, groups, level, xp, next_event)
            if gain <= 0:
                continue
            candidates.append((gain / next_event, gain, -next_event, profile, next_event))
        if not candidates:
            break
        candidates.sort(key=lambda x: x[:3], reverse=True)
        _, _gain, _, profile, event_dt = candidates[0]

        # 若中途升级会解锁动作，推进到解锁点即可，随后立即重新评估。
        unlock_level = _next_unlock_level(actions, level)
        dt = event_dt
        if unlock_level is not None and profile["xp_rate"] > 0:
            need = xp_for_level(unlock_level) - xp
            if need > 0:
                dt = min(dt, need / profile["xp_rate"])
        if dt <= 0:
            before = points
            _mark_completed(groups, level)
            points = _sum_points(groups)
            if points == before:
                break
            continue

        before_level = level
        xp += profile["xp_rate"] * dt
        level = min(99, level_for_xp(xp))
        for key, group in groups.items():
            if group["kind"] == "level":
                continue
            rate = profile["rates"].get(group.get("rate_key"), 0.0)
            if rate > 0:
                group["current"] += rate * dt
        new_tasks = _mark_completed(groups, level)
        points = _sum_points(groups)
        cumulative_seconds += dt
        # 阶级提升
        while current_rank + 1 < len(rank_targets) and points >= rank_targets[current_rank + 1]:
            current_rank += 1
        if new_tasks or level != before_level:
            route.append({
                "action": profile["name"],
                "kind": profile["kind"],
                "seconds": dt,
                "tasks": new_tasks,
                "points": sum(t["points"] for t in new_tasks),
                "cum_points": points,
                "cum_seconds": cumulative_seconds,
                "level": level,
                "level_up": level != before_level,
            })
        if points >= total_points:
            break
    return route, points


def _sum_points(groups):
    return sum(t["points"] for g in groups.values() for t in g["tasks"] if t["completed"])


def _mark_completed(groups, level):
    out = []
    for group in groups.values():
        if group["kind"] == "level":
            group["current"] = max(group["current"], float(level))
        for task in group["tasks"]:
            if not task["completed"] and group["current"] >= task["threshold"]:
                task["completed"] = True
                out.append({
                    "id": task["id"],
                    "label": task["label"],
                    "points": task["points"],
                })
    return out


def _event_gain(profile, groups, level, xp, dt):
    total = 0
    for key, group in groups.items():
        if group["kind"] == "level":
            nl = min(99, level_for_xp(xp + profile["xp_rate"] * dt))
            for task in group["tasks"]:
                if not task["completed"] and task["threshold"] <= nl + 1e-9:
                    total += task["points"]
            continue
        rate = profile["rates"].get(group.get("rate_key"), 0.0)
        if rate <= 0:
            continue
        cur = group["current"] + rate * dt
        for task in group["tasks"]:
            if not task["completed"] and task["threshold"] <= cur + 1e-9:
                total += task["points"]
    return total


def _build_nodes(skill, total_points, current_points, end_states):
    ranks = _rank_info(skill)
    bonus_texts = _rank_bonus_texts(skill)
    nodes = []
    current_rank_idx = -1
    targets = []
    for rank in ranks:
        target = int(math.ceil(total_points * float(rank.get("PointPercentRequired") or 0)))
        targets.append(target)
        if current_points >= target:
            current_rank_idx = len(nodes)
        nodes.append({
            "rank_id": rank["Id"],
            "name": rank.get("DisplayName") or rank["Id"],
            "percent": float(rank.get("PointPercentRequired") or 0),
            "target_points": target,
            "bonus": bonus_texts.get(rank["Id"], []),
            "reached_now": current_points >= target,
            "end_event": 0 if current_points >= target else None,
            "seconds": 0.0 if current_points >= target else None,
            "is_current": False,
            "is_next": False,
            "error": None,
        })
    # 模拟过程记录 end_event = 路线事件数（前缀长度）。
    for i, node in enumerate(nodes):
        if node["reached_now"]:
            continue
        state = end_states.get(node["target_points"])
        if state is not None:
            node["end_event"] = state["end_event"]
            node["seconds"] = state["seconds"]
        elif i > current_rank_idx:
            node["error"] = "当前配置下没有足够的可推进任务到达该节点"
    if current_rank_idx >= 0:
        nodes[current_rank_idx]["is_current"] = True
        if current_rank_idx + 1 < len(nodes):
            nodes[current_rank_idx + 1]["is_next"] = True
    elif nodes:
        nodes[0]["is_next"] = True
    return nodes, current_rank_idx


def build_skill_plan(data, skill, component, skills, owned, astro):
    rank_list = _rank_info(skill)
    level = int(skills.get(skill, (0.0, 1))[1])
    xp = float(skills.get(skill, (0.0, 1))[0])
    item_stats = parse_stat_dict(data, skill + "ItemGained")
    pets = _parse_skill_pets(data, skill, (component or {}).get("pos", 0))
    agility_stats = parse_stat_dict(data, "AgilityCourseCompleted")
    astro_events = parse_stat_dict(data, "AstrologyTimesEventObserved")
    groups, total_points, current_points = _build_groups(
        skill, component or {"tasks": {}}, level, item_stats, pets
    )

    # 当前节点/阶级
    rank_thresholds = [
        int(math.ceil(total_points * float(r.get("PointPercentRequired") or 0)))
        for r in rank_list
    ]
    current_rank_idx = -1
    for i, target in enumerate(rank_thresholds):
        if current_points >= target:
            current_rank_idx = i

    # 当前装备/商店/宠物/占星/套装
    equipped = _parse_equipped(data, skill)
    static_mods = _build_static_mods(owned, equipped, pets, astro)
    actions = _actions_for_skill(skill, equipped, owned, agility_stats, astro_events)

    # 当前节点所需任务是否已经完整（不再推进）
    max_rank_target = rank_thresholds[-1] if rank_thresholds else 0
    route = []
    final_points = current_points
    if current_points < max_rank_target:
        route, final_points = _simulate(
            skill, groups, actions, static_mods, xp, level,
            current_rank_idx, rank_thresholds, total_points
        )

    # 用路线重建节点状态。
    # _build_nodes 需要 end_states；先把路线中的累计点与时间映射到各节点。
    end_states = {}
    for index, event in enumerate(route, start=1):
        for rank, target in zip(rank_list, rank_thresholds):
            if target <= event["cum_points"] and target not in end_states:
                end_states[target] = {
                    "end_event": index,
                    "seconds": event["cum_seconds"],
                }
    nodes, current_rank_idx2 = _build_nodes(
        skill, total_points, current_points, end_states
    )
    # 当前阶级（按点数，而不是只按已到达节点；理论上一致）。
    current_rank_idx = current_rank_idx2
    # 清理 route 中尚未标记 level/points 的字段。
    for index, event in enumerate(route, start=1):
        event["index"] = index
    return {
        "skill": skill,
        "label": SKILL_LABELS.get(skill, skill),
        "level": level,
        "xp": xp,
        "current_points": current_points,
        "total_points": total_points,
        "current_rank_index": current_rank_idx,
        "current_rank": (rank_list[current_rank_idx].get("DisplayName") if current_rank_idx >= 0 and current_rank_idx < len(rank_list) else None),
        "nodes": nodes,
        "route": route,
        "final_points": final_points,
        "ending_level": route[-1]["level"] if route else level,
        "sources": _source_counts(owned, equipped, pets, astro),
        "tasks_used": sum(len(g["tasks"]) for g in groups.values()),
        "groups": len(groups),
        "model": "event",
        "model_note": "事件贪心：逐步模拟等级解锁、专精阶级加成、宠物获取与多任务并行推进。",
        "blockers": 0,
        "blocked_examples": [],
    }


def build_mastery_plan(data, raw, objs, items, bank, purchased_ids=None):
    components = parse_mastery_components(data)
    skills = decode_save.parse_skills(data)
    owned = purchased_ids if purchased_ids is not None else _parse_shop_owned(data)
    astro = _parse_active_astro(data)
    from mastery_all import build_generic_skill_plan, build_combat_synergy
    generic_ctx = _build_all_context(data, components, skills, bank, owned)
    result = {"error": None, "skills": []}
    for skill in ALL_SKILLS:
        try:
            component = components.get(skill) or {"tasks": {}}
            if skill in SKILLS:
                plan = build_skill_plan(data, skill, component, skills, owned, astro)
            else:
                plan = build_generic_skill_plan(generic_ctx, skill, component)
            result["skills"].append(plan)
        except Exception as exc:
            result["skills"].append({
                "skill": skill,
                "label": SKILL_LABELS.get(skill, skill),
                "error": str(exc),
                "nodes": [],
                "route": [],
            })
    result["combat_synergy"] = build_combat_synergy(generic_ctx, result)
    return result


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", required=True)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    blob = open(args.bin, "rb").read()
    result = build_mastery_plan(blob, RAW, OBJ, ITEMS, decode_save.parse_bank(blob))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for plan in result["skills"]:
            if plan.get("error"):
                print(plan["skill"], "ERROR", plan["error"])
                continue
            print("\n==", plan["label"], "Lv", plan["level"],
                  "points", plan["current_points"], "/", plan["total_points"],
                  "rank", plan["current_rank"])
            for node in plan["nodes"]:
                status = "已达成" if node["reached_now"] else (
                    "无法到达" if node["error"] else "可到达")
                print(" ", node["name"], node["target_points"], status,
                      "events", node["end_event"], "sec", node["seconds"], "bonus", node["bonus"])
            print(" route events", len(plan["route"]),
                  "time", plan["route"][-1]["cum_seconds"] if plan["route"] else 0)
