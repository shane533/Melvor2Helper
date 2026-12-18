# Melvor Idle 2 · Agility 升级路线

> 数据：2026-12-09 22:28 的存档（`save_decoded.bin`）+ `MelvorBase.json`（38 个 course / 61 条 path / 370 个 obstacle）。
> 生成：`python -I agility_plan.py --bin save_decoded.bin`

## 一、机制（反编译 `GamesByMalcs.Melvor2.dll` 确认）

Melvor 2 的 Agility 不是「10 格障碍赛道」，而是 **course → path → obstacle** 三层：

* 每个 course 有 1~2 条 path（Simple / Advanced），path 是 N 个 obstacle 的固定序列。
* 计时器每 `Obstacle.BaseInterval` 毫秒结算一个 obstacle（`ActiveAgilityCoursePath.AttemptObstacle`）。
* **经验只在走完整条 path 时结算一次**（`OnPathCompletion → AddStatsXp(Stats.Experience)`），
  数值 = `path.BaseExperience`；中途失败一分不给。
* 失败（`OnObstacleFailed`）：
  * `RepeatFailedObstacleChance` 命中 → 重试**当前** obstacle；
  * 否则 `CurrentObstacleIndex = 0` 并重新 `Start()`，**整条 path 从头再来**（Arena 还会再扣一次入场券）。
* 单个 obstacle 成功率（`ActiveAgilityObstacle.GetSuccessChance`）：

  | 情况 | 成功率 |
  |---|---|
  | 已建 shortcut | 1.0 |
  | `IsTrap` | `clamp(0.8 + 加成, 0, 0.95)` |
  | `Technique == null` | 0.6 |
  | 否则 `d = Difficulty - TechniqueLevel + 1` | `d ≤ 0 → 1.0`；`d > 0 → clamp(0.95^(d/2), 0, 1)` |

* 技术等级（`AgilityTechniqueExperienceTable`，上限 40）：

  `XP(L) = floor( (1/6)·((L²−L) + 600·(2^(L/3.25) − 2^(4/13))) / (2^(4/13) − 1) )`

  每完成一条 path，path 里出现的每种 technique 都得分：占比最高的（Primary）拿满
  `BaseTechniqueExperience`，其余 ×0.25。
* 期望一圈耗时（含失败重来，`E_i = t_i + (1−s_i)[(1−r_i)E_0 + r_i E_i] + s_i E_{i+1}`）：

  `E = a_0 / (1 − b_0)`，其中 `a_i = (t_i + s_i·a_{i+1}) / (1 − (1−s_i)r_i)`、`b_i` 同理。

  → **XP/小时 = BaseExperience / E × 3600**。成功率的乘积才是有效产出：一条成功率 85% 的 8 障碍 path，
  实际每小时只跑出理论值的 ~85%（失败即从头再来）。

## 二、当前存档状态（2026-12-16）

| 项目 | 数值 |
|---|---|
| Agility | **77 级 / 1,553,436 XP**（距 99 级约 11.48M） |
| 当前动作 | 以最新存档为准 |
| 技术等级 | 以 Melvor2Helper「升级规划 → Agility」实时读取为准 |

技术等级是隐藏门槛：obstacle difficulty ≤ 对应 technique 等级时成功率为 100%，否则按 `0.95^(d/2)` 掉。
Jumping / Rappelling 等级低，是后面高级 path 的主要短板。

## 三、当前可选项（Agility 64，只算已开放训练场）

| 名次 | Course / Path | XP/圈 | 一圈期望 | 成功率 | XP/小时 |
|---|---|---:|---:|---:|---:|
| 1 | **Evade3 / Advanced** | 238 | 32.9s | 90.2% | **26,010** |
| 2 | Evade3 / Simple | 244 | 34.0s | 90.2% | 25,869 |
| 3 | Balance1 / Simple | 74 | 12.0s | 100% | 22,200 |
| 4 | Climb5 / Simple | 185 | 33.0s | 100% | 20,182 |
| 5 | Jump3 / Simple | 91 | 21.0s | 100% | 15,600 |
| 6 | Evade2 / Simple | 74 | 19.0s | 100% | 14,021 |
| 7 | Climb4 / Simple | 55 | 20.0s | 100% | 9,900 |

**结论：你现在挂的 Evade 3 Advanced 就是当前最优**（26.0k XP/h，同时 27.9k 技术 XP/h 喂 Evading）。
Balance 1 单圈只 12s、100% 成功，但 XP/圈太低；Climb 5 虽然 100% 成功，隔 33s 才给 185 XP，效率不如 Evade 3。

## 四、64 → 99 最快路线

按「每小时重算一次最优 path，技术等级随训练成长」模拟：

| 等级段 | Course / Path | XP/小时 | 本段经验 | 耗时 |
|---|---|---:|---:|---:|
| 64–70 | Evade3 / Advanced | 26.0k → 27.6k | 301,705 | 10.9 小时 |
| 70–75 | Climb6 / Simple | 30.6k → 34.1k | 472,793 | 13.8 小时 |
| 75–80 | Balance2 / Simple | 36,990 | 775,647 | 21.0 小时 |
| 80–87 | Evade4 / Simple | 40.2k → 41.1k | 1,986,226 | 2.0 天 |
| 87–93 | Balance3 / Advanced | 47,845 | 3,223,335 | 2.8 天 |
| 93–94 | Evade5 / Simple | 47,931 | 748,985 | 15.6 小时 |
| 94–99 | Balance4 / Simple | 48,164 | 5,089,816 | 4.4 天 |

**合计约 283 小时（11.8 天）**，结束时 Climbing 38 / Evading 40 / Balancing 40 / Jumping 23 / Rappelling 1。

关键跳变点：

* **70 级**：Climb 6 Simple（449 XP / 53s，Climbing 28→35 期间成功率从 86% 涨到 100%）超过 Evade 3。
* **75 级**：Balance 2 Simple 是全程性价比拐点——40s 一圈、Balancing 20 就已经 100% 成功、411 XP/圈 → 稳定 37.0k。
* **80 / 87 / 94 级**：Evade 4 → Balance 3 Advanced（62s 给 824）→ Balance 4 Simple（66s 给 883），
  直到 99。
* 93 → 94 之间用 Evade 5 Simple 垫一下（47.9k），因为 Balance 4 要 94 级。

## 五、解锁后可以更快（未计入主路线）

| 路线 | 前置 | 当前技术等级下 | 说明 |
|---|---|---:|---|
| **Sinew Chasm**（Sunken Tower） | MQ17 第 3 步 | **31,772 XP/h** | 6 个全 trap 障碍（每个 0.8），40s 一圈 800 XP；**当前比 Evade 3 高 22%**，但 6 连 trap 的整圈成功率只有 26%，每次失败 171 伤害，且不给技术 XP |
| Balance 2 Advanced | 75 级 | 26,683 | 有 Evading/Jumping 障碍，技术等级不够时反而更慢 |
| Rappell 1 Simple | 70 级 | 28,547 | 153 XP / 19.3s，Rappelling 太低只有 79% 成功率 |
| Climb 7 / Jump 5–6 | 90 / 85+ 级 | 15k~38k | 需要 Climbing/Jumping 先练到 35+ 才比 Balance 系高 |
| Arena 1–4 | ArenaEntryTicket（5/10/20/25 张） | 2.9k~16.7k | 给 ArenaRewardToken 而不是效率；失败还会再扣券 |
| Night Sprints | 占星 `KoMajor4` | 3.8k~16.7k | 需要去解锁占星星座 |
| Unique Trails（Ashen/Dense/Torag） | 对应 ItemStatistic + 60/80/85 级 | 2k~15k | 需要特殊道具，效率不占优 |

> 如果 MQ17 已推进到「Sunken Tower」开放，**64–70 段直接刷 Sinew Chasm** 更划算（省约 2 小时），
> 但要注意它是纯 trap、整圈成功率 26%、每失败 171 伤害，挂机前确认自动进食阈值。

## 六、注意

* 失败伤害：Evade 3 每次 171、Climb 6 / Balance 系 195~207、Climb 7 / Balance 4 283。当前 HP 620
  （30% 自动进食 = 186）单次失败不会死，但**连续失败**要留意；高级 course 建议常备食物。
* `DifficultyMetBonuses`（障碍 Difficulty ≤ 对应技术等级时生效）已计入：
  - Climbing：`RepeatFailedObstacleChance +20%`
  - Jumping：`FlatObstacleRewardQuantity +1`（按当前 path 的 Mark 概率折算）
  - Evading：当前 Evading 障碍 interval −8%
  - Balancing：Trap 障碍成功率 +15%（上限 0.95）
  - Rappelling：当前 Rappelling 障碍 +10% 概率跳过（跳过不计耗时/失败）
* 仍未建模：shortcut（要材料）、Agility Marks 商店 / 占星 / 宠物的全局加成。
* Agility Mark 的 path 掉落由 `path_mark_products` / `mark_stats` 计算（完成整圈才结算，含 Jumping 奖励数量加成）；
  商店、占星、宠物等全局加成仍未计入。
* 技术等级上限 40：高难度 course（Climb 7、Arena 4、Midnight Escape 的 difficulty 41）在 40 级时
  仍有 2~24% 失败率，不是「练满就 100%」。

## 七、Agility Mark 刷取规划

Melvor2Helper 的「升级规划 → Agility」现在有两个子规划：

1. **快速升级**：以 Agility 升级速度为目标，计算当前 → 99 最优 path 路线。
2. **Agility Mark 刷取**：以期望 Agility Marks/h 为目标，列出当前可进入训练场的路径榜。

Agility Mark 口径：

- 完成整条 path 时结算：`每圈期望 Marks = Σ(数量 × 概率)`。
- 失败重来的一圈不产出；`期望 Marks/h = 每圈期望 × 完成圈数/h`。
- 榜单包含：期望 Marks/h、每圈期望、单圈掉落、单圈耗时、整圈完成率、Agility XP/h。
- 只统计当前 Agility 等级可进入的训练场路径；Arena / Unique Trails / Night Sprints / 任务地点默认未计入。
- 商店、占星、宠物等全局加成未计入。

脚本中对应 `agility_plan.path_mark_products()` / `agility_plan.mark_stats()`，
页面由 `melvor2helper.py::build_agility_plan()` 生成。

## 八、复现

```powershell
.\decode_save_win.ps1                      # 解出最新 save_decoded.bin
python -I agility_plan.py                  # 当前状态 + 可选项排名 + 64→99 路线
python -I agility_plan.py --top 15         # 多看几条
python -I agility_plan.py --all            # 假设任务/占星/券类地点全开（含 Sinew Chasm）
python -I agility_plan.py --target 80      # 只排到 80 级
```
