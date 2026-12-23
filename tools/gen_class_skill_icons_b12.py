#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FreeRO 職業自創技能 9519～9539（第一、二批）美術圖生成器
=========================================================
21 個圖樣全部獨立繪製。產出同 gen_class_skill_icons：
  client_assets/<SKILL>/<SKILL>.bmp、item/<book>.bmp、collection/<book>.bmp、
  stateicon/<SKILL>.tga（僅有 SC 者）、preview.png
用法： python3 tools/gen_class_skill_icons_b12.py
"""
from __future__ import annotations

import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from PIL import Image, ImageDraw  # noqa: E402
import gen_class_skill_icons as G  # noqa: E402
from fr_class_skills_defs_b12 import SKILLS  # noqa: E402

OUT_ROOT = os.path.join(ROOT, "client_assets")
u_ = None


def motif_whirl(d, S):
    u = S / 24.0
    steel = (255, 170, 130)
    for i in range(3):
        d.arc([12 * u - (8.6 - i * 2.2) * u, 12 * u - (8.6 - i * 2.2) * u,
               12 * u + (8.6 - i * 2.2) * u, 12 * u + (8.6 - i * 2.2) * u],
              start=i * 90, end=i * 90 + 220, fill=steel, width=max(1, int((2.0 - i * 0.4) * u)))
    poly = G.poly
    poly(d, [(12 * u, 9.6 * u), (14.4 * u, 12 * u), (12 * u, 14.4 * u), (9.6 * u, 12 * u)], fill=(255, 230, 210))


def motif_will(d, S):
    u = S / 24.0
    G.poly(d, [(12 * u, 4 * u), (18 * u, 6.4 * u), (17 * u, 14 * u), (12 * u, 20 * u), (7 * u, 14 * u), (6 * u, 6.4 * u)],
           fill=(190, 206, 232), outline=(90, 104, 130), width=max(1, int(1.1 * u)))
    G.line(d, [(12 * u, 6 * u), (12 * u, 17 * u)], (90, 104, 130), max(1, int(1.1 * u)))
    G.line(d, [(8.4 * u, 9 * u), (15.6 * u, 9 * u)], (90, 104, 130), max(1, int(1.1 * u)))
    G.sparkle(d, 12 * u, 3.4 * u, 1.2 * u, (240, 248, 255))


def motif_cloudarrow(d, S):
    u = S / 24.0
    G.ellipse(d, [5 * u, 5 * u, 12 * u, 10 * u], fill=(220, 240, 236))
    G.ellipse(d, [9 * u, 3.6 * u, 16 * u, 9 * u], fill=(238, 250, 246))
    G.ellipse(d, [13 * u, 6 * u, 19.6 * u, 11 * u], fill=(220, 240, 236))
    G.line(d, [(5 * u, 18 * u), (17 * u, 12.4 * u)], (110, 230, 200), max(1, int(1.5 * u)))
    G.poly(d, [(19.6 * u, 11.2 * u), (16.4 * u, 11 * u), (17.6 * u, 13.6 * u)], fill=(180, 250, 226))
    G.line(d, [(5 * u, 18 * u), (7 * u, 16 * u)], (180, 250, 226), max(1, int(1.2 * u)))
    G.line(d, [(5 * u, 18 * u), (7.6 * u, 18.4 * u)], (180, 250, 226), max(1, int(1.2 * u)))


def motif_hawk(d, S):
    u = S / 24.0
    G.ellipse(d, [5 * u, 6 * u, 19 * u, 17 * u], fill=(250, 236, 180), outline=(150, 120, 50), width=max(1, int(u)))
    G.ellipse(d, [9 * u, 9 * u, 15 * u, 15 * u], fill=(240, 180, 60))
    G.ellipse(d, [10.8 * u, 10.8 * u, 13.2 * u, 13.2 * u], fill=(40, 30, 10))
    G.ellipse(d, [11.4 * u, 11.2 * u, 12.4 * u, 12.2 * u], fill=(255, 250, 230))
    G.poly(d, [(5 * u, 8 * u), (8 * u, 6 * u), (8.6 * u, 9 * u)], fill=(150, 120, 50))
    G.poly(d, [(19 * u, 8 * u), (16 * u, 6 * u), (15.4 * u, 9 * u)], fill=(150, 120, 50))


def motif_prayer(d, S):
    u = S / 24.0
    G.rounded(d, [10.8 * u, 4 * u, 13.2 * u, 16 * u], 1.0 * u, (240, 255, 244), (90, 150, 110), max(1, int(u)))
    G.rounded(d, [7.6 * u, 7 * u, 16.4 * u, 9.4 * u], 1.0 * u, (240, 255, 244), (90, 150, 110), max(1, int(u)))
    G.ellipse(d, [6 * u, 14 * u, 10 * u, 18 * u], fill=(140, 240, 180))
    G.ellipse(d, [14 * u, 14 * u, 18 * u, 18 * u], fill=(140, 240, 180))
    G.sparkle(d, 6.4 * u, 5.6 * u, 1.2 * u, (220, 255, 235))
    G.sparkle(d, 17.8 * u, 6 * u, 1.2 * u, (220, 255, 235))


def motif_faithheart(d, S):
    u = S / 24.0
    G.poly(d, [(12 * u, 19.6 * u), (5.4 * u, 12.6 * u), (5.4 * u, 8.4 * u), (8.4 * u, 5.6 * u), (12 * u, 8 * u),
              (15.6 * u, 5.6 * u), (18.6 * u, 8.4 * u), (18.6 * u, 12.6 * u)],
           fill=(255, 130, 160), outline=(160, 60, 90), width=max(1, int(u)))
    G.rounded(d, [11 * u, 8.6 * u, 13 * u, 15 * u], 0.8 * u, (255, 240, 246))
    G.rounded(d, [9.2 * u, 10.4 * u, 14.8 * u, 12.4 * u], 0.8 * u, (255, 240, 246))


def motif_coinbag(d, S):
    u = S / 24.0
    G.poly(d, [(9 * u, 7 * u), (15 * u, 7 * u), (18 * u, 13 * u), (17 * u, 19 * u), (7 * u, 19 * u), (6 * u, 13 * u)],
           fill=(200, 160, 70), outline=(110, 84, 30), width=max(1, int(u)))
    G.rounded(d, [9.4 * u, 5 * u, 14.6 * u, 7.4 * u], 1.0 * u, (150, 118, 48))
    G.ellipse(d, [10 * u, 11 * u, 14 * u, 15 * u], fill=(255, 224, 110), outline=(150, 118, 48), width=max(1, int(0.9 * u)))
    G.ellipse(d, [5.4 * u, 17.6 * u, 8.2 * u, 20.4 * u], fill=(255, 224, 110), outline=(150, 118, 48), width=max(1, int(0.9 * u)))
    G.ellipse(d, [16 * u, 17 * u, 18.8 * u, 19.8 * u], fill=(255, 224, 110), outline=(150, 118, 48), width=max(1, int(0.9 * u)))


def motif_cart(d, S):
    u = S / 24.0
    G.rounded(d, [4.6 * u, 8 * u, 16.4 * u, 14 * u], 1.2 * u, (210, 180, 110), (110, 88, 46), max(1, int(u)))
    G.rounded(d, [6 * u, 5.4 * u, 12 * u, 8 * u], 1.0 * u, (180, 150, 88))
    G.line(d, [(16.4 * u, 11 * u), (20.4 * u, 13.4 * u)], (110, 88, 46), max(1, int(1.4 * u)))
    G.ellipse(d, [6 * u, 14 * u, 10 * u, 18 * u], fill=(90, 74, 50), outline=(40, 32, 20), width=max(1, int(u)))
    G.ellipse(d, [12.4 * u, 14 * u, 16.4 * u, 18 * u], fill=(90, 74, 50), outline=(40, 32, 20), width=max(1, int(u)))
    G.sparkle(d, 19 * u, 6 * u, 1.3 * u, (250, 230, 160))


def motif_shadow(d, S):
    u = S / 24.0
    G.poly(d, [(9 * u, 5 * u), (13 * u, 5 * u), (14 * u, 10 * u), (12.4 * u, 19 * u), (9.6 * u, 19 * u), (8 * u, 10 * u)],
           fill=(60, 52, 100))
    G.ellipse(d, [9 * u, 3.4 * u, 13 * u, 7.4 * u], fill=(60, 52, 100))
    for i, dy in enumerate((0, 2.6, 5.2)):
        G.line(d, [(15 * u, (8 + dy) * u), (20 * u, (8 + dy) * u)], (160, 140, 230), max(1, int((1.6 - i * 0.4) * u)))


def motif_bolt(d, S):
    u = S / 24.0
    G.poly(d, [(13 * u, 3.6 * u), (8 * u, 12 * u), (11.4 * u, 12 * u), (9.6 * u, 20 * u), (16.4 * u, 10.6 * u),
              (12.8 * u, 10.6 * u)], fill=(250, 236, 120), outline=(170, 150, 40), width=max(1, int(0.9 * u)))
    G.sparkle(d, 6 * u, 6 * u, 1.2 * u, (255, 250, 200))
    G.sparkle(d, 18.4 * u, 17 * u, 1.2 * u, (255, 250, 200))


def motif_dragon(d, S):
    u = S / 24.0
    G.poly(d, [(5 * u, 9 * u), (10 * u, 5 * u), (14 * u, 8 * u), (12 * u, 12 * u), (6 * u, 13 * u)],
           fill=(200, 80, 50), outline=(110, 36, 20), width=max(1, int(u)))
    G.poly(d, [(12 * u, 9 * u), (20 * u, 7 * u), (17 * u, 11 * u), (20.6 * u, 12.6 * u), (13 * u, 12.4 * u)],
           fill=(255, 170, 80))
    G.ellipse(d, [8 * u, 7.4 * u, 9.8 * u, 9.2 * u], fill=(255, 240, 180))
    G.poly(d, [(6 * u, 13 * u), (8 * u, 17 * u), (10 * u, 13.4 * u)], fill=(200, 80, 50))
    G.sparkle(d, 19 * u, 16 * u, 1.4 * u, (255, 200, 110))


def motif_cuirass(d, S):
    u = S / 24.0
    G.poly(d, [(7 * u, 5 * u), (12 * u, 7 * u), (17 * u, 5 * u), (18 * u, 12 * u), (15 * u, 19 * u), (9 * u, 19 * u), (6 * u, 12 * u)],
           fill=(190, 210, 240), outline=(90, 110, 146), width=max(1, int(1.1 * u)))
    G.line(d, [(12 * u, 7 * u), (12 * u, 19 * u)], (120, 142, 176), max(1, int(1.0 * u)))
    G.line(d, [(8 * u, 10 * u), (16 * u, 10 * u)], (120, 142, 176), max(1, int(1.0 * u)))
    G.line(d, [(8.6 * u, 14 * u), (15.4 * u, 14 * u)], (120, 142, 176), max(1, int(1.0 * u)))


def motif_holymallet(d, S):
    u = S / 24.0
    G.line(d, [(12 * u, 10 * u), (12 * u, 20 * u)], (150, 120, 60), max(1, int(1.8 * u)))
    G.rounded(d, [6.4 * u, 4.6 * u, 17.6 * u, 10 * u], 1.6 * u, (240, 226, 170), (140, 120, 60), max(1, int(u)))
    d_arc = d
    d_arc.arc([4 * u, 4 * u, 20 * u, 20 * u], start=200, end=340, fill=(255, 244, 190), width=max(1, int(1.1 * u)))
    G.sparkle(d, 5 * u, 15 * u, 1.2 * u, (255, 250, 210))
    G.sparkle(d, 19 * u, 15 * u, 1.2 * u, (255, 250, 210))


def motif_comet(d, S):
    u = S / 24.0
    G.ellipse(d, [10 * u, 10 * u, 18 * u, 18 * u], fill=(255, 150, 60), outline=(190, 80, 20), width=max(1, int(u)))
    G.ellipse(d, [12 * u, 12 * u, 15 * u, 15 * u], fill=(255, 240, 190))
    for i, off in enumerate((-2.4, 0, 2.4)):
        G.line(d, [(10 * u, (14 + off * 0.4) * u), (4 * u, (10 + off) * u)], (255, 190, 110), max(1, int((1.8 - i * 0.4) * u)))
    G.sparkle(d, 19 * u, 6 * u, 1.3 * u, (255, 220, 160))


def motif_hexward(d, S):
    u = S / 24.0
    pts = []
    for i in range(6):
        a = math.pi / 6 + i * math.pi / 3
        pts.append((12 * u + math.cos(a) * 8.4 * u, 12 * u + math.sin(a) * 8.4 * u))
    G.poly(d, pts, fill=None, outline=(200, 160, 255), width=max(1, int(1.6 * u)))
    inner = []
    for i in range(6):
        a = math.pi / 6 + i * math.pi / 3
        inner.append((12 * u + math.cos(a) * 5.2 * u, 12 * u + math.sin(a) * 5.2 * u))
    G.poly(d, inner, fill=(120, 80, 190), outline=(230, 210, 255), width=max(1, int(0.9 * u)))
    G.sparkle(d, 12 * u, 12 * u, 1.6 * u, (250, 240, 255))


def motif_quadorb(d, S):
    u = S / 24.0
    G.ellipse(d, [4.6 * u, 4.6 * u, 19.4 * u, 19.4 * u], fill=(40, 60, 66), outline=(140, 210, 220), width=max(1, int(1.2 * u)))
    G.ellipse(d, [6 * u, 6 * u, 12 * u, 12 * u], fill=(255, 120, 80))     # 火
    G.ellipse(d, [12 * u, 6 * u, 18 * u, 12 * u], fill=(120, 200, 255))   # 水
    G.ellipse(d, [6 * u, 12 * u, 12 * u, 18 * u], fill=(160, 230, 120))   # 地
    G.ellipse(d, [12 * u, 12 * u, 18 * u, 18 * u], fill=(240, 240, 250))  # 風
    G.ellipse(d, [10.6 * u, 10.6 * u, 13.4 * u, 13.4 * u], fill=(255, 255, 255))


def motif_amprune(d, S):
    u = S / 24.0
    G.poly(d, [(12 * u, 4 * u), (17 * u, 20 * u), (7 * u, 20 * u)], fill=None, outline=(120, 230, 250), width=max(1, int(1.5 * u)))
    G.poly(d, [(12 * u, 8 * u), (15 * u, 18 * u), (9 * u, 18 * u)], fill=(80, 190, 214))
    G.line(d, [(12 * u, 12 * u), (12 * u, 20 * u)], (220, 250, 255), max(1, int(1.0 * u)))
    G.sparkle(d, 12 * u, 4 * u, 1.4 * u, (220, 250, 255))


def motif_crosshair(d, S):
    u = S / 24.0
    d.arc([5 * u, 5 * u, 19 * u, 19 * u], start=0, end=360, fill=(200, 240, 150), width=max(1, int(1.5 * u)))
    for (x1, y1, x2, y2) in ((12, 3.4, 12, 8.4), (12, 15.6, 12, 20.6), (3.4, 12, 8.4, 12), (15.6, 12, 20.6, 12)):
        G.line(d, [(x1 * u, y1 * u), (x2 * u, y2 * u)], (200, 240, 150), max(1, int(1.4 * u)))
    G.ellipse(d, [10.8 * u, 10.8 * u, 13.2 * u, 13.2 * u], fill=(240, 255, 210))


def motif_falcon(d, S):
    u = S / 24.0
    G.poly(d, [(12 * u, 6 * u), (4 * u, 10 * u), (6 * u, 13 * u), (12 * u, 10 * u), (18 * u, 13 * u), (20 * u, 10 * u)],
           fill=(230, 200, 120))
    G.poly(d, [(12 * u, 8 * u), (10 * u, 18 * u), (12 * u, 16 * u), (14 * u, 18 * u)], fill=(200, 168, 90))
    G.ellipse(d, [11 * u, 4.4 * u, 13 * u, 6.4 * u], fill=(230, 200, 120))
    G.sparkle(d, 6 * u, 5 * u, 1.2 * u, (255, 240, 190))


def motif_lute(d, S):
    u = S / 24.0
    G.ellipse(d, [6 * u, 11 * u, 14 * u, 19 * u], fill=(200, 110, 150), outline=(120, 50, 84), width=max(1, int(u)))
    G.ellipse(d, [8.6 * u, 13.6 * u, 11.4 * u, 16.4 * u], fill=(60, 24, 40))
    G.line(d, [(12.6 * u, 12 * u), (18.6 * u, 4.6 * u)], (150, 84, 116), max(1, int(1.6 * u)))
    G.rounded(d, [17.6 * u, 3.4 * u, 20.4 * u, 6 * u], 0.9 * u, (150, 84, 116))
    d.arc([3.4 * u, 3.4 * u, 20.6 * u, 20.6 * u], start=250, end=330, fill=(255, 170, 210), width=max(1, int(1.1 * u)))


def motif_warnote(d, S):
    u = S / 24.0
    blue = (150, 200, 255)
    G.ellipse(d, [7 * u, 13 * u, 11.4 * u, 17.2 * u], fill=blue)
    G.line(d, [(11.2 * u, 14.8 * u), (11.2 * u, 5.4 * u)], blue, max(1, int(1.4 * u)))
    G.poly(d, [(11.2 * u, 5.4 * u), (16.6 * u, 7 * u), (16.6 * u, 10 * u), (11.2 * u, 8.4 * u)], fill=blue)
    d.arc([3.6 * u, 12 * u, 20.4 * u, 22 * u], start=200, end=340, fill=(110, 160, 230), width=max(1, int(1.1 * u)))
    G.sparkle(d, 18 * u, 4.6 * u, 1.3 * u, (220, 238, 255))


G.MOTIFS.update({
    "whirl": motif_whirl, "will": motif_will, "cloudarrow": motif_cloudarrow, "hawk": motif_hawk,
    "prayer": motif_prayer, "faithheart": motif_faithheart, "coinbag": motif_coinbag, "cart": motif_cart,
    "shadow": motif_shadow, "bolt": motif_bolt, "dragon": motif_dragon, "cuirass": motif_cuirass,
    "holymallet": motif_holymallet, "comet": motif_comet, "hexward": motif_hexward, "quadorb": motif_quadorb,
    "amprune": motif_amprune, "crosshair": motif_crosshair, "falcon": motif_falcon, "lute": motif_lute,
    "warnote": motif_warnote,
})

HAVE_SC = {9523: 1454, 9533: 1455, 9536: 1456, 9539: 1457}
# 狀態圖檔名須與 stateiconimginfo 引用的 SC 名一致（9536 技能名與 SC 名不同）
SC_EN = {9523: "FR_RENEW", 9533: "FR_ARCANE_BARRIER", 9536: "FR_HUNTERS_MARK", 9539: "FR_BATTLE_VOICE"}


def main():
    assert set(HAVE_SC) <= {s["sid"] for s in SKILLS}
    for cfg in SKILLS:
        d = os.path.join(OUT_ROOT, cfg["skill"])
        os.makedirs(os.path.join(d, "item"), exist_ok=True)
        os.makedirs(os.path.join(d, "collection"), exist_ok=True)
        G.skill_icon(cfg, 24).save(os.path.join(d, cfg["skill"] + ".bmp"), "BMP")
        G.book_icon_local(cfg, 24).save(os.path.join(d, "item", cfg["book"] + ".bmp"), "BMP")
        G.book_icon_local(cfg, 75).save(os.path.join(d, "collection", cfg["book"] + ".bmp"), "BMP")
        if cfg["sid"] in HAVE_SC:
            sd = os.path.join(d, "stateicon")
            os.makedirs(sd, exist_ok=True)
            S = 32 * G.SS
            img = G.background(S, cfg["bg"][0], cfg["bg"][1], cfg["glow"])
            dd = ImageDraw.Draw(img, "RGBA")
            G.MOTIFS[cfg["motif"]](dd, S)
            img.convert("RGBA").resize((32, 32), Image.LANCZOS).save(os.path.join(sd, SC_EN[cfg["sid"]] + ".tga"), "TGA")
        G.preview(cfg, os.path.join(d, "preview.png"))
        print("產出", cfg["skill"], cfg["book"], "OK")

    cell, pad = 96, 10
    n = len(SKILLS)
    sheet = Image.new("RGB", (pad + n * (cell + pad), pad + (cell + pad) * 2 + 24), (20, 22, 28))
    for i, cfg in enumerate(SKILLS):
        s = G.skill_icon(cfg, 24).resize((cell, cell), Image.NEAREST)
        b = G.book_icon_local(cfg, 24).resize((cell, cell), Image.NEAREST)
        sheet.paste(s, (pad + i * (cell + pad), pad))
        sheet.paste(b, (pad + i * (cell + pad), pad * 2 + cell))
    sheet.save(os.path.join(OUT_ROOT, "preview_class_skills_1_2.png"))
    print("產出 client_assets/preview_class_skills_1_2.png")


if __name__ == "__main__":
    main()
