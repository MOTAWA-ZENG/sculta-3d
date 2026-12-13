# sculta-3d

一个 AI Agent 技能包：让 Agent 用 **Sculta** 参数化建 3D 模型，导出 GLB / STEP / STL / 3MF / SVG。

> An agent skill for parametric 3D modeling with Sculta — a pure-Rust headless CAD kernel.

本仓库**只含建模知识与辅助脚本，不含二进制**。用之前必须先配好 `sculta` 命令。

---

## 1. 配置 sculta 二进制（必做）

三种方式任选一种。**验证步骤别跳过**，这是最常见的失败点。

### 方式 A：npm（推荐，跨平台免编译）

```bash
npm install -g --prefix ~/.local sculta-3d
```

**`--prefix ~/.local` 不能省。** 不加会装进 npm 的系统全局目录，而那个目录在容器、沙箱以及不少 macOS 配置下都不在 `PATH` 里，命令会「装成功了但找不到」。

装完把 `~/.local/bin` 加进 PATH：

```bash
# macOS / Linux + zsh
grep -q 'HOME/.local/bin' ~/.zshrc 2>/dev/null \
  || echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc
source ~/.zshrc
```

用 bash 的把 `~/.zshrc` 换成 `~/.bashrc`。Windows 用户建议直接用 WSL，或改走方式 B。

**验证——两条都要跑：**

```bash
sculta --version     # 期望类似：sculta 0.4.6 (WASM)
which sculta         # 期望：/Users/<你>/.local/bin/sculta
```

只看 `--version` 不够。机器上可能有多个副本（比如之前装错过位置），`which` 才能确认 Agent 实际会调用哪一个。

### 方式 B：预编译静态二进制

上游仓库：<https://github.com/wrong-nebula/sculta>

> 该仓库自 v0.4.6 起已改名为 **forma**，`wrong-nebula/sculta` 会自动跳转到 `wrong-nebula/forma`。**发布包和可执行文件都以 `forma` 命名，不再是 `sculta`。**

到 [Releases](https://github.com/wrong-nebula/sculta/releases) 下载对应平台的产物：

| 目标平台 | 文件名特征 |
| --- | --- |
| Linux x86_64 | `*-linux-x86_64-musl.tar.gz` |
| Linux aarch64 / ARM64 | `*-linux-aarch64-musl.tar.gz` |
| 免安装离线包 | `*-sandbox-linux-*.zip`（CLI + Python 封装 + SKILL，无网络环境用这个） |

```bash
tar xzf forma-linux-x86_64-musl.tar.gz
chmod +x forma
mkdir -p ~/.local/bin && mv forma ~/.local/bin/
```

**关键一步：** 由于可执行文件叫 `forma`，而本技能调的是 `sculta`，必须建软链，否则一切命令都会报 `command not found`：

```bash
ln -sf ~/.local/bin/forma ~/.local/bin/sculta
sculta --version
```

musl 静态构建不依赖系统 glibc，Alpine 和精简容器里也能直接跑。

### 方式 C：从源码编译（原生版）

```bash
git clone https://github.com/wrong-nebula/sculta.git
cd sculta
cargo build --release
mkdir -p ~/.local/bin
cp target/release/sculta ~/.local/bin/   # 若产物叫 forma，同样按方式 B 建软链
```

需要 Rust 1.75 以上。原生版启动更快，且**多一个 `sculta inspect` 子命令**（WASM 版没有）。

### 三种方式对比

| | npm (WASM) | 预编译 (musl) | 源码 (原生) |
| --- | --- | --- | --- |
| 安装耗时 | 几秒 | 下载约 1.4 MB | 编译几分钟 |
| 前置依赖 | Node ≥ 18 | 无 | Rust 工具链 |
| `sculta inspect` | ✗ | ✓ | ✓ |
| `eval` / `lint` / `render` / `draw` / `spec` / `mcp` | ✓ | ✓ | ✓ |

本技能包全部按 **WASM 版**实测写成，不依赖 `inspect`，所以**方式 A 足够**。

---

## 2. 安装这个技能

```bash
git clone https://github.com/MOTAWA-ZENG/sculta-3d.git
cp -r sculta-3d ~/<你的 Agent 工作区>/skills/
```

目录名必须是 `sculta-3d`，与 `SKILL.md` frontmatter 里的 `name` 一致。改了名或放错位置不会被加载，也不会报错——只是静默不生效。

---

## 3. 自检

```bash
cd sculta-3d
python3 scripts/sculta_kit.py --selftest
```

会真的调用一次 `sculta` 建个测试模型。期望输出：

```
ok  lint: {"clean":false,"contacts":[{"a":"body","b":"limb","kind":"Intersecting","min_distance":0}]}
ok  eval: OK [34.06ms] parts=3 unit=cm
轮廓半径表:
  z=  1.00  r= 4.44
  z=  3.00  r= 5.22
  ...
```

耗时那行每次不一样（几十毫秒量级），看到 `ok` 和 `parts=3` 就算通过。

`lint` 里的 `clean:false` 和 `Intersecting` 是**正常的**——装配体本来就会互相穿插，判断实体健康看单个零件的 `watertight`。

---

## 4. 怎么用

装好后直接用自然语言提需求即可，例如：

- 「用 sculta 建一个 M6 六角螺栓，长 20 mm」
- 「给这个角色做个三维原型，导出能打印的 STL」
- 「把这个零件改成 3 个孔、孔径 5 mm」

技能会自动接管建模、渲染预览、迭代修改、导出这一整套流程。

---

## 目录结构

```
sculta-3d/
├── SKILL.md                      技能入口：流程、硬规则、三个建模技巧
├── scripts/
│   └── sculta_kit.py             计算库：轮廓插值 / 曲面贴片 / 球头胶囊
└── references/
    ├── verified-behaviour.md     实测语义与边界（非文档抄录）
    └── organic-workflow.md       有机造型完整流程与实参
```

`sculta_kit.py` 可以当库用，三个函数解决三类问题：

| 函数 | 解决什么 |
| --- | --- |
| `pchip(ctrl, n)` | 手写 revolve 轮廓点会出棱角，插值后变光滑 |
| `patch(...)` | 五官/色块贴不上曲面，改为在体表采样生成薄壳 |
| `capsule_profile(L, r)` | 平切的胶囊端头看着像木板，改成球冠 |

```python
import sys; sys.path.insert(0, "sculta-3d/scripts")
from sculta_kit import pchip, profile_literal, patch, capsule_profile, mat
```

---

## 依赖

- **sculta CLI**（必需）——见第 1 节
- **Python 3.8+**（可选，仅 `sculta_kit.py` 用到，只用标准库，无需 pip install）

---

## 已知局限

- **没有雕刻能力。** 这是 CAD 内核，做不了毛发、布料褶皱、精细手办级五官。适合圆润对称、结构清晰的造型。
- **WASM 版没有 `sculta inspect`。** 反查已有网格要用 `eval --json` 配合脚本里的 `features(part)`。
- **装配体不是单一实体。** 多零件靠穿插拼成，直接 3D 打印会被切片软件当成 N 个独立壳体，需先做布尔合并。
- 造型类需求通常要 5–9 轮迭代才收敛。单轮求值几十毫秒，成本很低，但别指望一次写对。

---

## License

MIT
