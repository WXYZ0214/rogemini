# -*- coding: utf-8 -*-
"""
嗜血套裝全身外觀（Costume_Garment）

- View 306／Robe C_Bloodlust_Coat
- 底模：官方 c_put_on_coat／480096（開襟羽織；正面本就不蓋身）
- transparentItem：只讓 robe 可見，不會藏職業衣
- 正面蓋身：必須進 RobeTopLayer（另可補實開襟暗縫）
- 調色：對齊 rift_39105～09 背包圖＋_Bloodlust_Hat 精靈（暗黑＋血紅槍騎士）
- 觸發：39110 外套；五件齊自動 getitem＋equip，脫一件自動 unequip
只寫本機自由仙境；yml／npc／發布另由主流程處理。
"""
from __future__ import annotations

import ctypes
import re
import shutil
import struct
import sys
from datetime import datetime
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_custom_item_icons import ITEM, UI  # noqa: E402
import make_39082_robe_sprite as robe82  # noqa: E402

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
FREERO = Path(r"C:\Users\adi\Desktop\自由仙境")
PATCH = Path(r"C:\xampp\htdocs\patch")
WEBDATA = Path(r"C:\xampp\htdocs\webdata")
ROGRF = Path(r"D:\rogrf")

ROBE_VIEW = 306
ROBE_ENUM = "ROBE_C_Bloodlust_Coat"
ROBE_FOLDER = "C_Bloodlust_Coat"
ITEM_ID = 39110
TEMPLATE_FOLDER = "c_put_on_coat"

ROBE_LATIN = "로브".encode("cp949").decode("latin-1")  # ·Îºê
MALE = "남".encode("cp949").decode("latin-1")
FEMALE = "여".encode("cp949").decode("latin-1")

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


def read_spr(path: Path) -> tuple[list[tuple[int, int, bytes]], bytes]:
    data = path.read_bytes()
    assert data[:2] == b"SP"
    ver = struct.unpack_from("<H", data, 2)[0]
    npal, nrgba = struct.unpack_from("<HH", data, 4)
    assert ver == 0x201
    off = 8
    frames: list[tuple[int, int, bytes]] = []
    for _ in range(npal):
        w, h, esz = struct.unpack_from("<HHH", data, off)
        off += 6
        frames.append((w, h, data[off : off + esz]))
        off += esz
    # skip rgba frames if any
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
    """把 put_on_coat 米／褐調映射成暗黑金屬＋血紅（對齊 rift_39105～09 圖示）。

    圖示取樣：金屬均值約 (25,22,22)，血紅均值約 (100~115, 25~45, 25~45)。
    舊版偏粉紅／淡色 haori，改為重鎧／披風感（深炭黑底＋少量血紅邊）。
    """
    out = bytearray(pal)
    for i in range(1, 256):
        r, g, b, a = pal[i * 4 : i * 4 + 4]
        if r > 245 and g < 20 and b > 245:
            continue
        lum = (r * 299 + g * 587 + b * 114) / 1000.0
        t = max(0.0, min(1.0, lum / 255.0))
        # 暖度：原色越偏黃褐 → 越當血紅飾邊；越中性 → 槍金屬
        warm = max(0.0, min(1.0, ((r - b) + (r - g) * 0.35) / 90.0))
        if t < 0.22:
            u = t / 0.22
            # 近黑金屬
            nr = int(3 + u * 18)
            ng = int(3 + u * 16)
            nb = int(5 + u * 18)
        elif t < 0.48:
            u = (t - 0.22) / 0.26
            # 炭灰／槍鐵
            nr = int(18 + u * 28 + warm * 18)   # ~18→46 + blood tint
            ng = int(16 + u * 22)
            nb = int(18 + u * 24)
        elif t < 0.72:
            u = (t - 0.48) / 0.24
            # 暗血紅金屬（主視覺，對齊圖示紅）
            nr = int(55 + u * 50 + warm * 22)   # ~55→127
            ng = int(12 + u * 18)
            nb = int(14 + u * 18)
        else:
            u = (t - 0.72) / 0.28
            # 高光：暗紅鋼，禁止粉白
            nr = int(110 + u * 45)              # ~110→155
            ng = int(28 + u * 22)
            nb = int(30 + u * 20)
        # 壓綠／壓藍，避免粉紫
        ng = min(ng, int(nr * 0.42) + 8)
        nb = min(nb, int(nr * 0.40) + 10)
        out[i * 4 : i * 4 + 4] = bytes(
            (min(255, nr), min(255, max(0, ng)), min(255, max(0, nb)), a)
        )
    return bytes(out)


def recolor_spr_file(src: Path, dst: Path) -> None:
    frames, pal = read_spr(src)
    write_spr(dst, frames, bloodlust_recolor_palette(pal))


def copy_recolored_robe(src_dir: Path, dst_dir: Path) -> int:
    if dst_dir.exists():
        shutil.rmtree(dst_dir)
    n = 0
    for path in src_dir.rglob("*"):
        rel = path.relative_to(src_dir)
        target = dst_dir / rel
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix.lower() == ".spr":
            recolor_spr_file(path, target)
        else:
            shutil.copy2(path, target)
        n += 1
    # root rename spr stems
    for old in list(dst_dir.glob("c_put_on_coat*.spr")):
        new = dst_dir / old.name.replace("c_put_on_coat", "c_bloodlust_coat")
        old.rename(new)
    return n


def mirror_acp(sprite_root: Path, robe_folder: str) -> int:
    src = sprite_root / ROBE_LATIN / robe_folder
    if not src.is_dir():
        raise FileNotFoundError(src)
    robe_acp = to_acp(ROBE_LATIN)
    dst = sprite_root / robe_acp / robe_folder
    if dst.exists():
        shutil.rmtree(dst)
    n = 0
    for path in src.rglob("*"):
        rel = path.relative_to(src)
        parts = [to_acp(p) for p in rel.parts]
        target = dst.joinpath(*parts)
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
            n += 1
    # lowercase alias folder for clients that probe lower
    low = sprite_root / robe_acp / robe_folder.lower()
    if low.resolve() != dst.resolve():
        if low.exists():
            shutil.rmtree(low)
        shutil.copytree(dst, low)
    return n


def load_robe_tables(di: Path) -> tuple[dict[str, int], dict[str, str], list[str]]:
    id_path = di / "spriterobeid.lub"
    name_path = di / "spriterobename.lub"
    raw = id_path.read_bytes().decode("latin-1")
    ids = {k: int(v) for k, v in re.findall(r"(ROBE_[A-Za-z0-9_]+)\s*=\s*(\d+)", raw)}
    if not ids:
        ids = robe82.extract_robe_ids(id_path)
    rawn = name_path.read_bytes().decode("latin-1")
    names = {
        m.group(1): m.group(2)
        for m in re.finditer(
            r"\[SPRITE_ROBE_IDs\.(ROBE_[A-Za-z0-9_]+)\]\s*=\s*\"([^\"]*)\"", rawn
        )
    }
    if not names:
        names = robe82.extract_robe_names(name_path)
    top = robe82.extract_top_layer(name_path)
    if not top:
        m = re.search(r"RobeTopLayer\s*=\s*\{([^}]*)\}", rawn, re.S)
        if m:
            top = re.findall(r"SPRITE_ROBE_IDs\.(ROBE_[A-Za-z0-9_]+)", m.group(1))
    return ids, names, top


def patch_transparent(path: Path) -> None:
    text = path.read_bytes().decode("latin-1")
    if re.search(rf"\{{\s*{ROBE_VIEW}\s*,", text):
        print("transparentItem already has", ROBE_VIEW)
        return
    needle = "{ 0, 0, 0, 0}"
    if needle not in text:
        raise SystemExit(f"no sentinel in {path}")
    text = text.replace(
        needle, f"{{ {ROBE_VIEW}, 255, 255, 25500 }},\n\t{needle}", 1
    )
    path.write_bytes(text.encode("latin-1"))


def deploy_icons() -> None:
    """背包／掉落圖：沿用嗜血衣服圖 rift_39107 風格，另存 rift_39110。"""
    # UI/ITEM trio: unicode(韓文磁碟)／desktop(CP950)／web(Latin-1)
    ui_names = [UI["unicode"], UI["desktop"], UI["web"]]
    item_names = [ITEM["unicode"], ITEM["desktop"], ITEM["web"]]
    src_bmp = None
    for ui_name in ui_names:
        p = FREERO / "data" / "texture" / ui_name / "item" / "rift_39107.bmp"
        if p.exists():
            src_bmp = p
            break
    if src_bmp is None:
        raise SystemExit("missing rift_39107.bmp")
    im = Image.open(src_bmp).convert("RGBA")
    # 微調：略加深紅，與外套一致
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 16 or (r > 240 and g < 30 and b > 240):
                continue
            px[x, y] = (min(255, int(r * 1.05)), max(0, int(g * 0.85)), max(0, int(b * 0.9)), a)

    for ui_name in ui_names:
        for sub in ("item", "collection"):
            d = FREERO / "data" / "texture" / ui_name / sub
            d.mkdir(parents=True, exist_ok=True)
            im.convert("RGB").save(d / "rift_39110.bmp")

    # drop sprite：複製 39107 spr/act 改名
    for item_name in item_names:
        d = FREERO / "data" / "sprite" / item_name
        for ext in (".spr", ".act"):
            src = d / f"rift_39107{ext}"
            dst = d / f"rift_39110{ext}"
            if src.exists():
                shutil.copy2(src, dst)


def export_preview(dst_dir: Path) -> None:
    dst_dir.mkdir(parents=True, exist_ok=True)
    spr = (
        FREERO
        / "data"
        / "sprite"
        / ROBE_LATIN
        / ROBE_FOLDER
        / "c_bloodlust_coat.spr"
    )
    frames, pal = read_spr(spr)
    # decode first frame for preview
    w, h, enc = frames[0]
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
    im = Image.new("RGBA", (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            idx = raw[y * w + x]
            if idx == 0:
                px[x, y] = (255, 0, 255, 255)
            else:
                r, g, b, _ = pal[idx * 4 : idx * 4 + 4]
                px[x, y] = (r, g, b, 255)
    im.save(dst_dir / "bloodlust_coat_f0.png")


def main() -> None:
    src = FREERO / "data" / "sprite" / ROBE_LATIN / TEMPLATE_FOLDER
    if not src.is_dir():
        raise SystemExit(f"missing template {src}")

    dst = FREERO / "data" / "sprite" / ROBE_LATIN / ROBE_FOLDER
    n = copy_recolored_robe(src, dst)
    print("copied/recolored files", n, "folder", ROBE_FOLDER)

    # also lowercase latin folder alias
    low = FREERO / "data" / "sprite" / ROBE_LATIN / ROBE_FOLDER.lower()
    if low.resolve() != dst.resolve():
        if low.exists():
            shutil.rmtree(low)
        shutil.copytree(dst, low)

    # robe tables from freero
    di = FREERO / "data" / "luafiles514" / "lua files" / "datainfo"
    ids, names, top = load_robe_tables(di)
    # conflict check
    for k, v in ids.items():
        if v == ROBE_VIEW and k != ROBE_ENUM:
            raise SystemExit(f"View {ROBE_VIEW} used by {k}")
    ids[ROBE_ENUM] = ROBE_VIEW
    names[ROBE_ENUM] = ROBE_FOLDER
    # 正面要蓋住職業衣：必須進 RobeTopLayer（Put_On_Coat 官方故意不蓋正面開襟）
    if ROBE_ENUM not in top:
        top = list(top) + [ROBE_ENUM]

    for target_di in (
        di,
        PATCH / "data" / "luafiles514" / "lua files" / "datainfo",
        ROGRF / "data" / "luafiles514" / "lua files" / "datainfo",
    ):
        target_di.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        for base in ("spriterobeid.lub", "spriterobename.lub"):
            p = target_di / base
            if p.exists():
                bak = target_di / f"{base}.bak_bl_{ts}"
                if not bak.exists():
                    shutil.copy2(p, bak)
        robe82.write_robe_id_lub(target_di / "spriterobeid.lub", ids)
        robe82.write_robe_name_lub(target_di / "spriterobename.lub", ids, names, top)

    # transparentItem
    for tip in (
        FREERO / "data" / "luafiles514" / "lua files" / "transparentitem" / "transparentitem.lub",
        PATCH / "data" / "luafiles514" / "lua files" / "transparentitem" / "transparentitem.lub",
        WEBDATA / "data" / "luafiles514" / "lua files" / "transparentitem" / "transparentitem.lub",
        ROGRF / "data" / "luafiles514" / "lua files" / "transparentitem" / "transparentitem.lub",
    ):
        if tip.exists() or tip.parent.exists():
            tip.parent.mkdir(parents=True, exist_ok=True)
            if not tip.exists():
                # seed from freero
                shutil.copy2(
                    FREERO
                    / "data"
                    / "luafiles514"
                    / "lua files"
                    / "transparentitem"
                    / "transparentitem.lub",
                    tip,
                )
            patch_transparent(tip)

    # ACP mirror + copy robe tree to patch/rogrf
    for sprite_root in (
        FREERO / "data" / "sprite",
        PATCH / "data" / "sprite",
        ROGRF / "data" / "sprite",
    ):
        # ensure latin robe exists on patch/rogrf
        latin_dst = sprite_root / ROBE_LATIN / ROBE_FOLDER
        if sprite_root != FREERO / "data" / "sprite":
            if latin_dst.exists():
                shutil.rmtree(latin_dst)
            shutil.copytree(dst, latin_dst)
        mirror_acp(sprite_root, ROBE_FOLDER)
        print("ACP mirrored under", sprite_root)

    deploy_icons()
    export_preview(ROOT / "updater" / "build" / "bloodlust_preview")
    print("OK View", ROBE_VIEW, "folder", ROBE_FOLDER, "item", ITEM_ID)


if __name__ == "__main__":
    main()
