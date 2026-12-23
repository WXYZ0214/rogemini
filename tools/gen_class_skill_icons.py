#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FreeRO 職業自創技能 9540～9565（第三、四批）美術圖生成器
=========================================================
每招 26 個圖樣全部獨立繪製（各自幾何＋配色），不共用同一張圖。

產出：
  client_assets/<SKILL>/<SKILL>.bmp                  技能欄圖 24×24
  client_assets/<SKILL>/item/<book>.bmp              技能書背包圖 24×24
  client_assets/<SKILL>/collection/<book>.bmp        技能書收藏圖 75×75
  client_assets/<SKILL>/preview.png                  放大預覽（僅檢視）

用法： python3 tools/gen_class_skill_icons.py
需求： pillow
"""
from __future__ import annotations

import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from PIL import Image, ImageDraw  # noqa: E402
from gen_passive_skill_icons import (  # noqa: E402
    SS, background, poly, ellipse, rounded, line, sparkle,
)
from fr_class_skills_defs import SKILLS  # noqa: E402

OUT_ROOT = os.path.join(ROOT, "client_assets")


# ─────────────────────────────────────────────────────────────
# 26 個獨立圖樣（每個函式自成一格）
# ─────────────────────────────────────────────────────────────
def motif_whip(d, S):
    u = S / 24.0
    c = (255, 150, 214)
    for i, (r, w) in enumerate(((8.4, 2.2), (6.2, 1.8), (4.2, 1.4))):
        d.arc([12 * u - r * u, 12 * u - r * u, 12 * u + r * u, 12 * u + r * u],
              start=200 - i * 40, end=430 - i * 40, fill=c, width=max(1, int(w * u)))
    poly(d, [(17.6 * u, 6.4 * u), (19.6 * u, 5.2 * u), (18.8 * u, 8.2 * u)], fill=(255, 220, 240))


def motif_waltz(d, S):
    u = S / 24.0
    g = (150, 250, 205)
    for cx, cy, r in ((8.5, 9.5, 2.2), (15.5, 13.5, 2.2)):
        ellipse(d, [cx * u - r * u, cy * u - r * u, cx * u + r * u, cy * u + r * u], fill=g)
        line(d, [(cx + r - 0.4) * u, cy * u, (cx + r - 0.4) * u, (cy - 6.2) * u], g, max(1, int(1.4 * u)))
        poly(d, [((cx + r - 0.4) * u, (cy - 6.2) * u), ((cx + r + 2.4) * u, (cy - 5.2) * u),
                 ((cx + r - 0.4) * u, (cy - 4.2) * u)], fill=g)
    d.arc([5 * u, 14 * u, 19 * u, 22 * u], start=0, end=180, fill=(110, 220, 170), width=max(1, int(1.2 * u)))


def motif_nova(d, S):
    u = S / 24.0
    gold = (255, 240, 160)
    pts = []
    for i in range(16):
        ang = math.pi * i / 8
        r = (9.2 if i % 2 == 0 else 4.4) * u
        pts.append((12 * u + math.cos(ang) * r, 12 * u + math.sin(ang) * r))
    poly(d, pts, fill=gold, outline=(200, 170, 60), width=max(1, int(u)))
    ellipse(d, [10 * u, 10 * u, 14 * u, 14 * u], fill=(255, 255, 230))


def motif_angel(d, S):
    u = S / 24.0
    w = (210, 232, 255)
    poly(d, [(12 * u, 8 * u), (5 * u, 12 * u), (7 * u, 17 * u), (12 * u, 14 * u)], fill=w)
    poly(d, [(12 * u, 8 * u), (19 * u, 12 * u), (17 * u, 17 * u), (12 * u, 14 * u)], fill=w)
    ellipse(d, [9.6 * u, 4.6 * u, 14.4 * u, 9.4 * u], fill=(240, 248, 255))
    d.arc([8.4 * u, 2.4 * u, 15.6 * u, 6.4 * u], start=180, end=360, fill=(255, 244, 170), width=max(1, int(1.4 * u)))
    poly(d, [(12 * u, 14 * u), (9.4 * u, 20 * u), (14.6 * u, 20 * u)], fill=(190, 220, 252))


def motif_lightwave(d, S):
    u = S / 24.0
    y0 = (250, 224, 130)
    for i, dy in enumerate((-3.6, 0, 3.6)):
        pts = [(4 * u, (12 + dy) * u), (9 * u, (9.6 + dy) * u), (14 * u, (14.4 + dy) * u), (20 * u, (11 + dy) * u)]
        line(d, pts, y0 if i == 1 else (200, 176, 90), max(1, int((2.4 - i * 0.5) * u)))
    sparkle(d, 6.4 * u, 5.6 * u, 1.6 * u, (255, 250, 210))
    sparkle(d, 18.4 * u, 17.8 * u, 1.3 * u, (255, 250, 210))


def motif_chi(d, S):
    u = S / 24.0
    g1 = (210, 244, 130)
    for i, (cx, cy, r) in enumerate(((7, 8, 2.1), (15, 7, 1.5), (12, 13, 2.7), (17.4, 15.6, 1.3))):
        ellipse(d, [cx * u - r * u, cy * u - r * u, cx * u + r * u, cy * u + r * u], fill=g1)
        ellipse(d, [(cx - r * 0.4) * u, (cy - r * 0.4) * u, (cx + r * 0.2) * u, (cy + r * 0.2) * u],
                fill=(250, 255, 220))
    d.arc([4 * u, 4 * u, 20 * u, 20 * u], start=30, end=150, fill=(140, 180, 70), width=max(1, int(1.1 * u)))


def motif_hammer(d, S):
    u = S / 24.0
    steel = (220, 200, 170)
    line(d, [(12.4 * u, 10 * u), (17.6 * u, 19.6 * u)], (150, 110, 60), max(1, int(1.8 * u)))
    rounded(d, [4.6 * u, 4.6 * u, 15.4 * u, 10.6 * u], 1.6 * u, steel, (90, 80, 70), max(1, int(u)))
    rounded(d, [5.4 * u, 5.4 * u, 8.6 * u, 9.8 * u], 1.2 * u, (245, 232, 205))
    for i, x in enumerate((7, 12, 17)):
        poly(d, [((x - 1) * u, 20.6 * u), (x * u, 18.6 * u), ((x + 1) * u, 20.6 * u)], fill=(190, 150, 90))


def motif_anvil(d, S):
    u = S / 24.0
    iron = (180, 150, 130)
    poly(d, [(4 * u, 9 * u), (18 * u, 9 * u), (15 * u, 13 * u), (7 * u, 13 * u)], fill=iron)
    rounded(d, [9 * u, 13 * u, 13 * u, 17 * u], 0.8 * u, (140, 112, 96))
    rounded(d, [6 * u, 17 * u, 16 * u, 19.6 * u], 1.0 * u, iron)
    poly(d, [(16.4 * u, 5 * u), (20.4 * u, 7.4 * u), (16.8 * u, 8.6 * u)], fill=(255, 170, 90))
    sparkle(d, 8.2 * u, 5.6 * u, 1.5 * u, (255, 190, 120))


def motif_homun(d, S):
    u = S / 24.0
    body = (150, 236, 244)
    ellipse(d, [6 * u, 8 * u, 18 * u, 20 * u], fill=body, outline=(70, 140, 150), width=max(1, int(u)))
    ellipse(d, [8.6 * u, 5 * u, 15.4 * u, 11.8 * u], fill=body, outline=(70, 140, 150), width=max(1, int(u)))
    ellipse(d, [9.8 * u, 7.4 * u, 11.6 * u, 9.4 * u], fill=(30, 60, 70))
    ellipse(d, [12.6 * u, 7.4 * u, 14.4 * u, 9.4 * u], fill=(30, 60, 70))
    line(d, [(12 * u, 2.6 * u), (12 * u, 5.2 * u)], (255, 210, 120), max(1, int(1.2 * u)))
    sparkle(d, 12 * u, 2.4 * u, 1.3 * u, (255, 224, 140))


def motif_potion(d, S):
    u = S / 24.0
    glass = (246, 200, 232)
    rounded(d, [9.6 * u, 3.6 * u, 14.4 * u, 7.6 * u], 1.0 * u, (200, 180, 190), (120, 90, 110), max(1, int(u)))
    poly(d, [(9.6 * u, 7.6 * u), (14.4 * u, 7.6 * u), (17.6 * u, 13 * u), (17.6 * u, 18 * u),
             (6.4 * u, 18 * u), (6.4 * u, 13 * u)], fill=glass, outline=(150, 90, 130), width=max(1, int(u)))
    rounded(d, [6.4 * u, 13 * u, 17.6 * u, 18 * u], 1.4 * u, (236, 92, 168))
    ellipse(d, [8 * u, 13.6 * u, 10.4 * u, 15.6 * u], fill=(255, 170, 214))
    sparkle(d, 16.2 * u, 9.6 * u, 1.2 * u, (255, 230, 245))


def motif_dagger_dark(d, S):
    u = S / 24.0
    blade = (214, 200, 255)
    poly(d, [(12 * u, 3.4 * u), (14 * u, 12.6 * u), (12 * u, 15 * u), (10 * u, 12.6 * u)], fill=blade)
    line(d, [(12 * u, 4 * u), (12 * u, 14.4 * u)], (120, 100, 200), max(1, int(0.9 * u)))
    rounded(d, [8.6 * u, 14.6 * u, 15.4 * u, 16.6 * u], 0.9 * u, (150, 120, 240), (60, 46, 110), max(1, int(u)))
    line(d, [(12 * u, 16.6 * u), (12 * u, 20.4 * u)], (96, 76, 160), max(1, int(1.6 * u)))
    d.arc([6 * u, 6 * u, 18 * u, 18 * u], start=120, end=240, fill=(110, 90, 200), width=max(1, int(0.9 * u)))


def motif_poison(d, S):
    u = S / 24.0
    tox = (140, 240, 100)
    poly(d, [(12 * u, 4 * u), (16.4 * u, 12.4 * u), (12 * u, 19 * u), (7.6 * u, 12.4 * u)], fill=tox,
         outline=(60, 130, 50), width=max(1, int(u)))
    ellipse(d, [10.2 * u, 9.6 * u, 13.8 * u, 13.2 * u], fill=(220, 255, 200))
    ellipse(d, [11.1 * u, 10.5 * u, 12.9 * u, 12.3 * u], fill=(40, 90, 40))
    ellipse(d, [5.4 * u, 17 * u, 7.4 * u, 19 * u], fill=tox)
    ellipse(d, [17 * u, 16 * u, 18.6 * u, 17.6 * u], fill=tox)


def motif_fan(d, S):
    u = S / 24.0
    steel = (200, 220, 250)
    for ang in (-55, -25, 5, 35):
        a = math.radians(ang)
        x2 = 11 * u + math.sin(a) * 9.4 * u
        y2 = 18 * u - math.cos(a) * 9.4 * u
        poly(d, [(11 * u, 18 * u), (x2 - math.cos(a) * 1.1 * u, y2 - math.sin(a) * 1.1 * u),
                 (x2 + math.cos(a) * 1.1 * u, y2 + math.sin(a) * 1.1 * u)], fill=steel)
    ellipse(d, [9.8 * u, 16.8 * u, 12.2 * u, 19.2 * u], fill=(120, 150, 200))


def motif_smoke(d, S):
    u = S / 24.0
    grey = (188, 188, 206)
    for cx, cy, r in ((9, 12, 4.2), (14.6, 10.4, 3.4), (13.6, 15.2, 3.0), (7.2, 15.6, 2.2)):
        ellipse(d, [cx * u - r * u, cy * u - r * u, cx * u + r * u, cy * u + r * u], fill=grey)
    ellipse(d, [8.4 * u, 11 * u, 11 * u, 13.4 * u], fill=(220, 220, 234))
    rounded(d, [10.6 * u, 18.2 * u, 14.2 * u, 20.6 * u], 1.0 * u, (90, 90, 104), (50, 50, 60), max(1, int(u)))


def motif_kick(d, S):
    u = S / 24.0
    cyan = (120, 232, 250)
    for i, r in enumerate((8.8, 6.4, 4.2)):
        d.arc([12 * u - r * u, 12 * u - r * u, 12 * u + r * u, 12 * u + r * u],
              start=-60 - i * 30, end=100 - i * 30, fill=cyan, width=max(1, int((2.0 - i * 0.4) * u)))
    poly(d, [(13.4 * u, 10.6 * u), (18.6 * u, 13.4 * u), (14.6 * u, 15.4 * u)], fill=(240, 252, 255))


def motif_fist(d, S):
    u = S / 24.0
    skin = (240, 190, 130)
    rounded(d, [6.4 * u, 9 * u, 17.6 * u, 18.6 * u], 2.4 * u, skin, (150, 104, 60), max(1, int(u)))
    for i, x in enumerate((8.4, 11.2, 14, 16.2)):
        ellipse(d, [(x - 1.1) * u, 7.6 * u, (x + 1.1) * u, 11 * u], fill=skin, outline=(150, 104, 60), width=max(1, int(0.8 * u)))
    rounded(d, [5.4 * u, 11 * u, 8.2 * u, 16 * u], 1.2 * u, skin, (150, 104, 60), max(1, int(0.8 * u)))
    sparkle(d, 18.6 * u, 6.4 * u, 1.5 * u, (255, 200, 110))


def motif_celestial(d, S):
    u = S / 24.0
    sun = (255, 214, 110)
    moon = (210, 214, 255)
    star = (255, 255, 255)
    for i in range(12):
        a = math.pi * i / 6
        line(d, [(12 * u + math.cos(a) * 6.4 * u, 12 * u + math.sin(a) * 6.4 * u),
                 (12 * u + math.cos(a) * 9.4 * u, 12 * u + math.sin(a) * 9.4 * u)], sun, max(1, int(1.1 * u)))
    ellipse(d, [8 * u, 8 * u, 16 * u, 16 * u], fill=sun, outline=(190, 150, 60), width=max(1, int(u)))
    d.pieslice([9.4 * u, 8.6 * u, 15.4 * u, 14.6 * u], start=90, end=270, fill=moon)
    sparkle(d, 12.6 * u, 11.4 * u, 1.5 * u, star)


def motif_crescent(d, S):
    u = S / 24.0
    blue = (200, 218, 255)
    # 半月（左半圓盤）＋亮邊＋星點
    d.pieslice([5 * u, 5 * u, 19 * u, 19 * u], start=90, end=270, fill=blue)
    d.arc([5 * u, 5 * u, 19 * u, 19 * u], start=90, end=270, fill=(240, 246, 255), width=max(1, int(1.3 * u)))
    line(d, [(12 * u, 5.4 * u), (12 * u, 18.6 * u)], (150, 170, 220), max(1, int(0.9 * u)))
    sparkle(d, 17.6 * u, 8.4 * u, 1.5 * u, (230, 238, 255))
    sparkle(d, 16.8 * u, 15.8 * u, 1.1 * u, (230, 238, 255))


def motif_soulburst(d, S):
    u = S / 24.0
    purple = (236, 160, 255)
    pts = []
    for i in range(12):
        ang = math.pi * i / 6 + 0.26
        r = (9.0 if i % 2 == 0 else 3.6) * u
        pts.append((12 * u + math.cos(ang) * r, 12 * u + math.sin(ang) * r))
    poly(d, pts, fill=purple, outline=(140, 60, 170), width=max(1, int(u)))
    ellipse(d, [10.2 * u, 10.2 * u, 13.8 * u, 13.8 * u], fill=(255, 240, 255))
    ellipse(d, [11.1 * u, 11.1 * u, 12.9 * u, 12.9 * u], fill=(120, 40, 150))


def motif_siphon(d, S):
    u = S / 24.0
    teal = (140, 220, 236)
    for i, (r, st, en) in enumerate(((8.6, 300, 480), (6.2, 240, 400), (3.8, 180, 340))):
        d.arc([12 * u - r * u, 12 * u - r * u, 12 * u + r * u, 12 * u + r * u],
              start=st, end=en, fill=teal, width=max(1, int((1.9 - i * 0.4) * u)))
    ellipse(d, [10.6 * u, 10.6 * u, 13.4 * u, 13.4 * u], fill=(230, 252, 255))


def motif_snail(d, S):
    u = S / 24.0
    shell = (236, 224, 130)
    rounded(d, [5.4 * u, 15.4 * u, 19 * u, 19.4 * u], 1.6 * u, (210, 190, 110), (130, 116, 60), max(1, int(u)))
    ellipse(d, [8 * u, 6 * u, 17 * u, 15 * u], fill=shell, outline=(150, 136, 70), width=max(1, int(1.1 * u)))
    d.arc([9.6 * u, 7.6 * u, 15.4 * u, 13.4 * u], start=0, end=540, fill=(150, 136, 70), width=max(1, int(1.0 * u)))
    line(d, [(17.4 * u, 15.6 * u), (19.4 * u, 12.4 * u)], (210, 190, 110), max(1, int(1.1 * u)))
    ellipse(d, [18.8 * u, 11.4 * u, 20.4 * u, 13 * u], fill=(210, 190, 110))


def motif_novice_shield(d, S):
    u = S / 24.0
    green = (150, 240, 180)
    poly(d, [(12 * u, 4 * u), (18.6 * u, 6.6 * u), (17.6 * u, 14 * u), (12 * u, 20.4 * u),
             (6.4 * u, 14 * u), (5.4 * u, 6.6 * u)], fill=green, outline=(60, 130, 90), width=max(1, int(1.2 * u)))
    poly(d, [(12 * u, 6 * u), (16.6 * u, 8 * u), (12 * u, 10 * u), (7.4 * u, 8 * u)], fill=(230, 255, 240))
    line(d, [(12 * u, 10 * u), (12 * u, 18 * u)], (70, 150, 100), max(1, int(1.1 * u)))
    sparkle(d, 12 * u, 4.6 * u, 1.2 * u, (255, 255, 230))


def motif_slug(d, S):
    u = S / 24.0
    brass = (244, 200, 110)
    rounded(d, [8.6 * u, 6.4 * u, 15.4 * u, 19.6 * u], 2.6 * u, brass, (150, 110, 46), max(1, int(1.1 * u)))
    rounded(d, [8.6 * u, 15.4 * u, 15.4 * u, 19.6 * u], 1.6 * u, (200, 150, 70))
    line(d, [(9.6 * u, 8 * u), (9.6 * u, 14 * u)], (255, 234, 180), max(1, int(1.0 * u)))
    for i in range(3):
        a = math.radians(-30 + i * 30)
        line(d, [(12 * u + math.cos(a) * 8.6 * u, 6 * u - math.sin(a) * 2 * u),
                 (12 * u + math.cos(a) * 10.6 * u, 6 * u - math.sin(a) * 3 * u)], (255, 240, 190), max(1, int(u)))


def motif_coin(d, S):
    u = S / 24.0
    gold = (252, 216, 100)
    ellipse(d, [5.4 * u, 5.4 * u, 18.6 * u, 18.6 * u], fill=gold, outline=(170, 130, 40), width=max(1, int(1.3 * u)))
    ellipse(d, [7.4 * u, 7.4 * u, 16.6 * u, 16.6 * u], fill=None, outline=(200, 160, 60), width=max(1, int(0.9 * u)))
    poly(d, [(12 * u, 9 * u), (13.1 * u, 11.4 * u), (15.6 * u, 11.6 * u), (13.7 * u, 13.3 * u),
             (14.3 * u, 15.8 * u), (12 * u, 14.4 * u), (9.7 * u, 15.8 * u), (10.3 * u, 13.3 * u),
             (8.4 * u, 11.6 * u), (10.9 * u, 11.4 * u)], fill=(255, 244, 190))


def motif_shuriken(d, S):
    u = S / 24.0
    steel = (190, 214, 244)
    pts = []
    for i in range(8):
        ang = math.pi * i / 4 + math.pi / 8
        r = (9.2 if i % 2 == 0 else 3.4) * u
        pts.append((12 * u + math.cos(ang) * r, 12 * u + math.sin(ang) * r))
    poly(d, pts, fill=steel, outline=(90, 110, 140), width=max(1, int(u)))
    ellipse(d, [10.6 * u, 10.6 * u, 13.4 * u, 13.4 * u], fill=(60, 74, 96))
    ellipse(d, [11.3 * u, 11.3 * u, 12.7 * u, 12.7 * u], fill=(230, 240, 250))


def motif_throwstar(d, S):
    u = S / 24.0
    violet = (230, 180, 250)
    for ang0 in (0, 120, 240):
        a = math.radians(ang0)
        pts = [(12 * u + math.cos(a) * 9.4 * u, 12 * u + math.sin(a) * 9.4 * u),
               (12 * u + math.cos(a + 2.5) * 3.6 * u, 12 * u + math.sin(a + 2.5) * 3.6 * u),
               (12 * u + math.cos(a - 2.5) * 3.6 * u, 12 * u + math.sin(a - 2.5) * 3.6 * u)]
        poly(d, pts, fill=violet, outline=(120, 70, 150), width=max(1, int(0.9 * u)))
    ellipse(d, [10.7 * u, 10.7 * u, 13.3 * u, 13.3 * u], fill=(255, 240, 255))
    sparkle(d, 6 * u, 6 * u, 1.2 * u, (240, 210, 255))


MOTIFS = {
    "whip": motif_whip, "waltz": motif_waltz, "nova": motif_nova, "angel": motif_angel,
    "lightwave": motif_lightwave, "chi": motif_chi, "hammer": motif_hammer, "anvil": motif_anvil,
    "homun": motif_homun, "potion": motif_potion, "dagger_dark": motif_dagger_dark, "poison": motif_poison,
    "fan": motif_fan, "smoke": motif_smoke, "kick": motif_kick, "fist": motif_fist,
    "celestial": motif_celestial, "crescent": motif_crescent, "soulburst": motif_soulburst, "siphon": motif_siphon,
    "snail": motif_snail, "novice_shield": motif_novice_shield, "slug": motif_slug, "coin": motif_coin,
    "shuriken": motif_shuriken, "throwstar": motif_throwstar,
}


def skill_icon(cfg, size=24):
    S = size * SS
    img = background(S, cfg["bg"][0], cfg["bg"][1], cfg["glow"])
    d = ImageDraw.Draw(img, "RGBA")
    MOTIFS[cfg["motif"]](d, S)
    return img.convert("RGB").resize((size, size), Image.LANCZOS)


def book_icon_local(cfg, size=24):
    """技能書（皮革封面＋銘牌徽記）——徽記使用本檔 MOTIFS（不共用被動技能圖樣）。"""
    S = size * SS
    img = background(S, cfg["bg"][0], cfg["bg"][1], cfg["glow"], gx=0.5, gy=0.5, gr=0.68)
    d = ImageDraw.Draw(img, "RGBA")
    u = S / 24.0
    cover, band = cfg["cover"], cfg["band"]
    dark = tuple(max(0, c - 70) for c in cover)
    light = tuple(min(255, c + 60) for c in cover)
    rounded(d, [4.6 * u, 3.6 * u, 20.8 * u, 21.0 * u], 1.6 * u, (236, 229, 210), (92, 82, 62), max(1, int(u)))
    for i in range(4):
        line(d, [(6.4 * u, (5.4 + i * 0.8) * u), (20.0 * u, (5.4 + i * 0.8) * u)], (206, 196, 172), max(1, int(u * 0.6)))
    rounded(d, [2.8 * u, 2.8 * u, 18.4 * u, 21.2 * u], 1.6 * u, cover, (26, 20, 16), max(1, int(u)))
    rounded(d, [2.8 * u, 2.8 * u, 5.8 * u, 21.2 * u], 1.2 * u, dark, (26, 20, 16), max(1, int(u)))
    line(d, [(3.8 * u, 4.2 * u), (3.8 * u, 19.8 * u)], light, max(1, int(u * 0.7)))
    line(d, [(6.6 * u, 3.8 * u), (17.4 * u, 3.8 * u)], light, max(1, int(u * 0.7)))
    rounded(d, [6.2 * u, 18.8 * u, 18.0 * u, 20.8 * u], 0.9 * u, band, (60, 44, 22), max(1, int(u)))
    line(d, [(7.4 * u, 19.4 * u), (16.8 * u, 19.4 * u)], (255, 255, 255), max(1, int(u * 0.5)))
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
    tiles = [skill_icon(cfg, 24), book_icon_local(cfg, 24), book_icon_local(cfg, 75)]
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
    assert set(MOTIFS) == {s["motif"] for s in SKILLS}, "motif 對不上，請檢查 fr_class_skills_defs"
    for cfg in SKILLS:
        d = os.path.join(OUT_ROOT, cfg["skill"])
        os.makedirs(os.path.join(d, "item"), exist_ok=True)
        os.makedirs(os.path.join(d, "collection"), exist_ok=True)
        skill_icon(cfg, 24).save(os.path.join(d, cfg["skill"] + ".bmp"), "BMP")
        book_icon_local(cfg, 24).save(os.path.join(d, "item", cfg["book"] + ".bmp"), "BMP")
        book_icon_local(cfg, 75).save(os.path.join(d, "collection", cfg["book"] + ".bmp"), "BMP")
        preview(cfg, os.path.join(d, "preview.png"))
        print("產出", cfg["skill"], cfg["book"], "OK")

    cell, pad = 96, 10
    n = len(SKILLS)
    sheet = Image.new("RGB", (pad + n * (cell + pad), pad + (cell + pad) * 2 + 24), (20, 22, 28))
    for i, cfg in enumerate(SKILLS):
        s = skill_icon(cfg, 24).resize((cell, cell), Image.NEAREST)
        b = book_icon_local(cfg, 24).resize((cell, cell), Image.NEAREST)
        sheet.paste(s, (pad + i * (cell + pad), pad))
        sheet.paste(b, (pad + i * (cell + pad), pad * 2 + cell))
    sheet.save(os.path.join(OUT_ROOT, "preview_class_skills_3_4.png"))
    print("產出 client_assets/preview_class_skills_3_4.png")


if __name__ == "__main__":
    main()
