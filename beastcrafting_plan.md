# Beastcrafting 当前 45 → 60 最快路径

数据：`MelvorBase.json`（`EntityConfig["MelvorBase:Beastcrafting"]` 145 条）+ 2026-12-11 存档
当前：Shane，Beastcrafting **45 级**，XP **67,350**，GP 约 115 万
目标：**60 级**（273,740 XP），还需 **206,390 XP**

配套脚本：`beastcrafting_plan.py`（读当前存档，按库存 + 狩猎贪心排路线）

```bash
python3 -I beastcrafting_plan.py --bin save_decoded.bin --target 60
```

## 结论

| 阶段 | 内容 | XP | 耗时 |
|---|---|---:|---:|
| 45 → 55 | 清库存：鹿角、狼牙、蛇牙、龙骨骷髅、蛛丝、黑牙帽 | 99,387 | **6.15h** |
| 55 → 60 | Harpy 狩猎 + Harpy 弩 + Beastslayer + 铁钢食物袋 | 107,394 | **11.38h** |
| **合计** | | **206,781** | **约 17.5h** |

当前实际加成（脚本从存档读取）：

| 来源 | 加成 |
|---|---|
| BeastcraftingPotionP1A + Station I/III + Nibbles | SkipStep **+12%** |
| Station III | Preservation **+2%** |
| BeastcraftingGlovesI + Station II/IV + CeedyrD1/D2 | Doubling **+9%** |
| 占星 CeedyrC2 | XP **+2%** |

> Doubling 只增加产出，不增加 XP；Preservation 只省材料。时间按 Skip 后的期望值计算。

## 1. 阶段一：45 → 55（约 6.15h）

按 XP/h 从高到低清库存；同一配方可一次连续做，材料用完为止。

| 配方 | 次数 | XP | XP/h | 耗时 | 主要材料 |
|---|---:|---:|---:|---:|---|
| **ElkAntlerChisel**（44） | 2,380 | 33,987 | 19,473 | 1.75h | ElkAntler 2,333（全用） |
| **WolfFangAmulet**（49） | 212 | 21,408 | 19,671 | 1.09h | WolfFang 2,082（全用）、SilverBar 212、ReinforcedString 212 |
| **ToadskinAmulet**（40） | 40 | 3,101 | 15,101 | 0.21h | ScampToadskin 40、GreenToadskin 40（全用） |
| **GreenDragonscaleShield**（46） | 6 | 661 | 14,508 | 0.05h | SmallGreenDragonscale 6（全用）、AdamantiteBar 12 |
| **SnakeFangRing**（31） | 63 | 2,827 | 12,240 | 0.23h | SnakeFang 124（全用）、SilverBar 63 |
| **TrackersBandI**（22） | 110 | 4,039 | 8,345 | 0.48h | ScampToadskin 110、SilverBar 110、Topaz 110 |
| **SpiderSilkTrappingSatchel**（51） | 23 | 3,214 | 21,173 | 0.15h | SpiderSilk 338、Leather 68、ReinforcedString 68 |
| **DragonboneOffhandGlaive**（53） | 189 | 23,327 | 17,842 | 1.31h | SmallDragonBone 371（全用）、RuniteBar 378 |
| **BlackFangCamoHat**（53） | 88 | 6,732 | 7,638 | 0.88h | BlackFang 86（需打 9 次 BlackFangSpider）、SpiderSilk 86、Feathers 172、Leather 86 |
| **GreenDragonhideCowl**（55） | 1 | 61 | 12,295 | 0.01h | GreenDragonhideLeather 5、ReinforcedString 2 |
| ThornbackCamoHat（24） | 1 | 31 | 10,432 | 0.00h | 库存 |
| **合计** | | **99,387** | | **6.15h** | |

要点：

- **鹿角全部做 Chisel/Carver**，不要做 ElkAntlerHelmet：Chisel 19.5k XP/h，Helmet 只有约 14k。
- **狼牙全部做 Amulet**，不要做 TrackersBandIII：Amulet 19.7k XP/h 更高，且 TrackersBandIII 会抢狼牙。
- **SmallDragonBone 全部做 Glaive**；RuniteBar 由 RuniteOre + Coal 现熔（Smithing 68 足够）。
- **BlackFangCamoHat** 是 54→55 的过渡：需要 9 次 BlackFangSpider 狩猎；如果你不想打，可改用 HarpyBow/HarpyCrossbow，但会多花约 1–2h。
- 到 55 级时约 **166,700 XP**（55 级门槛 166,634）。

## 2. 阶段二：55 → 60（约 11.38h）

核心：**打 Harpy 拿 HarpyFeather，配合库存 WolfFur 做 Beastslayer**；Harpy 弩用来补足 55–57 和 59–60 的空档。

| 等级段 | 配方 | 次数 | XP | XP/h | 耗时 | 主要材料 |
|---|---|---:|---:|---:|---:|---|
| 55–56 | **HarpyCrossbow**（55） | 86 | 17,456 | 8,333 | 2.09h | HarpyFeather 860、RuneCrossbowHead 86、Mahogany 258、Bowstring 86 |
| 56 | **IronsteelFoodPouch**（56） | 189 | 8,290 | 17,083 | 0.49h | IronsteelBar 185、ElkLeather 185、ReinforcedString 556 |
| 56–57 | **Harpy2HCrossbow**（56） | 28 | 11,167 | 8,663 | 1.29h | HarpyFeather 560、RuneCrossbowHead 56、Mahogany 168、Bowstring 28 |
| 57–59 | **BeastslayerBottomsI**（57） | 462 | 44,297 | 9,300 | 4.72h | WolfFur 2,264、HarpyFeather 2,264、Leather 906、ReinforcedString 453 |
| 59 | **BeastslayerBodyI**（59） | 183 | 25,386 | 9,488 | 2.68h | WolfFur 1,076（剩余全部）、HarpyFeather 1,076、Leather 538、ReinforcedString 179 |
| 59–60 | **Harpy2HCrossbow**（56） | 2 | 798 | 6,818 | 0.12h | 余料补刀 |
| **合计** | | | **107,394** | | **11.38h** | |

要点：

- **WolfFur 是阶段二的核心库存**（3,340 个）。优先给 **BottomsI / BodyI**；不要大量做 BeastslayerHelmetI（56 XP/4 Fur，XP/Fur 最低）。
- Harpy 每次狩猎期望 **58 HarpyFeather**；本阶段共需约 **4,800 根**，即 **83 次 Harpy**，约 **5.7h**。狩猎时间已含在上表。
- **RuneCrossbowHead** 由 Smithing 做：3 RuniteBar/个；146 个头部共 438 RuniteBar。加上 Glaive 的 378 根，共需 **816 RuniteBar**，即 816 RuniteOre + 4,896 Coal（库存 3,700 矿 / 16,241 煤，足够）。
- **Bowstring 116 个**：库存 157，够；若之前用掉，可用 Flax 补。
- **IronsteelFoodPouch** 需要 ElkLeather 185：库存 61 + 用 ElkHide 250 现做 125 个；IronsteelBar 库存 230，够 189 次（Preservation 后 185）。
- 最后 2 次 Harpy2HCrossbow 只是补 XP；如果 WolfFur/材料有富余，可改做 1 次 BeastslayerBodyI（需 6 Fur），时间差不多。

## 3. 狩猎与材料清单

### 3.1 狩猎（期望值）

| 动物 | 次数 | 主要产物 | 耗时 |
|---|---:|---|---:|
| **Harpy**（53） | 83 | HarpyFeather 4,814、BigBone 83 | 5.71h |
| **BlackFangSpider**（59） | 9 | BlackFang 94.5、SpiderSilk 171 | 0.56h |

- 陷阱消耗约 `(83+9) × 2.35 ≈ 216` 个；用 Basic Net 约 **1.4 万 GP**，也可自己做。
- 狩猎时会自动获得 Hunting 经验（Harpy 798/次，BlackFangSpider 866/次），但不是本目标。

### 3.2 关键材料

| 材料 | 需求 | 库存 / 来源 |
|---|---:|---|
| ElkAntler | 2,333 | 2,333（全用） |
| WolfFang | 2,078 | 2,082（全用） |
| ScampToadskin | 147 | 147（全用） |
| GreenToadskin | 39 | 40（全用） |
| SmallDragonBone | 370 | 371（全用） |
| WolfFur | 3,340 | 3,340（全用） |
| HarpyFeather | 4,800 | 83 次 Harpy |
| BlackFang | 86 | 9 次 BlackFangSpider |
| Leather | 约 1,597 | 库存 1,309 + Cowhide 现做约 290 |
| ReinforcedString | 约 1,591 | 4,342 |
| SilverBar | 约 417 | 1,125 |
| Topaz | 110 | 3,246 |
| RuniteOre | 816 | 3,700 |
| Coal | 约 4,944 | 16,241 |
| IronsteelBar | 185 | 230 |
| ElkHide | 250 | 251 |
| Cowhide | 约 419 | 3,433 |
| MahoganyLog | 438 | 1,273 |
| Bowstring | 116 | 157 |
| GreenDragonhide | 5 | 7 |
| SpiderSilk | 424 | 1,524 + 黑牙蛛产出 |

> 以上按当前 Preservation +2% 折算；实际会有少量浮动。Doubling +9% 可能额外产出成品，不影响 XP。

## 4. 操作顺序与注意事项

1. **先清库存**：鹿角 → 狼牙 → 蟾蜍皮 → 龙鳞盾 → 蛇牙戒 → TrackersBandI → 蛛丝包 → 龙骨骷髅 → 黑牙帽。材料用完再进入下一项，不要提前把 WolfFang 拿去做 TrackersBandIII。
2. **55 级后转 Harpy**：先做 HarpyCrossbow 到 56，再做 IronsteelFoodPouch 清 ElkHide/ElkLeather 库存，然后 Harpy2HCrossbow 到 57。
3. **57 级后优先 BottomsI**，把 WolfFur 留到 59 级做 BodyI；59 级用 BodyI 收尾。若 WolfFur 不足，用 Harpy2HCrossbow 补，约 8.3k XP/h。
4. **装备**：BeastcraftingGlovesI、BeastcraftingPotionP1A 已装；确认 Station I–IV 已买。换装备/占星后重跑脚本。
5. **不要做的事**：
   - 不要把 WolfFur 大量做 BeastslayerHelmetI（XP/Fur 最低）。
   - 不要为了低阶 Scamp/GreenToad 皮去狩猎；库存刚好够，现打很慢。
   - 不要做 ElkAntlerHelmet；Chisel 更快。
6. **时间浮动**：狩猎成功率、批次取整、陷阱补充会让总时间在 **17–19h** 之间；材料不足时脚本会提示停点。

## 5. 历史：33 → 45 路线（旧计划，保留备查）

| 阶段 | 配方 | 狩猎 | 时长 |
|---|---|---|---:|
| 33 → 40 | Toadskin Trap Gloves（22） | Scamp Toad（27，Net） | ≈7.14h |
| 40 → 45 | Toadskin Amulet（40） | Scamp Toad + Green Toad（45） | ≈6.38h |
| **合计** | | | **≈13.5h** |

- 旧路线总消耗约 765 Basic Net、879 ScampToadskin、320 GreenToadskin；当时没有当前库存，按从零采集估算。
- 现在已有 147 ScampToadskin / 40 GreenToadskin，且已 45 级，直接走上面的 45→60 路线即可。

## 6. 机制依据（反编译 DLL 确认）

- 制作耗时 = `BaseInterval × Steps`（`RecipeHealth` 初始值 = Steps，每完成一步扣 1，归零出货）。
- 每次完成制作给 `BaseExperience`，**材料只扣一次**。
- `SkipStepChance` 缩短期望步数；`PreservationChance` 减少材料；`DoublingChance` 只影响产出。
- 狩猎：调查 4s（成功率 0.5，连续失败 2 次必成）→ 追踪 N 步 → 放陷阱（基础 0.4，每次失败 +0.02）；每次尝试消耗 1 个陷阱，只有成功那次给经验和产物。
- 经验曲线 `floor(0.25 × Σ floor(i + 300·2^(i/7)))`，上限 99。
