# Changelog

Melvor2Helper 使用 Semantic Versioning：`Major.Minor.Patch`。

- **Patch**：bug 修复、小优化
- **Minor**：功能更新
- **Major**：仅在用户显式要求时增加

## [Unreleased]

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
