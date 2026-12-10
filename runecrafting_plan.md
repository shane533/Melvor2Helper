# Melvor Idle 2 · Runecrafting 升级路线

> 数据：2026-12-10 23:02 存档（`save_decoded.bin`）+ `MelvorBase.json`（Runecrafting 共 109 个配方）。
> 生成：`python -I runecrafting_plan.py --bin save_decoded.bin`

## 一、机制（反编译 `Components/ArtisanAction` 确认）

Melvor 2 的 Runecrafting 用的是通用 `ArtisanRecipe`：

* 一次制作 = `Steps` 个 tick，每个 tick `BaseInterval`（本技能全部 2000ms）。
  `RecipeHealth` 初值 = Steps，每 tick 扣 1，扣到 0 才出货。
* 出货时结算**一次** `BaseExperience`，材料只扣一次。
* 因此：**XP/小时 = BaseExperience ÷ (Steps × BaseInterval / 1000) × 3600**。
* 没有成功率；Preservation / SkipStep 默认 0。
* 所以「XP/次」高的装备配方，时间也被 Steps 拉长；**看 XP/秒，不看 XP/次**。

材料自己产的代价很大：一个符文 = 1 RuneEssence + 2s，只给 2~8 XP。
如果装备配方的符文全靠自己搓，等效 XP/h 会掉到 10k 左右（示例：ElementalWizardHat 224 个符文 → 448s/672 XP + 24s/599 XP ≈ **9.7k/h**），
不如直接搓 Death 符文（14.4k/h）。**装备配方要值，符文必须来自战斗掉落/囤积。**

## 二、当前状态（2026-12-10 23:02）

| 项目 | 数值 |
|---|---|
| Runecrafting | **60 级 / 274,630 XP**（距 61 级 27,655；距 99 级 12,759,796） |
| 当前动作 | Runecrafting / **Body Rune** |
| 关键库存 | RuneEssence **75,198**、PureEssence 419、UnpoweredOrb **82**、Silk 1,359、Wool 2,886、Nightreed 4,516、MoltenGlass 143、Stardust 1,025 |
| 符文库存 | Air 16,936 / Water 5,988 / Earth 5,987 / Fire 4,561 / Mind 1,400 / Chaos 2,184 / Body 288 / **Death 21,477** / Astral 329 / **Blood 0**／Soul 0／Decay 0 |
| 其他 | Yew 2,429 / Teak 5,306 / Willow 866、MeteoriteBar 22、HardOakLog **0** |

## 三、配方 XP/h（前 12，按 XP/小时）

| 配方 | 需 Lv | XP/次 | 秒/次 | XP/小时 | 当前库存可做 |
|---|---:|---:|---:|---:|---|
| ElementalWizardHat | 85 | 599 | 24 | **89,850** | 81 次（32 分） |
| ElementalWizardBoots | 88 | 599 | 24 | 89,850 | 81 次 |
| ElementalWizardBottoms | 92 | 629 | 26 | 87,092 | 81 次 |
| ElementalWizardRobes | 95 | 658 | 28 | 84,600 | 81 次 |
| FireFuryStaff | 93 | 629 | 28 | 80,871 | 0（缺 Blood / HardOak） |
| AstralCloak | 78 | 534 | 24 | 80,100 | 0（缺 NightreedBraid） |
| MysticFireStaff | 76 | 383 | 20 | 68,940 | 82 次（27 分） |
| MysticWaterStaff | 72 | 357 | 20 | 64,260 | 82 次 |
| MysticAirStaff | 70 | 352 | 20 | 63,360 | 82 次 |
| MistWizardRobes | 77 | 300 | 20 | 54,000 | 149 次 |
| MistWizardHat / Boots | 70 / 72 | 235 | 16 | 52,875 | 187 次 |
| MysticFireWand | 61 | 221 | 16 | **49,725** | 82 次（0.36h） |
| MysticEarthWand | 59 | 201 | 16 | 45,225 | 82 次 |
| Mud/SmokeWizardRobes | 62 | 207 | 18 | 41,400 | 126~166 次 |
| **DeathRune** | 45 | 8 | 2 | **14,400** | 75,198 次（41.8 小时） |
| BloodRune | 85 | 23 | 2 | 41,400 | 209 次（需 PureEssence 2） |
| SoulRune | 95 | 29 | 2 | 52,200 | 209 次（需 PureEssence 2） |

> 有限库存里唯一「量大管饱」的是 RuneEssence：75,198 个 ≈ 41.8 小时 Death Rune。

## 四、两条路线

### 4.1 理论最快（假设材料无限）

| 等级段 | 配方 | XP/次 | XP/小时 | 本段耗时 |
|---|---|---:|---:|---:|
| 60–61 | MysticEarthWand | 201 | 45,225 | 37 分 |
| 61–70 | MysticFireWand | 221 | 49,725 | 8.8 小时 |
| 70–72 | MysticAirStaff | 352 | 63,360 | 2.6 小时 |
| 72–74 | MysticWaterStaff | 357 | 64,260 | 3.1 小时 |
| 74–76 | MysticEarthStaff | 361 | 64,980 | 3.7 小时 |
| 76–78 | MysticFireStaff | 383 | 68,940 | 4.2 小时 |
| 78–85 | AstralCloak | 534 | 80,100 | 20.3 小时 |
| 85–99 | **ElementalWizardHat** | 599 | 89,850 | 4.53 天 |

合计 **6.34 天**。这条线只靠「材料无限」成立：Mystic 线要 82 个 UnpoweredOrb（现成），
AstralCloak 要 NightreedBraid + AstralRune，Elemental 线要每种元素符文各 56 个/次。

### 4.2 按当前库存贪心

| 等级段 | 配方 | 本段经验 | 本段耗时 |
|---|---|---:|---:|
| 60 | MysticEarthWand ×82 | 16,482 | 22 分 |
| 60–62 | MudWizardBottoms / SmokeWizardBottoms / SmokeWizardRobes | 45,047 | 1.1 小时 |
| 62–70 | **DeathRune ×~50,184** | 401,472 | 1.16 天 |
| 70 | MistWizardHat + DecayRune | 23,241 | 29 分 |
| 70–72 | DeathRune ×25,014 | 200,112 | 13.9 小时 |
| 72 | AirWizardRobes | 19,488 | 1.4 小时 |

合计 **1.88 天到 72 级**（980,472 XP），然后**库存耗尽**：Orb 用完、Air/Water/Fire 剩个位数，
最高的可用配方全缺料。之后要么补料，要么只能挖矿搓符文。

## 五、材料瓶颈与来源

| 材料 | 来源 | 现状 |
|---|---|---|
| RuneEssence | Mining 挖（每次 2 个） | 75,198 ✅ 但只够 42 小时 Death Rune |
| PureEssence | Mining 挖（每次 2 个） | 419（≈209 次 Blood/Soul） |
| UnpoweredOrb | Crafting Lv5：3 MoltenGlass | 82 个；MoltenGlass 143 → 还能做 47 个 |
| Silk | 牧场 Silkworm（Ranching 45） | 1,359（牧场可续） |
| NightreedBraid | Crafting Lv45：1 Nightreed | 只有 1 个；Nightreed 4,516 → 可搓 4,516 个（4s/个） |
| AstralRune | Runecrafting 75：PureEssence + Stardust | 329（Stardust 1,025 够） |
| BloodRune | Runecrafting 85：2 PureEssence | **0** → 所有 Fury 系（85–93）直接卡死 |
| HardOakLog | Woodcutting（后期树） | **0** → Fury Staff 系列全卡 |
| MeteoriteRod | Smithing Lv75（MeteoriteBar） | 0（Smithing 68，做不了） |

**结论：现阶段的硬瓶颈是符文与 Orb，不是等级。**

## 六、建议

1. **现在（60–70）**：先把 82 个 Orb 和 Silk 系列吃掉（约 1.5 小时、6 万 XP），然后老老实实搓 **Death Rune**
   （75,198 精华 ≈ 42 小时 → 约 60 万 XP），能到 **70~72 级**。
2. **70 级以后**：挖 **PureEssence** 搓 **DecayRune（70，34.2k/h）**；85 级转 **BloodRune（41.4k/h）**，
   95 级 **SoulRune（52.2k/h）**——这是唯一稳定、自给自足的路线。
   如果 MasteryGuild 已解锁 Skilled Runecrafter，**ElementalRunePack（37.8k/h，1 PureEssence）** 更省精华。
3. **装备线只在符文富余时吃**：Mystic 杖（70–76，63–69k/h）需要 Orb + Yew + Death；
   Mist/Lava 巫师件（70–77，52.8–54k/h）需要 Silk + 双元素符文；Elemental 套（85–95，84.6–89.9k/h）
   是理论天花板，但每次要 224 个元素符文，靠自搓只有 ~9.7k/h 等效。
4. **Fury 系（85–93，68–81k/h）** 要 BloodRune 和 HardOakLog，前者只能自己搓（2 PureEssence/个），
   后者要后期 Woodcutting；短期不用考虑。

> 一句话：**当前最优是「Orb/Silk 装备 → Death Rune 到 70 → PureEssence 搓 Decay/Blood/Soul」**；
> ~6.3 天到 99 只在材料无限时成立，自给自足大约 1~2 周。

## 七、复现

```powershell
.\decode_save_win.ps1
python -I runecrafting_plan.py                 # 状态 + 配方表 + 两条路线
python -I runecrafting_plan.py --top 30        # 多看几条配方
python -I runecrafting_plan.py --target 80     # 只排到 80 级
python -I runecrafting_plan.py --assume-ranks  # 假设符文包（MasteryGuild）已解锁
```
