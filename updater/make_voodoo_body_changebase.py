# -*- coding: utf-8 -*-
"""
巫毒套裝全身外觀（changebase／LOOK_BASE）

★ 整套美術重設計請跑：updater/redesign_voodoo_full_art.py [--publish]
  （GenerateImage 圖示＋大幅紫金重繪身體＋29幀帽；對齊金錢味流程）

本檔保留舊「輕量調色」入口；正式成品以 redesign_voodoo_full_art 為準。

槽位：JOB_SOUL_ASCETIC → soul_ascetic_{남|여}
  （Pre-Re 未開職；專供巫毒套，非官方魂系外觀；不佔 Cardinal）
骨架：大主教 spr/act 幀結構當人偶，著色／紋理為自創紫金祭祀。
不改髮型；不做 Costume_Garment 外套道具。
"""
from __future__ import annotations

import shutil
import struct
import sys
from pathlib import Path

FREERO = Path(r"C:\Users\adi\Desktop\自由仙境")
GRFF_ROOT = Path(r"C:\Users\adi\Desktop\grff\KRODATAGRF\data")
GRFF_BODY = GRFF_ROOT / "sprite" / "ÀÎ°£Á·" / "¸öÅë"

HUMAN = "ÀÎ°£Á·"  # 인간족
BODY = "¸öÅë"  # 몸통
MALE = "³²"  # 남
FEMALE = "¿©"  # 여
# 아크비숍_남 / 여
AB_M = "¾ÆÅ©ºñ¼ó_³²"
AB_F = "¾ÆÅ©ºñ¼ó_¿©"
# 專用槽 stem（JOB_SOUL_ASCETIC）
OUT_M = "soul_ascetic_³²"
OUT_F = "soul_ascetic_¿©"

# rift_39111～15 主色（collection 採樣）
# dark (32,0,80) mid (80,32,144) lite (160,112,224) pale (224,192,240) gold (240,208,96)


def read_spr(path: Path) -> tuple[list[tuple[int, int, bytes]], bytes]:
    data = path.read_bytes()
    assert data[:2] == b"SP", path
    ver = struct.unpack_from("<H", data, 2)[0]
    npal, nrgba = struct.unpack_from("<HH", data, 4)
    assert ver == 0x201, (path, hex(ver))
    off = 8
    frames: list[tuple[int, int, bytes]] = []
    for _ in range(npal):
        w, h, esz = struct.unpack_from("<HHH", data, off)
        off += 6
        frames.append((w, h, data[off : off + esz]))
        off += esz
    for _ in range(nrgba):
        w, h, esz = struct.unpack_from("<HHH", data, off)
        off += 6 + esz
    pal = data[off : off + 1024]
    if len(pal) < 1024:
        pal = pal + bytes(1024 - len(pal))
    return frames, pal


def write_spr(path: Path, frames: list[tuple[int, int, bytes]], pal: bytes) -> None:
    buf = bytearray()
    buf += b"SP"
    buf += struct.pack("<H", 0x201)
    buf += struct.pack("<HH", len(frames), 0)
    for w, h, enc in frames:
        buf += struct.pack("<HHH", w, h, len(enc))
        buf += enc
    buf += pal[:1024]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(buf)


def voodoo_recolor_palette(pal: bytes) -> bytes:
    """聖職原色 → 對齊裝備圖：深紫／紫／淡紫＋金飾（祭祀巫毒）。"""
    out = bytearray(pal)
    for i in range(1, 256):
        r, g, b, a = pal[i * 4 : i * 4 + 4]
        if r > 245 and g < 20 and b > 245:
            continue
        lum = (r * 299 + g * 587 + b * 114) / 1000.0
        t = max(0.0, min(1.0, lum / 255.0))
        skin = r > 140 and g > 90 and b > 70 and abs(r - g) < 55 and r > b
        # 原衣亮邊／金屬感 → 金飾（對齊 rift 金）
        metallic = (not skin) and t > 0.55 and abs(r - g) < 35 and r > 160 and b < r - 20
        warm_accent = (not skin) and r > g + 45 and r > b + 20 and t > 0.35
        if skin and t > 0.35:
            nr = int(r * 0.62 + 28)
            ng = int(g * 0.40 + 14)
            nb = int(b * 0.48 + 36)
        elif metallic or warm_accent:
            u = max(0.0, min(1.0, (t - 0.35) / 0.55))
            nr = int(168 + u * 72)   # → ~240
            ng = int(120 + u * 88)   # → ~208
            nb = int(40 + u * 56)    # → ~96
        elif t < 0.20:
            u = t / 0.20
            nr = int(16 + u * 16)    # → 32
            ng = int(0 + u * 0)
            nb = int(40 + u * 40)    # → 80
        elif t < 0.45:
            u = (t - 0.20) / 0.25
            nr = int(32 + u * 48)    # → 80
            ng = int(0 + u * 32)     # → 32
            nb = int(80 + u * 64)    # → 144
        elif t < 0.70:
            u = (t - 0.45) / 0.25
            nr = int(80 + u * 80)    # → 160
            ng = int(32 + u * 80)    # → 112
            nb = int(144 + u * 80)   # → 224
        else:
            u = (t - 0.70) / 0.30
            nr = int(160 + u * 64)   # → 224
            ng = int(112 + u * 80)   # → 192
            nb = int(224 + u * 16)   # → 240
            # 高光偏淡紫，勿漂成大主教粉白
            ng = min(ng, int(nr * 0.90))
        if not (metallic or warm_accent):
            ng = min(ng, int(nr * 0.70) + 12)
            nb = max(nb, int(nr * 1.05))
        out[i * 4 : i * 4 + 4] = bytes(
            (min(255, nr), min(255, max(0, ng)), min(255, max(0, nb)), a)
        )
    return bytes(out)


def build_one(src_stem: str, out_stem: str, gender: str) -> list[Path]:
    src_dir = GRFF_BODY / gender
    src_spr = src_dir / f"{src_stem}.spr"
    src_act = src_dir / f"{src_stem}.act"
    if not src_spr.is_file() or not src_act.is_file():
        raise FileNotFoundError(f"missing AB body: {src_spr} / {src_act}")

    written: list[Path] = []
    dst_dir = FREERO / "data" / "sprite" / HUMAN / BODY / gender
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst_spr = dst_dir / f"{out_stem}.spr"
    dst_act = dst_dir / f"{out_stem}.act"
    frames, pal = read_spr(src_spr)
    write_spr(dst_spr, frames, voodoo_recolor_palette(pal))
    shutil.copy2(src_act, dst_act)
    written.extend([dst_spr, dst_act])
    print("wrote", dst_spr.name, dst_spr.stat().st_size, "bytes")
    return written


def copy_view_imf() -> list[Path]:
    """官方 soul_ascetic／riding .imf → data/imf（缺檔 changebase 會崩潰）。"""
    written: list[Path] = []
    names = [
        f"soul_ascetic_{MALE}.imf",
        f"soul_ascetic_{FEMALE}.imf",
        f"soul_ascetic_riding_{MALE}.imf",
        f"soul_ascetic_riding_{FEMALE}.imf",
    ]
    for folder in ("imf", "IMF"):
        src_dir = GRFF_ROOT / folder
        if not src_dir.is_dir():
            src_dir = GRFF_ROOT / "imf"
        for name in names:
            src = src_dir / name
            if not src.is_file():
                src = GRFF_ROOT / "imf" / name
            if not src.is_file():
                raise FileNotFoundError(f"missing IMF: {name}")
            dst = FREERO / "data" / folder / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            written.append(dst)
            print("wrote imf", dst.as_posix(), dst.stat().st_size)
    return written


def restore_official_cardinal() -> list[Path]:
    """還原官方 cardinal 皮（不再當巫毒槽，避免日後開四轉撞車）。"""
    written: list[Path] = []
    for gender, stem in ((MALE, f"cardinal_{MALE}"), (FEMALE, f"cardinal_{FEMALE}")):
        src_dir = GRFF_BODY / gender
        dst_dir = FREERO / "data" / "sprite" / HUMAN / BODY / gender
        for ext in (".spr", ".act"):
            src = src_dir / f"{stem}{ext}"
            if not src.is_file():
                print("WARN missing official cardinal", src)
                continue
            dst = dst_dir / f"{stem}{ext}"
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            written.append(dst)
            print("restored cardinal", dst.name, dst.stat().st_size)
    for folder in ("imf", "IMF"):
        for name in (
            f"cardinal_{MALE}.imf",
            f"cardinal_{FEMALE}.imf",
            f"cardinal_riding_{MALE}.imf",
            f"cardinal_riding_{FEMALE}.imf",
        ):
            src = GRFF_ROOT / folder / name
            if not src.is_file():
                src = GRFF_ROOT / "imf" / name
            if not src.is_file():
                continue
            dst = FREERO / "data" / folder / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            written.append(dst)
    return written


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if not GRFF_BODY.is_dir():
        print("ERR: GRFF body missing", file=sys.stderr)
        return 1
    files = []
    files += build_one(AB_M, OUT_M, MALE)
    files += build_one(AB_F, OUT_F, FEMALE)
    files += copy_view_imf()
    files += restore_official_cardinal()
    print(
        "OK",
        len(files),
        "files; base=ArchBishop view=JOB_SOUL_ASCETIC stem=soul_ascetic; cardinal restored",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
