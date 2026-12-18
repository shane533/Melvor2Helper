# Herblore 升级路线（herblore_plan.py）

> 配套脚本：`python -I herblore_plan.py --target 60`
> 数据：`MelvorBase.json` + `save_decoded.bin`（2026-12-01 22:22 存档）
>
> 页面入口：**升级规划 → Herblore**（当前库存路线 / 材料充足参考路线 / 当前已解锁配方）。
> 规划会同时检查 Herblore 等级、`HerbloreItemGained` 累计获得统计与已购买研究（如 `SuperPotionResearch`）。

---

## 一、机制（2026-12-02 更正）

一批（brew）的流程是：

```
Preparing → Heating → Stirring → 连续灌装 N 次（N ≤ MaxBottledCount = 10）
```

- **每一次灌装都给一次 `BaseExperience`**（游戏里显示的数值就是单次灌装的经验），
  并且各消耗 1 套材料、产出配方的 `Products`（15 份）。
- 一批的 XP = `N × BaseExperience`；一批耗时 = `Preparing + Heating + Stirring + N × Bottling`。
- 所以：

```
XP/s = N × BaseExperience ÷ ((Prep + Heat + Stir) + N × Bottling)
N = 10 时，折算到每次灌装：
  每次灌装秒数 = (Prep + Heat + Stir + 10 × Bottling) / 10
```

**存档交叉验证**（2026-12-01 快照）：

| 模型 | 预测 |
|---|---|
| 7,564 次灌装 × `BaseExperience` | 128,624 XP（实际 124,086，差 3.7%） |
| 每批只给一次经验 | 12,862 XP ✗ |
| 每批 `phases + 10×bottling` 的总时长 | 11.9h（实际记录 10.8h，含 2% 准备减免等） |

> 之前那版文档写的「MaxBottledCount 不改变每小时经验」是错的：因为每次灌装都给经验，
> 10 灌就是 10 倍经验，而 Preparing/Heating/Stirring 只付一次时间。已修正。

---

## 二、当前状态（2026-12-01）

- Herblore **124,086 XP → 52 级**，金币 35,642。
- 库存：Mantalyme 4,794、Oxilyme 3,387、Sourweed 6,925、Nomel 6,042、Penril 4,504、
  Slime 43,538、PoisonousStem 15,281、BugDust 4,258、Stardust 1,025、Topaz 3,246、
  EarthRune 6,013、MithrilArrows 631、OakBow 40、EmptyVial 971、AttunedEssence 395、BigBone 548。

---

## 三、52 级可做配方（按 XP/小时）

| 配方 | 等级 | 经验/灌装 | 每次灌装秒数 | XP/小时 | 关键材料 |
|---|---:|---:|---:|---:|---|
| RangedPotionP2A | 45 | 32 | 5.0 | **23,040** | MithrilArrows 4 + CrushedBone |
| PrayerPotionP1A | 35 | 18 | 3.0 | 21,600 | Bone（库存 0） |
| MeleePotionP2B | 45 | 29 | 5.0 | 20,880 | BugDust 3 + CrushedBone |
| CookingPotionP2A | 45 | 25 | 5.0 | 18,000 | Beef 2 + AttunedEssence |
| MagicPotionP2A | 45 | 23 | 5.0 | 16,560 | EarthRune 2 + CrushedBone |
| SlowPotionP1A | 25 | 11 | 3.0 | 13,200 | Slime 1 |
| ResiliencePotionP1A | 25 | 11 | 3.0 | 13,200 | PoisonousStem 2 |

L55 解锁 `SlowPotionP2A`（34 XP / 3.0s = **40,800/h**）；L60 解锁 `PrayerPotionP2A`（62 XP / 3.0s = **74,400/h**）。

---

## 四、推荐路线（52 → 60，约 5.6 小时）

| 阶段 | 配方 | 灌装次数 | XP/小时 | 耗时 |
|---|---|---:|---:|---:|
| 52 | RangedPotionP2A（MithrilArrows 4 + 骨粉） | 157 | 23,040 | 0.22h |
| 52 | RangedPotionP2B（OakBow 1 + 骨粉） | 40 | 23,040 | 0.06h |
| 52–55 | MeleePotionP2B（BugDust 3 + 骨粉） | 1,250 | 20,880 | 1.73h |
| 55–60 | SlowPotionP2A（Slime 2 + 骨粉） | 3,151 | 40,800 | 2.62h |
| — | 现做瓶子（沙→玻璃→瓶子） | 254 批 | — | 0.56h |

**合计 ≈ 5.6 小时**，149,688 XP → 60 级；金币只花约 1,820。

分段：**52→55 约 2.0 小时，55→60 约 2.6 小时**（外加补瓶子 0.6 小时）。

---

## 五、材料（每次灌装 1 套）

| 材料 | 需要 | 现有 | 备注 |
|---|---:|---:|---|
| EmptyVial | ≈6,041 | 971 | 差 5,070 个 = 254 批（2 沙/批 = 10 金，8 秒/批） |
| CrushedBone | ≈4,401 | 0 | BigBone 548 → 磨出 5,480 份，够 |
| MantalymeHerb | 3,151 | 4,794 | 够 |
| Slime | 6,302 | 43,538 | 够 |
| BugDust | 3,750 | 4,258 | 够（MeleeP2B 用 3 个/次） |
| NomelHerb | 1,250 | 6,042 | 够 |
| MithrilArrows | 628 | 631 | 刚好 |
| OakBow | 40 | 40 | 刚好 |

> 瓶子是唯一需要现做的：`1 桶沙（商店 5 金）→ 1 MoltenGlass（2s）`，`2 MoltenGlass → 20 瓶（4s）`。

---

## 六、还能再快

- **CarefulExtractorGloves**（库存 2 件）：+2% XP、Preparing −2%。
- 催化剂：Soot（Heating −4%，1,116）、Seaweed（Stirring −3%，1,462）、SpikemossLeaf（+2% Preservation，2,627）。
- 60 级后换 `PrayerPotionP2A`（62 XP/灌装）：需要 Bone（打怪掉）或 `CrushedBone` 路线；
  有骨头的话 60→70 会快得多。

---

## 七、脚本用法

```bash
python -I herblore_plan.py                 # 当前等级 → +8
python -I herblore_plan.py --target 70
python -I herblore_plan.py --table         # 只看当前等级可做的配方（XP/小时排序）
```

脚本逻辑：读当前 Herblore 等级 + 银行 → 对每个配方算「每次灌装秒数 = (Prep+Heat+Stir+10×Bottling)/10」
→ 按 XP/秒 贪心 → 自动处理瓶子（金币换沙）和骨粉（大骨现磨）→ 输出每段的次数/耗时/累计等级。
