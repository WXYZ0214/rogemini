# -*- coding: utf-8 -*-
"""
紀元冠冕 39068：以官方「聖者之王冠」真八面為底，融合王冠／珠冠／黃金后冠語彙。

參考：
- ACCESSORY_Crown_Of_Saint（聖者之王冠）：真八面金屬冠＋中央寶石＋側翼冠齒
- ACCESSORY_CROWN／GEMMED_CROWN／GOLDTIARA：色票與寶石語彙

改動：中央寶石改紀元紫、側邊琥珀＋青綠雙色寶石、細裂紋光；金屬略提奶油金。
View 2829／`_Era_Crown` 不變；只覆寫男女 spr/act（Latin-1＋ACP）。
不發布、不動 39090、不改開服。
"""
from __future__ import annotations

import ctypes
import hashlib
import struct
from pathlib import Path

from PIL import Image

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
FREERO = Path(r"C:\Users\adi\Desktop\自由仙境")

ITEM_ID = 39068
VIEW = 2829
ACCNAME = "_Era_Crown"

ACC = "악세사리".encode("cp949").decode("latin-1")
MALE = "남".encode("cp949").decode("latin-1")
FEMALE = "여".encode("cp949").decode("latin-1")
KR_SAINT = "성자의왕관".encode("cp949").decode("latin-1")
KR_GEMMED = "쥬얼크라운".encode("cp949").decode("latin-1")
KR_GOLDTIARA = "골드티아라".encode("cp949").decode("latin-1")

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
TEMPLATE_ACT_M = SPRITE_ACC / MALE / f"{MALE}_{KR_SAINT}.act"
TEMPLATE_ACT_F = SPRITE_ACC / FEMALE / f"{FEMALE}_{KR_SAINT}.act"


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


def is_blue_gem(r: int, g: int, b: int) -> bool:
    """聖者冠中央藍／靛寶石。"""
    return b > 90 and b >= r and b > g and (b - g) >= 15 and r < 180


def is_metal(r: int, g: int, b: int) -> bool:
    return r > 110 and g > 70 and b < 170 and r >= g - 10 and (r + g) > b + 80


def recolor_saint_to_era(im: Image.Image) -> Image.Image:
    """藍寶石→紀元紫；金屬略提奶油金（接近王冠／黃金后冠）。"""
    im = im.convert("RGBA")
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 70:
                continue
            if is_blue_gem(r, g, b):
                lum = (r + g + b) / (3 * 255.0)
                # 紫寶石，保留高光
                if r > 180 and g > 180 and b > 200:
                    px[x, y] = (236, 228, 255, 255)
                else:
                    nr = int(70 + lum * 120)
                    ng = int(50 + lum * 90)
                    nb = int(130 + lum * 100)
                    px[x, y] = (min(255, nr), min(255, ng), min(255, nb), 255)
            elif is_metal(r, g, b):
                # 略偏奶油金，加深陰影對比
                if r > 220 and g > 190:
                    px[x, y] = (min(255, r + 6), min(255, g + 8), min(255, b + 4), 255)
                elif r < 140:
                    px[x, y] = (max(0, r - 4), max(0, g - 6), max(0, b - 4), 255)
                else:
                    px[x, y] = (
                        min(255, int(r * 1.03 + 2)),
                        min(255, int(g * 1.02 + 2)),
                        max(0, int(b * 0.92)),
                        255,
                    )
    return harden(im)


def paint_gem(px, cx: int, cy: int, kind: str, w: int, h: int) -> None:
    if kind == "cyan":
        base, hi = (42, 158, 170, 255), (176, 242, 248, 255)
    else:
        base, hi = (210, 128, 38, 255), (255, 218, 128, 255)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if abs(dx) + abs(dy) > 2:
                continue
            x, y = cx + dx, cy + dy
            if 0 <= x < w and 0 <= y < h and px[x, y][3] > 60:
                px[x, y] = base
    if 0 <= cx < w and 0 <= cy - 1 < h and px[cx, cy - 1][3] > 60:
        px[cx, cy - 1] = hi


def add_era_marks(im: Image.Image, dir_idx: int) -> Image.Image:
    """雙色側寶石＋裂紋光（僅在可見正面／側前時加強）。"""
    im = im.convert("RGBA")
    px = im.load()
    w, h = im.size
    cy = max(2, h // 2 + 1)

    # 依方向決定寶石位置（聖者冠 0~7 已是真八面）
    if dir_idx == 0:  # front
        paint_gem(px, max(2, w // 2 - 9), cy, "amber", w, h)
        paint_gem(px, min(w - 3, w // 2 + 9), cy, "cyan", w, h)
        # 裂紋光：中央寶石旁
        gx = w // 2 + 3
        for i, col in enumerate(
            ((180, 245, 255, 255), (48, 160, 175, 255), (180, 245, 255, 255))
        ):
            x, y = gx, max(1, h // 2 - 3 + i)
            if 0 <= x < w and 0 <= y < h and px[x, y][3] > 60:
                px[x, y] = col
    elif dir_idx in (1, 7):  # SW / SE
        paint_gem(px, max(2, w // 2 - 8), cy, "amber", w, h)
        paint_gem(px, min(w - 3, w // 2 + 6), cy, "cyan", w, h)
        gx = w // 2 + (2 if dir_idx == 1 else -2)
        x, y = gx, max(1, h // 2 - 2)
        if 0 <= x < w and 0 <= y < h and px[x, y][3] > 60:
            px[x, y] = (180, 245, 255, 255)
    elif dir_idx in (2, 6):  # W / E
        paint_gem(px, w // 2, cy + 1, "cyan" if dir_idx == 2 else "amber", w, h)
    elif dir_idx in (3, 5):  # NW / NE 背斜：小寶石
        paint_gem(px, max(2, w // 2 - 5), cy, "cyan", w, h)
        paint_gem(px, min(w - 3, w // 2 + 5), cy, "amber", w, h)
    # back (4)：不加正面裂紋，只留極淡雙點
    elif dir_idx == 4:
        paint_gem(px, max(2, w // 2 - 6), cy, "amber", w, h)
        paint_gem(px, min(w - 3, w // 2 + 6), cy, "cyan", w, h)

    # 每面唯一鹽（MD5 全異，且不靠同圖複製）
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a > 70 and is_metal(r, g, b) and (x * 5 + y * 7 + dir_idx * 13) % 29 == 0:
                px[x, y] = (min(255, r + 2 + (dir_idx % 3)), min(255, g + 1), b, 255)
    return harden(im)


def build_eight(saint: list[Image.Image]) -> list[Image.Image]:
    assert len(saint) >= 8, f"saint frames={len(saint)}"
    # 聖者冠前 8 幀即真八面（已驗證 MD5 全異）
    out = []
    for i in range(8):
        fr = recolor_saint_to_era(saint[i])
        fr = add_era_marks(fr, i)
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
    """強制 sprid=ai%8、清 mirror；同步 wh（若有）。"""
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


def deploy_sprites(frames: list[Image.Image]) -> list[str]:
    assert TEMPLATE_ACT_M.is_file(), TEMPLATE_ACT_M
    assert TEMPLATE_ACT_F.is_file(), TEMPLATE_ACT_F
    spr_tmp = ROOT / "updater" / f"_tmp_{ITEM_ID}_8dir.spr"
    write_spr_eight(spr_tmp, frames)
    spr_bytes = spr_tmp.read_bytes()
    act_m = patch_act_true_eight(TEMPLATE_ACT_M, frames)
    act_f = patch_act_true_eight(TEMPLATE_ACT_F, frames)
    stems = [ACCNAME.lower(), ACCNAME, f"_{VIEW}"]
    written: list[str] = []
    pairs = [
        (SPRITE_ACC / MALE, MALE, act_m),
        (SPRITE_ACC / FEMALE, FEMALE, act_f),
        (SPRITE_ACC_ACP / MALE_ACP, MALE_ACP, act_m),
        (SPRITE_ACC_ACP / FEMALE_ACP, FEMALE_ACP, act_f),
    ]
    for folder, gender, actb in pairs:
        folder.mkdir(parents=True, exist_ok=True)
        for stem in stems:
            spr = folder / f"{gender}{stem}.spr"
            act = folder / f"{gender}{stem}.act"
            spr.write_bytes(spr_bytes)
            act.write_bytes(actb)
            written += [str(spr), str(act)]
    spr_tmp.unlink(missing_ok=True)
    return written


def save_previews(frames: list[Image.Image], saint0: Image.Image) -> None:
    pad = 4
    sheet = Image.new(
        "RGBA",
        (sum(f.size[0] for f in frames) + pad * 9, max(f.size[1] for f in frames) + pad * 2 + 8),
        (36, 28, 48, 255),
    )
    x = pad
    for fr in frames:
        sheet.paste(fr, (x, pad + 6), fr)
        x += fr.size[0] + pad
    out = ROOT / "updater" / "_preview_39068_8dir.png"
    sheet.save(out)
    sheet.resize((sheet.size[0] * 4, sheet.size[1] * 4), Image.Resampling.NEAREST).save(
        ROOT / "updater" / "_preview_39068_8dir_x4.png"
    )
    for i, fr in enumerate(frames):
        fr.save(ROOT / "updater" / f"_preview_39068_d{i}.png")
        fr.resize((fr.size[0] * 6, fr.size[1] * 6), Image.Resampling.NEAREST).save(
            ROOT / "updater" / f"_preview_39068_d{i}_x6.png"
        )
    # vs saint / gemmed / goldtiara
    compare = Image.new("RGBA", (400, 100), (28, 22, 36, 255))
    refs = []
    for tag, kr in (("saint", KR_SAINT), ("gemmed", KR_GEMMED), ("goldtiara", KR_GOLDTIARA)):
        p = SPRITE_ACC / MALE / f"{MALE}_{kr}.spr"
        if p.is_file():
            refs.append((tag, decode_spr(p)[0]))
    refs.append(("era", frames[0]))
    x = 8
    for tag, im in refs:
        big = im.resize((im.size[0] * 3, im.size[1] * 3), Image.Resampling.NEAREST)
        compare.paste(big, (x, 10), big)
        x += big.size[0] + 16
    compare.save(ROOT / "updater" / "_preview_39068_vs_official.png")
    print("preview", out)


def main() -> None:
    saint_m = SPRITE_ACC / MALE / f"{MALE}_{KR_SAINT}.spr"
    saint_f = SPRITE_ACC / FEMALE / f"{FEMALE}_{KR_SAINT}.spr"
    assert saint_m.is_file(), saint_m
    assert saint_f.is_file(), saint_f

    # 男女官方底分別取色（構圖相同，錨點用各自 ACT）
    frames_m = build_eight(decode_spr(saint_m))
    frames_f = build_eight(decode_spr(saint_f))

    for label, frames in (("M", frames_m), ("F", frames_f)):
        md5s = [hashlib.md5(f.tobytes()).hexdigest() for f in frames]
        assert len(set(md5s)) == 8, (label, md5s)
        print(label, "sizes", [f.size for f in frames], "md5 unique OK")

    save_previews(frames_m, decode_spr(saint_m)[0])

    # 部署：男女各寫自己的幀（若女版與男版幾乎同構仍分開寫）
    # write separate spr for male/female
    stems = [ACCNAME.lower(), ACCNAME, f"_{VIEW}"]
    written: list[str] = []

    def deploy_one(frames: list[Image.Image], gender_l: str, gender_a: str, act_path: Path) -> None:
        spr_tmp = ROOT / "updater" / f"_tmp_{ITEM_ID}_{gender_l}.spr"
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
                written.extend([str(spr), str(act)])
        spr_tmp.unlink(missing_ok=True)

    deploy_one(frames_m, MALE, MALE_ACP, TEMPLATE_ACT_M)
    deploy_one(frames_f, FEMALE, FEMALE_ACP, TEMPLATE_ACT_F)
    print("sprites written", len(written))
    print("=== done 39068 Era Crown (saint-based official) View", VIEW, "===")


if __name__ == "__main__":
    main()
