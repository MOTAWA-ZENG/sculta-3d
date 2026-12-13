# 实测语义与边界

以下都是在本机（sculta 0.4.6 WASM, macOS arm64）实际跑过验证的行为，不是文档抄录。`sculta spec` 给的是语法清单，这里补的是语法清单不写、但会踩坑的部分。

## 几何原语

| 表达式 | 实测行为 |
| --- | --- |
| `box(sx,sy,sz)` | 以原点为中心，bbox 为 `±s/2` |
| `sphere(r)` | 半径 r，原点为中心 |
| `cyl(r,h)` | 轴沿 z，以原点为中心（z 方向 `±h/2`） |
| `cone(r0,r1,h)` | 轴沿 z，以原点为中心；`r0` 在 `z=-h/2` 端，`r1` 在 `z=+h/2` 端 |
| `revolve([(r,z),...], segs=N)` | 绕 z 轴旋转；轮廓两端取 `r=0` 才得到闭合实体 |

## 变换

`scale(sx,sy,sz)` 以**原点**为基准。`sphere(1) | scale(3,1,2)` 得到 bbox `6×2×4`。

`rot` 是绕轴的欧拉角，实测映射：

| 写法 | +z 轴被转到 |
| --- | --- |
| `rot(90,0,0)` | `+y` |
| `rot(0,90,0)` | `+x` |
| `rot(0,deg,0)` | `(sin deg, 0, cos deg)`，可据此手算肢体末端坐标 |

链式顺序是从左到右：`sphere(1) | scale(...) | rot(...) | move(...)` 先缩放再旋转再平移。

## 贴片 `sheet`

```sculta
sheet([[(x,y,z),...], [...]], t=0.06, closed=false)
```

- 输入是**二维点阵**（外层行、内层列），相邻行之间生成四边面，再加厚度 `t` 变成薄壳。
- 结果水密（`WT=ok`），顶点数 = 2 × 点数。
- 网格密度不会被简化，21×21 的点阵就是 882 顶点。
- **收口处会自交**：当某一行的点几乎重合而壳体仍有厚度时，strict 会报 `self-intersecting surface on result` 并回滚。给最小宽度兜底即可。
- 贴片本身不含曲面信息，所以必须**逐点算在体表上**——这就是 `sculta_kit.patch()` 干的事。

## 布尔与水密

- `--strict` 是默认值。布尔运算若只能给出近似解，整个求值回滚：退出码 3、**不写出任何文件**、报 `SCULTA_BOOLEAN_APPROXIMATE`。
- 加 `--no-strict` 可以先拿到结果做诊断。
- 单个零件绕自身轴旋转得到的 `revolve` 结果天然水密；`union` 多个零件后通常也是水密，但这次没用布尔，全部靠装配体堆叠。

## 观测

```bash
sculta eval --json part.sculta     # 每个零件的几何体检
sculta lint --json part.sculta     # 几何规范检查 + 装配接触图
```

`eval --json` 的 `parts.<名>` 里可用字段：

```
verts faces tris euler genus watertight consistent_winding
non_manifold_edges non_manifold_verts boundary_edges
degenerate_faces nan_verts components
signed_volume volume surface_area bbox_min bbox_max size tags
```

`genus` 对得上有几个通孔（法兰示例 5 个孔 → `genus:5`）。

`lint` 的 `contacts[].kind` 取值：`Intersecting`（穿插）、`Contact`（贴合）、`NearGap`（近间隙）、`Disjoint`（分离）。

**装配体必然出 Intersecting**，不代表模型有问题。判断实体健康看单个零件的 `watertight` 和 `non_manifold_edges`。

## 输入输出

- 脚本可以从 stdin 读：`echo 'box(10,10,10)' | sculta eval -`
- `--out` 的后缀决定格式，不需要额外参数。
- 不传 `--scene` 时**只导出最后修改的那个零件**——这是最容易漏的一条。

## 其他命令

```bash
sculta spec                        # ~485 token 的完整语法，忘了就查
sculta spec --topic curves         # 也有 deform / uv / remesh / scene
sculta mcp                         # stdio MCP 服务，4 个工具 eval/inspect/tx/export
```

`spec --topic` 是查曲线、UV、重网格这些冷门能力的入口，比翻源码快。
