# -*- coding: utf-8 -*-
"""
金錢的味道套裝全身外觀（changebase／LOOK_BASE）

底模：神工匠（화이트스미스）男女身體 spr／act
輸出：覆蓋本機 data 的 meister_{남|여}（Job_Meister 檢視用）
調色：對齊 rift_39100～04（暗金／黃銅／工業金屬）
不改髮型；不做 Costume_Garment 外套道具。

預設只寫 自由仙境（本機測）；不自動寫 patch／webdata。
"""
from __future__ import annotations

import shutil
import struct
import sys
from pathlib import Path

FREERO = Path(r"C:\Users\adi\Desktop\自由仙境")
GRFF_BODY = (
    Path(r"C:\Users\adi\Desktop\grff\KRODATAGRF\data\sprite")
    / "ÀÎ°£Á·"
    / "¸öÅë"
)

# CP949 latin-1 folder / gender stems
HUMAN = "ÀÎ°£Á·"  # 인간족
BODY = "¸öÅë"  # 몸통
MALE = "³²"  # 남
FEMALE = "¿©"  # 여
WS_M = "È­ÀÌÆ®½º¹Ì½º_³²"  # 화이트스미스_남
WS_F = "È­ÀÌÆ®½º¹Ì½º_¿©"  # 화이트스미스_여
OUT_M = "meister_³²"
OUT_F = "meister_¿©"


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


def golden_taste_recolor_palette(pal: bytes) -> bytes:
    """神工匠原色 → 暗金／黃銅／工業金屬（對齊 rift_39100 金黃取樣）。"""
    out = bytearray(pal)
    for i in range(1, 256):
        r, g, b, a = pal[i * 4 : i * 4 + 4]
        # magenta key
        if r > 245 and g < 20 and b > 245:
            continue
        lum = (r * 299 + g * 587 + b * 114) / 1000.0
        t = max(0.0, min(1.0, lum / 255.0))
        warm = max(0.0, min(1.0, ((r - b) + (g - b) * 0.25) / 80.0))
        # 皮膚略保暖，避免整身銅鏽臉
        skin = r > 140 and g > 90 and b > 70 and abs(r - g) < 55 and r > b
        if skin and t > 0.35:
            nr = int(r * 0.72 + 48)
            ng = int(g * 0.62 + 36)
            nb = int(b * 0.48 + 18)
        elif t < 0.20:
            # 陰影：焦鐵／深銅
            u = t / 0.20
            nr = int(12 + u * 28)
            ng = int(8 + u * 18)
            nb = int(4 + u * 10)
        elif t < 0.42:
            # 暗黃銅
            u = (t - 0.20) / 0.22
            nr = int(40 + u * 55 + warm * 12)
            ng = int(26 + u * 38)
            nb = int(8 + u * 14)
        elif t < 0.68:
            # 主色：黃銅／暗金
            u = (t - 0.42) / 0.26
            nr = int(110 + u * 70 + warm * 10)
            ng = int(78 + u * 55)
            nb = int(18 + u * 22)
        else:
            # 高光：亮金（對齊 rift ~250,222,96）
            u = (t - 0.68) / 0.32
            nr = int(198 + u * 55)
            ng = int(148 + u * 70)
            nb = int(28 + u * 55)
        # 壓藍、略抑綠，維持金感而非黃綠
        nb = min(nb, int(nr * 0.38) + 12)
        ng = min(ng, int(nr * 0.82) + 8)
        ng = max(ng, int(nr * 0.55))
        out[i * 4 : i * 4 + 4] = bytes(
            (min(255, nr), min(255, max(0, ng)), min(255, max(0, nb)), a)
        )
    return bytes(out)


def build_one(src_stem: str, out_stem: str, gender: str) -> list[Path]:
    src_dir = GRFF_BODY / gender
    src_spr = src_dir / f"{src_stem}.spr"
    src_act = src_dir / f"{src_stem}.act"
    if not src_spr.is_file() or not src_act.is_file():
        raise FileNotFoundError(f"missing Whitesmith body: {src_spr} / {src_act}")

    written: list[Path] = []
    dst_dir = FREERO / "data" / "sprite" / HUMAN / BODY / gender
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst_spr = dst_dir / f"{out_stem}.spr"
    dst_act = dst_dir / f"{out_stem}.act"
    frames, pal = read_spr(src_spr)
    write_spr(dst_spr, frames, golden_taste_recolor_palette(pal))
    shutil.copy2(src_act, dst_act)
    written.extend([dst_spr, dst_act])
    print("wrote", dst_spr.name, dst_spr.stat().st_size, "bytes")
    return written


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if not GRFF_BODY.is_dir():
        print("ERR: GRFF body missing", file=sys.stderr)
        return 1
    files = []
    files += build_one(WS_M, OUT_M, MALE)
    files += build_one(WS_F, OUT_F, FEMALE)
    print("OK", len(files), "body files; base=Whitesmith view=meister; freero-only")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
