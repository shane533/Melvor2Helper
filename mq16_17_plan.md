# MQ16 / MQ17 全流程计划（生产 + 战斗）

> 数据：2026-12-02 13:16 存档 + `MelvorBase.json`（2026-11-26 提取）。
>
> **重要修正（2026-12-02）**：`GreenDragonhide` 的商店条目在游戏内有 **Mastery 前置**，当前买不了。
> 本文不再按“商店 60 GP/个”计算，改为 **击杀 Green Dragon** 获取；材料表已同步修正。
>
> 结构：前半部分为 **MQ16 生产/Farming 计划**；文末附 **MQ17 战斗安全挂机方案（详细）**。

---

## 一、结论

- **MQ16 当前卡在 Step 0**：Farming 54 → **63**（Tomato）。Corn / Watermelon 已种下（存档 2/3），只差 Tomato。
- MQ16 还要求：**Smithing 65**（Ship Keel Repair）、**Crafting 65**（Ship Sail Repair / SailCloth / ReinforcedRope）。
- MQ17 技能门槛：**Herblore 69**、**Woodcutting 69**、**Farming 65**；Astrology 55（已有 3 个 Syllia major node）、Agility 60（64）、Fishing 69（91）均已达标。
- 真正的大头是 **战斗**：Amalgamations 78/105/105，Talm 83/78/69；当前装备/等级评估不安全。

### 技能门槛总表

| 技能 | 当前 | MQ16 要求 | MQ17 要求 | 最终目标 | 还差 XP |
|---|---:|---|---|---:|---:|
| **Farming** | 54 | **63**（Tomato） | **65**（Sporlyle） | 65 | 293,750 |
| **Smithing** | 63 | **65**（Ship Keel Repair） | — | 65 | 64,233 |
| **Crafting** | 60 | **65**（Ship Sail Repair / SailCloth / ReinforcedRope） | 65 | 65 | 175,302 |
| **Herblore** | 54 | — | **69**（Potion of Rebirth） | 69 | 514,379 |
| **Woodcutting** | 68 | 60（Yew）✅ | **69**（Soulroot） | 69 | 2,574 |
| Fishing | 91 | — | 69（RawSoulfin）✅ | — | 0 |
| Agility | 64 | — | 60（两个课程）✅ | — | 0 |
| Astrology | 77 | — | 55 + Syllia 2 个 major node ✅（已有 3 个） | — | 0 |
| Mining | 70 | 25（挖 Coal）✅ | — | — | 0 |
| **Combat** | 58/62/56/62 | — | 实际约 80+ | — | 需要练 |

---

## 二、MQ16「Ship Shape」

### Step 0：Farming 63

- 种 Corn（40）、Watermelon（48）、Tomato（**63**）
- 存档进度：Corn、Watermelon 已完成（2/3），只差 Tomato
- Farming 54 → 63 后，在 Allotment 种下 3 个 Tomato 种子即可完成（**不用等成熟**，目标是 `FarmingPlantRecipe`）

### Step 1：Smithing 65 + Ship Keel Repair

| 材料 | 需要 | 现有 | 处理 |
|---|---:|---:|---|
| IronsteelSpike | 100 | 0 | Smithing 54，1 IronsteelBar → 2 个；做 50 次（你有 495 条） |
| RuniteBar | 150 | 145 | 差 5 条：5 RuniteOre + 30 Coal；你只有 4 Coal，需挖 26 个（Mining 25） |
| YewLog | 200 | 687 | ✅ |
| Beeswax | 500 | 10,644 | ✅ |

### Step 2：Crafting 65 + Ship Sail Repair

| 材料 | 需要 | 现有 | 处理 |
|---|---:|---:|---|
| ReinforcedRope | 10 | 0 | Crafting 65：每次 2 Rope + 2 SpiderSilk + 1 SiltWebbing；你有 8904/1542/35 |
| SailCloth | 10 | 0 | Crafting 65：每次 100 Flax + 50 Silk + 50 Wool + **25 ElkLeather** |
| **GreenDragonhide** | **50** | **0** | **不再走商店**：击杀 Green Dragon（见下） |
| ElkLeather | 250 | 74 | 差 176：鞣 88 Cowhide + 176 ElkHide（你有 2227/330） |
| Flax / Silk / Wool | 1000/500/500 | 6421/674/831 | ✅ |
| YewLog | 100 | 687 | ✅ |

### GreenDragonhide 获取修正

**商店不可用**：
- 游戏内 `GreenDragonhide` 商店条目有 Mastery 前置，当前买不了。
- 旁边的 `Tan Green Dragonhide`（鞣制服务）明确要求 **Crafting 的 VeteranCrafter**；原皮条目很可能也是同类门槛，以游戏内 tooltip 为准。
- 本项目 `MelvorBase.json`（2026-11-26 快照）里原皮条目的 `Requirements` 为空，说明快照与当前游戏版本有差异；**以游戏内为准**。

**推荐替代：击杀 Green Dragon（Dragon's Pass）**：

- 区域：Dragon's Pass；解锁要求 **Slayer 40 + Copper Slayer Permit**（你 Slayer 53，且已购买 CopperSlayerPermit ✅）。
- 掉落：`GreenDragonhide` 4–8 个，权重 900 / (900+240+1) ≈ **78.9%/杀**，期望 **~4.7 个/杀**。
- 50 个期望约 **11 只**（脸黑约 14–15 只）。
- 战斗：Green Dragon HP 74、Ranged 85、Def 55；用 **Melee**（Melee 克 Ranged）。
  - 当前近战：命中约 50%、DPS ~11.6、击杀 ~5 秒；Dragon's Pass 有 -20% 命中被动，实际命中约 40%。
  - 敌方爆发伤害约 332，高于自动进食线 186 → **带足食物、手动吃**（你有 ChickenSandwich 2,624、LobsterSandwich 406 等）。
- 备选：**Ranching Green Dragon**（Ranching 75 + 击杀 1 只 Green Dragon，每轮产 4 个 hide）——短期不现实。
- 备选：把 Crafting Mastery 练到所需 rank 后再买——长期，不如直接打。

---

## 三、Farming 54 → 63 执行计划

### 3.1 地块与现状

存档中已拥有并正在使用：

| 地块 | 数量 | 当前种植 |
|---|---:|---|
| Allotment | 4 | SnapeGrass ×4 |
| Herb | 4 | Mantalyme ×2 + Oxilyme ×2 |
| Tree | 1 | Teak |
| Orchard | 1 | Banana |
| Flower | 2 | Sunflower / Marigold（低 XP，保留加成） |
| MillFarm | 1 | Wheat（低 XP，不用管） |

**可选加速**：卖掉溢出原木/宝石，买 **Tree2（40 万 GP）**；这是 XP/金币最高的地块。买不了也不影响主计划，只是慢 1–2 天。

### 3.2 种子供给（关键）

现有种子撑不起 10 天的 SnapeGrass/Oxilyme，必须补：

1. **Thieving 66 → 70**：用 **Herbalist**（Thieving 38），约 8–10h；顺手补草药种子。
2. 到 70 后切 **CapitalSeedStall**（6s/次）：
   - SnapeGrass ≈ 66/h、Tomato ≈ 54/h、Watermelon ≈ 78/h、Corn ≈ 84/h
   - 另有 Nomel / Oxilyme / Sporlyle 草药种子
3. 保持 4 Allotment = SnapeGrass、4 Herb = Oxilyme，即可稳定 ~765 XP/h。

### 3.3 作物队列

| 地块 | 当前 | 后续顺序（按 XP/h） |
|---|---|---|
| Allotment ×4 | SnapeGrass | SnapeGrass（Capital 补）→ Watermelon（6 种子）→ Corn（238）→ Garlic/Strawberry/Lettuce/Onion/Potato |
| Herb ×4 | 2 Mantalyme + 2 Oxilyme | 全换 Oxilyme（18 种子）→ Nomel（64）→ Mantalyme（48）→ Sourweed（72）→ Penril（134）；Herbalist/Capital 持续补 |
| Tree ×1（+Tree2 可选） | Teak | 55 后 Mahogany（6 种子）→ 60 后 Yew（1 种子） |
| Orchard ×1 | Banana | Apple（25 种子）→ 60 后 Cherry（13 种子） |
| Flower ×2 | Sunflower/Marigold | 保留，低 XP 但有加成 |
| MillFarm ×1 | Wheat | 不用管 |

每块地 XP 参考（每轮）：SnapeGrass 383/5.5h、Oxilyme 392/6h、Teak 2,949/16h、Mahogany 5,973/24h、Yew 10,641/36h、Apple 1,218/48h、Cherry 1,591/48h。

### 3.4 里程碑与时间

| 里程碑 | 目标 XP | 还差 | 约需（~765 XP/h） | 动作 |
|---|---:|---:|---:|---|
| 54→55 | 166,634 | 10,958 | ~14h | 继续 SnapeGrass；到 55 立刻种 Mahogany |
| 55→60 | 273,740 | 107,106 | ~6 天 | 4 Allotment SnapeGrass + 4 Herb Oxilyme + Tree Mahogany |
| 60→63 | 368,597 | 94,857 | ~5 天 | Tree 换 Yew（1 颗），Orchard 换 Cherry；到 63 种 Tomato |
| **合计 54→63** | | **212,921** | **~10–12 天** | MQ16 Step 0 完成 |

> 按每天收 4 次（每 5–6h）估算；只早晚收一次会明显更久。未计 Agility/占星/装备加成；FarmersScythe 有 +3% XP。

---

## 四、并行准备（种地时做）

### 4.1 Thieving 66 → 70（约 8–10h）
- Herbalist（38）→ 70；到 70 解锁 CapitalSeedStall，补 SnapeGrass/Tomato 种子。
- 顺手刷 Sporlyle 种子（MQ17 用，2 个即可）。

### 4.2 Smithing 63 → 65（64,233 XP）
- 提前做 **50 次 IronsteelSpike**（1 IronsteelBar → 2 个，共 100 个；Smithing 54）。
- 补 **5 个 RuniteBar**：5 RuniteOre + 30 Coal；现有 Coal 4，挖 26 个（Mining 25）。
- 预留：150 RuniteBar、50 IronsteelBar、200 YewLog、500 Beeswax。

### 4.3 Crafting 60 → 65（175,302 XP）
- **不要按原 60→65 规划先做 Basic Large Bird Net**：会消耗 145 RuniteBar，而 MQ16 需要 150 个。
- **不要用 ElkLeather 做 Cowl**：先留 250 个给 SailCloth。
- 用 ReinforcedSnare/ReinforcedNet、SilverRubyAmulet、Emerald 珠宝、HardLeatherBody 等替代；约 8–10h。
- 到 65 后：
  - 做 **10 ReinforcedRope**（20 Rope + 20 SpiderSilk + 10 SiltWebbing）
  - 做 **10 SailCloth**（1000 Flax + 500 Silk + 500 Wool + 250 ElkLeather）

---

## 五、材料预留表（练级时不要动）

| 材料 | 预留 | 现有 | 缺口/动作 |
|---|---:|---:|---|
| RuniteBar | 150 | 145 | +5：5 Ore + 30 Coal（挖 26 Coal） |
| IronsteelBar | 50 | 495 | ✅ 做 100 个 IronsteelSpike |
| YewLog | 300 | 687 | ✅ |
| Beeswax | 500 | 10,644 | ✅ |
| ElkLeather | 250 | 74 | +176：鞣 88 Cowhide + 176 ElkHide |
| Flax | 1000 | 6,421 | ✅ |
| Silk | 500 | 674 | ✅ |
| Wool | 500 | 831 | ✅ |
| Rope | 20 | 8,904 | ✅ |
| SpiderSilk | 20 | 1,542 | ✅ |
| SiltWebbing | 10 | 35 | ✅ |
| **GreenDragonhide** | **50** | **0** | **击杀 Green Dragon：约 11 只（4–8/杀，~79%）** |
| TomatoSeed | 3 | 24 | ✅ 63 级种下 |
| SporlyleHerbSeed | 2 | 93 | ✅ 留 MQ17 |
| EmptyVial | 1 | 70 | ✅ 留 MQ17 |
| Soulroot | 10 | 0 | MQ17 前 WC 69 |
| RawSoulfin | 10 | 0 | MQ17 前 Fishing 69（你 91 ✅） |
| AmalgamationAshes | 50 | 0 | MQ17 战斗 |

---

## 六、MQ16 完成动作

1. Farming 63 → 种 Tomato → **Step 0 完成**
2. Smithing 65 → Ship Keel Repair（Step 1）
3. Crafting 65 → Ship Sail Repair（Step 2）
4. 领奖励：160,000 GP + 250 RuniteBar + 250 ElkHide + 25 EagleNest

---

## 七、MQ17 概览（后续）

| 步骤 | 要求 | 现状 |
|---|---|---|
| Step 0 | Astrology 55 + Syllia 2 个 major node | Astrology 77，已有 3 个 → ✅ |
| Step 1 | 杀 10 只 Melee/Ranged/Magic Amalgamation | 78/105/105 级；当前 build 不安全，需练战斗 |
| Step 2 | Herblore 69 + Potion of Rebirth | 材料：EmptyVial、Sporlyle（Farming 65）、AmalgamationAshes 50、Soulroot（WC 69）、RawSoulfin（Fishing 69） |
| Step 3 | Agility 60，完成 Fleshbound Passage + Sinew Chasm | Agility 64 → ✅ |
| Step 4 | 击杀 Talm（HP 650，Atk 83/Str 78/Def 69） | 需战斗/装备 |

---

## 八、注意事项

1. **数据快照与线上版本**：`MelvorBase.json` 是 2026-11-26 从 pck 提取的；GreenDragonhide 商店的 Mastery 门槛在当前 JSON 里没有体现，说明线上版本有差异。**以游戏内 tooltip 为准**；需要的话用 `extract_melvor_data.py` 重新提取最新数据。
2. **RuniteBar 冲突**：原 Crafting 60→65 规划会先做 145 个 Basic Large Bird Net，正好消耗全部 145 RuniteBar；MQ16 需要 150 个。先留够再练。
3. **ElkLeather 冲突**：原 Crafting 规划会把 330 ElkHide + 74 ElkLeather 全部用光；MQ16 需要 250 ElkLeather。先预留 176 ElkHide + 88 Cowhide。
4. **Farming 是实时门槛**：按 4 Allotment + 4 Herb + 1 Tree + 1 Orchard 约 10–12 天；买 Tree2 可再快 1–2 天。
5. **战斗**：Green Dragon 与 MQ17 的 Amalgamations/Talm 都不是“安全 85%”目标；带足食物、手动吃，或先练战斗。

---

# MQ17 战斗安全挂机方案（详细）

> **2026-12-10 修正**：三个 Amalgamation 是「同风格免疫」——Melee Amal 只吃 Melee、Ranged Amal 只吃 Ranged、Magic Amal 只吃 Magic。旧文下方“Ranged Amal 用 Melee / Magic Amal 用 Ranged”的建议已作废；请以文末《MQ17 Amalgamation 同风格免疫修正（2026-12-10）》为准。


> 数据：2026-12-02 13:16 存档 + `MelvorBase.json` + `combat_calc.py`。
>
> **结论**：MQ17 的 Amalgamations / Talm 是 Act 2 后期强度。你当前 **Atk 58 / Str 62 / Def 56 / HP 62 + Adamant U 套** 不能安全挂机。
> **近期可做到「手动吃 + Rune 套」完成 MQ17**；**真正的安全 AFK** 需要 **HP 90–99 + Rune/Dragon + 按风格换装**，Talm 还需要 **Auto Eat 3** 或 **Dragon + 防护披风/戒指**。

---

## 一、敌人数据

| 敌人 | HP | 等级 | 攻击风格 | 主要攻击 | 多段爆发 |
|---|---:|---|---|---|---:|
| Melee Amalgamation | 115 | Atk 78 / Str 78 / Def 67 | Melee（Slash） | PhantasmStrike 2×1.0、ToxicRazors 2×0.7 | 2.0× |
| Ranged Amalgamation | 105 | Ranged 105 / Def 67 | Ranged（Powerful） | JavelinTosses 3×0.7、GullWing 2×0.85 | 2.1× |
| Magic Amalgamation | 110 | Magic 105 / Def 67 | Magic（Offensive） | Soulblast 1×1.0 + 8% 当前 HP、ToxicPowder 3×0.6 | 2.0× |
| Talm | 650 | Atk 83 / Str 78 / Def 69 | Melee（Slash） | TearingFlurry 4×0.75、Frenzy 1×1.0 | 3.0× |

- **多段攻击**：Amalgamations 2–3 段，Talm 最多 4 段（每段间隔 250–600ms）。
- **Talm 的 4 连击是最大风险点**：即使单段低于自动进食阈值，4 段总和仍可能超过阈值。

---

## 二、安全判据

### 自动进食
- 你现在是 **Auto Eat 2：30% 最大 HP** → HP 99 时阈值 **297**。
- Auto Eat 3：**35%** → HP 99 时阈值 **346.5**；但需要 **HP 80 + Blackstone Gauntlet ×10 + 10,000,000 GP**，长期目标。
- 食物：LobsterSandwich 回 330、CherryPie 回 417 且 +10% 闪避、StrawberryCake 回 286 且 +15 防护。你都有存货。

### 两种判据
1. **逐击判据（本文表）**：单次命中 < 自动进食阈值 → 自动进食有机会在命中后补血。适合实际挂机参考。
2. **总爆发判据（`combat_calc.py` 的 `safe85`）**：把整段多段攻击当成一次爆发，要求 < 85% 阈值。**注意：这不是实际的 auto-eat 判定**——DLL 确认多段攻击逐段结算，auto-eat 在每段之间触发；该判据只作最坏理论参考，实际请用逐击判据。

> 结论：本文用逐击判据给出“可挂”配置；**Talm 的 4 连击请务必手动吃或使用更高配置**，不要完全无人值守。

---

## 三、装备档位与逐击伤害（HP 99，Auto Eat 2）

以近战为例，各档位的 **Normal 防护** 与逐击伤害：

| 档位 | 装备 | 防护 | Melee Amal. | Ranged Amal. | Magic Amal. | Talm |
|---|---|---:|---:|---:|---:|---:|
| 当前 | Adamant U + 现有 | 853 | 214 ✓ | 151 ✓ | 319 ✗ | 370 ✗ |
| Rune | 全套 Rune + RuneShield + TreantNecklace | 1,130 | 194 ✓ | 134 ✓ | 302 ✗ | 337 ✗ |
| Rune + 戒指/披风 | +SilverDiamondRing/SandNomadCape | 1,274 | 186 ✓ | 126 ✓ | 294 ✓ | 322 ✗ |
| Dragon | 全套 Dragon + DragonShield + Treant | 1,475 | 175 ✓ | 117 ✓ | 284 ✓ | 304 ✗ |
| Dragon + 披风 | +SandNomadCape | 1,574 | — | — | 280 ✓ | 295 ✓（极薄） |
| Dragonrune | 全套 Dragonrune + DragonShield + Treant | 1,624 | 167 ✓ | 110 ✓ | 278 ✓ | 291 ✓ |
| Drowned | 全套 Drowned + KrakelingShield + Treant | 1,731 | 162 ✓ | 106 ✓ | 273 ✓ | 283 ✓ |

- **HP 99 + Auto Eat 3（阈值 346.5）**：Rune 套即可全部 ✓（Talm 337 < 346.5）。
- **HP 90 + Auto Eat 2（阈值 270）**：Rune 套只够 Melee/Ranged Amalgamation；Magic Amal. 需 Ranged 风格或额外防护；Talm 不行。

### 按敌人选风格

> **以下“按敌人选风格”表作废（2026-12-10）**：Amalgamation 必须使用同风格；旧表只保留作历史对照。

| 敌人 | 推荐风格 | 理由 |
|---|---|---|
| Melee Amalgamation | **Melee** | 同风格，靠 Rune 防护 |
| Ranged Amalgamation | **Melee** | Melee 克 Ranged，伤害更低 |
| Magic Amalgamation | **Ranged** | Ranged 克 Magic；你当前远程防护 701，HP 90–99 时逐击约 263，低于阈值 |
| Talm | **Melee** | 同风格；Magic 有优势但你 Magic 46、法系装备弱 |

> Magic Amalgamation 用近战会被克（伤害 ×1.1）：Rune 套 HP99 仍 302 > 297。**用远程**是更省装备的方案；当前远程套（Siltspinner/VenomQueen/Chainmail）就够 HP90–99 逐击安全。

---

## 四、技能等级目标

| 目标 | Defence | Hitpoints | Attack / Strength | Ranged | 说明 |
|---|---:|---:|---:|---:|---|
| 完成 MQ17（手动吃） | 60+ | 80–90 | 70+ | 60+ | Rune 套 + 手动吃 |
| Amalgamations 逐击挂机 | 60–80 | **90** | 70–80 | 60–70 | Melee/Ranged 用近战；Magic 用远程 |
| Talm 逐击挂机 | 80–90 | **99** | 80–85 | — | Dragon+披风 或 AutoEat3 / Dragonrune |
| 真·零风险 | 90–95 | 90–99 | 85–90 | 80+ | Drowned + AutoEat3 |

### XP 缺口

| 技能 | 当前 | 目标 | 还差 XP |
|---|---:|---:|---:|
| Defence | 56 | 60 | 77,696 |
| Defence | 56 | 80 | 1,790,021 |
| Defence | 56 | 90 | 5,150,285 |
| Hitpoints | 62 | 65 | 102,710 |
| Hitpoints | 62 | 80 | 1,639,349 |
| Hitpoints | 62 | 90 | 4,999,613 |
| Hitpoints | 62 | 99 | 12,687,711 |
| Attack | 58 | 70 | 506,032 |
| Attack | 58 | 80 | 1,754,472 |
| Strength | 62 | 70 | 397,263 |
| Strength | 62 | 80 | 1,645,703 |
| Ranged | 59 | 70 | 482,940 |
| Smithing | 63 | 70（Rune 自造） | 352,432 |
| Smithing | 63 | 89–95（Dragon 自造） | 4.46M–8.39M |

> HP 99 是长期目标：仅 HP 就需要 12.7M XP；按当前 ~24k 总 XP/h 的战斗点，HP 分到约 6k/h，约需 2,000 小时。**先以 HP 90 为中期目标**。

---

## 五、装备获取路径

### 1. Rune（近期主力）

你已经有：**RuneHelmet、RuneBoots、RuneGloves、RuneDefender、RuneScimitar**。
还缺：**RunePlatebody、RunePlatelegs、RuneShield**。

| 装备 | 获取 | 备注 |
|---|---|---|
| RunePlatebody | **PhantasmGuardian**（Mausoleum）掉落，表权重 5/121 ≈ **4.1%/杀** | 约 24 杀；Guardian 是 Magic 100，建议用 Ranged/带食物 |
| RunePlatelegs | **PhantasmKnight**（Mausoleum）掉落，0.6×5/121 ≈ **2.5%/杀** | 约 40 杀；Knight 是 Melee 61–76 |
| RuneSword | PhantasmKnight 掉落 ≈ 15%/杀 | 用于 **Block** 姿态练 Defence |
| RuneShield | 自造：**Smithing 62 + 3 RuniteBar** | 也可用 PhantasmShield（144 防护，Def63，0.8% 掉落）但太稀有 |
| RuneScimitar | 已有 | 换上；Power 1708 vs Toxic 1204 |

- **Mausoleum 解锁**：需要 Copper Slayer Permit（你已购买）✅。
- **好处**：不用消耗 MQ16 预留的 RuniteBar，也不用把 Smithing 练到 67/70。
- **Rune 套防护**：917（四件）+ RuneShield 138 = **1,055**；加 TreantNecklace 75 = **1,130**。

### 2. Amulet / Cape / Ring

| 装备 | 防护 | 获取 | 备注 |
|---|---:|---|---|
| **TreantNecklace** | 75 | **WillowTreant**（Misty Thicket，WC35 解锁） | 0.5×72/1661 ≈ **2.2%/杀**，约 46 杀；Magic 84，带食物/远程 |
| SandNomadCape | 99 | SandNomad（Desert Plains） | 0.25×2/183 ≈ **0.27%/杀**，约 366 杀，太稀有；不急 |
| GriffinCloak | 129 | Beastcrafting 85（GriffinFeather 35） | 长期 |
| AstralCloak | 114 | Runecrafting/Astral 配方（NightreedBraid 24 等） | 长期 |
| SilverDiamondRing | 45 | Crafting 90（SilverBar + Diamond） | 长期 |
| SilverDiamondAmulet | 113 | Crafting 90 | 长期 |

- **近期只做 TreantNecklace**；披风/戒指留到后期。
- 没有披风时，Rune+Treant 的 Magic Amalgamation 逐击 302 > 297；**用 Ranged 打 Magic Amalgamation** 即可绕开。

### 3. Dragon / Dragonrune（Talm 挂机目标）

| 装备 | 获取 | 要求 |
|---|---|---|
| DragonHelmet | 自造 / DrownedPirateCaptain、StarblightedWarrior | Smithing 89 + 2 DragoniteBar |
| DragonPlatebody | 自造 / StormFang | Smithing 95 + 5 DragoniteBar |
| DragonPlatelegs | 自造 / RubyDragon | Smithing 93 + 4 DragoniteBar |
| DragonBoots | 自造 / BloodHound、DrownedQuartermaster | Smithing 89 + 2 DragoniteBar |
| DragonShield | 自造 / SandNomadWarrior、Krakeling、StormBeast | Smithing 91 + 3 DragoniteBar |
| Dragonrune 全套 | 自造 | Smithing 90 + Astrology 90 |

- **DragoniteBar**：Mining 85 挖 DragoniteOre + Smithing 85 熔炼（1 ore + 12 Coal）。
- Dragon 全套 + DragonShield = **1,400 防护**；+Treant 75 = 1,475；Talm 逐击 304 > 297，**还差一件披风/戒指**。
- 加 SandNomadCape（99）→ 1,574 → Talm 295 < 297（极薄）；加 SilverDiamondRing（45）→ 1,619 → 291。
- **Dragonrune 全套 + DragonShield + Treant = 1,624 → Talm 291**，比 Dragon+披风更稳，但 Smithing/Astrology 90。

### 4. Auto Eat 3（替代 Dragon 的 Talm 方案）

- 要求：**HP 80 + Blackstone Gauntlet ×10 + 10,000,000 GP**。
- 效果：阈值 **35%**；HP 99 时 346.5。
- **Rune 套 + AutoEat3 + HP99**：Talm 337 < 346.5 → 逐击安全，装备成本远低于 Dragon。
- 但 10M GP 是硬门槛；你当前 11.6k GP，属于长期目标。

### 5. Drowned（Endgame）

- 来源：**KrakenChest**（Sunken Tower/MQ17 后内容）。
- 全套 + KrakelingShield = **1,656 防护**；+Treant 75 = 1,731 → 所有目标 HP90 就安全。
- 属于 MQ17 之后/毕业装，不作为前置目标。

---

## 六、升级路径（按顺序）

### Phase 1：Rune 套（完成 MQ16 后立即做）
1. **Def 56 → 60**（Block 姿态 + AdamantSword/RuneSword，约 78k XP）。
2. **Mausoleum 刷 Rune**：
   - PhantasmKnight：RunePlatelegs、RuneSword（约 40 杀）
   - PhantasmGuardian：RunePlatebody（约 24 杀；Guardian 是魔法怪，用 Ranged/带食物）
3. **Smithing 62 造 RuneShield**（3 RuniteBar；用 MQ16 奖励的 250 RuniteBar）。
4. 换上：RuneHelmet/Body/Legs/Boots/Shield + RuneScimitar + TreantNecklace。
5. **WillowTreant 刷 TreantNecklace**（约 46 杀）。

### Phase 2：HP 90 + 近战 70–80
- Attack/Strength 58/62 → 70–80；Defence → 70–80；HP → 90。
- 日常训练点：Drake / Tainted Treant / Harpy（README 5.5，约 23–25k XP/h）。
- 姿态：**Block** 练 Defence；**Slash** 练 Attack+Strength；**Crush** 练 Strength。
- 目标：Rune 套 + HP90 + Atk/Str 70–80 + Ranged 60–70。

### Phase 3：Amalgamations 逐击挂机
- Melee Amalgamation：Melee，Rune + Treant。
- Ranged Amalgamation：Melee，同上。
- Magic Amalgamation：**Ranged**（当前远程套）+ HP90。
- 先手动吃打几轮，确认逐击伤害与补血节奏；稳定后再 AFK。

### Phase 4：Talm
- **近期**：Rune + HP90–99 + 手动吃；Talm 4 连击不要完全 AFK。
- **中期**：AutoEat3（Rune+HP99）或 Dragon+披风/戒指（HP99）。
- **长期**：Dragonrune/Drowned + AutoEat3，真 AFK。

---

## 七、训练路线与时间

| 目标 | 推荐点位 | XP/h（总） | 备注 |
|---|---|---:|---|
| Def 56→60 | Tainted Treant / Drake（Block） | ~24k | 约 4h |
| Atk/Str 70 | Tainted Treant / Drake（Slash） | ~24k | Attack 约 90h（Slash 同步练 Strength，Str 约 32h） |
| Ranged 59→70 | Murkwood Weaver 等（Accurate） | ~22k | 约 29h |
| HP 80 | 同上 | ~24k | HP 分到 ~6k/h，约 270h |
| HP 90 | 同上 | ~24k | 约 830h |
| HP 99 | 同上 | ~24k | 约 2,000h |

> 这些是“总 XP/h”估算，HP 的份额约 0.133/0.533 ≈ 25%。**HP 90–99 是长期挂机目标**；短期先完成 MQ16/MQ17（手动吃）。

---

## 八、战斗掉落推荐（固定区域）

> 只列固定 CombatArea（非任务区域）；任务怪已排除。掉率括号为期望击杀数 ≈。

### 8.1 现在就能刷（优先）

| 装备 | 槽 | 核心属性/特效 | 来源（区域 / HP） | 掉率 |
|---|---|---|---|---:|
| **RunePlatebody** | Torso | 366 防护，Def60 | PhantasmGuardian（Mausoleum / 64） | 4.13%（≈24） |
| **RunePlatelegs** | Legs | 275 防护，Def60 | PhantasmKnight（Mausoleum / 61） | 2.48%（≈40） |
| **RuneSword** | Weapon | 1708 Power，Atk60；可用 Block | PhantasmKnight | 14.88%（≈7） |
| **PhantasmSword** | Weapon | 1764 Power；20% PhantasmStrike（2×1.0 + Phantasm） | PhantasmKnight | 0.50%（≈200） |
| **PhantasmShield** | Offhand | 144 防护，Def63 | PhantasmGuardian | 0.83%（≈120） |
| **TreantNecklace** | Amulet | 75 防护 | WillowTreant（Misty Thicket / 48） | 2.17%（≈46） |
| **DawnsteelPlatebody** | Torso | 426 防护，Def70 | SeaDrake（Sea Cliffside / 122） | 4.54%（≈22） |
| **ToxicWeaverHat** | Helmet | 126 防护，Magic55/Def45 | MurkwoodWeaver（Murkwoods / 51） | 2.57%（≈39） |
| **MudWizardRobes / Bottoms** | Torso / Legs | 366 / 275 防护，Magic60/Def50 | SiltMass（Silted Oasis / 80） | 6.37% / 6.19%（≈16） |
| **CulfishShield** | Offhand | 124 防护，Magic54 | Culfish（Crescent Lake / 35） | 0.56%（≈179） |
| **SiltspinnerCoif** | Helmet | 97 防护，Ranged42/Def32 | Siltspinner（Silted Oasis / 32） | 0.13%（≈769） |
| **HarpyBoots** | Boots | 120 防护，Ranged52/Def42 | Harpy（Towering Divide / 45） | 0.54%（≈185） |
| **MapToAshenLands** | 特殊道具 | 解锁 Ashen Lands（非装备但很值得） | WillowTreant | 0.12%（≈833） |

> **Mausoleum 是当前最划算的刷点**：Rune 身/腿 + PhantasmSword/Shield 都在这里，敌人 HP 61–64，且你已有 CopperSlayerPermit。

### 8.2 中期（Slayer / Agility 门槛）

| 装备 | 槽 | 核心属性 | 来源（区域 / HP） | 掉率 |
|---|---|---|---|---:|
| **RuneShield** | Offhand | 138 防护，Def60 | SandNomadWarrior（Desert Plains / 86）6.06%；StormBeast（Storm Valley / 165）14.73%；Krakeling（Drowned Abyss / 255）5.25% | 也可 Smithing62 自造 |
| **DawnsteelShield** | Offhand | 160 防护，Def70 | SandNomadWarrior 3.03%；StormBeast 12.27% | ≈33 / 8 |
| **DragonShield** | Offhand | 183 防护，Def80 | SandNomadWarrior 1.52%；StormBeast 9.82%；Krakeling 3.67% | ≈66 / 10 / 27 |
| **SilverDiamondAmulet** | Amulet | 113 防护，Def65 | Glowsquid（Glowing Depths / 88）5.99%；SandMummy（Sea of Sand / 79）1.11% | ≈17 / 90 |
| **SilverDiamondRing** | Ring | 45 防护，Def50 | SandMummy 1.48%；DrownedCrewman（Shipwreck Isles / 157）6.93% | ≈68 / 14 |
| **SandNomadCape** | Cape | 99 防护，HP65 | SandNomad（Desert Plains / 68） | 0.27%（≈370） |
| **WindDrifterAmulet** | Amulet | 113 防护，Def75 | WindDrifter（Windy Plains / 80） | 0.17%（≈588） |
| **DragonPlatebody** | Torso | 486 防护，Def80 | StormFang（Storm Valley / 148） | 2.50%（≈40） |
| **DragonPlatelegs** | Legs | 365 防护，Def80 | RubyDragon（Gemstone Pinnacles / 165） | 0.19%（≈526） |
| **DragonHelmet** | Helmet | 183 防护，Def80 | DrownedPirateCaptain（Shipwreck Isles / 175）6.64%；StarblightedWarrior（Moonscarred Crater / 150）2.62% | ≈15 / 38 |
| **DragonBoots** | Boots | 183 防护，Def80 | BloodHound（Bloodlands / 170）6.41%；DrownedQuartermaster（Shipwreck Isles / 168）6.64% | ≈16 / 15 |

### 8.3 后期特殊武器（独特效果）

| 装备 | 核心属性/特效 | 来源 | 掉率 |
|---|---|---|---:|
| **DragonScimitar** | 2268 Power，Atk80 | KelsarinWastelander（145）8.32%；DrownedFlayer（247）3.67% | ≈12 / 27 |
| **DragonSword** | 2268，Atk80；可 Block | StarblightedWarrior（150） | 9.27%（≈11） |
| **DragonSpear** | 2268，Atk80 | BabyWurm（Sea of Sand / 220） | 26.15%（≈4） |
| **DragonJavelin** | 2268，Rng80 | KelsarinSkirmisher（148） | 20.80%（≈5） |
| **DragonDagger** | 2268，Atk80 | BloodImp（148）2.66%；StormFang（148）1.67% | ≈38 / 60 |
| **Dragon2HSword** | 2268 | BloodReaper（195） | 2.63%（≈38） |
| **DragonCrossbow / 2HCrossbow** | 2268 | DrownedVessel（215）1.89%；DrownedRifleman（162）2.21% | ≈53 / 45 |
| **KelsarinJavelin** | 2604，Rng92 | KelsarinSkirmisher | 16.64%（≈6） |
| **KelsarinMaul** | 2604；15% CrushingBlow | KelsarinMauler（152） | 0.07%（≈1,429） |
| **KelsarinBow / Staff** | 2604 | KelsarinArcher / Warmage | 0.08% / 0.06% |
| **BloodSappingDagger** | 2548；25% Hemorrhage + 5% 吸血 | BloodImp（148） | 0.13%（≈769） |
| **BloodVolleyBow / ReapScythe / SpikesStaff** | 2548 | BloodFiend / BloodReaper / BloodSummoner | 0.09% |
| **StarblightWand / Sword** | 2268；需 Astrology80 | StarblightedMage / Warrior（150） | 0.11% |
| **MindShatterWand** | 2688；30% MindShatter；-4 Water rune | DrownedOne（210） | 0.05% |
| **PsychicBlastCrossbow** | 2688 | DrownedVessel（215） | 0.05% |
| **FlayingGraspWhip** | 2688；30% FlayingGrasp | DrownedFlayer（247） | 0.05% |

### 8.4 你已有、可跳过

- **ToxicRazorsScimitar**（ToxicRazorfish 0.68%，Toxic Bog）
- **ToxicPowderWand**（ToxicMoth 0.78%，Toxic Bog）
- **MantisDefender**（MangroveMantis 1.36%，Green Mangroves）
- **HarpyBoots**（Harpy 0.54%）
- **SiltspinnerCoif**（Siltspinner 0.13%）
- **RuneHelmet / RuneBoots / RuneGloves / RuneDefender / RuneScimitar**

### 8.5 推荐顺序

1. **Mausoleum**：RunePlatebody + RunePlatelegs；顺手刷 PhantasmSword / PhantasmShield。
2. **WillowTreant**：TreantNecklace（+ 顺手 MapToAshenLands）。
3. **SeaDrake**：DawnsteelPlatebody（有 Rune 套后再去）。
4. **Slayer60 + Silver Permit** 后：SandNomadWarrior 的 RuneShield / DawnsteelShield / DragonShield。
5. **Agility70 + Evasion** 后：Glowsquid 的 SilverDiamondAmulet。
6. 后期再考虑 Dragon / Kelsarin / Blood / Drowned 武器。

---

## 九、注意事项

1. **多段攻击**：本文逐击表按单段 < 自动进食阈值；Talm 的 4 连击总爆发仍可能超阈值，**不要完全无人值守**。
2. **`combat_calc.py` 的 `safe85` 不是实际 auto-eat 判定**：它把整段多段攻击当一次爆发；DLL 确认多段攻击逐段结算，auto-eat 在每段之间触发。实际挂机请以逐击表为准。
3. **风格（2026-12-10 修正）**：三个 Amalgamation 是**同风格免疫**，必须用对应风格（Melee/Ranged/Magic）；旧文“Magic Amal 用 Ranged / Ranged Amal 用 Melee”作废，详见文末《同风格免疫修正》。
4. **食物**：LobsterSandwich（330）/CherryPie（417 + 10% 闪避）/StrawberryCake（286 + 15 防护）；自动进食开着。
5. **Dragon/AutoEat3 都是长期目标**；不要为了 MQ17 的 10+1 次击杀去硬刷 Dragon。先 Rune + 手动吃完成，再慢慢升级。
6. **数据版本**：`MelvorBase.json` 是 2026-11-26 快照；如果游戏更新，先用 `extract_melvor_data.py` 重新提取。

---

## 十、MQ17 Amalgamation 同风格免疫修正（2026-12-10）

> 数据：2026-12-10 存档 + `MelvorBase.json` + `combat_calc.py`。**本段不讨论 Talm。**

### 10.1 当前状态

- 等级：Atk 60 / Str 63 / Def 60 / **HP 64** / Rng 60 / Mag 48。
- 最大生命：**640**；Auto Eat 2 = **30%** → 阈值 **192**。
- Auto Eat 3 未买：35%（不是 40%；40% 还要 ValeMajor4）；需要 **HP 80 + Blackstone Gauntlet ×10 + 10,000,000 GP**。
- 当前主装备：RuneHelmetU / RuneSword / AdamantPlatebodyU / MantisDefender / AdamantPlatelegs / RuneBootsU。

### 10.2 免疫规则（必须同风格）

| 敌人 | 被动 | 免疫 | 只能使用 |
|---|---|---|---|
| Melee Amalgamation | `MeleeVulnerable` | Ranged / Magic | **Melee** |
| Ranged Amalgamation | `RangedVulnerable` | Melee / Magic | **Ranged** |
| Magic Amalgamation | `MagicVulnerable` | Melee / Ranged | **Magic** |

> 旧文“Ranged Amal 用 Melee、Magic Amal 用 Ranged”作废；用错风格伤害为 0。

### 10.3 敌人最大命中 / 爆发（未减伤）

| 敌人 | 最大命中 | 最危险攻击 | 单段 | 理论总和（非 auto-eat 判定） |
|---|---:|---|---:|---:|
| Melee Amal | 309 | PhantasmStrike 2×1.0 | 309 | 618 |
| Ranged Amal | 304 | JavelinTosses 3×0.7 / GullWing 2×0.85 | 258 | 638 |
| Magic Amal | 295 | Soulblast 1×1.0 + 8% 当前 HP；ToxicPowder 3×0.6 | 295 + 8%HP | 531 |

### 10.4 当前可用装备与受击（HP 64）

| 敌人 | 必须风格 | 推荐装备 | 防护 | 单段受击 | 理论总和 | 我对敌命中 / DPS | 10 杀 |
|---|---|---|---:|---:|---:|---|---:|
| Melee Amal | **Melee（Slash）** | RuneHelmetU + RuneScimitar + AdamantPlatebodyU + **RuneShield** + AdamantPlatelegs + RuneBootsU + RuneGloves + SilverRubyAmulet/Ring | 1,013 | **202** | **404** | 28% / 5.7 | ~34 分 |
| Ranged Amal | **Ranged（Long-Range）** | HardElkCowl + ChainmailBodyU + ElkLeatherChaps + HarpyBoots + ElkLeatherVambraces + ToxicStrikesBow + AdamantArrows | 766 | **185** | **457** | 80% / 12.4 | ~14 分 |
| Ranged Amal | Ranged（Long-Range） | 同上但 **RuneJavelin + ChainmailShield** | 859 | 147（Javelin）/ 179（GullWing） | 442 | 71% / 11.1 | ~16 分 |
| Magic Amal | **Magic（Offensive）** | DustWizardHat/Robes/Boots（Magic 50）+ AirWizardBottomsU + AmuletOfMagic + BasicWizardMitts | 730 | 214 + 8%HP（HP64 时 265） | 385 | 40% / 5.5 | ~33 分 |
| Magic Amal | Magic | MudWizardHat（Magic 60）+ 同上 | 753 | 212 + 8%HP（HP64 时 263） | 382 | 40% / 5.5 | ~33 分 |

- 当前 HP 64 / AutoEat2 阈值 192：**Melee 单段 202 已超阈值**；Ranged 185 勉强低于阈值；Magic 单段 263–265 远超。
- 敌人命中率：Melee ≈30%、Ranged ≈77%、Magic ≈60–61%；Ranged/Magic 的爆发更容易打中。

### 10.5 需要多少 HP

| 敌人 | AutoEat2（30%，15% 余量）单段安全 | AutoEat3（35%）单段安全 | 备注 |
|---|---|---|---:|
| Melee Amal（单段 202） | **HP ≥ 80** | HP ≥ 68（但 AE3 本身要 HP80） | 总和 404 只是理论值；auto-eat 逐段触发，见 10.9 |
| Ranged Amal（单段 185/147） | **HP ≥ 73**（javelin+盾 HP71） | HP ≥ 63 | 总和 442–457 只是理论值；见 10.9 |
| Magic Amal（单段 291 @HP99） | 不可行（8%HP 惩罚；无余量也要 HP98+） | **HP99（15% 余量）** | 总和 382 只是理论值；见 10.9 |

> 结论：**实际 AFK 判据是单段**（auto-eat 会在每段命中之间触发）。Melee HP80、Ranged HP73、Magic HP99 + AutoEat3 即可；旧“整段爆发”列不应作为否决条件。

### 10.6 推荐升级顺序

1. **HP 64 → 80**：买 AutoEat3 的硬门槛，同时让 Melee 单段进入安全区。之后继续 **HP 96–99**（Magic 单段/爆发需要）。
2. **Defence 60 → 70+**：提高闪避，降低敌人命中率和食物消耗。
3. **Melee**：
   - 当前 RuneHelmetU/RuneBootsU/Adamant 身腿 + RuneShield 已可用；单段 202，HP80 + AutoEat2 可逐击挂。
   - 想更稳：补 **RunePlatelegs（Smithing 67）/ RunePlatebody（Smithing 70）**，防护 1,083；不需要为了“总和”去硬刷 Dragon。
4. **Ranged**：
   - 换 **HardElkLeatherCowl + ChainmailBodyU + ElkLeatherChaps + HarpyBoots + ElkLeatherVambraces**；武器可用 ToxicStrikesBow+AdamantArrows，或 **RuneJavelin + ChainmailShield**（防护更高）。
   - HP73+ 可逐击挂；Javelin 3 段会在每段之间触发 auto-eat，不需要按 442–457 的总和来配装。
5. **Magic**：
   - Magic 50 解锁 **DustWizard 套**；Magic 60 换 **MudWizardHat**。
   - 武器：AirStaff（+15% 魔法伤害，但占副手）或 ToxicPowderWand（可配 ChainmailShield 加防护，但会降命中）。
   - **HP99 + AutoEat3** 可逐击挂（Soulblast 291、ToxicPowder 单段 177）；总和 382 不是实际判定。
6. **AutoEat3**：HP80 + Blackstone Gauntlet ×10 + 10M GP；这是 Magic 逐击安全的关键升级。

### 10.7 食物与消耗

- 粗略敌方 DPS：Melee ≈9.4、Ranged ≈27.9、Magic ≈21.7。
- Ranged 命中率高但击杀快（10 杀约 14 分）；Magic 慢（约 33 分），食物消耗更大。
- 推荐 LobsterSandwich（330）/ CherryPie（417 + 10% 闪避）/ StrawberryCake（286 + 15 防护）；自动进食保持开启。

### 10.8 结论（不含 Talm）

- **实际 AFK 判据是单段，不是整段总和**：auto-eat 会在每段命中之间触发（见 10.9）。
- **逐击安全**：
  - Melee：HP80+，Rune/Adamant + RuneShield；单段 202 < AutoEat2 阈值 240。
  - Ranged：HP73+，HardElk/Chainmail/Elk + bow 或 javelin+盾；单段 185/147。
  - Magic：HP99 + AutoEat3（35%）单段 291 < 阈值 346.5；需要 Magic 50/60 的 Dust/Mud 套。
- **多段总和 404 / 442–457 / 382 不是实际风险**：它只是“所有段同时命中”的理论值；游戏是逐段结算的。
- **仍需注意**：单段不能从阈值上方直接打到 0（上面的 HP 门槛已覆盖）；食物要够；`AutoEatLimit` 基础是 100% MaxHP，如果被降低/食物耗尽，才需要额外留余量。
- **最优先升级**：HP 64→80（AutoEat3 门槛 + Melee 逐击安全），然后 HP→99（Magic 逐击）；Defence→70+；Magic→50/60。AutoEat3 本身要 HP80 + Blackstone Gauntlet ×10 + 10M GP。

### 10.9 Auto Eat 与多段攻击（DLL 确认）

反编译 `CharacterComponent/AttackAction` + `FoodComponent`：

1. **多段攻击不是一次性结算**：`AttackAction.PerformAttack` 每段 hit 单独调用 `ICharacterHealth.Damage`；之后才用 `HitTimer.StartWithInterval(Hit.Interval)` 进入下一段。Amalgamation 的段间隔是 **250–600ms**。
2. **每次 HP 下降都会触发 auto-eat**：`FoodComponent.HealthSelfCurrentChangedHandler` 在 `NewValue < OldValue && NewValue != 0` 时立即调用 `AutoEat()`；`AutoEat` 同步吃多份食物，恢复到 `AutoEatLimit × MaxHP`（基础 limit = 100%，即满血）。
3. 因此，**连击的每一段之间 auto-eat 都会生效**，不是“都吃完才结算”。安全判据应看**单段最大伤害**。
4. 唯一例外/注意：
   - 单段如果从阈值上方直接打到 0，auto-eat 来不及救（所以单段 < 阈值是必要条件）。
   - 食物耗尽或 `AutoEatLimit` 被降低时，连续多段才会更危险。
   - DoT（毒/流血）的每跳也是 HP 变化，同样会触发 auto-eat。
