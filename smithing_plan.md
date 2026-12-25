# Smithing 升级路线（Melvor Idle 2）

数据：`MelvorBase.json`（`Objects.ArtisanRecipe` + `EntityConfig["MelvorBase:Smithing"]` 208 条）  
机制：反编译 Artisan/CraftingAction + 存档交叉验证  
当前存档：Shane，Smithing **73 级**，XP **1,009,558**

配套脚本：`smithing_plan.py`（页面 `升级规划 → Smithing` 使用 `build_page_data` 综合最优模型）

## 0. 当前 73 → 99 综合最优路线（含材料获取）

口径：与 Crafting / Fletching / Beastcrafting 相同，材料按当前采集等级递归估算（含矿石/煤），未计装备/药水/占星/精通加成。

| 等级段 | 配方 | 次数 | 基础 XP/h | 材料准备/次 | 综合 XP/h | 耗时 |
|---|---|---:|---:|---:|---:|---:|
| 73–99 | DawnsteelDefender | 89,738 | 34,457 | 26.2s | 11,990 | 1,002.9h |

当前库存加速候选（按预计省时排序，前几项）：

| 配方 | 解锁 | 库存可做 | 库存 XP/h | 综合 XP/h | 预计省时 |
|---|---:|---:|---:|---:|---:|
| DawnsteelDagger | 70 | 1,215 | 34,457 | 11,990 | 8.85h |
| DawnsteelDefender | 70 | 1,215 | 34,457 | 11,990 | 8.85h |
| DawnsteelSword / Gloves / Scimitar / Helmet / Boots | 73–77 | 607 | 43,875 | 11,990 | 7.17h |

> 以下旧章节按 65 级与当前装备修正计算，保留作历史参考。

## 1. 机制

- 一次制作耗时 = `BaseInterval × Steps`；完成后给 `BaseExperience`，材料只扣一次。
- 当前装备/升级带来的修正：
  - `SkipStepChance`：期望步数 × (1 - Skip)
  - `PreservationChance`：期望材料消耗 × (1 - Pres)
  - `DoublingChance`：期望产物 × (1 + Doubling)（只影响产出，不影响 XP）
  - `PercentXPGained`：每件 XP × (1 + XP%)

当前实际加成（脚本从存档读取）：

| 来源 | 加成 |
|---|---|
| Copper/Steel/Adamant Anvil + SmithingPotionP1A + HobforgeGloves + Andy | SkipStep **+22%** |
| Iron/Rune Anvil | Preservation **+6%** |
| Mithril/Rune Anvil + HobforgeGloves + 占星 Iridan/Syllia/Ceedyr | Doubling **+19%** |
| Iron/Rune FirePit + HobforgeGloves + 占星 Ameria/Deedree/Iridan/Syllia | XP **+56%** |

> 所以实际 XP/h 比基础值高很多；例如 DragonruneBar 基础 195.8k，实际约 **391.7k XP/h**。

## 2. 当前库存 burst（约 1.6h → 68 级）

`python3 -I smithing_plan.py` 默认（`--min-rate 40000`）：

| 等级段 | 做法 | 次数 | XP | XP/h | 耗时 |
|---|---|---:|---:|---:|---:|
| 65 | **StonersPickaxe** | 4 | 16,124 | 561,654 | 1.7 分 |
| 65–67 | Rune2HThrowHammer | 190 | 97,313 | 87,381 | 1.1h |
| 67 | Rune2HSword | 11 | 5,346 | 86,425 | 3.7 分 |
| 67–68 | IronsteelPlatebody | 48 | 15,800 | 84,400 | 11.2 分 |
| 68 | IronsteelPlatelegs / RuneDagger / MithrilPlatebody / AdamantDagger | 70 | 12,629 | 45–73k | 14.5 分 |

**合计约 147k XP / 1.6h，65 → 68 级。**

主要消耗：Coal 3,451、RuniteOre 538、Stone 376、MithrilBar 314、IronsteelBar 229、AdamantiteBar 163、RuniteBar 74。

> 默认 `--min-rate 40000` 会在只剩 GoldBar/IronPlatebody 这类低 XP/h 库存时停止；想清库存用 `--min-rate 0`。

## 3. 可持续路线（65 → 99）

> 下面按当前 +56% XP、+22% Skip、+19% Doubling 的修正计算；不含采矿/炼煤时间。  
> **煤是最大瓶颈**：每根 bar 都要煤，Smithing 99 本质上是煤矿 grind。

### 3.1 最快 XP/h（煤/矿充足）

| 等级段 | 做法 | 组合 XP/h | 条件 |
|---|---|---:|---|
| 65–70 | **Rune2HThrowHammer / Rune2HSword** | 85–100k | RuniteOre + 6 Coal/bar |
| 70–75 | **DawnsteelBar** | **118k** | 1 DawnsteelOre + 8 Coal |
| 75–85 | **MeteoriteRod** | **~164k** | Mining 75 + MeteoriteSightingsLog；1 MeteoriteOre + 10 Coal |
| 85–92 | **DragoniteBar** | **181k** | Mining 85；1 DragoniteOre + 12 Coal |
| 92–99 | **DragonruneBar** | **392k** | Mining 85；3 DragoniteOre + 1 RuniteOre + 12 Coal |

Smithing 动作时间约 **50–55 小时**；实际还要加上挖矿/挖煤。

### 3.2 煤少时：更省煤的 gear

高等级 gear 会消耗 bar，但 **不会额外消耗煤**，所以煤紧时优先做 gear：

| 等级段 | 做法 | XP/煤 | 约 XP/h |
|---|---|---:|---:|
| 65–70 | Rune2HThrowHammer / RuneShield / Rune2HSword | 15–16 | 80–100k |
| 70–75 | **DawnsteelDagger** | **26.1** | 68.9k |
| 75–85 | **MeteoriteMorningStar** | **22.8** | 58.4k |
| 85–92 | **DragonDagger** | **21.6** | 74.7k |
| 92–99 | **DragonruneRepairKit**（需 Spike/String） | **40.8** | 339k |
| 92–99 | DragonrunePlatebody（无 Spike 时） | 20.2 | 214.6k |

> 3.2 的 XP/h 是单次制作速率；如果把对应锭的熔炼也算进去，实际会更高。

## 4. 关键条件

- **Mining 75**：可挖 Meteorite；需要把 **MeteoriteSightingsLog** 装到 Mining 的 sightings 槽（银行有 5,552 个）。
- **Mining 85**：DragoniteOre 与 DragonruneBar 都要求 Mining 85；现在 75，85→99 段之前要先补 Mining。
- **IridanMajor2**：IronsteelBar / MeteoriteBar / DragonruneBar / RefinedMeteoriteBar 需要这个占星大节点；当前存档已解锁。
- **EmptyLantern 只有 9 个**：Rune/Dawnsteel/Dragon Lantern 需要 10 个/次，暂时做不了批量。
- **特殊 one-off**：
  - StonersPickaxe ×4：当前可做，约 16k XP。
  - EssenceImbuedPickaxe（85）：10,000 XP 基础，但缺 MystifyWand、PureEssence 500（现有 397）、DawnsteelBar 100。
  - GemstonePickaxe（92）：缺 GemstonePickaxeDamaged。
  - InfernalPickaxe（98）：缺 DragoniteBar 500、CulToragCore。

## 5. 用法

```bash
# 1) 先确保 save_decoded.bin 是最新的
#    macOS: python3 -I decode_save.py <导出的 save.rtf>
#    Windows: .\decode_save_win.ps1

python3 -I smithing_plan.py
python3 -I smithing_plan.py --target 70
python3 -I smithing_plan.py --min-rate 0        # 清低 XP 库存
python3 -I smithing_plan.py --no-smelt          # 只用库存锭，不用矿石现熔
python3 -I smithing_plan.py --all               # 打印全部可用配方
```

脚本会从存档读取：

- Smithing 等级 / XP
- Smithing 工具带（HobforgeGloves、SmithingPotionP1A、AbyssalVaultKeyMould 等）
- 已购 Anvil / FirePit / Smithing 升级
- 宠物与占星节点（含 IridanMajor2 解锁判断）
- 银行库存（矿石、煤、锭、特殊 damaged pickaxe）

## 6. 注意

- 当前库存 burst 约 1.6h 到 68 级；再往上需要 **挖煤 + 挖对应矿石**，脚本不计算采矿时间。
- 默认 `--min-rate 40000` 会跳过 GoldBar/IronPlatebody 这类低 XP/h 库存；要清库存用 `--min-rate 0`。
- 以上按当前装备/占星/宠物计算；换装备或升级后重跑。
- 煤是 Smithing 的核心瓶颈；如果煤不够，按 3.2 的 gear 路线走，虽然 XP/h 低一些，但每煤换到的 XP 更多。
