#!/usr/bin/env python3
"""全部技能的 MasteryGuild 任务状态与扩展规划。

本模块先负责读取所有技能的任务进度、条件进度、点数和阶级；
Woodcutting / Fishing / Mining 仍由 mastery_plan.py 的专用事件模拟处理。
"""
import math
import re
import json
import os
from collections import defaultdict

import mastery_plan as mp
import agility_plan as ap
import astrology_plan as ast
import combat_calc as cc


_ZH_LOCALE = None
_AREA_MAP = {mp.short(item.get("Id")): item for item in mp.OBJ.get("CombatArea", [])}
_DUNGEON_MAP = {mp.short(item.get("Id")): item for item in mp.OBJ.get("Dungeon", [])}
_STYLE_ZH = {"Melee": "近战", "Ranged": "远程", "Magic": "魔法"}


def _locale_zh():
    global _ZH_LOCALE
    if _ZH_LOCALE is None:
        try:
            with open(os.path.join(os.path.dirname(__file__), "MelvorLocale_zh.json"),
                      encoding="utf-8") as handle:
                _ZH_LOCALE = json.load(handle)
        except Exception:
            _ZH_LOCALE = {}
    return _ZH_LOCALE


def _bilingual(en, zh):
    if zh and zh != en:
        return "%s（%s）" % (zh, en)
    return en


def _enemy_label_zh(enemy_id):
    enemy = mp.ENEMIES.get(enemy_id) or {}
    en = mp._display(enemy, enemy_id)
    zh = (_locale_zh().get("enemy") or {}).get(enemy_id)
    return _bilingual(en, zh)


def _area_label_zh(area_id):
    area = _AREA_MAP.get(area_id) or {}
    en = mp._display(area, area_id)
    zh = (_locale_zh().get("area") or {}).get(area_id)
    return _bilingual(en, zh)


def _dungeon_label_zh(dungeon_id):
    dungeon = _DUNGEON_MAP.get(dungeon_id) or {}
    en = mp._display(dungeon, dungeon_id)
    zh = (_locale_zh().get("dungeon") or {}).get(dungeon_id)
    return _bilingual(en, zh)


def _activity_source_label(activity):
    areas = []
    dungeons = []
    source = activity.get("source")
    if source == "dungeon":
        if activity.get("dungeon"):
            dungeons = [activity["dungeon"]]
    elif source == "area":
        areas = list(activity.get("areas") or [])
    else:
        areas = list(activity.get("all_areas") or [])
        dungeons = list(activity.get("all_dungeons") or [])
    if not areas and not dungeons:
        areas = list(activity.get("all_areas") or [])
        dungeons = list(activity.get("all_dungeons") or [])
    parts = []
    if areas:
        parts.append("区域：" + " / ".join(_area_label_zh(area) for area in areas))
    if dungeons:
        parts.append("地下城：" + " / ".join(_dungeon_label_zh(dungeon) for dungeon in dungeons))
    return "；".join(parts)


def _combat_target_text(activity):
    enemy = _enemy_label_zh(activity.get("enemy") or "")
    enemy_style = activity.get("enemy_style")
    if enemy_style:
        enemy += "［%s］" % _STYLE_ZH.get(enemy_style, enemy_style)
    source = _activity_source_label(activity)
    return enemy + ("｜" + source if source else "")


def _fmt_kill_time(ms):
    seconds = int(max(0.0, float(ms or 0.0)) // 1000.0)
    minutes, seconds = divmod(seconds, 60)
    if minutes:
        return "%d分%d秒" % (minutes, seconds)
    return "%d秒" % seconds


def _activity_target_info(activity):
    return {
        "enemy": activity.get("enemy"),
        "name": _enemy_label_zh(activity.get("enemy") or ""),
        "style": _STYLE_ZH.get(activity.get("enemy_style"), activity.get("enemy_style") or ""),
        "source": _activity_source_label(activity),
    }


def _stance_suffix(data):
    for condition in data.get("Conditions") or []:
        if mp.short(condition.get("Type")) != "CharacterUsingStance":
            continue
        cond_data = condition.get("Data") or {}
        component = cond_data.get("Component") or {}
        if mp.short(component.get("Component")) != "Player":
            continue
        stance = mp.short(cond_data.get("Stance"))
        if not stance:
            continue
        style = _STANCE_STYLE.get(stance, "")
        return "（%s·%s）" % (stance, _STYLE_ZH.get(style, style)) if style else "（%s）" % stance
    return ""


def _condition_range(label, minimum, maximum):
    if minimum is None and maximum is None:
        return ""
    if minimum is not None and maximum is not None:
        return "%s %s-%s" % (label, mp._fmt_number(minimum), mp._fmt_number(maximum))
    if minimum is not None:
        return "%s ≥%s" % (label, mp._fmt_number(minimum))
    return "%s ≤%s" % (label, mp._fmt_number(maximum))


def _task_conditions_text(data):
    player = []
    enemy = []
    has_stance = bool(mp.short(data.get("PlayerStance")))
    for condition in data.get("Conditions") or []:
        if (mp.short(condition.get("Type")) == "CharacterUsingStance"
                and mp.short(((condition.get("Data") or {}).get("Component") or {}).get("Component"))
                == "Player"):
            has_stance = True
    seen_player_styles = set()
    player_style = mp.short(data.get("PlayerCombatStyle"))
    if player_style:
        player.append("风格 %s%s" % (
            _STYLE_ZH.get(player_style, player_style),
            "" if has_stance else "（姿态不限）",
        ))
        seen_player_styles.add(player_style)
    player_stance = mp.short(data.get("PlayerStance"))
    if player_stance:
        style = _STANCE_STYLE.get(player_stance, "")
        player.append(
            "姿态 %s（%s）" % (player_stance, _STYLE_ZH.get(style, style))
            if style else "姿态 %s" % player_stance
        )
    for condition in data.get("Conditions") or []:
        typ = mp.short(condition.get("Type"))
        cond_data = condition.get("Data") or {}
        component = mp.short((cond_data.get("Component") or {}).get("Component"))
        if typ == "CharacterUsingStance" and component == "Player":
            stance = mp.short(cond_data.get("Stance"))
            style = _STANCE_STYLE.get(stance, "")
            player.append(
                "姿态 %s（%s）" % (stance, _STYLE_ZH.get(style, style))
                if style else "姿态 %s" % stance
            )
        elif typ == "CharacterUsingCombatStyle":
            style = mp.short(cond_data.get("Style"))
            label = "风格 %s" % _STYLE_ZH.get(style, style)
            if component == "Player":
                if style not in seen_player_styles:
                    player.append(label + ("" if has_stance else "（姿态不限）"))
                    seen_player_styles.add(style)
            else:
                enemy.append(label)
        elif typ == "EnemyCombatLevelCondition":
            label = _condition_range(
                "等级", cond_data.get("MinCombatLevel"), cond_data.get("MaxCombatLevel"))
            if label:
                enemy.append(label)
        elif typ == "CharacterHasArmour":
            label = _condition_range(
                "护甲", cond_data.get("MinArmour"), cond_data.get("MaxArmour"))
            if label:
                enemy.append(label)
        elif typ == "CharacterHasWard":
            label = _condition_range(
                "守护", cond_data.get("MinWard"), cond_data.get("MaxWard"))
            if label:
                enemy.append(label)
        elif typ == "FightingSlayerTask":
            player.append("Slayer 任务")
        elif typ == "TotalPrayerCostActive":
            player.append("祈祷消耗 ≥%s" % mp._fmt_number(cond_data.get("MinBaseTotalCost")))
    parts = []
    if player:
        parts.append("我方：" + "；".join(player))
    if enemy:
        parts.append("敌方：" + "；".join(enemy))
    return "｜".join(parts)


_CONTEXT_FIELDS = (
    "recipe", "recipe_type", "category", "subcategory", "location", "item",
    "animal", "tool", "trap_type", "effect", "combat_stat", "combat_style",
    "attack_stance", "damage_type", "element", "product",
)


def _mod_matches(mod, context):
    for field in _CONTEXT_FIELDS:
        wanted = mod.get(field)
        if wanted is not None and wanted != context.get(field):
            return False
    return True


def _stat_sum(mods, action_type, skill, stat, context):
    total = 0.0
    for mod in mods:
        if mod.get("type") != action_type or mod.get("name") != stat:
            continue
        if mod.get("entity") and mod["entity"] != skill:
            continue
        if not _mod_matches(mod, context):
            continue
        total += float(mod.get("value") or 0.0)
    return total


def _xp_mult(mods, skill):
    return 1.0 + mp._xp_sum(mods, skill)


def _skill_mods(ctx, skill, rank_index):
    equipped = ctx["equipped"].get(skill, set())
    pets = {pet for pet in ctx["owned_pets"] if mp.PET_SKILL.get(pet) == skill}
    mods = list(mp._build_static_mods(ctx["owned"], equipped, pets, ctx["astro"]))
    if rank_index >= 0:
        mods.extend(mp._rank_mods(skill, rank_index))
    return mods


def _req_level(recipe):
    level = 1
    for requirement in recipe.get("Requirements") or []:
        if mp.short(requirement.get("Type")) != "Level":
            continue
        data = requirement.get("Data") or {}
        component = data.get("Component") or {}
        skill = mp.short(component.get("Entity"))
        if skill and skill not in (None, ""):
            # 由调用方按技能过滤；这里只取等级。
            pass
        level = max(level, int(data.get("Level") or 1))
    return level


def _recipe_skill(recipe):
    for requirement in recipe.get("Requirements") or []:
        if mp.short(requirement.get("Type")) != "Level":
            continue
        data = requirement.get("Data") or {}
        component = data.get("Component") or {}
        return mp.short(component.get("Entity"))
    return None


def _item_value(outputs):
    return sum(quantity * mp._item_price(item) for item, quantity in outputs.items())


def _products(products, multiplier=1.0):
    out = {}
    for product in products or []:
        item = mp.short(product.get("Item"))
        if not item:
            continue
        quantity = float(product.get("Quantity") or 0.0)
        chance = float(product.get("Chance") if product.get("Chance") is not None else 1.0)
        if quantity <= 0:
            continue
        out[item] = out.get(item, 0.0) + quantity * chance * multiplier
    return out


def _profile_rates(activities):
    item_rates = {}
    xp_rate = 0.0
    value_rate = 0.0
    for activity in activities:
        time = activity.get("time") or 0.0
        if time <= 0:
            continue
        xp_rate = max(xp_rate, activity.get("xp", 0.0) / time)
        value_rate = max(value_rate, activity.get("value", 0.0) / time)
        for item, quantity in (activity.get("outputs") or {}).items():
            item_rates[item] = max(item_rates.get(item, 0.0), quantity / time)
    return {
        "activities": activities,
        "item_rates": item_rates,
        "xp_rate": xp_rate,
        "value_rate": value_rate,
    }


def _recipe_context(recipe):
    return {
        "recipe": mp.short(recipe.get("Id")),
        "category": mp.short(recipe.get("Category")),
        "subcategory": mp.short(recipe.get("Subcategory")),
        "recipe_type": mp.short(recipe.get("RecipeType")),
    }


def _cooking_profile(ctx, skill, mods, rank_index):
    level = int(ctx["skills"].get(skill, (0, 1))[1])
    xp_mult = _xp_mult(mods, skill)
    activities = []
    for recipe in mp.OBJ.get("CookingRecipe", []):
        context = _recipe_context(recipe)
        proficiency = level + _stat_sum(
            mods, "CookingAction", skill, "FlatProficiency", context)
        difficulty = float(recipe.get("Difficulty") or 0) + _stat_sum(
            mods, "CookingAction", skill, "FlatDifficulty", context)
        success = min(1.0, max(0.0, (69.0 + proficiency) / (69.0 + difficulty)))
        interval = max(1, math.floor(
            float(recipe.get("BaseInterval") or 0)
            * (1.0 + _stat_sum(mods, "CookingAction", skill, "PercentInterval", context))
            + _stat_sum(mods, "CookingAction", skill, "FlatInterval", context)
        )) / 1000.0
        if interval <= 0:
            continue
        doubling = _stat_sum(mods, "CookingAction", skill, "DoublingChance", context)
        product_mult = (1.0 + doubling) * (1.0 + _stat_sum(
            mods, "CookingAction", skill, "PercentProductQuantity", context))
        outputs = _products(recipe.get("Products"), success * product_mult)
        activities.append({
            "key": mp.short(recipe.get("Id")),
            "name": mp._display(recipe, mp.short(recipe.get("Id"))),
            "level": _req_level(recipe),
            "time": interval,
            "xp": float(recipe.get("BaseExperience") or 0) * success * xp_mult,
            "outputs": outputs,
            "value": _item_value(outputs),
            "success": success,
            "preserve": _stat_sum(
                mods, "CookingAction", skill, "PreservationChance", context),
            "ingredients": {
                mp.short(x.get("Item")): float(x.get("Quantity") or 0)
                for x in ((recipe.get("Ingredients") or {}).get("Items") or [])
            },
            "context": context,
            "recipe": mp.short(recipe.get("Id")),
        })
    return _profile_rates(activities)


def _firemaking_profile(ctx, skill, mods, rank_index):
    xp_mult = _xp_mult(mods, skill)
    activities = []
    for recipe in mp.OBJ.get("FiremakingRecipe", []):
        context = _recipe_context(recipe)
        interval = max(1, math.floor(
            float(recipe.get("BaseInterval") or 0)
            * (1.0 + _stat_sum(mods, "FiremakingAction", skill, "PercentInterval", context))
            + _stat_sum(mods, "FiremakingAction", skill, "FlatInterval", context)
        )) / 1000.0
        doubling = _stat_sum(mods, "FiremakingAction", skill, "DoublingChance", context)
        outputs = _products(recipe.get("Products"), 1.0 + doubling)
        activities.append({
            "key": mp.short(recipe.get("Id")),
            "name": mp._display(recipe, mp.short(recipe.get("Id"))),
            "level": _req_level(recipe),
            "time": interval,
            "xp": float(recipe.get("BaseExperience") or 0) * xp_mult,
            "outputs": outputs,
            "value": _item_value(outputs),
            "context": context,
            "recipe": mp.short(recipe.get("Id")),
        })
    return _profile_rates(activities)


def _artisan_profile(ctx, skill, mods, rank_index):
    current_level = int(ctx["skills"].get(skill, (0, 1))[1])
    xp_mult = _xp_mult(mods, skill)
    activities = []
    for recipe in mp.OBJ.get("ArtisanRecipe", []):
        if _recipe_skill(recipe) != skill:
            continue
        if _req_level(recipe) > current_level:
            continue
        context = _recipe_context(recipe)
        skip = min(0.95, _stat_sum(
            mods, "ArtisanAction", skill, "SkipStepChance", context))
        preserve = min(0.99, _stat_sum(
            mods, "ArtisanAction", skill, "PreservationChance", context))
        doubling = _stat_sum(mods, "ArtisanAction", skill, "DoublingChance", context)
        flat_interval = _stat_sum(
            mods, "ArtisanAction", skill, "FlatInterval", context)
        pct_interval = _stat_sum(
            mods, "ArtisanAction", skill, "PercentInterval", context)
        steps = int(recipe.get("Steps") or 1)
        time = max(0.001, (
            float(recipe.get("BaseInterval") or 2000) * steps * (1.0 - skip)
            + flat_interval
        ) / 1000.0 * (1.0 + pct_interval))
        flat_qty = _stat_sum(
            mods, "ArtisanAction", skill, "FlatProductQuantity", context)
        pct_qty = _stat_sum(
            mods, "ArtisanAction", skill, "PercentProductQuantity", context)
        product_mult = (1.0 + doubling) * (1.0 + pct_qty)
        outputs = _products(recipe.get("Products"), product_mult)
        if flat_qty:
            # FlatProductQuantity 是成品数量；按第一个产物近似。
            products = recipe.get("Products") or []
            if products:
                first = mp.short(products[0].get("Item"))
                outputs[first] = outputs.get(first, 0.0) + flat_qty
        activities.append({
            "key": mp.short(recipe.get("Id")),
            "name": mp._display(recipe, mp.short(recipe.get("Id"))),
            "level": _req_level(recipe),
            "time": time,
            "xp": float(recipe.get("BaseExperience") or 0) * xp_mult,
            "outputs": outputs,
            "value": _item_value(outputs),
            "steps": steps,
            "skip": skip,
            "preserve": preserve,
            "ingredients": {
                mp.short(x.get("Item")): float(x.get("Quantity") or 0)
                for x in ((recipe.get("Ingredients") or {}).get("Items") or [])
            },
            "context": context,
            "recipe": mp.short(recipe.get("Id")),
            "goal_categories": [mp.short(x) for x in (recipe.get("GoalCategories") or [])],
        })
    return _profile_rates(activities)


def _herblore_profile(ctx, skill, mods, rank_index):
    xp_mult = _xp_mult(mods, skill)
    activities = []
    for recipe in mp.OBJ.get("HerbloreRecipe", []):
        context = _recipe_context(recipe)
        prep = float(recipe.get("BasePreparingInterval") or 0)
        heat = float(recipe.get("BaseHeatingInterval") or 0)
        stir = float(recipe.get("BaseStirringInterval") or 0)
        bott = float(recipe.get("BaseBottlingInterval") or 0)
        prep *= 1.0 + _stat_sum(
            mods, "HerbloreAction", skill, "PercentPreparingInterval", context)
        heat *= 1.0 + _stat_sum(
            mods, "HerbloreAction", skill, "PercentHeatingInterval", context)
        stir *= 1.0 + _stat_sum(
            mods, "HerbloreAction", skill, "PercentStirringInterval", context)
        bott *= 1.0 + _stat_sum(
            mods, "HerbloreAction", skill, "PercentBottlingInterval", context)
        batch_time = (prep + heat + stir + 10.0 * bott) / 1000.0
        doubling = _stat_sum(
            mods, "HerbloreAction", skill, "DoublingChance", context)
        pct_qty = _stat_sum(
            mods, "HerbloreAction", skill, "PercentProductQuantity", context)
        outputs = _products(
            recipe.get("Products"),
            10.0 * (1.0 + doubling) * (1.0 + pct_qty),
        )
        activities.append({
            "key": mp.short(recipe.get("Id")),
            "name": mp._display(recipe, mp.short(recipe.get("Id"))),
            "level": _req_level(recipe),
            "time": batch_time,
            "xp": float(recipe.get("BaseExperience") or 0) * 10.0 * xp_mult,
            "outputs": outputs,
            "value": _item_value(outputs),
            "preserve": _stat_sum(
                mods, "HerbloreAction", skill, "PreservationChance", context),
            "potion_group": mp.short(recipe.get("PotionGroup")),
            "potency": mp.short(recipe.get("Potency")),
            "ingredients": {
                mp.short(x.get("Item")): float(x.get("Quantity") or 0)
                for x in ((recipe.get("Ingredients") or {}).get("Items") or [])
            },
            "context": context,
            "recipe": mp.short(recipe.get("Id")),
        })
    return _profile_rates(activities)


def _farming_profile(ctx, skill, mods, rank_index):
    xp_mult = _xp_mult(mods, skill)
    activities = []
    for recipe in mp.OBJ.get("FarmingRecipe", []):
        context = _recipe_context(recipe)
        interval = float(recipe.get("BaseInterval") or 0) / 1000.0
        interval *= 1.0 + _stat_sum(
            mods, "FarmingAction", skill, "PercentInterval", context)
        if interval <= 0:
            continue
        doubling = _stat_sum(
            mods, "FarmingAction", skill, "DoublingChance", context)
        pct_qty = _stat_sum(
            mods, "FarmingAction", skill, "PercentProductQuantity", context)
        outputs = {}
        product = recipe.get("Product")
        if product:
            item = mp.short(product.get("Item"))
            qty = float(product.get("Quantity") or 0)
            outputs[item] = qty * (1.0 + doubling) * (1.0 + pct_qty)
        activities.append({
            "key": mp.short(recipe.get("Id")),
            "name": mp._display(recipe, mp.short(recipe.get("Id"))),
            "level": _req_level(recipe),
            "time": interval,
            "xp": float(recipe.get("BaseExperience") or 0) * xp_mult,
            "outputs": outputs,
            "value": _item_value(outputs),
            "context": context,
            "recipe": mp.short(recipe.get("Id")),
        })
    return _profile_rates(activities)


def _drop_table_outputs(table, chance, multiplier=1.0):
    out = {}
    total_weight = sum(float(entry.get("Weight") or 1.0) for entry in (table or []))
    if total_weight <= 0:
        return out
    for entry in table or []:
        item = mp.short(entry.get("Item"))
        if not item:
            continue
        low = float(entry.get("MinQuantity") or entry.get("Quantity") or 1)
        high = float(entry.get("MaxQuantity") or entry.get("Quantity") or low)
        qty = (low + high) / 2.0
        prob = chance * float(entry.get("Weight") or 1.0) / total_weight
        out[item] = out.get(item, 0.0) + prob * qty * multiplier
    return out


def _thieving_profile(ctx, skill, mods, rank_index):
    level = int(ctx["skills"].get(skill, (0, 1))[1])
    xp_mult = _xp_mult(mods, skill)
    activities = []
    for recipe in mp.OBJ.get("ThievingRecipe", []):
        context = _recipe_context(recipe)
        flat_stealth = _stat_sum(mods, "ThievingAction", skill, "FlatStealth", context)
        pct_stealth = _stat_sum(mods, "ThievingAction", skill, "PercentStealth", context)
        stealth = max(0.0, (level + flat_stealth) * (1.0 + pct_stealth))
        perception = max(0.0, float(recipe.get("Perception") or 0.0)
                         + _stat_sum(mods, "ThievingAction", skill, "FlatPerception", context))
        perception *= 1.0 + _stat_sum(
            mods, "ThievingAction", skill, "PercentPerception", context)
        success = min(1.0, (100.0 + stealth) / (100.0 + perception))
        interval = float(recipe.get("BaseInterval") or 0) / 1000.0
        interval *= 1.0 + _stat_sum(
            mods, "ThievingAction", skill, "PercentInterval", context)
        if interval <= 0:
            continue
        doubling = _stat_sum(
            mods, "ThievingAction", skill, "DoublingChance", context)
        common_chance = float(recipe.get("BaseCommonLootChance") or 0) * (
            1.0 + _stat_sum(
                mods, "ThievingAction", skill, "PercentCommonLootChance", context))
        rare_chance = float(recipe.get("BaseRareLootChance") or 0) * (
            1.0 + _stat_sum(
                mods, "ThievingAction", skill, "PercentRareLootChance", context))
        outputs = _drop_table_outputs(
            recipe.get("CommonDropTable"), common_chance * success, 1.0 + doubling)
        for item, qty in _drop_table_outputs(
                recipe.get("RareDropTable"), rare_chance * success, 1.0 + doubling).items():
            outputs[item] = outputs.get(item, 0.0) + qty
        completion_chance = 1.0
        for item, qty in _drop_table_outputs(
                recipe.get("CompletionDropTable"), completion_chance * success, 1.0 + doubling).items():
            outputs[item] = outputs.get(item, 0.0) + qty
        currency = 0.0
        reward = recipe.get("CurrencyReward") or {}
        if reward:
            low = float(reward.get("MinQuantity") or reward.get("Quantity") or 0)
            high = float(reward.get("MaxQuantity") or reward.get("Quantity") or low)
            currency = (low + high) / 2.0
            currency *= 1.0 + _stat_sum(
                mods, "ThievingAction", skill, "PercentCurrencyReward", context)
            currency += _stat_sum(
                mods, "ThievingAction", skill, "FlatCurrencyReward", context)
            currency *= (
                float(recipe.get("BaseCurrencyLootChance") or 0)
                * (1.0 + _stat_sum(
                    mods, "ThievingAction", skill, "PercentCurrencyLootChance", context))
                * success
            )
        value = _item_value(outputs) + currency
        activities.append({
            "key": mp.short(recipe.get("Id")),
            "name": mp._display(recipe, mp.short(recipe.get("Id"))),
            "level": _req_level(recipe),
            "time": interval,
            "xp": float(recipe.get("BaseExperience") or 0) * success * xp_mult,
            "outputs": outputs,
            "value": value,
            "success": success,
            "context": context,
            "recipe": mp.short(recipe.get("Id")),
            "target_type": mp.short(recipe.get("RecipeType")),
            "location": mp.short(recipe.get("Category")),
        })
    return _profile_rates(activities)


def _agility_profile(ctx, skill, mods, rank_index):
    tech_xp = ctx.get("agility_tech_xp") or {}
    tech_levels = ctx.get("agility_tech_levels") or {
        technique: 1 for technique in ap.TECHNIQUES
    }
    xp_mult = _xp_mult(mods, skill)
    activities = []
    for course in ap.COURSES:
        for path_ref in course.get("Paths") or []:
            path = ap.PATHS[mp.short(path_ref)]
            stats = ap.mark_stats(path, tech_levels)
            time = float(stats.get("E") or 0.0)
            if time <= 0:
                continue
            laps_per_second = 1.0 / time
            outputs = {}
            marks_per_lap = float(stats.get("marks_per_lap") or 0.0)
            if marks_per_lap:
                outputs["AgilityMark"] = marks_per_lap
            for product in path.get("RandomObstacleProducts") or []:
                item = mp.short(product.get("Item"))
                if not item or item == "AgilityMark":
                    continue
                qty = float(product.get("Quantity") or 0) * float(
                    product.get("Chance") if product.get("Chance") is not None else 1)
                if qty:
                    outputs[item] = outputs.get(item, 0.0) + qty
            completion_rewards = course.get("CompletionRewards") or {}
            if isinstance(completion_rewards, dict):
                completion_rewards = completion_rewards.get("Items") or []
            for reward in completion_rewards:
                item = mp.short(reward.get("Item"))
                if item:
                    outputs[item] = outputs.get(item, 0.0) + float(reward.get("Quantity") or 0)
            technique_rates = {}
            txp = float(path.get("BaseTechniqueExperience") or 0.0) * laps_per_second
            if txp:
                for obstacle in path.get("_obs") or []:
                    tech = obstacle.get("tech")
                    if not tech:
                        continue
                    technique_rates[tech] = max(
                        technique_rates.get(tech, 0.0),
                        txp if tech == path.get("_primary") else txp * 0.25,
                    )
            activities.append({
                "key": "%s:%s" % (course["Id"], path["Id"]),
                "name": "%s / %s" % (
                    mp._display(course, course["Id"]), mp._display(path, path["Id"])),
                "level": int(course.get("_req_level") or 1),
                "time": time,
                "xp": float(path.get("BaseExperience") or 0.0) * xp_mult,
                "outputs": outputs,
                "value": _item_value(outputs),
                "course": course["Id"],
                "path": path["Id"],
                "laps_per_second": laps_per_second,
                "technique_rates": technique_rates,
                "context": {},
            })
    return _profile_rates(activities)


def _hunt_time(animal):
    ea = 2.35
    steps = (float(animal.get("BaseMinTrackingSteps") or 0)
             + float(animal.get("BaseMaxTrackingSteps") or 0)) / 2.0
    track = (float(animal.get("BaseMinTrackInterval") or 0)
             + float(animal.get("BaseMaxTrackInterval") or 0)) / 2000.0
    trap = (float(animal.get("BaseMinTrapInterval") or 0)
            + float(animal.get("BaseMaxTrapInterval") or 0)) / 2000.0
    return (1.75 * 4.0
            + (steps + (ea - 1.0) * float(animal.get("BaseMinTrackingSteps") or 0)) * track
            + ea * trap)


def _hunting_profile(ctx, skill, mods, rank_index):
    xp_mult = _xp_mult(mods, skill)
    animals = mp.OBJ.get("HuntingAnimal", [])
    species_products = {
        mp.short(species.get("Id")): species.get("ExtraProducts") or []
        for species in mp.OBJ.get("HuntingAnimalSpecies", [])
    }
    activities = []
    for animal in animals:
        context = {
            "animal": mp.short(animal.get("Id")),
            "location": mp.short(animal.get("Location")),
            "tool": mp.short(animal.get("Tool")),
            "trap_type": mp.short(animal.get("TrapType")),
        }
        time = _hunt_time(animal)
        if time <= 0:
            continue
        outputs = _products(animal.get("Products"), 1.0)
        rare_species = {}
        total_weight = sum(float(x.get("Weight") or 0) for x in (animal.get("RareSpecies") or []))
        rare_chance = float(animal.get("BaseRareSpeciesChance") or 0.0)
        rare_chance *= 1.0 + _stat_sum(
            mods, "HuntingAction", skill, "IncreasedRareSpeciesChance", context)
        if total_weight > 0 and rare_chance > 0:
            for entry in animal.get("RareSpecies") or []:
                species = mp.short(entry.get("Species"))
                chance = rare_chance * float(entry.get("Weight") or 0) / total_weight
                if chance <= 0:
                    continue
                rare_species[species] = rare_species.get(species, 0.0) + chance
                for product in species_products.get(species, []):
                    item = mp.short(product.get("Item"))
                    qty = float(product.get("Quantity") or 0) * float(
                        product.get("Chance") if product.get("Chance") is not None else 1.0)
                    if item and qty:
                        outputs[item] = outputs.get(item, 0.0) + chance * qty
        activities.append({
            "key": mp.short(animal.get("Id")),
            "name": mp._display(animal, mp.short(animal.get("Id"))),
            "level": _req_level(animal),
            "time": time,
            "xp": float(animal.get("BaseExperience") or 0) * xp_mult,
            "outputs": outputs,
            "value": _item_value(outputs),
            "rare_species": rare_species,
            "context": context,
            "animal": mp.short(animal.get("Id")),
            "location": mp.short(animal.get("Location")),
        })
    profile = _profile_rates(activities)
    return profile


def _ranching_profile(ctx, skill, mods, rank_index):
    xp_mult = _xp_mult(mods, skill)
    alive = _stat_value(ctx, "RanchingAnimalTimeSpentAliveStatistic")
    purchased = _stat_value(ctx, "RanchingAnimalPurchased")
    died = _stat_value(ctx, "RanchingAnimalDied")
    yeeted = _stat_value(ctx, "RanchingAnimalYeeted")
    activities = []
    for animal in mp.OBJ.get("RanchingAnimal", []):
        animal_id = mp.short(animal.get("Id"))
        count = max(
            0.0,
            float(purchased.get(animal_id, 0.0))
            - float(died.get(animal_id, 0.0))
            - float(yeeted.get(animal_id, 0.0)),
        )
        if count <= 0:
            continue
        interval = float(animal.get("ProductInterval") or 0) / 1000.0
        if interval <= 0:
            continue
        outputs = _products(animal.get("Products"), count)
        activities.append({
            "key": animal_id,
            "name": mp._display(animal, animal_id),
            "level": _req_level(animal),
            "time": interval,
            "xp": float(animal.get("BaseExperience") or 0) * xp_mult * count,
            "outputs": outputs,
            "value": _item_value(outputs),
            "animal": animal_id,
            "animal_time_rate": count,
            "animal_count": count,
            "context": {"animal": animal_id},
        })
    return _profile_rates(activities)


def _stat_value(ctx, statistic):
    return mp._all_stat(ctx, statistic)


def _astrology_event_map():
    events = {}
    for object_type in (
        "AstrologyObservationEvent", "AstrologyItemEvent",
        "AstrologyTableEvent", "AstrologyBonusesEvent",
    ):
        for event in mp.OBJ.get(object_type, []):
            events[mp.short(event.get("Id"))] = event
    return events


def _astro_knowledge_rate(ctx, constellation, mods):
    interval = 3.0
    interval *= 1.0 + _stat_sum(
        mods, "AstrologyAction", "Astrology", "PercentInterval", {})
    pct_knowledge = _stat_sum(
        mods, "AstrologyAction", "Astrology", "PercentKnowledge", {})
    minors = int((ctx["astro_counts"] or {}).get((constellation, "Minor"), 0))
    per_action = (1.0 + pct_knowledge) * (
        1.0 + ctx.get("astro_pct_per_node", 0.02) * minors)
    return per_action / interval, interval, interval * interval


def _astro_next_node_time(state, cid, interval, pct_knowledge, thresholds, pct_per_node):
    entry = state.get(cid) or {"know": 0.0, "minors": 0, "majors": 0}
    minors = int(entry.get("minors") or 0)
    if minors >= len(thresholds):
        return None
    target = float(thresholds[minors])
    know = float(entry.get("know") or 0.0)
    if know >= target:
        return 0.0
    rate = (1.0 + pct_knowledge + pct_per_node * minors) / interval
    return (target - know) / rate if rate > 0 else None


def _astro_time_for_minors(state, cid, target_minors, interval, pct_knowledge, thresholds,
                           pct_per_node):
    entry = state.get(cid) or {"know": 0.0, "minors": 0, "majors": 0}
    know = float(entry.get("know") or 0.0)
    minors = int(entry.get("minors") or 0)
    total = 0.0
    while minors < min(target_minors, len(thresholds)):
        target = float(thresholds[minors])
        if know < target:
            rate = (1.0 + pct_knowledge + pct_per_node * minors) / interval
            if rate <= 0:
                return None
            total += (target - know) / rate
            know = target
        minors += 1
    return total if minors >= target_minors else None


def _astro_total_nodes_time(ctx, state, target_total, mode, profile):
    thresholds = ctx.get("astro_thresholds") or []
    pct_per_node = ctx.get("astro_pct_per_node", 0.02)
    interval = 3.0
    # Use the same interval as the per-constellation research action.
    # Knowledge-rate modifiers are applied by _astro_interval_pct below.
    interval = float(profile.get("interval") or interval)
    pct_knowledge = float(profile.get("pct_knowledge") or 0.0)
    if interval <= 0:
        return None
    work = {
        cid: {
            "know": float((state.get(cid) or {}).get("know") or 0),
            "minors": int((state.get(cid) or {}).get("minors") or 0),
            "majors": int((state.get(cid) or {}).get("majors") or 0),
        }
        for cid in state
    }
    current = sum(
        entry["minors"] if mode == "Minor" else entry["majors"]
        for entry in work.values()
    )
    total_time = 0.0
    while current < target_total:
        candidates = []
        for cid, entry in work.items():
            step = _astro_next_node_time(
                work, cid, interval, pct_knowledge, thresholds, pct_per_node)
            if step is not None:
                candidates.append((step, cid))
        if not candidates:
            return None
        step, cid = min(candidates)
        total_time += step
        entry = work[cid]
        minor_index = int(entry["minors"])
        if minor_index >= len(thresholds):
            continue
        entry["know"] = float(thresholds[minor_index])
        entry["minors"] += 1
        if entry["minors"] % ctx.get("astro_minor_per_major", 4) == 0:
            entry["majors"] += 1
        current = sum(
            value["minors"] if mode == "Minor" else value["majors"]
            for value in work.values()
        )
    return total_time


def _astrology_profile(ctx, skill, mods, rank_index):
    events = _astrology_event_map()
    event_mod = 1.0 + _stat_sum(
        mods, "AstrologyAction", skill, "PercentEventChance", {})
    interval = 3.0 * (1.0 + _stat_sum(
        mods, "AstrologyAction", skill, "PercentInterval", {}))
    pct_knowledge = _stat_sum(
        mods, "AstrologyAction", skill, "PercentKnowledge", {})
    xp_mult = _xp_mult(mods, skill)
    activities = []
    for constellation in mp.OBJ.get("AstrologyConstellation", []):
        cid = mp.short(constellation.get("Id"))
        state = (ctx.get("astro_state") or {}).get(cid) or {}
        minors = int((ctx["astro_counts"] or {}).get((cid, "Minor"), 0))
        per_action = (1.0 + pct_knowledge) * (
            1.0 + ctx.get("astro_pct_per_node", 0.02) * minors)
        event_chances = {}
        outputs = {}
        for event_id, event in events.items():
            chance = float(event.get("Chance") if event.get("Chance") is not None else 0)
            if chance <= 0:
                continue
            chance = min(1.0, chance * event_mod)
            event_chances[event_id] = chance / interval
            if event.get("Item"):
                item = mp.short(event.get("Item"))
                qty = float(event.get("BaseQuantity") or 0) + float(
                    event.get("LevelScalingQuantity") or 0) * int(
                    ctx["skills"].get("Astrology", (0, 1))[1])
                if qty > 0:
                    outputs[item] = outputs.get(item, 0.0) + chance * qty / interval
        activities.append({
            "key": cid,
            "name": constellation.get("DisplayName") or cid,
            "level": 1,
            "time": interval,
            "xp": float(constellation.get("BaseExperience") or 0) * xp_mult,
            "outputs": outputs,
            "value": _item_value(outputs),
            "knowledge_rate": per_action / interval if interval > 0 else 0.0,
            "event_rates": event_chances,
            "constellation": cid,
            "context": {},
        })
    profile = _profile_rates(activities)
    profile["_event_map"] = events
    profile["interval"] = interval
    profile["pct_knowledge"] = pct_knowledge
    profile["thresholds"] = list(ctx.get("astro_thresholds") or [])
    profile["minor_per_major"] = int(ctx.get("astro_minor_per_major") or 4)
    profile["pct_per_node"] = float(ctx.get("astro_pct_per_node") or 0.0)
    profile["astrology_state"] = ctx.get("astro_state") or {}
    return profile


_STANCE_STYLE = {
    "Stab": "Melee", "Slash": "Melee", "Crush": "Melee", "Block": "Melee",
    "Accurate": "Ranged", "Powerful": "Ranged", "LongRange": "Ranged",
    "Defensive": "Magic", "Offensive": "Magic",
}


def _enemy_combat_level(enemy):
    levels = {
        mp.short(row.get("Key")): float(row.get("Value") or 1)
        for row in enemy.get("Levels") or []
    }
    stances = enemy.get("Stances") or []
    stance = mp.short(stances[0].get("Stance")) if stances else ""
    style = _STANCE_STYLE.get(stance, "Melee")
    atk = levels.get("Attack", 1)
    strength = levels.get("Strength", 1)
    defence = levels.get("Defence", 1)
    ranged = levels.get("Ranged", 1)
    magic = levels.get("Magic", 1)
    if style == "Ranged":
        value = 0.4875 * ranged + 0.25 * defence
    elif style == "Magic":
        value = 0.4875 * magic + 0.25 * defence
    else:
        value = 0.325 * atk + 0.325 * strength + 0.25 * defence
    return int(math.floor(value)), style


def _parse_combat_gear(data):
    marker = b"\x09Equipment"
    pos = data.find(marker)
    if pos < 0:
        return [], {}
    p = pos + len(marker)
    region_len = int.from_bytes(data[p:p + 4], "little")
    p += 4
    end = p + region_len
    count = int.from_bytes(data[p:p + 4], "little")
    p += 4

    def extract_items(blob):
        found = []
        for token in re.findall(rb"MelvorBase:[A-Za-z0-9_]+", blob):
            item = token.decode().split(":")[-1]
            if item in mp.ITEMS and item not in found:
                found.append(item)
        return found

    active = []
    for _ in range(max(0, count)):
        key, p = mp._read_lp_str(data, p)
        sub_len = int.from_bytes(data[p:p + 4], "little")
        p += 4
        sub = data[p:p + sub_len]
        p += sub_len
        active.extend(extract_items(sub))
    loadouts = {}
    loadout_count = int.from_bytes(data[p:p + 4], "little")
    p += 4
    for _ in range(max(0, loadout_count)):
        key, p = mp._read_lp_str(data, p)
        sub_len = int.from_bytes(data[p:p + 4], "little")
        p += 4
        sub = data[p:p + sub_len]
        p += sub_len
        loadouts[mp.short(key)] = extract_items(sub)
    return active, loadouts


def _infer_combat_style(items):
    text = " ".join(items).lower()
    magic_words = ("wand", "staff", "wizard", "mage", "mystic", "tome", "orb", "spell")
    ranged_words = ("bow", "boomerang", "crossbow", "arrow", "javelin", "dart",
                    "coif", "ranged", "siltspinner", "throwing")
    if any(word in text for word in magic_words):
        return "magic"
    if any(word in text for word in ranged_words):
        return "ranged"
    if items:
        return "melee"
    return None


def _enemy_drops(enemy):
    outputs = {}
    drops = enemy.get("Drops") or {}
    for entry in drops.get("FixedItems") or []:
        item = mp.short(entry.get("Item"))
        low = float(entry.get("MinQuantity") or entry.get("Quantity") or 0)
        high = float(entry.get("MaxQuantity") or entry.get("Quantity") or low)
        if item:
            outputs[item] = outputs.get(item, 0.0) + (low + high) / 2.0
    for table_entry in drops.get("ItemTables") or []:
        chance = float(table_entry.get("Chance") if table_entry.get("Chance") is not None else 1.0)
        table = table_entry.get("Table") or []
        total_weight = sum(float(row.get("Weight") or 1.0) for row in table)
        if total_weight <= 0:
            continue
        for row in table:
            item = mp.short(row.get("Item"))
            low = float(row.get("MinQuantity") or row.get("Quantity") or 0)
            high = float(row.get("MaxQuantity") or row.get("Quantity") or low)
            if item:
                outputs[item] = outputs.get(item, 0.0) + (
                    chance * float(row.get("Weight") or 1.0) / total_weight * (low + high) / 2.0)
    return outputs


def _item_owned(ctx, item, quantity=1.0):
    if not item:
        return False
    if float((ctx.get("bank") or {}).get(item, 0.0)) >= quantity:
        return True
    if item in (ctx.get("combat_equipment") or []) and quantity <= 1:
        return True
    for items in (ctx.get("combat_loadouts") or {}).values():
        if item in items and quantity <= 1:
            return True
    for items in (ctx.get("equipped") or {}).values():
        if item in items and quantity <= 1:
            return True
    return False


def _requirement_met(ctx, requirement, player_style=None):
    typ = mp.short(requirement.get("Type") or "")
    data = requirement.get("Data") or {}
    component = data.get("Component") or {}
    target_entity = mp.short(component.get("Entity") or "")
    if typ == "Level":
        return int((ctx["skills"].get(target_entity) or (0, 1))[1]) >= int(data.get("Level") or 1)
    if typ == "ShopPurchase":
        return mp.short(data.get("ShopPurchase")) in (ctx.get("owned") or set())
    if typ == "AgilityTechniqueLevel":
        technique = mp.short(data.get("Technique"))
        return int((ctx.get("agility_tech_levels") or {}).get(technique, 1)) >= int(
            data.get("Level") or 1)
    if typ == "AstrologyEventStatistic":
        event = mp.short(data.get("Event"))
        return float((ctx.get("astro_events") or {}).get(event, 0.0)) >= float(
            data.get("Value") or 0)
    if typ == "DungeonStatistic":
        dungeon = mp.short(data.get("Dungeon"))
        return float((ctx.get("dungeon_completed") or {}).get(dungeon, 0.0)) >= float(
            data.get("Value") or 0)
    if typ == "EnemyStatistic":
        enemy = mp.short(data.get("Enemy"))
        return float((ctx.get("enemy_kills") or {}).get(enemy, 0.0)) >= float(
            data.get("Value") or 0)
    if typ == "SlayerMasterStatistic":
        master = mp.short(data.get("Master"))
        return float((ctx.get("slayer_master") or {}).get(master, 0.0)) >= float(
            data.get("Value") or 0)
    if typ == "QuestComplete":
        quest = (ctx.get("quest_progress") or {}).get(mp.short(data.get("Quest"))) or {}
        return quest.get("state") == 3
    if typ == "QuestStepActive":
        quest = (ctx.get("quest_progress") or {}).get(mp.short(data.get("Quest"))) or {}
        if quest.get("state") != 1:
            return False
        return str(data.get("Step")) in (quest.get("active_steps") or set())
    if typ in ("ToolbeltItemEquipped", "EquipmentItemEquipped"):
        item = mp.short(data.get("Item"))
        return _item_owned(ctx, item, float(data.get("Quantity") or 1))
    if typ == "CharacterUsingCombatStyle":
        if player_style is None:
            return True
        return mp.short(data.get("Style")).lower() == player_style.lower()
    # 还没有建模的解锁条件按“不满足”处理，避免把未解锁内容当成可用。
    return False


def _requirements_met(ctx, requirements, player_style=None):
    requirements = requirements or []
    if not requirements:
        return True
    values = []
    has_or = False
    for requirement in requirements:
        data = requirement.get("Data") or {}
        if data.get("IsOr") or requirement.get("IsOr"):
            has_or = True
        values.append(_requirement_met(ctx, requirement, player_style))
    return any(values) if has_or else all(values)


def _stance_profiles(styles, levels):
    profiles = {}
    for stance in mp.OBJ.get("AttackStance", []):
        stance_id = mp.short(stance.get("Id"))
        style_name = mp.short(stance.get("CombatStyle"))
        style = style_name.lower()
        ids = styles.get(style) or []
        stats, protection, power = cc.loadout_stats(ids)
        if style == "melee":
            strength = levels.get("Strength", 1)
            max_hit = math.floor(
                22 + strength + (strength + 17) * stats.get("MeleeStrengthBonus", 0) / 64)
            attack_level = levels.get("Attack", 1)
        elif style == "ranged":
            ranged = levels.get("Ranged", 1)
            max_hit = math.floor(
                22 + ranged + (ranged + 17) * stats.get("RangedStrengthBonus", 0) / 64)
            attack_level = ranged
        else:
            spell_max = 75
            magic = levels.get("Magic", 1)
            max_hit = math.floor(
                spell_max * (1 + stats.get("MagicDamageBonus", 0))
                * (1 + (magic + 1) / 200))
            attack_level = magic
        accuracy = math.floor(
            (attack_level + 9) * (stats.get(stance.get("AccuracyStat"), 0) + 64))
        evasion = math.floor(
            (levels.get("Defence", 1) + 9) * (stats.get(stance.get("EvasionStat"), 0) + 64))
        interval = stats.get("AttackInterval", 2600) / 1000.0
        xp = {}
        for gain in stance.get("ExperienceGain") or []:
            component = gain.get("Component") or {}
            skill = mp.short(component.get("Entity"))
            if skill:
                xp[skill] = xp.get(skill, 0.0) + float(gain.get("ExperiencePerDamage") or 0)
        key = "%s:%s" % (style, stance_id)
        profiles[key] = {
            "key": key,
            "style": style_name,
            "stance": stance_id,
            "mh": max_hit,
            "acc": accuracy,
            "evasion_def": evasion,
            "prot": protection,
            "power": power,
            "interval": interval,
            "xp": xp,
            "stats": stats,
        }
    return profiles


def _prepare_combat(ctx):
    if ctx.get("combat"):
        return ctx["combat"]
    active, saved = _parse_combat_gear(ctx["data"])
    ctx["combat_equipment"] = active
    ctx["combat_loadouts"] = saved
    fallback = {key: list(value) for key, value in cc.LOADOUTS.items()}
    styles = {}
    active_style = _infer_combat_style(active)
    if active_style and active:
        styles[active_style] = active
    for items in saved.values():
        style = _infer_combat_style(items)
        if style and style not in styles:
            styles[style] = items
    for style in ("melee", "ranged", "magic"):
        if style not in styles:
            styles[style] = fallback.get(style) or []
    for style in ("melee", "ranged", "magic"):
        if not styles.get(style):
            styles[style] = fallback.get(style) or []
    levels = {
        name: int((ctx["skills"].get(name) or (0, 1))[1])
        for name in ("Attack", "Strength", "Defence", "Hitpoints", "Ranged", "Magic")
    }
    cc.LV = levels
    cc.LOADOUTS = styles
    cc.MAX_HP = max(1, levels.get("Hitpoints", 1) * 10)
    cc.THRESHOLD_HP = round(cc.MAX_HP * 0.30)
    profiles = _stance_profiles(styles, levels)
    cc.PROFILES = profiles
    direct_activities = []
    for enemy in mp.OBJ.get("Enemy", []):
        enemy_styles = {
            _STANCE_STYLE.get(mp.short(stance.get("Stance")), "Melee")
            for stance in (enemy.get("Stances") or [])
            if stance.get("Stance")
        }
        enemy_stances = {
            mp.short(stance.get("Stance"))
            for stance in (enemy.get("Stances") or [])
            if stance.get("Stance")
        }
        enemy_level, _ = _enemy_combat_level(enemy)
        drops = _enemy_drops(enemy)
        value = _item_value(drops)
        hp = cc.enemy_lv(enemy, "Hitpoints")
        for profile_key, profile in cc.PROFILES.items():
            if not profile or not enemy_styles:
                continue
            try:
                enemy_profile = cc.enemy_profile(enemy, profile_key)
            except Exception:
                continue
            dps = float(enemy_profile.get("dps") or 0.0)
            if dps <= 0 or hp <= 0:
                continue
            player_hit_chance = float(enemy_profile.get("phc") or 0.0)
            player_interval = float(profile.get("interval") or 2.6)
            average_hit = (
                dps * player_interval / player_hit_chance if player_hit_chance > 0 else 0.0
            )
            player_hit_rate = player_hit_chance / player_interval if player_interval > 0 else 0.0
            max_hit_est = max(1.0, 2.0 * average_hit - 1.0) if average_hit > 0 else 1.0
            enemy_hit_chance = cc.hit_chance(
                float(enemy_profile.get("e_acc") or 0.0),
                float(profile.get("evasion_def") or 0.0),
            )
            # 每次击杀前有 3 秒（游戏 CombatActionStats 的 BaseSpawnInterval）
            # 的敌人重生计时；玩家也需要至少一次攻击间隔。不能用 HP / 平均 DPS
            # 直接当作击杀周期，否则低血量敌人会被算成一秒杀几十只。
            spawn_interval = 3.0
            hits_per_kill = max(1.0, hp / average_hit) if average_hit > 0 else 1.0
            attacks_per_kill = (
                hits_per_kill / player_hit_chance if player_hit_chance > 0 else float("inf")
            )
            fight_time = attacks_per_kill * player_interval
            if not math.isfinite(fight_time) or fight_time <= 0:
                continue
            cycle_time = spawn_interval + fight_time
            effective_dps = hp / cycle_time
            enemy_attack_interval = 3.0
            enemy_attacks_per_kill = fight_time / enemy_attack_interval
            evade_rate = (
                enemy_attacks_per_kill * (1.0 - enemy_hit_chance) / cycle_time
            )
            direct_activities.append({
                "enemy": mp.short(enemy.get("Id")),
                "enemy_name": mp._display(enemy, mp.short(enemy.get("Id"))),
                "enemy_level": enemy_level,
                "enemy_styles": enemy_styles,
                "enemy_style": enemy_profile.get("e_style") or "",
                "enemy_stances": enemy_stances,
                "enemy_armour": cc.enemy_stat(enemy, "Armour"),
                "enemy_ward": cc.enemy_stat(enemy, "MaximumWard"),
                "player_style": profile.get("style", "").lower(),
                "player_stance": profile.get("stance"),
                "player_key": profile_key,
                "player_xp": dict(profile.get("xp") or {}),
                "time": cycle_time,
                "kill_time": fight_time,
                "fight_time": fight_time,
                "cycle_time": cycle_time,
                "spawn_interval": spawn_interval,
                "kill_rate": 1.0 / cycle_time,
                "dps": effective_dps,
                "nominal_dps": dps,
                "evade_rate": evade_rate,
                "player_hit_rate": player_hit_rate,
                "player_max_hit": max_hit_est,
                "successful_hits_per_kill": hits_per_kill,
                "attacks_per_kill": attacks_per_kill,
                "outputs": drops,
                "value": value,
                "hp": hp,
                "enemy_requirements": enemy.get("Requirements") or [],
                "context": {"animal": None, "item": None},
            })

    direct_lookup = {
        (activity["enemy"], activity["player_key"]): activity
        for activity in direct_activities
    }
    nonquest_enemies = set()
    nonquest_area_sources = defaultdict(list)
    nonquest_dungeon_sources = defaultdict(list)
    for area in mp.OBJ.get("CombatArea", []):
        if mp.short(area.get("Category")) == "Quests":
            continue
        for enemy_id in area.get("Enemies") or []:
            enemy_id = mp.short(enemy_id)
            nonquest_enemies.add(enemy_id)
            if area.get("Id") not in nonquest_area_sources[enemy_id]:
                nonquest_area_sources[enemy_id].append(area.get("Id"))
    for dungeon in mp.OBJ.get("Dungeon", []):
        if mp.short(dungeon.get("Category")) == "Quests":
            continue
        for wave in dungeon.get("Enemies") or []:
            for option in wave.get("Enemies") or []:
                enemy_id = mp.short(option.get("Enemy"))
                nonquest_enemies.add(enemy_id)
                if dungeon.get("Id") not in nonquest_dungeon_sources[enemy_id]:
                    nonquest_dungeon_sources[enemy_id].append(dungeon.get("Id"))
    for activity in direct_activities:
        activity["all_areas"] = list(nonquest_area_sources.get(activity["enemy"], []))
        activity["all_dungeons"] = list(nonquest_dungeon_sources.get(activity["enemy"], []))

    accessible_area_enemies = set()
    accessible_area_sources = defaultdict(list)
    for area in mp.OBJ.get("CombatArea", []):
        if mp.short(area.get("Category")) == "Quests":
            continue
        if not _requirements_met(ctx, area.get("UnlockRequirements")):
            continue
        for enemy_id in area.get("Enemies") or []:
            enemy_id = mp.short(enemy_id)
            accessible_area_enemies.add(enemy_id)
            if area.get("Id") not in accessible_area_sources[enemy_id]:
                accessible_area_sources[enemy_id].append(area.get("Id"))

    dungeon_cycles = {}
    accessible_dungeons = []
    for dungeon in mp.OBJ.get("Dungeon", []):
        if mp.short(dungeon.get("Category")) == "Quests":
            continue
        if not _requirements_met(ctx, dungeon.get("UnlockRequirements")):
            continue
        accessible_dungeons.append(dungeon)
        for profile_key in cc.PROFILES:
            run_time = 0.0
            occurrences = defaultdict(float)
            valid = True
            for wave in dungeon.get("Enemies") or []:
                options = wave.get("Enemies") or []
                count = float(wave.get("Count") or 0)
                total_weight = sum(float(option.get("Weight") or 0) for option in options)
                if count <= 0 or total_weight <= 0:
                    continue
                for option in options:
                    enemy_id = mp.short(option.get("Enemy"))
                    expected = count * float(option.get("Weight") or 0) / total_weight
                    base = direct_lookup.get((enemy_id, profile_key))
                    if not base or not _requirements_met(
                            ctx, base.get("enemy_requirements") or [],
                            base.get("player_style")):
                        valid = False
                        break
                    run_time += float(base["cycle_time"]) * expected
                    occurrences[enemy_id] += expected
                if not valid:
                    break
            if not valid or run_time <= 0:
                continue
            for enemy_id, expected_kills in occurrences.items():
                if expected_kills <= 0:
                    continue
                key = (enemy_id, profile_key)
                candidate = run_time / expected_kills
                if key not in dungeon_cycles or candidate < dungeon_cycles[key][0]:
                    dungeon_cycles[key] = (candidate, dungeon.get("Id"), run_time)

    base_activities = []
    for activity in direct_activities:
        enemy_id = activity["enemy"]
        player_key = activity["player_key"]
        if not _requirements_met(
                ctx, activity.get("enemy_requirements") or [], activity.get("player_style")):
            continue
        if enemy_id in accessible_area_enemies:
            final = dict(activity)
            final["source"] = "area"
            final["areas"] = list(accessible_area_sources.get(enemy_id, []))
            base_activities.append(final)
            continue
        dungeon = dungeon_cycles.get((enemy_id, player_key))
        if dungeon:
            run_cycle, dungeon_id, run_time = dungeon
            final = dict(activity)
            ratio = (
                float(final.get("cycle_time") or 0.0) / run_cycle
                if run_cycle > 0 else 1.0
            )
            final["cycle_time"] = run_cycle
            final["time"] = run_cycle
            final["kill_rate"] = 1.0 / run_cycle
            final["dps"] = float(final.get("hp") or 0.0) / run_cycle
            final["evade_rate"] = float(final.get("evade_rate") or 0.0) * ratio
            final["source"] = "dungeon"
            final["dungeon"] = dungeon_id
            final["dungeon_run_time"] = run_time
            base_activities.append(final)

    cache = {
        "base": base_activities,
        "all": direct_activities,
        "nonquest_enemies": nonquest_enemies,
        "loadouts": styles,
        "active": active,
        "saved": saved,
        "levels": levels,
    }
    ctx["combat"] = cache
    ctx["combat_equipment"] = active
    ctx["combat_loadouts"] = saved
    return cache


def _combat_xp_share(skill):
    if skill == "Hitpoints":
        return 0.133
    if skill == "Prayer":
        return 0.0
    return 0.4


def _combat_allowed_styles(skill):
    if skill in ("Attack", "Strength", "Defence"):
        return {"melee"}
    if skill == "Ranged":
        return {"ranged"}
    if skill == "Magic":
        return {"magic"}
    return {"melee", "ranged", "magic"}


def _combat_profile(ctx, skill, mods, rank_index):
    cache = _prepare_combat(ctx)
    xp_mult = _xp_mult(mods, skill)
    activities = []
    for base in cache["base"]:
        if skill in ("Attack", "Strength", "Defence", "Hitpoints", "Ranged", "Magic"):
            share = float((base.get("player_xp") or {}).get(skill, 0.0))
            if share <= 0:
                continue
        elif skill == "Slayer":
            share = 0.4
        elif skill == "Prayer":
            share = 0.0
        else:
            continue
        activity = dict(base)
        activity["xp"] = share * float(base.get("hp") or 0.0) * xp_mult
        activities.append(activity)
    profile = _profile_rates(activities)
    theory_activities = []
    for base in cache.get("all") or []:
        if base["enemy"] not in (cache.get("nonquest_enemies") or set()):
            continue
        if skill in ("Attack", "Strength", "Defence", "Hitpoints", "Ranged", "Magic"):
            share = float((base.get("player_xp") or {}).get(skill, 0.0))
            if share <= 0:
                continue
        elif skill == "Slayer":
            share = 0.4
        elif skill == "Prayer":
            share = 0.0
        else:
            continue
        if not _requirements_met(ctx, base.get("enemy_requirements") or [], base["player_style"]):
            continue
        activity = dict(base)
        activity["xp"] = share * float(base.get("hp") or 0.0) * xp_mult
        activity["source"] = "theory"
        theory_activities.append(activity)
    profile["theory_activities"] = theory_activities
    return profile


def build_base_profile(ctx, skill, rank_index):
    mods = _skill_mods(ctx, skill, rank_index)
    if skill == "Cooking":
        profile = _cooking_profile(ctx, skill, mods, rank_index)
    elif skill == "Firemaking":
        profile = _firemaking_profile(ctx, skill, mods, rank_index)
    elif skill in ("Smithing", "Crafting", "Fletching", "Runecrafting", "Beastcrafting"):
        profile = _artisan_profile(ctx, skill, mods, rank_index)
    elif skill == "Herblore":
        profile = _herblore_profile(ctx, skill, mods, rank_index)
    elif skill == "Farming":
        profile = _farming_profile(ctx, skill, mods, rank_index)
    elif skill == "Thieving":
        profile = _thieving_profile(ctx, skill, mods, rank_index)
    elif skill == "Agility":
        profile = _agility_profile(ctx, skill, mods, rank_index)
    elif skill == "Hunting":
        profile = _hunting_profile(ctx, skill, mods, rank_index)
    elif skill == "Astrology":
        profile = _astrology_profile(ctx, skill, mods, rank_index)
    elif skill == "Ranching":
        profile = _ranching_profile(ctx, skill, mods, rank_index)
    elif skill in ("Attack", "Strength", "Defence", "Hitpoints", "Ranged", "Magic",
                   "Slayer", "Prayer"):
        profile = _combat_profile(ctx, skill, mods, rank_index)
    else:
        profile = _profile_rates([])
    if skill not in _COMBAT_SKILLS:
        current_level = int(ctx["skills"].get(skill, (0, 1))[1])
        activities = profile.get("activities") or []
        unlocked = [
            activity for activity in activities
            if int(activity.get("level") or 0) <= current_level
        ]
        if len(unlocked) != len(activities):
            profile.update(_profile_rates(unlocked))
    pet = mp._skill_pet(skill)
    scale = mp.PET_TRIGGER_SCALE.get(pet) if pet else None
    if pet and scale:
        profile["pet_rate"] = profile["xp_rate"] / scale
    else:
        profile["pet_rate"] = 0.0
    profile["mods"] = mods
    return profile


def _activity_matches(activity, data):
    context = activity.get("context") or {}
    recipe = mp.short(data.get("Recipe"))
    if recipe and context.get("recipe") != recipe:
        return False
    category = mp.short(data.get("Category"))
    if category and context.get("category") != category:
        return False
    subcategory = mp.short(data.get("Subcategory"))
    if subcategory and context.get("subcategory") != subcategory:
        return False
    return True


_COMBAT_SKILLS = {
    "Attack", "Strength", "Defence", "Hitpoints", "Ranged", "Magic",
    "Slayer", "Prayer",
}
_COMBAT_GOAL_TYPES = {
    "CombatKillEnemy", "CombatDamageEnemy", "CombatEvadeAttacks",
    "CombatSingleHitDamage", "CombatKillEnemyTime",
}


def _combat_activity_matches(activity, data):
    enemy_id = mp.short(data.get("Enemy"))
    if enemy_id and activity.get("enemy") != enemy_id:
        return False
    player_style = (mp.short(data.get("PlayerCombatStyle")) or "").lower()
    if player_style and activity.get("player_style") != player_style:
        return False
    player_stance = (mp.short(data.get("PlayerStance")) or "").lower()
    if player_stance and player_stance != (activity.get("player_stance") or "").lower():
        return False
    for condition in data.get("Conditions") or []:
        cond_type = mp.short(condition.get("Type"))
        cond_data = condition.get("Data") or {}
        if cond_type == "EnemyCombatLevelCondition":
            low = cond_data.get("MinCombatLevel")
            high = cond_data.get("MaxCombatLevel")
            level = activity.get("enemy_level")
            if low is not None and level < float(low):
                return False
            if high is not None and level > float(high):
                return False
        elif cond_type == "CharacterUsingCombatStyle":
            style = mp.short(cond_data.get("Style"))
            component = cond_data.get("Component") or {}
            target = mp.short(component.get("Component"))
            if target == "Enemy":
                if style not in (activity.get("enemy_styles") or set()):
                    return False
            elif target == "Player":
                if (style or "").lower() != activity.get("player_style"):
                    return False
        elif cond_type == "CharacterUsingStance":
            stance = mp.short(cond_data.get("Stance"))
            component = cond_data.get("Component") or {}
            target = mp.short(component.get("Component"))
            if target == "Player":
                if (stance or "").lower() != (activity.get("player_stance") or "").lower():
                    return False
            elif target == "Enemy":
                if stance not in (activity.get("enemy_stances") or set()):
                    return False
        elif cond_type == "CharacterHasArmour":
            component = cond_data.get("Component") or {}
            if mp.short(component.get("Component")) == "Enemy":
                armour = float(activity.get("enemy_armour") or 0.0)
                if cond_data.get("MinArmour") is not None and armour < float(cond_data["MinArmour"]):
                    return False
                if cond_data.get("MaxArmour") is not None and armour > float(cond_data["MaxArmour"]):
                    return False
        elif cond_type == "CharacterHasWard":
            component = cond_data.get("Component") or {}
            if mp.short(component.get("Component")) == "Enemy":
                ward = float(activity.get("enemy_ward") or 0.0)
                if cond_data.get("MinWard") is not None and ward < float(cond_data["MinWard"]):
                    return False
                if cond_data.get("MaxWard") is not None and ward > float(cond_data["MaxWard"]):
                    return False
        elif cond_type == "FightingSlayerTask":
            continue
    return True


def _combat_goal_rate(typ, activity, data):
    name = _combat_target_text(activity)
    conditions = _task_conditions_text(data)
    if conditions:
        name += "｜" + conditions
    if typ == "CombatKillEnemy":
        return float(activity.get("kill_rate") or 0.0), "击杀 %s" % name
    if typ == "CombatDamageEnemy":
        return float(activity.get("dps") or 0.0), "伤害 %s" % name
    if typ == "CombatEvadeAttacks":
        return float(activity.get("evade_rate") or 0.0), "闪避 %s" % name
    if typ == "CombatSingleHitDamage":
        min_damage = float(data.get("MinDamage") or 0.0)
        max_hit = float(activity.get("player_max_hit") or 1.0)
        if max_hit < min_damage:
            return 0.0, "单次高伤害 %s" % name
        probability = (max_hit - min_damage + 1.0) / max_hit
        hits = float(activity.get("successful_hits_per_kill") or 1.0)
        cycle = float(activity.get("cycle_time") or activity.get("time") or 1.0)
        return hits * probability / cycle, "单次高伤害 %s" % name
    if typ == "CombatKillEnemyTime":
        limit = float(data.get("TimeMS") or 0.0) / 1000.0
        if float(activity.get("kill_time") or 1e18) <= limit:
            return float(activity.get("kill_rate") or 0.0), "限时击杀 %s" % name
        return 0.0, "限时击杀 %s" % name
    return 0.0, "战斗"


def _theory_goal_seconds(profile, typ, data):
    if mp.short(data.get("Enemy")):
        return None
    best = None
    for activity in profile.get("theory_activities") or []:
        if not _combat_activity_matches(activity, data):
            continue
        rate, action = _combat_goal_rate(typ, activity, data)
        if rate <= 0:
            continue
        candidate = (rate, action, _enemy_label_zh(activity.get("enemy") or ""))
        if best is None or rate > best[0]:
            best = candidate
    if best is None:
        return None
    return 1.0 / best[0], best[1], best[2]


def _goal_seconds(skill, data, typ, profile):
    activities = profile.get("activities") or []
    if typ == "ActionGainItemValue":
        rate = profile.get("value_rate", 0.0)
        return (1.0 / rate if rate > 0 else None), "最高物品价值行动"
    if skill == "Cooking":
        if typ == "CookRecipe":
            matches = [a for a in activities if _activity_matches(a, data)]
            if not matches:
                return None, "烹饪"
            if data.get("UseOutputQuantity"):
                best = max(matches, key=lambda a: sum(a["outputs"].values()) / a["time"])
                rate = sum(best["outputs"].values()) / best["time"]
            else:
                best = max(matches, key=lambda a: a["success"] / a["time"])
                rate = best["success"] / best["time"]
            return (1.0 / rate if rate > 0 else None), best["name"]
        if typ == "PreserveCookingItem":
            best = max(activities, key=lambda a: a.get("preserve", 0.0) / a["time"], default=None)
            if best and best.get("preserve", 0.0) > 0:
                return 1.0 / (best["preserve"] / best["time"]), best["name"]
            return None, "保存烹饪材料"
    if skill == "Firemaking" and typ == "FiremakingBurnRecipe":
        matches = [a for a in activities if _activity_matches(a, data)]
        if matches:
            best = min(matches, key=lambda a: a["time"])
            return best["time"], best["name"]
    if skill in ("Smithing", "Crafting", "Fletching", "Runecrafting", "Beastcrafting"):
        matches = [a for a in activities if _activity_matches(a, data)]
        if typ == "ArtisanCreateRecipeGoalCategory":
            goal_category = mp.short(data.get("GoalCategory"))
            matches = [a for a in matches if goal_category in (a.get("goal_categories") or [])]
        if typ == "ArtisanCreateRecipe":
            if matches:
                use_qty = bool(data.get("UseOutputQuantity"))
                def rate(a):
                    units = sum(a["outputs"].values()) if use_qty else 1.0
                    return units / a["time"]
                best = max(matches, key=rate)
                r = rate(best)
                return (1.0 / r if r > 0 else None), best["name"]
        elif typ == "ArtisanCreateRecipeGoalCategory" and matches:
            best = max(matches, key=lambda a: 1.0 / a["time"])
            return best["time"], best["name"]
        elif typ == "ArtisanCompleteStep" and matches:
            best = max(matches, key=lambda a: a["steps"] * (1 - a.get("skip", 0.0)) / a["time"])
            r = best["steps"] * (1 - best.get("skip", 0.0)) / best["time"]
            return (1.0 / r if r > 0 else None), best["name"]
        elif typ == "ArtisanSkipStep" and matches:
            best = max(matches, key=lambda a: a["steps"] * a.get("skip", 0.0) / a["time"])
            r = best["steps"] * best.get("skip", 0.0) / best["time"]
            return (1.0 / r if r > 0 else None), best["name"]
        elif typ == "ArtisanPreserveItem":
            item = mp.short(data.get("Item"))
            matches = [a for a in matches if item in (a.get("ingredients") or {})]
            if matches:
                def rate(a):
                    qty = a["ingredients"].get(item, 0.0)
                    return a.get("preserve", 0.0) * qty / a["time"]
                best = max(matches, key=rate)
                r = rate(best)
                return (1.0 / r if r > 0 else None), best["name"]
        return None, "当前没有已解锁的匹配配方"
    if skill == "Herblore":
        matches = [a for a in activities if _activity_matches(a, data)]
        if typ == "HerbloreBrewPotionGroup":
            group = mp.short(data.get("PotionGroup"))
            potency = mp.short(data.get("Potency"))
            matches = [a for a in matches if a.get("potion_group") == group
                       and (not potency or a.get("potency") == potency)]
        if typ == "HerbloreBrewPotionCategory":
            category = mp.short(data.get("Category"))
            potency = mp.short(data.get("Potency"))
            matches = [a for a in matches if (a.get("context") or {}).get("category") == category
                       and (not potency or a.get("potency") == potency)]
        if typ in ("HerbloreBrewPotionGroup", "HerbloreBrewPotionCategory") and matches:
            def rate(a):
                return sum(a["outputs"].values()) / a["time"]
            best = max(matches, key=rate)
            r = rate(best)
            return (1.0 / r if r > 0 else None), best["name"]
        if typ == "PreserveHerbloreItem":
            item = mp.short(data.get("Item"))
            matches = [a for a in matches if item in (a.get("ingredients") or {})]
            if matches:
                def rate(a):
                    qty = a["ingredients"].get(item, 0.0)
                    return a.get("preserve", 0.0) * qty / a["time"]
                best = max(matches, key=rate)
                r = rate(best)
                return (1.0 / r if r > 0 else None), best["name"]
    if skill == "Farming" and typ == "FarmingHarvestRecipe":
        matches = [a for a in activities if _activity_matches(a, data)]
        if matches:
            best = min(matches, key=lambda a: a["time"])
            return best["time"], best["name"]
    if skill == "Thieving" and typ == "ThievingPickpocketTargetType":
        target_type = mp.short(data.get("TargetType"))
        location = mp.short(data.get("Location"))
        matches = [
            a for a in activities
            if (not target_type or a.get("target_type") == target_type)
            and (not location or a.get("location") == location)
        ]
        if matches:
            best = max(matches, key=lambda a: a["success"] / a["time"])
            rate = best["success"] / best["time"]
            return (1.0 / rate if rate > 0 else None), best["name"]
    if skill == "Hunting":
        if typ == "HuntingTrapAnimal":
            animal = mp.short(data.get("Animal"))
            matches = [a for a in activities if a.get("animal") == animal]
            if matches:
                best = min(matches, key=lambda a: a["time"])
                return best["time"], best["name"]
        if typ == "HuntingTrapAnimalLocation":
            location = mp.short(data.get("Location"))
            matches = [a for a in activities if a.get("location") == location]
            if matches:
                best = min(matches, key=lambda a: a["time"])
                return best["time"], best["name"]
    if skill in _COMBAT_SKILLS:
        candidates = [
            activity for activity in activities
            if _combat_activity_matches(activity, data)
        ]
        if not candidates:
            return None, "战斗"
        best_rate = 0.0
        best_action = "战斗"
        for activity in candidates:
            rate, action = _combat_goal_rate(typ, activity, data)
            if rate > best_rate:
                best_rate = rate
                best_action = action
        if best_rate > 0:
            return 1.0 / best_rate, best_action
        return None, best_action
    return None, ""


def missing_item_owned(ctx, skill, item):
    if (ctx.get("bank") or {}).get(item, 0) > 0:
        return True
    if item in (ctx.get("equipped") or {}).get(skill, set()):
        return True
    for items in (ctx.get("equipped") or {}).values():
        if item in items:
            return True
    if item in (ctx.get("combat_equipment") or []):
        return True
    for items in (ctx.get("combat_loadouts") or {}).values():
        if item in items:
            return True
    return False


def _task_seconds(ctx, skill, entry, profile, level, xp, bank):
    data = entry.get("data") or {}
    typ = entry.get("typ")
    current = float(entry.get("current") or 0.0)
    target = float(entry.get("target") or 0.0)
    if entry.get("done"):
        return 0.0, "", None
    remaining = max(0.0, target - current)
    if entry.get("kind") == "condition":
        if typ == "ItemStatistic":
            rate = profile.get("item_rates", {}).get(mp.short(data.get("Item")), 0.0)
            if rate > 0:
                return remaining / rate, "获取 %s" % mp._item_name(mp.short(data.get("Item"))), None
            return None, "", "需要物品 %s" % mp._item_name(mp.short(data.get("Item")))
        if typ == "Level":
            rate = profile.get("xp_rate", 0.0)
            needed = max(0.0, mp.xp_for_level(target) - xp)
            if rate > 0:
                return needed / rate, "练级至 Lv %s" % mp._fmt_number(target), None
            return None, "", "需要练级"
        if typ == "PetUnlocked":
            rate = profile.get("pet_rate", 0.0)
            if rate > 0:
                return remaining / rate, "等待宠物 %s" % mp._display(
                    mp.PETS.get(mp.short(data.get("Pet")) or "", {}),
                    mp.short(data.get("Pet"))), None
            return None, "", "宠物未解锁"
        if typ == "AgilityTechniqueLevel":
            technique = mp.short(data.get("Technique"))
            target_xp = ap.tech_xp_for_level(int(target))
            current_xp = float((ctx.get("agility_tech_xp") or {}).get(technique, 0.0))
            rate = 0.0
            for activity in profile.get("activities") or []:
                rate = max(rate, float(activity.get("technique_rates", {}).get(technique, 0.0)))
            if rate > 0:
                return max(0.0, target_xp - current_xp) / rate, "训练 %s 技巧" % technique, None
            return None, "", "需要技巧 %s" % technique
        if typ == "AgilityNumTechniquesLevel":
            target_level = int(data.get("Level") or 0)
            needed = int(data.get("NumTechniques") or 0) - int(round(current))
            if needed <= 0:
                return 0.0, "技巧等级", None
            times = []
            for technique, xp in (ctx.get("agility_tech_xp") or {}).items():
                current_level = int((ctx.get("agility_tech_levels") or {}).get(technique, 1))
                if current_level >= target_level:
                    continue
                rate = 0.0
                for activity in profile.get("activities") or []:
                    rate = max(rate, float(activity.get("technique_rates", {}).get(technique, 0.0)))
                if rate <= 0:
                    continue
                deficit = ap.tech_xp_for_level(target_level) - float(xp)
                times.append(max(0.0, deficit) / rate)
            if len(times) < needed:
                return None, "", "技巧等级不足"
            times.sort()
            return max(times[:needed]), "提升技巧等级", None
        if typ == "AgilityCourseStatistic":
            course = mp.short(data.get("Course"))
            rate = max(
                (float(activity.get("laps_per_second") or 0.0)
                 for activity in profile.get("activities") or []
                 if activity.get("course") == course),
                default=0.0,
            )
            if rate > 0:
                return remaining / rate, "完成 %s" % course, None
            return None, "", "需要路线 %s" % course
        if typ == "HuntingAnimalSpecies":
            species = mp.short(data.get("Species"))
            rate = 0.0
            for activity in profile.get("activities") or []:
                rate = max(
                    rate,
                    float((activity.get("rare_species") or {}).get(species, 0.0))
                    / float(activity.get("time") or 1.0),
                )
            if rate > 0:
                return remaining / rate, "捕获 %s" % species, None
            return None, "", "需要稀有物种 %s" % species
        if typ in ("AstrologyMajorNodeUnlockCount", "AstrologyMinorNodeUnlockCount"):
            cid = mp.short(data.get("Constellation"))
            if typ == "AstrologyMajorNodeUnlockCount":
                target_minors = int(target) * int(profile.get("minor_per_major") or 4)
            else:
                target_minors = int(target)
            seconds = _astro_time_for_minors(
                profile.get("astrology_state") or {},
                cid,
                target_minors,
                float(profile.get("interval") or 3.0),
                float(profile.get("pct_knowledge") or 0.0),
                profile.get("thresholds") or [],
                float(profile.get("pct_per_node") or 0.0),
            )
            if seconds is not None:
                return seconds, "研究 %s" % cid, None
            return None, "", "需要占星节点 %s" % cid
        if typ == "ValueStatistic":
            stat_name = mp.short(data.get("Statistic"))
            if stat_name == "AstrologyTotalMinorNodesUnlocked":
                mode = "Minor"
            elif stat_name == "AstrologyTotalMajorNodesUnlocked":
                mode = "Major"
            else:
                return None, "", "未建模占星统计 %s" % stat_name
            seconds = _astro_total_nodes_time(
                ctx, profile.get("astrology_state") or {}, int(target), mode, profile)
            if seconds is not None:
                return seconds, "研究星座", None
            return None, "", "需要占星节点"
        if typ == "AstrologyEventStatistic":
            event = mp.short(data.get("Event"))
            rate = max(
                (float((activity.get("event_rates") or {}).get(event, 0.0))
                 for activity in profile.get("activities") or []),
                default=0.0,
            )
            if rate > 0:
                return remaining / rate, "观测 %s" % event, None
            return None, "", "需要占星事件 %s" % event
        if typ == "RanchingAnimalStatistic":
            animal = mp.short(data.get("Animal"))
            rate = max(
                (float(activity.get("animal_time_rate") or 0.0)
                 for activity in profile.get("activities") or []
                 if activity.get("animal") == animal),
                default=0.0,
            )
            if rate > 0:
                return remaining / rate, "饲养 %s" % animal, None
            return None, "", "需要牧场动物 %s" % animal
        return None, "", "未建模条件 %s" % typ
    if entry.get("kind") == "trigger":
        item = mp.short(data.get("Item"))
        if typ in ("EquipmentItemEquipped", "ToolbeltItemEquipped"):
            if item and missing_item_owned(ctx, skill, item):
                return 0.0, "装备 %s" % mp._item_name(item), None
            return None, "", "缺少装备 %s" % mp._item_name(item)
        return None, "", "未建模触发条件 %s" % typ
    if entry.get("kind") == "goal":
        if typ == "Level":
            rate = profile.get("xp_rate", 0.0)
            needed = max(0.0, mp.xp_for_level(target) - xp)
            if rate > 0:
                return needed / rate, "练级至 Lv %s" % mp._fmt_number(target), None
            return None, "", "需要练级"
        one_second, action = _goal_seconds(skill, data, typ, profile)
        if one_second is None:
            if skill in _COMBAT_SKILLS and typ in _COMBAT_GOAL_TYPES:
                theory = _theory_goal_seconds(profile, typ, data)
                if theory is not None:
                    entry["theory_seconds"] = remaining * theory[0]
                    entry["theory_action"] = theory[1]
                    entry["theory_enemy"] = theory[2]
                    return None, action or "", "当前没有符合条件的已解锁敌人（理论参考已计算）"
                if mp.short(data.get("Enemy")):
                    enemy_id = mp.short(data.get("Enemy"))
                    if not any(
                            activity.get("enemy") == enemy_id
                            for activity in (profile.get("activities") or [])):
                        return None, action or "", "敌人尚未解锁"
                if typ == "CombatSingleHitDamage":
                    max_hit = max(
                        (float(activity.get("player_max_hit") or 0.0)
                         for activity in (profile.get("activities") or [])),
                        default=0.0,
                    )
                    if max_hit < float(data.get("MinDamage") or 0.0):
                        return None, action or "", "当前装备单次伤害上限不足"
                if typ == "CombatKillEnemyTime":
                    return None, action or "", "当前装备无法满足限时击杀"
                return None, action or "", "当前没有符合条件的已解锁敌人或装备不达标"
            return None, action or "", "未建模目标 %s" % typ
        return remaining * one_second, action, None
    return None, "", "未建模任务"


def build_generic_route(ctx, skill, state, profile, rank_index, level, xp):
    entries = state["entries"]
    for entry in entries:
        seconds, action, blocker = _task_seconds(
            ctx, skill, entry, profile, level, xp, ctx.get("bank") or {})
        entry["seconds"] = seconds
        entry["action"] = action
        entry["blocker"] = blocker
    timed = [e for e in entries if not e["done"] and e.get("seconds") is not None]
    timed.sort(
        key=lambda e: (
            1 if e["seconds"] <= 0 else 0,
            e["points"] / max(float(e["seconds"]), 1e-9),
            e["points"],
        ),
        reverse=True,
    )
    route = []
    cumulative_points = state["current_points"]
    cumulative_seconds = 0.0
    for index, entry in enumerate(timed, start=1):
        seconds = float(entry["seconds"])
        cumulative_seconds += seconds
        cumulative_points += entry["points"]
        route.append({
            "action": entry.get("action") or entry.get("label") or "",
            "kind": "generic",
            "seconds": seconds,
            "tasks": [{
                "id": entry["id"],
                "label": entry.get("label") or entry["id"],
                "points": entry["points"],
                "current": entry.get("current"),
                "target": entry.get("target"),
            }],
            "points": entry["points"],
            "cum_points": cumulative_points,
            "cum_seconds": cumulative_seconds,
            "level": level,
            "level_up": False,
            "index": index,
        })
    end_states = {}
    ranks = mp._rank_info(skill)
    total_points = state["total_points"]
    for rank in ranks:
        target = int(mp.math.ceil(total_points * float(rank.get("PointPercentRequired") or 0)))
        for index, event in enumerate(route, start=1):
            if event["cum_points"] >= target:
                end_states[target] = {
                    "end_event": index,
                    "seconds": event["cum_seconds"],
                }
                break
    nodes, current_rank_idx = mp._build_nodes(skill, total_points, state["current_points"], end_states)
    blocked = [e for e in entries if not e["done"] and e.get("seconds") is None]
    if blocked:
        blocked_labels = [e.get("label") or e["id"] for e in sorted(blocked, key=lambda e: e["points"], reverse=True)]
        for node in nodes:
            if node.get("error"):
                sample = "、".join(blocked_labels[:5])
                more = " 等 %d 项" % len(blocked_labels) if len(blocked_labels) > 5 else ""
                node["error"] = "尚缺可计算的任务：%s%s" % (sample, more)
                node["blockers"] = len(blocked_labels)
                if route:
                    node["partial_end"] = len(route)
                    node["partial_seconds"] = route[-1]["cum_seconds"]
                    node["partial_points"] = route[-1]["cum_points"]
    return route, nodes, current_rank_idx, blocked


def _condition_task_label(typ, progress):
    base = progress["label"]
    target = progress["target"]
    if typ == "Level":
        return "达到 Lv %s" % mp._fmt_number(target)
    if typ == "PetUnlocked":
        return base
    if typ == "AgilityTechniqueLevel":
        return "%s 达到 Lv %s" % (base, mp._fmt_number(target))
    if typ in ("AstrologyEventStatistic", "AgilityCourseStatistic"):
        return "%s %s 次" % (base, mp._fmt_number(target))
    return "%s %s" % (base, mp._fmt_number(target))


def _goal_task_label(skill, typ, data, threshold):
    def nm(field, pool=None):
        value = mp.short(data.get(field))
        if not value:
            return ""
        if pool == "item":
            return mp._item_name(value)
        return mp._recipe_display(value)

    n = mp._fmt_number(threshold)
    if typ == "WoodcuttingCutTree":
        return "砍伐 %s %s 次" % (nm("Recipe"), n)
    if typ == "FishingFishRecipe":
        return "钓获 %s %s 次" % (nm("Recipe"), n)
    if typ == "MiningMineRock":
        return "开采 %s %s 次" % (nm("Recipe"), n)
    if typ == "WoodcuttingDamageTree":
        return "累计造成 %s 伤害" % n
    if typ == "WoodcuttingInstantCut":
        return "累计立即砍伐 %s 次" % n
    if typ == "MiningEarlyBreak":
        return "累计提前破岩 %s 次" % n
    if typ == "ActionGainItemValue":
        return "行动物品价值达到 %s" % n
    if typ == "CookRecipe":
        return "烹饪 %s %s 次" % (nm("Recipe"), n)
    if typ == "FiremakingBurnRecipe":
        return "燃烧 %s %s 次" % (nm("Recipe"), n)
    if typ == "FarmingHarvestRecipe":
        return "收获 %s %s 次" % (nm("Recipe"), n)
    if typ == "ArtisanCompleteStep":
        target = (mp.short(data.get("Recipe")) or mp.short(data.get("Subcategory"))
                  or mp.short(data.get("Category")))
        return "完成 %s 制作步骤 %s 次" % (mp._recipe_display(target), n)
    if typ == "ArtisanCreateRecipe":
        target = (mp.short(data.get("Recipe")) or mp.short(data.get("Subcategory"))
                  or mp.short(data.get("Category")))
        return "制作 %s %s 次" % (mp._recipe_display(target), n)
    if typ == "ArtisanCreateRecipeGoalCategory":
        target = mp.short(data.get("GoalCategory")) or "?"
        return "制作 %s %s 次" % (target, n)
    if typ == "ArtisanPreserveItem":
        return "保存 %s %s 次" % (nm("Item", "item"), n)
    if typ == "ArtisanSkipStep":
        return "跳过制作步骤 %s 次" % n
    if typ == "HerbloreBrewPotionGroup":
        return "酿造 %s %s 次（%s）" % (
            nm("PotionGroup"), n,
            mp._obj_display("HerblorePotionPotency", mp.short(data.get("Potency"))))
    if typ == "HerbloreBrewPotionCategory":
        return "酿造 %s %s 次（%s）" % (
            nm("Category"), n,
            mp._obj_display("HerblorePotionPotency", mp.short(data.get("Potency"))))
    if typ == "PreserveHerbloreItem":
        return "保存 %s %s 次" % (nm("Item", "item"), n)
    if typ == "PreserveCookingItem":
        return "保存烹饪物品 %s 次" % n
    if typ == "ThievingPickpocketTargetType":
        target = mp.short(data.get("TargetType"))
        location = mp.short(data.get("Location"))
        return "偷窃 %s @ %s %s 次" % (
            mp._recipe_display(target), mp._recipe_display(location), n)
    if typ == "HuntingTrapAnimal":
        return "捕获 %s %s 次" % (nm("Animal"), n)
    if typ == "HuntingTrapAnimalLocation":
        return "在 %s 捕获 %s 次" % (
            mp._recipe_display(mp.short(data.get("Location"))), n)
    if typ == "RanchingPetAnimal":
        target = mp.short(data.get("Animal")) or mp.short(data.get("Variant"))
        return "抚摸 %s %s 次" % (mp._recipe_display(target), n)
    if typ == "SpendPrayerCurrency":
        return "消耗祈祷点数 %s" % n
    if typ == "CombatKillEnemy":
        enemy = mp.short(data.get("Enemy"))
        target = _enemy_label_zh(enemy) if enemy else "符合条件的敌人"
        return "击杀 %s %s 次" % (target, n)
    if typ == "CombatDamageEnemy":
        return "对敌人造成 %s 伤害" % n
    if typ == "CombatEvadeAttacks":
        return "闪避攻击 %s 次" % n
    if typ == "CombatSingleHitDamage":
        return "单次造成至少 %s 伤害 %s 次" % (
            mp._fmt_number(data.get("MinDamage")), n)
    if typ == "CombatKillEnemyTime":
        enemy = mp.short(data.get("Enemy"))
        return "在 %s内击杀 %s %s 次" % (
            _fmt_kill_time(data.get("TimeMS")),
            _enemy_label_zh(enemy), n)
    if typ == "CombatHealFromAutoEat":
        return "自动进食恢复 %s 生命" % n
    if typ == "CombatStealHitpoints":
        return "偷取 %s 生命" % n
    if typ == "CombatDamageDealtByEffect":
        return "效果造成 %s 伤害" % n
    if typ == "CombatApplyEffect":
        return "施加 %s 效果 %s 次" % (mp.short(data.get("Effect")), n)
    if typ == "CombatDamageNegatedByWard":
        return "Ward 减免 %s 伤害" % n
    if typ == "Level":
        return "达到 Lv %s" % n
    if typ == "PetUnlocked":
        pet = mp.short(data.get("Pet"))
        return "解锁宠物 %s" % mp._display(mp.PETS.get(pet) or {}, pet)
    if typ in ("AstrologyMajorNodeUnlockCount", "AstrologyMinorNodeUnlockCount"):
        return "%s %s 节点达到 %s" % (
            mp.short(data.get("Constellation")),
            "Major" if typ == "AstrologyMajorNodeUnlockCount" else "Minor", n)
    if typ == "AstrologyEventStatistic":
        return "观测 %s %s 次" % (mp.short(data.get("Event")), n)
    if typ == "ValueStatistic":
        return "%s 达到 %s" % (mp.short(data.get("Statistic")), n)
    if typ == "AgilityTechniqueLevel":
        return "%s 技巧达到 Lv %s" % (mp.short(data.get("Technique")), n)
    if typ == "AgilityNumTechniquesLevel":
        return "%s 个技巧达到 Lv %s" % (
            mp._fmt_number(data.get("NumTechniques")), mp._fmt_number(data.get("Level")))
    if typ == "AgilityCourseStatistic":
        return "完成 %s %s 次" % (mp.short(data.get("Course")), n)
    if typ == "HuntingMaxLevelAnimals":
        return "Lv%s 动物数量达到 %s" % (mp._fmt_number(data.get("Level")), n)
    if typ == "HuntingUniqueRareSpeciesFound":
        return "发现稀有物种 %s 种" % n
    if typ == "HuntingUniqueCollectablesFound":
        return "发现收藏品 %s 种" % n
    if typ == "HuntingAnimalSpecies":
        return "捕获物种 %s %s 次" % (mp.short(data.get("Species")), n)
    if typ == "SlayerMasterStatistic":
        return "%s 大师任务完成 %s 次" % (mp.short(data.get("Master")), n)
    if typ == "RanchingAnimalStatistic":
        return "%s 存活统计达到 %s" % (mp.short(data.get("Animal")), n)
    if typ == "EquipmentItemEquipped":
        return "装备 %s" % nm("Item", "item")
    if typ == "ToolbeltItemEquipped":
        return "工具带装备 %s" % nm("Item", "item")
    if typ == "RanchingSameAnimalCount":
        return "同栏 %s 达到 %s 只" % (
            nm("Animal"), mp._fmt_number(data.get("MinimumCount")))
    return "%s %s" % (typ, n)


def _trigger_task_label(typ, data):
    return _goal_task_label("", typ, data, 1)


def generic_task_state(ctx, skill, component):
    entries = []
    total_points = 0
    current_points = 0
    unknown = []
    for task_id, raw in (component.get("tasks") or {}).items():
        task = mp.MASTERY_TASKS.get(task_id)
        if not task:
            unknown.append(task_id)
            continue
        category = mp.short(task.get("Category"))
        points = int((mp.CATEGORIES.get(category) or {}).get("BasePoints") or 1)
        total_points += points
        source = task.get("Goal") or task.get("ConditionGoal") or task.get("TriggerGoal") or {}
        typ = mp.short(source.get("Type") or "?")
        data = source.get("Data") or {}
        saved = mp._parse_task_region(raw)
        entry = {
            "id": task_id,
            "points": points,
            "category": category,
            "kind": "goal" if task.get("Goal") else (
                "condition" if task.get("ConditionGoal") else "trigger"),
            "typ": typ,
            "data": data,
            "current": 0.0,
            "target": 1.0,
            "done": False,
            "label": "",
        }
        if task.get("Goal"):
            current = float(saved[2] or 0.0)
            target = float(mp._task_threshold(typ, data) or 0.0)
            entry["current"] = current
            entry["target"] = target
            entry["done"] = bool(saved[3]) or current >= target
            entry["label"] = _goal_task_label(skill, typ, data, target) + _stance_suffix(data)
        elif task.get("ConditionGoal"):
            current, target, done, base = mp._condition_goal_progress(ctx, skill, typ, data)
            entry["current"] = current
            entry["target"] = target
            entry["done"] = bool(done)
            entry["label"] = _condition_task_label(typ, {"label": base, "target": target})
        else:
            done = bool(saved[5])
            entry["current"] = 1.0 if done else 0.0
            entry["target"] = 1.0
            entry["done"] = done
            entry["label"] = _trigger_task_label(typ, data)
        if entry["done"]:
            current_points += points
        entries.append(entry)
    return {
        "entries": entries,
        "total_points": total_points,
        "current_points": current_points,
        "unknown": unknown,
    }


def build_generic_skill_plan(ctx, skill, component):
    state = generic_task_state(ctx, skill, component)
    total_points = state["total_points"]
    current_points = state["current_points"]
    ranks = mp._rank_info(skill)
    level = int(ctx["skills"].get(skill, (0.0, 1))[1])
    xp = float(ctx["skills"].get(skill, (0.0, 1))[0])
    current_rank_idx = -1
    for index, rank in enumerate(ranks):
        target = int(mp.math.ceil(
            total_points * float(rank.get("PointPercentRequired") or 0)))
        if current_points >= target:
            current_rank_idx = index
    profile = build_base_profile(ctx, skill, current_rank_idx)
    route, nodes, current_rank_idx, blocked = build_generic_route(
        ctx, skill, state, profile, current_rank_idx, level, xp)
    final_points = current_points + sum(
        item["points"] for item in route)
    blocked_labels = [
        entry.get("label") or entry["id"]
        for entry in sorted(
            (item for item in state["entries"] if not item["done"] and item.get("seconds") is None),
            key=lambda item: item["points"],
            reverse=True,
        )
    ]
    return {
        "skill": skill,
        "label": mp.SKILL_LABELS.get(skill, skill),
        "level": level,
        "xp": float(ctx["skills"].get(skill, (0.0, 1))[0]),
        "current_points": current_points,
        "total_points": total_points,
        "current_rank_index": current_rank_idx,
        "current_rank": (ranks[current_rank_idx].get("DisplayName")
                         if 0 <= current_rank_idx < len(ranks) else None),
        "nodes": nodes,
        "route": route,
        "final_points": final_points,
        "ending_level": level,
        "sources": {},
        "tasks_used": len(state["entries"]),
        "groups": 0,
        "tasks": state["entries"],
        "unknown_tasks": state["unknown"],
        "model": "sequential",
        "blockers": len(blocked),
        "blocked_examples": blocked_labels[:8],
        "model_note": _model_note(skill),
    }


_COMBAT_SKILL_ORDER = [
    "Attack", "Strength", "Defence", "Hitpoints", "Ranged", "Magic", "Prayer", "Slayer",
]
_COMBAT_SYNERGY_TYPES = set(_COMBAT_GOAL_TYPES) | {"SpendPrayerCurrency"}


def _stance_xp_skills(stance_id):
    skills = []
    for stance in mp.OBJ.get("AttackStance", []):
        if mp.short(stance.get("Id")) != stance_id:
            continue
        for gain in stance.get("ExperienceGain") or []:
            component = gain.get("Component") or {}
            if mp.short(component.get("Component")) != "Experience":
                continue
            skill = mp.short(component.get("Entity"))
            if skill and skill not in skills:
                skills.append(skill)
        break
    skills.sort(key=lambda skill: (
        _COMBAT_SKILL_ORDER.index(skill) if skill in _COMBAT_SKILL_ORDER else 99))
    return skills


def _skill_brief(skill):
    return {"skill": skill, "label": mp.SKILL_LABELS.get(skill, skill)}


def _combat_synergy_group(activity, matched, tasks_by_id):
    skill_summary = {}
    tasks = []
    points = 0
    known_seconds = []
    point_rate = 0.0
    for entry in matched:
        task = tasks_by_id[entry["id"]]
        skill = task["skill"]
        item = skill_summary.setdefault(skill, {"count": 0, "points": 0})
        item["count"] += 1
        item["points"] += float(task.get("points") or 0.0)
        points += float(task.get("points") or 0.0)
        if entry.get("seconds") is not None:
            known_seconds.append(entry["seconds"])
            if entry["seconds"] > 0:
                point_rate += float(task.get("points") or 0.0) / entry["seconds"]
        tasks.append({
            "id": task["id"],
            "skill": skill,
            "skill_label": mp.SKILL_LABELS.get(skill, skill),
            "label": task.get("label") or task["id"],
            "category": task.get("category") or "",
            "points": float(task.get("points") or 0.0),
            "remaining": entry.get("remaining"),
            "seconds": entry.get("seconds"),
            "conditions": task.get("conditions") or "",
            "requires_prayer": bool(task.get("requires_prayer")),
            "requires_slayer": bool(task.get("requires_slayer")),
        })
    tasks.sort(key=lambda item: (
        _COMBAT_SKILL_ORDER.index(item["skill"])
        if item["skill"] in _COMBAT_SKILL_ORDER else 99,
        -item["points"],
        item["id"],
    ))
    return {
        "target": _activity_target_info(activity),
        "stance": activity.get("player_stance"),
        "style": _STYLE_ZH.get((activity.get("player_style") or "").capitalize(),
                               activity.get("player_style") or ""),
        "xp_skills": [_skill_brief(skill) for skill in
                      _stance_xp_skills(activity.get("player_stance") or "")],
        "skills": [
            {
                "skill": skill,
                "label": mp.SKILL_LABELS.get(skill, skill),
                "count": skill_summary[skill]["count"],
                "points": skill_summary[skill]["points"],
            }
            for skill in _COMBAT_SKILL_ORDER if skill in skill_summary
        ],
        "tasks": tasks,
        "points": points,
        "seconds": max(known_seconds) if known_seconds else None,
        "point_rate": point_rate * 3600.0,
        "skill_count": len(skill_summary),
        "needs_prayer": any(
            tasks_by_id[item["id"]].get("requires_prayer") for item in matched),
        "needs_slayer": any(
            tasks_by_id[item["id"]].get("requires_slayer") for item in matched),
        "unknown_time": any(entry.get("seconds") is None for entry in matched),
    }


def build_combat_synergy(ctx, plan):
    """Find current combat Mastery tasks that can progress in the same fight."""
    try:
        cache = ctx.get("combat") or _prepare_combat(ctx)
        tasks_by_id = {}
        for skill_plan in plan.get("skills", []):
            skill = skill_plan.get("skill")
            if skill not in _COMBAT_SKILL_ORDER:
                continue
            for task in skill_plan.get("tasks", []):
                if task.get("done") or task.get("kind") != "goal":
                    continue
                typ = task.get("typ")
                if typ not in _COMBAT_SYNERGY_TYPES:
                    continue
                if task.get("blocker") and typ != "SpendPrayerCurrency":
                    continue
                data = task.get("data") or {}
                remaining = max(
                    0.0,
                    float(task.get("target") or 0.0) - float(task.get("current") or 0.0),
                )
                if remaining <= 0:
                    continue
                conditions = data.get("Conditions") or []
                condition_types = {mp.short(item.get("Type")) for item in conditions}
                tasks_by_id[task["id"]] = {
                    "id": task["id"],
                    "skill": skill,
                    "typ": typ,
                    "label": task.get("label") or task["id"],
                    "category": task.get("category") or "",
                    "points": float(task.get("points") or 0.0),
                    "remaining": remaining,
                    "data": data,
                    "conditions": _task_conditions_text(data),
                    "requires_prayer": (
                        typ == "SpendPrayerCurrency" or "TotalPrayerCostActive" in condition_types
                    ),
                    "requires_slayer": "FightingSlayerTask" in condition_types,
                }
        if not tasks_by_id:
            return {"error": None, "stances": [], "groups": [],
                    "note": "当前没有可同时推进的目标型战斗专精任务。"}

        best_groups = {}
        for activity in cache.get("base") or []:
            matched = []
            for task_id, task in tasks_by_id.items():
                if not _combat_activity_matches(activity, task["data"]):
                    continue
                if task["typ"] == "SpendPrayerCurrency":
                    seconds = None
                else:
                    rate, _ = _combat_goal_rate(task["typ"], activity, task["data"])
                    if not rate or rate <= 0:
                        continue
                    seconds = task["remaining"] / rate
                matched.append({
                    "id": task_id,
                    "seconds": seconds,
                    "remaining": task["remaining"],
                })
            if len({task["skill"] for task in
                    (tasks_by_id[item["id"]] for item in matched)}) < 2:
                continue
            key = (
                activity.get("player_stance"),
                tuple(sorted(item["id"] for item in matched)),
            )
            known_seconds = [item["seconds"] for item in matched if item["seconds"] is not None]
            point_rate = sum(
                tasks_by_id[item["id"]]["points"] / item["seconds"]
                for item in matched
                if item["seconds"] is not None and item["seconds"] > 0
            )
            max_seconds = max(known_seconds) if known_seconds else None
            current = best_groups.get(key)
            if current is None or (point_rate, -(max_seconds or 0.0)) > (
                    current["point_rate"], -(current["max_seconds"] or 0.0)):
                best_groups[key] = {
                    "activity": activity,
                    "matched": matched,
                    "point_rate": point_rate,
                    "max_seconds": max_seconds,
                }

        groups = []
        for candidate in best_groups.values():
            group = _combat_synergy_group(
                candidate["activity"], candidate["matched"], tasks_by_id)
            if group["skill_count"] < 2:
                continue
            groups.append(group)
        groups.sort(key=lambda group: (
            -group["skill_count"],
            -group["point_rate"],
            -group["points"],
            group["seconds"] if group["seconds"] is not None else float("inf"),
        ))
        stance_groups = []
        for stance in mp.OBJ.get("AttackStance", []):
            stance_id = mp.short(stance.get("Id"))
            candidates = [group for group in groups if group["stance"] == stance_id]
            best = max(candidates, key=lambda group: (
                group["skill_count"], group["point_rate"], group["points"]), default=None)
            stance_groups.append({
                "stance": stance_id,
                "style": _STYLE_ZH.get(mp.short(stance.get("CombatStyle")),
                                       mp.short(stance.get("CombatStyle"))),
                "xp_skills": [_skill_brief(skill) for skill in _stance_xp_skills(stance_id)],
                "group": best,
            })
        shown_groups = list(groups[:12])
        shown_ids = {id(group) for group in shown_groups}
        for stance_group in stance_groups:
            group = stance_group.get("group")
            if group is not None and id(group) not in shown_ids:
                shown_groups.append(group)
                shown_ids.add(id(group))
        return {
            "error": None,
            "stances": stance_groups,
            "groups": shown_groups,
            "route": build_combat_route(ctx, plan),
            "note": (
                "可同时推进的专精任务按当前可执行目标准条件匹配；"
                "Prayer 任务需要消耗祈祷点数（本模型未估算消耗速度），"
                "Slayer 任务需要目标属于当前 Slayer 任务。"
                "技能经验是 AttackStance 实际分配，和专精任务可推进的技能不是同一概念："
                "例如 Block 可推进 Attack+Defence 专精任务，但只给 Defence+Hitpoints 经验；"
                "Crush/Powerful 可推进 Strength+Prayer 任务，但 Prayer 经验不来自战斗伤害；"
                "Slash 给 Attack+Strength 经验，但不会推进 Strength 的 Crush/Powerful 专精任务。"
                "任务后的方括号是 Mastery Guild 分类；游戏界面可能只显示当前所选分类，"
                "本页会列出所有分类。"
            ),
        }
    except Exception as exc:
        return {"error": str(exc), "stances": [], "groups": []}


_COMBAT_ROUTE_STEP_LIMIT = 999


def build_combat_route(ctx, plan):
    """Greedy cross-skill route over currently modeled, timed combat goals."""
    try:
        cache = ctx.get("combat") or _prepare_combat(ctx)
        tasks = {}
        for skill_plan in plan.get("skills", []):
            skill = skill_plan.get("skill")
            if skill not in _COMBAT_SKILL_ORDER:
                continue
            for task in skill_plan.get("tasks", []):
                if task.get("done") or task.get("kind") != "goal":
                    continue
                typ = task.get("typ")
                if typ not in _COMBAT_GOAL_TYPES:
                    continue
                if task.get("blocker"):
                    continue
                data = task.get("data") or {}
                condition_types = {
                    mp.short(item.get("Type")) for item in data.get("Conditions") or []
                }
                if condition_types & {"FightingSlayerTask", "TotalPrayerCostActive"}:
                    continue
                remaining = max(
                    0.0,
                    float(task.get("target") or 0.0) - float(task.get("current") or 0.0),
                )
                if remaining <= 0:
                    continue
                tasks[task["id"]] = {
                    "id": task["id"],
                    "skill": skill,
                    "skill_label": mp.SKILL_LABELS.get(skill, skill),
                    "typ": typ,
                    "label": task.get("label") or task["id"],
                    "category": task.get("category") or "",
                    "points": float(task.get("points") or 0.0),
                    "remaining": remaining,
                    "data": data,
                    "conditions": _task_conditions_text(data),
                }
        if not tasks:
            return {
                "error": None, "steps": [], "total_steps": 0, "total_points": 0.0,
                "total_seconds": 0.0, "start_tasks": 0, "remaining_tasks": 0,
                "remaining": [],
                "complete": True, "stop_reason": "all_done",
                "note": "当前没有可计时的目标型战斗专精任务。",
            }
        activity_entries = []
        for activity in cache.get("base") or []:
            entries = []
            for task_id, task in tasks.items():
                if not _combat_activity_matches(activity, task["data"]):
                    continue
                rate, _ = _combat_goal_rate(task["typ"], activity, task["data"])
                if rate and rate > 0:
                    entries.append((task_id, rate))
            if entries:
                activity_entries.append((activity, entries))
        active = {task_id: task["remaining"] for task_id, task in tasks.items()}
        steps = []
        total_seconds = 0.0
        total_points = 0.0
        stop_reason = "step_limit"
        for index in range(1, _COMBAT_ROUTE_STEP_LIMIT + 1):
            best = None
            for activity, entries in activity_entries:
                group = [(task_id, rate) for task_id, rate in entries
                         if task_id in active and active[task_id] > 0]
                if not group:
                    continue
                if len({tasks[task_id]["skill"] for task_id, _ in group}) < 2:
                    continue
                point_rate = sum(
                    tasks[task_id]["points"] * rate / active[task_id]
                    for task_id, rate in group
                )
                next_time = min(active[task_id] / rate for task_id, rate in group)
                if point_rate <= 0:
                    continue
                candidate = (point_rate, -next_time)
                if best is None or candidate > best["candidate"]:
                    best = {
                        "candidate": candidate,
                        "activity": activity,
                        "group": group,
                        "next_time": next_time,
                        "point_rate": point_rate,
                    }
            if best is None:
                stop_reason = "no_joint_group"
                break
            dt = max(0.0, best["next_time"])
            completed = []
            for task_id, rate in best["group"]:
                active[task_id] = max(0.0, active[task_id] - dt * rate)
                if active[task_id] <= 1e-7:
                    completed.append(task_id)
            if not completed:
                stop_reason = "no_completion"
                break
            step_points = 0.0
            step_tasks = []
            for task_id in completed:
                task = tasks[task_id]
                active.pop(task_id, None)
                step_points += task["points"]
                step_tasks.append({
                    "id": task_id,
                    "skill": task["skill"],
                    "skill_label": task["skill_label"],
                    "label": task["label"],
                    "category": task["category"],
                    "points": task["points"],
                    "conditions": task["conditions"],
                })
            total_seconds += dt
            total_points += step_points
            steps.append({
                "index": index,
                "stance": best["activity"].get("player_stance"),
                "style": _STYLE_ZH.get(
                    (best["activity"].get("player_style") or "").capitalize(),
                    best["activity"].get("player_style") or ""),
                "xp_skills": [
                    _skill_brief(skill)
                    for skill in _stance_xp_skills(best["activity"].get("player_stance") or "")
                ],
                "target": _activity_target_info(best["activity"]),
                "seconds": dt,
                "tasks": step_tasks,
                "points": step_points,
                "cum_points": total_points,
                "cum_seconds": total_seconds,
                "group_skill_count": len({
                    tasks[task_id]["skill"] for task_id, _ in best["group"]
                }),
            })
            if not active:
                stop_reason = "all_done"
                break
        remaining = [
            {
                "id": task_id,
                "skill": tasks[task_id]["skill"],
                "skill_label": tasks[task_id]["skill_label"],
                "label": tasks[task_id]["label"],
                "category": tasks[task_id]["category"],
                "conditions": tasks[task_id]["conditions"],
                "remaining": active[task_id],
            }
            for task_id in sorted(
                active,
                key=lambda key: (
                    _COMBAT_SKILL_ORDER.index(tasks[key]["skill"])
                    if tasks[key]["skill"] in _COMBAT_SKILL_ORDER else 99,
                    -active[key],
                ),
            )
        ]
        return {
            "error": None,
            "steps": steps,
            "total_steps": len(steps),
            "total_points": total_points,
            "total_seconds": total_seconds,
            "start_tasks": len(tasks),
            "remaining_tasks": len(active),
            "remaining": remaining,
            "complete": stop_reason == "all_done",
            "stop_reason": stop_reason,
            "note": (
                "按当前点/时贪心排列；只包含当前可执行、可计时的目标型战斗专精任务，"
                "且每次至少同时推进 2 个技能。"
                "已排除 Prayer/Slayer 条件任务、等级/宠物/未建模任务；"
                "每一步是下一次有任务完成的事件，同一步中其他任务也会同步推进但不单列；"
                "目标为当前可执行敌人，未模拟后续等级、专精阶级、装备与消耗品变化。"
            ),
        }
    except Exception as exc:
        return {"error": str(exc), "steps": [], "stances": [], "groups": []}


def _model_note(skill):
    if skill in ("Cooking", "Firemaking", "Smithing", "Fletching", "Crafting",
                 "Runecrafting", "Beastcrafting", "Herblore", "Farming"):
        return ("逐项估算：只使用当前技能等级已解锁的配方/动作，结合当前装备、专精阶级、宠物、占星、套装与数据中的产率；"
                "未逐步模拟等级解锁、后续换装与并行生产。")
    if skill == "Agility":
        return ("逐项估算：按当前技巧等级选择路线；未模拟技巧升级和路线切换对后续速度的影响。")
    if skill == "Astrology":
        return ("逐项估算：按当前星座知识与节点解锁进度折算；未模拟节点解锁后研究速度递增的完整顺序。")
    if skill == "Thieving":
        return ("逐项估算：按当前潜行/感知、掉落表与装备加成计算；未逐步模拟升级后的成功率变化。")
    if skill == "Hunting":
        return ("逐项估算：按当前陷阱、猎术等级、动物产物与稀有物种概率计算；"
                "未建模完整图鉴等级、收藏品和稀有物种发现序列。")
    if skill == "Ranching":
        return ("逐项估算：按历史购买/死亡/放生推算当前动物数量；"
                "未建模补购未拥有物种与抚摸事件。")
    if skill in ("Attack", "Strength", "Defence", "Hitpoints", "Ranged", "Magic"):
        return ("逐项估算：使用当前装备与等级，按 9 个攻击姿态、敌人护甲/守护/等级/风格和近战→远程→魔法→近战克制计算；"
                "已排除当前未解锁区域/地下城和任务专属区域/地下城的敌人，地下城敌人按完整跑本轮次折算；"
                "未模拟后续换装、消耗品、Boss 机制、效果/减免/祈祷点数等特殊战斗任务。")
    if skill == "Slayer":
        return ("逐项估算：使用当前装备/等级和攻击姿态的战斗效率；"
                "已排除当前未解锁区域/地下城和任务专属区域/地下城的敌人，地下城敌人按完整跑本轮次折算；"
                "未建模 Slayer 大师任务分配与任务完成数等特殊条件。")
    if skill == "Prayer":
        return ("逐项估算：战斗伤害/闪避与敌人掉落，攻击姿态与护甲/守护条件已检查；"
                "已排除当前未解锁区域/地下城和任务专属区域/地下城的敌人；"
                "未建模埋骨升级、祈祷点数消耗与部分特殊任务。")
    return "逐项估算。"
