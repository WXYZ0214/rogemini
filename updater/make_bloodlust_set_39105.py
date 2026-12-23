# -*- coding: utf-8 -*-
"""
嗜血套裝 39105～39109：頭飾精靈＋圖示三套＋AccName＋iteminfo。

頭飾：View 2831／AccName _Bloodlust_Hat
  以官方「드래군헬름」真八面為底，血紅槍騎士化。
圖示：rift_39105～rift_39109（三套資料夾名）
只寫本機自由仙境；item_db View 已由 yml 寫入。
"""
from __future__ import annotations

import ctypes
import hashlib
import shutil
import struct
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_custom_item_icons import ITEM, UI  # noqa: E402

# Reuse SPR helpers from money taste script
import make_money_taste_set_39100 as mt  # noqa: E402

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
FREERO = Path(r"C:\Users\adi\Desktop\自由仙境")
SHEET = Path(
    r"C:\Users\adi\.cursor\projects\c-Users-adi-Desktop-Pandas-1-2-4"
    r"\assets\bloodlust_icons_sheet.png"
)

VIEW = 2831
ACC_ENUM = "ACCESSORY_Bloodlust_Hat"
ACCNAME = "_Bloodlust_Hat"
BASE_KR = "드래군헬름"

ACC = "악세사리".encode("cp949").decode("latin-1")
MALE = "남".encode("cp949").decode("latin-1")
FEMALE = "여".encode("cp949").decode("latin-1")
KR_BASE = BASE_KR.encode("cp949").decode("latin-1")

MAGENTA = (255, 0, 255)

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

JOB_LINE = "裝備職業：劍士／騎士／十字軍／騎士領主／聖殿十字軍。"

ITEMS = [
    {
        "id": 39105,
        "res": "rift_39105",
        "name": "嗜血者長槍",
        "unid": "影子武器",
        "classnum": 0,
        "slot": 0,
        "costume": False,
        "lines": [
            "劍士系套裝「嗜血」專屬影子長槍。",
            "裝備位置：影子武器。",
            "最終傷害後額外 +120 真實傷害（無視防禦）。",
            "----------------",
            "^0055FF套裝效果：^000000",
            "2 件：MaxHP +20%、MaxSP +12%。",
            "4 件：攻擊造成出血（傷害＝ATK 的 120%，維持 10 秒，每 2 秒跳一次）。",
            "5 件：真實傷害提升至 +320（覆蓋單件長槍 120）。",
            JOB_LINE,
        ],
    },
    {
        "id": 39106,
        "res": "rift_39106",
        "name": "嗜血者帽子",
        "unid": "帽子",
        "classnum": VIEW,
        "slot": 0,
        "costume": True,
        "lines": [
            "劍士系套裝「嗜血」專屬服飾頭飾。",
            "血紅槍騎士風頭盔。",
            "裝備位置：服飾頭上。",
            "每 12 秒回復 SP +8（無視負重）。",
            "----------------",
            "^0055FF套裝效果：^000000",
            "2 件：MaxHP +20%、MaxSP +12%。",
            "4 件：攻擊造成出血（傷害＝ATK 的 120%，維持 10 秒，每 2 秒跳一次）。",
            "5 件：真實傷害提升至 +320。",
            JOB_LINE,
        ],
    },
    {
        "id": 39107,
        "res": "rift_39107",
        "name": "嗜血者衣服",
        "unid": "影子鎧甲",
        "classnum": 0,
        "slot": 0,
        "costume": False,
        "lines": [
            "劍士系套裝「嗜血」專屬影子衣服。",
            "裝備位置：影子鎧甲。",
            "每 12 秒回復 HP +30（無視負重）。",
            "藥水恢復量 +10%。",
            "----------------",
            "^0055FF套裝效果：^000000",
            "2 件：MaxHP +20%、MaxSP +12%。",
            "4 件：攻擊造成出血（傷害＝ATK 的 120%，維持 10 秒，每 2 秒跳一次）。",
            "5 件：真實傷害提升至 +320。",
            JOB_LINE,
        ],
    },
    {
        "id": 39108,
        "res": "rift_39108",
        "name": "嗜血者披肩",
        "unid": "影子盾",
        "classnum": 0,
        "slot": 0,
        "costume": False,
        "lines": [
            "劍士系套裝「嗜血」專屬影子披肩。",
            "裝備位置：影子盾（無影子披風欄）。",
            "受到所有種族傷害 -5%。",
            "----------------",
            "^0055FF套裝效果：^000000",
            "2 件：MaxHP +20%、MaxSP +12%。",
            "4 件：攻擊造成出血（傷害＝ATK 的 120%，維持 10 秒，每 2 秒跳一次）。",
            "5 件：真實傷害提升至 +320。",
            JOB_LINE,
        ],
    },
    {
        "id": 39109,
        "res": "rift_39109",
        "name": "嗜血者鞋子",
        "unid": "影子鞋子",
        "classnum": 0,
        "slot": 0,
        "costume": False,
        "lines": [
            "劍士系套裝「嗜血」專屬影子鞋子。",
            "裝備位置：影子鞋子。",
            "移動速度 +20%。",
            "----------------",
            "^0055FF套裝效果：^000000",
            "2 件：MaxHP +20%、MaxSP +12%。",
            "4 件：攻擊造成出血（傷害＝ATK 的 120%，維持 10 秒，每 2 秒跳一次）。",
            "5 件：真實傷害提升至 +320。",
            JOB_LINE,
        ],
    },
]


def recolor_blood(im: Image.Image) -> Image.Image:
    """鋼鐵偏血紅＋暗影。"""
    im = im.convert("RGBA")
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 70:
                continue
            lum = (r + g + b) / 3.0
            # 金屬／灰 → 血鋼
            if abs(r - g) < 40 and abs(g - b) < 40 and lum > 40:
                if lum > 180:
                    px[x, y] = (min(255, int(r * 0.85 + 40)), max(20, int(g * 0.35)), max(20, int(b * 0.35)), 255)
                elif lum < 90:
                    px[x, y] = (max(30, int(r * 0.7 + 20)), max(10, int(g * 0.25)), max(10, int(b * 0.25)), 255)
                else:
                    px[x, y] = (min(255, int(r * 0.95 + 25)), max(15, int(g * 0.4)), max(15, int(b * 0.4)), 255)
            else:
                # 其他偏紅
                px[x, y] = (
                    min(255, int(r * 1.05 + 10)),
                    max(0, int(g * 0.75)),
                    max(0, int(b * 0.7)),
                    255,
                )
    return mt.harden(im)


def add_blood_marks(im: Image.Image, dir_idx: int) -> Image.Image:
    im = im.convert("RGBA")
    pad = 3
    canvas = Image.new("RGBA", (im.size[0], im.size[1] + pad), (0, 0, 0, 0))
    canvas.paste(im, (0, 0), im)
    px = canvas.load()
    w, h = canvas.size
    # 滴血點依方向
    spots = {
        0: [(w // 2, h // 3), (w // 2 - 5, h - 4), (w // 2 + 5, h - 4)],
        1: [(w // 2 - 3, h // 3), (w // 2 + 2, h - 3)],
        2: [(w // 2, h - 3)],
        3: [(w // 2 - 2, h - 3), (w // 2 + 3, h // 3)],
        4: [(w // 2 - 4, h - 3), (w // 2 + 4, h - 3)],
        5: [(w // 2 + 2, h - 3), (w // 2 - 3, h // 3)],
        6: [(w // 2, h - 3)],
        7: [(w // 2 + 3, h // 3), (w // 2 - 2, h - 3)],
    }.get(dir_idx, [(w // 2, h - 3)])
    for cx, cy in spots:
        for dy in range(-1, 2):
            for dx in range(-1, 2):
                x, y = cx + dx, cy + dy
                if 0 <= x < w and 0 <= y < h:
                    if dx * dx + dy * dy <= 1:
                        px[x, y] = (180, 20, 30, 255)
                    else:
                        px[x, y] = (120, 10, 20, 255)
    # 方向鹽
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a > 70 and r > g + 20 and (x * 5 + y * 7 + dir_idx * 13) % 29 == 0:
                px[x, y] = (min(255, r + 4), g, b, 255)
    return mt.harden(canvas)


def build_eight(src: list[Image.Image]) -> list[Image.Image]:
    assert len(src) >= 8, f"frames={len(src)}"
    out = []
    for i in range(8):
        fr = recolor_blood(src[i])
        fr = add_blood_marks(fr, i)
        out.append(fr)
    return out


def deploy_hat() -> None:
    src_act_m = SPRITE_ACC / MALE / f"{MALE}_{KR_BASE}.act"
    src_act_f = SPRITE_ACC / FEMALE / f"{FEMALE}_{KR_BASE}.act"
    src_spr_m = SPRITE_ACC / MALE / f"{MALE}_{KR_BASE}.spr"
    src_spr_f = SPRITE_ACC / FEMALE / f"{FEMALE}_{KR_BASE}.spr"
    for p in (src_spr_m, src_spr_f, src_act_m, src_act_f):
        assert p.is_file(), p
    frames_m = build_eight(mt.decode_spr(src_spr_m)[:8])
    frames_f = build_eight(mt.decode_spr(src_spr_f)[:8])
    for tag, frames in (("m", frames_m), ("f", frames_f)):
        strip = Image.new("RGBA", (frames[0].size[0] * 8, frames[0].size[1]))
        for i, fr in enumerate(frames):
            strip.paste(fr, (i * fr.size[0], 0), fr)
        strip.save(ROOT / "updater" / f"_preview_39106_8dir_{tag}.png")

    stems = [ACCNAME.lower(), ACCNAME, f"_{VIEW}"]
    for frames, gender, gacp, act_path in (
        (frames_m, MALE, MALE_ACP, src_act_m),
        (frames_f, FEMALE, FEMALE_ACP, src_act_f),
    ):
        spr_tmp = ROOT / "updater" / f"_tmp_39106_{gender.encode('latin-1').hex()}.spr"
        mt.write_spr_eight(spr_tmp, frames)
        spr_bytes = spr_tmp.read_bytes()
        actb = mt.patch_act_true_eight(act_path, frames)
        for folder, g in ((SPRITE_ACC / gender, gender), (SPRITE_ACC_ACP / gacp, gacp)):
            folder.mkdir(parents=True, exist_ok=True)
            for stem in stems:
                (folder / f"{g}{stem}.spr").write_bytes(spr_bytes)
                (folder / f"{g}{stem}.act").write_bytes(actb)
        spr_tmp.unlink(missing_ok=True)
        print("hat OK", "male" if gender == MALE else "female")


def patch_acc_lub() -> None:
    files = [
        (
            FREERO / "data" / "luafiles514" / "lua files" / "datainfo" / "accessoryid.lub",
            "ACCESSORY_Money_Taste_Hat = 2830,",
            f"ACCESSORY_Money_Taste_Hat = 2830,\n\t{ACC_ENUM} = {VIEW},",
        ),
        (
            FREERO / "data" / "luafiles514" / "lua files" / "datainfo" / "accname.lub",
            "[ACCESSORY_IDs.ACCESSORY_Money_Taste_Hat] = \"_Money_Taste_Hat\",",
            "[ACCESSORY_IDs.ACCESSORY_Money_Taste_Hat] = \"_Money_Taste_Hat\",\n"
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
            raise SystemExit(f"needle missing {path}")
        bak = path.with_suffix(path.suffix + ".bak_bloodlust")
        if not bak.exists():
            bak.write_bytes(raw)
        path.write_bytes(text.replace(needle, insert, 1).encode("latin-1"))
        print("patched", path.name)


def near_magenta(r: int, g: int, b: int) -> bool:
    return abs(r - 255) + abs(g - 0) + abs(b - 255) < 90 or (r > 220 and b > 220 and g < 80)


def crop_sheet_icons() -> list[Image.Image]:
    sheet = Image.open(SHEET).convert("RGB")
    w, h = sheet.size
    icons = []
    y0, y1 = int(h * 0.18), int(h * 0.82)
    margin_x = int(w * 0.04)
    usable = w - margin_x * 2
    cell = usable / 5
    for i in range(5):
        x0 = int(margin_x + cell * i + cell * 0.08)
        x1 = int(margin_x + cell * (i + 1) - cell * 0.08)
        crop = sheet.crop((x0, y0, x1, y1)).convert("RGBA")
        px = crop.load()
        cw, ch = crop.size
        for y in range(ch):
            for x in range(cw):
                r, g, b, _a = px[x, y]
                if near_magenta(r, g, b):
                    px[x, y] = (0, 0, 0, 0)
        bbox = crop.getbbox()
        if bbox:
            crop = crop.crop(bbox)
        icons.append(crop)
        crop.save(ROOT / "updater" / f"_preview_rift_3910{5+i}_icon.png")
    return icons


def deploy_icons(icons: list[Image.Image]) -> None:
    tpl_spr, tpl_act = mt.find_drop_template()
    for i, it in enumerate(ITEMS):
        res = it["res"]
        icon = icons[i]
        bmp24 = mt.to_bmp24(icon, (24, 24))
        bmp75 = mt.to_bmp24(icon, (75, 100))
        for ui_name in (UI["unicode"], UI["desktop"], UI["web"]):
            mt.write_bmp(FREERO / "data" / "texture" / ui_name / "item" / f"{res}.bmp", bmp24)
            mt.write_bmp(
                FREERO / "data" / "texture" / ui_name / "collection" / f"{res}.bmp", bmp75
            )
        for item_name in (ITEM["unicode"], ITEM["desktop"], ITEM["web"]):
            spr_path = FREERO / "data" / "sprite" / item_name / f"{res}.spr"
            act_path = FREERO / "data" / "sprite" / item_name / f"{res}.act"
            mt.write_simple_drop_spr(spr_path, icon)
            shutil.copy2(tpl_act, act_path)
        print("icons", res, "OK")


def T_factory():
    big5 = __import__("codecs").lookup("cp950")

    def T(s: str) -> str:
        return big5.encode(s)[0].decode("latin-1")

    return T


def patch_iteminfo() -> None:
    path = FREERO / "System" / "iteminfo_sak.lub"
    raw = path.read_bytes()
    bak = path.with_suffix(".lub.backup_bloodlust")
    if not bak.exists():
        bak.write_bytes(raw)
    latin1 = raw.decode("latin-1")
    T = T_factory()

    # Find end of 39104 block to insert after
    anchor = latin1.find("[39104] = {")
    if anchor < 0:
        raise SystemExit("39104 missing in iteminfo")
    end = latin1.find("\n},", anchor)
    if end < 0:
        raise SystemExit("39104 end missing")
    end += len("\n},")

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
            spr = base / g / f"{g}{ACCNAME}.spr"
            frames = mt.decode_spr(spr)
            assert len(frames) >= 8, spr
            md5s = [hashlib.md5(f.tobytes()).hexdigest() for f in frames[:8]]
            assert len(set(md5s)) == 8, (spr, md5s)
    for it in ITEMS:
        res = it["res"]
        for ui in (UI["desktop"], UI["unicode"], UI["web"]):
            assert (FREERO / "data" / "texture" / ui / "item" / f"{res}.bmp").is_file()
        for folder in (ITEM["desktop"], ITEM["unicode"], ITEM["web"]):
            assert (FREERO / "data" / "sprite" / folder / f"{res}.spr").is_file()
    print("verify OK")


def main() -> None:
    if not SHEET.is_file():
        raise SystemExit(f"missing sheet {SHEET}")
    deploy_hat()
    patch_acc_lub()
    icons = crop_sheet_icons()
    deploy_icons(icons)
    patch_iteminfo()
    verify()
    print("DONE bloodlust client assets")


if __name__ == "__main__":
    main()
