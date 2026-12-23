# -*- coding: utf-8 -*-
"""
嗜血套裝全身外觀（changebase／LOOK_BASE）

底模：騎士領主（로드나이트）男女身體 spr／act
輸出：覆蓋本機 data 的 dragon_knight_{남|여}（Job_Dragon_Knight 檢視用）
調色：對齊 rift_39105～09（暗黑金屬＋血紅）
不改髮型；不依賴 Costume_Garment／39110／transparentItem。
"""
from __future__ import annotations

import shutil
import struct
import sys
from pathlib import Path

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
FREERO = Path(r"C:\Users\adi\Desktop\自由仙境")
PATCH = Path(r"C:\xampp\htdocs\patch")
WEBDATA = Path(r"C:\xampp\htdocs\webdata")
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
LK_M = "·Îµå³ªÀÌÆ®_³²"  # 로드나이트_남
LK_F = "·Îµå³ªÀÌÆ®_¿©"  # 로드나이트_여
OUT_M = "dragon_knight_³²"
OUT_F = "dragon_knight_¿©"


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


def bloodlust_recolor_palette(pal: bytes) -> bytes:
    """銀／金重鎧 → 暗黑金屬＋血紅（對齊 rift 圖示取樣）。"""
    out = bytearray(pal)
    for i in range(1, 256):
        r, g, b, a = pal[i * 4 : i * 4 + 4]
        if r > 245 and g < 20 and b > 245:
            continue
        lum = (r * 299 + g * 587 + b * 114) / 1000.0
        t = max(0.0, min(1.0, lum / 255.0))
        warm = max(0.0, min(1.0, ((r - b) + (r - g) * 0.35) / 90.0))
        # 皮膚（偏膚色）略保留，避免整身泥巴臉
        skin = r > 140 and g > 90 and b > 70 and abs(r - g) < 55 and r > b
        if skin and t > 0.35:
            nr = int(r * 0.55 + 40)
            ng = int(g * 0.40 + 18)
            nb = int(b * 0.38 + 16)
        elif t < 0.22:
            u = t / 0.22
            nr = int(3 + u * 18)
            ng = int(3 + u * 16)
            nb = int(5 + u * 18)
        elif t < 0.48:
            u = (t - 0.22) / 0.26
            nr = int(18 + u * 28 + warm * 18)
            ng = int(16 + u * 22)
            nb = int(18 + u * 24)
        elif t < 0.72:
            u = (t - 0.48) / 0.24
            nr = int(55 + u * 50 + warm * 22)
            ng = int(12 + u * 18)
            nb = int(14 + u * 18)
        else:
            u = (t - 0.72) / 0.28
            nr = int(110 + u * 45)
            ng = int(28 + u * 22)
            nb = int(30 + u * 20)
        ng = min(ng, int(nr * 0.42) + 8)
        nb = min(nb, int(nr * 0.40) + 10)
        out[i * 4 : i * 4 + 4] = bytes(
            (min(255, nr), min(255, max(0, ng)), min(255, max(0, nb)), a)
        )
    return bytes(out)


def build_one(src_stem: str, out_stem: str, gender: str) -> list[Path]:
    src_dir = GRFF_BODY / gender
    src_spr = src_dir / f"{src_stem}.spr"
    src_act = src_dir / f"{src_stem}.act"
    if not src_spr.is_file() or not src_act.is_file():
        raise FileNotFoundError(f"missing LK body: {src_spr} / {src_act}")

    written: list[Path] = []
    for root in (FREERO / "data" / "sprite", PATCH / "data" / "sprite"):
        dst_dir = root / HUMAN / BODY / gender
        dst_dir.mkdir(parents=True, exist_ok=True)
        dst_spr = dst_dir / f"{out_stem}.spr"
        dst_act = dst_dir / f"{out_stem}.act"
        frames, pal = read_spr(src_spr)
        write_spr(dst_spr, frames, bloodlust_recolor_palette(pal))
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
    files += build_one(LK_M, OUT_M, MALE)
    files += build_one(LK_F, OUT_F, FEMALE)
    # Mirror freero body into webdata for RemoteClient override parity
    for src in files:
        try:
            rel = src.relative_to(FREERO)
        except ValueError:
            continue
        dst = WEBDATA / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        print("webdata", rel.as_posix())
    print("OK", len(files), "body files; base=LordKnight view=dragon_knight")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
