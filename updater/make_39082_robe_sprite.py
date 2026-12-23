# -*- coding: utf-8 -*-
"""
為 39082 第一公會(服飾) 製作專用 robe 精靈並註冊 View 305。

流程：
1. 以 c_fh_lostwing 為模板複製 act（男女多職業）
2. 用自訂翅膀圖產出同幀數 .spr
3. 由現有 SpriteRobe*.lub 反解出完整表，追加 ROBE_C_First_Guild_Glory=305
4. 寫入自由仙境 / D:\\rogrf / patch，並更新 item_db View
"""
from __future__ import annotations

import re
import shutil
import struct
from datetime import datetime
from pathlib import Path

from PIL import Image

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
DI_ROGRF = Path(r"D:\rogrf\data\luafiles514\lua files\datainfo")
SPRITE_ROGRF = Path(r"D:\rogrf\data\sprite") / "·Îºê"
FREERO = Path(r"C:\Users\adi\Desktop\自由仙境")
PATCH = Path(r"C:\xampp\htdocs\patch")

ASSET_BACK = Path(
    r"C:\Users\adi\.cursor\projects\c-Users-adi-Desktop-Pandas-1-2-4\assets\first_guild_wing_back.png"
)
ASSET_FRONT = Path(
    r"C:\Users\adi\.cursor\projects\c-Users-adi-Desktop-Pandas-1-2-4\assets\first_guild_wing_front.png"
)
ASSET_SIDE = Path(
    r"C:\Users\adi\.cursor\projects\c-Users-adi-Desktop-Pandas-1-2-4\assets\first_guild_wing_side.png"
)

TEMPLATE_DIR = SPRITE_ROGRF / "c_fh_lostwing"
TEMPLATE_SPR = TEMPLATE_DIR / "c_fh_lostwing.spr"

ROBE_FOLDER = "C_First_Guild_Glory"
ROBE_ENUM = "ROBE_C_First_Guild_Glory"
ROBE_VIEW = 305
ITEM_ID = 39082

MAGENTA = (255, 0, 255, 255)


def extract_lua51_strings(data: bytes) -> list[str]:
    out: list[str] = []
    i = 0
    n = len(data)
    while i < n - 6:
        if data[i] == 4:
            ln = struct.unpack_from("<I", data, i + 1)[0]
            end = i + 5 + ln
            if 2 <= ln <= 121 and end <= n and data[end - 1] == 0:
                out.append(data[i + 5 : end - 1].decode("latin-1"))
                i = end
                continue
        i += 1
    return out


def extract_robe_ids(path: Path) -> dict[str, int]:
    bc = path.read_bytes()
    enums: list[str] = []
    seen: set[str] = set()
    for m in re.finditer(rb"ROBE_[A-Za-z0-9_]+", bc):
        s = m.group().decode("ascii")
        if s.startswith("ROBE_IDs"):
            continue
        if s not in seen:
            seen.add(s)
            enums.append(s)
    pairs: dict[str, int] = {}
    for e in enums:
        needle = e.encode("ascii") + b"\x00"
        start = 0
        while True:
            p = bc.find(needle, start)
            if p < 0:
                break
            after = p + len(needle)
            for skip in range(0, 24):
                if after + skip + 8 > len(bc):
                    break
                val = struct.unpack_from("<d", bc, after + skip)[0]
                if val == int(val) and 1 <= val <= 600:
                    pairs[e] = int(val)
                    break
            if e in pairs:
                break
            start = p + 1
    return pairs


def extract_robe_names(path: Path) -> dict[str, str]:
    strings = extract_lua51_strings(path.read_bytes())
    skip = {
        "SPRITE_ROBE_IDs",
        "RobeNameTable",
        "RobeNameTable_Eng",
        "RobeTopLayer",
        "ReqRobSprName",
        "ReqRobSprName_V2",
        "IsTopLayer",
    }
    # first-wins：韓文 RobeNameTable（客戶端實際路徑）
    pairs: dict[str, str] = {}
    for a, b in zip(strings, strings[1:]):
        if a.startswith("ROBE_") and not b.startswith("ROBE_") and b not in skip:
            if a not in pairs:
                pairs[a] = b
    return pairs


def extract_top_layer(path: Path) -> list[str]:
    strings = extract_lua51_strings(path.read_bytes())
    if "RobeTopLayer" not in strings:
        return []
    i = strings.index("RobeTopLayer")
    out: list[str] = []
    for s in strings[i + 1 :]:
        if not s.startswith("ROBE_"):
            break
        out.append(s)
    return out


def read_spr_frames(path: Path) -> list[tuple[int, int, bytes]]:
    data = path.read_bytes()
    assert data[:2] == b"SP"
    ver = struct.unpack_from("<H", data, 2)[0]
    npal, nrgba = struct.unpack_from("<HH", data, 4)
    assert ver == 0x201 and nrgba == 0
    off = 8
    frames: list[tuple[int, int, bytes]] = []
    for _ in range(npal):
        w, h, esz = struct.unpack_from("<HHH", data, off)
        off += 6
        frames.append((w, h, data[off : off + esz]))
        off += esz
    return frames


def load_rgba_key(path: Path) -> Image.Image:
    im = Image.open(path).convert("RGBA")
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 16 or (r > 240 and g < 30 and b > 240):
                px[x, y] = (0, 0, 0, 0)
    return im


def fit_into(src: Image.Image, tw: int, th: int) -> Image.Image:
    """縮放並置中貼到 tw×th，透明底。"""
    # trim alpha bbox
    bbox = src.getbbox()
    if bbox:
        src = src.crop(bbox)
    sw, sh = src.size
    scale = min(tw / max(sw, 1), th / max(sh, 1))
    nw = max(1, int(sw * scale))
    nh = max(1, int(sh * scale))
    resized = src.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    canvas.paste(resized, ((tw - nw) // 2, (th - nh) // 2), resized)
    return canvas


def quantize_frames(images: list[Image.Image]) -> tuple[list[bytes], bytes]:
    """共用 palette（index0=透明），回傳 raw index 圖（未 RLE）與 1024 palette。"""
    # 收集不透明像素
    colors: dict[tuple[int, int, int], int] = {}
    for im in images:
        for r, g, b, a in im.getdata():
            if a < 16:
                continue
            key = (r, g, b)
            colors[key] = colors.get(key, 0) + 1
    # 取最多 255 色
    top = sorted(colors.items(), key=lambda x: -x[1])[:255]
    palette_rgb = [(0, 0, 0)] + [c for c, _ in top]
    while len(palette_rgb) < 256:
        palette_rgb.append((0, 0, 0))
    index_of = {rgb: i for i, rgb in enumerate(palette_rgb) if i > 0}

    # 簡易最近色
    def nearest(r: int, g: int, b: int) -> int:
        if (r, g, b) in index_of:
            return index_of[(r, g, b)]
        best_i, best_d = 1, 1 << 30
        for i in range(1, 256):
            pr, pg, pb = palette_rgb[i]
            d = (pr - r) ** 2 + (pg - g) ** 2 + (pb - b) ** 2
            if d < best_d:
                best_d, best_i = d, i
                if d == 0:
                    break
        return best_i

    raws: list[bytes] = []
    for im in images:
        w, h = im.size
        out = bytearray(w * h)
        px = im.load()
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                out[y * w + x] = 0 if a < 16 else nearest(r, g, b)
        raws.append(bytes(out))

    pal = bytearray()
    for r, g, b in palette_rgb:
        pal += bytes((r, g, b, 0))
    return raws, bytes(pal)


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


def write_spr(path: Path, sizes: list[tuple[int, int]], raws: list[bytes], palette: bytes) -> None:
    assert len(sizes) == len(raws)
    buf = bytearray()
    buf += b"SP"
    buf += struct.pack("<H", 0x201)
    buf += struct.pack("<HH", len(raws), 0)
    for (w, h), raw in zip(sizes, raws):
        enc = rle_index0(raw)
        buf += struct.pack("<HHH", w, h, len(enc))
        buf += enc
    buf += palette
    path.write_bytes(buf)


def build_custom_spr(dst: Path) -> None:
    tmpl = read_spr_frames(TEMPLATE_SPR)
    back = load_rgba_key(ASSET_BACK)
    front = load_rgba_key(ASSET_FRONT)
    side = load_rgba_key(ASSET_SIDE)
    side_l = side.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    # 依 lostwing 幀用途粗分：0/4 偏背、2 側窄、其餘混合
    sources = [
        back,  # 0
        back,  # 1
        side,  # 2 narrow side
        back,  # 3
        front,  # 4
        side_l,  # 5
        back,  # 6
        side,  # 7
        front,  # 8
    ]
    images = [fit_into(sources[i], tmpl[i][0], tmpl[i][1]) for i in range(len(tmpl))]
    raws, pal = quantize_frames(images)
    sizes = [(w, h) for w, h, _ in tmpl]
    write_spr(dst, sizes, raws, pal)


def write_robe_id_lub(path: Path, ids: dict[str, int]) -> None:
    lines = [
        "-- Auto-generated SpriteRobeId (plaintext) for custom robes",
        "SPRITE_ROBE_IDs = {",
    ]
    for name, vid in sorted(ids.items(), key=lambda x: x[1]):
        lines.append(f"\t{name} = {vid},")
    # strip trailing comma on last — Lua OK with trailing comma
    lines.append("}")
    lines.append("")
    path.write_bytes("\n".join(lines).encode("latin-1"))


def write_robe_name_lub(
    path: Path, ids: dict[str, int], names: dict[str, str], top: list[str]
) -> None:
    lines = [
        "-- Auto-generated SpriteRobeName (plaintext) for custom robes",
        "RobeNameTable = {",
    ]
    for name, _vid in sorted(ids.items(), key=lambda x: x[1]):
        folder = names.get(name, name.replace("ROBE_", "", 1))
        # escape backslash/quotes in latin-1 path
        folder_esc = folder.replace("\\", "\\\\").replace('"', '\\"')
        lines.append(f'\t[SPRITE_ROBE_IDs.{name}] = "{folder_esc}",')
    lines.append("}")
    lines.append("")
    lines.append("RobeNameTable_Eng = RobeNameTable")
    lines.append("")
    lines.append("RobeTopLayer = {")
    for e in top:
        if e in ids:
            lines.append(f"\tSPRITE_ROBE_IDs.{e},")
    lines.append("}")
    lines.append("")
    lines.append(
        """ReqRobSprName = function(index)
	if RobeNameTable[index] == nil then
		return \"\"
	else
		return RobeNameTable[index]
	end
end

ReqRobSprName_V2 = function(index, in_bResEnglishName)
	if in_bResEnglishName == true then
		if RobeNameTable_Eng[index] == nil then
			return \"\"
		else
			return RobeNameTable_Eng[index]
		end
	end
	return ReqRobSprName(index)
end

IsTopLayer = function(RobeID)
	for i, v in ipairs(RobeTopLayer) do
		if v == RobeID then
			return true
		end
	end
	return false
end
"""
    )
    path.write_bytes("\n".join(lines).encode("latin-1"))


def deploy_lub(ids: dict[str, int], names: dict[str, str], top: list[str]) -> None:
    targets = [
        DI_ROGRF,
        FREERO / "data" / "luafiles514" / "lua files" / "datainfo",
        PATCH / "data" / "luafiles514" / "lua files" / "datainfo",
    ]
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    for di in targets:
        di.mkdir(parents=True, exist_ok=True)
        for base in ("spriterobeid.lub", "SpriteRobeId.lub"):
            p = di / base
            # On Windows case-insensitive — write once per unique path
        # backup existing
        for base in ("spriterobeid.lub", "spriterobename.lub"):
            p = di / base
            if p.exists() and not (di / f"{base}.bak_39082_{ts}").exists():
                # only backup real file once
                try:
                    shutil.copy2(p, di / f"{base}.bak_39082_{ts}")
                except Exception:
                    pass
        write_robe_id_lub(di / "spriterobeid.lub", ids)
        write_robe_name_lub(di / "spriterobename.lub", ids, names, top)
        # also write CapCase aliases if separate (noop on Win)
        try:
            write_robe_id_lub(di / "SpriteRobeId.lub", ids)
            write_robe_name_lub(di / "SpriteRobeName.lub", ids, names, top)
        except Exception:
            pass


def deploy_sprites(spr_bytes: bytes) -> None:
    targets = [
        SPRITE_ROGRF / ROBE_FOLDER,
        FREERO / "data" / "sprite" / "·Îºê" / ROBE_FOLDER,
        PATCH / "data" / "sprite" / "·Îºê" / ROBE_FOLDER,
    ]
    gender_dirs = [x for x in TEMPLATE_DIR.iterdir() if x.is_dir()]
    for dst_root in targets:
        if dst_root.exists():
            shutil.rmtree(dst_root)
        dst_root.mkdir(parents=True, exist_ok=True)
        (dst_root / f"{ROBE_FOLDER}.spr").write_bytes(spr_bytes)
        (dst_root / f"{ROBE_FOLDER}_doram.spr").write_bytes(spr_bytes)
        for g in gender_dirs:
            gdst = dst_root / g.name
            gdst.mkdir(parents=True, exist_ok=True)
            for act in g.glob("*.act"):
                shutil.copy2(act, gdst / act.name)
                # 客戶端會找 職業_남.spr，不能只有根目錄 spr
                (gdst / (act.stem + ".spr")).write_bytes(spr_bytes)

    # 台版 ACP(CP950) 磁碟路徑鏡像（錯誤視窗裡的 煎粽\罹\…）
    try:
        from mirror_robe_acp import mirror_one

        for sprite_root in (
            FREERO / "data" / "sprite",
            Path(r"D:\rogrf\data\sprite"),
            PATCH / "data" / "sprite",
        ):
            mirror_one(sprite_root)
    except Exception as e:
        print("WARN ACP mirror:", e)


def patch_item_db() -> None:
    for rel in ("db/import/item_db.yml", "db/import-tmpl/item_db.yml"):
        path = ROOT / rel
        text = path.read_text(encoding="utf-8")
        # only 39082 block View
        pat = re.compile(
            r"(Id: 39082\n(?:.*\n)*?    View: )\d+",
            re.MULTILINE,
        )
        new, n = pat.subn(rf"\g<1>{ROBE_VIEW}", text, count=1)
        if n != 1:
            raise SystemExit(f"failed to patch View in {rel}")
        path.write_text(new, encoding="utf-8")


def main() -> None:
    if not TEMPLATE_SPR.exists():
        raise SystemExit(f"missing template {TEMPLATE_SPR}")
    for p in (ASSET_BACK, ASSET_FRONT, ASSET_SIDE):
        if not p.exists():
            raise SystemExit(f"missing asset {p}")

    ids = extract_robe_ids(DI_ROGRF / "SpriteRobeId.lub")
    # if already plaintext from prior run, parse text
    if not ids:
        raw = (DI_ROGRF / "spriterobeid.lub").read_bytes().decode("latin-1")
        ids = {k: int(v) for k, v in re.findall(r"(ROBE_[A-Za-z0-9_]+)\s*=\s*(\d+)", raw)}
    names = extract_robe_names(DI_ROGRF / "SpriteRobeName.lub")
    if not names:
        raw = (DI_ROGRF / "spriterobename.lub").read_bytes().decode("latin-1")
        names = {
            m.group(1): m.group(2)
            for m in re.finditer(
                r"\[SPRITE_ROBE_IDs\.(ROBE_[A-Za-z0-9_]+)\]\s*=\s*\"([^\"]*)\"", raw
            )
        }
    top = extract_top_layer(DI_ROGRF / "SpriteRobeName.lub")
    if not top:
        bak = (
            DI_ROGRF / "spriterobename.lub.bak_grff_20260822_222020"
        ).read_bytes().decode("latin-1")
        m = re.search(r"RobeTopLayer\s*=\s*\{([^}]*)\}", bak, re.S)
        if m:
            top = re.findall(r"SPRITE_ROBE_IDs\.(ROBE_[A-Za-z0-9_]+)", m.group(1))

    if ROBE_ENUM in ids and ids[ROBE_ENUM] != ROBE_VIEW:
        raise SystemExit(f"{ROBE_ENUM} already={ids[ROBE_ENUM]}")
    ids[ROBE_ENUM] = ROBE_VIEW
    names[ROBE_ENUM] = ROBE_FOLDER

    # build spr to temp then deploy
    tmp_spr = ROOT / "updater" / "_tmp_39082_robe.spr"
    build_custom_spr(tmp_spr)
    spr_bytes = tmp_spr.read_bytes()
    print("spr size", len(spr_bytes), "frames", len(read_spr_frames(tmp_spr)))

    deploy_sprites(spr_bytes)
    deploy_lub(ids, names, top)
    patch_item_db()
    tmp_spr.unlink(missing_ok=True)
    print("OK View", ROBE_VIEW, "folder", ROBE_FOLDER)


if __name__ == "__main__":
    main()
