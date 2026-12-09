# Cooking 升级路线（Melvor Idle 2）

数据：`MelvorBase.json`（`Objects.CookingRecipe` 77 个菜谱）  
机制：反编译 `CookingActionComponent` + 存档交叉验证  
当前存档：Shane，Cooking **71 级**，XP **847,421**（2026-12-08）

配套脚本：`cooking_plan.py`

## 1. 机制（与钓鱼/挖矿不同）

- 每次动作固定 `BaseInterval`（当前全部 **3 秒**）。
- **XP 只在成功时结算**：`BaseExperience × SuccessChance`。
- 成功率：

  ```
  SuccessChance = clamp((69 + Proficiency) / (69 + Difficulty), 0, 1)
  Proficiency   = Cooking 等级 + Σ FlatProficiency
  ```

- `PreservationChance` 只影响材料消耗，不影响 XP；期望材料消耗 = 数量 × (1 - Preservation)。
- `XP/小时 = BaseExperience × SuccessChance × 3600 / (Interval/1000)`。

## 2. 当前装备与加成

脚本从存档读取并自动推荐：

| 槽位 | 当前 | 建议（背包可用） | 效果 |
|---|---|---|---|
| CookingHelmet | ChefsHat | — | FlatProficiency +10，Preservation +1% |
| CookingGloves | 空 | **RabbitOvenMitts ×1431** | Basic/Intermediate/Advanced FlatProficiency +30 |
| CookingPotion | 空 | **CookingPotionP1A ×12068** | BasicRecipes FlatProficiency +15 |
| Cookstation | Copper/Iron/Steel/Mithril/Adamant/Rune 全买 | — | 合计 FlatProficiency +75；Preservation +10% |
| 宠物 | P | — | FlatProficiency +5 |

合计（脚本自动计入）：

- 全局：+90 Proficiency，+11% Preservation。
- Basic：+135（+30 Rabbit +15 P1A）。
- Intermediate / Advanced：+120（+30 Rabbit）。

> 商店 `CookingItemsMaterials` 转换（Bread / SweetDough / SoupBase / SushiBase / CakeBase / Cheese / BasicDough）需要 Cooking MasteryGuild **SkilledChef（20%）**。脚本默认假设已解锁；未解锁时用 `--no-shop`，ApplePancake 会从约 156k 降到约 88k XP/h。

## 3. 当前库存最快路线（贪心，约 19.5h → 80 级）

`cooking_plan.py` 默认输出（`--min-rate 15000`）：

| 等级段 | 做法 | 次数 | XP | XP/小时 | 耗时 |
|---|---|---:|---:|---:|---:|
| 71 | Lasagna | 1 | 172 | 206,448 | 3 秒 |
| 71–73 | ApplePancake | 1,211 | 158,378 | 156,940 | 1.0h |
| 73 | LobsterSandwich | 2 | 242 | 145,108 | 6 秒 |
| 73 | BananaPancake | 557 | 51,244 | 110,400 | 28 分 |
| 73 | SeaBreamSoup | 459 | 38,148 | 99,734 | 23 分 |
| 73–74 | ReliefRationsVeggie | 89 | 7,120 | 96,000 | 4 分 |
| 74–75 | CodSushi | 2,246 | 172,261 | 92,036 | 1.9h |
| 75–76 | SeaBass | 909 | 61,481 | 81,164 | 46 分 |
| 76 | LionfishSoup | 228 | 22,803 | 120,014 | 11 分 |
| 76 | SeaBass | 1,082 | 73,445 | 81,455 | 54 分 |
| 76–77 | ReliefRationsMeat | 239 | 47,735 | 48,462 | 59 分 |
| 77 | Lionfish | 1,823 | 98,184 | 64,630 | 1.5h |
| 77 | StripedMullet | 492 | 24,397 | 59,506 | 25 分 |
| 77–78 | Cod | 627 | 26,183 | 50,110 | 31 分 |
| 78–79 | GlowingJellyfish | 3,668 | 262,445 | 85,860 | 3.1h |
| 79 | Cod | 597 | 25,107 | 50,467 | 30 分 |
| 79 | Lobster | 1,403 | 54,717 | 46,800 | 1.2h |
| 79 | ReliefRationsMeat | 48 | 9,710 | 44,473 | 13 分 |
| 79–80 | Glowfin | 4,329 | 95,238 | 26,400 | 3.6h |
| 80 | Trout / Perch / MoonlightMinnow | 2,118 | 30,947 | 16,800–25,200 | 1.6h |

合计约 **126 万 XP / 19.5 小时，71 → 80 级**。

> 贪心说明：脚本会把洋葱先用在高 XP/h 的 SeaBreamSoup（82.5 XP/洋葱）；手动最优是把洋葱留给 **76 级 LionfishSoup**（100 XP/洋葱），约多 8k XP。两种都可以。

## 4. 当前库存的关键菜

- **ApplePancake**：2,172 Apple + 6,841 Honey + 1,531 Milk；商店 SweetDough（水/面粉/奶/蛋/糖）→ 约 **156k XP/h**，可做 ~1,211 次。
- **BananaPancake**：剩余 Milk + 2,581 Banana + Honey → 约 110k XP/h。
- **CodSushi**：SushiBase 537 库存 + 1,462 商店（Grain + Seaweed）；RawCod 3,089 → 约 91k XP/h。
- **SeaBass / Lionfish / Cod / Lobster / GlowingJellyfish**：直接煮鱼，约 46–86k XP/h。
- **LionfishSoup**：SoupBase 商店（水 + 洋葱 + 大蒜）；洋葱只有 614 个，优先留给 LionfishSoup。
- **GlowingSushi**：78 级，SushiBase 商店 + RawGlowingJellyfish 3,265 → 约 141k XP/h（脚本在 78 级自动使用）。
- **ReliefRationsMeat**：现有 Beef/Chicken/BeefSandwich/ChickenSandwich；Chicken 只有 121，先做 24 份，剩下靠 RawChicken 现煮。

## 5. 库存用完后（80 → 99）

库存高 XP 菜大约到 80–81 级。后面是**原料瓶颈**，最快可再生路线大致如下（按基础钓鱼率，装备/鱼饵会更快）：

| 阶段 | 做法 | 关键原料 | 约 XP/h |
|---|---|---|---:|
| 76–87 | LionfishSoup | 钓 Lionfish 216/h + 商店 SoupBase（洋葱够时） | ~18k |
| 81–87 | GlowingSushi / CodSushi | 钓 GlowingJellyfish 120/h 或 Cod 180/h + 商店 SushiBase | 12–13k |
| 87–92 | TunaSandwich | 钓 Tuna 169/h + 商店 Bread + 自种 Lettuce/Tomato | 最高 ~26k |
| 88+ | TunaSharkSushi | 钓 Tuna + Shark，商店 SushiBase | ~15.5k |
| 93 | GlowingSquid 库存 3,014 | 直接煮 | 约 23 万 XP 一次 |
| 95 | GiantEel 库存 1,949 | 直接煮 | 约 23 万 XP 一次 |
| 97 / 98 | MantaRay / Whale | 钓鱼率低，综合只有 5–11k | — |

想显著更快，需要：

- **Farming 75 → PumpkinPie**（350 XP/次，但南瓜产量是瓶颈）；
- **Farming 80 → GlowingSoup**（486 XP/次，需要 Cabbage + 3 种鱼）；
- **Hunting 87 → GriffinSteak**（275 XP/次，需要 Griffin）。

这些菜本身 XP/h 很高，但原料产出速度通常比直接钓鱼更慢，是否值得取决于你已有的农场/牧场规模。

## 6. 用法

```bash
# 1) 先确保 save_decoded.bin 是最新的
#    macOS: python3 -I decode_save.py <导出的 save.rtf>
#    Windows: .\decode_save_win.ps1

# 2) 规划
python3 -I cooking_plan.py
python3 -I cooking_plan.py --target 99 --min-rate 15000
python3 -I cooking_plan.py --no-shop          # 不用商店转换，自己煮基底
python3 -I cooking_plan.py --no-buy-water     # 不买水
python3 -I cooking_plan.py --all              # 打印全部可用菜谱
```

脚本会从存档读取：

- Cooking 等级 / XP
- Cooking 工具带（ChefsHat、RabbitOvenMitts 等）
- 已购 Cookstation
- 宠物 P
- 占星 Vale 节点
- 银行库存

并自动推荐背包里可用的 CookingGloves / CookingPotion。

## 7. 注意

- 以上是**当前库存**的贪心路线；库存用完后需要换成可再生路线（第 5 节）。
- 商店转换需要 SkilledChef；未解锁时 `--no-shop`，ApplePancake 约 88k XP/h（自己煮 SweetDough）。
- 水按 5 GP/桶购买；如果 `--no-buy-water`，SweetDough / SoupBase / Bread / CakeBase 会受库存水限制。
- 低 XP 鱼（Mackerel 13k、Sardine 12k、Perch/Moonlight 16.8k）只有在补最后一点等级时才值得煮；默认 `--min-rate 15000` 会跳过它们。
- 药水按“长期收益 × 剂量”自动选择；P1A 只对 BasicRecipes 生效，Intermediate/Advanced 菜谱不吃这个加成。
