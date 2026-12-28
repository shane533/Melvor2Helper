# Changelog

Melvor2Helper 使用 Semantic Versioning：`Major.Minor.Patch`。

- **Patch**：bug 修复、小优化
- **Minor**：功能更新
- **Major**：仅在用户显式要求时增加

## [Unreleased]

## [1.31.1] - 2026-12-28

### Fixed
- 非战斗技能的逐项估算现在只使用当前技能等级已解锁的配方/动作，不再提前使用高等级配方。
- Crafting 70 的示例存档不再把需要 Crafting 97 的 Jadestone 配方放进第一步；Jadestone 等未解锁物品任务会列为阻塞，Crafting 路线第一步改为当前可做的 Ruby。
- 非战斗活动档案统一增加当前等级过滤（Crafting、Fletching、Smithing、Cooking、Herblore、Farming、Thieving、Hunting、Ranching、Agility、Firemaking 等）。

## [1.31.0] - 2026-12-24

### Added
- 升级规划新增 **Smithing** 页签：
  - 综合最优路线（计入矿石/煤等材料获取）
  - 基础 XP/h、材料准备时长、综合 XP/h、阶段 XP 与耗时
  - 库存加速评估（锭/矿石/库存装备）
- `smithing_plan.py` 新增页面对接 `build_page_data`，与 Crafting / Fletching / Beastcrafting 使用相同口径。

## [1.30.0] - 2026-12-24

### Added
- 升级规划新增 **Beastcrafting** 页签：
  - 综合最优路线（计入材料获取，按当前 53→99 规划）
  - 基础 XP/h、材料准备时长、综合 XP/h、阶段 XP 与耗时
  - 库存加速评估
- `beastcrafting_plan.py` 改为综合最优优先模型，材料时间递归覆盖 Hunting / Ranching / Smithing / Crafting / Artisan 配方。
- `crafting_integrated.py` 的狩猎材料来源排除任务专属动物。

## [1.29.1] - 2026-12-22

### Fixed
- Hunting 规划排除任务专属动物（`Location` 为 `Quests` / `QuestSaltInTheWind`，或带 `QuestStepActive` 显示条件），不再把 Prisoner Wagon / Stonehopper Whelp / Toxic Butterfly 计入常规升级路线。
- 修复 Hunting 路线耗时单位错误：`need / XP/h` 由小时改为乘 3600 转换为秒，路线总耗时与阶段耗时恢复正常。
- 路线表将 XP 合计列明确为「阶段 XP 合计」，避免与单次捕获 XP 混淆。

## [1.29.0] - 2026-12-22

### Added
- 升级规划新增 **Hunting** 页签，目标 99 级。
- Hunting 模型同时计算常规陷阱与 **trapless hunting**：
  - 调查期望、追踪步数/间隔、捕获尝试、失败后按最小追踪步数重追
  - 常规陷阱按对应 TrapType 的基础陷阱计算（失败 +2% 成功率）
  - trapless 检查 TraplessRequirements（含 Hunting / Strength / Agility 技巧数量与等级），获得动物 TraplessBonuses，且不消耗陷阱
- 新增当前最优方式、常规陷阱最优、trapless 最优 XP/h，当前→99 路线及全部动物对比表。
- 新增 `hunting_plan.py`。

## [1.28.1] - 2026-12-20

### Fixed
- 限时击杀专精任务标签不再显示小数秒，按游戏界面截断到整秒（`127940ms → 2分7秒`）；模型判定阈值仍使用原始 `TimeMS` 毫秒值。
- 联合训练任务组合/顺序路线/剩余任务显示 Mastery Guild 分类标签（`[Adept]` / `[Intermediate]` / `[Hard]`）；说明游戏界面可能只显示当前所选分类。

## [1.28.0] - 2026-12-20

### Added
- 联合训练新增 **跨技能顺序路线**：按当前点/时贪心选择至少 2 个技能的共享任务组，推进到下一次任务完成事件；页面默认显示前 20 步，可展开完整路线和停止时无法组成多技能组的剩余任务。

### Changed
- 顺序路线目前只纳入可计时的目标型任务，Prayer/Slayer 条件任务、等级/宠物/未建模任务不参与排序；每条路线步骤只列出当次完成的任务，同组其他任务同步推进。

## [1.27.0] - 2026-12-20

### Added
- 战斗专精组新增 **联合训练** 页签：按 9 个攻击姿态列出技能经验、当前可同时推进的专精任务、推荐目标、当前点/时和全部完成时间；可展开查看具体任务与条件。
- 联合训练会区分技能经验与专精任务进度，并标注 Prayer（需消耗祈祷点，未估算速度）、Slayer（需当前 Slayer 任务）和未建模时间。

### Changed
- 专精分类调整为：采集（Woodcutting/Fishing/Mining/Hunting/Thieving）、制作（Firemaking/Cooking/Smithing/Fletching/Crafting/Runecrafting/Herblore/Beastcrafting）、支援（Astrology/Agility/Farming/Ranching）、战斗（Attack/Strength/Defence/Hitpoints/Ranged/Magic/Prayer/Slayer）。
- 战斗任务条件补充读取 `PlayerCombatStyle` / `PlayerStance`：例如 Attack 任务显示 `我方：风格 近战（姿态不限）`，Slayer 任务显示 `我方：Slayer 任务；风格 近战（姿态不限）`。

## [1.26.2] - 2026-12-20

### Changed
- 战斗动作不再显示“克制：…”关系；改为在目标后面显示任务要求的具体条件，按 `我方` 和 `敌方` 分组：我方姿态/风格/Slayer 任务/祈祷消耗，敌方等级/风格/护甲/守护等。克制关系仍在计算模型中保留。

## [1.26.1] - 2026-12-20

### Added
- 战斗任务标签会显示所需的 `AttackStance`（例如 `（Powerful·远程）`）；战斗动作会显示目标怪物的战斗风格（如 `［魔法］`）以及克制结果（`克制：远程对魔法（优势）`）。

### Fixed
- 明确展示 Strength 等技能可以通过远程 Powerful 姿态获得 Strength XP，避免把 Strength 任务误认为一定使用近战；当前 Strength 第三项 5,000 伤害任务实际要求 Powerful（远程），对魔法目标沼泽花妖是优势而不是劣势。

## [1.26.0] - 2026-12-20

### Added
- 战斗专精路径和阻塞任务的理论参考现在显示目标怪物的中文名（附英文名），并显示该目标所属的普通区域或地下城中文名（附英文名）。
- 新增 `MelvorLocale_zh.json`：从游戏 `Locale/zh_CN.po` 生成敌人 / 战斗区域 / 地下城的中文名映射；特定敌人任务的名称也会中文化。

### Changed
- 战斗动作从仅显示英文怪物名改为 `中文名（English）｜区域/地下城：中文名（English）`；区域优先显示该目标当前可用的普通区域，地下城目标显示地下城。

## [1.25.2] - 2026-12-20

### Fixed
- 战斗目标筛选现在排除 `CombatArea` / `Dungeon` 中 `Category=Quests` 的任务专属区域/地下城，并同时从阻塞任务的理论参考中排除这些任务怪。
- Strength 路径不再把 `Tainted Treant`（QuestTreeTrimming）、`Talm`（MQ17）等任务专属敌人当成普通可刷目标；如果同一敌人也出现在普通区域（例如 `Silkback Scarab` 也出现在 `SiltedOasis`），仍会保留。

## [1.25.1] - 2026-12-20

### Fixed
- 修正 `CharacterHasArmour` / `CharacterHasWard` 条件：现在读取敌人的 `Armour` / `MaximumWard` 并过滤候选怪。Strength 的 40/60/80 次护甲任务不再选中护甲为 0 的 GoblinScout，而是选择满足护甲门槛的 Treant / Blackstone Golem。
- 玩家战斗 profile 现在按当前装备为全部 9 个 `AttackStance` 生成，`CharacterUsingStance` 条件会严格过滤；Strength 的 Powerful 姿态使用远程配装并按 Powerful 的姿态 XP 份额计算，Crush 使用近战配装。
- 伤害/击杀/闪避/单次伤害/经验/掉落均改用对应姿态的实际命中、闪避、攻击间隔和 XP 份额计算；敌方护甲/守护过滤也应用到阻塞任务的理论参考。

## [1.25.0] - 2026-12-20

### Added
- 专精技能页新增 **阻塞任务与理论参考** 可展开表格：列出未完成/阻塞任务的还差数量、具体阻塞原因；对当前没有符合条件已解锁敌人的战斗任务，会用当前装备与等级对数据中的合格敌人（含尚未解锁区域）给出理论参考时间。
- 伤害类任务的理论参考会按当前武器在符合条件的敌人中选择理论伤害效率最高的目标（通常也是防御最低的怪）；这些参考不会进入可执行路径。

### Fixed
- 战斗阻塞原因不再统一显示“未建模目标”：区分“敌人尚未解锁”“当前没有符合条件的已解锁敌人（理论参考已计算）”“当前装备单次伤害上限不足”“当前装备无法满足限时击杀”等情况。
- 修正 Strength 等高等级伤害任务在当前可进入敌人最高等级不足时被误标为未建模的问题；低等级伤害任务仍正常计算。

## [1.24.2] - 2026-12-20

### Fixed
- 战斗专精现在会按当前存档过滤未解锁的敌人和区域：`CombatArea` / `Dungeon` 的解锁条件（等级、商店、任务步骤、Agility 技巧、占星事件、地下城/敌人击杀数、Slayer 大师、装备/工具带）以及 `Enemy.Requirements` 都会参与检查。
- 修复未解锁 Boss 被当作可反复击杀目标的问题。当前存档的 `Magmor, the Molten Behemoth` 属于 `BlackstoneGauntlet`，该地下城需要击杀 60 只 `BlackstoneGolem`，当前只有 1 只，因此 Magmor 的任务现在列为阻塞，不再出现在可执行路径中。
- 地下城专属敌人改为按完整跑本轮次折算，而不是直接按单次 Boss 战斗时间计算；区域敌人仍按单次击杀周期计算。

## [1.24.1] - 2026-12-20

### Fixed
- 修正战斗专精的击杀周期：每次击杀现在计入游戏 3 秒敌人重生间隔与玩家攻击间隔，并按期望命中次数计算；不再用“怪物血量 / 平均 DPS”直接充当周期，低血量敌人不再出现几十次击杀只要十几秒的异常。
- 战斗任务的伤害、闪避、单次高伤害、经验与掉落速率改用完整击杀周期；限时击杀仍按战斗开始到击杀的战斗时间判断。
- 专精路径中的通用任务现在显示「还差 N」，避免把“目标 600 次”误看成需要一次完成 600 次。

## [1.24.0] - 2026-12-20

### Added
- 「专精规划」扩展到全部 25 个技能（含战斗技能），按采集 / 制作 / 支援 / 战斗四组展示；每个技能提供 7 个 MasteryGuild 节点、当前阶级、节点奖励、推进路线和预计耗时。
- 新增 `mastery_all.py`：为三技能之外的技能建立任务状态、基础动作、等级/宠物/物品/条件任务估算与通用路线；覆盖 Agility、Astrology、Thieving、Hunting、Ranching 以及全部战斗技能。
- 战斗专精规划读取存档当前装备与 Loadout1/Loadout2，按当前战斗等级、敌人战斗等级与战斗风格估算击杀、伤害、闪避和单次高伤害任务；对缺装备、限时击杀和高级特殊战斗任务给出阻塞提示。
- 专精节点现在区分 **事件模拟** 与 **逐项估算**，显示模型说明、阻塞任务示例；存在阻塞但仍有可执行步骤时，可展开“可先行推进的路径”。
- 技能页签增加大组切换（采集 / 制作 / 支援 / 战斗），并记住上次选择的组与技能。

### Changed
- 宠物解锁状态改为读取存档中宠物自身状态；当前存档仅 Woody 与 Momo 已解锁，修正了 Woodcutting / Fishing / Mining 旧路线中宠物获取与速率。
- 三技能之外的动作产率现在结合当前装备/工具带、商店升级、宠物、占星节点、装备套装、专精阶级与游戏数据计算；战斗技能使用当前战斗存档。
- 同步当前版本 `MelvorBase.json` 数据，并修正 `combat_calc.py` 读取 UTF-8 JSON 时的编码问题。
- 专精规划说明与示例数值更新；旧版 Fishing 157 点、Mining 99 点等示例已被修正值替换。

### Fixed
- 修正宠物所有权判断：不再把未解锁宠物计入宠物加成。
- 修正工具带装备解析，使各技能可以从存档定位当前工具带物品；补充 Agility 技巧等级、Astrology 事件、Hunting 图鉴/稀有物种状态与 Ranching 动物统计读取。
- 修正 Attack 起始阶级名称 `MeleeInitiate`，并处理存档任务与源数据任务集合不一致的情况（以存档实际任务为准）。

## [1.23.0] - 2026-12-20

### Added
- 新增主页签「专精规划」，首批提供 Woodcutting / Fishing / Mining 三个技能子页签；每个技能显示 MasteryGuild 七个阶级节点、当前点数/阶级、各节点奖励与可展开的抵达路径。
- 新增 `mastery_plan.py`：从存档读取 MasteryGuild 任务进度与阶级，结合当前装备、商店升级、宠物、占星节点、装备套装和专精阶级加成，按事件推进估算各节点路线与耗时。
- 节点路径表按事件展示动作、单步耗时、完成的 Mastery 任务、点数、累计点数与累计时间；下一节点路径默认展开。

### Changed
- 主页副标题和主导航加入「专精规划」；专精规划说明中注明了期望值、事件贪心与当前未纳入的来源。

## [1.22.0] - 2026-12-19

### Changed
- 「稀有物品来源 → 战斗掉落」除技能装备外，新增“仅能通过战斗获取的战斗装备”：只纳入来源类型仅为战斗/副本掉落的 Combat 装备，再按 `BankItemFound` 过滤为当前尚未获取，并继续按战斗等级升序展示。
- 来源扫描为装备类物品补全 Combat / Dungeon 来源判定，用于区分可制作、可购买或有其他非战斗来源的装备。

## [1.21.0] - 2026-12-19

### Added
- 「升级规划」新增 `Fletching（弓匠）` 页签：按材料获取 + 制作的综合最优口径计算当前 → 99 路线，并评估现有库存的加速空间。
- 新增 `fletching_plan.py`：读取 `EntityConfig.Fletching.Recipes` 的弓、弩、箭、弩箭、标枪、长矛、回旋镖等配方，合并连续同配方阶段并输出综合路线与库存加速候选。

## [1.20.1] - 2026-12-18

### Changed
- 「稀有物品来源」中所有“已获取”状态（光照物品卡片、统计标签与页脚）改用绿色字体；“未获取”保持灰色，便于区分。

## [1.20.0] - 2026-12-18

### Added
- 「稀有物品来源」新增 `光照物品` 页签：列出全部带 FlatLight 加成的物品及其来源，按光照强度降序展示。
- 光照物品卡片显示光照加成、槽位、已获取/未获取状态与当前银行库存，并支持按物品/槽位/来源搜索。
- 来源扫描补全 Firemaking 点燃配方、Fishing 特殊产出、ItemUpgrade 升级配方与 Sacrificial Anvil 收集品奖励池，使光照装备来源更完整。

## [1.19.0] - 2026-12-18

### Added
- 「稀有物品来源」新增 `战斗掉落` 页签：按战斗等级升序列出掉落中包含当前尚未获取稀有物品的怪物，并展示出现区域/副本、稀有掉落与掉率。
- 稀有物品获取状态改为读取存档 `BankItemFound` 累计获得统计；已获得后消耗或种植的物品不会误判为未获取。
- 战斗等级按怪物当前姿态计算：近战 `0.325×Attack + 0.325×Strength + 0.25×Defence`，远程/魔法 `0.4875×对应技能 + 0.25×Defence`。

## [1.18.0] - 2026-12-18

### Added
- 「升级规划」新增 `Herblore` 页签：展示当前库存路线、材料充足时的参考路线，以及当前已解锁配方清单。
- 库存路线按当前银行、金币补瓶与现磨骨粉计算，展示灌装次数、XP/灌、XP/h、补瓶/磨骨时长、本段 XP 与耗时。
- 配方与路线会同时检查 Herblore 等级、`HerbloreItemGained` 累计获得统计与已购买研究（如 `SuperPotionResearch`），并模拟路线中药水产出带来的后续解锁。

## [1.17.0] - 2026-12-18

### Added
- 非战斗技能装备来源进一步按装备槽位分组：
  - Equipment 使用 `OccupiesSlots`
  - Toolbelt 使用 `FitsInSlot`
  - 每个技能仍区分「不消耗 / 消耗品」，每组下按槽位展示装备卡片并带槽位标签。

## [1.16.0] - 2026-12-18

### Added
- 「稀有物品来源」的技能装备页签新增两类分组：
  - **不消耗**：无 `ConsumesOn` 的常驻装备 / 工具
  - **消耗品**：带 `ConsumesOn` 的消耗型装备 / 工具
- 每个非战斗技能分别展示这两类装备及其加成和来源。

## [1.15.0] - 2026-12-18

### Added
- 「稀有物品来源」页签新增左侧二级导航，类似升级规划：
  - 种子与特殊地图（原内容）
  - 按非战斗技能分组的装备来源
- 扫描所有 Equipment / Toolbelt 物品的 Component bonuses，按加成的非战斗技能归类。
- 装备列表显示对应技能加成文本、当前银行库存与来源；来源新增 ArtisanRecipe 制作配方扫描（Recipe / Combat / Thieving / Shop / Quest / Dungeon / Openable 等）。
- 支持按装备名、加成文本和来源搜索。

## [1.14.1] - 2026-12-18

### Fixed
- 修复 Mastery Guild 装备/配方任务进度重复统计：
  - 排除带 `MasteryGuildRank` 前置的配方（例如 Rune Pack），避免未解锁配方产物污染 CombinationRunes / RunecraftingRunes 等任务进度。
  - 按任务的 `UseOutputQuantity` 区分统计产出数量还是制作次数，避免多产出配方导致进度偏高。
- 下一 Mastery 目标不再写死 30，改为根据 Runecrafting 的 `MasteryGuildRank` 门槛与全部 Task 总点数动态计算下一个大于当前点数的目标。

## [1.14.0] - 2026-12-18

### Added
- Runecrafting Mastery Guild 最快路径纳入装备/配方类任务：
  - `ArtisanCreateRecipe`（按 Category / Subcategory / Recipe）
  - `ArtisanCreateRecipeGoalCategory`（按 GoalCategory）
- 装备/配方任务进度通过 `RunecraftingItemGained` 中对应配方产物累计估算，并与符文 ItemStatistic 任务一起参与 DP 最优组合。
- 任务进度表明确区分符文任务与配方任务，并显示当前进度、银行库存、目标阈值、点数、预计耗时及任务 ID。

## [1.13.2] - 2026-12-18

### Fixed
- 修复存档 `RunecraftingItemGained` 字典解析顺序错误：存档实际按 `[double value][key]` 存储，此前误按 `[key][double value]` 解析，导致 Air Rune / Water Rune / Fire Rune 等任务进度错位成 1 / 1 / 25。
- 修复后任务进度恢复为真实累计获得数量（例如当前存档 Air Rune 约 47,214、Water Rune 约 5,305、Fire Rune 约 6,618），并据此重新计算 Mastery 最快路径。

## [1.13.1] - 2026-12-18

### Fixed
- Runecrafting Mastery 任务表的「当前数量」改为「任务进度（累计获得）」，并新增「银行库存」列，避免把 `RunecraftingItemGained` 统计误认为当前库存。
- 补充说明：任务进度是累计从 Runecrafting 获得的数量，银行库存可能来自掉落/商店等其他来源，两者不相等。

## [1.13.0] - 2026-12-18

### Added
- Runecrafting 升级规划新增「Mastery Guild：达到下一目标」区块。
- 目标点数为 30，当前存档统计 Mastery 点数并计算还差多少。
- 从 Runecrafting 的 ItemStatistic 任务中按累计阈值/点数选择最快组合，展示当前数量、目标阈值、可获得点数、预计耗时与任务 ID。
- 新增 `mastery_data.py`：解析存档 `RunecraftingItemGained` 统计并计算任务路径。

## [1.12.0] - 2026-12-18

### Added
- 新增顶层「稀有物品来源」页签。
- 首批展示树种、花种来源，以及 Map to Ashen Lands / Map to Dense Cave 的来源与用途。
- 来源覆盖 Woodcutting / Thieving / Hunting / Combat / Shop / Openable(Bird Nest) / Quest / Dungeon。
- 新增 `rare_items_data.py` 扫描稀有物品来源。

## [1.11.0] - 2026-12-18

### Added
- 新增顶层「星座图鉴」页签。
- 左侧列出全部 12 个星座；右侧展示该星座的全部 Major / Minor Node。
- 每个节点显示：节点名称/ID、类型、已解锁状态、效果描述、解锁条件。
- 支持搜索节点/效果/条件，以及全部/已解锁/未解锁筛选。
- 效果文本由 `ComponentModifierDescriptions` 模板与节点 Description 生成；CombatEffect 给出类型提示。
- 新增 `astrology_data.py` 生成星座图鉴数据。

## [1.10.0] - 2026-12-17

### Added
- Agility 计算模型补全 4 个 DifficultyMetBonuses：
  - Jumping：Agility Mark 基础数量 +1（按当前 path 概率折入每圈期望）
  - Evading：达标 Evading 障碍 interval −8%
  - Balancing：达标 Trap 障碍成功率 +15%（上限 0.95）
  - Rappelling：达标 Rappelling 障碍 +10% 跳过概率（跳过不计耗时/失败）
- 快速升级与 Agility Mark 刷取榜单都会使用更新后的 path_stats / mark_stats。

## [1.9.1] - 2026-12-16

### Fixed
- 点击「更新存档信息」刷新后，会恢复之前选中的「升级规划」条目和 Agility 子页签，不再默认回到 Crafting / 快速升级。

## [1.9.0] - 2026-12-16

### Added
- 升级规划新增 Runecrafting 页签。
- 与 Crafting 相同的“综合最优优先”口径：先按材料获取 + 制作时间计算无库存综合最优，再评估现有库存能否加速。
- 综合路线展示等级段、配方、次数、基础 XP/h、材料准备时长、综合 XP/h、XP 合计与耗时。
- 库存加速表只列出库存版 XP/h 高于综合最优的配方。

## [1.8.0] - 2026-12-16

### Added
- Agility 页签内新增两个子规划：**快速升级** 与 **Agility Mark 刷取**。
- 快速升级展示当前最优 path、技术等级、当前 → 99 路线、成功率、耗时与预计到达等级。
- 合并另一设备上的 Agility Mark 刷取规划，保留期望 Marks/h、每圈掉落与路径榜。

## [1.7.0] - 2026-12-16

### Added
- 「升级规划」新增 `Agility` 页签：展示当前存档下最快的 Agility Mark 刷取路径、期望 Marks/h、每圈期望掉落、单圈耗时、完成率与当前技术等级。
- 新增当前可进入训练场路径的期望 Agility Marks/h 榜单；按 path 完成时的 `数量 × 概率` 结算，失败重来不计。

### Changed
- 版本号改由根目录 `VERSION` 提供，并接入 `scripts/release.mjs` / `scripts/check-version.mjs`。

## [1.6.2] - 2026-12-15

### Fixed
- 综合规划会从存档检测 `HydenMajor2`：已解锁 Astral Jewellery 时纳入 `Astral*` 配方，未解锁时才排除。
- 不再无条件排除 Astral 配方。

## [1.6.1] - 2026-12-15

### Fixed
- 综合规划默认排除需要 Astrology `HydenMajor2` 的 `Astral*` 配方，避免未解锁的 Astral 首饰被当作综合最优。
- 综合路线表恢复输出 `base_rate` / `material_time`；之前的旧计算结果缺少这两个字段，导致页面显示材料准备时长 0 秒。
- 重新生成后应点击「更新存档信息」刷新综合路线数据。

## [1.6.0] - 2026-12-15

### Added
- 综合最优路线表新增「基础 XP/h」与「材料准备时长」两列。
- 基础 XP/h 只计制作，材料准备时长表示每次生产准备材料所需时间；两者与综合 XP/h 一起可直接衡量库存能抵消多少材料时间。
- `crafting_integrated.py` 为每个路线阶段输出 `base_rate` 与 `material_time`。

## [1.5.0] - 2026-12-15

### Changed
- 升级规划改为“综合最优优先”：
  - 先按材料获取时间 + 制作时间计算无库存综合最优路线。
  - 再评估现有库存是否能让某配方超过综合最优，只有更快的库存项才列为加速候选。
  - 不再以清空库存为默认目标。
- 新增 `crafting_integrated.py`：递归计算当前采集等级下的材料获取时间，生成综合 XP/h 路线、库存加速候选和等级速率表。
- 升级规划页改为展示「综合最优路线」「库存加速评估」「候选配方参考」三段。

## [1.4.1] - 2026-12-15

### Changed
- 明确 Crafting 可持续阶段表按等级解锁与材料可行性排列，不是按制作 XP/h 严格递增。
- 标注 75–86 BlackOpal 首饰为库存过渡方案，不是相对 73–75 ReinforcedLargeBirdNet 的速率升级；制作 XP/h 不含材料获取时间。

## [1.4.0] - 2026-12-15

### Added
- 新增「升级规划」页签，左侧带二级条目侧边栏；初版加入 Crafting。
- Crafting 升级规划页展示当前等级/XP、距 99 级 XP、当前库存可执行路线（按 `crafting_plan.py` 实时计算）和 65→99 可持续阶段表。
- `crafting_plan.md` 从只到 60 级扩展到当前 65 → 99 级规划，补充高等级配方、材料来源和推进顺序。

### Changed
- 顶部导航新增「升级规划」；副标题同步更新。

## [1.3.0] - 2026-12-14

### Added
- 任务目标中的可制造物品会进一步展开生产材料。
- 生产材料按任务数量合计，并标注每种材料的获取来源/技能等级。
- 示例：MQ17 的 Potion of Rebirth 现在会列出 Pack of Vials、Sporlyle Herb、Amalgamation Ashes、Soulroot、Raw Soulfin 及各自来源。
- 同样适用于 `ArtisanCreateRecipe` 目标（如 Climbing Hook）以及通过 Herblore/Cooking 制作的任务物品。

## [1.2.1] - 2026-12-14

### Changed
- 主线任务页签默认筛选状态改为「进行中」。
- Shop 升级页签默认筛选状态改为「未购买」。
- Shop 升级的类别筛选会记录上次选择；刷新/更新存档后仍保留。

## [1.2.0] - 2026-12-14

### Added
- 新增「主线任务」页签，展示已发布的 MQ1–MQ17。
- 每个任务显示：完成状态、章节、描述、完整任务链、关键技能等级、分步骤目标/消耗、奖励。
- 任务目标会解析为可读需求，并附上对应技能等级（如制作配方、采集动作、偷窃、狩猎、副本等）。
- 当前进度来自存档：MQ1–MQ16 已完成，MQ17 进行中。
- 支持按状态筛选和搜索任务/目标/材料。

### Changed
- 顶部副标题更新为「技能/背包 · 主线任务 · Shop 升级」。

## [1.1.1] - 2026-12-14

### Changed
- 「更新存档信息」按钮移到页面最外层 header，不再局限在 Shop 升级页签。
- 点击更新后仍由本地服务器重新生成整页数据，技能、背包、Shop 升级及缺失材料等所有页签内容都会刷新。

## [1.1.0] - 2026-12-14

### Added
- 新增 `melvor2helper_server.py` 本地服务器：
  - 提供 `melvor2helper.html`
  - `POST /api/update` 自动查找最新 `.sav`，解码并重新生成页面
- Shop 升级页右上角按钮改为「更新存档信息」，点击后读取最新存档并刷新页面。

### Changed
- 更新存档时会清除旧的本地勾选缓存，确保新存档的购买状态生效。
- 「重置为存档进度」行为已被「更新存档信息」取代。

## [1.0.1] - 2026-12-14

### Fixed
- 修复 Shop 升级页中 Woodcutting / Mining / Fishing 基础工具显示未购买的问题。
- 当前存档把基础工具拆成同阶部件购买（AxeHead / PickaxeHead / Reel）；现在会由已购买的同阶部件推导基础工具（如 Steel Axe、Steel Pickaxe、Steel Fishing Rod）为已购买，避免误报缺失。

## [1.0.0] - 2026-12-14

### Added
- 初始化 Melvor2Helper 单文件交互页面。
- 第一个页签「技能与背包」：
  - 全部 25 个技能，分战斗/非战斗两组。
  - 每项显示等级、当前 XP、距下一级所需 XP 和进度条。
  - 背包全部物品表格，支持搜索、按名称/数量排序、按 BankTag 类别筛选。
  - 汇总总等级、GP、Slayer Coins、背包物品种类与总数量。
- 第二个页签「Shop 升级」：
  - 一次性永久升级清单，按购买状态预勾选。
  - 类别筛选、状态筛选、搜索、前置依赖提示。
  - 缺失材料动态汇总，按材料主要获取技能等级排序。
  - 缺失 GP / Slayer Coins 统计。
- 页面显示版本号，存档来源与生成时间。

### Changed
- 原 `shop_upgrade_prototype.py/html` 重命名为 `melvor2helper.py/html`。
- Shop 升级从独立原型整合为 Melvor2Helper 的第二个页签。
