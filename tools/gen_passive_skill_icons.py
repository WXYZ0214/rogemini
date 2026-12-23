#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FreeRO 自創 11 招「通用被動技能」美術圖生成器
=================================================
產出（全部為獨立繪製，每招各有主題色／主題物件，不共用同一張圖）：

  client_assets/<SKILL>/<SKILL>.bmp                     技能欄圖 24×24（24-bit BMP）
  client_assets/<SKILL>/item/<book_name>.bmp            技能書背包圖 24×24（24-bit BMP）
  client_assets/<SKILL>/collection/<book_name>.bmp      技能書收藏圖 75×75（24-bit BMP）
  client_assets/<SKILL>/preview.png                     8× 放大預覽（僅供檢視，不進客戶端）

客戶端擺放位置（三套 UI 資料夾名見 新增道具.md／自創技能.md §3.4）：
  texture\\<UI>\\item\\<SKILL>.bmp
  texture\\<UI>\\item\\<book_name>.bmp
  texture\\<UI>\\collection\\<book_name>.bmp

用法： python3 tools/gen_passive_skill_icons.py
需求： pillow（pip install pillow）

作者：FreeRO 專案（11 招通用被動技能書 39192～39202）
"""
from __future__ import annotations

import os
import sys
from PIL import Image, ImageDraw, ImageFilter

SS = 4  # 超取樣倍率（繪製放大再縮小＝抗鋸齒）
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
OUT_ROOT = os.path.join(ROOT, "client_assets")

from fr_passive_defs import SKILLS  # noqa: E402  技能／技能書資料單一來源

# 供繪圖使用的欄位：技能圖名、書本資源名、主題色
for _s in SKILLS:
    _s["skill"] = _s["name"]
    _s["book"] = _s["book_res"]


# ─────────────────────────────────────────────────────────────
# 共用繪圖工具
# ─────────────────────────────────────────────────────────────
def add(u: int, v: int) -> int:
    return max(0, min(255, u + v))


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def background(S: int, top, bottom, glow, gx=0.5, gy=0.46, gr=0.62):
    """深色底加上主題色光暈（系列一致、各招色調不同）。"""
    img = Image.new("RGB", (S, S))
    px = img.load()
    for y in range(S):
        t = y / max(1, S - 1)
        base = lerp(top, bottom, t)
        for x in range(S):
            px[x, y] = base
    glow_layer = Image.new("L", (S, S), 0)
    gd = ImageDraw.Draw(glow_layer)
    cx, cy, rr = S * gx, S * gy, S * gr
    gd.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=110)
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(S * 0.16))
    tint = Image.new("RGB", (S, S), tuple(glow))
    img = Image.composite(Image.blend(img, tint, 0.42), img, glow_layer)
    return img.convert("RGBA")


def poly(d, pts, fill, outline=None, width=0):
    d.polygon(pts, fill=fill, outline=outline, width=width)


def ellipse(d, box, fill, outline=None, width=0):
    d.ellipse(box, fill=fill, outline=outline, width=width)


def rounded(d, box, r, fill, outline=None, width=0):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)


def line(d, pts, fill, width=1):
    d.line(pts, fill=fill, width=width)


def sparkle(d, cx, cy, r, fill, arm=None):
    arm = arm or r * 1.9
    d.polygon([(cx, cy - arm), (cx + r * 0.5, cy), (cx, cy + arm), (cx - r * 0.5, cy)], fill=fill)
    d.polygon([(cx - arm, cy), (cx, cy + r * 0.5), (cx + arm, cy), (cx, cy - r * 0.5)], fill=fill)


# ─────────────────────────────────────────────────────────────
# 各招主題物件（在 S×S 畫布上繪製）
# ─────────────────────────────────────────────────────────────
def motif_weight(d, S):
    """負重增加：鐵製啞鈴＋金色向上箭頭。"""
    u = S / 24.0
    steel, steel_l, steel_d = (196, 202, 212), (238, 242, 248), (96, 104, 118)
    gold, gold_l = (255, 206, 78), (255, 240, 176)
    # 向上箭頭（金）
    poly(d, [(12 * u, 2.0 * u), (16.4 * u, 7.6 * u), (13.9 * u, 7.6 * u), (13.9 * u, 10.4 * u),
             (10.1 * u, 10.4 * u), (10.1 * u, 7.6 * u), (7.6 * u, 7.6 * u)],
         gold, (66, 46, 10), max(1, int(u)))
    poly(d, [(12 * u, 3.4 * u), (14.6 * u, 7.0 * u), (13.2 * u, 7.0 * u), (13.2 * u, 9.8 * u),
             (10.8 * u, 9.8 * u), (10.8 * u, 7.0 * u), (9.4 * u, 7.0 * u)], gold_l)
    # 橫槓
    rounded(d, [6.0 * u, 14.2 * u, 18.0 * u, 16.6 * u], 1.2 * u, steel, (44, 50, 62), max(1, int(u)))
    line(d, [(7 * u, 14.9 * u), (17 * u, 14.9 * u)], steel_l, max(1, int(u)))
    # 兩側槓片
    for bx in (3.2, 17.4):
        rounded(d, [bx * u, 12.4 * u, (bx + 3.4) * u, 18.4 * u], 1.1 * u, steel_d, (38, 44, 56), max(1, int(u)))
        rounded(d, [(bx + 0.7) * u, 13.1 * u, (bx + 2.7) * u, 17.7 * u], 0.8 * u, steel, None, 0)
        line(d, [((bx + 0.9) * u, 13.6 * u), ((bx + 0.9) * u, 17.2 * u)], steel_l, max(1, int(u)))
    # 地面陰影
    ellipse(d, [5.0 * u, 19.0 * u, 19.0 * u, 22.0 * u], (0, 0, 0, 90))


def motif_boot(d, S):
    """敏捷提升：翠綠羽翼靴。"""
    u = S / 24.0
    teal, teal_l, teal_d = (78, 226, 200), (196, 255, 244), (20, 108, 106)
    # 靴身
    poly(d, [(8.2 * u, 6.0 * u), (12.6 * u, 6.0 * u), (13.4 * u, 13.2 * u), (17.6 * u, 15.4 * u),
             (18.0 * u, 18.0 * u), (8.4 * u, 18.0 * u), (7.6 * u, 13.0 * u)],
         teal_d, (10, 44, 46), max(1, int(u)))
    poly(d, [(9.0 * u, 7.0 * u), (12.0 * u, 7.0 * u), (12.6 * u, 13.0 * u), (16.6 * u, 15.2 * u),
             (16.9 * u, 17.0 * u), (9.0 * u, 17.0 * u), (8.4 * u, 12.6 * u)], teal, None, 0)
    line(d, [(9.4 * u, 8.0 * u), (11.8 * u, 8.0 * u)], teal_l, max(1, int(u)))
    # 靴底
    rounded(d, [7.8 * u, 17.0 * u, 18.2 * u, 18.9 * u], 0.7 * u, (40, 52, 60), (10, 16, 20), max(1, int(u)))
    # 羽翼
    for i, off in enumerate((0.0, 2.1, 4.2)):
        poly(d, [(4.6 * u, (7.4 + off) * u), (8.6 * u, (9.2 + off) * u), (4.6 * u, (11.0 + off) * u)],
             teal_l if i == 0 else (232, 255, 250), (16, 86, 88), max(1, int(u)))
    sparkle(d, 18.6 * u, 6.4 * u, 0.9 * u, (255, 255, 255))


def motif_arm(d, S):
    """力量提升：彎舉手臂（紅色肌肉）＋火花。"""
    u = S / 24.0
    skin, skin_l, skin_d = (242, 120, 88), (255, 190, 158), (166, 56, 46)
    outline = (72, 20, 18)
    w = max(1, int(u))
    # 底座／下臂
    poly(d, [(9.4 * u, 18.4 * u), (8.8 * u, 13.0 * u), (11.4 * u, 11.6 * u), (13.4 * u, 14.4 * u),
             (13.4 * u, 18.4 * u)], skin_d, outline, w)
    # 上臂二頭肌
    ellipse(d, [6.8 * u, 8.4 * u, 15.2 * u, 16.0 * u], skin, outline, w)
    ellipse(d, [8.2 * u, 9.6 * u, 13.6 * u, 13.4 * u], skin_l, None, 0)
    line(d, [(9.0 * u, 14.6 * u), (12.6 * u, 12.4 * u)], (206, 92, 72), w)
    # 前臂（斜上）
    poly(d, [(12.2 * u, 12.6 * u), (15.6 * u, 8.4 * u), (18.4 * u, 10.6 * u), (15.2 * u, 15.0 * u)],
         skin, outline, w)
    line(d, [(14.2 * u, 11.6 * u), (16.8 * u, 9.4 * u)], skin_l, w)
    # 拳頭
    ellipse(d, [15.8 * u, 7.4 * u, 20.6 * u, 12.2 * u], skin_l, outline, w)
    line(d, [(16.8 * u, 9.4 * u), (19.6 * u, 9.2 * u)], (198, 84, 68), w)
    line(d, [(17.0 * u, 10.8 * u), (19.6 * u, 10.6 * u)], (198, 84, 68), w)
    # 火焰火花
    poly(d, [(5.2 * u, 8.6 * u), (6.6 * u, 4.8 * u), (8.0 * u, 8.6 * u)], (255, 196, 80), (140, 60, 10), max(1, int(u)))
    poly(d, [(5.9 * u, 8.6 * u), (6.6 * u, 6.2 * u), (7.3 * u, 8.6 * u)], (255, 246, 200))


def motif_tome(d, S):
    """智慧提升：紫色魔典＋藍色智慧光球。"""
    u = S / 24.0
    purple, purple_l, purple_d = (150, 108, 232), (214, 190, 255), (72, 44, 132)
    # 光球
    ellipse(d, [7.4 * u, 2.0 * u, 16.6 * u, 11.2 * u], (74, 190, 255), (14, 44, 96), max(1, int(u)))
    ellipse(d, [9.0 * u, 3.6 * u, 14.0 * u, 8.6 * u], (196, 240, 255), None, 0)
    # 閃電
    poly(d, [(12.4 * u, 2.8 * u), (10.2 * u, 7.0 * u), (12.0 * u, 7.0 * u), (10.8 * u, 10.2 * u),
             (14.6 * u, 6.0 * u), (12.6 * u, 6.0 * u), (14.2 * u, 2.8 * u)], (255, 255, 255))
    # 書本
    poly(d, [(4.6 * u, 12.0 * u), (12.0 * u, 12.0 * u), (12.0 * u, 20.2 * u), (4.6 * u, 19.0 * u)],
         purple_d, (30, 18, 60), max(1, int(u)))
    poly(d, [(19.4 * u, 12.0 * u), (12.0 * u, 12.0 * u), (12.0 * u, 20.2 * u), (19.4 * u, 19.0 * u)],
         purple, (30, 18, 60), max(1, int(u)))
    line(d, [(12.0 * u, 12.4 * u), (12.0 * u, 20.0 * u)], purple_l, max(1, int(u)))
    for i in range(3):
        line(d, [(13.6 * u, (14.0 + i * 1.9) * u), (18.0 * u, (13.8 + i * 1.9) * u)], purple_l, max(1, int(u) - 1) or 1)
    line(d, [(5.8 * u, 13.6 * u), (10.6 * u, 13.8 * u)], (120, 90, 190), max(1, int(u)))


def motif_clover(d, S):
    """幸運之星：金色四葉草＋星光。"""
    u = S / 24.0
    green, green_l = (104, 206, 92), (186, 250, 168)
    gold_l = (255, 240, 170)
    for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        cx, cy = 12 * u + dx * 3.0 * u, 11.6 * u + dy * 3.0 * u
        ellipse(d, [cx - 3.6 * u, cy - 3.6 * u, cx + 3.6 * u, cy + 3.6 * u], green, (24, 78, 32), max(1, int(u)))
        ellipse(d, [cx - 2.4 * u, cy - 2.6 * u, cx + 1.2 * u, cy - 0.2 * u], green_l, None, 0)
    ellipse(d, [10.0 * u, 10.0 * u, 14.0 * u, 14.0 * u], (58, 148, 66), (24, 78, 32), max(1, int(u)))
    # 莖
    line(d, [(12.0 * u, 14.0 * u), (13.4 * u, 20.4 * u)], (58, 148, 66), max(1, int(1.6 * u)))
    # 星光
    sparkle(d, 19.0 * u, 6.2 * u, 0.9 * u, gold_l)
    sparkle(d, 5.4 * u, 17.8 * u, 0.7 * u, gold_l)


def motif_target(d, S):
    """命中提升：紅白靶心＋命中箭矢。"""
    u = S / 24.0
    ellipse(d, [3.4 * u, 3.4 * u, 20.6 * u, 20.6 * u], (240, 240, 244), (52, 34, 24), max(1, int(u)))
    ellipse(d, [5.4 * u, 5.4 * u, 18.6 * u, 18.6 * u], (226, 74, 62), None, 0)
    ellipse(d, [8.0 * u, 8.0 * u, 16.0 * u, 16.0 * u], (250, 250, 252), None, 0)
    ellipse(d, [10.4 * u, 10.4 * u, 13.6 * u, 13.6 * u], (226, 74, 62), None, 0)
    ellipse(d, [11.4 * u, 11.4 * u, 12.6 * u, 12.6 * u], (120, 24, 18), None, 0)
    # 箭矢（右上射入）
    line(d, [(21.4 * u, 2.6 * u), (12.4 * u, 11.6 * u)], (146, 96, 48), max(1, int(1.5 * u)))
    poly(d, [(22.6 * u, 1.4 * u), (18.4 * u, 2.4 * u), (21.6 * u, 5.6 * u)], (206, 214, 226), (52, 42, 34), max(1, int(u)))
    poly(d, [(21.6 * u, 2.4 * u), (19.4 * u, 2.9 * u), (21.1 * u, 4.6 * u)], (255, 255, 255))
    line(d, [(19.6 * u, 6.2 * u), (21.0 * u, 4.8 * u)], (232, 120, 72), max(1, int(u)))


def motif_shield(d, S):
    """鋼鐵防護：鋼盾＋鉚釘。"""
    u = S / 24.0
    steel, steel_l, steel_d = (166, 194, 222), (226, 240, 252), (74, 104, 138)
    poly(d, [(12.0 * u, 2.6 * u), (20.2 * u, 5.4 * u), (19.0 * u, 14.6 * u), (12.0 * u, 21.4 * u),
             (5.0 * u, 14.6 * u), (3.8 * u, 5.4 * u)], steel_d, (28, 44, 62), max(1, int(u)))
    poly(d, [(12.0 * u, 4.2 * u), (18.6 * u, 6.4 * u), (17.6 * u, 13.8 * u), (12.0 * u, 19.4 * u),
             (6.4 * u, 13.8 * u), (5.4 * u, 6.4 * u)], steel, None, 0)
    # 十字鋼條
    poly(d, [(10.6 * u, 6.4 * u), (13.4 * u, 6.4 * u), (13.4 * u, 15.6 * u), (10.6 * u, 15.6 * u)], steel_l)
    poly(d, [(6.6 * u, 9.6 * u), (17.4 * u, 9.6 * u), (17.2 * u, 12.4 * u), (6.8 * u, 12.4 * u)], steel_l)
    # 鉚釘
    for cx, cy in ((7.2, 6.6), (16.8, 6.6), (7.6, 13.4), (16.4, 13.4), (12.0, 17.6)):
        ellipse(d, [(cx - 0.75) * u, (cy - 0.75) * u, (cx + 0.75) * u, (cy + 0.75) * u], (240, 248, 255), (52, 76, 100), max(1, int(u)))


def _heart(d, S, box, fill, outline, shinE=True):
    x0, y0, x1, y1 = [v * u_ for v, u_ in zip(box, [S / 24.0] * 4)]
    u = S / 24.0
    w = x1 - x0
    h = y1 - y0
    d.pieslice([x0, y0, x0 + w * 0.58, y0 + h * 0.62], 180, 360, fill=fill)
    d.pieslice([x1 - w * 0.58, y0, x1, y0 + h * 0.62], 180, 360, fill=fill)
    d.polygon([(x0 + w * 0.02, y0 + h * 0.30), (x1 - w * 0.02, y0 + h * 0.30), (x1 - w * 0.5, y1), (x0 + w * 0.5, y1)], fill=fill)
    if outline:
        d.pieslice([x0, y0, x0 + w * 0.58, y0 + h * 0.62], 180, 360, outline=outline, width=max(1, int(u)))
        d.pieslice([x1 - w * 0.58, y0, x1, y0 + h * 0.62], 180, 360, outline=outline, width=max(1, int(u)))
        d.line([(x0 + w * 0.02, y0 + h * 0.30), (x0 + w * 0.5, y1), (x1 - w * 0.5, y1), (x1 - w * 0.02, y0 + h * 0.30)],
               fill=outline, width=max(1, int(u)))
    if shinE:
        ellipse(d, [x0 + w * 0.18, y0 + h * 0.22, x0 + w * 0.44, y0 + h * 0.44], (255, 236, 236), None, 0)


def motif_heart(d, S):
    """生命提升：紅色愛心＋白十字。"""
    u = S / 24.0
    _heart(d, S, (3.2, 4.4, 20.8, 20.6), (228, 54, 84), (92, 12, 32))
    poly(d, [(10.6 * u, 9.4 * u), (13.4 * u, 9.4 * u), (13.4 * u, 15.4 * u), (10.6 * u, 15.4 * u)], (255, 255, 255))
    poly(d, [(7.6 * u, 11.4 * u), (16.4 * u, 11.4 * u), (16.4 * u, 13.4 * u), (7.6 * u, 13.4 * u)], (255, 255, 255))


def motif_heart_wing(d, S):
    """高級生命提升：金翼愛心＋雙十字（比生命提升更強、更亮）。"""
    u = S / 24.0
    gold, gold_l = (255, 198, 72), (255, 244, 186)
    for sgn in (-1, 1):
        for i in range(3):
            x = 12.0 * u + sgn * (5.2 + i * 1.7) * u
            y = 11.0 * u + i * 2.1 * u
            poly(d, [(x, y - 3.0 * u), (x + sgn * 3.4 * u, y - 1.0 * u), (x, y + 1.6 * u)],
                 gold_l if i == 0 else gold, (150, 92, 12), max(1, int(u)))
    _heart(d, S, (4.4, 4.6, 19.6, 20.2), (240, 62, 92), (96, 10, 34))
    poly(d, [(10.4 * u, 9.0 * u), (13.6 * u, 9.0 * u), (13.6 * u, 15.8 * u), (10.4 * u, 15.8 * u)], (255, 255, 255))
    poly(d, [(7.2 * u, 11.2 * u), (16.8 * u, 11.2 * u), (16.8 * u, 13.6 * u), (7.2 * u, 13.6 * u)], (255, 255, 255))
    poly(d, [(10.9 * u, 12.0 * u), (13.1 * u, 12.0 * u), (13.1 * u, 13.2 * u), (10.9 * u, 13.2 * u)], (240, 62, 92))
    sparkle(d, 4.0 * u, 4.6 * u, 0.8 * u, (255, 255, 255))
    sparkle(d, 20.2 * u, 19.2 * u, 0.7 * u, (255, 255, 255))


def motif_drop(d, S):
    """魔力提升：藍色魔力水滴＋高光。"""
    u = S / 24.0
    blue, blue_l, blue_d = (72, 158, 246), (186, 232, 255), (24, 62, 132)
    poly(d, [(12.0 * u, 2.4 * u), (19.4 * u, 13.4 * u), (18.0 * u, 18.4 * u), (12.0 * u, 21.6 * u),
             (6.0 * u, 18.4 * u), (4.6 * u, 13.4 * u)], blue_d, (12, 38, 84), max(1, int(u)))
    poly(d, [(12.0 * u, 4.6 * u), (17.6 * u, 13.6 * u), (16.6 * u, 17.4 * u), (12.0 * u, 19.8 * u),
             (7.4 * u, 17.4 * u), (6.4 * u, 13.6 * u)], blue, None, 0)
    ellipse(d, [8.0 * u, 12.0 * u, 13.0 * u, 17.6 * u], blue_l, None, 0)
    ellipse(d, [9.4 * u, 12.4 * u, 11.4 * u, 15.0 * u], (255, 255, 255), None, 0)
    sparkle(d, 18.0 * u, 6.4 * u, 0.6 * u, (222, 244, 255))


def motif_crystal(d, S):
    """高級魔力提升：三根魔力晶柱＋星芒。"""
    u = S / 24.0
    def shard(cx, top, bot, half, c_main, c_l, c_d):
        poly(d, [(cx * u, top * u), ((cx + half) * u, (top + (bot - top) * 0.35) * u), ((cx + half * 0.7) * u, bot * u),
                 ((cx - half * 0.7) * u, bot * u), ((cx - half) * u, (top + (bot - top) * 0.35) * u)],
             c_d, (10, 12, 46), max(1, int(u)))
        poly(d, [(cx * u, (top + 1.0) * u), ((cx + half * 0.72) * u, (top + (bot - top) * 0.4) * u),
                 ((cx + half * 0.5) * u, (bot - 1.0) * u), ((cx - half * 0.5) * u, (bot - 1.0) * u),
                 ((cx - half * 0.72) * u, (top + (bot - top) * 0.4) * u)], c_main, None, 0)
        poly(d, [(cx * u, (top + 1.4) * u), ((cx - half * 0.55) * u, (top + (bot - top) * 0.45) * u),
                 (cx * u, (bot - 1.6) * u)], c_l)
    shard(7.4, 8.6, 21.0, 3.0, (96, 122, 236), (170, 196, 255), (52, 62, 156))
    shard(16.6, 8.6, 21.0, 3.0, (96, 122, 236), (170, 196, 255), (52, 62, 156))
    shard(12.0, 2.6, 21.0, 3.4, (146, 152, 255), (226, 226, 255), (74, 72, 190))
    sparkle(d, 20.4 * u, 5.6 * u, 0.8 * u, (255, 255, 255))
    sparkle(d, 3.4 * u, 10.4 * u, 0.6 * u, (226, 232, 255))


MOTIFS = {
    "weight": motif_weight, "boot": motif_boot, "arm": motif_arm, "tome": motif_tome,
    "clover": motif_clover, "target": motif_target, "shield": motif_shield,
    "heart": motif_heart, "heart_wing": motif_heart_wing, "drop": motif_drop, "crystal": motif_crystal,
}


# ─────────────────────────────────────────────────────────────
# 技能圖 24×24、技能書 24×24（含書本封面）／75×75
# ─────────────────────────────────────────────────────────────
def skill_icon(cfg, size=24):
    S = size * SS
    img = background(S, cfg["bg"][0], cfg["bg"][1], cfg["glow"])
    d = ImageDraw.Draw(img, "RGBA")
    MOTIFS[cfg["motif"]](d, S)
    return img.convert("RGB").resize((size, size), Image.LANCZOS)


def book_icon(cfg, size=24, emblem_scale=1.0):
    """技能書：皮革封面＋書頁＋金屬扣，封面壓印對應技能徽記。"""
    S = size * SS
    img = background(S, cfg["bg"][0], cfg["bg"][1], cfg["glow"], gx=0.5, gy=0.5, gr=0.68)
    d = ImageDraw.Draw(img, "RGBA")
    u = S / 24.0
    cover, band = cfg["cover"], cfg["band"]
    dark = tuple(max(0, c - 70) for c in cover)
    light = tuple(min(255, c + 60) for c in cover)
    # 書頁（右／上緣）
    rounded(d, [4.6 * u, 3.6 * u, 20.8 * u, 21.0 * u], 1.6 * u, (236, 229, 210), (92, 82, 62), max(1, int(u)))
    for i in range(4):
        line(d, [(6.4 * u, (5.4 + i * 0.8) * u), (20.0 * u, (5.4 + i * 0.8) * u)], (206, 196, 172), max(1, int(u * 0.6)))
    # 封面
    rounded(d, [2.8 * u, 2.8 * u, 18.4 * u, 21.2 * u], 1.6 * u, cover, (26, 20, 16), max(1, int(u)))
    # 書脊
    rounded(d, [2.8 * u, 2.8 * u, 5.8 * u, 21.2 * u], 1.2 * u, dark, (26, 20, 16), max(1, int(u)))
    line(d, [(3.8 * u, 4.2 * u), (3.8 * u, 19.8 * u)], light, max(1, int(u * 0.7)))
    # 封面高光
    line(d, [(6.6 * u, 3.8 * u), (17.4 * u, 3.8 * u)], light, max(1, int(u * 0.7)))
    # 金屬扣帶
    rounded(d, [6.2 * u, 18.8 * u, 18.0 * u, 20.8 * u], 0.9 * u, band, (60, 44, 22), max(1, int(u)))
    line(d, [(7.4 * u, 19.4 * u), (16.8 * u, 19.4 * u)], (255, 255, 255), max(1, int(u * 0.5)))
    # 封面徽記：整枚主題物件等比縮小，鑲在象牙色銘牌內（不裁切、可辨識）
    inner = int(9.4 * u)
    chip_pad = int(1.0 * u)
    emblem = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    MOTIFS[cfg["motif"]](ImageDraw.Draw(emblem, "RGBA"), S)
    em = emblem.resize((inner, inner), Image.LANCZOS)
    chip = Image.new("RGBA", (inner + chip_pad * 2, inner + chip_pad * 2), (0, 0, 0, 0))
    cd = ImageDraw.Draw(chip, "RGBA")
    cd.rounded_rectangle([0, 0, chip.size[0] - 1, chip.size[1] - 1], radius=int(2.2 * u),
                         fill=(244, 241, 231, 255), outline=tuple(list(dark) + [255]), width=max(1, int(u)))
    cd.rounded_rectangle([chip_pad - int(0.6 * u), chip_pad - int(0.6 * u),
                          chip.size[0] - chip_pad + int(0.6 * u) - 1, chip.size[1] - chip_pad + int(0.6 * u) - 1],
                         radius=int(1.7 * u), outline=tuple(list(band) + [255]), width=max(1, int(u * 0.8)))
    cd.rounded_rectangle([chip_pad, chip_pad, chip_pad + inner - 1, chip_pad + inner - 1],
                         radius=int(1.6 * u), fill=(28, 26, 32, 255))
    chip.alpha_composite(em, (chip_pad, chip_pad))
    img.alpha_composite(chip, (int(11.9 * u - chip.size[0] / 2), int(11.2 * u - chip.size[1] / 2)))
    return img.convert("RGB").resize((size, size), Image.LANCZOS)


def preview(cfg, path):
    """8× 放大預覽（技能圖＋書本圖），僅供人工檢視。"""
    tiles = [skill_icon(cfg, 24), book_icon(cfg, 24), book_icon(cfg, 75)]
    scale = [10, 10, 4]
    pad = 8
    w = sum(t.width * s for t, s in zip(tiles, scale)) + pad * (len(tiles) + 1)
    h = max(t.height * s for t, s in zip(tiles, scale)) + pad * 2
    sheet = Image.new("RGB", (w, h), (24, 26, 32))
    x = pad
    for t, s in zip(tiles, scale):
        big = t.resize((t.width * s, t.height * s), Image.NEAREST)
        sheet.paste(big, (x, pad))
        x += big.width + pad
    sheet.save(path)


def main():
    for cfg in SKILLS:
        d = os.path.join(OUT_ROOT, cfg["skill"])
        os.makedirs(os.path.join(d, "item"), exist_ok=True)
        os.makedirs(os.path.join(d, "collection"), exist_ok=True)
        skill_icon(cfg, 24).save(os.path.join(d, cfg["skill"] + ".bmp"), "BMP")
        book_icon(cfg, 24).save(os.path.join(d, "item", cfg["book"] + ".bmp"), "BMP")
        book_icon(cfg, 75).save(os.path.join(d, "collection", cfg["book"] + ".bmp"), "BMP")
        preview(cfg, os.path.join(d, "preview.png"))
        print("產出", cfg["skill"], cfg["book"], "OK")

    # 總覽表（11 招技能圖＋11 本書圖）
    cell, pad = 96, 10
    sheet = Image.new("RGB", (pad + len(SKILLS) * (cell + pad), pad + (cell + pad) * 2 + 24), (20, 22, 28))
    for i, cfg in enumerate(SKILLS):
        s = skill_icon(cfg, 24).resize((cell, cell), Image.NEAREST)
        b = book_icon(cfg, 24).resize((cell, cell), Image.NEAREST)
        sheet.paste(s, (pad + i * (cell + pad), pad))
        sheet.paste(b, (pad + i * (cell + pad), pad * 2 + cell))
    sheet.save(os.path.join(OUT_ROOT, "preview_passive_books.png"))
    print("產出 client_assets/preview_passive_books.png")


if __name__ == "__main__":
    main()
