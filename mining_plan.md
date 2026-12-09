# Mining 升级路线（Melvor Idle 2）

数据：`MelvorBase.json`（`Objects.MiningRecipe` 28 个矿点）  
机制：反编译 `GamesByMalcs.Melvor2.dll` 的 `MiningActionComponent` + 存档交叉验证  
当前存档：Shane，Mining **74 级**，XP **1,107,585**（2026-12-07）

## 1. 机制（与钓鱼不同）

- 所有矿点 `BaseInterval = 1500ms`。
- **XP 只在岩石破碎时结算**：`ActionTimerFiredHandler` 里 `AddStatsXp` 位于 `if (broken)` 分支；未破不给经验。
- 破岩率：

  ```
  p = clamp(BaseProductChance × (1 + Σ PercentIncreaseRockBreakChance), 0, 1)
  ```

- 进度条：每次未破 `progress += p`，`progress >= 0.9999` 必破。  
  所以不能直接用 `XP × p`；期望动作数为：

  ```
  K = ceil((0.9999 - MinimumProspecting) / p)
  E = Σ_{j=0..K-1} (1-p)^j
  ```

- 实际 XP/小时：

  ```
  XP/h = BaseExperience / E × 3600 / (Interval/1000)
  ```

`MinimumProspecting` 默认 0；当前没有装备提供它。

## 2. 当前加成

从存档读取的已装备/已购买/已激活来源：

| 来源 | 加成 |
|---|---|
| Copper / Steel / Adamant Pickaxe Head | Ore +100% |
| Iron / Adamant Pickaxe Head | Essence +50% |
| Mithril / Rune Pickaxe Head | Gem +75% |
| Intermediate Mining 四件套 | Ore +24%，Gem +16% |
| 宠物 Stanley | 全局 +10% |
| 占星 Terra（A3 / B1 / B3） | Essence +10%，Gem +10% |
| Ironsteel Pickaxe Head Coating | Iron / Mithril / Adamant / Runite 各 +10% |

分类倍率（全局 + 分类）：

| 分类 | 倍率 |
|---|---:|
| Ore | ×2.34 |
| Gem | ×2.11 |
| Essence | ×1.70 |
| Quests | ×1.10 |

> 镐头升级是**累加**的：`ShopComponent.LoadBonuses()` 会遍历所有已购 `ShopPurchase` 并逐个 `AddOrUpdate`，所以低阶镐头不会因买高阶而失效。

## 3. 全矿点（当前装备，按 XP/h 排序）

| 矿点 | 需Lv | 分类 | 基础 p | E[动作] | XP/次 | XP/小时 | 状态 |
|---|---:|---|---:|---:|---:|---:|---|
| DenseCoal | 80 | Ore | 56.16% | 1.44 | 49 | 81,758 | 需 Agility 80 + Map + 50 次 DenseCaveTrail |
| Jadestone | 97 | Gem | 4.22% | 15.28 | 333 | 52,313 | 97 级 |
| DragoniteOre | 85 | Ore | 16.38% | 4.36 | 93 | 51,196 | 85 级 |
| Diamond | 90 | Gem | 6.33% | 10.25 | 210 | 49,176 | 90 级 |
| **Emerald** | 65 | Gem | 8.44% | 7.74 | 153 | **47,469** | ✓ |
| DawnsteelOre | 70 | Ore | 21.06% | 3.29 | 62 | 45,190 | ✓ |
| MeteoriteOre | 75 | Ore | 18.72% | 3.80 | 64 | 40,404 | 75 级 + MeteoriteSightingsLog |
| RuniteOre | 55 | Ore | 24.40% | 3.09 | 50 | 38,882 | ✓ |
| Ruby | 47 | Gem | 10.55% | 6.37 | 92 | 34,662 | ✓ |
| PureEssence | 80 | Essence | 34.00% | 2.10 | 29 | 33,212 | 80 级 |
| AdamantiteOre | 45 | Ore | 30.50% | 2.51 | 34 | 32,462 | ✓ |
| GoldenFallenStar | 50 | Ore | 46.80% | 1.82 | 24 | 31,735 | GoldenStarfallSightingsLog |
| MithrilOre | 35 | Ore | 36.60% | 2.04 | 22 | 25,934 | ✓ |
| GoldOre | 38 | Ore | 42.12% | 1.91 | 20 | 25,081 | ✓ |
| Sapphire | 32 | Gem | 14.77% | 4.56 | 46 | 24,218 | ✓ |
| FallenStar | 30 | Ore | 58.50% | 1.42 | 13 | 22,049 | ✓ |
| Coal | 25 | Ore | 77.22% | 1.23 | 10 | 19,547 | ✓ |
| SilverOre | 18 | Ore | 51.48% | 1.49 | 12 | 19,391 | ✓ |
| Topaz | 12 | Gem | 16.88% | 3.97 | 29 | 17,529 | ✓ |
| IronOre | 10 | Ore | 58.56% | 1.41 | 10 | 16,968 | ✓ |
| AttunedEssence | 42 | Essence | 34.00% | 2.10 | 13 | 14,888 | ✓ |
| CopperOre | 5 | Ore | 70.20% | 1.30 | 6 | 11,094 | ✓ |
| RuneEssence | 8 | Essence | 56.66% | 1.43 | 5 | 8,372 | ✓ |
| IcyDoorway | 62 | Quests | 1.10% | 57.68 | 200 | 8,321 | Warm 套 |
| Clay | 3 | Ore | 77.99% | 1.22 | 4 | 7,868 | ✓ |
| Stone | 1 | Ore | 93.60% | 1.06 | 3 | 6,767 | ✓ |
| Sulfur | 18 | Quests | 11.00% | 6.26 | 13 | 4,987 | ✓ |
| StoneDebris | 10 | Quests | 2.20% | 29.12 | 25 | 2,061 | ✓ |

## 4. 最快路线（74 → 99）

| 等级段 | 矿点 | 有效破岩/动作 | XP/次 | XP/小时 | 本段耗时 |
|---|---|---|---:|---:|---:|
| 74–84 | Emerald | 12.93% | 153 | 47,469 | 45.3h |
| 85–96 | Dragonite Ore | 22.94% | 93 | 51,196 | 145.2h |
| 97–99 | Jadestone | 6.55% | 333 | 52,313 | 44.8h |

**总计约 235.3 小时（9.8 天）。**

补充：

- 当前挖的 Dawnsteel Ore 是 45,190 XP/h，比 Emerald 慢约 5%；换 Emerald 约省 2.3h。若需要 Dawnsteel 产物，继续挖到 85 级再换 Dragonite 也只慢约 2.3h。
- 90 级 Diamond（49,176）仍低于 Dragonite（51,196），所以不要换。
- 97 级 Jadestone 只比 Dragonite 快 2.2%，换不换差距很小。

## 5. DenseCoal（理论最快，但当前锁着）

- 理论 **81,758 XP/h**。
- 解锁条件：Agility **80** + `MapToDenseCave`（Blackstone Golem 掉落）+ `DenseCaveTrail` 完成 **50 次**。
- 当前 Agility 64、没有 Map，所以不可用。
- 如果将来解锁：74–79 Emerald + 80–99 DenseCoal，总计约 **153.6 小时（6.4 天）**，比常规路线少约 82h。
- 查看该假设路线：

  ```bash
  python3 -I mining_plan.py --densecoal
  ```

## 6. 可选提速：DawnsteelPickaxeHead

- 效果：Ore `PercentIncreaseRockBreakChance +50%`。
- 条件：Mining 70 + 150 DawnsteelBar + 500k GP；当前 Smithing 64，需要先练到 70 才能熔 DawnsteelBar。
- 当前库存：241 DawnsteelOre、4,365 Coal、750k GP，材料足够。
- 买到后：
  - 74–84 可直接挖 Dawnsteel（约 54,890 XP/h）；
  - 85–99 继续 Dragonite（约 60,336 XP/h）；
  - 总计约 **201.2 小时**，比当前路线少约 **34h**（未计练 Smithing / 熔炼时间）。

药水（可选爆发）：背包有 `MiningPotion P1A × 820` / `P2A × 320`；`P2A` 对 Ore +50% 破岩，但每次破岩消耗，只够约 30–60 分钟。

## 7. 用法

```bash
# 1) 先确保 save_decoded.bin 是最新的
#    macOS：python3 -I decode_save.py <导出的 save.rtf>
#    Windows：.\decode_save_win.ps1
# 2) 规划
python3 -I mining_plan.py
python3 -I mining_plan.py --target 85
python3 -I mining_plan.py --densecoal
```

`mining_plan.py` 会从 `save_decoded.bin` 自动读取：

- Mining 等级 / XP
- Mining 工具带（Intermediate 套装、镐、药水、sightings log 等）
- 已购买的 Pickaxe Head / 涂层
- 宠物（Stanley）
- 已激活占星节点（Terra）

换装备/宠物/占星后重跑即可，不需要改脚本。

## 8. 注意

- 以上是**纯 XP 最快**；如果为了产物（DawnsteelBar、RuniteBar、宝石），按需求选择，差距通常只有 5%–10%。
- 镐头/套装/宠物/占星加成按当前存档解析；如果游戏内换装后没有重新导出 `save_decoded.bin`，结果会偏旧。
- DenseCoal 的 `AgilityCourseStatistic`（50 次）没有从存档里解析；`--densecoal` 是手动假设已满足。
- `mining_plan.py` 不计算练 Smithing / Agility 的时间，只算 Mining 本身。
