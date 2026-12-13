---
name: sculta-3d
description: 用 Sculta（纯 Rust 无头 CAD 内核，命令行入口 sculta）参数化建 3D 模型并导出 glb/step/stl/3mf/obj/svg。当用户要建 3D 模型、做机械零件、生成可 3D 打印的 STL、给卡通角色或产品做三维原型、要带光照的多视角预览图或三视图工程图、检查模型是否水密、反查已有网格的壁厚与孔位，或明确提到 Sculta 时使用。也适用于按参数批量出图、把多个零件拼成装配体、以及判断模型能否直接打印的场合。
---

# Sculta 3D 建模

Sculta 用文本描述几何，一条命令出模型加渲染图，单次求值 30–80 ms。所以正确姿势是**小步改、频繁看图**，而不是一次写对。

## 开工前确认环境

```bash
sculta --version          # 期望 0.4.6 及以上
```

缺失则安装（WASM 版约 0.8 MB，不需要 Rust 工具链）：

```bash
npm install -g --prefix ~/.local sculta-3d
```

**子命令只有七个**：`eval` `lint` `render` `draw` `spec` `mcp` `version`。
WASM 版**没有 `inspect`**（那是原生版 README 的写法，照抄会报 `unknown subcommand`）。查网格特征改用 `eval --json`，脚本里写 `features(part)`。

## 一个建模回合

```bash
# 1. 写脚本 part.sculta
# 2. 一条命令同时出模型和预览
sculta eval --scene --unit mm --out part.glb --render part.png --view iso --size 900 part.sculta
# 3. Read 那张 png，对照目标
# 4. 改脚本，回到第 2 步
```

用 `--view quad` 一次看四个视角，排查造型问题最省回合。收敛后出正式件，补上工程图和更高分辨率：

```bash
sculta eval --scene --unit mm --out part.glb --render part.png --view iso --size 1200 \
  --draw part.svg part.sculta
```

## 四条硬规则

| 规则 | 不遵守的后果 |
| --- | --- |
| 单位默认**米** | 机械件一定要 `units("mm")` 或 `--unit mm`，否则导入 CAD 小得像灰尘 |
| 注释只能用 `#` | 写 `//` 报 `unexpected character` |
| 多零件必须加 `--scene` | 不加只导出**最后修改的那个**零件 |
| `--strict` 默认开启 | 布尔靠近似解就整体回滚、退出码 3、**不写任何文件** |

退出码：`0` 成功 / `1` 脚本或导出错 / `2` 参数写错 / `3` 水密性检查没过。排查时可临时加 `--no-strict` 先看结果。

## 三个建模技巧

### 1. 有机外形用旋转体

手写 `revolve` 轮廓点会出棱角。用 `scripts/sculta_kit.py` 的 `pchip()` 把少量控制点插成光滑轮廓再喂给 `revolve`：

```python
import sys; sys.path.insert(0, "<skill目录>/scripts")
from sculta_kit import pchip, profile_literal
prof = pchip([(0,0),(3,0.2),(5,2),(5.4,5),(4.6,8),(0,9.4)], 96)
# body = revolve([...], segs=64) | smooth(angle=40)
```

轮廓两端必须收到 `r=0` 才闭合水密。**控制点的 z 不能重复**，重复会让插值除零（`sculta_kit` 内部已强制递增）。

改完模型用 `silhouette_table()` 打印各高度处的体表半径，配件该放多深照着数字填，不要凭感觉。

### 2. 表面花纹用贴片，不要贴球

五官、色块、logo 这类「长在表面上」的东西，用压扁的球去贴会出问题：边缘浮在曲面上，或者整块陷进体内看不见。正解是在体表采样生成薄壳：

```python
from sculta_kit import patch          # 同上，先把 scripts/ 加进 sys.path
eye = patch(cx=1.9, cz=17.3, aw=1.2, ah=1.4, d=0.06, prof=prof)
# sheet([...], t=0.06, closed=false)
```

要点：

- `d` 是外扩量，**层叠时逐层加 0.03–0.08**（黑边 0.04 → 眼白 0.07 → 虹膜 0.17 → 瞳孔 0.24），否则共面闪烁。
- `minw` 太小会在椭圆收口处自交，报 `self-intersecting surface`。小贴片给 0.10。
- `m` 决定边界圆润度，20 以下看得出多边形，31 以上才够平滑。
- 贴片只适用于凸面（同一个 x、z 只有一个 y）。

### 3. 装配体不是实体

每个零件独立建成一块、靠位置穿插拼起来，比布尔合并更快也更不容易出错。代价是 `lint` 会报一堆 `Intersecting`：

```json
{"clean":false,"contacts":[{"a":"armR","b":"body","kind":"Intersecting"}]}
```

**装配体的 Intersecting 是正常的**，渲染和导入三维软件都没问题。但直接 3D 打印会被切片软件当成 N 个独立壳体——要打印得再做布尔合并，并且接受布尔让局部几何变糙。

判断能不能打印看主体零件自己的字段，不是看 lint 的 `clean`：`watertight:true` 且 `non_manifold_edges:0`。

## 迭代纪律

- **一次只改一类问题**。轮廓、配件位置、材质混着改，看不出是谁的功劳。
- **先定轮廓再看细节**。轮廓不对时修五官都是白费，先把高宽比、最大直径、腰部位置调对。
- **用数字校验观感**。`features()` 给的 `size` / `sym` / `wall_min` 比眼睛准。
- 造型类需求通常 5–9 轮才收敛，不算多，每轮几十毫秒。

实测语义和边界情况见 `references/verified-behaviour.md`；做角色、玩具这类有机造型的完整流程与实际参数见 `references/organic-workflow.md`。

## 交付

| 文件 | 用 `--out` 后缀 |
| --- | --- |
| `.glb` | 通用三维格式，网页、Three.js、Blender 都能开 |
| `.step` | 给 CAD（FreeCAD、SolidWorks） |
| `.stl` | 给 3D 打印 |
| `.3mf` | 带单位信息，切片软件的首选 |
| `.svg` | 三视图工程图，带尺寸标注 |
| `.png` | 用 `--render` 出，配合 `--view quad\|iso\|front\|top` |

`.glb` 在 macOS 上双击打不开（Quick Look 不支持它），最省事的是网页查看器：`gltf-viewer.donmccurdy.com` 或 `sandbox.babylonjs.com`，把文件拖进窗口即可；要分析节点结构用 `gltf.report`。

脚本本身也值得交付。参数化生成器（Python 产出 `.sculta`）比裸 `.sculta` 有用得多，用户改个常量就能重出，注释里写清每个常量控制什么。
