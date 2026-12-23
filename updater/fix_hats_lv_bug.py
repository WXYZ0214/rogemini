# -*- coding: utf-8 -*-
"""39090 獎盃加 LV；39091 bug 王冠重繪更乾淨好看，並寫入客戶端。"""
from __future__ import annotations

import ctypes
import struct
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_custom_item_icons import UI  # noqa: E402
from apply_proto_hats_39090 import (  # noqa: E402
    ACC,
    ACC_ACP,
    FEMALE,
    FEMALE_ACP,
    FREERO,
    MALE,
    MALE_ACP,
    MAGENTA,
    deploy_wear,
    fit_magenta,
    save_bmp_rgb,
    write_spr,
)

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
DBG = ROOT / "updater" / "_proto_out"


def find_font(size: int):
    for p in (
        r"C:\Windows\Fonts\impact.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\msjhbd.ttc",
    ):
        if Path(p).is_file():
            try:
                return ImageFont.truetype(p, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def outline_text(draw, xy, text, font, fill, outline, ow=2):
    x, y = xy
    for dx in range(-ow, ow + 1):
        for dy in range(-ow, ow + 1):
            if dx == 0 and dy == 0:
                continue
            draw.text((x + dx, y + dy), text, font=font, fill=outline)
    draw.text((x, y), text, font=font, fill=fill)


def patch_trophy_lv(src: Path) -> Image.Image:
    """在獎盃藍徽章旁加 LV（青色＋深藍邊，對齊原本 1 的色感）。"""
    im = Image.open(src).convert("RGBA")
    d = ImageDraw.Draw(im)
    font_lv = find_font(11)
    font_1 = find_font(16)
    # 大約在畫面中央偏上的藍徽章位置畫 LV1
    # 先蓋一小塊深藍圓，再寫 LV1，避免舊 1 殘影打架
    cx, cy = im.size[0] // 2, im.size[1] // 2 + 2
    d.ellipse((cx - 14, cy - 12, cx + 14, cy + 12), fill=(30, 110, 190, 255), outline=(255, 255, 255, 255))
    text = "LV1"
    bb = d.textbbox((0, 0), text, font=font_lv)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    outline_text(
        d,
        (cx - tw // 2, cy - th // 2 - 1),
        text,
        font_lv,
        fill=(210, 245, 255),
        outline=(15, 50, 110),
        ow=2,
    )
    # harden
    px = im.load()
    for y in range(im.size[1]):
        for x in range(im.size[0]):
            r, g, b, a = px[x, y]
            if a < 100:
                px[x, y] = (0, 0, 0, 0)
            else:
                px[x, y] = (r, g, b, 255)
    return im


def redesign_bug_crown(size=(96, 72)) -> Image.Image:
    """乾淨暗黑王冠＋紅寶石甲蟲，少雜訊故障條。"""
    W, H = size
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    cx, cy = W // 2, H // 2 + 4

    # soft magenta halo (solid ring, not noise)
    for r, col in ((34, (255, 80, 160, 90)), (28, (200, 40, 120, 140))):
        d.ellipse((cx - r, cy - r + 4, cx + r, cy + r - 2), outline=col[:3] + (255,), width=3)

    # crown band
    d.rounded_rectangle((cx - 28, cy, cx + 28, cy + 14), radius=3, fill=(45, 40, 70), outline=(255, 255, 255), width=2)
    # metallic highlight
    d.rectangle((cx - 26, cy + 2, cx + 26, cy + 5), fill=(90, 80, 130))

    # spikes
    spikes = [(-22, -18), (-11, -26), (0, -32), (11, -26), (22, -18)]
    for ox, tip in spikes:
        d.polygon(
            [
                (cx + ox - 6, cy + 2),
                (cx + ox + 6, cy + 2),
                (cx + ox, cy + tip),
            ],
            fill=(55, 50, 85),
            outline=(255, 255, 255),
        )
        # tip jewel
        d.ellipse((cx + ox - 2, cy + tip - 1, cx + ox + 2, cy + tip + 3), fill=(255, 70, 140), outline=(255, 255, 255))

    # center red beetle (clear)
    bx, by = cx, cy + 4
    d.ellipse((bx - 8, by - 5, bx + 8, by + 7), fill=(220, 40, 80), outline=(255, 255, 255), width=2)  # body
    d.ellipse((bx - 5, by - 10, bx + 5, by - 2), fill=(255, 70, 110), outline=(255, 255, 255), width=1)  # head
    d.ellipse((bx - 3, by - 8, bx - 1, by - 6), fill=(255, 255, 255))
    d.ellipse((bx + 1, by - 8, bx + 3, by - 6), fill=(255, 255, 255))
    # antennae
    d.line((bx - 3, by - 10, bx - 7, by - 15), fill=(255, 255, 255), width=2)
    d.line((bx + 3, by - 10, bx + 7, by - 15), fill=(255, 255, 255), width=2)
    d.ellipse((bx - 8, by - 16, bx - 6, by - 14), fill=(255, 90, 150))
    d.ellipse((bx + 6, by - 16, bx + 8, by - 14), fill=(255, 90, 150))
    # legs
    for ox in (-7, -3, 3, 7):
        d.line((bx + ox, by + 5, bx + ox + (2 if ox > 0 else -2), by + 11), fill=(255, 255, 255), width=2)

    # tiny sparkles
    for sx, sy in ((12, 18), (W - 14, 20), (18, H - 14), (W - 16, H - 16)):
        d.line((sx - 3, sy, sx + 3, sy), fill=(255, 180, 220), width=2)
        d.line((sx, sy - 3, sx, sy + 3), fill=(255, 180, 220), width=2)

    px = im.load()
    for y in range(H):
        for x in range(W):
            r, g, b, a = px[x, y]
            if a < 80:
                px[x, y] = (0, 0, 0, 0)
            else:
                px[x, y] = (r, g, b, 255)
    return im


def bug_icon_24(wear: Image.Image) -> Image.Image:
    return fit_magenta(wear, (24, 24), nearest=True)


def bug_coll_75(wear: Image.Image) -> Image.Image:
    # larger presentation on dark magenta-safe canvas
    canvas = Image.new("RGBA", (75, 100), (*MAGENTA, 255))
    tmp = wear.copy()
    tmp.thumbnail((70, 78), Image.Resampling.NEAREST)
    ox = (75 - tmp.size[0]) // 2
    oy = 8
    canvas.paste(tmp, (ox, oy), tmp)
    # title bar feel
    d = ImageDraw.Draw(canvas)
    font = find_font(12)
    outline_text(d, (12, 82), "BUG之王", font, fill=(255, 220, 120), outline=(80, 20, 40), ow=1)
    # magenta flatten
    out = Image.new("RGB", (75, 100), MAGENTA)
    p = canvas.load()
    o = out.load()
    for y in range(100):
        for x in range(75):
            r, g, b, a = p[x, y]
            if a < 40 or (abs(r - 255) + abs(g - 0) + abs(b - 255) < 40):
                o[x, y] = MAGENTA
            else:
                o[x, y] = (r, g, b)
    return out


def main() -> None:
    act_tpl = FREERO / "data" / "sprite" / ACC / MALE / f"{MALE}_c_18y_hat_tw.act"
    act_bytes = act_tpl.read_bytes()

    # --- 39090 LV ---
    t_src = DBG / "39090_wear.png"
    trophy = patch_trophy_lv(t_src)
    trophy.save(DBG / "39090_wear_lv.png")
    deploy_wear(
        {"accname": "_C_Fastest_Farm_Legend", "view": 2827},
        trophy,
        act_bytes,
    )
    # also refresh bag icon slightly? keep bag; update collection optional - skip bag for trophy

    # --- 39091 redesign ---
    bug = redesign_bug_crown((96, 72))
    bug.save(DBG / "39091_wear.png")
    deploy_wear({"accname": "_C_Bug_King", "view": 2828}, bug, act_bytes)

    bmp24 = bug_icon_24(bug)
    bmp75 = bug_coll_75(bug)
    bmp24.save(DBG / "39091_24.bmp")
    bmp75.save(DBG / "39091_75.bmp")
    for ui in (UI["unicode"], UI["desktop"], UI["web"]):
        save_bmp_rgb(FREERO / "data" / "texture" / ui / "item" / "rift_39091.bmp", bmp24)
        save_bmp_rgb(FREERO / "data" / "texture" / ui / "collection" / "rift_39091.bmp", bmp75)

    # also update 39090 collection/wear preview consistency: refresh collection badge? optional
    # Update trophy collection 75: draw LV on coll if exists
    coll90 = DBG / "39090_75.bmp"
    if coll90.exists():
        c = Image.open(coll90).convert("RGBA")
        # paste small LV onto center-ish of collection
        d = ImageDraw.Draw(c)
        font = find_font(14)
        outline_text(d, (22, 40), "LV1", font, fill=(210, 245, 255), outline=(15, 50, 110), ow=2)
        # to magenta bmp
        out = Image.new("RGB", (75, 100), MAGENTA)
        p = c.load()
        o = out.load()
        for y in range(100):
            for x in range(75):
                r, g, b, a = p[x, y]
                if a < 40:
                    o[x, y] = MAGENTA
                else:
                    o[x, y] = (r, g, b)
        for ui in (UI["unicode"], UI["desktop"], UI["web"]):
            save_bmp_rgb(FREERO / "data" / "texture" / ui / "collection" / "rift_39090.bmp", out)
        out.save(DBG / "39090_75_lv.bmp")

    print("OK: 39090 LV + 39091 redesigned")


if __name__ == "__main__":
    main()
