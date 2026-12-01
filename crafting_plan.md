# Crafting 升级路线规划（crafting_plan.py）

> 这份文档补上了本项目原来没有的 **Crafting（制作）** 专项：机制、库存解析、以及一个可直接复算的路线脚本。
> 脚本：`python -I crafting_plan.py --bin save_decoded.bin --target 60`
> 本文所有数字都可以用同一条命令在你最新的存档上重现。

---

## 一、机制（与 Beastcrafting / Smithing 同一条公式）

DLL 反编译结论（`RecipeHealth`）：**一次制作 = `BaseInterval × Steps` 毫秒**，
每完成一个 `BaseInterval` 扣 1 点 RecipeHealth，扣到 0 才出货；出货时给一次 `BaseExperience`，材料只扣一次。

```
制作耗时（秒） = Steps × BaseInterval / 1000
单次经验       = BaseExperience
XP/秒          = BaseExperience ÷ (Steps × BaseInterval / 1000)
```

Crafting 的 `BaseInterval` 绝大多数是 2000ms；`Steps` 从 1（切宝石、皮甲身）到 12（Caribou 身）不等。

### 1.1 一个必须纠正的旧结论

2026-11-29 那次会话里，我曾根据「12,718 次制作 / 30,453,000 ms ≈ 2.39 秒」推断
“每个动作固定 2 秒、Steps 不影响时间”。**这个推断是错的**：

- 那些制作绝大多数是 **1 步配方**（String 3,594 次、Bowstring 1,177、Leather 2,346、Topaz、陷阱…），
  所以按 Steps 加权后平均 Steps 只有 **1.29**，`1.29 × 2s = 2.58s`，与实测 2.39s 完全在一个量级。
- 按「每动作 2s」模型预测总时长 26.2M ms，按「每步 2s」模型预测 33.7M ms，实测 30.45M ms——
  后者超出实测，说明真实模型是 **Steps × BaseInterval**，差额来自区间加成/统计口径。

**结论：算 Crafting 时一定要 `BaseExperience ÷ (Steps × 2s)`，不能按“每件 2 秒”算。**
（多步配方会被严重高估，例如 Chainmail Body 是 8 步 = 16 秒/件。）

---

## 二、数据来源

| 数据 | 来源 |
|---|---|
| 静态配方 | `MelvorBase.json` → `Objects.ArtisanRecipe`（723 条）+ `EntityConfig["MelvorBase:Crafting"].Recipes`（173 条 Crafting） |
| 当前技能/库存 | 解压后的存档 `save_decoded.bin` |

Android/Mac 上沿用 `decode_save.py`（走 `dotnet` 的 `save_decode/`）；
**Windows 上不需要 dotnet**，直接用：

```powershell
.\decode_save_win.ps1                      # 自动找 %APPDATA% 下最新的 .sav
.\decode_save_win.ps1 -Path .\save.rtf     # 或者解游戏内导出的 base64 字符串
```

---

## 三、银行库存解析（本项目已踩过的坑）

每格格式：

```
[int32 数量][bool 占位][bool 锁定][物品 ID 字符串]
```

- **数量写在物品名之前**，且银行有多个标签页、标签页之间有表头。
- 解析必须用「相邻条目能首尾相接」来校验，否则会把统计字典里的数字当成库存；
  再按标签页汇总。
- 本项目的 `decode_save.py::parse_bank()` 与新加的 `crafting_plan.py::parse_bank()` 都实现了这套校验，
  两边在同一份存档上结果一致（2026-12-01 存档：Leather 1,309 / Cowhide 2,182 / RuniteBar 1,051 / Topaz 3,246）。

---

## 四、星光（Astral）配方需要 Astrology 解锁

所有 `Astral*` 配方（`AstralSilverRubyAmulet`、`AstralGoldTopazAmulet`、`AstralSilverTopazAmulet` …）
在 `MelvorBase.json` 里 **没有额外 `Requirements`**，它们靠 **Astrology 星座节点**解锁。
没点出对应节点时，界面里根本不会显示这些配方。

`crafting_plan.py` 默认**排除** `Astral*`；如果以后在 Astrology 里点出来了，加 `--with-astral` 重新跑一遍即可。

---

## 五、示例：2026-12-01 存档（Crafting 57 → 60）

```
python -I crafting_plan.py --bin save_decoded.bin --target 60
```

当前 221,419 XP（Lv57），60 级需要 273,740，还差 **52,321 XP**。

| # | 动作 | 次数 | 单次 XP | 耗时 | 小计 |
|---|---|---|---|---|---|
| 1 | 大型鸟网 `BasicLargeBirdNet`（Lv53：1 桃花心木 + 3 String + 3 Rope + 1 RuniteBar） | 291 | 55 | 2s | 16,005 |
| 2 | 麋鹿皮革 `ElkLeather`（Lv55：1 牛皮 + 2 麋鹿皮 → 2 皮革） | 165 | 42 | 2s | 6,930 |
| 3 | 补 String（1 Flax → 3 String） | 535 | 1 | 2s | 535 |
| 4 | 大型鸟网 | 535 | 55 | 2s | 29,425 |

**合计 1,526 次动作 ≈ 0.85 小时**，到 60 级（274,314 XP）。
消耗：RuniteBar 826、MahoganyLog 826、String 约 2,478（含现做）、Rope 约 2,478、ElkHide 330、Cowhide 165。

> 为什么是它：`BasicLargeBirdNet` 是 **1 步配方**，55 XP / 2 秒 = **27.5 XP/秒**，
> 比多步的护甲（6~9 XP/秒）和银托帕护身符（4.2 XP/秒）高一个数量级。
> 只要 RuniteBar 够，它就是当前等级段最快的。

---

## 六、脚本用法

```bash
python -I crafting_plan.py                          # 默认：当前等级 → +5
python -I crafting_plan.py --target 70              # 指定目标等级
python -I crafting_plan.py --with-astral            # 允许使用星光配方（需 Astrology 已解锁）
python -I crafting_plan.py --bank                   # 打印完整银行
python -I crafting_plan.py --items Leather,RuniteBar # 查指定物品
```

规划逻辑：

1. 只考虑 `Level ≤ 当前等级`、且未被 `Astral` 前缀排除的配方；
2. 对每个配方算 `XP/秒`，并检查库存（缺中间件时按 `PRODUCE` 表现场生产，计入其 XP 与耗时）；
3. 贪心取 `XP/秒` 最高的批次，做完再取下一个，直到达到目标经验；
4. 输出每步的次数、耗时、累计 XP 与对应等级。

---

## 七、注意

- 未计入：装备/工具带/药水/占星/Mastery Guild 的 **经验加成** 与 **间隔缩减**；实际会更快。
- `Products` 里带 `Chance < 1` 的配方按期望产出估算，实际会有波动。
- 库存是快照，每次规划前先 `decode_save_win.ps1`（Windows）或 `decode_save.py save.rtf`（Mac）刷新。
- 切宝石（Topaz/Ruby/Sapphire）也是 1 步配方，但经验低（5/18/10），只在**需要宝石本身**时才做。
