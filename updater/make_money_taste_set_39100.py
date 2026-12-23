# -*- coding: utf-8 -*-
"""
金錢的味道套裝 39100～39104：自創外觀＋玩家向說明。

頭飾：View 2830／AccName _Money_Taste_Hat
  以官方「금관모자」(金冠帽) 真八面為底，黃金鐵匠化＋垂金幣，
  **不用** Eat_Coin／View 1869。

圖示：rift_39100～rift_39104（三套資料夾名）
只寫本機自由仙境＋Pandas／開服 item_db View；不發布 patch／webdata。
"""
from __future__ import annotations

import ctypes
import hashlib
import re
import shutil
import struct
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_custom_item_icons import ITEM, UI  # noqa: E402

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
FREERO = Path(r"C:\Users\adi\Desktop\自由仙境")
OPEN = Path(r"C:\Users\adi\Desktop\開服")
SHEET = Path(
    r"C:\Users\adi\.cursor\projects\c-Users-adi-Desktop-Pandas-1-2-4"
    r"\assets\money_taste_icons_sheet.png"
)

VIEW = 2830
ACC_ENUM = "ACCESSORY_Money_Taste_Hat"
ACCNAME = "_Money_Taste_Hat"
BASE_KR = "금관모자"  # gold crown hat — not Eat_Coin

ACC = "악세사리".encode("cp949").decode("latin-1")
MALE = "남".encode("cp949").decode("latin-1")
FEMALE = "여".encode("cp949").decode("latin-1")
KR_BASE = BASE_KR.encode("cp949").decode("latin-1")

MAGENTA = (255, 0, 255)

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_MB2WC = _kernel32.MultiByteToWideChar
_MB2WC.argtypes = [
    ctypes.c_uint,
    ctypes.c_ulong,
    ctypes.c_char_p,
    ctypes.c_int,
    ctypes.c_wchar_p,
    ctypes.c_int,
]
_MB2WC.restype = ctypes.c_int


def to_acp(name: str) -> str:
    raw = name.encode("latin-1")
    if all(b < 128 for b in raw):
        return name
    n = _MB2WC(0, 0, raw, len(raw), None, 0)
    if n <= 0:
        raise ctypes.WinError(ctypes.get_last_error())
    buf = ctypes.create_unicode_buffer(n)
    if _MB2WC(0, 0, raw, len(raw), buf, n) <= 0:
        raise ctypes.WinError(ctypes.get_last_error())
    return buf.value


ACC_ACP, MALE_ACP, FEMALE_ACP = to_acp(ACC), to_acp(MALE), to_acp(FEMALE)
SPRITE_ACC = FREERO / "data" / "sprite" / ACC
SPRITE_ACC_ACP = FREERO / "data" / "sprite" / ACC_ACP
TEMPLATE_ACT_M = SPRITE_ACC / MALE / f"{MALE}_{KR_BASE}.act"
TEMPLATE_ACT_F = SPRITE_ACC / FEMALE / f"{FEMALE}_{KR_BASE}.act"
TEMPLATE_SPR_M = SPRITE_ACC / MALE / f"{MALE}_{KR_BASE}.spr"
TEMPLATE_SPR_F = SPRITE_ACC / FEMALE / f"{FEMALE}_{KR_BASE}.spr"

ITEMS = [
    {
        "id": 39100,
        "res": "rift_39100",
        "name": "金錢味巨斧",
        "unid": "雙手斧",
        "unid_res": "배틀액스",  # will keep as latin1 from official if needed
        "classnum": 7,
        "slot": 1,
        "lines": [
            "商人系套裝「金錢的味道」專屬雙手斧。",
            "攻擊力 170，武器等級 4，可精煉。",
            "力量 +2，命中 +5。",
            "----------------",
            "^0055FF套裝效果（五件齊）：^000000",
            "金錢攻擊傷害提升。",
            "施放金錢攻擊時，金幣消耗大幅降低。",
        ],
    },
    {
        "id": 39101,
        "res": "rift_39101",
        "name": "金錢味之帽",
        "unid": "帽子",
        "classnum": VIEW,
        "slot": 1,
        "lines": [
            "商人系套裝「金錢的味道」專屬頭飾。",
            "金色鐵匠冠，兩側垂掛金幣飾片。",
            "裝備位置：頭中＋頭下。",
            "防禦 2，可精煉。",
            "靈巧 +2，命中 +5，幸運 +1。",
            "----------------",
            "^0055FF套裝效果（五件齊）：^000000",
            "金錢攻擊傷害提升。",
            "施放金錢攻擊時，金幣消耗大幅降低。",
        ],
    },
    {
        "id": 39102,
        "res": "rift_39102",
        "name": "金錢味甲衣",
        "unid": "鎧甲",
        "classnum": 0,
        "slot": 1,
        "lines": [
            "商人系套裝「金錢的味道」專屬鎧甲。",
            "防禦 6，可精煉。",
            "力量 +2，MaxHP +150。",
            "----------------",
            "^0055FF套裝效果（五件齊）：^000000",
            "金錢攻擊傷害提升。",
            "施放金錢攻擊時，金幣消耗大幅降低。",
        ],
    },
    {
        "id": 39103,
        "res": "rift_39103",
        "name": "金錢味披肩",
        "unid": "披肩",
        "classnum": 0,
        "slot": 1,
        "lines": [
            "商人系套裝「金錢的味道」專屬披肩。",
            "防禦 3，可精煉。",
            "迴避 +8，靈巧 +1。",
            "----------------",
            "^0055FF套裝效果（五件齊）：^000000",
            "金錢攻擊傷害提升。",
            "施放金錢攻擊時，金幣消耗大幅降低。",
        ],
    },
    {
        "id": 39104,
        "res": "rift_39104",
        "name": "金錢味之靴",
        "unid": "鞋子",
        "classnum": 0,
        "slot": 1,
        "lines": [
            "商人系套裝「金錢的味道」專屬鞋子。",
            "防禦 3，可精煉。",
            "敏捷 +2，MaxSP +40。",
            "----------------",
            "^0055FF套裝效果（五件齊）：^000000",
            "金錢攻擊傷害提升。",
            "施放金錢攻擊時，金幣消耗大幅降低。",
        ],
    },
]


# ---------- SPR decode / encode (from era crown) ----------
def decode_spr(path: Path) -> list[Image.Image]:
    data = path.read_bytes()
    assert data[:2] == b"SP"
    n_pal, n_rgba = struct.unpack_from("<HH", data, 4)
    off = 8
    dims = []
    for _ in range(n_pal):
        w, h, clen = struct.unpack_from("<HHH", data, off)
        off += 6
        enc = data[off : off + clen]
        off += clen
        raw = bytearray()
        i = 0
        while i < len(enc):
            v = enc[i]
            i += 1
            if v == 0:
                run = enc[i]
                i += 1
                raw.extend([0] * run)
            else:
                raw.append(v)
        dims.append((w, h, bytes(raw)))
    pal = [(255, 0, 255)] * 256
    if n_pal > 0:
        for i in range(256):
            r, g, b, _a = data[off + i * 4 : off + i * 4 + 4]
            pal[i] = (r, g, b)
        off += 256 * 4
    frames: list[Image.Image] = []
    for w, h, raw in dims:
        im = Image.new("RGBA", (w, h))
        px = im.load()
        for y in range(h):
            for x in range(w):
                idx = raw[y * w + x]
                px[x, y] = (0, 0, 0, 0) if idx == 0 else (*pal[idx], 255)
        frames.append(im)
    for _ in range(n_rgba):
        w, h = struct.unpack_from("<HH", data, off)
        off += 4
        raw = data[off : off + w * h * 4]
        off += w * h * 4
        im = Image.frombytes("RGBA", (w, h), raw).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        px = im.load()
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if (r, g, b) == (255, 0, 255) or a == 0:
                    px[x, y] = (0, 0, 0, 0)
        frames.append(im)
    return frames


def harden(im: Image.Image, thr: int = 70) -> Image.Image:
    im = im.convert("RGBA")
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < thr or (abs(r - 255) + abs(g - 0) + abs(b - 255) < 40):
                px[x, y] = (0, 0, 0, 0)
            else:
                px[x, y] = (r, g, b, 255)
    return im


def is_metal(r: int, g: int, b: int) -> bool:
    return r > 90 and g > 60 and b < 200 and r >= g - 20 and (r + g) > b + 40


def recolor_goldsmith(im: Image.Image) -> Image.Image:
    """提亮黃金鐵匠色：更深陰影＋更亮高光。"""
    im = im.convert("RGBA")
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 70:
                continue
            if is_metal(r, g, b):
                lum = (r + g + b) / 3.0
                if lum > 200:
                    px[x, y] = (255, min(255, int(g * 0.95 + 30)), min(180, int(b * 0.55)), 255)
                elif lum < 100:
                    px[x, y] = (
                        max(40, int(r * 0.85)),
                        max(25, int(g * 0.7)),
                        max(10, int(b * 0.45)),
                        255,
                    )
                else:
                    px[x, y] = (
                        min(255, int(r * 1.08 + 8)),
                        min(230, int(g * 0.98 + 4)),
                        max(0, int(b * 0.55)),
                        255,
                    )
            else:
                # 非金屬略偏暖金
                px[x, y] = (
                    min(255, int(r * 1.05 + 5)),
                    min(255, int(g * 0.95)),
                    max(0, int(b * 0.7)),
                    255,
                )
    return harden(im)


def paint_coin(px, cx: int, cy: int, w: int, h: int, scale: int = 1) -> None:
    """畫小金幣（圓＋中心點），與官方咬金幣造型不同。"""
    rad = 2 + scale
    for dy in range(-rad, rad + 1):
        for dx in range(-rad, rad + 1):
            if dx * dx + dy * dy > rad * rad:
                continue
            x, y = cx + dx, cy + dy
            if not (0 <= x < w and 0 <= y < h):
                continue
            if dx * dx + dy * dy <= 1:
                px[x, y] = (255, 230, 120, 255)  # 高光中心
            elif dx * dx + dy * dy <= (rad - 1) * (rad - 1):
                px[x, y] = (235, 180, 40, 255)
            else:
                px[x, y] = (160, 100, 20, 255)


def add_money_marks(im: Image.Image, dir_idx: int) -> Image.Image:
    """垂掛金幣＋冠前圓徽（依方向調整）。"""
    im = im.convert("RGBA")
    # 稍加高一點空間給垂幣
    pad = 4
    canvas = Image.new("RGBA", (im.size[0], im.size[1] + pad), (0, 0, 0, 0))
    canvas.paste(im, (0, 0), im)
    px = canvas.load()
    w, h = canvas.size
    base_y = min(h - 3, im.size[1] - 2)

    if dir_idx == 0:  # front
        paint_coin(px, w // 2 - 8, base_y + 1, w, h)
        paint_coin(px, w // 2, base_y + 2, w, h)
        paint_coin(px, w // 2 + 8, base_y + 1, w, h)
        # 冠前圓徽
        paint_coin(px, w // 2, max(2, h // 3), w, h, scale=1)
    elif dir_idx in (1, 7):
        paint_coin(px, w // 2 - 6, base_y + 1, w, h)
        paint_coin(px, w // 2 + 4, base_y + 2, w, h)
    elif dir_idx in (2, 6):
        paint_coin(px, w // 2, base_y + 1, w, h)
    elif dir_idx in (3, 5):
        paint_coin(px, w // 2 - 4, base_y, w, h)
        paint_coin(px, w // 2 + 4, base_y, w, h)
    elif dir_idx == 4:
        paint_coin(px, w // 2 - 5, base_y, w, h)
        paint_coin(px, w // 2 + 5, base_y, w, h)

    # 方向唯一鹽
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a > 70 and is_metal(r, g, b) and (x * 3 + y * 11 + dir_idx * 17) % 31 == 0:
                px[x, y] = (min(255, r + 3 + (dir_idx % 2)), min(255, g + 2), b, 255)
    return harden(canvas)


def build_eight(src: list[Image.Image]) -> list[Image.Image]:
    assert len(src) >= 8, f"frames={len(src)}"
    out = []
    for i in range(8):
        fr = recolor_goldsmith(src[i])
        fr = add_money_marks(fr, i)
        out.append(fr)
    return out


def rle_index0(raw: bytes) -> bytes:
    out = bytearray()
    i, n = 0, len(raw)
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


def build_shared_palette(frames: list[Image.Image]) -> list[tuple[int, int, int]]:
    colors: list[tuple[int, int, int]] = [(255, 0, 255)]
    index_map: dict[tuple[int, int, int], int] = {}
    for im in frames:
        px = im.load()
        w, h = im.size
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a < 200:
                    continue
                key = (r, g, b)
                if key in index_map:
                    continue
                if len(colors) >= 256:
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
    while len(colors) < 256:
        colors.append((0, 0, 0))
    return colors


def quantize_with_palette(
    im: Image.Image, colors: list[tuple[int, int, int]]
) -> tuple[bytes, int, int]:
    index_map: dict[tuple[int, int, int], int] = {}
    for i, c in enumerate(colors):
        if i == 0:
            continue
        index_map.setdefault(c, i)
    px = im.load()
    w, h = im.size
    raw = bytearray(w * h)
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 200:
                raw[y * w + x] = 0
                continue
            key = (r, g, b)
            if key not in index_map:
                best_i, best_d = 1, 1e9
                for i, (cr, cg, cb) in enumerate(colors):
                    if i == 0:
                        continue
                    d = (cr - r) ** 2 + (cg - g) ** 2 + (cb - b) ** 2
                    if d < best_d:
                        best_d, best_i = d, i
                index_map[key] = best_i
            raw[y * w + x] = index_map[key]
    return bytes(raw), w, h


def write_spr_eight(path: Path, frames: list[Image.Image]) -> None:
    assert len(frames) == 8
    colors = build_shared_palette(frames)
    buf = bytearray()
    buf += b"SP"
    buf += struct.pack("<H", 0x201)
    buf += struct.pack("<HH", 8, 0)
    for im in frames:
        raw, w, h = quantize_with_palette(im, colors)
        enc = rle_index0(raw)
        buf += struct.pack("<HHH", w, h, len(enc))
        buf += enc
    for r, g, b in colors:
        buf += bytes((r, g, b, 0))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(buf)


def patch_act_true_eight(src_act: Path, frames: list[Image.Image]) -> bytes:
    data = bytearray(src_act.read_bytes())
    ver = struct.unpack_from("<H", data, 2)[0]
    nact = struct.unpack_from("<H", data, 4)[0]
    off = 16
    for ai in range(nact):
        nframes = struct.unpack_from("<I", data, off)[0]
        off += 4
        want = ai % 8
        fw, fh = frames[want].size
        for _fi in range(nframes):
            off += 32
            nspr = struct.unpack_from("<I", data, off)[0]
            off += 4
            for _si in range(nspr):
                off += 8
                struct.pack_into("<i", data, off, want)
                off += 4
                flags = struct.unpack_from("<i", data, off)[0]
                struct.pack_into("<i", data, off, flags & ~1)
                off += 4
                if ver >= 0x200:
                    off += 4 + 8 + 4 + 4
                    if ver >= 0x205:
                        struct.pack_into("<ii", data, off, fw, fh)
                        off += 8
            off += 4
            if ver >= 0x200:
                nattach = struct.unpack_from("<i", data, off)[0]
                off += 4
                for _ in range(max(0, nattach)):
                    off += 16 if ver >= 0x203 else 4
    return bytes(data)


def deploy_hat_sprites(frames_m: list[Image.Image], frames_f: list[Image.Image]) -> int:
    stems = [ACCNAME.lower(), ACCNAME, f"_{VIEW}"]
    written = 0

    def deploy_one(frames: list[Image.Image], gender_l: str, gender_a: str, act_path: Path) -> None:
        nonlocal written
        spr_tmp = ROOT / "updater" / f"_tmp_39101_{gender_l}.spr"
        write_spr_eight(spr_tmp, frames)
        spr_bytes = spr_tmp.read_bytes()
        actb = patch_act_true_eight(act_path, frames)
        for folder, gender in (
            (SPRITE_ACC / gender_l, gender_l),
            (SPRITE_ACC_ACP / gender_a, gender_a),
        ):
            folder.mkdir(parents=True, exist_ok=True)
            for stem in stems:
                spr = folder / f"{gender}{stem}.spr"
                act = folder / f"{gender}{stem}.act"
                spr.write_bytes(spr_bytes)
                act.write_bytes(actb)
                written += 2
        spr_tmp.unlink(missing_ok=True)

    deploy_one(frames_m, MALE, MALE_ACP, TEMPLATE_ACT_M)
    deploy_one(frames_f, FEMALE, FEMALE_ACP, TEMPLATE_ACT_F)
    return written


def save_hat_preview(frames: list[Image.Image]) -> None:
    pad = 4
    sheet = Image.new(
        "RGBA",
        (sum(f.size[0] for f in frames) + pad * 9, max(f.size[1] for f in frames) + pad * 2),
        (40, 28, 16, 255),
    )
    x = pad
    for fr in frames:
        sheet.paste(fr, (x, pad), fr)
        x += fr.size[0] + pad
    out = ROOT / "updater" / "_preview_39101_8dir.png"
    sheet.save(out)
    sheet.resize((sheet.size[0] * 4, sheet.size[1] * 4), Image.Resampling.NEAREST).save(
        ROOT / "updater" / "_preview_39101_8dir_x4.png"
    )
    print("preview", out)


# ---------- AccName / AccessoryId ----------
def patch_lub_tables() -> None:
    aid = FREERO / "data" / "luafiles514" / "lua files" / "datainfo" / "accessoryid.lub"
    aname = FREERO / "data" / "luafiles514" / "lua files" / "datainfo" / "accname.lub"
    for path, needle, insert in (
        (
            aid,
            "ACCESSORY_Era_Crown = 2829,",
            f"ACCESSORY_Era_Crown = 2829,\n\t{ACC_ENUM} = {VIEW},",
        ),
        (
            aname,
            '[ACCESSORY_IDs.ACCESSORY_Era_Crown] = "_Era_Crown",',
            f'[ACCESSORY_IDs.ACCESSORY_Era_Crown] = "_Era_Crown",\n'
            f"\t[ACCESSORY_IDs.{ACC_ENUM}] = \"{ACCNAME}\",",
        ),
    ):
        raw = path.read_bytes()
        text = raw.decode("latin-1")
        if ACC_ENUM in text or f"= {VIEW}," in text and "Money_Taste" in text:
            print("lub already has", ACC_ENUM, path.name)
            continue
        if needle not in text:
            raise SystemExit(f"needle missing in {path}: {needle}")
        # backup
        bak = path.with_suffix(path.suffix + ".bak_moneytaste")
        if not bak.exists():
            bak.write_bytes(raw)
        text = text.replace(needle, insert, 1)
        path.write_bytes(text.encode("latin-1"))
        print("patched", path.name)


# ---------- Icons ----------
def near_magenta(r: int, g: int, b: int) -> bool:
    return abs(r - 255) + abs(g - 0) + abs(b - 255) < 90 or (r > 220 and b > 220 and g < 80)


def crop_sheet_icons() -> list[Image.Image]:
    """從 16:9 圖表裁五枚圖示（依水平五等分＋去洋紅）。"""
    sheet = Image.open(SHEET).convert("RGB")
    w, h = sheet.size
    # 圖示大致在垂直中央偏上；水平五格
    icons = []
    # 手動比例：五枚約等寬，垂直取中段
    y0, y1 = int(h * 0.18), int(h * 0.82)
    margin_x = int(w * 0.04)
    usable = w - margin_x * 2
    cell = usable / 5
    for i in range(5):
        x0 = int(margin_x + cell * i + cell * 0.08)
        x1 = int(margin_x + cell * (i + 1) - cell * 0.08)
        crop = sheet.crop((x0, y0, x1, y1)).convert("RGBA")
        px = crop.load()
        cw, ch = crop.size
        for y in range(ch):
            for x in range(cw):
                r, g, b, _a = px[x, y]
                if near_magenta(r, g, b):
                    px[x, y] = (0, 0, 0, 0)
        # trim alpha bbox
        bbox = crop.getbbox()
        if bbox:
            crop = crop.crop(bbox)
        icons.append(crop)
        crop.save(ROOT / "updater" / f"_preview_rift_3910{i}_icon.png")
    return icons


def to_bmp24(im: Image.Image, size: tuple[int, int]) -> Image.Image:
    im = im.convert("RGBA")
    base = Image.new("RGBA", im.size, (*MAGENTA, 255))
    base = Image.alpha_composite(base, im)
    out = Image.new("RGB", size, MAGENTA)
    im2 = base.convert("RGBA")
    im2.thumbnail(size, Image.Resampling.NEAREST)
    bg = Image.new("RGBA", im2.size, (*MAGENTA, 255))
    composed = Image.alpha_composite(bg, im2).convert("RGB")
    # 近洋紅清乾淨
    px = composed.load()
    for y in range(composed.size[1]):
        for x in range(composed.size[0]):
            r, g, b = px[x, y]
            if near_magenta(r, g, b) or (r > 200 and g < 60 and b > 200):
                px[x, y] = MAGENTA
    x = (size[0] - composed.size[0]) // 2
    y = (size[1] - composed.size[1]) // 2
    out.paste(composed, (x, y))
    return out


def write_bmp(path: Path, im: Image.Image) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, format="BMP")


def find_drop_template() -> tuple[Path, Path]:
    for folder in (ITEM["desktop"], ITEM["unicode"], ITEM["web"]):
        d = FREERO / "data" / "sprite" / folder
        for name in ("rift_39082", "rift_39068", "사과"):
            spr = d / f"{name}.spr"
            act = d / f"{name}.act"
            if spr.is_file() and act.is_file():
                return spr, act
    raise SystemExit("no drop template spr/act")


def write_simple_drop_spr(path: Path, icon: Image.Image) -> None:
    """單幀調色盤掉落 spr（由 24×24 icon）。"""
    im = to_bmp24(icon, (24, 24)).convert("RGBA")
    px = im.load()
    for y in range(24):
        for x in range(24):
            r, g, b, _ = px[x, y]
            if near_magenta(r, g, b):
                px[x, y] = (0, 0, 0, 0)
            else:
                px[x, y] = (r, g, b, 255)
    frames = [harden(im)]
    colors = build_shared_palette(frames)
    buf = bytearray()
    buf += b"SP"
    buf += struct.pack("<H", 0x201)
    buf += struct.pack("<HH", 1, 0)
    raw, w, h = quantize_with_palette(frames[0], colors)
    enc = rle_index0(raw)
    buf += struct.pack("<HHH", w, h, len(enc))
    buf += enc
    for r, g, b in colors:
        buf += bytes((r, g, b, 0))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(buf)


def deploy_icons(icons: list[Image.Image]) -> None:
    tpl_spr, tpl_act = find_drop_template()
    for i, it in enumerate(ITEMS):
        res = it["res"]
        icon = icons[i]
        bmp24 = to_bmp24(icon, (24, 24))
        bmp75 = to_bmp24(icon, (75, 100))
        for ui_name in (UI["unicode"], UI["desktop"], UI["web"]):
            write_bmp(FREERO / "data" / "texture" / ui_name / "item" / f"{res}.bmp", bmp24)
            write_bmp(
                FREERO / "data" / "texture" / ui_name / "collection" / f"{res}.bmp", bmp75
            )
        # drop spr/act
        for item_name in (ITEM["unicode"], ITEM["desktop"], ITEM["web"]):
            spr_path = FREERO / "data" / "sprite" / item_name / f"{res}.spr"
            act_path = FREERO / "data" / "sprite" / item_name / f"{res}.act"
            write_simple_drop_spr(spr_path, icon)
            shutil.copy2(tpl_act, act_path)
        print("icons", res, "OK")


# ---------- iteminfo ----------
def T_factory():
    latin1 = __import__("codecs").lookup("latin-1").encode
    big5 = __import__("codecs").lookup("cp950")

    def T(s: str) -> str:
        return big5.encode(s)[0].decode("latin-1")

    return T


def patch_iteminfo() -> None:
    path = FREERO / "System" / "iteminfo_sak.lub"
    raw = path.read_bytes()
    bak = path.with_suffix(".lub.backup_moneytaste_view")
    if not bak.exists():
        bak.write_bytes(raw)
    latin1 = raw.decode("latin-1")
    T = T_factory()

    for it in ITEMS:
        iid = it["id"]
        start = latin1.find(f"[{iid}] = {{")
        if start < 0:
            raise SystemExit(f"iteminfo missing [{iid}]")
        end = latin1.find("\n},", start)
        if end < 0:
            raise SystemExit(f"iteminfo block end missing {iid}")
        end += len("\n},")
        desc_lines = ",\n\t\t".join(f'"{T(line)}"' for line in it["lines"])
        unid = T(it["unid"])
        name = T(it["name"])
        # unidentified resource: keep simple ASCII-safe official-ish via Big5 for 帽子 etc
        # Use same identified resource for clarity
        res = it["res"]
        block = (
            f"[{iid}] = {{\n"
            f'\tunidentifiedDisplayName = "{unid}",\n'
            f'\tunidentifiedResourceName = "{res}",\n'
            f"\tunidentifiedDescriptionName = {{\n"
            f'\t\t"{T("可以鑑定獲得詳細資訊。")}"\n'
            f"\t}},\n"
            f'\tidentifiedDisplayName = "{name}",\n'
            f'\tidentifiedResourceName = "{res}",\n'
            f"\tidentifiedDescriptionName = {{\n"
            f"\t\t{desc_lines}\n"
            f"\t}},\n"
            f"\tslotCount = {it['slot']},\n"
            f"\tClassNum = {it['classnum']},\n"
            f"\tcostume = false\n"
            f"}},"
        )
        latin1 = latin1[:start] + block + latin1[end:]
        print("iteminfo", iid, "replaced")

    path.write_bytes(latin1.encode("latin-1"))


# ---------- item_db View ----------
def patch_item_db_view(yml: Path) -> None:
    data = yml.read_bytes()
    text = data.decode("utf-8-sig")
    marker = "  - Id: 39101\n"
    i = text.find(marker)
    if i < 0:
        raise SystemExit(f"39101 missing: {yml}")
    j = text.find("\n  - Id:", i + len(marker))
    block = text[i:] if j < 0 else text[i:j]
    if f"View: {VIEW}" in block:
        print("item_db already View", VIEW, yml)
        return
    if "View: 1869" not in block:
        raise SystemExit(f"39101 View:1869 not found: {yml}")
    new_block = block.replace("View: 1869", f"View: {VIEW}", 1)
    new = text[:i] + new_block + (text[j:] if j >= 0 else "")
    out = new.encode("utf-8")
    if data[:3] == b"\xef\xbb\xbf":
        out = b"\xef\xbb\xbf" + out
    yml.write_bytes(out)
    print("item_db View", VIEW, "->", yml)


def verify() -> None:
    stems = [f"{MALE}{ACCNAME}.spr", f"{FEMALE}{ACCNAME}.spr", f"{MALE}_{VIEW}.spr"]
    ok = 0
    for folder in (
        SPRITE_ACC / MALE,
        SPRITE_ACC / FEMALE,
        SPRITE_ACC_ACP / MALE_ACP,
        SPRITE_ACC_ACP / FEMALE_ACP,
    ):
        for stem in (ACCNAME, ACCNAME.lower(), f"_{VIEW}"):
            gender = MALE if "남" in str(folder) or folder.name == MALE or folder.name == MALE_ACP else FEMALE
            # simpler: list expected
            pass
    for gender, gacp in ((MALE, MALE_ACP), (FEMALE, FEMALE_ACP)):
        for base in (SPRITE_ACC, SPRITE_ACC_ACP):
            g = gender if base is SPRITE_ACC else gacp
            for stem in (ACCNAME, ACCNAME.lower(), f"_{VIEW}"):
                spr = base / g / f"{g}{stem}.spr"
                act = base / g / f"{g}{stem}.act"
                assert spr.is_file() and spr.stat().st_size > 100, spr
                assert act.is_file() and act.stat().st_size > 100, act
                frames = decode_spr(spr)
                assert len(frames) >= 8, (spr, len(frames))
                md5s = [hashlib.md5(f.tobytes()).hexdigest() for f in frames[:8]]
                assert len(set(md5s)) == 8, (spr, md5s)
                ok += 1
    print("verify hat 8-dir OK filesets", ok)
    for it in ITEMS:
        res = it["res"]
        for ui in (UI["desktop"], UI["unicode"], UI["web"]):
            p = FREERO / "data" / "texture" / ui / "item" / f"{res}.bmp"
            assert p.is_file(), p
        for item in (ITEM["desktop"], ITEM["unicode"], ITEM["web"]):
            p = FREERO / "data" / "sprite" / item / f"{res}.spr"
            assert p.is_file(), p


def main() -> None:
    assert TEMPLATE_SPR_M.is_file(), TEMPLATE_SPR_M
    assert TEMPLATE_SPR_F.is_file(), TEMPLATE_SPR_F
    assert TEMPLATE_ACT_M.is_file(), TEMPLATE_ACT_M
    assert TEMPLATE_ACT_F.is_file(), TEMPLATE_ACT_F
    assert SHEET.is_file(), SHEET

    frames_m = build_eight(decode_spr(TEMPLATE_SPR_M))
    frames_f = build_eight(decode_spr(TEMPLATE_SPR_F))
    for label, frames in (("M", frames_m), ("F", frames_f)):
        md5s = [hashlib.md5(f.tobytes()).hexdigest() for f in frames]
        assert len(set(md5s)) == 8, (label, md5s)
        print(label, "8-dir unique OK", [f.size for f in frames])

    save_hat_preview(frames_m)
    n = deploy_hat_sprites(frames_m, frames_f)
    print("hat sprites written entries", n)

    patch_lub_tables()
    icons = crop_sheet_icons()
    deploy_icons(icons)
    patch_iteminfo()

    for yml in (
        ROOT / "db" / "import" / "item_db.yml",
        ROOT / "db" / "import-tmpl" / "item_db.yml",
        OPEN / "db" / "import" / "item_db.yml",
        OPEN / "db" / "import-tmpl" / "item_db.yml",
    ):
        if yml.is_file():
            patch_item_db_view(yml)

    verify()
    print("=== done Money Taste set View", VIEW, ACCNAME, "===")


if __name__ == "__main__":
    main()
