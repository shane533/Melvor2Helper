# Beastcrafting 当前 53 → 99 升级规划

数据：`MelvorBase.json`（`EntityConfig["MelvorBase:Beastcrafting"]` 145 条）+ 当前存档
当前：Beastcrafting **53 级**，XP **142,364**
目标：**99 级**（13,034,427 XP），还需约 **12,892,063 XP**

配套脚本：`beastcrafting_plan.py`（综合最优优先；同时供给页面「升级规划 → Beastcrafting」）

```bash
python3 -I beastcrafting_plan.py --bin save_decoded.bin
```

## 口径

- 与 Crafting / Fletching / Runecrafting 相同：先按「材料获取 + 制作」计算综合最优，再评估库存加速。
- 制作时间 = `Steps × BaseInterval`。
- 材料获取时间由 `crafting_integrated.py` 递归解析，覆盖 Hunting / Ranching / Smithing / Crafting / Artisan 配方等。
- 未计装备、药水、占星、Mastery Guild 加成；任务专属狩猎动物已排除。
- 当前 Hunting 等级限制了高阶动物材料，因此高阶配方中只有材料可获取者会进入综合路线。

## 综合最优路线

| 等级段 | 配方 | 次数 | 基础 XP/h | 材料准备/次 | 综合 XP/h | 耗时 |
|---|---|---:|---:|---:|---:|---:|
| 53–54 | BlackFangCamoHat | 114 | 18,000 | 50.3s | 4,135 | 2.1h |
| 54–55 | HarpyBow | 99 | 23,850 | 111.6s | 4,222 | 3.7h |
| 55–57 | BlackFangCamoLegs | 276 | 19,950 | 80.5s | 4,582 | 8.0h |
| 57–58 | BlackFangDagger | 110 | 25,733 | 106.6s | 5,199 | 4.1h |
| 58–59 | BlackFangClaws | 76 | 26,486 | 170.7s | 5,229 | 4.5h |
| 59–65 | BlackFangMallet | 468 | 27,221 | 234.8s | 5,316 | 37.9h |
| 65–67 | BeastslayerHelmetII | 558 | 35,200 | 95.4s | 5,588 | 17.6h |
| 67–69 | BeastslayerBottomsII | 426 | 33,840 | 143.9s | 5,838 | 20.6h |
| 69–99 | BeastslayerBodyII | 32,629 | 34,985 | 192.4s | 5,896 | 2,097.4h |
| **合计** | | | | | | **约 2,195.9h** |

## 库存加速候选（按预计省时排序）

| 配方 | 解锁 | 库存可做 | 库存 XP/h | 综合 XP/h | 预计省时 |
|---|---:|---:|---:|---:|---:|
| SpiderSilkTrappingSatchel | 51 | 180 | 18,267 | 4,136 | 4.61h |
| DragonboneOffhandGlaive | 53 | 48 | 18,150 | 4,136 | 1.08h |
| WolfFangKnife | 48 | 164 | 12,800 | 4,136 | 0.86h |
| IronsteelFoodPouch | 56 | 42 | 17,200 | 4,582 | 0.29h |
| SkullsStaff | 58 | 3 | 26,057 | 5,229 | 0.21h |
| SkullsWand | 57 | 3 | 25,705 | 5,200 | 0.19h |

> 库存加速项只列出「直接用现有库存做」时单次 XP/h 高于当前综合最优的配方；不会为了清库存而做低效配方。
