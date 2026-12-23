# -*- coding: utf-8 -*-
"""
製作兩頂頭頂浮動文字 Costume：
  39090 (服飾)最速練功傳說  View 2827  AccName _C_Fastest_Farm_Legend
  39091 (服飾)bug之王        View 2828  AccName _C_Bug_King

以 C_18y_Hat_TW 的 spr/act 為模板（單幀頭頂浮動）。
只寫入 Pandas item_db 與 自由仙境 data／System；不發布、不部署開服。
"""
from __future__ import annotations

import ctypes
import re
import shutil
import struct
import sys
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_custom_item_icons import ITEM, UI  # noqa: E402

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
FREERO = Path(r"C:\Users\adi\Desktop\自由仙境")
DI = FREERO / "data" / "luafiles514" / "lua files" / "datainfo"
ACC_FOLDER = "악세사리".encode("cp949").decode("latin-1")  # ¾Ç¼¼»ç¸®
MALE = "남".encode("cp949").decode("latin-1")  # ³²
FEMALE = "여".encode("cp949").decode("latin-1")  # ¿©
SPRITE_ACC = FREERO / "data" / "sprite" / ACC_FOLDER
TEMPLATE_SPR = SPRITE_ACC / MALE / f"{MALE}_c_18y_hat_tw.spr"
TEMPLATE_ACT = SPRITE_ACC / MALE / f"{MALE}_c_18y_hat_tw.act"

# 台版 freero CreateFileA：CP949 路徑會走 MultiByteToWideChar(ACP/950)
# 악세사리→學撮餌葬、남→陴、여→罹（同 robe 的 煎粽 鏡像）
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_MultiByteToWideChar = _kernel32.MultiByteToWideChar
_MultiByteToWideChar.argtypes = [
    ctypes.c_uint,
    ctypes.c_ulong,
    ctypes.c_char_p,
    ctypes.c_int,
    ctypes.c_wchar_p,
    ctypes.c_int,
]
_MultiByteToWideChar.restype = ctypes.c_int


def _mbcs_to_unicode(raw: bytes, codepage: int = 0) -> str:
    n = _MultiByteToWideChar(codepage, 0, raw, len(raw), None, 0)
    if n <= 0:
        raise ctypes.WinError(ctypes.get_last_error())
    buf = ctypes.create_unicode_buffer(n)
    if _MultiByteToWideChar(codepage, 0, raw, len(raw), buf, n) <= 0:
        raise ctypes.WinError(ctypes.get_last_error())
    return buf.value


def _component_to_acp(name: str) -> str:
    raw = name.encode("latin-1")
    if all(b < 128 for b in raw):
        return name
    return _mbcs_to_unicode(raw, 0)


ACC_FOLDER_ACP = _component_to_acp(ACC_FOLDER)
MALE_ACP = _component_to_acp(MALE)
FEMALE_ACP = _component_to_acp(FEMALE)
SPRITE_ACC_ACP = FREERO / "data" / "sprite" / ACC_FOLDER_ACP

ITEMS = [
    {
        "id": 39090,
        "aegis": "C_Fastest_Farm_Legend",
        "name": "(服飾)最速練功傳說",
        "view": 2827,
        "enum": "ACCESSORY_C_Fastest_Farm_Legend",
        "accname": "_C_Fastest_Farm_Legend",
        "theme": "speed",
        "resource": "rift_39090",
        "desc_extra": "頭頂浮動文字帽：最速練功傳說",
    },
    {
        "id": 39091,
        "aegis": "C_Bug_King",
        "name": "(服飾)bug之王",
        "view": 2828,
        "enum": "ACCESSORY_C_Bug_King",
        "accname": "_C_Bug_King",
        "theme": "bugking",
        "resource": "rift_39091",
        "desc_extra": "頭頂浮動文字帽：bug之王",
    },
]

OUTLINE = (255, 255, 255)
MAGENTA = (255, 0, 255)
# 比慶開服 82×54 大一點，中文才看得清（act 對位仍可共用）
FINAL_SIZE = (128, 80)
HIRES = (384, 240)  # 3x 再縮


def find_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        (r"C:\Windows\Fonts\msjhbd.ttc", 0),
        (r"C:\Windows\Fonts\msyhbd.ttc", 0),
        (r"C:\Windows\Fonts\msjh.ttc", 0),
        (r"C:\Windows\Fonts\arialbd.ttf", 0),
        (r"C:\Windows\Fonts\impact.ttf", 0),
    ]
    for p, idx in candidates:
        if Path(p).is_file():
            try:
                return ImageFont.truetype(p, size=size, index=idx)
            except OSError:
                continue
    return ImageFont.load_default()


def find_latin_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for p in (
        r"C:\Windows\Fonts\impact.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\comicbd.ttf",
    ):
        if Path(p).is_file():
            try:
                return ImageFont.truetype(p, size=size)
            except OSError:
                continue
    return find_font(size)


def soft_outline(draw: ImageDraw.ImageDraw, xy, text: str, font, fill, radius: int = 4):
    x, y = xy
    # soft white glow
    for r in range(radius, 0, -1):
        col = (255, 255, 255, max(40, 220 - r * 35))
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if dx * dx + dy * dy > r * r:
                    continue
                if dx == 0 and dy == 0:
                    continue
                draw.text((x + dx, y + dy), text, font=font, fill=col[:3])
    # hard outline
    for dx in range(-2, 3):
        for dy in range(-2, 3):
            if abs(dx) + abs(dy) == 0:
                continue
            draw.text((x + dx, y + dy), text, font=font, fill=OUTLINE)
    draw.text((x, y), text, font=font, fill=fill)


def gradient_text(
    base: Image.Image,
    xy,
    text: str,
    font,
    fill_top: tuple[int, int, int],
    fill_bot: tuple[int, int, int],
    glow: tuple[int, int, int] | None = None,
    radius: int = 5,
    outline_w: int = 4,
):
    """厚描邊＋實心漸層（不透）、可加外層柔光。"""
    x, y = xy
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if glow:
        for r in range(radius + 3, 1, -1):
            a = min(255, 90 + (radius + 3 - r) * 25)
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    if dx * dx + dy * dy > r * r:
                        continue
                    d.text((x + dx, y + dy), text, font=font, fill=(*glow, a))
    for dx in range(-outline_w, outline_w + 1):
        for dy in range(-outline_w, outline_w + 1):
            if dx * dx + dy * dy > outline_w * outline_w:
                continue
            if dx == 0 and dy == 0:
                continue
            d.text((x + dx, y + dy), text, font=font, fill=(255, 255, 255, 255))
    for dx in range(-(outline_w + 1), outline_w + 2):
        for dy in range(-(outline_w + 1), outline_w + 2):
            dist = dx * dx + dy * dy
            if dist > (outline_w + 1) * (outline_w + 1) or dist <= outline_w * outline_w:
                continue
            d.text((x + dx, y + dy), text, font=font, fill=(255, 180, 210, 255))

    bbox = d.textbbox((x, y), text, font=font)
    w = max(1, bbox[2] - bbox[0])
    h = max(1, bbox[3] - bbox[1])
    grad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grad)
    for row in range(h):
        t = row / max(1, h - 1)
        mid = 1.0 - abs(t - 0.28) * 0.18
        r = int(fill_top[0] * (1 - t) + fill_bot[0] * t)
        g = int(fill_top[1] * (1 - t) + fill_bot[1] * t)
        b = int(fill_top[2] * (1 - t) + fill_bot[2] * t)
        r = min(255, int(r * mid + 40 * (1 - mid)))
        g = min(255, int(g * mid + 20 * (1 - mid)))
        b = min(255, int(b * mid + 30 * (1 - mid)))
        gdraw.line([(0, row), (w, row)], fill=(r, g, b, 255))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).text((0, 0), text, font=font, fill=255)
    fill_layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    fill_layer.paste(grad, (bbox[0], bbox[1]), mask)
    out = Image.alpha_composite(layer, fill_layer)
    base.alpha_composite(out)


def draw_poring_hires(im: Image.Image, cx: int, cy: int, scale: int = 3):
    d = ImageDraw.Draw(im)
    s = scale
    d.ellipse((cx - 7 * s, cy - 5 * s, cx + 7 * s, cy + 8 * s), fill=(255, 130, 175, 255), outline=(255, 255, 255, 255), width=s)
    d.ellipse((cx - 6 * s, cy + 1 * s, cx - 3 * s, cy + 3 * s), fill=(255, 80, 130, 255))
    d.ellipse((cx + 3 * s, cy + 1 * s, cx + 6 * s, cy + 3 * s), fill=(255, 80, 130, 255))
    d.ellipse((cx - 3 * s, cy - 1 * s, cx - 1 * s, cy + 2 * s), fill=(40, 30, 50, 255))
    d.ellipse((cx + 1 * s, cy - 1 * s, cx + 3 * s, cy + 2 * s), fill=(40, 30, 50, 255))
    d.ellipse((cx - 3 * s, cy - 1 * s, cx - 2 * s, cy), fill=(255, 255, 255, 255))
    d.polygon(
        [(cx - 5 * s, cy - 5 * s), (cx + 5 * s, cy - 5 * s), (cx, cy - 14 * s)],
        fill=(220, 100, 200, 255),
        outline=(255, 255, 255, 255),
    )
    d.rectangle((cx - 5 * s, cy - 6 * s, cx + 5 * s, cy - 4 * s), fill=(255, 200, 80, 255), outline=(255, 255, 255, 255))
    d.ellipse((cx - s, cy - 15 * s, cx + s, cy - 13 * s), fill=(255, 70, 120, 255))


def draw_lightning(im: Image.Image, x: int, y: int, scale: int = 3, color=(80, 220, 255)):
    d = ImageDraw.Draw(im)
    s = scale
    pts = [
        (x, y),
        (x + 4 * s, y + 5 * s),
        (x + 1 * s, y + 5 * s),
        (x + 5 * s, y + 12 * s),
        (x - 1 * s, y + 6 * s),
        (x + 2 * s, y + 6 * s),
    ]
    d.polygon(pts, fill=(*color, 255), outline=(255, 255, 255, 255))


def draw_crown(im: Image.Image, cx: int, cy: int, scale: int = 3):
    d = ImageDraw.Draw(im)
    s = scale
    d.rounded_rectangle(
        (cx - 10 * s, cy, cx + 10 * s, cy + 4 * s),
        radius=s,
        fill=(255, 190, 70, 255),
        outline=(255, 255, 255, 255),
        width=max(1, s // 2),
    )
    for ox, tip in ((-8, -8), (-3, -11), (3, -11), (8, -8)):
        d.polygon(
            [
                (cx + ox * s - 2 * s, cy + s),
                (cx + ox * s + 2 * s, cy + s),
                (cx + ox * s, cy + tip * s),
            ],
            fill=(255, 170, 50, 255),
            outline=(255, 255, 255, 255),
        )
    for ox, col in ((-6, (255, 70, 120)), (0, (200, 120, 255)), (6, (255, 100, 180))):
        d.ellipse(
            (cx + ox * s - s, cy + s, cx + ox * s + s, cy + 3 * s),
            fill=(*col, 255),
            outline=(255, 255, 255, 255),
        )


def draw_bug(im: Image.Image, cx: int, cy: int, scale: int = 3):
    d = ImageDraw.Draw(im)
    s = scale
    d.ellipse((cx - 6 * s, cy - 3 * s, cx + 6 * s, cy + 5 * s), fill=(255, 130, 190, 255), outline=(255, 255, 255, 255), width=s)
    d.ellipse((cx - 4 * s, cy - 7 * s, cx + 4 * s, cy - 1 * s), fill=(230, 100, 170, 255), outline=(255, 255, 255, 255), width=max(1, s // 2))
    d.ellipse((cx - 3 * s, cy - 5 * s, cx - s, cy - 3 * s), fill=(255, 255, 255, 255))
    d.ellipse((cx + s, cy - 5 * s, cx + 3 * s, cy - 3 * s), fill=(255, 255, 255, 255))
    for ox in (-5, -2, 2, 5):
        d.line((cx + ox * s, cy + 3 * s, cx + ox * s + (1 if ox > 0 else -1) * s, cy + 7 * s), fill=(255, 255, 255, 255), width=s)


def draw_speed_lines(im: Image.Image, y0: int, y1: int, scale: int = 3):
    d = ImageDraw.Draw(im)
    for i, (x, y, L) in enumerate(((8, y0 + 10, 18), (12, y0 + 28, 14), (6, y1 - 20, 16), (HIRES[0] - 30, y0 + 16, 20))):
        col = (255, 150, 190, 255) if i % 2 == 0 else (220, 140, 255, 255)
        d.line((x, y, x + L * scale // 3, y), fill=col, width=max(2, scale))


def draw_heart_hires(im: Image.Image, cx: int, cy: int, scale: int = 3, color=(255, 90, 140)):
    d = ImageDraw.Draw(im)
    s = scale
    d.ellipse((cx - 5 * s, cy - 3 * s, cx, cy + 2 * s), fill=(*color, 255), outline=(255, 255, 255, 255), width=max(1, s // 2))
    d.ellipse((cx, cy - 3 * s, cx + 5 * s, cy + 2 * s), fill=(*color, 255), outline=(255, 255, 255, 255), width=max(1, s // 2))
    d.polygon(
        [(cx - 5 * s, cy), (cx + 5 * s, cy), (cx, cy + 6 * s)],
        fill=(*color, 255),
        outline=(255, 255, 255, 255),
    )


def draw_ribbon(im: Image.Image, cx: int, cy: int, scale: int = 3):
    d = ImageDraw.Draw(im)
    s = scale
    d.ellipse((cx - 8 * s, cy - 3 * s, cx - 1 * s, cy + 3 * s), fill=(255, 100, 160, 255), outline=(255, 255, 255, 255), width=s)
    d.ellipse((cx + 1 * s, cy - 3 * s, cx + 8 * s, cy + 3 * s), fill=(255, 100, 160, 255), outline=(255, 255, 255, 255), width=s)
    d.ellipse((cx - 2 * s, cy - 2 * s, cx + 2 * s, cy + 2 * s), fill=(255, 200, 80, 255), outline=(255, 255, 255, 255), width=max(1, s // 2))
    d.polygon([(cx - 1 * s, cy + 2 * s), (cx - 4 * s, cy + 8 * s), (cx, cy + 4 * s)], fill=(220, 60, 120, 255), outline=(255, 255, 255, 255))
    d.polygon([(cx + 1 * s, cy + 2 * s), (cx + 4 * s, cy + 8 * s), (cx, cy + 4 * s)], fill=(220, 60, 120, 255), outline=(255, 255, 255, 255))


def draw_soft_cloud(im: Image.Image, cx: int, cy: int, scale: int = 3):
    d = ImageDraw.Draw(im)
    s = scale
    blobs = [(-18, 0, 16), (0, -4, 18), (18, 0, 16), (-8, 6, 14), (10, 6, 14)]
    for ox, oy, r in blobs:
        d.ellipse(
            (cx + (ox - r) * s // 3, cy + (oy - r) * s // 3, cx + (ox + r) * s // 3, cy + (oy + r) * s // 3),
            fill=(255, 185, 215, 255),
            outline=(255, 255, 255, 255),
            width=max(1, s // 2),
        )


def render_hat_rgba(item: dict) -> Image.Image:
    """依遊戲截圖修正：高對比實心字＋粗白邊、少粉雲蓋字、不做柔光（避免 SPR 調色盤糊掉）。"""
    W, H = FINAL_SIZE  # 直接畫目標尺寸，避免 LANCZOS 糊邊
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    theme = item.get("theme", "speed")

    def crisp_text(xy, text, font, fill, outline=(255, 255, 255), ow=2):
        x, y = xy
        # 黑外框再白框，字才站得住
        for dx in range(-(ow + 1), ow + 2):
            for dy in range(-(ow + 1), ow + 2):
                if dx * dx + dy * dy > (ow + 1) * (ow + 1):
                    continue
                d.text((x + dx, y + dy), text, font=font, fill=(80, 20, 50))
        for dx in range(-ow, ow + 1):
            for dy in range(-ow, ow + 1):
                if dx == 0 and dy == 0:
                    continue
                if abs(dx) == ow or abs(dy) == ow or (abs(dx) + abs(dy) <= ow + 1):
                    d.text((x + dx, y + dy), text, font=font, fill=outline)
        d.text((x, y), text, font=font, fill=fill)

    def heart(cx, cy, s=4, col=(220, 40, 100)):
        d.ellipse((cx - s, cy - s // 2, cx, cy + s // 2), fill=col, outline=(255, 255, 255))
        d.ellipse((cx, cy - s // 2, cx + s, cy + s // 2), fill=col, outline=(255, 255, 255))
        d.polygon([(cx - s, cy), (cx + s, cy), (cx, cy + s + 2)], fill=col, outline=(255, 255, 255))

    def ribbon(cx, cy):
        d.ellipse((cx - 10, cy - 4, cx - 1, cy + 4), fill=(230, 50, 120), outline=(255, 255, 255))
        d.ellipse((cx + 1, cy - 4, cx + 10, cy + 4), fill=(230, 50, 120), outline=(255, 255, 255))
        d.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), fill=(255, 200, 60), outline=(255, 255, 255))

    def mini_poring(cx, cy):
        d.ellipse((cx - 8, cy - 5, cx + 8, cy + 8), fill=(255, 120, 170), outline=(255, 255, 255))
        d.ellipse((cx - 4, cy - 1, cx - 1, cy + 2), fill=(40, 30, 40))
        d.ellipse((cx + 1, cy - 1, cx + 4, cy + 2), fill=(40, 30, 40))
        d.polygon([(cx - 5, cy - 5), (cx + 5, cy - 5), (cx, cy - 14)], fill=(200, 80, 200), outline=(255, 255, 255))

    def mini_crown(cx, cy):
        d.rectangle((cx - 10, cy, cx + 10, cy + 4), fill=(230, 160, 40), outline=(255, 255, 255))
        for ox, tip in ((-7, -7), (0, -10), (7, -7)):
            d.polygon([(cx + ox - 3, cy + 1), (cx + ox + 3, cy + 1), (cx + ox, cy + tip)], fill=(240, 170, 50), outline=(255, 255, 255))

    if theme == "speed":
        # 淺粉底只在字下方一條，不蓋住字形
        d.rounded_rectangle((8, 28, W - 8, H - 6), radius=10, fill=(255, 210, 230), outline=(255, 255, 255))
        ribbon(W // 2, 8)
        mini_poring(14, 18)
        heart(W - 14, 18, 5, (220, 40, 110))
        heart(18, H - 12, 4, (200, 50, 130))
        heart(W - 18, H - 12, 4, (180, 40, 150))

        font_big = find_font(22)
        font_sub = find_font(16)
        # 最速：深紅玫實心
        bb = d.textbbox((0, 0), "最速", font=font_big)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        crisp_text(((W - tw) // 2, 30), "最速", font_big, (180, 20, 90), ow=2)
        bb2 = d.textbbox((0, 0), "練功傳說", font=font_sub)
        tw2 = bb2[2] - bb2[0]
        crisp_text(((W - tw2) // 2, 30 + th - 2), "練功傳說", font_sub, (160, 30, 100), ow=2)
    else:
        d.rounded_rectangle((8, 26, W - 8, H - 6), radius=10, fill=(230, 200, 245), outline=(255, 255, 255))
        mini_crown(W // 2, 6)
        ribbon(16, 14)
        ribbon(W - 16, 14)
        heart(20, H - 12, 5, (160, 40, 180))
        heart(W - 20, H - 12, 5, (220, 40, 120))

        font_en = find_latin_font(28)
        font_cn = find_font(18)
        bb = d.textbbox((0, 0), "BUG", font=font_en)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        # 深紫實心，對比高才不糊
        crisp_text(((W - tw) // 2, 28), "BUG", font_en, (120, 20, 140), ow=2)
        bb2 = d.textbbox((0, 0), "之王", font=font_cn)
        tw2 = bb2[2] - bb2[0]
        crisp_text(((W - tw2) // 2, 28 + th - 4), "之王", font_cn, (140, 30, 120), ow=2)

    # 強制二值化邊緣：半透明全砍，只留實色
    px = im.load()
    for y in range(H):
        for x in range(W):
            r, g, b, a = px[x, y]
            if a < 200:
                px[x, y] = (0, 0, 0, 0)
            else:
                px[x, y] = (r, g, b, 255)
    return im



def rle_index0(raw: bytes) -> bytes:
    out = bytearray()
    i = 0
    n = len(raw)
    while i < n:
        v = raw[i]
        if v == 0:
            run = 0
            while i < n and raw[i] == 0 and run < 255:
                run += 1
                i += 1
            out.append(0)
            out.append(run)
        else:
            out.append(v)
            i += 1
    return bytes(out)


def quantize_rgba(im: Image.Image) -> tuple[bytes, bytes, int, int]:
    """Return (rle_or_raw indexed, palette1024, w, h). index0 = transparent."""
    im = im.convert("RGBA")
    w, h = im.size
    # build palette: 0 = magenta/transparent key unused in indexed (0=transparent via RLE)
    colors: list[tuple[int, int, int]] = [(255, 0, 255)]  # index 0 unused visually
    index_map: dict[tuple[int, int, int], int] = {}
    px = im.load()
    raw = bytearray(w * h)
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 200:
                raw[y * w + x] = 0
                continue
            key = (r, g, b)
            if key not in index_map:
                if len(colors) >= 256:
                    # nearest
                    best_i, best_d = 1, 1e9
                    for i, (cr, cg, cb) in enumerate(colors):
                        if i == 0:
                            continue
                        d = (cr - r) ** 2 + (cg - g) ** 2 + (cb - b) ** 2
                        if d < best_d:
                            best_d, best_i = d, i
                    index_map[key] = best_i
                else:
                    index_map[key] = len(colors)
                    colors.append(key)
            raw[y * w + x] = index_map[key]
    while len(colors) < 256:
        colors.append((0, 0, 0))
    pal = bytearray()
    for r, g, b in colors:
        pal += bytes((r, g, b, 0))
    return bytes(raw), bytes(pal), w, h


def write_spr_single(path: Path, im: Image.Image) -> None:
    raw, pal, w, h = quantize_rgba(im)
    enc = rle_index0(raw)
    buf = bytearray()
    buf += b"SP"
    buf += struct.pack("<H", 0x201)
    buf += struct.pack("<HH", 1, 0)
    buf += struct.pack("<HHH", w, h, len(enc))
    buf += enc
    buf += pal
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(buf)


def deploy_sprites(item: dict, im: Image.Image) -> list[str]:
    written: list[str] = []
    # AccName 小寫／原樣 + ViewID（與 C_18y_Hat_TW 的 남_2015 同慣例；AccName 未載入時客戶端靠 ViewID）
    stems = [
        item["accname"].lower(),
        item["accname"],
        f"_{item['view']}",
    ]
    seen: set[str] = set()
    uniq: list[str] = []
    for s in stems:
        k = s.casefold()
        if k not in seen:
            seen.add(k)
            uniq.append(s)
    tmp = ROOT / "updater" / f"_tmp_{item['id']}.spr"
    write_spr_single(tmp, im)
    spr_bytes = tmp.read_bytes()
    act_bytes = TEMPLATE_ACT.read_bytes()
    f_act = SPRITE_ACC / FEMALE / f"{FEMALE}_c_18y_hat_tw.act"
    f_act_bytes = f_act.read_bytes() if f_act.is_file() else act_bytes

    for gender, gender_acp, actb in (
        (MALE, MALE_ACP, act_bytes),
        (FEMALE, FEMALE_ACP, f_act_bytes),
    ):
        d = SPRITE_ACC / gender
        d_acp = SPRITE_ACC_ACP / gender_acp
        d.mkdir(parents=True, exist_ok=True)
        d_acp.mkdir(parents=True, exist_ok=True)
        for stem in uniq:
            # latin-1 資料夾（網頁／部分工具）
            spr_path = d / f"{gender}{stem}.spr"
            act_path = d / f"{gender}{stem}.act"
            spr_path.write_bytes(spr_bytes)
            act_path.write_bytes(actb)
            written.append(str(spr_path))
            written.append(str(act_path))
            # ACP 資料夾（台版 freero CreateFileA；缺此會 Resource File Loading fail）
            spr_acp = d_acp / f"{gender_acp}{stem}.spr"
            act_acp = d_acp / f"{gender_acp}{stem}.act"
            spr_acp.write_bytes(spr_bytes)
            act_acp.write_bytes(actb)
            written.append(str(spr_acp))
            written.append(str(act_acp))
    tmp.unlink(missing_ok=True)
    return written


def extract_live_accessory_ids() -> dict[str, int]:
    data = (DI / "accessoryid.lub").read_bytes()
    # if already plaintext
    if not data.startswith(b"\x1bLua"):
        return {
            m.group(1): int(m.group(2))
            for m in re.finditer(r"(ACCESSORY_[A-Za-z0-9_]+)\s*=\s*(\d+)", data.decode("latin-1"))
        }
    pairs: dict[str, int] = {}
    for m in re.finditer(rb"(ACCESSORY_[A-Za-z0-9_]+)\x00\x03", data):
        enum = m.group(1).decode("ascii")
        if enum == "ACCESSORY_IDs":
            continue
        off = m.end()
        if off + 8 > len(data):
            continue
        val = struct.unpack_from("<d", data, off)[0]
        if val == int(val) and 1 <= val <= 20000:
            pairs[enum] = int(val)
    return pairs


def extract_live_accnames() -> dict[str, str]:
    """Prefer bak text AccNames; fill gaps from live bytecode."""
    out: dict[str, str] = {}
    bak = Path(
        r"D:\rogrf\data\luafiles514\lua files\datainfo\accname.lub.bak_grff_20260822_222020"
    )
    if bak.is_file():
        raw = bak.read_bytes().decode("latin-1")
        for m in re.finditer(
            r'\[ACCESSORY_IDs\.(ACCESSORY_[A-Za-z0-9_]+)\]\s*=\s*"([^"]*)"', raw
        ):
            out[m.group(1)] = m.group(2)
    bc = (DI / "accname.lub").read_bytes()
    if bc.startswith(b"\x1bLua"):
        for m in re.finditer(rb"ACCESSORY_[A-Za-z0-9_]+", bc):
            enum = m.group().decode("ascii")
            if enum == "ACCESSORY_IDs" or enum in out:
                continue
            rest = bc[m.end() : m.end() + 200]
            nm = re.search(rb"(_[\x20-\xff]{1,120})\x00", rest)
            if nm:
                out[enum] = nm.group(1).decode("latin-1")
    elif not bc.startswith(b"\x1bLua"):
        for m in re.finditer(
            r'\[ACCESSORY_IDs\.(ACCESSORY_[A-Za-z0-9_]+)\]\s*=\s*"([^"]*)"',
            bc.decode("latin-1"),
        ):
            out.setdefault(m.group(1), m.group(2))
    return out


def write_accessory_lubs(ids: dict[str, int], names: dict[str, str]) -> None:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    for base in ("accessoryid.lub", "accname.lub"):
        p = DI / base
        if p.exists():
            bak = DI / f"{base}.bak_float_hats_{ts}"
            if not bak.exists():
                shutil.copy2(p, bak)

    id_lines = ["ACCESSORY_IDs = {"]
    for enum, vid in sorted(ids.items(), key=lambda x: (x[1], x[0])):
        id_lines.append(f"\t{enum} = {vid},")
    id_lines.append("}")
    id_lines.append("")
    (DI / "accessoryid.lub").write_bytes("\n".join(id_lines).encode("latin-1"))

    name_lines = ["AccNameTable = {"]
    for enum, vid in sorted(ids.items(), key=lambda x: (x[1], x[0])):
        nm = names.get(enum)
        if nm is None:
            # fallback: _ + enum without ACCESSORY_
            nm = "_" + enum.replace("ACCESSORY_", "", 1)
        esc = nm.replace("\\", "\\\\").replace('"', '\\"')
        name_lines.append(f'\t[ACCESSORY_IDs.{enum}] = "{esc}",')
    name_lines.append("}")
    name_lines.append("")
    (DI / "accname.lub").write_bytes("\n".join(name_lines).encode("latin-1"))


def to_bmp_icon(im: Image.Image, size: tuple[int, int]) -> Image.Image:
    base = im.convert("RGBA")
    # thumbnail onto magenta
    canvas = Image.new("RGBA", size, (*MAGENTA, 255))
    tmp = base.copy()
    tmp.thumbnail(size, Image.Resampling.NEAREST)
    # transparent → magenta
    px = tmp.load()
    for y in range(tmp.size[1]):
        for x in range(tmp.size[0]):
            r, g, b, a = px[x, y]
            if a < 16:
                px[x, y] = (*MAGENTA, 255)
    x = (size[0] - tmp.size[0]) // 2
    y = (size[1] - tmp.size[1]) // 2
    canvas.paste(tmp, (x, y), tmp)
    return canvas.convert("RGB")


def deploy_icons(item: dict, hat_im: Image.Image) -> list[str]:
    written: list[str] = []
    res = item["resource"]
    bmp24 = to_bmp_icon(hat_im, (24, 24))
    bmp75 = to_bmp_icon(hat_im, (75, 100))
    # drop spr/act from apple template
    drop_spr = drop_act = None
    for folder in (ITEM["web"], ITEM["desktop"], ITEM["unicode"]):
        d = FREERO / "data" / "sprite" / folder
        for name in ("사과", "apple"):
            s, a = d / f"{name}.spr", d / f"{name}.act"
            if s.is_file() and a.is_file():
                drop_spr, drop_act = s, a
                break
        if drop_spr:
            break
    if not drop_spr:
        # any spr in web item folder
        d = FREERO / "data" / "sprite" / ITEM["web"]
        if d.is_dir():
            for s in d.glob("*.spr"):
                a = s.with_suffix(".act")
                if a.is_file():
                    drop_spr, drop_act = s, a
                    break

    for ui_name in (UI["unicode"], UI["desktop"], UI["web"]):
        for sub, img in (("item", bmp24), ("collection", bmp75)):
            path = FREERO / "data" / "texture" / ui_name / sub / f"{res}.bmp"
            path.parent.mkdir(parents=True, exist_ok=True)
            img.save(path, format="BMP")
            written.append(str(path))

    if drop_spr and drop_act:
        for item_name in (ITEM["unicode"], ITEM["desktop"], ITEM["web"]):
            d = FREERO / "data" / "sprite" / item_name
            d.mkdir(parents=True, exist_ok=True)
            for src, ext in ((drop_spr, ".spr"), (drop_act, ".act")):
                dst = d / f"{res}{ext}"
                shutil.copy2(src, dst)
                written.append(str(dst))
    return written


def patch_item_db(path: Path) -> None:
    text = path.read_text(encoding="utf-8-sig")
    if "C_Fastest_Farm_Legend" in text:
        print("item_db already has entries:", path)
        return
    block = """#=============================================================
# 自創頭頂浮動文字 Costume（最速練功傳說／bug之王）
#=============================================================
  - Id: 39090
    AegisName: C_Fastest_Farm_Legend
    Name: (服飾)最速練功傳說
    Type: Armor
    Buy: 0
    Weight: 0
    Locations:
      Costume_Head_Top: true
    ArmorLevel: 1
    EquipLevelMin: 1
    View: 2827
    Trade:
      NoDrop: true
      NoTrade: true
      NoSell: true
      NoAuction: true
  - Id: 39091
    AegisName: C_Bug_King
    Name: (服飾)bug之王
    Type: Armor
    Buy: 0
    Weight: 0
    Locations:
      Costume_Head_Top: true
    ArmorLevel: 1
    EquipLevelMin: 1
    View: 2828
    Trade:
      NoDrop: true
      NoTrade: true
      NoSell: true
      NoAuction: true
"""
    # insert after 39089 block
    marker = "  - Id: 39089"
    idx = text.find(marker)
    if idx < 0:
        raise SystemExit(f"39089 not found in {path}")
    # find next section after 39089 trade block — insert before 25793 section
    insert_at = text.find("#=============================================================\n# 強化裝備系列", idx)
    if insert_at < 0:
        insert_at = text.find("  - Id: 25793", idx)
    if insert_at < 0:
        raise SystemExit(f"insert point not found in {path}")
    new_text = text[:insert_at] + block + text[insert_at:]
    # write with BOM
    path.write_bytes(b"\xef\xbb\xbf" + new_text.encode("utf-8"))


def patch_iteminfo() -> None:
    path = FREERO / "System" / "iteminfo_sak.lub"
    ts = datetime.now().strftime("%Y%m%d")
    bak = Path(str(path) + f".backup_{ts}_float_hats")
    if not bak.exists():
        shutil.copy2(path, bak)

    latin1 = "latin-1"
    big5 = "cp950"
    raw = path.read_bytes()
    text = raw.decode(latin1)

    def T(s: str) -> str:
        return s.encode(big5).decode(latin1)

    if "[39090]" in text:
        print("iteminfo already has 39090")
        return

    # Build blocks with Big5 Chinese embedded via T()
    blocks = []
    for it in ITEMS:
        name = T(it["name"])
        extra = T(it["desc_extra"])
        typ = T("類型: ")
        armor = T("鎧甲")
        loc = T("裝備位置: ")
        top = T("時裝上頭")
        lv = T("鎧甲等級: ")
        job = T("職業: ")
        alljob = T("全職業")
        tip = T("說明已對齊本服數值")
        unid = T("帽子")
        unid_desc = T("尚未鑑定；可用[放大鏡]來鑑定物品。")
        # Match style of 400093 / 39082
        block = (
            f"\t[{it['id']}] = {{\n"
            f'\t\tunidentifiedDisplayName = "{unid}",\n'
            f'\t\tunidentifiedResourceName = "{it["resource"]}",\n'
            f"\t\tunidentifiedDescriptionName = {{\n"
            f'\t\t\t"{unid_desc}"\n'
            f"\t\t}},\n"
            f'\t\tidentifiedDisplayName = "{name}",\n'
            f'\t\tidentifiedResourceName = "{it["resource"]}",\n'
            f"\t\tidentifiedDescriptionName = {{"
            f'"^FF8800{name}^000000", '
            f'"{typ}^777777{armor}^000000", '
            f'"{loc}^777777{top}^000000", '
            f'"{lv}^7777771^000000", '
            f'"{job}^777777{alljob}^000000", '
            f'"^0055FF{extra}^000000", '
            f'"^0000FF{tip}^000000"}},\n'
            f"\t\tslotCount = 0,\n"
            f"\t\tClassNum = {it['view']},\n"
            f"\t\tcostume = true\n"
            f"\t}},\n"
        )
        blocks.append(block)

    # Insert before final closing of tbl — find last entry pattern near end
    # Prefer insert after [39089] if present, else before [400093], else before final }
    anchor = text.find("[39089]")
    insert_pos = None
    if anchor >= 0:
        # find end of 39089 block: next \t[digits]
        m = re.search(r"\n\t\[\d+\]\s*=\s*\{", text[anchor + 1 :])
        if m:
            insert_pos = anchor + 1 + m.start() + 1  # at the newline before next [
    if insert_pos is None:
        a2 = text.find("[400093]")
        if a2 >= 0:
            insert_pos = a2
    if insert_pos is None:
        # before last }\n of main table — fragile; append before final return
        m = re.search(r"\n\}\s*\n\s*function\s+main", text)
        if m:
            insert_pos = m.start() + 1
        else:
            raise SystemExit("cannot find iteminfo insert point")

    new_text = text[:insert_pos] + "".join(blocks) + text[insert_pos:]
    path.write_bytes(new_text.encode(latin1))
    print("iteminfo patched, backup", bak)


def main() -> None:
    sprites_only = "--sprites-only" in sys.argv
    assert TEMPLATE_SPR.is_file(), TEMPLATE_SPR
    assert TEMPLATE_ACT.is_file(), TEMPLATE_ACT

    if not sprites_only:
        ids = extract_live_accessory_ids()
        names = extract_live_accnames()
        for it in ITEMS:
            if it["enum"] not in ids and it["view"] in ids.values():
                raise SystemExit(f"View {it['view']} already used")
            ids[it["enum"]] = it["view"]
            names[it["enum"]] = it["accname"]
        write_accessory_lubs(ids, names)
        print("accessoryid/accname written, entries", len(ids))

    all_files: list[str] = []
    for it in ITEMS:
        hat = render_hat_rgba(it)
        prev = ROOT / "updater" / f"_preview_{it['id']}.png"
        hat.save(prev)
        print("preview", prev, it["theme"], hat.size)
        all_files += deploy_sprites(it, hat)
        all_files += deploy_icons(it, hat)

    if not sprites_only:
        patch_item_db(ROOT / "db" / "import" / "item_db.yml")
        patch_item_db(ROOT / "db" / "import-tmpl" / "item_db.yml")
        patch_iteminfo()

    print("=== done ===")
    print("files", len(all_files))
    for f in all_files[:24]:
        print(" ", f)


if __name__ == "__main__":
    main()
