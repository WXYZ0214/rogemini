# -*- coding: utf-8 -*-
"""
巫毒套裝 39111～15 整套美術重設計（對齊金錢味流程＋網搜換皮方法）

作法（學私服換皮，自創特色）：
- 身體：借合法職裝幀結構當「人偶」（ArchBishop spr/act），大幅重繪調色／
  金邊／圖騰覆蓋 → 寫入未開四轉槽 JOB_SOUL_ASCETIC／soul_ascetic_{남|여}
  （不佔 Cardinal；此槽專供巫毒套，非官方魂系外觀）
- 帽：官方黑女巫帽 29 幀 RGBA＋原 ACT，重著色對齊新圖示紫金
- 圖示：GenerateImage 五連 sheet → to_bmp24 item24／collection75＋洋紅；三套＋掉落
- 含 .imf；不編譯

預設只寫自由仙境；加 --publish 才複製 patch／webdata／rogrf 並升版。
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import struct
import sys
from pathlib import Path

from PIL import Image, ImageEnhance

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_custom_item_icons import ITEM, UI  # noqa: E402
import make_money_taste_set_39100 as mt  # noqa: E402
import make_voodoo_set_39111 as vd  # noqa: E402

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
FREERO = Path(r"C:\Users\adi\Desktop\自由仙境")
GRFF_ROOT = Path(r"C:\Users\adi\Desktop\grff\KRODATAGRF\data")
GRFF_BODY = GRFF_ROOT / "sprite" / "ÀÎ°£Á·" / "¸öÅë"
PATCH = Path(r"C:\xampp\htdocs\patch")
WEBDATA = Path(r"C:\xampp\htdocs\webdata")
ROGRF = Path(r"D:\rogrf")

SHEET = Path(
    r"C:\Users\adi\.cursor\projects\c-Users-adi-Desktop-Pandas-1-2-4"
    r"\assets\voodoo_icons_sheet.png"
)
CONCEPT = Path(
    r"C:\Users\adi\.cursor\projects\c-Users-adi-Desktop-Pandas-1-2-4"
    r"\assets\voodoo_body_concept.png"
)

HUMAN = "ÀÎ°£Á·"
BODY = "¸öÅë"
MALE = "³²"
FEMALE = "¿©"
AB_M = "¾ÆÅ©ºñ¼ó_³²"
AB_F = "¾ÆÅ©ºñ¼ó_¿©"
OUT_M = "soul_ascetic_³²"
OUT_F = "soul_ascetic_¿©"

# 新圖示主色（紫金祭祀）
C_DEEP = (28, 8, 48)
C_MID = (72, 28, 120)
C_LITE = (140, 90, 200)
C_PALE = (210, 180, 245)
C_GOLD = (255, 210, 110)
C_GOLD_DK = (180, 130, 50)
C_GEM = (160, 80, 220)


def near_magenta(r: int, g: int, b: int) -> bool:
    return abs(r - 255) + abs(g - 0) + abs(b - 255) < 120 or (
        r > 200 and b > 200 and g < 90
    )


def crop_sheet_icons() -> list[Image.Image]:
    if not SHEET.is_file():
        raise SystemExit(f"missing icon sheet: {SHEET}")
    sheet = Image.open(SHEET).convert("RGBA")
    w, h = sheet.size
    # 近洋紅→透明
    px = sheet.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if near_magenta(r, g, b):
                px[x, y] = (0, 0, 0, 0)
    icons: list[Image.Image] = []
    y0, y1 = int(h * 0.12), int(h * 0.88)
    margin_x = int(w * 0.03)
    usable = w - margin_x * 2
    cell = usable / 5
    for i in range(5):
        x0 = int(margin_x + cell * i + cell * 0.06)
        x1 = int(margin_x + cell * (i + 1) - cell * 0.06)
        crop = sheet.crop((x0, y0, x1, y1)).convert("RGBA")
        bbox = crop.getbbox()
        if bbox:
            crop = crop.crop(bbox)
        # 略對比，縮小時仍清楚
        crop = ImageEnhance.Contrast(crop).enhance(1.08)
        icons.append(crop)
        crop.save(ROOT / "updater" / f"_preview_rift_3911{1+i}_icon.png")
        print("cropped icon", 39111 + i, crop.size)
    return icons


def deploy_icons(icons: list[Image.Image]) -> list[Path]:
    written: list[Path] = []
    tpl_spr, tpl_act = mt.find_drop_template()
    for i, icon in enumerate(icons):
        res = f"rift_3911{1 + i}"
        bmp24 = mt.to_bmp24(icon, (24, 24))
        bmp75 = mt.to_bmp24(icon, (75, 100))
        for ui in (UI["desktop"], UI["unicode"], UI["web"]):
            for sub, bmp in (("item", bmp24), ("collection", bmp75)):
                p = FREERO / "data" / "texture" / ui / sub / f"{res}.bmp"
                mt.write_bmp(p, bmp)
                written.append(p)
            ci = FREERO / "data" / "texture" / ui / "collection_icon"
            if ci.is_dir():
                p = ci / f"{res}.bmp"
                mt.write_bmp(p, bmp75)
                written.append(p)
        for folder in (ITEM["desktop"], ITEM["unicode"], ITEM["web"]):
            d = FREERO / "data" / "sprite" / folder
            d.mkdir(parents=True, exist_ok=True)
            spr = d / f"{res}.spr"
            act = d / f"{res}.act"
            mt.write_simple_drop_spr(spr, icon)
            shutil.copy2(tpl_act if tpl_act.is_file() else tpl_spr.with_suffix(".act"), act)
            written.extend([spr, act])
        print("icons deployed", res)
    return written


def decode_indexed_spr(path: Path) -> tuple[list[Image.Image], bytes]:
    data = path.read_bytes()
    assert data[:2] == b"SP", path
    ver = struct.unpack_from("<H", data, 2)[0]
    npal, nrgba = struct.unpack_from("<HH", data, 4)
    assert ver == 0x201, (path, hex(ver))
    off = 8
    frames_raw: list[tuple[int, int, bytes]] = []
    for _ in range(npal):
        w, h, esz = struct.unpack_from("<HHH", data, off)
        off += 6
        enc = data[off : off + esz]
        off += esz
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
        frames_raw.append((w, h, bytes(raw)))
    for _ in range(nrgba):
        w, h, esz = struct.unpack_from("<HHH", data, off)
        off += 6 + esz
    pal = data[off : off + 1024]
    if len(pal) < 1024:
        pal = pal + bytes(1024 - len(pal))
    images: list[Image.Image] = []
    for w, h, raw in frames_raw:
        im = Image.new("RGBA", (w, h))
        px = im.load()
        for y in range(h):
            for x in range(w):
                idx = raw[y * w + x]
                if idx == 0:
                    px[x, y] = (0, 0, 0, 0)
                else:
                    r, g, b, _a = pal[idx * 4 : idx * 4 + 4]
                    if r > 245 and g < 20 and b > 245:
                        px[x, y] = (0, 0, 0, 0)
                    else:
                        px[x, y] = (r, g, b, 255)
        images.append(im)
    return images, pal


def map_pixel_voodoo(r: int, g: int, b: int, x: int, y: int, w: int, h: int) -> tuple[int, int, int]:
    """乾淨紫金祭祀著色：主體深紫絨，金只作飾邊／高光（勿雜訊抖色）。"""
    lum = (r * 299 + g * 587 + b * 114) / 1000.0
    t = max(0.0, min(1.0, lum / 255.0))
    skin = r > 140 and g > 90 and b > 70 and abs(r - g) < 55 and r > b and t > 0.35
    if skin:
        return (int(r * 0.62 + 28), int(g * 0.40 + 14), int(b * 0.48 + 36))

    # 原衣白／金／金屬感 → 金飾（窄條件，避免整袍變芥末黃）
    metallic = (not skin) and t > 0.62 and abs(r - g) < 28 and r > 175 and b < r - 10
    warm_trim = (not skin) and r > g + 50 and r > b + 25 and t > 0.42
    # 下擺／袖口亮邊 → 金流蘇感
    hem_gold = (not skin) and y > int(h * 0.82) and t > 0.50 and abs(r - g) < 45
    # 胸前中央窄帶偶發紫寶石（極稀疏）
    gem = (not skin) and abs(x - w // 2) < max(2, w // 10) and int(h * 0.35) < y < int(
        h * 0.55
    ) and (x + y * 3) % 29 == 0 and 0.35 < t < 0.7

    if metallic or warm_trim or hem_gold:
        u = max(0.0, min(1.0, (t - 0.40) / 0.50))
        return (
            int(C_GOLD_DK[0] + u * (C_GOLD[0] - C_GOLD_DK[0])),
            int(C_GOLD_DK[1] + u * (C_GOLD[1] - C_GOLD_DK[1])),
            int(C_GOLD_DK[2] + u * (C_GOLD[2] - C_GOLD_DK[2])),
        )
    if gem:
        return C_GEM

    # 衣料：強制壓到深紫階（破壞官方白金藍／魂系雲紋色相）
    # 刻意壓低綠、抬藍紫，讓剪影仍是袍但色相完全不像官方
    if t < 0.16:
        return (18, 4, 32)
    if t < 0.32:
        u = (t - 0.16) / 0.16
        return (
            int(18 + u * (C_DEEP[0] - 18)),
            int(4 + u * (C_DEEP[1] - 4)),
            int(32 + u * (C_DEEP[2] - 32)),
        )
    if t < 0.55:
        u = (t - 0.32) / 0.23
        return (
            int(C_DEEP[0] + u * (C_MID[0] - C_DEEP[0])),
            int(C_DEEP[1] + u * (C_MID[1] - C_DEEP[1])),
            int(C_DEEP[2] + u * (C_MID[2] - C_DEEP[2])),
        )
    if t < 0.78:
        u = (t - 0.55) / 0.23
        return (
            int(C_MID[0] + u * (C_LITE[0] - C_MID[0])),
            int(C_MID[1] + u * (C_LITE[1] - C_MID[1])),
            int(C_MID[2] + u * (C_LITE[2] - C_MID[2])),
        )
    # 最高光：淡紫，勿漂白
    u = (t - 0.78) / 0.22
    return (
        int(C_LITE[0] + u * (C_PALE[0] - C_LITE[0]) * 0.7),
        int(C_LITE[1] + u * 40),
        int(C_LITE[2] + u * (C_PALE[2] - C_LITE[2]) * 0.85),
    )


def retexture_body_frame(im: Image.Image) -> Image.Image:
    """逐像素亮度映射；不做 soft 混色（避免雜訊迷彩）。"""
    im = im.convert("RGBA")
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ipx = im.load()
    opx = out.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = ipx[x, y]
            if a < 70:
                continue
            nr, ng, nb = map_pixel_voodoo(r, g, b, x, y, w, h)
            opx[x, y] = (nr, ng, nb, 255)
    return mt.harden(out)


def write_indexed_spr_from_images(path: Path, frames: list[Image.Image]) -> None:
    colors = mt.build_shared_palette(frames)
    buf = bytearray()
    buf += b"SP"
    buf += struct.pack("<H", 0x201)
    buf += struct.pack("<HH", len(frames), 0)
    for im in frames:
        raw, w, h = mt.quantize_with_palette(im, colors)
        enc = mt.rle_index0(raw)
        buf += struct.pack("<HHH", w, h, len(enc))
        buf += enc
    for r, g, b in colors:
        buf += bytes((r, g, b, 0))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(buf)


def build_body() -> list[Path]:
    written: list[Path] = []
    for src_stem, out_stem, gender in (
        (AB_M, OUT_M, MALE),
        (AB_F, OUT_F, FEMALE),
    ):
        src_spr = GRFF_BODY / gender / f"{src_stem}.spr"
        src_act = GRFF_BODY / gender / f"{src_stem}.act"
        if not src_spr.is_file():
            # fallback：本機 cardinal／既有 AB 路徑
            alt = FREERO / "data" / "sprite" / HUMAN / BODY / gender / f"{src_stem}.spr"
            if alt.is_file():
                src_spr = alt
                src_act = alt.with_suffix(".act")
            else:
                raise FileNotFoundError(src_spr)
        frames, _pal = decode_indexed_spr(src_spr)
        new_frames = [retexture_body_frame(fr) for fr in frames]
        dst_dir = FREERO / "data" / "sprite" / HUMAN / BODY / gender
        dst_dir.mkdir(parents=True, exist_ok=True)
        dst_spr = dst_dir / f"{out_stem}.spr"
        dst_act = dst_dir / f"{out_stem}.act"
        write_indexed_spr_from_images(dst_spr, new_frames)
        shutil.copy2(src_act, dst_act)
        written.extend([dst_spr, dst_act])
        # preview strip
        strip = Image.new("RGBA", (new_frames[0].size[0] * min(8, len(new_frames)), new_frames[0].size[1]))
        for i in range(min(8, len(new_frames))):
            fr = new_frames[i]
            strip.paste(fr, (i * fr.size[0], 0), fr)
        tag = "m" if gender == MALE else "f"
        strip.save(ROOT / "updater" / f"_preview_voodoo_body_{tag}.png")
        print("body", out_stem, dst_spr.stat().st_size, "frames", len(new_frames))
    # imf
    for folder in ("imf", "IMF"):
        for name in (
            f"soul_ascetic_{MALE}.imf",
            f"soul_ascetic_{FEMALE}.imf",
            f"soul_ascetic_riding_{MALE}.imf",
            f"soul_ascetic_riding_{FEMALE}.imf",
        ):
            src = GRFF_ROOT / folder / name
            if not src.is_file():
                src = GRFF_ROOT / "imf" / name
            if not src.is_file():
                # 本機既有
                local = FREERO / "data" / "imf" / name
                if local.is_file():
                    written.append(local)
                    continue
                raise FileNotFoundError(name)
            dst = FREERO / "data" / folder / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            written.append(dst)
    return written


def hat_map_color(r: int, g: int, b: int, a: int, x: int, y: int, w: int, h: int) -> tuple[int, int, int, int]:
    if a < 70:
        return (0, 0, 0, 0)
    if r > 245 and g < 20 and b > 245:
        return (0, 0, 0, 0)
    lum = (r * 299 + g * 587 + b * 114) / 1000.0
    t = max(0.0, min(1.0, lum / 255.0))
    # 原紅飾／亮邊 → 金；本體 → 深紫
    accent = r > g + 35 or (t > 0.55 and abs(r - g) < 30)
    brim = y > int(h * 0.55)
    crescent = abs(x - w // 2) < w // 8 and int(h * 0.25) < y < int(h * 0.45)
    if accent or crescent or (brim and t > 0.4 and (x + y) % 5 == 0):
        u = max(0.0, min(1.0, (t - 0.2) / 0.7))
        return (
            int(C_GOLD_DK[0] + u * (C_GOLD[0] - C_GOLD_DK[0])),
            int(C_GOLD_DK[1] + u * (C_GOLD[1] - C_GOLD_DK[1])),
            int(C_GOLD_DK[2] + u * (C_GOLD[2] - C_GOLD_DK[2])),
            255,
        )
    if t < 0.22:
        return (*C_DEEP, 255)
    if t < 0.45:
        u = (t - 0.22) / 0.23
        return (
            int(C_DEEP[0] + u * (C_MID[0] - C_DEEP[0])),
            int(C_DEEP[1] + u * (C_MID[1] - C_DEEP[1])),
            int(C_DEEP[2] + u * (C_MID[2] - C_DEEP[2])),
            255,
        )
    if t < 0.70:
        u = (t - 0.45) / 0.25
        return (
            int(C_MID[0] + u * (C_LITE[0] - C_MID[0])),
            int(C_MID[1] + u * (C_LITE[1] - C_MID[1])),
            int(C_MID[2] + u * (C_LITE[2] - C_MID[2])),
            255,
        )
    return (*C_PALE, 255)


def build_hat() -> list[Path]:
    written: list[Path] = []
    src_spr_m = vd.SPRITE_ACC / vd.MALE / f"{vd.MALE}_{vd.KR_BASE}.spr"
    src_spr_f = vd.SPRITE_ACC / vd.FEMALE / f"{vd.FEMALE}_{vd.KR_BASE}.spr"
    src_act_m = vd.SPRITE_ACC / vd.MALE / f"{vd.MALE}_{vd.KR_BASE}.act"
    src_act_f = vd.SPRITE_ACC / vd.FEMALE / f"{vd.FEMALE}_{vd.KR_BASE}.act"
    for p in (src_spr_m, src_spr_f, src_act_m, src_act_f):
        assert p.is_file(), p

    def process(src_spr: Path) -> list[Image.Image]:
        frames = mt.decode_spr(src_spr)
        out = []
        for fr in frames:
            fr = fr.convert("RGBA")
            px = fr.load()
            w, h = fr.size
            for y in range(h):
                for x in range(w):
                    r, g, b, a = px[x, y]
                    px[x, y] = hat_map_color(r, g, b, a, x, y, w, h)
            # 稀疏紫寶石點
            for y in range(h):
                for x in range(w):
                    r, g, b, a = px[x, y]
                    if a > 70 and (x * 5 + y * 9) % 53 == 0 and y > h // 3:
                        px[x, y] = (*C_GEM, 255)
            out.append(mt.harden(fr))
        return out

    frames_m = process(src_spr_m)
    frames_f = process(src_spr_f)
    assert len(frames_m) >= 29 and len(frames_f) >= 29, (len(frames_m), len(frames_f))
    for tag, frames in (("m", frames_m), ("f", frames_f)):
        strip = Image.new("RGBA", (frames[0].size[0] * 8, frames[0].size[1]))
        for i in range(8):
            fr = frames[i]
            strip.paste(fr, (i * fr.size[0], 0), fr)
        strip.save(ROOT / "updater" / f"_preview_39112_recolor_{tag}.png")

    stems = [vd.ACCNAME.lower(), vd.ACCNAME, f"_{vd.VIEW}"]
    for frames, gender, gacp, act_path in (
        (frames_m, vd.MALE, vd.MALE_ACP, src_act_m),
        (frames_f, vd.FEMALE, vd.FEMALE_ACP, src_act_f),
    ):
        spr_tmp = ROOT / "updater" / f"_tmp_vd_hat_{gender.encode('latin-1').hex()}.spr"
        vd.write_spr_rgba(spr_tmp, frames)
        spr_bytes = spr_tmp.read_bytes()
        actb = act_path.read_bytes()
        for folder, g in (
            (vd.SPRITE_ACC / gender, gender),
            (vd.SPRITE_ACC_ACP / gacp, gacp),
        ):
            folder.mkdir(parents=True, exist_ok=True)
            for stem in stems:
                spr = folder / f"{g}{stem}.spr"
                act = folder / f"{g}{stem}.act"
                spr.write_bytes(spr_bytes)
                act.write_bytes(actb)
                written.extend([spr, act])
        spr_tmp.unlink(missing_ok=True)
        print("hat OK", "male" if gender == vd.MALE else "female", "frames", len(frames))
    return written


def collect_publish_relpaths(extra: list[Path]) -> list[str]:
    rels: list[str] = []
    for p in extra:
        try:
            rel = p.relative_to(FREERO).as_posix()
        except ValueError:
            continue
        rels.append(rel)
    # 固定清單補強
    for gender_l, gender_a in ((vd.MALE, vd.MALE_ACP), (vd.FEMALE, vd.FEMALE_ACP)):
        for stem in (vd.ACCNAME.lower(), vd.ACCNAME, f"_{vd.VIEW}"):
            for base, g in (
                (f"data/sprite/{vd.ACC}/{gender_l}", gender_l),
                (f"data/sprite/{vd.ACC_ACP}/{gender_a}", gender_a),
            ):
                for ext in (".spr", ".act"):
                    rels.append(f"{base}/{g}{stem}{ext}")
    for gender in (MALE, FEMALE):
        for ext in (".spr", ".act"):
            rels.append(f"data/sprite/{HUMAN}/{BODY}/{gender}/soul_ascetic_{gender}{ext}")
    for name in (
        f"soul_ascetic_{MALE}.imf",
        f"soul_ascetic_{FEMALE}.imf",
        f"soul_ascetic_riding_{MALE}.imf",
        f"soul_ascetic_riding_{FEMALE}.imf",
    ):
        rels.append(f"data/imf/{name}")
        rels.append(f"data/IMF/{name}")
    for i in range(1, 6):
        res = f"rift_3911{i}"
        for ui in (UI["desktop"], UI["unicode"], UI["web"]):
            rels.append(f"data/texture/{ui}/item/{res}.bmp")
            rels.append(f"data/texture/{ui}/collection/{res}.bmp")
        for folder in (ITEM["desktop"], ITEM["unicode"], ITEM["web"]):
            rels.append(f"data/sprite/{folder}/{res}.spr")
            rels.append(f"data/sprite/{folder}/{res}.act")
    # unique
    seen = set()
    out = []
    for r in rels:
        if r not in seen:
            seen.add(r)
            out.append(r)
    return out


def copy_to_targets(relpaths: list[str]) -> list[str]:
    copied = []
    for rel in relpaths:
        src = FREERO / Path(rel)
        if not src.is_file():
            continue
        for root in (PATCH, WEBDATA, ROGRF):
            dst = root / Path(rel)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        copied.append(rel)
    # 同步本機 version 與 patch 對齊稍後腳本會升
    return copied


def merge_webdata_filelist(relpaths: list[str]) -> int:
    """合併變更檔進 webdata filelist，升 version（不跑會洗清單的說明 bat）。"""
    fl = WEBDATA / "filelist.txt"
    entries: dict[str, tuple[str, int]] = {}
    if fl.is_file():
        for line in fl.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) >= 2:
                # formats: path md5  or path md5 size
                path = parts[0].replace("\\", "/")
                digest = parts[1]
                size = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else 0
                entries[path] = (digest, size)
    updated = 0
    for rel in relpaths:
        p = WEBDATA / Path(rel)
        if not p.is_file():
            continue
        digest = hashlib.md5(p.read_bytes()).hexdigest()
        size = p.stat().st_size
        key = rel.replace("\\", "/")
        if entries.get(key) != (digest, size):
            entries[key] = (digest, size)
            updated += 1
    lines = ["# webdata merged filelist (voodoo redesign)", f"# files {len(entries)}"]
    for path in sorted(entries):
        digest, size = entries[path]
        lines.append(f"{path} {digest} {size}")
    fl.write_text("\n".join(lines) + "\n", encoding="utf-8")
    ver_path = WEBDATA / "version.txt"
    try:
        ver = int(ver_path.read_text(encoding="utf-8").strip()) if ver_path.is_file() else 0
    except ValueError:
        ver = 0
    ver += 1
    ver_path.write_text(str(ver) + "\n", encoding="utf-8")
    print("webdata filelist merged", updated, "changed; version", ver)
    return ver


def sync_freero_version(v: int) -> None:
    (FREERO / "version.txt").write_text(str(v) + "\n", encoding="utf-8")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--publish", action="store_true", help="複製 patch/webdata/rogrf 並升版")
    ap.add_argument("--body-only", action="store_true", help="只重做身體皮")
    ap.add_argument("--skip-icons", action="store_true")
    ap.add_argument("--skip-hat", action="store_true")
    args = ap.parse_args()

    written: list[Path] = []
    if not args.body_only and not args.skip_icons:
        print("=== 1) icons from GenerateImage sheet ===")
        icons = crop_sheet_icons()
        written += deploy_icons(icons)
    else:
        print("=== 1) icons skipped ===")

    print("=== 2) body heavy retexture → soul_ascetic slot ===")
    written += build_body()

    if not args.body_only and not args.skip_hat:
        print("=== 3) hat 29-frame RGBA recolor ===")
        written += build_hat()
    else:
        print("=== 3) hat skipped ===")

    print("OK freero files", len(written))
    if CONCEPT.is_file():
        print("concept ref", CONCEPT.name)

    if not args.publish:
        print("skip publish (pass --publish)")
        return 0

    print("=== 4) copy → patch / webdata / rogrf ===")
    rels = collect_publish_relpaths(written)
    copied = copy_to_targets(rels)
    print("copied", len(copied), "paths")

    print("=== 5) desktop publish script ===")
    import subprocess

    rc = subprocess.call(
        [sys.executable, str(ROOT / "updater" / "發布客戶端更新.py")],
        cwd=str(ROOT / "updater"),
    )
    if rc != 0:
        print("WARN desktop publish rc", rc)

    print("=== 6) webdata merge filelist ===")
    web_ver = merge_webdata_filelist(copied)
    desk_ver = 0
    try:
        desk_ver = int((PATCH / "version.txt").read_text(encoding="utf-8").strip())
    except Exception:
        pass
    sync_freero_version(desk_ver)
    print("DONE desktop/rogrf", desk_ver, "webdata", web_ver)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
