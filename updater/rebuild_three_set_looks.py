# -*- coding: utf-8 -*-
"""
三套裝外觀重建：巫毒（JATI 王冠帽）／嗜血（inquisitor）／金錢味（biolo）。

- 寫入自由仙境散檔 + 打包 custom_*_look.grf（各 36 檔結構）
- 更新 DATA.INI、NPC changebase、發布白名單
- 可選：set_hat_icons_sheet.png 裁切更新 rift_39112／39106／39101
- 預設複製到 patch／webdata（不跑發布腳本）

用法：python rebuild_three_set_looks.py [--skip-icons] [--skip-patch]
"""
from __future__ import annotations

import argparse
import shutil
import struct
import sys
from pathlib import Path

from PIL import Image, ImageEnhance

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
FREERO = Path(r"C:\Users\adi\Desktop\自由仙境")
OPEN = Path(r"C:\Users\adi\Desktop\開服")
GRFF_ROOT = Path(r"C:\Users\adi\Desktop\grff\KRODATAGRF\data")
GRFF_BODY = GRFF_ROOT / "sprite" / "ÀÎ°£Á·" / "¸öÅë"
PATCH = Path(r"C:\xampp\htdocs\patch")
WEBDATA = Path(r"C:\xampp\htdocs\webdata")

sys.path.insert(0, str(ROOT / "updater"))
sys.path.insert(0, str(ROOT / "tools"))
from check_custom_item_icons import ITEM, UI  # noqa: E402
import make_money_taste_set_39100 as mt  # noqa: E402
import make_voodoo_set_39111 as vd  # noqa: E402
import make_bloodlust_set_39105 as bl  # noqa: E402
import redesign_voodoo_full_art as rv  # noqa: E402
from grf_packer import build_grf  # noqa: E402

HUMAN = "ÀÎ°£Á·"
BODY = "¸öÅë"
MALE = "³²"
FEMALE = "¿©"

LK_M = "·Îµå³ªÀÌÆ®_³²"
LK_F = "·Îµå³ªÀÌÆ®_¿©"
WS_M = "È­ÀÌÆ®½º¹Ì½º_³²"
WS_F = "È­ÀÌÆ®½º¹Ì½º_¿©"

INQ_M = "inquisitor_³²"
INQ_F = "inquisitor_¿©"
BIO_M = "biolo_³²"
BIO_F = "biolo_¿©"
DK_M = "dragon_knight_³²"
DK_F = "dragon_knight_¿©"
ME_M = "meister_³²"
ME_F = "meister_¿©"

JATI_KR = "_자티왕관".encode("cp949").decode("latin-1")

# freero DATA.INI 實測約僅載入 1～9（超過則 data.grf 等後面條目不載 → LoadReputeInfoData / login UI 崩潰）
# 三套 look 必須合併成「一個」優先 GRF，不可各占一欄把總數撐到 11。
DATA_INI = """[Data]
1=custom_sets_look.grf
2=free.grf
3=data
4=FS.grf
5=Pattle.grf
6=18.grf
7=tro.grf
8=data.grf
9=sub.grf
"""

HAT_ICON_SHEET = Path(
    r"C:\Users\adi\.cursor\projects\c-Users-adi-Desktop-Pandas-1-2-4"
    r"\assets\set_hat_icons_sheet.png"
)

# ---------- indexed SPR helpers (from redesign_voodoo_full_art) ----------
decode_indexed_spr = rv.decode_indexed_spr
write_indexed_spr_from_images = rv.write_indexed_spr_from_images
retexture_body_frame = rv.retexture_body_frame

# Bloodlust body colors (heavy dark blood)
BL_DK = (6, 2, 4)
BL_MID = (38, 6, 10)
BL_LITE = (95, 18, 22)
BL_HI = (165, 28, 32)
BL_ACCENT = (200, 45, 50)

# Money taste body colors (heavy dark gold)
MT_DK = (14, 8, 4)
MT_MID = (55, 38, 12)
MT_LITE = (120, 88, 28)
MT_HI = (200, 158, 48)
MT_SHINE = (240, 210, 90)


def map_pixel_bloodlust(r: int, g: int, b: int, x: int, y: int, w: int, h: int) -> tuple[int, int, int]:
    lum = (r * 299 + g * 587 + b * 114) / 1000.0
    t = max(0.0, min(1.0, lum / 255.0))
    skin = r > 140 and g > 90 and b > 70 and abs(r - g) < 55 and r > b and t > 0.35
    if skin:
        return (int(r * 0.55 + 35), int(g * 0.35 + 12), int(b * 0.35 + 14))
    warm = max(0.0, min(1.0, ((r - b) + (r - g) * 0.4) / 100.0))
    trim = (not skin) and (t > 0.58 and abs(r - g) < 35) or (y > int(h * 0.78) and t > 0.45)
    if trim and warm > 0.2:
        u = max(0.0, min(1.0, (t - 0.35) / 0.55))
        return (
            int(BL_MID[0] + u * (BL_HI[0] - BL_MID[0]) + warm * 20),
            int(BL_MID[1] + u * (BL_HI[1] - BL_MID[1])),
            int(BL_MID[2] + u * (BL_HI[2] - BL_MID[2])),
        )
    if t < 0.14:
        return BL_DK
    if t < 0.32:
        u = (t - 0.14) / 0.18
        return (
            int(BL_DK[0] + u * (BL_MID[0] - BL_DK[0])),
            int(BL_DK[1] + u * (BL_MID[1] - BL_DK[1])),
            int(BL_DK[2] + u * (BL_MID[2] - BL_DK[2])),
        )
    if t < 0.58:
        u = (t - 0.32) / 0.26
        return (
            int(BL_MID[0] + u * (BL_LITE[0] - BL_MID[0]) + warm * 25),
            int(BL_MID[1] + u * (BL_LITE[1] - BL_MID[1])),
            int(BL_MID[2] + u * (BL_LITE[2] - BL_MID[2])),
        )
    u = (t - 0.58) / 0.42
    return (
        int(BL_LITE[0] + u * (BL_ACCENT[0] - BL_LITE[0])),
        int(BL_LITE[1] + u * (BL_ACCENT[1] - BL_LITE[1])),
        int(BL_LITE[2] + u * (BL_ACCENT[2] - BL_LITE[2])),
    )


def map_pixel_money(r: int, g: int, b: int, x: int, y: int, w: int, h: int) -> tuple[int, int, int]:
    lum = (r * 299 + g * 587 + b * 114) / 1000.0
    t = max(0.0, min(1.0, lum / 255.0))
    skin = r > 140 and g > 90 and b > 70 and abs(r - g) < 55 and r > b and t > 0.35
    if skin:
        return (int(r * 0.68 + 42), int(g * 0.58 + 32), int(b * 0.42 + 16))
    metallic = (not skin) and t > 0.52 and abs(r - g) < 40 and r > b + 15
    rivet = (not skin) and (x + y * 3) % 23 == 0 and 0.35 < t < 0.75
    if metallic or rivet:
        u = max(0.0, min(1.0, (t - 0.35) / 0.55))
        return (
            int(MT_MID[0] + u * (MT_SHINE[0] - MT_MID[0])),
            int(MT_MID[1] + u * (MT_SHINE[1] - MT_MID[1])),
            int(MT_MID[2] + u * (MT_SHINE[2] - MT_MID[2])),
        )
    if t < 0.16:
        return MT_DK
    if t < 0.38:
        u = (t - 0.16) / 0.22
        return (
            int(MT_DK[0] + u * (MT_MID[0] - MT_DK[0])),
            int(MT_DK[1] + u * (MT_MID[1] - MT_DK[1])),
            int(MT_DK[2] + u * (MT_MID[2] - MT_DK[2])),
        )
    if t < 0.65:
        u = (t - 0.38) / 0.27
        return (
            int(MT_MID[0] + u * (MT_LITE[0] - MT_MID[0])),
            int(MT_MID[1] + u * (MT_LITE[1] - MT_MID[1])),
            int(MT_MID[2] + u * (MT_LITE[2] - MT_MID[2])),
        )
    u = (t - 0.65) / 0.35
    return (
        int(MT_LITE[0] + u * (MT_HI[0] - MT_LITE[0])),
        int(MT_LITE[1] + u * (MT_HI[1] - MT_LITE[1])),
        int(MT_LITE[2] + u * (MT_HI[2] - MT_LITE[2])),
    )


def retexture_frame(im: Image.Image, mapper) -> Image.Image:
    im = im.convert("RGBA")
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ipx, opx = im.load(), out.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = ipx[x, y]
            if a < 70:
                continue
            nr, ng, nb = mapper(r, g, b, x, y, w, h)
            opx[x, y] = (nr, ng, nb, 255)
    return mt.harden(out)


def build_body_from_base(
    src_m: str,
    src_f: str,
    out_m: str,
    out_f: str,
    mapper,
    preview_prefix: str,
) -> list[Path]:
    written: list[Path] = []
    for src_stem, out_stem, gender, tag in (
        (src_m, out_m, MALE, "m"),
        (src_f, out_f, FEMALE, "f"),
    ):
        src_spr = GRFF_BODY / gender / f"{src_stem}.spr"
        src_act = GRFF_BODY / gender / f"{src_stem}.act"
        if not src_spr.is_file():
            raise FileNotFoundError(src_spr)
        frames, _ = decode_indexed_spr(src_spr)
        new_frames = [retexture_frame(fr, mapper) for fr in frames]
        dst_dir = FREERO / "data" / "sprite" / HUMAN / BODY / gender
        dst_dir.mkdir(parents=True, exist_ok=True)
        dst_spr = dst_dir / f"{out_stem}.spr"
        dst_act = dst_dir / f"{out_stem}.act"
        write_indexed_spr_from_images(dst_spr, new_frames)
        shutil.copy2(src_act, dst_act)
        written.extend([dst_spr, dst_act])
        strip = Image.new(
            "RGBA",
            (new_frames[0].size[0] * min(8, len(new_frames)), new_frames[0].size[1]),
        )
        for i in range(min(8, len(new_frames))):
            fr = new_frames[i]
            strip.paste(fr, (i * fr.size[0], 0), fr)
        strip.save(ROOT / "updater" / f"_preview_{preview_prefix}_body_{tag}.png")
        print("body", out_stem, len(new_frames), "frames")
    return written


def copy_imf(stem_prefix: str) -> list[Path]:
    written: list[Path] = []
    names = [
        f"{stem_prefix}_{MALE}.imf",
        f"{stem_prefix}_{FEMALE}.imf",
        f"{stem_prefix}_riding_{MALE}.imf",
        f"{stem_prefix}_riding_{FEMALE}.imf",
    ]
    for folder in ("imf", "IMF"):
        for name in names:
            src = GRFF_ROOT / folder / name
            if not src.is_file():
                src = GRFF_ROOT / "imf" / name
            if not src.is_file():
                raise FileNotFoundError(name)
            dst = FREERO / "data" / folder / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            written.append(dst)
    return written


def restore_official_body(out_m: str, out_f: str) -> list[Path]:
    """自 GRFF 還原官方 dragon_knight／meister 散檔。"""
    written: list[Path] = []
    for out_stem, gender in ((out_m, MALE), (out_f, FEMALE)):
        src_spr = GRFF_BODY / gender / f"{out_stem}.spr"
        src_act = GRFF_BODY / gender / f"{out_stem}.act"
        if not src_spr.is_file() or not src_act.is_file():
            print("WARN skip restore", out_stem)
            continue
        dst_dir = FREERO / "data" / "sprite" / HUMAN / BODY / gender
        dst_dir.mkdir(parents=True, exist_ok=True)
        dst_spr = dst_dir / f"{out_stem}.spr"
        dst_act = dst_dir / f"{out_stem}.act"
        shutil.copy2(src_spr, dst_spr)
        shutil.copy2(src_act, dst_act)
        written.extend([dst_spr, dst_act])
        print("restored official", out_stem)
    return written


def jati_hat_map(r: int, g: int, b: int, a: int, x: int, y: int, w: int, h: int) -> tuple[int, int, int, int]:
    """JATI 王冠 → 暗紫＋金（indexed 逐像素）。"""
    if a < 70:
        return (0, 0, 0, 0)
    if r > 245 and g < 20 and b > 245:
        return (0, 0, 0, 0)
    lum = (r * 299 + g * 587 + b * 114) / 1000.0
    t = max(0.0, min(1.0, lum / 255.0))
    crown_tip = y < int(h * 0.35)
    band = int(h * 0.35) <= y <= int(h * 0.55)
    gem = abs(x - w // 2) < max(2, w // 10) and band and (x + y) % 17 == 0
    gold_bit = t > 0.55 and (abs(r - g) < 35 or crown_tip)
    if gold_bit:
        u = max(0.0, min(1.0, (t - 0.3) / 0.6))
        return (
            int(rv.C_GOLD_DK[0] + u * (rv.C_GOLD[0] - rv.C_GOLD_DK[0])),
            int(rv.C_GOLD_DK[1] + u * (rv.C_GOLD[1] - rv.C_GOLD_DK[1])),
            int(rv.C_GOLD_DK[2] + u * (rv.C_GOLD[2] - rv.C_GOLD_DK[2])),
            255,
        )
    if gem:
        return (*rv.C_GEM, 255)
    if t < 0.22:
        return (*rv.C_DEEP, 255)
    if t < 0.48:
        u = (t - 0.22) / 0.26
        return (
            int(rv.C_DEEP[0] + u * (rv.C_MID[0] - rv.C_DEEP[0])),
            int(rv.C_DEEP[1] + u * (rv.C_MID[1] - rv.C_DEEP[1])),
            int(rv.C_DEEP[2] + u * (rv.C_MID[2] - rv.C_DEEP[2])),
            255,
        )
    if t < 0.72:
        u = (t - 0.48) / 0.24
        return (
            int(rv.C_MID[0] + u * (rv.C_LITE[0] - rv.C_MID[0])),
            int(rv.C_MID[1] + u * (rv.C_LITE[1] - rv.C_MID[1])),
            int(rv.C_MID[2] + u * (rv.C_LITE[2] - rv.C_MID[2])),
            255,
        )
    return (*rv.C_PALE, 255)


def build_voodoo_hat() -> list[Path]:
    written: list[Path] = []
    acc_root = GRFF_ROOT / "sprite" / vd.ACC
    for gender, gacp, tag in ((vd.MALE, vd.MALE_ACP, "m"), (vd.FEMALE, vd.FEMALE_ACP, "f")):
        src_spr = acc_root / gender / f"{gender}{JATI_KR}.spr"
        src_act = acc_root / gender / f"{gender}{JATI_KR}.act"
        assert src_spr.is_file() and src_act.is_file(), (src_spr, src_act)
        frames, _ = decode_indexed_spr(src_spr)
        out_frames: list[Image.Image] = []
        for fr in frames:
            fr = fr.convert("RGBA")
            px = fr.load()
            w, h = fr.size
            for y in range(h):
                for x in range(w):
                    r, g, b, a = px[x, y]
                    px[x, y] = jati_hat_map(r, g, b, a, x, y, w, h)
            out_frames.append(mt.harden(fr))
        strip = Image.new("RGBA", (out_frames[0].size[0] * min(8, len(out_frames)), out_frames[0].size[1]))
        for i in range(min(8, len(out_frames))):
            fr = out_frames[i]
            strip.paste(fr, (i * fr.size[0], 0), fr)
        strip.save(ROOT / "updater" / f"_preview_voodoo_hat_new_{tag}.png")
        spr_tmp = ROOT / "updater" / f"_tmp_voodoo_jati_{tag}.spr"
        write_indexed_spr_from_images(spr_tmp, out_frames)
        spr_bytes = spr_tmp.read_bytes()
        actb = src_act.read_bytes()
        stems = [vd.ACCNAME.lower(), vd.ACCNAME, f"_{vd.VIEW}"]
        for folder, g in ((vd.SPRITE_ACC / gender, gender), (vd.SPRITE_ACC_ACP / gacp, gacp)):
            folder.mkdir(parents=True, exist_ok=True)
            for stem in stems:
                spr = folder / f"{g}{stem}.spr"
                act = folder / f"{g}{stem}.act"
                spr.write_bytes(spr_bytes)
                act.write_bytes(actb)
                written.extend([spr, act])
        spr_tmp.unlink(missing_ok=True)
        print("voodoo hat JATI indexed", tag, len(out_frames), "frames")
    return written


def bloodlust_hat_map(r: int, g: int, b: int, a: int, x: int, y: int, w: int, h: int) -> tuple[int, int, int, int]:
    if a < 70:
        return (0, 0, 0, 0)
    nr, ng, nb = map_pixel_bloodlust(r, g, b, x, y, w, h)
    lum = (r * 299 + g * 587 + b * 114) / 1000.0
    if lum > 0.5 and (x * 5 + y * 7) % 19 == 0:
        nr, ng, nb = BL_ACCENT
    return (nr, ng, nb, 255)


def build_hat_eight(
    module,
    map_fn,
    preview_name: str,
) -> list[Path]:
    written: list[Path] = []
    acc = module.ACC
    kr_base = module.KR_BASE
    src_spr_m = module.SPRITE_ACC / module.MALE / f"{module.MALE}_{kr_base}.spr"
    src_spr_f = module.SPRITE_ACC / module.FEMALE / f"{module.FEMALE}_{kr_base}.spr"
    src_act_m = module.SPRITE_ACC / module.MALE / f"{module.MALE}_{kr_base}.act"
    src_act_f = module.SPRITE_ACC / module.FEMALE / f"{module.FEMALE}_{kr_base}.act"
    for p in (src_spr_m, src_spr_f, src_act_m, src_act_f):
        assert p.is_file(), p

    def process(src_spr: Path) -> list[Image.Image]:
        src_frames = mt.decode_spr(src_spr)[:8]
        out = []
        for i, fr in enumerate(src_frames):
            fr = fr.convert("RGBA")
            px = fr.load()
            w, h = fr.size
            for y in range(h):
                for x in range(w):
                    r, g, b, a = px[x, y]
                    px[x, y] = map_fn(r, g, b, a, x, y, w, h)
            if module is bl:
                fr = bl.add_blood_marks(fr, i)
            elif module is mt:
                fr = mt.add_money_marks(fr, i)
            out.append(mt.harden(fr))
        return out

    frames_m = process(src_spr_m)
    frames_f = process(src_spr_f)
    for tag, frames in (("m", frames_m), ("f", frames_f)):
        strip = Image.new("RGBA", (frames[0].size[0] * 8, frames[0].size[1]))
        for i, fr in enumerate(frames):
            strip.paste(fr, (i * fr.size[0], 0), fr)
        strip.save(ROOT / "updater" / f"_preview_{preview_name}_hat_{tag}.png")

    stems = [module.ACCNAME.lower(), module.ACCNAME, f"_{module.VIEW}"]
    for frames, gender, gacp, act_path in (
        (frames_m, module.MALE, module.MALE_ACP, src_act_m),
        (frames_f, module.FEMALE, module.FEMALE_ACP, src_act_f),
    ):
        spr_tmp = ROOT / "updater" / f"_tmp_{preview_name}_{gender.encode('latin-1').hex()}.spr"
        mt.write_spr_eight(spr_tmp, frames)
        spr_bytes = spr_tmp.read_bytes()
        actb = mt.patch_act_true_eight(act_path, frames)
        for folder, g in (
            (module.SPRITE_ACC / gender, gender),
            (module.SPRITE_ACC_ACP / gacp, gacp),
        ):
            folder.mkdir(parents=True, exist_ok=True)
            for stem in stems:
                spr = folder / f"{g}{stem}.spr"
                act = folder / f"{g}{stem}.act"
                spr.write_bytes(spr_bytes)
                act.write_bytes(actb)
                written.extend([spr, act])
        spr_tmp.unlink(missing_ok=True)
        print(f"{preview_name} hat OK", "male" if gender == module.MALE else "female")
    return written


def money_hat_map(r: int, g: int, b: int, a: int, x: int, y: int, w: int, h: int) -> tuple[int, int, int, int]:
    if a < 70:
        return (0, 0, 0, 0)
    nr, ng, nb = map_pixel_money(r, g, b, x, y, w, h)
    if (x + y) % 29 == 0 and a > 70:
        nr, ng, nb = MT_SHINE
    return (nr, ng, nb, 255)


# ACP 路徑 bytes（對齊舊 custom_voodoo_look.grf；桌面 CP950「學撮餌葬／女」）
ACP_ACC_FOLDER = bytes.fromhex("f9caf5c9ecc8edf7")
ACP_GENDER_M = bytes.fromhex("b3b2")
ACP_GENDER_F = bytes.fromhex("d7e7")


def _grf_key(*parts: str) -> bytes:
    """組 GRF 路徑 key（各段 latin-1 或 CP950）。"""
    chunks: list[bytes] = []
    for part in parts:
        try:
            chunks.append(part.encode("latin-1"))
        except UnicodeEncodeError:
            chunks.append(part.encode("cp950"))
    return b"\\".join(chunks)


def collect_grf_entries(body_stem_m: str, acc_module, imf_prefix: str) -> list[tuple[bytes, Path]]:
    """36 檔結構：身 4 + imf×2 8 + 帽 Latin-1／ACP 各 12。"""
    body_stem_f = body_stem_m.replace(MALE, FEMALE)
    entries: list[tuple[bytes, Path]] = []

    def add(key: bytes, disk: Path) -> None:
        if not disk.is_file():
            raise FileNotFoundError(disk)
        entries.append((key, disk))

    for gender, stem in ((MALE, body_stem_m), (FEMALE, body_stem_f)):
        for ext in (".spr", ".act"):
            disk = FREERO / "data" / "sprite" / HUMAN / BODY / gender / f"{stem}{ext}"
            add(_grf_key("data", "sprite", HUMAN, BODY, gender, f"{stem}{ext}"), disk)

    for folder in ("imf", "IMF"):
        for name in (
            f"{imf_prefix}_{MALE}.imf",
            f"{imf_prefix}_{FEMALE}.imf",
            f"{imf_prefix}_riding_{MALE}.imf",
            f"{imf_prefix}_riding_{FEMALE}.imf",
        ):
            disk = FREERO / "data" / folder / name
            add(_grf_key("data", folder, name), disk)

    stems = [acc_module.ACCNAME.lower(), acc_module.ACCNAME, f"_{acc_module.VIEW}"]
    acc_latin = acc_module.ACC
    for gender, gacp, acp_gender_b in (
        (acc_module.MALE, acc_module.MALE_ACP, ACP_GENDER_M),
        (acc_module.FEMALE, acc_module.FEMALE_ACP, ACP_GENDER_F),
    ):
        for stem in stems:
            for ext in (".spr", ".act"):
                fname = f"{gender}{stem}{ext}"
                disk_l = acc_module.SPRITE_ACC / gender / fname
                add(_grf_key("data", "sprite", acc_latin, gender, fname), disk_l)
                disk_a = acc_module.SPRITE_ACC_ACP / gacp / f"{gacp}{stem}{ext}"
                acp_fname = acp_gender_b + stem.encode("ascii") + ext.encode("ascii")
                acp_key = b"data\\sprite\\" + ACP_ACC_FOLDER + b"\\" + acp_gender_b + b"\\" + acp_fname
                add(acp_key, disk_a)
    return entries


def pack_look_grf(grf_name: str, grf_entries: list[tuple[bytes, Path]]) -> Path:
    out_path = FREERO / grf_name
    tmp_path = ROOT / "updater" / f"_tmp_{grf_name}"
    files: list[tuple[bytes, str]] = [(key, str(disk)) for key, disk in grf_entries]
    print(f"=== pack {grf_name} ({len(files)} files) ===")
    ok = build_grf(files, str(tmp_path))
    if not ok:
        raise RuntimeError(f"build_grf failed: {grf_name}")
    try:
        shutil.copy2(tmp_path, out_path)
        tmp_path.unlink(missing_ok=True)
        print("packed", out_path, out_path.stat().st_size, "bytes")
        return out_path
    except PermissionError:
        print(f"WARN locked: {out_path} — kept {tmp_path} (close freero and rerun)")
        return tmp_path


def merge_sets_look_grf(parts: list[Path], out_name: str = "custom_sets_look.grf") -> Path:
    """合併多個 look GRF → 單一優先 GRF（DATA.INI 只占 1 欄）。"""
    import struct
    import zlib

    header_len = 46

    def read_entries(path: Path) -> list[tuple[bytes, int, int, int, int, bytes]]:
        with path.open("rb") as f:
            data = f.read(header_len)
            if data[:15] != b"Master of Magic":
                raise RuntimeError(f"bad GRF signature: {path}")
            off, = struct.unpack("<I", data[30:34])
            b, a = struct.unpack("<II", data[34:42])
            fc = a - b - 7
            f.seek(off + header_len)
            csize, _rsize = struct.unpack("<II", f.read(8))
            idx = zlib.decompress(f.read(csize))
            entries: list[tuple[bytes, int, int, int, int, bytes]] = []
            i = 0
            while i < len(idx) and len(entries) < fc:
                z = idx.find(b"\x00", i)
                if z < 0:
                    break
                name = idx[i:z]
                i = z + 1
                if i + 17 > len(idx):
                    break
                compressed, archived, real = struct.unpack("<III", idx[i : i + 12])
                flag = idx[i + 12]
                pos, = struct.unpack("<I", idx[i + 13 : i + 17])
                i += 17
                f.seek(pos + header_len)
                blob = f.read(archived)
                entries.append((name, compressed, archived, real, flag, blob))
            return entries

    by: dict[bytes, tuple[bytes, int, int, int, int, bytes]] = {}
    for p in parts:
        if not p.is_file():
            print("WARN merge skip missing", p)
            continue
        for e in read_entries(p):
            by[e[0]] = e
        print("merge from", p.name, "→", len(by), "unique")

    items = list(by.values())
    out_path = FREERO / out_name
    tmp_path = ROOT / "updater" / f"_tmp_{out_name}"
    with tmp_path.open("wb") as f:
        f.write(b"\x00" * header_len)
        index_raw = b""
        for name, compressed, archived, real, flag, blob in items:
            pos = f.tell() - header_len
            f.write(blob)
            index_raw += name + b"\x00"
            index_raw += struct.pack("<III", compressed, archived, real)
            index_raw += struct.pack("<B", flag & 0xFF)
            index_raw += struct.pack("<I", pos)
        idx_comp = zlib.compress(index_raw, 9)
        index_offset = f.tell() - header_len
        f.write(struct.pack("<II", len(idx_comp), len(index_raw)))
        f.write(idx_comp)
        header = b"Master of Magic" + (b"\x00" * 15)
        header += struct.pack("<I", index_offset)
        header += struct.pack("<II", 0, len(items) + 7)
        header += struct.pack("<I", 0x200)
        f.seek(0)
        f.write(header)
    try:
        shutil.copy2(tmp_path, out_path)
        tmp_path.unlink(missing_ok=True)
        print("merged", out_path, out_path.stat().st_size, "bytes", len(items), "files")
        return out_path
    except PermissionError:
        print(f"WARN locked: {out_path} — kept {tmp_path} (close freero and copy)")
        return tmp_path


def write_data_ini() -> None:
    # ASCII CRLF；勿用 UTF-8 BOM，避免部分 Ragexe 解析異常
    (FREERO / "DATA.INI").write_bytes(DATA_INI.replace("\n", "\r\n").encode("ascii"))
    print("DATA.INI written (9 entries, merged custom_sets_look.grf first)")


def update_npc_scripts() -> None:
    patches = [
        (
            ROOT / "npc" / "custom" / "bloodlust_appearance.txt",
            [
                ("Job_Dragon_Knight view", "Job_Inquisitor view (inquisitor stem)"),
                ("recolored Lord Knight body as Job_Dragon_Knight view", "recolored Lord Knight body as Job_Inquisitor view"),
                ("changebase JOB_DRAGON_KNIGHT", "changebase JOB_INQUISITOR"),
            ],
        ),
        (
            ROOT / "npc" / "custom" / "money_taste_appearance.txt",
            [
                ("Job_Meister view", "Job_Biolo view (biolo stem)"),
                ("recolored Whitesmith body as Job_Meister view", "recolored Whitesmith body as Job_Biolo view"),
                ("changebase JOB_MEISTER", "changebase JOB_BIOLO"),
            ],
        ),
    ]
    for src_path, replacements in patches:
        text = src_path.read_text(encoding="utf-8")
        for old, new in replacements:
            text = text.replace(old, new)
        src_path.write_text(text, encoding="utf-8")
        dst = OPEN / "npc" / "custom" / src_path.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(text, encoding="utf-8")
        print("npc updated", src_path.name)


def patch_publish_whitelist() -> None:
    path = ROOT / "updater" / "發布客戶端更新.py"
    text = path.read_text(encoding="utf-8")
    if "custom_sets_look.grf" not in text:
        text = text.replace(
            '    "custom_voodoo_look.grf",\n',
            '    "custom_sets_look.grf",\n'
            '    "custom_voodoo_look.grf",\n',
        )
    if "custom_bloodlust_look.grf" not in text:
        text = text.replace(
            '    "custom_voodoo_look.grf",\n',
            '    "custom_voodoo_look.grf",\n'
            '    "custom_bloodlust_look.grf",\n'
            '    "custom_money_taste_look.grf",\n',
        )
    markers_add = [
    '    "inquisitor_³²",\n    "inquisitor_¿©",\n',
    '    "biolo_³²",\n    "biolo_¿©",\n',
    ]
    if "inquisitor_³²" not in text:
        text = text.replace(
            '    "dragon_knight_¿©",\n',
            '    "dragon_knight_¿©",\n' + markers_add[0],
        )
    if "biolo_³²" not in text:
        text = text.replace(
            '    "meister_¿©",\n',
            '    "meister_¿©",\n' + markers_add[1],
        )
    path.write_text(text, encoding="utf-8")
    print("whitelist patched", path.name)


def near_magenta(r: int, g: int, b: int) -> bool:
    return abs(r - 255) + abs(g - 0) + abs(b - 255) < 120 or (r > 200 and b > 200 and g < 90)


def deploy_hat_icons(skip: bool) -> list[Path]:
    if skip or not HAT_ICON_SHEET.is_file():
        print("skip hat icons", HAT_ICON_SHEET)
        return []
    sheet = Image.open(HAT_ICON_SHEET).convert("RGBA")
    w, h = sheet.size
    px = sheet.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if near_magenta(r, g, b):
                px[x, y] = (0, 0, 0, 0)
    y0, y1 = int(h * 0.12), int(h * 0.88)
    margin_x = int(w * 0.03)
    usable = w - margin_x * 2
    cell = usable / 3
    targets = [("rift_39112", 0), ("rift_39106", 1), ("rift_39101", 2)]
    written: list[Path] = []
    tpl_spr, tpl_act = mt.find_drop_template()
    for res, idx in targets:
        x0 = int(margin_x + cell * idx + cell * 0.06)
        x1 = int(margin_x + cell * (idx + 1) - cell * 0.06)
        crop = sheet.crop((x0, y0, x1, y1)).convert("RGBA")
        bbox = crop.getbbox()
        if bbox:
            crop = crop.crop(bbox)
        crop = ImageEnhance.Contrast(crop).enhance(1.08)
        crop.save(ROOT / "updater" / f"_preview_{res}_hat_icon.png")
        bmp24 = mt.to_bmp24(crop, (24, 24))
        bmp75 = mt.to_bmp24(crop, (75, 100))
        for ui in (UI["desktop"], UI["unicode"], UI["web"]):
            for sub, bmp in (("item", bmp24), ("collection", bmp75)):
                p = FREERO / "data" / "texture" / ui / sub / f"{res}.bmp"
                mt.write_bmp(p, bmp)
                written.append(p)
        for folder in (ITEM["desktop"], ITEM["unicode"], ITEM["web"]):
            d = FREERO / "data" / "sprite" / folder
            d.mkdir(parents=True, exist_ok=True)
            spr = d / f"{res}.spr"
            act = d / f"{res}.act"
            mt.write_simple_drop_spr(spr, crop)
            shutil.copy2(tpl_act if tpl_act.is_file() else tpl_spr.with_suffix(".act"), act)
            written.extend([spr, act])
        print("hat icon", res)
    return written


def copy_to_patch_webdata(extra_paths: list[Path]) -> list[str]:
    copied: list[str] = []
    candidates: list[Path] = [
        FREERO / "DATA.INI",
        FREERO / "custom_sets_look.grf",
        FREERO / "custom_voodoo_look.grf",
        FREERO / "custom_voodoo_look2.grf",
        FREERO / "custom_bloodlust_look.grf",
        FREERO / "custom_money_taste_look.grf",
    ]
    candidates.extend(extra_paths)
    for src in candidates:
        if not src.is_file():
            continue
        try:
            rel = src.relative_to(FREERO).as_posix()
        except ValueError:
            rel = src.name
        for root in (PATCH, WEBDATA):
            dst = root / Path(rel)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        copied.append(rel)
    print("copied to patch/webdata", len(copied), "paths")
    return copied


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-icons", action="store_true")
    ap.add_argument("--skip-patch", action="store_true", help="不複製 patch/webdata")
    args = ap.parse_args()

    all_written: list[Path] = []

    print("=== 1) Voodoo: body + JATI crown hat ===")
    all_written += rv.build_body()
    all_written += build_voodoo_hat()
    voodoo_entries = collect_grf_entries("soul_ascetic_³²", vd, "soul_ascetic")
    pack_look_grf("custom_voodoo_look.grf", voodoo_entries)

    print("=== 2) Bloodlust: restore DK + inquisitor body/hat ===")
    all_written += restore_official_body(DK_M, DK_F)
    all_written += build_body_from_base(LK_M, LK_F, INQ_M, INQ_F, map_pixel_bloodlust, "bloodlust")
    all_written += copy_imf("inquisitor")
    all_written += build_hat_eight(bl, bloodlust_hat_map, "bloodlust")
    blood_entries = collect_grf_entries("inquisitor_³²", bl, "inquisitor")
    pack_look_grf("custom_bloodlust_look.grf", blood_entries)

    print("=== 3) Money taste: restore meister + biolo body/hat ===")
    all_written += restore_official_body(ME_M, ME_F)
    all_written += build_body_from_base(WS_M, WS_F, BIO_M, BIO_F, map_pixel_money, "money")
    all_written += copy_imf("biolo")
    all_written += build_hat_eight(mt, money_hat_map, "money")
    money_entries = collect_grf_entries("biolo_³²", mt, "biolo")
    pack_look_grf("custom_money_taste_look.grf", money_entries)

    print("=== 3b) merge → custom_sets_look.grf (DATA.INI 單欄) ===")
    # look2 若存在優先於 look（避免 freero 鎖檔時 look 過舊）
    voodoo_part = FREERO / "custom_voodoo_look2.grf"
    if not voodoo_part.is_file():
        voodoo_part = FREERO / "custom_voodoo_look.grf"
    merge_sets_look_grf(
        [
            voodoo_part,
            FREERO / "custom_bloodlust_look.grf",
            FREERO / "custom_money_taste_look.grf",
        ]
    )

    print("=== 4) DATA.INI + NPC + whitelist ===")
    write_data_ini()
    update_npc_scripts()
    patch_publish_whitelist()

    print("=== 5) optional hat icons ===")
    all_written += deploy_hat_icons(args.skip_icons)

    if not args.skip_patch:
        print("=== 6) copy → patch / webdata ===")
        copy_to_patch_webdata(all_written)

    print("DONE rebuild_three_set_looks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
