#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
月薪喵 (Yuexin Miao) —— 像素风「捂嘴跳舞·含泪猫」动图生成器。

做法：直接把原素材 月薪猫.gif **逐帧像素化**（多数投票降采样 + 调色板量化），
因此像素喵就是真实那只猫的真实舞姿，而非手绘臆造，还原度最高。
  - 透明背景保留
  - 米色 / 白 / 棕描边按最近色量化
  - 细蓝泪用规则单独保留（避免被周围白色平均掉）

用法：
    python3 generate.py
输出：
    output/yuexin_miao.gif         循环 GIF
    output/frames/frame_XX.png     逐帧 PNG（供网页 index.html 实时变速播放）
    output/yuexin_miao_frame0.png  首帧预览
"""

import os
from PIL import Image

SRC = "月薪猫.gif"

# ---- 像素网格与放大 ----
OUT = 36          # 像素网格边长（越小 = 颗粒越大）
SCALE = 16        # 36*16 = 576

# ---- 调色板（取自原 GIF 真实用色） ----
TRANSPARENT = (0, 0, 0, 0)
OUTLINE = (92, 48, 36, 255)     # 棕色描边
TAN = (208, 183, 152, 255)      # 米色蓬毛
WHITE = (252, 250, 247, 255)    # 白脸/白肚/白爪
BLUE = (48, 82, 158, 255)       # 蓝泪

# 量化时参与“最近色”的主色（蓝色单独用规则处理）
MAIN = [OUTLINE, TAN, WHITE]


def nearest_main(r, g, b):
    best, bd = WHITE, 1e9
    for c in MAIN:
        d = (r - c[0]) ** 2 + (g - c[1]) ** 2 + (b - c[2]) ** 2
        if d < bd:
            bd, best = d, c
    return best


def is_blue(r, g, b):
    return b > 110 and b > r + 25 and b > g + 5


def load_frames():
    im = Image.open(SRC)
    n = im.n_frames
    frames = []
    for i in range(n):
        im.seek(i)
        frames.append(im.convert("RGBA"))
    return frames


def global_square_box(frames, pad=4):
    """所有帧统一的正方形裁剪框，保证降采样后画面不抖。"""
    minx = miny = 10 ** 9
    maxx = maxy = -1
    for f in frames:
        px = f.load(); W, H = f.size
        for y in range(H):
            for x in range(W):
                if px[x, y][3] > 128:
                    minx = min(minx, x); maxx = max(maxx, x)
                    miny = min(miny, y); maxy = max(maxy, y)
    minx -= pad; miny -= pad; maxx += pad; maxy += pad
    w = maxx - minx + 1; h = maxy - miny + 1
    side = max(w, h)
    cx = (minx + maxx) / 2; cy = (miny + maxy) / 2
    x0 = int(round(cx - side / 2)); y0 = int(round(cy - side / 2))
    return x0, y0, side


def pixelate(frame, box):
    """把一帧裁剪框区域降采样到 OUT×OUT 的调色板像素图。"""
    x0, y0, side = box
    px = frame.load(); W, H = frame.size
    grid = [[TRANSPARENT for _ in range(OUT)] for _ in range(OUT)]
    cell = side / OUT
    for oy in range(OUT):
        for ox in range(OUT):
            sx0 = x0 + ox * cell; sx1 = x0 + (ox + 1) * cell
            sy0 = y0 + oy * cell; sy1 = y0 + (oy + 1) * cell
            ix0, ix1 = int(sx0), max(int(sx0) + 1, int(round(sx1)))
            iy0, iy1 = int(sy0), max(int(sy0) + 1, int(round(sy1)))
            total = 0; opaque = 0; blue = 0
            counts = {OUTLINE: 0, TAN: 0, WHITE: 0}
            for yy in range(iy0, iy1):
                for xx in range(ix0, ix1):
                    if not (0 <= xx < W and 0 <= yy < H):
                        total += 1
                        continue
                    r, g, b, a = px[xx, yy]
                    total += 1
                    if a <= 128:
                        continue
                    opaque += 1
                    if is_blue(r, g, b):
                        blue += 1
                    counts[nearest_main(r, g, b)] += 1
            if total == 0 or opaque / total < 0.42:
                grid[oy][ox] = TRANSPARENT
            elif blue >= 1 and blue / max(opaque, 1) >= 0.12:
                grid[oy][ox] = BLUE
            else:
                grid[oy][ox] = max(counts, key=counts.get)
    return grid


def render(grid):
    img = Image.new("RGBA", (OUT, OUT), TRANSPARENT)
    pa = img.load()
    for y in range(OUT):
        for x in range(OUT):
            pa[x, y] = grid[y][x]
    return img.resize((OUT * SCALE, OUT * SCALE), Image.NEAREST)


def main():
    src_frames = load_frames()
    box = global_square_box(src_frames)
    print(f"裁剪框 {box}，源 {len(src_frames)} 帧 -> 像素 {OUT}×{OUT}")

    frames = [render(pixelate(f, box)) for f in src_frames]

    os.makedirs("output", exist_ok=True)

    # 1) 循环 GIF
    out = "output/yuexin_miao.gif"
    durs = []
    im = Image.open(SRC)
    for i in range(im.n_frames):
        im.seek(i); durs.append(im.info.get("duration", 80))
    frames[0].save(
        out, save_all=True, append_images=frames[1:],
        duration=durs, loop=0, disposal=2, transparency=0,
    )
    print(f"已生成 {out}（{len(frames)} 帧, {OUT*SCALE}x{OUT*SCALE}）")

    # 2) 逐帧 PNG，供网页变速播放
    fdir = "output/frames"
    os.makedirs(fdir, exist_ok=True)
    for old in os.listdir(fdir):
        if old.startswith("frame_") and old.endswith(".png"):
            os.remove(os.path.join(fdir, old))
    for i, fr in enumerate(frames):
        fr.save(f"{fdir}/frame_{i:02d}.png")
    print(f"已导出 {len(frames)} 帧到 {fdir}/")

    frames[0].save("output/yuexin_miao_frame0.png")
    print("已导出预览帧 output/yuexin_miao_frame0.png")


if __name__ == "__main__":
    main()
