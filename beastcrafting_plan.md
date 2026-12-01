# Beastcrafting 33 → 45 最快路径（含 Hunting / Crafting 全链条）

## 结论

| 阶段 | 制作配方 | 狩猎对象 | 时长 |
|---|---|---|---:|
| 33 → 40 | **Toadskin Trap Gloves**（22 级） | Scamp Toad（27 级，Net） | ≈ 7.14h |
| 40 → 45 | **Toadskin Amulet**（40 级） | Scamp Toad + Green Toad（45 级，均为 Net） | ≈ 6.38h |
| **合计** | | | **≈ 13.5h** |

- 33→45 共需 **43,264** Beastcrafting 经验。
- 总消耗约 **765 个 Basic Net**；商店购买约 **49,725 金**，自己做约额外 **0.7h**。
- 如果仓库里已经囤了材料，直接从时间中扣除对应采集/制作时间；理论上只做成品（材料全有）约 **4.2h**。

## 机制依据（反编译 DLL 确认）

- **制作时长** = `BaseInterval × Steps`（`RecipeHealth` 初始值 = Steps，每完成一次动作扣 1 点，血量归零才出货）。
- **每次完成制作给** `BaseExperience` 经验，**材料只扣一次**（不是每步扣）。
- **狩猎**：调查（4s，成功率 0.5，连续失败 2 次后必成）→ 追踪 N 步（每步间隔随机）→ 放陷阱（基础成功率 0.4，每次失败 +0.02，仅成功那次给经验和产物）。
- **每次放陷阱消耗 1 个陷阱**（无论成败），所以每次成功约消耗 **2.35 个陷阱**。
- 技能上限 99，经验曲线为 `floor(0.25 × Σ floor(i + 300·2^(i/7)))`。

## 各阶段明细

### 阶段 1：33 → 40（18,976 XP）

**Toadskin Trap Gloves**：34 XP / 次，`3000ms × 5 步 = 15s`，材料 `1 ScampToadskin + 1 IronBar + 3 String`。

- 制作 ≈ 559 次 → Scamp Toad 狩猎 ≈ 187 次（每次 3 张皮）。
- 狩猎 4.12h + 制作 2.33h + 中间品（铁锭/绳子）0.70h ≈ **7.14h**，约 **2,658 XP/h**。

### 阶段 2：40 → 45（24,288 XP）

**Toadskin Amulet**：76 XP / 次，`3000ms × 7 步 = 21s`，材料 `1 ScampToadskin + 1 GreenToadskin + 1 SilverBar + 1 ReinforcedString`。

- 制作 ≈ 320 次 → Scamp Toad ≈ 107 次、Green Toad ≈ 32 次。
- 狩猎 4.24h + 制作 1.86h + 中间品（银锭/强化线）0.28h ≈ **6.38h**，约 **3,804 XP/h**。

## 材料 / 消耗清单（向上取整）

| 项目 | 数量 | 备注 |
|---|---:|---|
| ScampToadskin | 879 | Scamp Toad 约 293 次 |
| GreenToadskin | 320 | Green Toad 约 32 次 |
| IronBar | 559 | IronOre 559（Smithing 10） |
| SilverBar | 320 | SilverOre 320（Smithing 18） |
| String | 1,677 | Flax 559（Crafting 3） |
| ReinforcedString | 320 | Flax 320（Crafting 44） |
| Basic Net | ≈ 765 | 65 金/个 或 自做：Stick 1,530 + Rope 765 + String 2,295 |

## 备选

| 方案 | XP/h | 说明 |
|---|---:|---|
| Phase1 用 **Trackers Band I**（22 级） | 2,754 | 材料 `1 ScampToadskin + 1 SilverBar + 1 Topaz`，比 Trap Gloves 略快，但需要 527 个 Topaz；总时长约 **13.27h** |
| 40+ 用 **Green Toadskin Shield** | 2,779 | 不需要 Scamp，但比 Amulet 慢 |
| **Elk Antler Helmet**（43 级） | 3,610 | 需 AdamantiteBar（Smithing 45），略慢于 Amulet |
| 蛇皮线（Satchel + Ring） | ≈ 1,800–2,400 | 皮革要追到牛皮，综合反而慢 |

## 假设与注意

- 未计算装备、药水、Mastery Guild 的加速/增产。
- 按“相关材料从零开始采集/制作”估算；已有库存会显著缩短时间。
- 默认 Smithing ≥ 18（银锭）且 Crafting ≥ 44（强化线，你当前 49 没问题）。
- 陷阱可以商店买，也可以做；自己做需要 Stick/Wool 等基础材料。
- 狩猎本身会额外获得大量 Hunting 经验（约 6.7 万），但不是本目标。
