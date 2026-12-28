# Melvor2Helper · Melvor Idle 2 离线数据 & 规划（钓鱼 / Beastcrafting / 战斗 / Crafting）

## 一、游戏与文件位置

- 游戏：**Melvor Idle 2**（Steam 版，Godot 4.7 + C#/.NET）
- macOS 安装目录：
  `~/Library/Application Support/Steam/steamapps/common/Melvor Idle 2/`
- Windows 安装目录：
  `D:\Steam\steamapps\common\Melvor Idle 2\`（默认在 Steam 库根目录下）

| 内容 | macOS | Windows |
|---|---|---|
| 静态游戏数据 | `Melvor2.app/Contents/Resources/Melvor2.pck` 内的 `Data/Packages/MelvorBase.json` | `Melvor2.exe` 尾部（偏移约 576,512,400，未压缩明文 JSON） |
| 游戏逻辑（C#） | `.../data_GamesByMalcs.Melvor2_macos_arm64/GamesByMalcs.Melvor2.dll` | `...\data_GamesByMalcs.Melvor2_windows_x86_64\GamesByMalcs.Melvor2.dll` |
| 存档 | `~/Library/Application Support/Games By Malcs/Melvor Idle 2/steam/<SteamID>/saves/save_*.sav` | `%APPDATA%\Games By Malcs\Melvor Idle 2\steam\<SteamID>\saves\save_*.sav` |
| 存档备份 | 同目录 `save_backups/*.bak` | 同目录 `save_backups/*.bak` |

> Windows 的 `Melvor2.exe` 里可以直接扫到明文 JSON（`{"Namespace": "MelvorBase", ...}`），
> 不必先解 pck；`extract_melvor_data.py` 的 pck 逻辑在 Windows 上同样可用。

`MelvorBase.json` 是未加密的纯 JSON（约 15 MB），`Objects` 下按类型存放全部数据：
`Item`(1811)、`FishingRecipe`(24)、`FishingLocation`(8)、`WoodcuttingRecipe`(22)、
`MiningRecipe`(28)、`Enemy`(192)、`CombatArea`(64)、`Attack`(198)、`CookingRecipe`(77)、
`ArtisanRecipe`(723)、`Quest`(37) 等 137 类。

## 二、本目录文件

| 文件 | 用途 |
|---|---|
| `MelvorBase.json` | 从 pck / exe 中提取的完整静态数据 |
| `extract_melvor_data.py` | 重新提取静态数据：自动探测 pck（macOS）或直接扫描 `Melvor2.exe`（Windows），支持 `--list` / `--src` |
| `MelvorLocale_zh.json` | 战斗目标/区域/地下城的中文名映射（来自游戏 `Locale/zh_CN.po`，按英文 `DisplayName` 生成） |
| `fishing_plan.py` / `fishing_spots.csv` | 钓鱼点经验/耗时与最优升级路线 |
| `mastery_data.py` | Runecrafting Mastery Guild 任务与 `RunecraftingItemGained` 统计解析、最快任务组合 |
| `mastery_plan.py` / `mastery_all.py` | **专精规划**：读取 MasteryGuild 存档任务进度，计算全部 25 个技能（含战斗）的阶级节点、推进路线、阻塞任务与模型说明；战斗组额外计算“联合训练”姿态协同、可同时推进的任务组合与跨技能顺序路线 |
| `rare_items_data.py` | 稀有物品来源：树种、花种、Map to Ashen Lands / Dense Cave、按非战斗技能分组的装备加成与来源、按战斗等级排序的未获取稀有物品战斗掉落（含仅能通过战斗获取的战斗装备），以及全部 FlatLight 光照物品及来源 |
| `astrology_data.py` | 星座图鉴数据：所有星座的 Minor / Major 节点、效果文本、解锁条件与当前解锁状态 |
| `melvor2helper.py` / `melvor2helper.html` | **Melvor2Helper 交互页面**：技能/背包 + 主线任务 + 星座图鉴 + 稀有物品来源 + 升级规划（Crafting / Agility 快速升级 + Mark 刷取 / Runecrafting / Herblore / Fletching / Hunting / Beastcrafting / Smithing） + 专精规划（全部 25 个技能） + Shop 升级 |
| `melvor2helper_server.py` | **Melvor2Helper 本地服务器**：提供页面 + `更新存档信息` API（读取最新 .sav） |
| `Changelog.md` | Melvor2Helper 版本更新记录（Semantic Versioning） |
| `beastcrafting_plan.py` / `beastcrafting_plan.md` | **Beastcrafting 升级规划**：按 Beastcrafting 配方计算材料获取 + 制作的综合最优路线与库存加速，覆盖当前 53→99；供给页面「升级规划 → Beastcrafting」 |
| `crafting_plan.py` / `crafting_plan.md` | **Crafting 升级路线**：按库存、`Steps × BaseInterval` 与 XP/秒 自动排；规划覆盖 65→99 |
| `fletching_plan.py` | **Fletching（弓匠）升级规划**：按 Fletching 配方列表计算材料获取 + 制作的综合最优路线，并评估库存加速；供给页面「升级规划 → Fletching」 |
| `hunting_plan.py` | **Hunting 升级规划**：同时计算常规陷阱与 trapless hunting（含 Hunting / Strength / Agility 技巧要求），输出当前→99 最快路线与全部动物对比；供给页面「升级规划 → Hunting」 |
| `herblore_plan.py` / `herblore_plan.md` | **Herblore 升级路线**：四段间隔之和、按库存/瓶子/骨粉自动排；检查等级、累计获得统计与已购研究，供给页面「升级规划 → Herblore」 |
| `mining_plan.py` / `mining_plan.md` | **Mining 升级路线**：破岩概率、期望动作数、按当前装备/宠物/占星自动排 |
| `cooking_plan.py` / `cooking_plan.md` | **Cooking 升级路线**：成功率、商店基底转换、按当前库存/装备自动排 |
| `agility_plan.py` / `agility_plan.md` | **Agility 升级路线**：course/path 成功率、失败从头再来的期望耗时、技术等级成长与 64→99 路线自动排；并提供 Agility Mark 每圈/每小时期望计算，供页面「升级规划 → Agility」使用 |
| `runecrafting_plan.py` / `runecrafting_plan.md` | **Runecrafting 升级路线**：`Steps × BaseInterval` 的 XP/秒、按库存贪心排路线、材料瓶颈与自给自足方案 |
| `astrology_plan.py` / `astrology_plan.md` | **Astrology 星座点满时间**：knowledge 阈值、每节点 +2% 加速、各星座剩余耗时与顺序规划 |
| `smithing_plan.py` / `smithing_plan.md` | **Smithing 升级规划**：按 Smithing 配方计算材料获取 + 制作的综合最优路线与库存加速；供给页面「升级规划 → Smithing」 |
| `combat_calc.py` | 战斗评估器：按当前等级/装备/占星，计算每只怪的安全性与 XP/h；自动排除任务区域/非固定区域怪 |
| `mq16_17_plan.md` | **MQ16/MQ17 全流程计划**：Farming 63、Smithing/Crafting 65、材料预留、GreenDragonhide 获取修正、MQ17 战斗安全挂机（逐击判据、Rune/Dragon 档位、装备与训练路径），以及战斗掉落推荐（固定区域特殊装备） |
| `decode_save.py` | 解码游戏导出的存档（base64 → .NET Brotli → 角色/总等级/GP/技能等级/银行库存） |
| `decode_save_win.ps1` | **Windows 版解码器**：直接读 `.sav`（或导出的 base64），用 PowerShell 的 BrotliStream 解压，**不需要 dotnet** |
| `save_decode/` | .NET Brotli 解压小工具（`decode_save.py` 内部调用） |
| `save.rtf` | 游戏内导出的存档字符串（base64，RTF 格式，2026-11-30 快照） |
| `save_decoded.bin` | 最近一次解压出的二进制存档（工作文件，git 忽略） |

```bash
python3 -I extract_melvor_data.py          # 重新提取 MelvorBase.json
python3 -I fishing_plan.py                 # 钓鱼表格 + 最优路线
python3 -I melvor2helper.py               # 生成 Melvor2Helper 交互页面
python3 -I mastery_plan.py --bin save_decoded.bin # 专精规划：三采集技能节点路线（命令行查看）
python3 -I melvor2helper_server.py --open # 启动本地服务器并打开 Melvor2Helper
python3 -I beastcrafting_plan.py --bin save_decoded.bin --target 60  # Beastcrafting：当前存档 → 60
python3 -I combat_calc.py                  # 战斗：每只怪的安全性/XP/h 排名
python3 -I crafting_plan.py --target 99    # Crafting：按当前库存排 99 级
python3 -I fletching_plan.py --bin save_decoded.bin # Fletching（弓匠）：综合最优路线 + 库存加速
python3 -I mining_plan.py --bin save_decoded.bin  # Mining：按当前装备排 74→99
python3 -I cooking_plan.py --bin save_decoded.bin # Cooking：按当前库存/装备排路线
python3 -I agility_plan.py --bin save_decoded.bin # Agility：当前最优 path + 64→99 路线
python3 -I runecrafting_plan.py --bin save_decoded.bin # Runecrafting：配方 XP/h + 库存路线
python3 -I astrology_plan.py --bin save_decoded.bin    # Astrology：各星座点满耗时
python3 -I smithing_plan.py --bin save_decoded.bin # Smithing：按当前库存/矿石排路线
```

```powershell
# Windows：解压最新存档并规划
.\decode_save_win.ps1
python -I crafting_plan.py --target 99
```

## 三、经验曲线与通用机制

- 技能等级上限 **99**。
- 经验曲线来自 `StandardExperienceTable`：
  `scaling = 0.25`、`exponentScaling = 300`、`base = 2^(1/7)`，
  累计经验 = `floor(0.25 * Σ_{i=1..L-1} floor(i + 300·2^(i/7)))`。
  例：10 级 1,154；50 级 101,331；99 级 13,034,427。
- 存档导出：游戏内 Save Export → base64 字符串。解码后是 **.NET Brotli** 流
  （Python 的 `brotli` 库解不了，需要 .NET `BrotliStream`），解压后是 2.9 MB 自定义二进制。

## 四、钓鱼

### 4.1 机制（反编译 DLL 确认）

`FishingRecipe` 的关键字段：`BaseExperience`、`BaseMinInterval` / `BaseMaxInterval`、`FishChance`、`Requirements`。

由 `FishingActionComponent::ActionTimerFiredHandler` 的 IL 可确认：

1. 计时器每次触发都会调用 `Experience.AddStatsXp(stats.Experience)`，**与是否钓到鱼/垃圾无关**；
   因此经验只取决于动作次数，`FishChance` 只影响产出物。
2. 动作间隔 = `RNG.NextDouble(BaseMinInterval, BaseMaxInterval)`，即 `[min, max)` 均匀分布，
   平均耗时 = `(min + max) / 2`。
3. 期望经验速率 = `BaseExperience / 平均秒数 * 3600`。

### 4.2 钓鱼点经验速率

| 钓鱼点 | 地点 | 需 Lv | XP/次 | 均耗时 | XP/小时 |
|---|---|---:|---:|---:|---:|
| Deep Blue | Open Ocean | 98 | 409 | 26.0s | 56,631 |
| Sunlit Stretch | Open Ocean | 96 | 358 | 24.0s | 53,700 |
| Bountiful Corals | Coral Reef | 95 | 315 | 22.0s | 51,545 |
| Luminous Abyss | Glowing Depths | 93 | 285 | 20.0s | 51,300 |
| Shark Cove | Coral Reef | 88 | 282 | 21.0s | 48,343 |
| Tuna Run | Open Ocean | 82 | 209 | 17.0s | 44,259 |
| Glowing Rift | Glowing Depths | 78 | 207 | 18.0s | 41,400 |
| Vibrant Shallows | Coral Reef | 73 | 152 | 15.0s | 36,480 |
| Gusty Cliffside | Windy Coastline | 67 | 134 | 14.0s | 34,457 |
| Midnight Cove | Windy Coastline | 75 | 129 | 13.5s | 34,400 |
| Windy Bay | Windy Coastline | 62 | 77 | 10.0s | 27,720 |
| Sea Edge | Lemvor Pier | 55 | 96 | 14.0s | 24,686 |
| Rocky Shores | Shallow Shores | 44 | 68 | 14.0s | 17,486 |
| Shimmering Depths | Glowing Depths | 49 | 34 | 7.0s | 17,486 |
| Rapid Runs | Shrapnel River | 39 | 54 | 13.0s | 14,954 |
| Pier Walk | Lemvor Pier | 32 | 42 | 12.0s | 12,600 |
| Lifebinder Pool | Lifebinder Pool | 69 | 129 | 40.0s | 11,610 |
| Pebble Bank | Shrapnel River | 23 | 35 | 12.0s | 10,500 |
| Windswept Shores | Windy Coastline | 27 | 16 | 6.0s | 9,600 |
| Moonlit Stream | Shrapnel River | 35 | 22 | 9.0s | 8,800 |
| Dock Waters | Lemvor Pier | 18 | 25 | 11.0s | 8,182 |
| Quiet Bend | Shrapnel River | 12 | 17 | 9.0s | 6,800 |
| Calm Shallows | Shallow Shores | 6 | 13 | 8.0s | 5,850 |
| Shallow Pools | Shallow Shores | 1 | 8 | 6.0s | 4,800 |

### 4.3 最快升级路线（1 → 99）

| 等级段 | 推荐钓鱼点 | XP/小时 | 本段耗时 |
|---|---|---:|---:|
| 1–5 | Shallow Pools | 4,800 | 6.4 分 |
| 6–11 | Calm Shallows | 5,850 | 11.0 分 |
| 12–17 | Quiet Bend | 6,800 | 17.1 分 |
| 18–22 | Dock Waters | 8,182 | 20.3 分 |
| 23–31 | Pebble Bank | 10,500 | 58.1 分 |
| 32–38 | Pier Walk | 12,600 | 1.4 小时 |
| 39–43 | Rapid Runs | 14,954 | 1.5 小时 |
| 44–54 | Rocky Shores | 17,486 | 6.3 小时 |
| 55–61 | Sea Edge | 24,686 | 6.8 小时 |
| 62–66 | Windy Bay | 27,720 | 7.7 小时 |
| 67–72 | Gusty Cliffside | 34,457 | 12.9 小时 |
| 73–77 | Vibrant Shallows | 36,480 | 17.4 小时 |
| 78–81 | Glowing Rift | 41,400 | 19.1 小时 |
| 82–87 | Tuna Run | 44,259 | 1.85 天 |
| 88–92 | Shark Cove | 48,343 | 2.42 天 |
| 93–94 | Luminous Abyss | 51,300 | 1.28 天 |
| 95 | Bountiful Corals | 51,545 | 17.7 小时 |
| 96–97 | Sunlit Stretch | 53,700 | 1.65 天 |
| 98 | Deep Blue | 56,631 | 21.7 小时 |

**1 → 99 总耗时约 287 小时（约 12 天），不含任何装备/天赋加成。**

## 五、战斗系统

### 5.1 伤害 / 命中 / 减伤公式（反编译 DLL 确认）

- 近战/远程最大伤害：`floor(22 + L + (L + 17) × StrengthBonus / 64)`，L = Strength 或 Ranged 等级
- 魔法最大伤害：`floor(SpellMaxHit × (1 + MagicDamageBonus) × (1 + (MagicLevel + 1) / 200))`
- 命中评级：`floor((等级 + 9) × (攻击加成 + 64))`
- 闪避评级：`floor((等级 + 9) × (防御加成 + 64))`
- 命中率：`A/(2E)`（A<E）或 `1 - E/(2A)`（A≥E），夹在 0~1
- 抵抗（减伤）：`clamp(clamp(保护评级 / (攻击方 Power + 保护评级) + flat, 0, 0.7) × (1 + percent), 0, 1) × (1 + 三角修正)`
- 最终伤害 = `原始伤害 × (1 + 增伤) × (1 - 抵抗) - Armour`，最低 1
- 三角克制：优势 **+10% 最大伤害 / +15% 目标抵抗**；劣势 **-10% / -15%**
  - 近战 > 远程 > 魔法 > 近战
- 怪物爆发：一次攻击可能有多段（`Hits.Count × Damage.Percent`），
  安全线要按 **单次攻击的总爆发** 判断；部分怪有 `MinHitBasedOnMaxHit` 被动（如 Ice Yeti 最低 30% 最大伤害）。

### 5.2 自动进食与安全线

- 最大生命 = **HP 等级 × 10** + 装备/天赋修正
- 自动进食阈值：基础 **25%**；商店 Auto Eat 2/3 各 **+5%**（50 万 / 1000 万金币）；
  占星 Vale Major 4 **+5%** → 最高 **40%**
- 触发条件：当前 HP **≤ 阈值**（`round(阈值% × 最大生命)`）
- 触发后一次吃掉多份食物，补到 100% 生命上限
- **安全线**：怪物单次攻击的 **减伤后爆发 < 阈值**（建议再留 15% 余量）
- 危险区间：如果一次爆发能把 HP 从阈值上方直接打到 0，就会在自动进食前死亡

### 5.3 战斗经验分配

每次造成 1 点伤害，按当前 stance 分配（所有 stance 的主技能总和都是 0.4）：

| 类型 | Stance | 每点伤害的 XP |
|---|---|---|
| 近战 | Stab | HP 0.133 + **Attack 0.4** |
| 近战 | Slash | HP 0.133 + Attack 0.12 + **Strength 0.28** |
| 近战 | Crush | HP 0.133 + **Strength 0.4** |
| 近战 | Block | HP 0.133 + **Defence 0.4** |
| 远程 | Accurate | HP 0.133 + **Ranged 0.4** |
| 远程 | Powerful | HP 0.133 + Ranged 0.28 + Strength 0.12 |
| 远程 | Long-Range | HP 0.133 + Ranged 0.28 + Defence 0.12 |
| 魔法 | Empowered | HP 0.133 + **Magic 0.4** |
| 魔法 | Focused | HP 0.133 + Magic 0.28 + Defence 0.12 |

- 五个战斗技能全 99 的总伤害固定 **≈162.9M**（stance 只影响分配）
- 单个技能 99 = 32.6M 伤害
- HP 会自动跟上：练完 1 个技能 HP≈87，2 个≈94，3 个≈98，4 个≈99
- **武器类型决定可用 stance**：Scimitar 只能 Slash；Sword 可 Stab/Slash/Block；2H Sword 可 Slash/Block/Crush；Bow 可 Accurate/Long-Range；Wand 可 Empowered/Focused

### 5.4 当前存档状态（2026-11-30 导出）

- 角色 Shane，总等级 1482，GP **1,726**，Slayer 币 141,988，当前动作：挖煤
- 战斗：**Atk 58 / Str 62 / Def 56 / HP 62 / Rng 59 / Mag 46**，Prayer 36，Slayer 53
- 生产：Smithing 62、Crafting 55、Fletching 53、Runecrafting 60、Mining 70、Thieving 65、
  Fishing 88、Cooking 63、Agility 63、Astrology 77
- 自动进食：**30%**（基础 25% + Auto Eat 2；Auto Eat 3 未买）；最大 HP 620 → **阈值 186**
- 装备：
  - 近战：Adamant U 套 + ToxicRazorsScimitar + MantisDefender + AmuletOfMelee + SilverTopazRing
  - 远程：Siltspinner 头 + ToxicStrikesBow + VenomQueenBody + Adamant 箭
  - 魔法：AirWizard U 套 + ToxicPowderWand + AirWave 法术

### 5.5 当前战斗画像（含占星）

| 类型 | Stance | 最大伤害 | 命中评级 | 保护评级 | 武器 Power | 间隔 |
|---|---|---:|---:|---:|---:|---:|
| 近战 | Slash | 138 | 12,730 | 853 | 1,204 | 2.6s |
| 远程 | Accurate | 127 | 12,988 | 701 | 1,288 | 3.0s |
| 魔法 | Offensive | 100 | 8,415 | 643 | 1,288 | 2.7s |

**当前最值得打的安全怪**（85% 安全余量，含占星）：

| 类型 | 怪物 | 区域 | XP/h |
|---|---|---|---:|
| 近战 | Drake | Dragon's Pass | ~24,800 |
| 近战 | Harpy | Towering Divide | ~23,000 |
| 近战 | Murkwood Spinner | Murkwoods | ~20,500 |
| 远程 | Murkwood Weaver | Murkwoods | ~21,700 |
| 远程 | Silkback Scarab | Silted Oasis | ~16,900 |
| 魔法 | Wyvern | Dragon's Pass | ~19,100 |
| 魔法 | Oak Treant | Misty Thicket | ~18,200 |

> XP/h 为 **技能 + HP 总经验**；已排除任务怪（Tainted Treant、Soulsmith Whelp 等）：任务结束后对应区域/怪物无法再选择，不能作为常驻刷点（`combat_calc.py` 已同步过滤）。Drake/Wyvern 需 Dragon's Pass 解锁（Slayer 40 + Copper Slayer Permit）；Murkwoods 需 Copper Slayer Permit。战斗掉落/特殊装备推荐见 `mq16_17_plan.md` 文末附录第 8 节。

### 5.6 Astrology / Agility

**Astrology（永久，已生效）**：当前 66 个活跃节点给

| 加成 | 数值 |
|---|---:|
| Slash / Stab 攻击 | +12 |
| Melee Strength | +6 |
| Accurate 攻击（远程命中） | +15 |
| Offensive 攻击（魔法命中） | +10 |

**Agility**：Melvor 2 的 Agility 本身**不给静态战斗属性**。它的战斗价值在奖励箱开出的
**Accuracy / Evasion Charm**（+10% 命中/闪避），但属于**消耗品**，每被攻击消耗；
当前银行里没有这些 charm。纯离线挂机不建议依赖。

**升级路线**见 `agility_plan.md`（2026-12-09 存档：64 级 → 99 约 283 小时）；
机制要点：经验只在走完整条 path 时给一次，失败从头再来，所以**成功率比单圈 XP 更重要**。
当前最优是 **Evade 3 Advanced**（26.0k XP/h），70 级换 Climb 6、75 级换 Balance 2（37.0k）后一路走高。

### 5.7 Toxic 套 vs Rune 套

**ToxicRazorsScimitar**：
- 74 Slash / 29 力量 / 2600ms / Power 1204
- 20% 概率触发 ToxicRazors：2 段 ×0.7 = **1.4 倍**，每段 30% 上毒
- Poison：每 2 秒 4% 最大伤害，10 跳，最多 4 层；期望约 **+16% DPS**，特殊约 +8%

**RuneScimitar**：
- 98 Slash / 36 力量 / 2600ms / **Power 1708**（+42%）
- 无特殊，但命中/力量/Power 全面更高

**结论**：
- 短战斗 / 高防怪 / 稳定 → **Rune 更好**
- 长战斗 / Boss（毒能跳满）→ Toxic 略优
- 安全挂机刷经验 → 推荐 **Rune Scimitar**

### 5.8 装备门槛与升级路线

**关键门槛（修正版）**

| 装备 | 装备需求 | 制作需求 |
|---|---|---:|
| Rune 武器（剑/弯刀/矛） | **Attack 60** | Smithing 58–64 |
| Rune 头/靴/手/盾/Defender | **Defence 60** | Smithing 55–62 |
| Rune 身体 | Defence 60 | **Smithing 70** |
| Rune 腿 | Defence 60 | **Smithing 67** |
| Rune 矛 / Rune 2H 剑 | Attack 60 | **Smithing 64** |

**阶段 0：先用 Adamant 武器把 Attack/Defence 拉到 60（约 8 小时）**

当前武器 ToxicRazorsScimitar 是 Scimitar（只能 Slash），**不能练纯 Attack/Defence**，必须换武器：

| 目标 | 武器（Smithing 等级） | Stance | 打谁 | 技能 XP/h | 时间 |
|---|---|---|---|---:|---:|
| Attack 58→60 | **AdamantDagger**（45） | Stab | Drake | ~21,100 | ~2.3h |
| Defence 56→60 | **AdamantSword**（46） | Block | Drake | ~15,600 | ~5.8h |

- 两把都在 Smithing 62 范围内；单手武器可保留 MantisDefender
- 祈祷 PowerfulStrength（+5% 最大伤害 / +15 攻击）
- Drake 减伤后爆发 150 < 158（85% 余量），当前 Adamant 套安全

**阶段 1：60/60 后换 Rune**

可立刻换：
- RuneSword（Smithing 58）、RuneHelmet（60）、RuneGloves（58）、RuneBoots（62）、
  RuneShield（62）、RuneDefender（55）

暂时不能换：
- RunePlatebody（Smithing 70）、RunePlatelegs（67）→ 继续 Adamant U 身体/腿
- RuneSpear / Rune2HSword → 需要 Smithing 64

换完后保护 **853 → 1,001**（Adamant 身体/腿 + Rune 头/靴/盾）。

**训练武器选择（反直觉）**
- **Attack**：`AdamantSpear/Stab`（Stab 121）> `RuneSword/Stab`（49）；Smithing 64 后换 **RuneSpear**（Stab 151）
- **Defence**：`RuneSword/Block`（98）> `AdamantSword`（79）；Smithing 64 后换 **Rune2HSword**（Block 151）
- **Slash / 练 Strength**：才用 RuneScimitar（Slash 98）

**阶段 2：Smithing 里程碑**

| Smithing | 解锁 |
|---:|---|
| 64 | RuneSpear / Rune2HSword（最佳 Stab/Block 训练武器） |
| 67 | RunePlatelegs |
| 70 | RunePlatebody |
| 70+ | Dawnsteel 系（下一档） |
| 80+ | Dragon 系 |

**后续武器/护甲档位**
- 近战：RuneScimitar（60）→ DawnsteelScimitar（70）→ DragonScimitar（80）
- 副手：RuneDefender（55）→ DawnsteelDefender（70）→ DragonDefender（80）
- 远程：HardOakBow（60）→ RedwoodBow（70）→ MeteoriteBow（75）→ DragonJavelin（80）
- 魔法：AirFuryStaff（RC 62）→ HypnosisStaff / PhantomStaff（75）
- 护甲：Blue/Red Dragonhide（65/75）提供远程/魔法防御

### 5.9 战斗计算器

`combat_calc.py` 已内置：
- 当前六项等级、三套装备、Auto Eat 2（30%）、Astrology 活跃节点加成
- 敌人最大伤害 / 爆发（含特殊攻击倍率）/ 命中率 / 抵抗 / 安全线 / XP/h

```bash
python3 -I combat_calc.py
```

更新存档后需要修改脚本顶部的 `LV`、`LOADOUTS`、`AUTO_EAT_THRESHOLD`，
以及 `player_profiles()` 里的 Astrology 加成（当前是 Slash +12 / Str +6 / Accurate +15 / Offensive +10）。

## 六、种子获取（农作物 / 药草）

**主来源是偷窃**（数据来自 `ThievingRecipe` 的 Common/RareDropTable；按 100% 成功估算）。

| 摊位 | 需 Thieving | 间隔 | 种子/小时 | 主要产出 |
|---|---:|---:|---:|---|
| **MarketSeedStall** | 35 | 6s | ~590 | 土豆 154/h、洋葱 121/h、生菜 95/h、小麦/大蒜 74/h、草莓 32/h |
| **Herbalist** | 38 | 3s | ~208 | Penril 43/h、Sourweed 40/h、Mantalyme 36/h、Nomel 32/h、Oxilyme 29/h、Sporlyle 28/h |
| **CapitalSeedStall** | 70 | 6s | ~606 | 玉米 84/h、西瓜 78/h、Snape 66/h、番茄/胡萝卜 54/h、南瓜/黑葡萄 42/h；Oxilyme/Nomel 30/h、Sporlyle/Larx 18/h、Barrentoe 12/h |

**针对具体种子：**

| 想要 | 最快来源 | 速率 |
|---|---|---:|
| 土豆/洋葱/生菜/小麦/大蒜/草莓 | MarketSeedStall | 32–154/h |
| 玉米/西瓜/Snape/番茄/胡萝卜/南瓜/黑葡萄/花椰菜/卷心菜 | CapitalSeedStall（70） | 36–84/h |
| Penril / Sourweed / Mantalyme / Nomel / Oxilyme | Herbalist | 29–43/h |
| Sporlyle | Herbalist（28/h）> Capital（18/h） | 28/h |
| Larx | CapitalSeedStall | 18/h |
| Barrentoe | CapitalSeedStall（12/h）或 Dreary Barrens 吸血鬼 | 12/h |
| NightreedSeed | Crescent Lake 的 Spitterfish（26%/击杀） | 战斗副产 |

**补充来源：**
- 鸟巢（Woodcutting）：基础约 **9 巢/小时**（0.25%/次命中），每巢 6–9 个**作物/药草种子**（土豆/洋葱/小麦/生菜等）；Melvor 2 的鸟巢**不含树种子**。
- 战斗副产：Scarecrow（Corrupted Farmlands）掉土豆/洋葱/Penril/Sourweed；Carrion Crow（Toxic Bog）掉 Oxilyme；Harpy（Towering Divide）掉 Sporlyle。
- Arena 种子包：HerbSeedPackI 300 代币、II 1350 代币。
- 商店：Barrentoe 1 万金币；果树种子 Banana/Apple 10 万、Cherry 20 万、Peach 30 万、Orange 50 万、Mango 100 万；**普通树（Oak/Willow/Teak/Maple/Mahogany/Yew）种子不在商店出售**，只能靠 Woodcutting 砍对应树掉落。
- **耕种本身不返还种子**（数据里没有 SeedReturn 机制）。

**最快路径：** 现在用 MarketSeedStall + Herbalist；用 Herbalist 把 Thieving 65→70（约 10 小时，顺带 ~2,000 药草种子），然后换 CapitalSeedStall。

## 七、Cooking 加成装备

**机制：**
- `Proficiency = max(0, Cooking 等级 + FlatProficiency)`
- `SuccessChance = clamp((69 + Proficiency) / (69 + RecipeDifficulty), 0, 1)`
  → 熟练度越高、配方难度越低，失败/烧焦越少
- 其他：`PreservationChance`（省食材）、`DoublingChance`（双倍产出）、`PercentInterval`（更快）、`PercentXPGained`（更多经验）

| 槽位 | 物品 | 加成 | 获取 |
|---|---|---|---|
| CookingHelmet | **ChefsHat** | +10 Proficiency，+1% Preservation | 偷窃 **Chef**（Lv30，稀有掉落 ~3.6/h） |
| CookingGloves | **RabbitOvenMitts** | +30 Proficiency（基础/中级/高级） | **Beastcrafting 11**：1 RabbitFur |
| CookingTool | **DragonruneSkillet** | +30 Proficiency，-3% Interval | **Smithing 94**：2 DragonruneBar |
| CookingUtility | **NomadCookingPot** | +18 Proficiency，+1% Preservation | **SandNomad** 0.137%/击杀（Desert Plains） |
| CookingUtility | **DesertSpiceJar** | +20 Proficiency，中级配方难度 -10 | **SandNomadMage** 4.4%/击杀（Desert Plains） |
| CookingUtility | **AstralSilverEmeraldRing** | +2% Cooking XP | **Crafting 65**：SilverBar + Emerald + Stardust |
| CookingUtility | **AstralGoldEmeraldRing** | -2% Cooking Interval | **Crafting 78**：GoldBar + Emerald + Stardust |
| CookingUtility | **AstralSilverEmeraldAmulet** | +10 Proficiency | **Crafting 65**：2 SilverBar + Emerald + Stardust |
| CookingUtility | **AstralGoldEmeraldAmulet** | +2% Doubling | **Crafting 78**：2 GoldBar + Emerald + Stardust |
| CookingPotion | **CookingPotionP1A** | +15 Proficiency | **Herblore 15**：EmptyVial + PenrilHerb + Beef |
| CookingPotion | **CookingPotionP2A** | +30 Proficiency | **Herblore 45**：EmptyVial + PenrilHerb + 2 Beef + AttunedEssence |
| CookingPotion | **CookingPotionP2B** | +15 基础 / +20 中级 | **Herblore 45**：EmptyVial + MantalymeHerb + 2 Chicken + AttunedEssence |
| CookingPotion | **SuperCookingPotionP1A** | +50 Proficiency | **Herblore 80**：SporlyleHerb + CarrotCake |
| CookingPotion | **SuperCookingPotionP2A** | +70 Proficiency | **Herblore 92**：SporlyleHerb + 2 CarrotCake + GlowSpore |
| CookingPotion | **SuperCookingPotionP2B** | +30 基础 / +20 中级 / +50 高级 | **Herblore 92**：BarrentoeHerb + 4 TunaSharkSushi + GlowSpore |

> Utility 槽有 2 个；数据里没有 Cooking 的 Torso/Legs/Boots/Cape 装备。

**非装备来源：**
- 宠物 **P**：+5 Proficiency，按 Cooking 经验随机获得。
- 占星 **Vale C1–C4**：各 +2% Cooking XP（共 8%）；**Vale D1–D4**：各 +10 Proficiency（共 40）。当前活跃节点里没有 Vale 系。
- Mastery Guild：Rank 2 +10% XP、Rank 3 +30 Proficiency、Rank 5 额外 Toolbelt 槽。

**当前可及的最优搭配：** ChefsHat + RabbitOvenMitts + DesertSpiceJar/NomadCookingPot（Utility1/2）+ CookingPotionP2A/P2B；AstralSilverEmeraldRing/Amulet 需要 Crafting 65。

## 八、SandNomad / Desert Plains

- **SandNomad**（HP 68，近战）和 **SandNomadMage**（HP 99，魔法）在 **Desert Plains（沙漠平原）**，属于 **Slayer Zone**（Advanced）。
- 解锁 Desert Plains：**Slayer 60** + **Silver Slayer Permit**（50 万 GP + 15 万 Slayer 币）。
- Silver Permit 前置：Murkwood Lair 通关 15 次、Hans 的 5 个 Slayer 任务、拥有 Copper Slayer Permit
  （Copper：2.5 万 GP + 1 万 Slayer 币；前置 Harvest Farm 10 次 + Satsgar 5 个任务）。
- 区域环境：**食物治疗 -25%**；Desert 被动在战斗开始施加 **Desert Heat**（-15% 保护、-25% 命中）。
- 结论：**为 Cooking 拿 NomadCookingPot/DesertSpiceJar 不值得**；优先 ChefsHat/RabbitOvenMitts/药水。

## 九、新会话如何继续

1. 读本 README + `MelvorBase.json`（静态数据）+ 对应脚本。
2. 需要**当前状态**时，从游戏内 **Save Export** 重新导出，存成 `save.rtf`，然后：
   ```bash
   python3 -I decode_save.py save.rtf
   ```
   - 会输出角色/总等级/GP/Slayer 币/当前动作/全部技能等级
   - 加 `--json out.json` 可导出结构化结果
   - 加 `--bank` 输出银行全部物品与数量；`--item Slime --item Bone` 查询指定物品（查不到显示 0）
     ```bash
     python3 -I decode_save.py save.rtf --bank
     python3 -I decode_save.py save.rtf --item Slime --item Bone
     ```
   - 银行每格格式：`[数量 int32][占位 bool][锁定 bool][物品 ID]`，**数量写在物品名之前**。
     旧版解析器读的是物品名之后的 6 字节（下一格的数量+标志），会让整张库存表偏移一格
     （例如 Slime 会读成下一格 Rainbow Slime 的 21，实际是 43,538）。`parse_bank()` 已修正，
     并用相邻条目校验、按银行标签页汇总。
   - 依赖 `dotnet`（`save_decode/` 里的 .NET Brotli 解压器；Python 的 brotli 解不了这个流）
3. **战斗计算器** `combat_calc.py` 里的 `LV`、`LOADOUTS`、Astrology 加成是写死的，
   换存档后要按 `decode_save.py` 的结果 + 当前装备手动更新。
4. 游戏更新后先运行 `python3 -I extract_melvor_data.py` 重新提取 `MelvorBase.json`。
5. 存档是**时间点快照**；装备/银行/占星状态需要以最新导出为准。

## 十、注意事项

- 以上战斗数值是**基础值**；装备、祈祷、药水、Mastery Guild 会改变结果。
- 战斗模型目前**未纳入**：Toxic 特殊攻击的毒伤细节、套装效果、Agility charm、食物消耗、刷怪间隔。
- 安全线按「最坏爆发 × 85% 阈值」估算；实际挂机请留足食物并定期检查。
- 银行库存一律以 `decode_save.py --bank` / `--item` 为准；旧的库存读数因“数量读在物品名之后”导致整体偏移一格，已修正。
- 游戏更新后重新运行 `extract_melvor_data.py` 即可获取新数据。

## 十一、训练路径计算方法论

这一节只写“怎么算”，具体结论按最新存档现算。

### 11.1 先算目标经验

1. 用 `decode_save.py` 读出当前技能等级和 XP。
2. 经验曲线：累计经验 = `floor(0.25 × Σ floor(i + 300 × 2^(i/7)))`，等级上限 99。
3. 目标经验 − 当前经验 = 需要补的 XP。

### 11.2 Artisan 技能（Smithing / Crafting）

数据在 `MelvorBase.json` 的 `Objects.ArtisanRecipe`。

- **每次完成配方给一次 XP**，数值就是 `BaseExperience`；不是每个 step 各给一次，所以不要乘 `Steps`。
- 每次耗时 = `Steps × BaseInterval / 1000` 秒（`BaseInterval` 是毫秒）。
- 基础 XP/小时：

```
XP/h = BaseExperience × 3600 / (Steps × BaseInterval / 1000)
```

- 只考虑 `Requirements` 里对应技能（`Smithing` 或 `Crafting`）的 `Level` ≤ 当前等级的配方；同时检查 `DisplayRequirements` 是否有任务步骤、工具带、Mastery Guild 等额外门槛。
- 这条公式已用 2026-11-29 的存档统计交叉验证（12,718 次制作 / 30.45M ms / Steps 加权平均 1.29），详见第十二节；配套脚本 `crafting_plan.py`。

### 11.3 Herblore

数据在 `Objects.HerbloreRecipe`。

- 一批（brew）= `Preparing → Heating → Stirring` 各一次，然后连续 **灌装 N 次（N ≤ MaxBottledCount = 10）**。
- **每次灌装消耗一组材料、给一次 `BaseExperience`**（游戏里显示的就是单次灌装的经验）。所以一批的 XP = N × BaseExperience。
- 一批耗时 = `Preparing + Heating + Stirring + N × Bottling`。
- 基础 XP/小时：

```
XP/h = N × BaseExperience × 3600 /
       ((Preparing + Heating + Stirring + N × Bottling) / 1000)      , N ≤ 10
```

> 2026-12-02 更正：此前这里写的是「MaxBottledCount 不改变每小时经验」，实际正好相反——
> 因为每次灌装都给经验，一批 10 灌 = 10 倍经验，而 Preparing/Heating/Stirring 只付一次。
> 存档交叉验证：7,564 次灌装 × BaseExperience = 128,624，实际 124,086（差 3.7%）。详见第十三节。
### 11.4 读取库存

```bash
python3 -I decode_save.py save.rtf --bank
python3 -I decode_save.py save.rtf --item Slime --item Bone
```

- 银行每格格式：`[数量 int32][是否占位 bool][是否锁定 bool][物品 ID]`，**数量写在物品名之前**。
- 解析时要按标签页汇总，并用“相邻条目能对上”的方式校验，避免把统计字典里的数字误当成库存。
- 库存是导出时的快照；每次规划前重新导出 `save.rtf`。

### 11.5 材料链与可做次数

1. 对每个候选配方，先按库存直接算：

```
可做次数 = min( floor(库存[材料] / 每份需求) )
```

2. 银行里没有的中间材料，按已知配方展开再算，例如：

   - `Rope`：2 Wool → 3 Rope
   - `String`：1 Flax → 3 String
   - `Leather`：1 Cowhide → 2 Leather
   - `Gold Bar`：1 Gold Ore → 1 Gold Bar
   - `Steel Bar`：1 Iron Ore + 1 Coal → 1 Steel Bar
   - `Ironsteel Spike`：1 Ironsteel Bar → 2 Spike
   - `Empty Lantern`：5 Molten Glass → 8 Empty Lantern
   - `Empty Vial`：2 Molten Glass → 20 Empty Vial
   - `Crushed Bone`：1 Big Bone → 10 Crushed Bone

3. 中间产物如果和主技能相同（例如 Crafting 做 Rope/String/Leather），其 XP 也要计入总 XP。
4. 银行没有的原料，用 `MelvorBase.json` 查来源：`FarmingRecipe`、`WoodcuttingRecipe`、`MiningRecipe`、`FishingRecipe`、`ThievingRecipe`、`Enemy.Drops`、`ShopPurchase`、`RanchingAnimal.Products`、`HuntingAnimal.Products`。
5. 库存为 0 的中间材料必须把采集时间算进去，而且要注意“产物倍率”：例如 `1 Flax → 3 String`，需要的是 `ceil(String 需求 / 3)` 个 Flax，不是 String 数量本身；Flax 的采集时间要按 Flax Bush 的实际砍伐速率另算。

### 11.6 选路与校验

1. 先按基础 XP/h 排序，挑当前等级能做的最高档配方。
2. 用库存算出它最多能做多少次；做完后换下一个配方。
3. 需要采集/打怪的材料，把采集时间也算进“有效 XP/h”：

```
有效 XP/h = 总 XP / (配方耗时 + 中间产物耗时 + 采集耗时)
```

4. 有时最高 XP/h 的配方会因为材料采集很慢，反而不如低一档但材料现成的配方；以有效 XP/h 为准。
5. 最后核对：总 XP ≥ 目标经验；材料消耗 ≤ 库存 + 可获取量；目标等级的技能门槛满足。

### 11.7 常见坑

- 不要把 `Steps` 当成产出数量，也不要把 `BaseExperience` 按 step 重复乘。
- Herblore 的 10 次 bottling 是自动循环，不是一次给 10 倍 XP。
- 银行库存有多个标签页，同一物品可能出现在不同页；按页汇总，不要只读第一页。
- 以上都是**基础值**；Mastery Guild、占星、工具带、药水会改变 XP/间隔。
- 存档解码依赖 `dotnet`（`save_decode/` 里的 .NET Brotli 解压器）。

---

## 十二、Crafting 专项（2026-12-01 补充）

这一节是把另一台机器（Windows）上做的 Crafting 分析并入本项目的结果，配套脚本 `crafting_plan.py`、说明 `crafting_plan.md`。

### 12.1 机制结论（与 11.2 一致，并做了存档交叉验证）

- 一次制作耗时 = `BaseInterval × Steps`（`RecipeHealth`），出货时给一次 `BaseExperience`，材料只扣一次。
- `XP/秒 = BaseExperience ÷ (Steps × BaseInterval / 1000)`。
- 验证：2026-11-29 存档里 Crafting 完成 12,718 次、总耗时 30,453,000 ms，
  按产物数量折算的动作数 × Steps 加权平均是 **1.29 步**，`1.29 × 2s = 2.58s`，与实测 2.39s 同量级；
  「每动作 2s」模型预测 26.2M ms、「每步 2s」模型预测 33.7M ms，实测 30.45M ms。
  **结论：多步配方必须按 Steps 计时间，不能按每件 2 秒算。**（此前有过一次误判，已在这份文档里更正。）

### 12.2 银行库存解析（跨平台一致）

- 每格：`[int32 数量][bool 占位][bool 锁定][物品 ID]`，**数量在物品名之前**。
- 必须用相邻条目首尾相接来校验 + 按标签页汇总，否则会把统计字典的数字当库存（会整体偏移一格）。
- `decode_save.py::parse_bank()` 与 `crafting_plan.py::parse_bank()` 在同一份存档上结果一致。

### 12.3 星光（Astral）配方是 Astrology 解锁，不是等级

- 所有 `Astral*` 配方在 `MelvorBase.json` 里只有 Level 要求，实际由 **Astrology 星座节点**解锁；
  没点出来时界面里不显示。
- `crafting_plan.py` 默认排除它们；解锁后加 `--with-astral` 重算。

### 12.4 当前示例（2026-12-01 存档）

Crafting **221,419 XP / 57 级** → 60 级还差 52,321：

| 动作 | 次数 | 单次 XP | 耗时 |
|---|---:|---:|---:|
| BasicLargeBirdNet（Lv53，1 步） | 291 | 55 | 9.7 分 |
| ElkLeather（Lv55，1 步） | 165 | 42 | 5.5 分 |
| String 备料（1 步） | 535 | 1 | 17.8 分 |
| BasicLargeBirdNet | 535 | 55 | 17.8 分 |

合计 **1,526 次动作 ≈ 0.85 小时**。详见 `crafting_plan.md`。

### 12.5 Windows 工作流

```powershell
.\decode_save_win.ps1            # %APPDATA%\...\saves\save_*.sav → save_decoded.bin
python -I crafting_plan.py --target 99
python -I crafting_plan.py --bank
python -I crafting_plan.py --items Leather,RuniteBar,ElkHide
python -I crafting_plan.py --csv crafting_recipes.csv
```

### 12.6 本次合并清单

- 新增 `crafting_plan.py`（通用 Crafting 规划：按库存 + XP/秒 贪心，支持 `--target/--bank/--items/--with-astral/--csv`）
- 新增 `crafting_plan.md`（机制、库存格式、星光锁定、示例路线）
- 新增 `herblore_plan.py` / `herblore_plan.md`（Herblore：四段间隔、瓶子/骨粉自动处理、按等级段出路线）
- 新增 `crafting_recipes.csv`（173 条 Crafting 配方：Steps / 秒数 / XP per hour / 材料 / 产物）
- 新增 `decode_save_win.ps1`（Windows 无需 dotnet 的 Brotli 解码器）
- 新增 `save_decoded.bin`（最新存档快照，供 `crafting_plan.py` 直接使用，已加入 .gitignore）
- `extract_melvor_data.py` 扩展为跨平台：自动探测 macOS 的 pck，或直接扫描 Windows 的 `Melvor2.exe`
- 更新本 README：Windows 路径、文件清单、Crafting 专项、机制交叉验证

---

## 十三、Herblore 专项（2026-12-02 补充）

配套脚本 `herblore_plan.py`，说明 `herblore_plan.md`。

### 13.1 机制（已更正）

- 一批 = `Preparing → Heating → Stirring` 各一次 + 连续 **灌装 N 次（N ≤ 10）**。
- **每次灌装给一次 `BaseExperience`**、消耗 1 套材料、产出 15 份成品；一批 XP = N × BaseExperience。
- 一批耗时 = `Prep + Heat + Stir + N × Bottling`。
- 存档验证：7,564 次灌装 × BaseExperience = 128,624（实际 124,086，差 3.7%）；
  按 `phases + 10×bottling` 估的总时长 11.9h（实际记录 10.8h）。

### 13.2 当前示例（2026-12-01 存档：Herblore 52）

52 → 60 共 149,654 XP，路线：

| 阶段 | 配方 | 灌装 | XP/小时 | 耗时 |
|---|---|---:|---:|---:|
| 52 | RangedPotionP2A / P2B | 197 | 23,040 | 0.28h |
| 52–55 | MeleePotionP2B | 1,250 | 20,880 | 1.73h |
| 55–60 | SlowPotionP2A | 3,151 | 40,800 | 2.62h |
| — | 补瓶子（沙→玻璃→瓶） | 254 批 | — | 0.56h |

**合计 ≈ 5.6 小时**（金币只花约 1,820）。物料：瓶子约 6,041（库存 971）、骨粉约 4,401（大骨 548 现磨）、
Mantalyme 3,151、Slime 6,302、BugDust 3,750、MithrilArrows 628、OakBow 40。

### 13.3 用法

```powershell
python -I herblore_plan.py --target 60
python -I herblore_plan.py --table
```

---

## 十四、Mining 专项（2026-12-07 补充）

配套脚本 `mining_plan.py`，说明 `mining_plan.md`。

### 14.1 机制（反编译 `MiningActionComponent` 确认）

- 所有矿点 `BaseInterval = 1500ms`。
- **XP 只在岩石破碎时结算**；未破不给经验。
- `p = clamp(BaseProductChance × (1 + Σ PercentIncreaseRockBreakChance), 0, 1)`。
- 进度条：每次未破 `progress += p`，`progress >= 0.9999` 必破；期望动作数 `E = Σ_{j=0..K-1}(1-p)^j`，`K = ceil((0.9999 - MinimumProspecting)/p)`。
- `XP/小时 = BaseExperience / E × 3600 / (Interval/1000)`。

### 14.2 当前示例（2026-12-07 存档：Mining 74）

74 → 99 纯经验最快：

| 等级段 | 矿点 | XP/小时 | 本段耗时 |
|---|---|---:|---:|
| 74–84 | Emerald | 47,469 | 45.3h |
| 85–96 | Dragonite Ore | 51,196 | 145.2h |
| 97–99 | Jadestone | 52,313 | 44.8h |

**合计约 235 小时（9.8 天）。**

当前装备/购买/宠物/占星合计：Ore ×2.34、Gem ×2.11、Essence ×1.70、Quests ×1.10。

- 当前挖的 Dawnsteel Ore 是 45,190 XP/h，比 Emerald 慢约 5%。
- 90 级 Diamond（49,176）仍低于 Dragonite（51,196），不用换。
- DenseCoal 理论最高（81,758 XP/h），但需要 Agility 80 + MapToDenseCave + 50 次 DenseCaveTrail；当前不可用。用 `--densecoal` 查看假设路线（约 153.6h）。

### 14.3 用法

```bash
python3 -I mining_plan.py --bin save_decoded.bin
python3 -I mining_plan.py --target 85
python3 -I mining_plan.py --densecoal
```

脚本会自动从存档读取 Mining 工具带、已购 Pickaxe Head/涂层、宠物、占星节点和银行库存；换装备后重跑即可。

---

## 十五、Cooking 专项（2026-12-08 补充）

配套脚本 `cooking_plan.py`，说明 `cooking_plan.md`。

### 15.1 机制（反编译 `CookingActionComponent` 确认）

- 每次动作固定 `BaseInterval`（当前全部 3s）。
- **XP 只在成功时结算**：`BaseExperience × SuccessChance`。
- `SuccessChance = clamp((69 + Proficiency) / (69 + Difficulty), 0, 1)`。
- `Proficiency = Cooking 等级 + Σ FlatProficiency`（全局/分类/配方匹配）。
- `XP/小时 = BaseExperience × SuccessChance × 3600 / (Interval/1000)`。
- `PreservationChance` 只影响材料消耗，不影响 XP。

### 15.2 当前示例（2026-12-08 存档：Cooking 71）

当前装备：ChefsHat；背包有 RabbitOvenMitts（建议装上）、CookingPotionP1A；
6 个 Cookstation 全买；宠物 P；无 Vale 占星。

当前库存最快（贪心，`--min-rate 15000`）：

- ApplePancake ×1,211：约 15.8 万 XP / 1.0h（商店 SweetDough，156k XP/h）
- CodSushi ×2,246：约 17.2 万 XP / 1.9h（SushiBase 537 + 商店 1,462）
- SeaBass ×1,991：约 13.4 万 XP / 1.7h
- LionfishSoup / Lionfish、GlowingJellyfish ×3,668、Cod、Lobster 等补尾
- **合计约 126 万 XP / 19.5h，71 → 80 级**

库存用完后（80→99）主要靠可再生路线：LionfishSoup、TunaSandwich、
TunaSharkSushi，以及 93/95 级的 GlowingSquid / GiantEel 库存爆发。
详见 `cooking_plan.md`。

### 15.3 用法

```bash
python3 -I cooking_plan.py --bin save_decoded.bin
python3 -I cooking_plan.py --target 99 --min-rate 15000
python3 -I cooking_plan.py --no-shop
python3 -I cooking_plan.py --all
```

脚本会自动读取 Cooking 工具带、Cookstation、宠物、占星和银行库存，
并推荐背包里可用的 CookingGloves / CookingPotion。

---

## 十六、Farming 花种子获取（2026-12-09 补充）

数据来源：`MelvorBase.json` 的 `FarmingRecipe`（`Flowers` 分类）、`Item` 可开启物、`WoodcuttingRecipe`、`ThievingRecipe`、`Enemy` 掉落表。

### 16.1 六种花与等级/被动

| 花 | Farming 等级 | 被动 |
|---|---:|---|
| Sunflower | 30 | +20 疾病防护 |
| Marigold | 45 | **+10% XP** |
| Nasturtium | 55 | +15% 产物数量 |
| Rosemary | 65 | +20 害虫防护 |
| WhiteLily | 75 | 堆肥保存 +20% |
| Chamomile | 85 | 自动化成本 -10% |

当前存档 Farming 63：可种 Sunflower / Marigold / Nasturtium；Rosemary 还差 2 级。

### 16.2 最快/最实用的种子来源

**结论：砍 YewTree 拿 EagleNest。** EagleNest 能出全部 6 种花种子。

| 来源 | 掉巢/开巢 | 花种子期望 |
|---|---|---:|
| **YewTree → EagleNest** | 基础 0.15%/hit；Intermediate Woodcutting 四件套 +0.20%/hit → **0.35%/hit**，约 **12.6 个/小时** | 每个 EagleNest 约 **2.53%** 出花种子 → 约 **0.32 个/小时**（6 种全有；高阶三种约 0.064/小时） |
| **MahoganyTree → BirdNest** | 基础 0.25%/hit + 四件套 0.20% = **0.45%/hit**，约 **16.2 个/小时** | 每个 BirdNest 约 **0.92%** 出低阶三种 → 约 **0.15 个/小时** |
| **BanditWoodcutter**（Thieving 50） | rare 1%：BirdNest 27%×平均3、EagleNest 6%×平均3；1200 次/小时 → 约 9.7 BirdNest + 2.2 EagleNest/小时 | 约 **0.14 个/小时**；练 Thieving 时顺带 |
| **MediumSurveyFindings**（Vulture 62 / BlackFangSpider 59 等） | 开 findings：花种子 3/68 ≈ **4.4%**；EagleNest 2/68 ≈ 2.9% | 练 Hunting 时顺带；效率不如 Yew |
| **LargeSurveyFindings**（Hunting 80+） | 高阶三种 3/108 ≈ **2.8%**；EagleNest 5/108 ≈ 4.6% | 能出 Rosemary / WhiteLily / Chamomile，但当前 Hunting 64 够不到 |
| **GiantBee / RoyalBee** | 直接掉 SunflowerSeed / MarigoldSeed | 掉率约 **0.04–0.05%/kill**，不建议专门刷 |

### 16.3 注意事项

- 商店 `SunflowerBundle` / `MarigoldFlowerBundle` / `RosemaryFlowerBundle` 是 **消耗 1 个对应种子 → 给 2000 朵花**（Ranching 30），**不是种子来源**。
- 种花本身不返还种子：`FarmingRecipe.Product` 数量为 0、`Regrows = 0`，每株消耗 1 个种子。
- EagleNest 是 Rosemary / WhiteLily / Chamomile 的稳定来源（另一个是 Hunting 80+ 的 LargeSurveyFindings）。
- 以上掉率为基础值；Woodcutting/Thieving 装备与药水会进一步提高。

### 16.4 当前示例（2026-12-09 存档）

- 银行：BirdNest ×27、EagleNest ×43（先开，期望约 1.3 个花种子）。
- 长期：YewTree（Woodcutting 60，当前 70）→ EagleNest；练 Thieving 时顺带 BanditWoodcutter。

---

## 十七、Smithing 专项（2026-12-10 补充）

配套脚本 `smithing_plan.py`，说明 `smithing_plan.md`。

### 17.1 机制（反编译 Artisan/CraftingAction 确认）

- 一次制作耗时 = `BaseInterval × Steps`；完成后给 `BaseExperience`，材料只扣一次。
- `SkipStepChance`：期望步数 × (1 - Skip)。
- `PreservationChance`：期望材料消耗 × (1 - Pres)。
- `DoublingChance`：期望产物 × (1 + Doubling)，只影响产出，不影响 XP。
- `PercentXPGained`：每件 XP × (1 + XP%)。
- 当前存档的 Smithing 装备/占星总计：**Skip +22%、Preservation +6%、Doubling +19%、XP +56%**。

### 17.2 当前示例（2026-12-10 存档：Smithing 65）

默认 `python3 -I smithing_plan.py`（`--min-rate 40000`）：

| 等级段 | 做法 | 次数 | XP | XP/h | 耗时 |
|---|---|---:|---:|---:|---:|
| 65 | **StonersPickaxe** | 4 | 16,124 | 561,654 | 1.7 分 |
| 65–67 | Rune2HThrowHammer | 190 | 97,313 | 87,381 | 1.1h |
| 67 | Rune2HSword | 11 | 5,346 | 86,425 | 3.7 分 |
| 67–68 | IronsteelPlatebody | 48 | 15,800 | 84,400 | 11.2 分 |
| 68 | IronsteelPlatelegs / RuneDagger / MithrilPlatebody / AdamantDagger | 70 | 12,629 | 45–73k | 14.5 分 |

**合计约 147k XP / 1.6h，65 → 68 级。**

主要消耗：Coal 3,451、RuniteOre 538、Stone 376、MithrilBar 314、IronsteelBar 229、AdamantiteBar 163、RuniteBar 74。

### 17.3 可持续路线（65 → 99）

| 等级段 | 最快 XP/h（煤够） | 条件 |
|---|---|---|
| 65–70 | Rune2HThrowHammer / Rune2HSword（85–100k） | RuniteOre + 6 Coal/bar |
| 70–75 | **DawnsteelBar**（118k） | 1 DawnsteelOre + 8 Coal |
| 75–85 | **MeteoriteRod**（~164k） | Mining 75 + MeteoriteSightingsLog；1 MeteoriteOre + 10 Coal |
| 85–92 | **DragoniteBar**（181k） | Mining 85；1 DragoniteOre + 12 Coal |
| 92–99 | **DragonruneBar**（392k） | Mining 85；3 DragoniteOre + 1 RuniteOre + 12 Coal |

煤少时改用 gear（DawnsteelDagger / MeteoriteMorningStar / DragonDagger /
DragonruneRepairKit），每煤 XP 更高但 XP/h 更低。详见 `smithing_plan.md`。

### 17.4 用法

```bash
python3 -I smithing_plan.py --bin save_decoded.bin
python3 -I smithing_plan.py --target 70
python3 -I smithing_plan.py --min-rate 0
python3 -I smithing_plan.py --no-smelt
python3 -I smithing_plan.py --all
```

脚本会自动读取 Smithing 工具带、Anvil/FirePit、宠物/占星节点和银行库存，
并判断 IridanMajor2 等特殊解锁条件。

---

## 十八、DenseCoal 解锁（2026-12-10 补充）

**DenseCoal 是 Mining 80 的矿点/配方 ID，不是独立素材。** 它每次破碎产出 **Coal ×3**；物品列表里没有 `DenseCoal` 这个物品。

### 18.1 解锁条件

| 条件 | 要求 |
|---|---|
| Mining | **80 级** |
| Agility | **80 级**（解锁 DenseCaveTrail 课程） |
| MapToDenseCave | 从 **BlackstoneGolem** 稀有掉落 |
| DenseCaveTrail | 完成 **50 次**（`AgilityCourseCompleted` 统计） |

全部满足后，Dense Coal 矿点出现在 Mining 中。

### 18.2 MapToDenseCave

- 来源：**BlackstoneGolem**（Blackstone Basin；Blackstone Gauntlet 里也有一只）。
- Blackstone Basin 进入条件：**Slayer 50 + Copper Slayer Permit**。
- 基础掉率：掉落表权重 **2 / 总权重 6002 ≈ 0.0333%/kill**，期望约 **3,000 只**。
- 已买 **RareFind** 会略高，但仍是主要 RNG 门槛。
- Blackstone Basin 有 **50% 燃烧** 区域效果；`BlackstoneBasinRemoval` 可移除，按需购买。

### 18.3 当前进度（2026-12-10 存档）

| 项目 | 当前 |
|---|---|
| Mining | 75（差 5 级） |
| Agility | 67（差 13 级） |
| Slayer | 54 ✅ |
| Copper Slayer Permit | 已买 ✅ |
| RareFind | 已买 ✅ |
| MapToDenseCave | 0 ❌ |
| DenseCaveTrail 完成次数 | 0 ❌ |

### 18.4 推荐顺序

1. 一边练 **Agility 67→80**、**Mining 75→80**，一边刷 BlackstoneGolem 拿地图。
2. 地图到手 + Agility 80 后，在 **Unique Trails** 解锁 **Dense Cave Trail**，跑 **50 次**。
3. Mining 到 80 后即可挖 **Dense Coal**，产出 **Coal ×3/次**。

> Mining 75→80 的路线见 `mining_plan.py --target 80` / `mining_plan.md`。

## 十九、专精规划（Mastery Guild 节点，2026-12-20 补充）

### 19.1 页面

- **专精规划**覆盖全部 25 个技能，按 **采集 / 制作 / 支援 / 战斗** 四组切换：
  - 采集：Woodcutting、Fishing、Mining、Hunting、Thieving；
  - 制作：Firemaking、Cooking、Smithing、Fletching、Crafting、Runecrafting、Herblore、Beastcrafting；
  - 支援：Astrology、Agility、Farming、Ranching；
  - 战斗：Attack、Strength、Defence、Hitpoints、Ranged、Magic、Prayer、Slayer。
- 每个技能页展示 7 个 MasteryGuild 阶级节点（Initiate → Expert）、当前点数/总点数、当前阶级、下一节点、节点奖励，以及从当前存档状态出发的推进路径。
- 每个节点显示目标点数、距离当前点数、预计耗时和可展开路径；下一节点路径默认展开。
- 路径表按事件列出动作、单步耗时、完成的 Mastery 任务、获得点数、累计点数与累计时间。
- 战斗动作和阻塞任务的理论参考会显示目标怪物的 `中文名（English）`，并附加战斗风格、`区域：中文名（English）` 或 `地下城：中文名（English）`，以及任务条件：`我方：姿态 Powerful（远程）`、`敌方：等级 20-29` / `护甲 ≥50` 等；特定敌人任务的名称也会中文化。任务标签会显示所需的 `AttackStance`（例如 `Powerful·远程`）。克制关系仍在模型中计算，但不在动作里单独写出。
- 不能完全计算的节点标记为 **存在阻塞**，列出前几项阻塞任务；若仍有可执行步骤，可以展开 **可先行推进的路径**。
- 存在阻塞的技能页可展开 **阻塞任务与理论参考** 表，逐项显示还差多少、当前阻塞原因；若当前没有符合条件的已解锁敌人，会用当前装备与等级对数据中的合格敌人做一个“理论参考”时间，但不会把它加入可执行路径。
- 技能页显示模型类型：Woodcutting / Fishing / Mining 为 **事件模拟**，其余为 **逐项估算**。每个技能页还有本轮模型的适用范围说明。
- **战斗组新增「联合训练」页签**：按 9 个攻击姿态列出技能经验、当前可同时推进的专精任务、推荐目标和预计耗时；任务组合按当前可执行目标的全部条件匹配。技能经验与专精任务可推进的技能分开显示，例如 Block 可同时推进 Attack+Defence 专精任务，但只获得 Defence+Hitpoints 经验。
- 「联合训练」还提供 **跨技能顺序路线**：按当前点/时贪心，从至少 2 个技能的共享任务组中选择下一步，推进到下一次任务完成事件；页面显示前 20 步，并可展开完整路线与剩余未入组任务。路线只使用当前可执行、可计时的目标型任务；Prayer/Slayer 条件任务、等级/宠物/未建模任务不参与。

### 19.2 计算口径

- 当前 Mastery 任务列表以存档 `MasteryGuild` 组件实际保存的任务为准；当前点数由已完成任务的 `Category.BasePoints` 求和。
- 节点门槛：`ceil(存档任务总点数 × PointPercentRequired)`（100% 节点等于全部任务点数）。
- 当前阶级取已经达到的最高门槛；各阶级奖励按数据中的 `MasteryGuildBonus` 累加。
- **三技能事件模拟**：每一步从当前可用动作中选“下一任务事件获得点数 / 到达该事件时间”最高的动作，同时推进所有相关任务组；模拟技能等级解锁、专精阶级加成、宠物获取与多任务并行。
- **其他技能逐项估算**：只使用当前技能等级已解锁的配方/动作，结合当前存档的装备/工具带、已购商店升级、宠物、已激活占星节点、装备套装、当前专精阶级与数据中的产率，分别换算还需要完成的任务。未逐步模拟后续等级解锁、换装、商店购买、占星调整与并行生产；例如 Crafting 70 时，需要 Crafting 97 的 Jadestone 配方会阻塞，不会出现在可执行路径中。
- **战斗逐项估算**：
  - 从存档 `Equipment` 组件读取当前装备和已保存 Loadouts，按当前 Attack / Strength / Defence / Hitpoints / Ranged / Magic 等级更新 `combat_calc.py`；
  - 玩家侧按数据中的 9 个 `AttackStance`（Stab / Slash / Crush / Block / Accurate / Powerful / LongRange / Offensive / Defensive）生成配装 profile：使用该姿态的命中/闪避属性、攻击间隔和 `ExperienceGain` 技能 XP 份额；`CharacterUsingStance` 条件会严格过滤。Strength 的 Crush 使用近战配装，Powerful 使用远程配装并只获得 Powerful 的 Strength XP 份额；
  - 战斗克制按 **Melee → Ranged → Magic → Melee**（近战克远程、远程克魔法、魔法克近战）计算；Strength 也能通过 Powerful（远程）姿态获得 Strength XP，所以 Strength 任务不一定使用近战武器；
  - 怪物战斗等级按其当前姿态公式计算：近战 `0.325×Attack + 0.325×Strength + 0.25×Defence`，远程/魔法 `0.4875×对应技能 + 0.25×Defence`；
  - `CharacterHasArmour` / `CharacterHasWard` 条件读取敌人的 `Armour` / `MaximumWard` 属性并过滤；当前示例中“护甲 50”的 60 次任务会选护甲 55 的 Treant，“护甲 100”的 40/80 次任务会选护甲 100 的 Blackstone Golem，不会再把 GoblinScout 当成有护甲的敌人；
  - 敌人先按当前存档的解锁状态过滤：`CombatArea` / `Dungeon` 的 `UnlockRequirements` 支持 Level、ShopPurchase、QuestStepActive/QuestComplete、AgilityTechniqueLevel、AstrologyEventStatistic、DungeonStatistic、EnemyStatistic、SlayerMasterStatistic 与装备/工具带条件；`Enemy.Requirements` 也会检查。未解锁区域/地下城和类别为 `Quests` 的任务专属区域/地下城中的敌人不参与路线；如果同一敌人也出现在普通区域，则仍可作为普通目标；
  - 目标中文名和区域/地下城中文名来自游戏语言文件 `Locale/zh_CN.po`，保存在 `MelvorLocale_zh.json`；英文名来自 `MelvorBase.json` 的 `DisplayName`。区域/地下城会列出该目标当前可用的普通来源；
  - 地下城专属敌人按完整跑本轮次折算：把该地下城所有波次的敌人击杀周期按出现次数求和，再除以目标敌人的每轮出现次数；区域敌人仍按单次击杀周期；
  - **战斗联合训练**：枚举当前可执行敌人与 9 个攻击姿态，把同一场战斗能同时满足条件的未完成目标型专精任务分组（至少 2 个技能），并按当前任务点位/预计时间排序；同时列出姿态实际分配的技能经验。Prayer 任务计入“可推进专精”但需要消耗祈祷点数，模型未估算消耗速度；Slayer 任务需要目标属于当前 Slayer 任务；等级/宠物等非目标型任务不进入组合。技能经验与专精任务分开统计，例如没有单个姿态同时提供 Attack+Defence 经验；
  - **联合顺序路线**：以“当前合计点数/小时”（每个未完成任务的 点数 × 速率 / 剩余量）为贪心指标，每次从能同时推进至少 2 个技能的任务组中选择最佳目标/姿态，推进到下一次有任务完成的事件；同组其他任务同步推进但不单独列出。路线已排除 Prayer/Slayer 条件任务、等级/宠物/未建模任务，也不模拟后续技能等级、专精阶级、装备与消耗品变化；完整路线目前可能包含数百步，页面默认显示前 20 步，并可展开完整路线及停止时无法组成 ≥2 技能组的剩余任务；
  - 按敌人等级区间、敌人战斗风格、玩家战斗风格筛选，计算击杀、伤害、闪避和单次高伤害任务；
  - 击杀周期 = 敌人 3 秒重生间隔 + 期望攻击次数 × 玩家攻击间隔；期望攻击次数由怪物血量、期望命中伤害和命中率计算。伤害/闪避/单次高伤害/经验/掉落都按完整击杀周期折算；
  - 限时击杀只按战斗开始到击杀的战斗时间判断，不把重生间隔算入限时。
  - 限时击杀任务的 `TimeMS` 在页面标签中按游戏界面显示截断到整秒（例如 `127940ms → 2分7秒`），模型判定仍使用原始毫秒阈值。任务后的方括号是 Mastery Guild 分类（如 `[Adept]` / `[Intermediate]` / `[Hard]`）；游戏界面可能只显示当前所选分类，页面会列出所有分类。当前存档 Attack 的 `selected` 是 `Adept`，所以 2分7秒的 Kythiss 任务属于当前分类，另外两条属于 Intermediate/Hard 分类。
  - 如果当前没有符合条件的已解锁敌人（例如伤害任务要求 80-99 级敌人，但当前可进入区域最高只有 75 级），该任务仍为阻塞；阻塞任务表会用当前装备/等级对数据中的合格敌人（包括尚未解锁区域，但不包括任务专属区域/地下城的敌人）计算“理论参考”，这个数字只用于预估，不代表当前可以执行。
- **宠物**：当前存档只解锁了 **Woody** 和 **Momo**。未解锁宠物按“每获得 XP 的概率 = XP / 触发尺度”折算；三技能事件模拟会把宠物获取时间纳入路线，其他技能按当前 XP 速率折算。
- 时间为期望值估算，稀有掉落按掉落率折算；实际掉落随机。

### 19.3 当前存档示例（2026-12-20 22:52 左右）

| 技能 | 等级 | 当前点数 / 总点数 | 当前节点 | 下一节点 | 下一节点预计 |
|---|---:|---:|---|---|---:|
| Woodcutting | 83 | 128 / 413 | Skilled Woodcutter | Veteran Woodcutter（166 点） | 约 36.1 小时 |
| Fishing | 99 | 145 / 361 | Veteran Angler | Prime Angler（235 点） | 约 69.6 小时 |
| Mining | 80 | 87 / 341 | Skilled Miner | Veteran Miner（137 点） | 约 56.3 小时 |
| Attack | 61 | 52 / 551 | Apprentice Swordsman | Journeyman Swordsman（56 点） | 0 秒（装备触发） |
| Strength | 67 | 22 / 393 | Apprentice Warrior | Journeyman Warrior（40 点） | 约 16.6 小时 |
| Defence | 62 | 75 / 696 | Journeyman Guard | Skilled Guard（140 点） | 约 39.3 小时 |
| Hitpoints | 68 | 47 / 352 | Journeyman Combatant | Skilled Combatant（71 点） | 约 359.3 小时 |
| Magic | 64 | 50 / 693 | Apprentice Mage | Journeyman Mage（70 点） | 约 6.6 小时 |
| Agility | 80 | 69 / 280 | Skilled Runner | Veteran Runner（112 点） | 约 70.9 小时 |
| Astrology | 83 | 151 / 569 | Skilled Astrologer | Veteran Astrologer（228 点） | 约 26.1 小时 |
| Thieving | 70 | 114 / 529 | Skilled Thief | Veteran Thief（212 点） | 约 25.2 小时 |
| Ranching | 68 | 65 / 512 | Journeyman Rancher | Skilled Rancher（103 点） | 约 0.9 小时 |

这些数值随存档变化，页面每次生成会重新计算。此前版本把宠物数量算错（把未拥有的宠物也算进去了），修正后 Woodcutting / Fishing / Mining 的旧示例数值已变化，以本表为准。

### 19.4 限制

- 路径是**事件贪心**（三技能）或**逐项估算**（其他技能）结果，不是数学证明的全局最优路线。
- 三技能之外的时间没有逐步模拟等级解锁，只使用当前技能等级已解锁的配方/动作；高等级配方任务会显示阻塞，而不是提前计入。采集材料库存、制作材料库存与未来换装也未纳入。
- 战斗使用当前装备和简化的玩家姿态；没有模拟后续换装、消耗品、Boss 机制、效果伤害/减免、自动进食、偷取生命、祈祷点数消耗等特殊任务，这些任务会显示为阻塞。已按当前存档过滤未解锁区域/地下城，但地下城跑本按全部波次的期望数量求和，未模拟失败、钥匙消耗、`PauseOnSpawn` 的暂停与手动继续。闪避任务按玩家/敌人 3 秒攻击间隔估算。
- 玩家姿态由当前已保存 Loadout 生成；敌人 `Armour` / `MaximumWard` 使用数据基础值，未计入临时 buff。当前模型不再对武器是否允许某个姿态做额外校验。
- “理论参考”使用当前装备和当前等级，对数据中符合任务条件的敌人（包括当前尚未解锁的区域/地下城）选伤害/击杀效率最高者；它只是未来参考，不会进入可执行路径。单次伤害任务若当前武器最大单次伤害低于门槛，则不会给出时间。
- 当前示例存档可进入敌人最高战斗等级约为 75；因此 Strength 的 80-89 / 90-94 / 95-99 级伤害任务没有符合条件的已解锁敌人，会显示阻塞，并在阻塞任务表给出理论参考。低等级伤害任务仍会正常进入路线计算。
- 任务专属区域/地下城的敌人（如 `QuestTreeTrimming` 的 Tainted Treant、`MQ17` 的 Talm）会从可执行目标和理论参考中排除；`Silkback Scarab` 等也出现在普通区域 `SiltedOasis` 的敌人仍会保留。
- 目标选择以当前装备/姿态下的期望击杀或伤害效率为目标，不强制回避被克制目标。如果某个被克制目标仍然是当前最优效率，动作会标注 `克制：…（劣势）`，但仍会作为路线候选保留。
- 例如 **Magmor, the Molten Behemoth** 位于 `BlackstoneGauntlet`，解锁需要击杀 60 只 `BlackstoneGolem`；当前示例存档只有 1 只，因此该 Boss 的任务会列为阻塞，不会出现在可执行路径里。
- Hunting 的完整动物图鉴等级、收藏品和稀有物种发现序列，Ranching 的抚摸事件与未拥有物种，Slayer 的大师任务分配与完成数，Prayer 的埋骨升级、祈祷点数消耗与部分宠物任务尚未建模，相关节点可能显示阻塞。
- 装备/工具带触发任务只判断物品是否已在银行或当前/保存装备中；若未拥有，节点会阻塞，不会自动计算装备获取路线。可结合 **稀有物品来源** 页查看获取方式。
- 三技能事件模拟仍未纳入 Agility 障碍被动、Priority Fishing 选择、鱼饵消耗、未来商店升级、未来占星调整、补药与临时任务动作。
- 三技能路线使用的是当前存档的 3,253 个任务；源数据中多出的 152 个任务不在这份存档的实际任务集合内。

### 19.5 用法

```bash
python3 -I melvor2helper.py --bin save_decoded.bin --out melvor2helper.html
python3 -I melvor2helper_server.py --open   # 页面内点击「更新存档信息」也会重新计算
python3 -I mastery_plan.py --bin save_decoded.bin   # 命令行查看全部 25 个技能的节点摘要
python3 -I mastery_plan.py --bin save_decoded.bin --json > mastery.json
```
