# -*- coding: utf-8 -*-
"""
巫毒套裝 39111～39115：頭飾精靈＋圖示三套＋AccName＋iteminfo。

★ 高品質整套重設計請改跑：updater/redesign_voodoo_full_art.py [--publish]
  圖示來源：assets/voodoo_icons_sheet.png（GenerateImage）
  身體／帽／雙端發布皆在該腳本。

本檔保留 AccName／iteminfo／舊幾何圖示後備；正式美術以 redesign 為準。

頭飾：View 2832／AccName _voodoo_hat
  官方「검은마녀의모자」29 幀 RGBA＋原 ACT（勿壓 8 幀）。
圖示：rift_39111～rift_39115（三套資料夾名）
"""
from __future__ import annotations

import ctypes
import hashlib
import shutil
import struct
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_custom_item_icons import ITEM, UI  # noqa: E402
import make_money_taste_set_39100 as mt  # noqa: E402

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
FREERO = Path(r"C:\Users\adi\Desktop\自由仙境")

VIEW = 2832
ACC_ENUM = "ACCESSORY_Voodoo_Hat"
ACCNAME = "_Voodoo_Hat"
BASE_KR = "검은마녀의모자"

ACC = "악세사리".encode("cp949").decode("latin-1")
MALE = "남".encode("cp949").decode("latin-1")
FEMALE = "여".encode("cp949").decode("latin-1")
KR_BASE = BASE_KR.encode("cp949").decode("latin-1")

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

JOB_LINE = "裝備職業：服侍／神官／武僧／大祭司／冠軍。"

ITEMS = [
    {
        "id": 39111,
        "res": "rift_39111",
        "name": "巫毒者聖經",
        "unid": "影子武器",
        "classnum": 0,
        "slot": 0,
        "costume": False,
        "lines": [
            "服侍系套裝「巫毒」專屬影子聖經。",
            "裝備位置：影子武器。",
            "治癒術補血量 +30%。",
            "使用天使之賜福不消耗 SP。",
            "----------------",
            "^0055FF套裝效果：^000000",
            "2 件：MaxHP +10%、MaxSP +10%。",
            "4 件：DEF +6、MDEF +6。",
            "5 件：光耀之堂補血量等同級治癒術；光耀之堂 SP 消耗 ×3。",
            JOB_LINE,
        ],
    },
    {
        "id": 39112,
        "res": "rift_39112",
        "name": "巫毒者帽子",
        "unid": "帽子",
        "classnum": VIEW,
        "slot": 0,
        "costume": True,
        "lines": [
            "服侍系套裝「巫毒」專屬服飾頭飾。",
            "暗紫祭祀風女巫帽。",
            "裝備位置：服飾頭上。",
            "每 12 秒回復 SP +12（無視負重）。",
            "----------------",
            "^0055FF套裝效果：^000000",
            "2 件：MaxHP +10%、MaxSP +10%。",
            "4 件：DEF +6、MDEF +6。",
            "5 件：光耀之堂補血量等同級治癒術；光耀之堂 SP 消耗 ×3。",
            JOB_LINE,
        ],
    },
    {
        "id": 39113,
        "res": "rift_39113",
        "name": "巫毒者衣服",
        "unid": "影子鎧甲",
        "classnum": 0,
        "slot": 0,
        "costume": False,
        "lines": [
            "服侍系套裝「巫毒」專屬影子衣服。",
            "裝備位置：影子鎧甲。",
            "MDEF +6、MaxHP +350。",
            "受到治癒與補血藥水效益 +10%。",
            "----------------",
            "^0055FF套裝效果：^000000",
            "2 件：MaxHP +10%、MaxSP +10%。",
            "4 件：DEF +6、MDEF +6。",
            "5 件：光耀之堂補血量等同級治癒術；光耀之堂 SP 消耗 ×3。",
            JOB_LINE,
        ],
    },
    {
        "id": 39114,
        "res": "rift_39114",
        "name": "巫毒者披肩",
        "unid": "影子盾",
        "classnum": 0,
        "slot": 0,
        "costume": False,
        "lines": [
            "服侍系套裝「巫毒」專屬影子披肩。",
            "裝備位置：影子盾（無影子披風欄）。",
            "DEF +5。",
            "----------------",
            "^0055FF套裝效果：^000000",
            "2 件：MaxHP +10%、MaxSP +10%。",
            "4 件：DEF +6、MDEF +6。",
            "5 件：光耀之堂補血量等同級治癒術；光耀之堂 SP 消耗 ×3。",
            JOB_LINE,
        ],
    },
    {
        "id": 39115,
        "res": "rift_39115",
        "name": "巫毒者鞋子",
        "unid": "影子鞋子",
        "classnum": 0,
        "slot": 0,
        "costume": False,
        "lines": [
            "服侍系套裝「巫毒」專屬影子鞋子。",
            "裝備位置：影子鞋子。",
            "移動速度 +20%。",
            "----------------",
            "^0055FF套裝效果：^000000",
            "2 件：MaxHP +10%、MaxSP +10%。",
            "4 件：DEF +6、MDEF +6。",
            "5 件：光耀之堂補血量等同級治癒術；光耀之堂 SP 消耗 ×3。",
            JOB_LINE,
        ],
    },
]


# 對齊 rift_39111～15：dark(32,0,80) mid(80,32,144) lite(160,112,224) gold(240,208,96)
_VOODOO_ICON_SCALE = 1.0


def _voodoo_icon_from_lum(lum: float, accent_gold: bool = False) -> tuple[int, int, int]:
    """亮度 → 裝備圖紫系；原紅飾 → 金飾。"""
    t = max(0.0, min(1.0, lum / 255.0))
    if accent_gold:
        u = max(0.0, min(1.0, (t - 0.25) / 0.65))
        nr = int(168 + u * 72)
        ng = int(120 + u * 88)
        nb = int(40 + u * 56)
        return (min(255, nr), min(255, max(0, ng)), min(255, max(0, nb)))
    if t < 0.20:
        u = t / 0.20
        nr = int(16 + u * 16)
        ng = int(0)
        nb = int(40 + u * 40)
    elif t < 0.45:
        u = (t - 0.20) / 0.25
        nr = int(32 + u * 48)
        ng = int(0 + u * 32)
        nb = int(80 + u * 64)
    elif t < 0.70:
        u = (t - 0.45) / 0.25
        nr = int(80 + u * 80)
        ng = int(32 + u * 80)
        nb = int(144 + u * 80)
    else:
        u = (t - 0.70) / 0.30
        nr = int(160 + u * 64)
        ng = int(112 + u * 80)
        nb = int(224 + u * 16)
        ng = min(ng, int(nr * 0.90))
    s = _VOODOO_ICON_SCALE
    nr = int(nr * s)
    ng = int(ng * s)
    nb = int(nb * s)
    ng = min(ng, int(nr * 0.70) + 12)
    nb = max(nb, int(nr * 1.05))
    return (min(255, nr), min(255, max(0, ng)), min(255, max(0, nb)))


def recolor_purple(im: Image.Image) -> Image.Image:
    """官方黑女巫帽（青藍本體＋紅飾）→ 對齊 rift 紫／金祭祀風。"""
    im = im.convert("RGBA")
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 70:
                continue
            if r > 245 and g < 20 and b > 245:
                continue
            lum = (r * 299 + g * 587 + b * 114) / 1000.0
            gold = r > g + 40 and r > b
            nr, ng, nb = _voodoo_icon_from_lum(lum, accent_gold=gold)
            px[x, y] = (nr, ng, nb, 255)
    return mt.harden(im)


def add_purple_marks(im: Image.Image, dir_idx: int) -> Image.Image:
    """稀疏金／淡紫高光，對齊裝備圖金飾。"""
    im = im.convert("RGBA")
    canvas = Image.new("RGBA", im.size, (0, 0, 0, 0))
    canvas.paste(im, (0, 0), im)
    px = canvas.load()
    w, h = canvas.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a > 70 and (x * 3 + y * 11 + dir_idx * 17) % 37 == 0:
                # 交錯：金點／淡紫點
                if (x + y + dir_idx) % 2 == 0:
                    px[x, y] = (240, 208, 96, 255)
                else:
                    px[x, y] = (
                        min(255, r + 24),
                        min(255, g + 16),
                        min(255, b + 28),
                        255,
                    )
    return mt.harden(canvas)


def build_all_frames(src: list[Image.Image]) -> list[Image.Image]:
    """官方黑女巫帽為 RGBA 多幀（約 29）；不可只取 8 幀再 patch ACT。"""
    assert len(src) >= 8, f"frames={len(src)}"
    out = []
    for i, fr in enumerate(src):
        fr = recolor_purple(fr)
        fr = add_purple_marks(fr, i % 8)
        out.append(fr)
    return out


def write_spr_rgba(path: Path, frames: list[Image.Image]) -> None:
    """寫 SP 2.1：0 indexed + N RGBA（與官方검은마녀의모자 同結構）。

    官方尾端另有 1024-byte palette stub（index0=BGRA 255,0,0,0）；缺了部分客戶端
    解 RGBA 頭飾會粉紅／螢光錯色，故一併寫入。
    """
    import struct as _struct

    buf = bytearray()
    buf += b"SP"
    buf += _struct.pack("<H", 0x201)
    buf += _struct.pack("<HH", 0, len(frames))
    for im in frames:
        im2 = im.convert("RGBA").transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        px = im2.load()
        w, h = im2.size
        raw = bytearray(w * h * 4)
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a < 70:
                    r, g, b, a = 255, 0, 255, 0
                i = (y * w + x) * 4
                raw[i : i + 4] = bytes((r, g, b, a))
        buf += _struct.pack("<HH", w, h)
        buf += raw
    # trailing palette stub（對齊官方黑女巫帽）
    buf += bytes((255, 0, 0, 0))
    buf += bytes((255, 255, 255, 0))
    buf += bytes(1016)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(buf))


def deploy_hat() -> None:
    src_act_m = SPRITE_ACC / MALE / f"{MALE}_{KR_BASE}.act"
    src_act_f = SPRITE_ACC / FEMALE / f"{FEMALE}_{KR_BASE}.act"
    src_spr_m = SPRITE_ACC / MALE / f"{MALE}_{KR_BASE}.spr"
    src_spr_f = SPRITE_ACC / FEMALE / f"{FEMALE}_{KR_BASE}.spr"
    for p in (src_spr_m, src_spr_f, src_act_m, src_act_f):
        assert p.is_file(), p
    # 根因修復：底模是 n_rgba≈29 + ACT 2.5 引用 0..28。
    # 舊流程 write_spr_eight(8)＋patch_act_true_eight 會讓穿戴崩潰。
    frames_m = build_all_frames(mt.decode_spr(src_spr_m))
    frames_f = build_all_frames(mt.decode_spr(src_spr_f))
    assert len(frames_m) >= 29 and len(frames_f) >= 29, (len(frames_m), len(frames_f))
    for tag, frames in (("m", frames_m), ("f", frames_f)):
        strip = Image.new("RGBA", (frames[0].size[0] * 8, frames[0].size[1]))
        for i in range(8):
            fr = frames[i]
            strip.paste(fr, (i * fr.size[0], 0), fr)
        strip.save(ROOT / "updater" / f"_preview_39112_8dir_{tag}.png")

    stems = [ACCNAME.lower(), ACCNAME, f"_{VIEW}"]
    for frames, gender, gacp, act_path in (
        (frames_m, MALE, MALE_ACP, src_act_m),
        (frames_f, FEMALE, FEMALE_ACP, src_act_f),
    ):
        spr_tmp = ROOT / "updater" / f"_tmp_39112_{gender.encode('latin-1').hex()}.spr"
        write_spr_rgba(spr_tmp, frames)
        spr_bytes = spr_tmp.read_bytes()
        actb = act_path.read_bytes()  # 保留官方 ACT，勿 patch 成 8 幀
        for folder, g in ((SPRITE_ACC / gender, gender), (SPRITE_ACC_ACP / gacp, gacp)):
            folder.mkdir(parents=True, exist_ok=True)
            for stem in stems:
                (folder / f"{g}{stem}.spr").write_bytes(spr_bytes)
                (folder / f"{g}{stem}.act").write_bytes(actb)
        spr_tmp.unlink(missing_ok=True)
        print("hat OK", "male" if gender == MALE else "female", "rgba_frames", len(frames))


def patch_acc_lub() -> None:
    files = [
        (
            FREERO / "data" / "luafiles514" / "lua files" / "datainfo" / "accessoryid.lub",
            "ACCESSORY_Bloodlust_Hat = 2831,",
            f"ACCESSORY_Bloodlust_Hat = 2831,\n\t{ACC_ENUM} = {VIEW},",
        ),
        (
            FREERO / "data" / "luafiles514" / "lua files" / "datainfo" / "accname.lub",
            '[ACCESSORY_IDs.ACCESSORY_Bloodlust_Hat] = "_Bloodlust_Hat",',
            '[ACCESSORY_IDs.ACCESSORY_Bloodlust_Hat] = "_Bloodlust_Hat",\n'
            f'\t[ACCESSORY_IDs.{ACC_ENUM}] = "{ACCNAME}",',
        ),
    ]
    for path, needle, insert in files:
        raw = path.read_bytes()
        text = raw.decode("latin-1")
        if ACC_ENUM in text:
            print("lub already", path.name)
            continue
        if needle not in text:
            raise SystemExit(f"needle missing {path}: {needle!r}")
        bak = path.with_suffix(path.suffix + ".bak_voodoo")
        if not bak.exists():
            bak.write_bytes(raw)
        path.write_bytes(text.replace(needle, insert, 1).encode("latin-1"))
        print("patched", path.name)


def make_icon(kind: str) -> Image.Image:
    """高解析度紫系巫毒圖（透明底）；之後用 mt.to_bmp24 轉 24×24／75×100＋洋紅遮罩。"""
    # 畫在 96×128，方便縮成 75×100 仍有細節
    W, H = 96, 128
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    P = {
        "deep": (45, 15, 80, 255),
        "mid": (90, 40, 145, 255),
        "lite": (170, 120, 230, 255),
        "hi": (230, 200, 255, 255),
        "gold": (255, 210, 110, 255),
        "edge": (25, 8, 45, 255),
    }
    if kind == "bible":
        d.rounded_rectangle((28, 18, 68, 110), radius=4, fill=P["mid"], outline=P["hi"], width=3)
        d.rectangle((32, 24, 64, 104), fill=P["deep"])
        d.line((48, 28, 48, 100), fill=P["hi"], width=3)
        d.rectangle((36, 48, 60, 58), fill=P["gold"])
        d.ellipse((42, 70, 54, 82), outline=P["lite"], width=2)
        d.line((48, 72, 48, 80), fill=P["lite"], width=2)
        d.line((44, 76, 52, 76), fill=P["lite"], width=2)
    elif kind == "hat":
        d.polygon([(48, 12), (82, 58), (14, 58)], fill=P["mid"], outline=P["hi"])
        d.ellipse((18, 52, 78, 88), fill=P["deep"], outline=P["lite"], width=2)
        d.ellipse((40, 28, 56, 44), fill=P["gold"])
        d.polygon([(48, 20), (54, 34), (42, 34)], fill=P["lite"])
    elif kind == "armor":
        d.polygon([(48, 14), (78, 36), (72, 108), (24, 108), (18, 36)], fill=P["mid"], outline=P["hi"])
        d.polygon([(48, 28), (66, 42), (62, 92), (34, 92), (30, 42)], fill=P["deep"])
        d.rectangle((40, 50, 56, 72), fill=P["edge"], outline=P["gold"], width=2)
        d.ellipse((44, 56, 52, 64), fill=P["gold"])
    elif kind == "muffler":
        # 披肩：雙層弧＋垂墜紫穗
        d.ellipse((22, 16, 74, 52), fill=P["mid"], outline=P["hi"], width=2)
        d.arc((12, 36, 84, 110), 200, 340, fill=P["lite"], width=10)
        d.arc((18, 42, 78, 104), 205, 335, fill=P["deep"], width=7)
        for x in (28, 40, 48, 56, 68):
            d.line((x, 70, x, 108), fill=P["gold"], width=2)
            d.ellipse((x - 3, 104, x + 3, 114), fill=P["gold"])
    else:  # boots
        for ox in (-10, 10):
            d.polygon(
                [(40 + ox, 28), (56 + ox, 28), (62 + ox, 92), (34 + ox, 92)],
                fill=P["mid"],
                outline=P["hi"],
            )
            d.rectangle((36 + ox, 86, 60 + ox, 104), fill=P["deep"], outline=P["lite"])
            d.ellipse((42 + ox, 48, 54 + ox, 60), fill=P["gold"])
    return mt.harden(im)


def deploy_icons() -> None:
    """對齊金錢套規格：item 24×24、collection 75×100、洋紅遮罩、三套 UI／掉落。"""
    kinds = ["bible", "hat", "armor", "muffler", "boots"]
    for i, kind in enumerate(kinds):
        icon = make_icon(kind)
        res = f"rift_3911{1 + i}"
        icon.save(ROOT / "updater" / f"_preview_{res}_icon.png")
        bmp24 = mt.to_bmp24(icon, (24, 24))
        bmp75 = mt.to_bmp24(icon, (75, 100))
        for ui in (UI["desktop"], UI["unicode"], UI["web"]):
            mt.write_bmp(FREERO / "data" / "texture" / ui / "item" / f"{res}.bmp", bmp24)
            mt.write_bmp(FREERO / "data" / "texture" / ui / "collection" / f"{res}.bmp", bmp75)
            # 舊版誤寫進 collection_icon 的 24×24：有則覆寫成正確大圖以免殘留
            ci = FREERO / "data" / "texture" / ui / "collection_icon"
            if ci.is_dir() and (ci / f"{res}.bmp").exists():
                mt.write_bmp(ci / f"{res}.bmp", bmp75)
        for folder in (ITEM["desktop"], ITEM["unicode"], ITEM["web"]):
            d = FREERO / "data" / "sprite" / folder
            d.mkdir(parents=True, exist_ok=True)
            mt.write_simple_drop_spr(d / f"{res}.spr", icon)
            donor = None
            for cand in (d / "rift_39105.act", d / "rift_39100.act", d / "rift_39104.act"):
                if cand.is_file():
                    donor = cand
                    break
            if donor:
                shutil.copy2(donor, d / f"{res}.act")
        print("icon", res, "24x24+75x100 magenta OK")


def patch_iteminfo() -> None:
    path = FREERO / "System" / "iteminfo_sak.lub"
    raw = path.read_bytes()
    bak = path.with_suffix(path.suffix + ".backup_voodoo")
    if not bak.exists():
        bak.write_bytes(raw)
    latin1 = raw.decode("latin-1")
    big5 = __import__("codecs").lookup("cp950")

    def T(s: str) -> str:
        return big5.encode(s)[0].decode("latin-1")

    # insert before final closing if needed — after last }
    # find end of table: last "}\n" before EOF or after Bloodlust
    end_marker = "costume = false\n},"
    # Prefer insert after 39109 block if present
    anchor = latin1.rfind("[39109] = {")
    if anchor < 0:
        anchor = latin1.rfind("[39105] = {")
    if anchor < 0:
        raise SystemExit("cannot find insert anchor in iteminfo")
    # find end of that block
    end = latin1.find("\n},", anchor)
    if end < 0:
        raise SystemExit("cannot find block end")
    end = end + 3  # include },

    blocks = []
    for it in ITEMS:
        iid = it["id"]
        if f"[{iid}] = {{" in latin1:
            print("iteminfo already has", iid)
            continue
        desc_lines = ",\n\t\t".join(f'"{T(line)}"' for line in it["lines"])
        costume = "true" if it["costume"] else "false"
        block = (
            f"\n[{iid}] = {{\n"
            f'\tunidentifiedDisplayName = "{T(it["unid"])}",\n'
            f'\tunidentifiedResourceName = "{it["res"]}",\n'
            f"\tunidentifiedDescriptionName = {{\n"
            f'\t\t"{T("可以鑑定獲得詳細資訊。")}"\n'
            f"\t}},\n"
            f'\tidentifiedDisplayName = "{T(it["name"])}",\n'
            f'\tidentifiedResourceName = "{it["res"]}",\n'
            f"\tidentifiedDescriptionName = {{\n"
            f"\t\t{desc_lines}\n"
            f"\t}},\n"
            f"\tslotCount = {it['slot']},\n"
            f"\tClassNum = {it['classnum']},\n"
            f"\tcostume = {costume}\n"
            f"}},"
        )
        blocks.append(block)
    if not blocks:
        print("iteminfo nothing to insert")
        return
    latin1 = latin1[:end] + "".join(blocks) + latin1[end:]
    path.write_bytes(latin1.encode("latin-1"))
    print("iteminfo inserted", [it["id"] for it in ITEMS])


def verify() -> None:
    for gender, gacp in ((MALE, MALE_ACP), (FEMALE, FEMALE_ACP)):
        for base, g in ((SPRITE_ACC, gender), (SPRITE_ACC_ACP, gacp)):
            spr = base / g / f"{g}{ACCNAME.lower()}.spr"
            frames = mt.decode_spr(spr)
            assert len(frames) >= 29, (spr, len(frames))
    for it in ITEMS:
        res = it["res"]
        for ui in (UI["desktop"], UI["unicode"], UI["web"]):
            assert (FREERO / "data" / "texture" / ui / "item" / f"{res}.bmp").is_file()
        for folder in (ITEM["desktop"], ITEM["unicode"], ITEM["web"]):
            assert (FREERO / "data" / "sprite" / folder / f"{res}.spr").is_file()
    print("verify OK")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    deploy_hat()
    patch_acc_lub()
    deploy_icons()
    patch_iteminfo()
    verify()
    print("DONE voodoo client assets (freero only, not published)")


if __name__ == "__main__":
    main()
