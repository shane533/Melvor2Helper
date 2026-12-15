# Crafting 升级路线规划（crafting_plan.py）

> 2026-12-15 更新：从「只到 60 级」扩展到 **当前 65 级 → 99 级**。
> 脚本：`python -I crafting_plan.py --bin save_decoded.bin --target 99`
> Melvor2Helper 的「升级规划」页签也会读取当前存档，自动展示库存可执行路线。

---

## 一、机制（与 Beastcrafting / Smithing 同一条公式）

反编译 DLL 结论（`RecipeHealth`）：**一次制作 = `BaseInterval × Steps` 毫秒**，
每完成一个 `BaseInterval` 扣 1 点 RecipeHealth，扣到 0 才出货；出货时给一次 `BaseExperience`，材料只扣一次。

```
制作耗时（秒） = Steps × BaseInterval / 1000
单次经验       = BaseExperience
XP/秒          = BaseExperience ÷ (Steps × BaseInterval / 1000)
```

Crafting 的 `BaseInterval` 绝大多数是 2000ms；`Steps` 从 1（切宝石、皮甲身）到 12（Caribou 身）不等。

> 旧结论纠正：不能按“每件固定 2 秒”算。多步配方会被严重高估，必须用 `Steps × BaseInterval`。

---

## 二、数据来源

| 数据 | 来源 |
|---|---|
| 静态配方 | `MelvorBase.json` → `Objects.ArtisanRecipe` + `EntityConfig["MelvorBase:Crafting"].Recipes` |
| 当前技能/库存 | 解压后的存档 `save_decoded.bin` |
| 完整配方表 | `crafting_recipes.csv`（174 条 Crafting 配方） |

Android/Mac 上用 `decode_save.py`（走 `dotnet` 的 `save_decode/`）；
**Windows 不需要 dotnet**：

```powershell
.\decode_save_win.ps1                      # 自动找 %APPDATA% 下最新的 .sav
.\decode_save_win.ps1 -Path .\save.rtf     # 或游戏内导出的 base64 字符串
```

---

## 三、银行库存解析

每格格式：

```
[int32 数量][bool 占位][bool 锁定][物品 ID 字符串]
```

- **数量写在物品名之前**，银行有多个标签页、标签页之间有表头。
- 用「相邻条目能首尾相接」校验，避免把统计字典里的数字当成库存；再按标签页汇总。
- 当前 `decode_save.py::parse_bank()` 与 `crafting_plan.py::parse_bank()` 使用同一套校验。

---

## 四、星光（Astral）配方

所有 `Astral*` 配方在数据里没有额外 `Requirements`，靠 Astrology 星座节点解锁。
`crafting_plan.py` 默认**排除** `Astral*`；如果已点出对应节点，加 `--with-astral` 重跑。

---

## 五、当前进度（2026-12-15 存档）

| 项目 | 数值 |
|---|---:|
| Crafting 当前等级 / XP | **Lv 66** / **508,946** |
| Lv 67 门槛 | 547,951（差 39,004） |
| Lv 99 门槛 | 13,034,427 |
| 66 → 99 还需 | **12,525,481 XP** |

当前库存快照中与 Crafting 直接相关的关键材料：

| 材料 | 库存 | 材料 | 库存 |
|---|---:|---|---:|
| Cowhide | 4,072 | Leather | 1,309 |
| ElkHide | 251 | ElkLeather | 57 |
| Flax | 255 | String | 1 |
| Rope | 5,949 | ReinforcedString | 4,094 |
| MahoganyLog | 1,004 | MagicLog | 387 |
| RuniteBar | 2,202 | DawnsteelBar | 2,088 |
| SilverBar | 877 | GoldBar | 329 |
| BlackOpal | 1,071 | Emerald | 100 |
| UncutEmerald | 88 | UncutDiamond | 29 |
| Stardust | 950 | — | — |

> 页面「升级规划 → 综合最优路线」会按当前存档计算材料获取 + 制作时间；
> 「库存加速评估」只列出直接用库存做时单次 XP/h 高于综合最优的配方；
> 库存变化后点击右上角「更新存档信息」即可重算。

---

## 六、综合最优路线（材料获取时间优先）

### 6.1 计算口径

1. **材料获取时间**：按当前存档技能等级可用的最高档来源，递归计算
   `材料时间 = 采集/制作动作时间 + 所需前置材料时间`；等级不够的来源不纳入。
2. **综合 XP/h** = `配方 XP ÷ (制作时间 + Σ 材料数量 × 材料时间)`。
3. **无库存综合最优**：按等级解锁逐步选择综合 XP/h 最高的配方，得到 65 → 99 的基础路线。
4. **库存加速评估**：再用当前库存抵扣材料时间，只有“库存版 XP/h > 综合最优”的配方才会被列为库存加速项。
5. 使用基础动作时间，不计当前装备/药水/占星/精通加成；Farming/Ranching 按单个生产位估算。
6. 页面综合路线同时列出：
   - **基础 XP/h**：只计算配方制作本身；
   - **材料准备时长**：每次制作需要准备的材料总时长；
   - **综合 XP/h**：计入材料准备后的实际速率。
   基础 XP/h 与综合 XP/h 的差距就是库存可抵消的空间；库存是否值得用，直接看它能否把这个差距补上。

> 当前采集等级下，部分高等级链条尚未解锁：
> MagicLog 需要 Woodcutting 75（当前 73）、DawnsteelBar 需要 Smithing 70（当前 68）、
> BloodHawk 需要 Hunting 78（当前 65）、Caribou 需要 Ranching 80（当前 64）、
> BloodHawkSpike / ToragHide 等也受对应采集等级限制。
> 因此这些高等级配方不会出现在综合最优基线里，直到对应采集技能达标。
> `Astral*` 配方需要 Astrology `HydenMajor2`；当前存档已解锁 HydenMajor2 时会自动纳入综合规划，未解锁时才排除。
> 当前存档的 Stardust 来源按 Mining 的 Fallen Star 估算（基础动作时间）。

### 6.2 候选配方参考

> 下表 `制作 XP/h` 只按配方自身耗时计算，不含采矿、砍伐、狩猎、副本时间。
> **注意：阶段表按等级解锁和材料可行性排列，不是按 XP/h 严格递增。**
> 75–86 的 BlackOpal 首饰是**库存过渡/替代方案**，不是相对 73–75 的速率升级；如果能持续供应 MagicLog / DawnsteelBar，ReinforcedLargeBirdNet（106.2k/h）仍然更快。
> 当前存档 Crafting 65 级；高等级配方需要先补对应技能等级。

| 等级段 | 推荐配方 | 单次 XP / 耗时 | 制作 XP/h | 关键材料 / 来源 |
|---|---|---:|---:|---|
| 65–73 | **BasicLargeBirdNet**（53） | 55 / 2s | 99,000 | MahoganyLog（Woodcutting 55）、RuniteBar（Smithing 55）、String（Crafting 3，Flax）、Rope（Crafting 23，Wool） |
| 65–73 | **ElkLeather → HardElkLeather 装备**（55–73） | 42–336 / 2–18s | 55k–75.6k | Cowhide + ElkHide（Hunting WildElk 47 / Ranching）；ElkLeather 本身 42 XP/2s |
| 73–75 | **ReinforcedLargeBirdNet**（73） | 118 / 4s | 106,200 | MagicLog（Woodcutting 75）、ReinforcedString（Crafting 44）、Rope（Crafting 23）、DawnsteelBar（Smithing 70） |
| 75–86 | **SilverBlackOpalAmulet / Ring**（75，库存过渡） | 288 / 267 / 12s | 86,400 / 80,100 | SilverBar（Smithing 18，SilverOre）、BlackOpal（Mining 宝石矿 / Thieving） |
| 78–86 | **GoldEmeraldAmulet / Ring**（78） | 196 / 173 / 12s | 58,800 / 51,900 | GoldBar（Smithing 38，GoldOre）、Emerald（Mining 宝石矿 / 切割） |
| 84–86 | **BlackSpiritBox**（84，速率升级） | 201 / 4s | 180,900 | BlackOpal、HardOakLog（Woodcutting 85）、AstralRune ×15（Runecrafting） |
| 85–95 | **CaribouLeather**（85）→ Caribou 装备 | 151 / 2s | 271,800 | Cowhide + CaribouHide ×3（Ranching Caribou 80）；Caribou 装备 85–95 约 47.6k–78.3k/h |
| 85–95 | **StuddedElkLeatherBody**（85） | 624 / 22s | 102,109 | ElkLeather ×5 + AdamantiteBar ×4（Smithing 45） |
| 90–99 | **Basic / Reinforced / Fortified ToragTrap**（90 / 94 / 97） | 267 / 298 / 373 / 2s | 480.6k / 536.4k / 671.4k | BloodhawkSpike（Hunting BloodHawk 78）、MagicLog / RedwoodLog、AmbervineLeaf / Duskleaf、RuniteBar / DawnsteelBar / DragoniteBar、String / Rope / FortifiedString |
| 90–99 | **ToragLeather**（90） | 160 / 2s | 288,000 | Cowhide + ToragHide ×3（Hunting BelraTorag 90） |
| 92–99 | **SandWurmLeather**（92） | 295 / 2s | 531,000 | Cowhide + SandWurmHide ×3（WurmHunt 副本奖励） |
| 92–99 | **StormLynxLeather**（92） | 199 / 2s | 358,200 | Cowhide + StormLynxHide ×3（StormLynx 怪物掉落） |

### 6.3 推荐推进顺序

1. **65 → 73**
   - 先用库存 ElkHide/Cowhide 做 **ElkLeather**，再转 HardElkLeather 装备。
   - 库存 Mahogany / RuniteBar / Flax 足够时，用 **BasicLargeBirdNet** 补经验；
     String 由 Flax 现场制作，注意 Flax 只有 255 个，会先耗尽。
2. **73 → 75**
   - 用库存 MagicLog + DawnsteelBar 做 **ReinforcedLargeBirdNet**（当前库存可支撑数百次）。
   - 同阶段可继续 BasicLargeBirdNet / HardElkLeather 装备。
3. **75 → 86**
   - **SilverBlackOpal 首饰是库存过渡，不是速率升级**：制作 XP/h 为 80–86k，低于 ReinforcedLargeBirdNet 的 106.2k；只有 MagicLog/DawnsteelBar 不够或想换用 BlackOpal 库存时才转。当前库存 SilverBar 877、GoldBar 329、BlackOpal 1071，可支撑一批银/金 BlackOpal 首饰。
     - **SilverBlackOpalAmulet**：288 XP/12s（86.4k/h），2 SilverBar + 1 BlackOpal；
     - **SilverBlackOpalRing**：267 XP/12s（80.1k/h），1 SilverBar + 1 BlackOpal；
     - **GoldBlackOpalAmulet / Ring**（86）：358 / 333 XP，2 / 1 GoldBar + 1 BlackOpal。
   - 若追求更高 XP/h，且 Runecrafting 有 AstralRune、Woodcutting 85 有 HardOakLog，可做 **BlackSpiritBox**（180.9k/h）。
4. **86 → 99**
   - **推荐稳定路线**：StuddedElkLeatherBody（102.1k/h，ElkLeather + AdamantiteBar）或 BlackSpiritBox（180.9k/h，需 BlackOpal / HardOakLog / AstralRune）。
   - **最快制作路线**：Hunting 78 开通 BloodHawk 后，ToragTrap 线（90/94/97）制作 XP/h 480k–671k；需要 BloodhawkSpike 稳定来源。
   - **肉/皮路线**：CaribouLeather（Ranching 80）271.8k/h；ToragLeather（Hunting 90）288k/h；SandWurmLeather（WurmHunt）531k/h。
   - 若这些材料都不稳定，用 Gold/Silver 首饰或 StuddedElkLeather 过渡到 99。

### 6.4 关键材料来源

| 材料 | 主要来源 |
|---|---|
| Cowhide | 战斗掉落 / Ranching（牛皮） |
| ElkHide | Hunting WildElk（47），每次 4 个 |
| CaribouHide | Ranching Caribou（80） |
| ToragHide | Hunting BelraTorag（90），每次 8 个 |
| BloodhawkSpike | Hunting BloodHawk（78），每次约 27×0.75 个 |
| MagicLog | Woodcutting 75 |
| HardOakLog | Woodcutting 85 |
| RedwoodLog | Woodcutting 92 |
| Duskleaf | Woodcutting 80（Duskleaf Bush） |
| SilverBar / GoldBar | Smithing 18 / 38；SilverOre / GoldOre |
| RuniteBar / DawnsteelBar / DragoniteBar | Smithing 55 / 70 / 85 |
| BlackOpal | Mining 宝石矿 / Thieving |
| AstralRune | Runecrafting |
| SandWurmHide | WurmHunt 副本奖励（每次 12–20） |
| StormLynxHide | StormLynx 怪物掉落 |

---

## 七、脚本用法

```bash
python -I crafting_plan.py --bin save_decoded.bin --target 99
python -I crafting_plan.py --bin save_decoded.bin --target 99 --with-astral
python -I crafting_plan.py --bin save_decoded.bin --bank
python -I crafting_plan.py --bank                     # 打印完整银行
python -I crafting_plan.py --items Leather,RuniteBar  # 查指定物品
```

规划逻辑：

1. 只考虑 `Level ≤ 当前等级`、且未被 `Astral` 前缀排除的配方；
2. 对每个配方算 `XP/秒`，并检查库存（缺中间件时按 `PRODUCE` 表现场生产，计入其 XP 与耗时）；
3. 贪心取 `XP/秒` 最高的批次，做完再取下一个，直到达到目标经验或材料耗尽；
4. 输出每步的次数、耗时、累计 XP 与对应等级。

> 脚本的「库存路线」只使用当前库存（及可现场生产的中间件）；库存耗尽后请参考上面的可持续阶段表。
> 当前页面会同时展示「当前库存可执行路线」和「可持续阶段 65 → 99」。

---

## 八、注意

- 未计入：装备/工具带/药水/占星/Mastery Guild 的 **经验加成** 与 **间隔缩减**；实际会更快。
- `Products` 里带 `Chance < 1` 的配方按期望产出估算，实际会有波动。
- 库存是快照，每次规划前先 `decode_save.py` / `decode_save_win.ps1` 刷新；Melvor2Helper 可直接点「更新存档信息」。
- `Astral*` 配方需要 Astrology 节点；默认不计入，确认已解锁后再加 `--with-astral`。
- 高等级 ToragTrap 的 **制作 XP/h** 很高，但受 BloodhawkSpike / 血鹰狩猎时间限制，实际总 XP/h 要加狩猎时间。
