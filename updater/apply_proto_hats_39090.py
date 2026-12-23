# -*- coding: utf-8 -*-
"""把 Google 原型表轉成 39090／39091 可用圖：背包／說明／頭頂精靈。"""
from __future__ import annotations

import ctypes
import shutil
import struct
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_custom_item_icons import ITEM, UI  # noqa: E402

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
FREERO = Path(r"C:\Users\adi\Desktop\自由仙境")
SRC = Path(
    r"C:\Users\adi\AppData\Roaming\Cursor\User\workspaceStorage"
    r"\0707bcc6f3ccebf4ec558452c89c19af\images\image-888cdbb0-0bb0-4980-af71-85294b449746.png"
)
MAGENTA = (255, 0, 255)
ACC = "악세사리".encode("cp949").decode("latin-1")
MALE = "남".encode("cp949").decode("latin-1")
FEMALE = "여".encode("cp949").decode("latin-1")

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_MB2WC = _kernel32.MultiByteToWideChar
_MB2WC.argtypes = [ctypes.c_uint, ctypes.c_ulong, ctypes.c_char_p, ctypes.c_int, ctypes.c_wchar_p, ctypes.c_int]
_MB2WC.restype = ctypes.c_int


def to_acp(name: str) -> str:
    raw = name.encode("latin-1")
    if all(b < 128 for b in raw):
        return name
    n = _MB2WC(0, 0, raw, len(raw), None, 0)
    buf = ctypes.create_unicode_buffer(n)
    _MB2WC(0, 0, raw, len(raw), buf, n)
    return buf.value


ACC_ACP, MALE_ACP, FEMALE_ACP = to_acp(ACC), to_acp(MALE), to_acp(FEMALE)

ITEMS = [
    {
        "id": 39090,
        "resource": "rift_39090",
        "accname": "_C_Fastest_Farm_Legend",
        "view": 2827,
        "icon_box": (69, 58, 124, 118),
        "coll_box": (14, 145, 186, 365),
        "wear_focus": (14, 145, 186, 320),  # 說明圖去掉底部文字帶，當頭頂
    },
    {
        "id": 39091,
        "resource": "rift_39091",
        "accname": "_C_Bug_King",
        "view": 2828,
        "icon_box": (263, 58, 318, 118),
        "coll_box": (204, 145, 376, 365),
        "wear_focus": (204, 145, 376, 320),
    },
]


def save_bmp_rgb(path: Path, im: Image.Image) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(path, format="BMP")


def fit_magenta(im: Image.Image, size: tuple[int, int], nearest: bool = True) -> Image.Image:
    """縮放到 size，透明／近洋紅 → 洋紅底。"""
    rgba = im.convert("RGBA")
    canvas = Image.new("RGBA", size, (*MAGENTA, 255))
    tmp = rgba.copy()
    resample = Image.Resampling.NEAREST if nearest else Image.Resampling.LANCZOS
    tmp.thumbnail(size, resample)
    px = tmp.load()
    for y in range(tmp.size[1]):
        for x in range(tmp.size[0]):
            r, g, b, a = px[x, y]
            if a < 40 or (abs(r - 255) + abs(g - 0) + abs(b - 255) < 60):
                px[x, y] = (*MAGENTA, 255)
    ox = (size[0] - tmp.size[0]) // 2
    oy = (size[1] - tmp.size[1]) // 2
    canvas.paste(tmp, (ox, oy), tmp)
    # flatten magenta
    out = Image.new("RGB", size, MAGENTA)
    out.paste(canvas.convert("RGB"), (0, 0))
    # ensure pure magenta bg
    p = out.load()
    for y in range(size[1]):
        for x in range(size[0]):
            r, g, b = p[x, y]
            if abs(r - 255) + abs(g - 0) + abs(b - 255) < 80:
                p[x, y] = MAGENTA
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


def write_spr(path: Path, im: Image.Image) -> None:
    im = im.convert("RGBA")
    w, h = im.size
    colors: list[tuple[int, int, int]] = [(255, 0, 255)]
    index_map: dict[tuple[int, int, int], int] = {}
    px = im.load()
    raw = bytearray(w * h)
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 200 or (abs(r - 255) + abs(g - 0) + abs(b - 255) < 60):
                raw[y * w + x] = 0
                continue
            key = (r, g, b)
            if key not in index_map:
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
            raw[y * w + x] = index_map[key]
    while len(colors) < 256:
        colors.append((0, 0, 0))
    pal = bytearray()
    for r, g, b in colors:
        pal += bytes((r, g, b, 0))
    enc = rle_index0(bytes(raw))
    buf = bytearray()
    buf += b"SP"
    buf += struct.pack("<H", 0x201)
    buf += struct.pack("<HH", 1, 0)
    buf += struct.pack("<HHH", w, h, len(enc))
    buf += enc
    buf += pal
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(buf)


def make_wear_sprite(coll: Image.Image, size=(96, 72)) -> Image.Image:
    """說明圖去底去字，縮成頭頂用透明圖。"""
    rgba = coll.convert("RGBA")
    px = rgba.load()
    w, h = rgba.size
    # 深藍／近黑底 → 透明
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            # dark navy bg
            if r < 40 and g < 50 and b < 90:
                px[x, y] = (0, 0, 0, 0)
            elif r > 200 and g > 180 and b < 120 and y > h * 0.78:
                # 底部金色標題字帶清掉（約略）
                px[x, y] = (0, 0, 0, 0)
    # crop content bbox
    bbox = rgba.getbbox()
    if bbox:
        rgba = rgba.crop(bbox)
    canvas = Image.new("RGBA", size, (0, 0, 0, 0))
    tmp = rgba.copy()
    tmp.thumbnail((size[0] - 4, size[1] - 4), Image.Resampling.LANCZOS)
    # harden alpha
    p = tmp.load()
    for y in range(tmp.size[1]):
        for x in range(tmp.size[0]):
            r, g, b, a = p[x, y]
            if a < 120:
                p[x, y] = (0, 0, 0, 0)
            else:
                p[x, y] = (r, g, b, 255)
    ox = (size[0] - tmp.size[0]) // 2
    oy = (size[1] - tmp.size[1]) // 2
    canvas.paste(tmp, (ox, oy), tmp)
    return canvas


def deploy_wear(item: dict, wear: Image.Image, act_bytes: bytes) -> list[str]:
    written = []
    stems = [item["accname"].lower(), item["accname"], f"_{item['view']}"]
    pairs = [
        (FREERO / "data" / "sprite" / ACC / MALE, MALE),
        (FREERO / "data" / "sprite" / ACC / FEMALE, FEMALE),
        (FREERO / "data" / "sprite" / ACC_ACP / MALE_ACP, MALE_ACP),
        (FREERO / "data" / "sprite" / ACC_ACP / FEMALE_ACP, FEMALE_ACP),
    ]
    for folder, gender in pairs:
        folder.mkdir(parents=True, exist_ok=True)
        for stem in stems:
            spr = folder / f"{gender}{stem}.spr"
            act = folder / f"{gender}{stem}.act"
            write_spr(spr, wear)
            act.write_bytes(act_bytes)
            written += [str(spr), str(act)]
    return written


def main() -> None:
    sheet = Image.open(SRC).convert("RGB")
    act_tpl = FREERO / "data" / "sprite" / ACC / MALE / f"{MALE}_c_18y_hat_tw.act"
    act_bytes = act_tpl.read_bytes()
    dbg = ROOT / "updater" / "_proto_out"
    dbg.mkdir(exist_ok=True)

    # rename display later via separate edits; here assets only
    all_w: list[str] = []
    for it in ITEMS:
        icon = sheet.crop(it["icon_box"])
        coll = sheet.crop(it["coll_box"])
        wear_src = sheet.crop(it["wear_focus"])
        bmp24 = fit_magenta(icon, (24, 24), nearest=True)
        bmp75 = fit_magenta(coll, (75, 100), nearest=False)
        # collection: keep art, force exact size with letterbox magenta only if needed
        # better: LANCZOS into 75x100 on magenta
        bmp75 = fit_magenta(coll, (75, 100), nearest=False)

        icon.save(dbg / f"{it['id']}_icon_src.png")
        coll.save(dbg / f"{it['id']}_coll_src.png")
        bmp24.save(dbg / f"{it['id']}_24.bmp")
        bmp75.save(dbg / f"{it['id']}_75.bmp")

        res = it["resource"]
        for ui in (UI["unicode"], UI["desktop"], UI["web"]):
            save_bmp_rgb(FREERO / "data" / "texture" / ui / "item" / f"{res}.bmp", bmp24)
            save_bmp_rgb(FREERO / "data" / "texture" / ui / "collection" / f"{res}.bmp", bmp75)
            all_w.append(f"{ui}/item/{res}.bmp")

        # drop spr: copy from existing rift or apple
        drop_src = None
        for folder in (ITEM["web"], ITEM["desktop"], ITEM["unicode"]):
            p = FREERO / "data" / "sprite" / folder / f"{res}.spr"
            if p.is_file():
                drop_src = p
                break
        if not drop_src:
            for folder in (ITEM["web"], ITEM["desktop"], ITEM["unicode"]):
                d = FREERO / "data" / "sprite" / folder
                for s in d.glob("*.spr"):
                    if s.with_suffix(".act").is_file():
                        drop_src = s
                        break
                if drop_src:
                    break
        if drop_src:
            for folder in (ITEM["unicode"], ITEM["desktop"], ITEM["web"]):
                d = FREERO / "data" / "sprite" / folder
                d.mkdir(parents=True, exist_ok=True)
                dst_s = d / f"{res}.spr"
                dst_a = d / f"{res}.act"
                if dst_s.resolve() != drop_src.resolve():
                    shutil.copy2(drop_src, dst_s)
                if dst_a.resolve() != drop_src.with_suffix(".act").resolve():
                    shutil.copy2(drop_src.with_suffix(".act"), dst_a)

        wear = make_wear_sprite(wear_src, (96, 72))
        wear.save(dbg / f"{it['id']}_wear.png")
        all_w += deploy_wear(it, wear, act_bytes)
        print(it["id"], "icons+wear done")

    print("files", len(all_w))


if __name__ == "__main__":
    main()
