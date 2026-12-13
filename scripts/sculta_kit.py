#!/usr/bin/env python3
"""Sculta 建模辅助库：轮廓插值、曲面贴片、胶囊体。

Sculta 原语都是规则几何体，做有机造型要靠两个技巧：
1. revolve 旋出平滑躯干 —— 轮廓点用 PCHIP 插值，避免手写点导致棱角
2. sheet 在躯干表面上采样薄壳 —— 五官/花纹能贴合曲面，不是浮在表面的球

自检：python3 sculta_kit.py --selftest   （会真的调用 sculta 生成并校验）
"""
import math
import subprocess
import sys


# ---------------------------------------------------------------- 轮廓

def pchip(ctrl, n):
    """单调三次插值，输入 [(r, z), ...]，返回 n 个平滑采样点。

    PCHIP 不会像普通样条那样在控制点之间过冲，适合做外形轮廓。
    z 必须严格递增（重复 z 会导致除零）。
    """
    r = [p[0] for p in ctrl]
    z = [ctrl[0][1]]
    for _, zz in ctrl[1:]:
        z.append(max(zz, z[-1] + 1e-4))       # 兜底：强制严格递增
    m = len(z)
    h = [z[i + 1] - z[i] for i in range(m - 1)]
    d = [(r[i + 1] - r[i]) / h[i] for i in range(m - 1)]
    s = [0.0] * m
    s[0], s[-1] = d[0], d[-1]
    for i in range(1, m - 1):
        if d[i - 1] * d[i] <= 0:
            s[i] = 0.0
        else:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            s[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])

    def f(x):
        for i in range(m - 1):
            if z[i] <= x <= z[i + 1]:
                t = (x - z[i]) / h[i]
                t2, t3 = t * t, t * t * t
                return ((2 * t3 - 3 * t2 + 1) * r[i]
                        + (t3 - 2 * t2 + t) * h[i] * s[i]
                        + (-2 * t3 + 3 * t2) * r[i + 1]
                        + (t3 - t2) * h[i] * s[i + 1])
        return r[-1]

    zs = [z[0] + (z[-1] - z[0]) * k / (n - 1) for k in range(n)]
    rs = [max(0.0, f(x)) for x in zs]
    rs[0] = rs[-1] = 0.0                       # 端点收到轴上才能闭合
    return list(zip(rs, zs))


def radius_at(zq, prof):
    """查轮廓在某个高度处的半径 —— 用来确认配件是否真的贴到体表。"""
    prev = prof[0]
    for cur in prof[1:]:
        if prev[1] <= zq <= cur[1] and cur[1] > prev[1]:
            t = (zq - prev[1]) / (cur[1] - prev[1])
            return prev[0] + (cur[0] - prev[0]) * t
        prev = cur
    return prof[-1][0]


def profile_literal(prof, digits=3):
    """把采样点转成 revolve([(r,z),...]) 里的字面量。"""
    return ",".join(f"({a:.{digits}f},{b:.{digits}f})" for a, b in prof)


def silhouette_table(prof, heights):
    """打印各高度处的体表半径，用于把配件放到正确的深度。"""
    return "\n".join(f"  z={z:6.2f}  r={radius_at(z, prof):5.2f}" for z in heights)


# ---------------------------------------------------------------- 曲面贴片

def patch(cx, cz, aw, ah, d, prof, m=13, nexp=2.0, minw=0.10, t=0.06):
    """生成贴合旋转体表面的薄壳贴片（用于五官、花纹、色块）。

    cx, cz  贴片中心（模型坐标，x 左右 / z 高度）
    aw, ah  半宽 / 半高
    d       相对体表的外扩量；层叠时逐层加 0.03~0.08 避免共面闪烁
    m       网格密度，越大边界越圆
    nexp    超椭圆指数：2.0 正椭圆，3.0 圆角矩形
    minw    最小半宽，太小会在收口处自交
    t       壳体厚度

    返回可以直接拼进 .sculta 的 sheet(...) 表达式。
    注意：贴片默认正面朝 -Y，形状必须是 y 单值区域（凸面才行）。
    """
    rows = []
    for j in range(m):
        v = -1 + 2 * j / (m - 1)
        half = max(max(1.0 - abs(v) ** nexp, 0.0) ** (1.0 / nexp), minw)
        row = []
        for i in range(m):
            u = (-half + 2 * half * i / (m - 1)) * aw
            x, z = cx + u, cz + v * ah
            rr = radius_at(z, prof) + d
            y = -math.sqrt(max(rr * rr - x * x, 1e-4))
            row.append((round(x, 3), round(y, 3), round(z, 3)))
        rows.append(row)
    body = ",".join("[" + ",".join(f"({a},{b},{c})" for a, b, c in row) + "]"
                    for row in rows)
    return f"sheet([{body}], t={t}, closed=false)"


# ---------------------------------------------------------------- 实体

def capsule_profile(half_len, r, segs=4):
    """球头胶囊的旋转轮廓字面量：两端球冠 + 中段等径。

    直接写 (0,-L),(1,-L) 会得到平切端面，看上去像块木板。
    """
    pts = []
    for k in range(segs + 1):
        tt = k / segs
        pts.append((round(math.sqrt(max(1 - (1 - tt) ** 2, 0)), 3),
                    round(-half_len + tt * r, 3)))
    pts.append((1.0, round(half_len - r, 3)))
    for k in range(1, segs + 1):
        tt = k / segs
        pts.append((round(math.sqrt(max(1 - tt * tt, 0)), 3),
                    round(half_len - r + tt * r, 3)))
    return ",".join(f"({a},{b})" for a, b in pts)


def mat(color, rough=0.45, metal=0.0, name="c"):
    """生成 mat(...) 调用。color 是 0~1 的 (r,g,b)。"""
    return (f'mat("{name}", color=({color[0]},{color[1]},{color[2]}), '
            f"metallic={metal}, roughness={rough})")


# ---------------------------------------------------------------- 自检

def selftest():
    prof = pchip([(0, 0), (3, 0.2), (5, 2), (5.4, 5), (4.6, 8), (0, 9.4)], 64)
    doc = "\n".join([
        'units("cm")',
        f'body = revolve([{profile_literal(prof)}], segs=64)'
        f' | smooth(angle=40) | {mat((0.9, 0.6, 0.2))}',
        f'eye = {patch(1.2, 6.4, 0.9, 1.1, 0.06, prof)}'
        f' | smooth(angle=40) | {mat((0.1, 0.4, 0.2))}',
        f'limb = revolve([{capsule_profile(1.5, 1.0)}], segs=32)'
        f' | scale(1.0,1.0,1) | rot(0,116,0) | move(4.5,-0.5,4)'
        f' | smooth(angle=40) | {mat((0.9, 0.6, 0.2))}',
    ]) + "\n"
    open("/tmp/_kit_selftest.sculta", "w").write(doc)
    for cmd in (["lint", "--json", "/tmp/_kit_selftest.sculta"],
                ["eval", "--scene", "--out", "/tmp/_kit_selftest.glb",
                 "--render", "/tmp/_kit_selftest.png", "/tmp/_kit_selftest.sculta"]):
        res = subprocess.run(["sculta"] + cmd, capture_output=True, text=True)
        out = (res.stdout or "") + (res.stderr or "")
        if res.returncode != 0:
            print(f"FAIL {cmd[0]} rc={res.returncode}\n{out[:600]}")
            return 1
        print(f"ok  {cmd[0]}: {out.strip().splitlines()[0][:90]}")
    print("轮廓半径表:")
    print(silhouette_table(prof, [1, 3, 5, 7, 8.5]))
    return 0


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv else 0)
