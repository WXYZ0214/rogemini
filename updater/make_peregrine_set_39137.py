# -*- coding: utf-8 -*-
"""
游隼裝 39137～39142＋三重矢 FR_TRIPLE_ARROW(10051) 客戶端落地。

- 圖示：tools/lieren_set_preview/lieren_six_item_icons.png（3×2）
- 帽外觀：官方「깃털모자」再著色橄欖綠＋金飾；View 2833／_peregrine_hat
- 技能圖：lieren_skill_triple_arrow_icon.png → fr_triple_arrow.bmp（24×24）
- 只寫本機自由仙境；不發布 patch／webdata；不改開服。
"""
from __future__ import annotations

import codecs
import shutil
import struct
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_custom_item_icons import ITEM, UI  # noqa: E402
import make_money_taste_set_39100 as mt  # noqa: E402
import make_voodoo_set_39111 as vd  # noqa: E402

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
FREERO = Path(r"C:\Users\adi\Desktop\自由仙境")
PREVIEW = ROOT / "tools" / "lieren_set_preview"
SHEET = PREVIEW / "lieren_six_item_icons.png"
HAT_APPEAR = PREVIEW / "lieren_hat_appearance.png"
SKILL_PREVIEW = PREVIEW / "lieren_skill_triple_arrow_icon.png"

VIEW = 2833
ACC_ENUM = "ACCESSORY_Peregrine_Hat"
ACCNAME = "_peregrine_hat"
BASE_KR = "카우보이모자"  # wide-brim ranger look; ≥8 frames
SKILL_ID = 10052
SKILL_AEGIS = "FR_TRIPLE_ARROW"
SKILL_ICON = "fr_triple_arrow"

ACC = "악세사리".encode("cp949").decode("latin-1")
MALE = "남".encode("cp949").decode("latin-1")
FEMALE = "여".encode("cp949").decode("latin-1")
KR_BASE = BASE_KR.encode("cp949").decode("latin-1")

ACC_ACP, MALE_ACP, FEMALE_ACP = mt.to_acp(ACC), mt.to_acp(MALE), mt.to_acp(FEMALE)
SPRITE_ACC = FREERO / "data" / "sprite" / ACC
SPRITE_ACC_ACP = FREERO / "data" / "sprite" / ACC_ACP

JOB_LINE = "裝備職業：弓箭手／獵人／詩人／舞娘／神射手／搞笑藝人／冷豔舞姬。"
SET_LINES = [
    "^0055FF套裝效果：^000000",
    "2 件：MaxHP +12%、MaxSP +12%。",
    "4 件：遠程物理傷害 +8%。",
    "6 件：移動速度 +30%；習得「三重矢」（脫下失去）。",
    JOB_LINE,
]

ITEMS = [
    {
        "id": 39137,
        "res": "rift_39137",
        "name": "游隼長弓",
        "unid": "影子武器",
        "classnum": 0,
        "slot": 0,
        "costume": False,
        "lines": [
            "弓手系套裝「游隼裝」專屬影子長弓。",
            "裝備位置：影子武器。",
            "命中 +8，遠程物理傷害 +3%。",
            "----------------",
            *SET_LINES,
        ],
    },
    {
        "id": 39138,
        "res": "rift_39138",
        "name": "游隼帽子",
        "unid": "帽子",
        "classnum": VIEW,
        "slot": 0,
        "costume": True,
        "lines": [
            "弓手系套裝「游隼裝」專屬服飾頭飾。",
            "橄欖綠游隼獵帽。",
            "裝備位置：服飾頭上。",
            "每 12 秒回復 SP +8（無視負重）。",
            "----------------",
            *SET_LINES,
        ],
    },
    {
        "id": 39139,
        "res": "rift_39139",
        "name": "游隼衣服",
        "unid": "影子鎧甲",
        "classnum": 0,
        "slot": 0,
        "costume": False,
        "lines": [
            "弓手系套裝「游隼裝」專屬影子衣服。",
            "裝備位置：影子鎧甲。",
            "每 12 秒回復 HP +30（無視負重）。",
            "補血道具效益 +10%。",
            "----------------",
            *SET_LINES,
        ],
    },
    {
        "id": 39140,
        "res": "rift_39140",
        "name": "游隼披肩",
        "unid": "影子盾",
        "classnum": 0,
        "slot": 0,
        "costume": False,
        "lines": [
            "弓手系套裝「游隼裝」專屬影子披肩。",
            "裝備位置：影子盾（無影子披風欄）。",
            "迴避 +5，靈巧 +1。",
            "----------------",
            *SET_LINES,
        ],
    },
    {
        "id": 39141,
        "res": "rift_39141",
        "name": "游隼鞋子",
        "unid": "影子鞋子",
        "classnum": 0,
        "slot": 0,
        "costume": False,
        "lines": [
            "弓手系套裝「游隼裝」專屬影子鞋子。",
            "裝備位置：影子鞋子。",
            "移動速度 +20%。",
            "----------------",
            *SET_LINES,
        ],
    },
    {
        "id": 39142,
        "res": "rift_39142",
        "name": "游隼耳環",
        "unid": "影子飾品",
        "classnum": 0,
        "slot": 0,
        "costume": False,
        "lines": [
            "弓手系套裝「游隼裝」專屬影子耳環。",
            "裝備位置：影子右飾品。",
            "靈巧 +2。",
            "----------------",
            *SET_LINES,
        ],
    },
]


def near_bg(r: int, g: int, b: int) -> bool:
    # charcoal preview bg or near-magenta
    if mt.near_magenta(r, g, b):
        return True
    return r < 55 and g < 55 and b < 55


def crop_sheet_icons() -> list[Image.Image]:
    """3×2 格裁六枚圖示，去深底。"""
    sheet = Image.open(SHEET).convert("RGBA")
    w, h = sheet.size
    icons: list[Image.Image] = []
    # 微內縮避開格線
    mx, my = int(w * 0.02), int(h * 0.02)
    cell_w, cell_h = (w - mx * 2) / 3, (h - my * 2) / 2
    order = [(0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1)]
    for i, (cx, cy) in enumerate(order):
        x0 = int(mx + cell_w * cx + cell_w * 0.06)
        x1 = int(mx + cell_w * (cx + 1) - cell_w * 0.06)
        y0 = int(my + cell_h * cy + cell_h * 0.06)
        y1 = int(my + cell_h * (cy + 1) - cell_h * 0.06)
        crop = sheet.crop((x0, y0, x1, y1)).convert("RGBA")
        px = crop.load()
        cw, ch = crop.size
        for y in range(ch):
            for x in range(cw):
                r, g, b, a = px[x, y]
                if a < 20 or near_bg(r, g, b):
                    px[x, y] = (0, 0, 0, 0)
        bbox = crop.getbbox()
        if bbox:
            crop = crop.crop(bbox)
        icons.append(crop)
        crop.save(ROOT / "updater" / f"_preview_rift_3913{7 + i}_icon.png")
    return icons


def recolor_olive(im: Image.Image) -> Image.Image:
    """羽毛帽 → 橄欖綠本體＋金銅飾。"""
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
            t = max(0.0, min(1.0, lum / 255.0))
            # 偏黃／亮 → 金銅
            if r > g + 25 and r > b + 10 and t > 0.35:
                u = (t - 0.35) / 0.65
                nr = int(160 + u * 70)
                ng = int(120 + u * 70)
                nb = int(40 + u * 40)
            else:
                # 橄欖綠階
                if t < 0.25:
                    nr, ng, nb = int(20 + t * 40), int(28 + t * 50), int(12 + t * 20)
                elif t < 0.55:
                    u = (t - 0.25) / 0.30
                    nr = int(30 + u * 40)
                    ng = int(48 + u * 55)
                    nb = int(18 + u * 22)
                else:
                    u = (t - 0.55) / 0.45
                    nr = int(70 + u * 50)
                    ng = int(100 + u * 70)
                    nb = int(40 + u * 35)
            px[x, y] = (min(255, nr), min(255, ng), min(255, nb), 255)
    return mt.harden(im)


def build_hat_frames(src: list[Image.Image]) -> list[Image.Image]:
    out = []
    for i, fr in enumerate(src):
        fr = recolor_olive(fr)
        # 稀疏金點
        canvas = Image.new("RGBA", fr.size, (0, 0, 0, 0))
        canvas.paste(fr, (0, 0), fr)
        px = canvas.load()
        w, h = canvas.size
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a > 70 and (x * 5 + y * 13 + i * 7) % 41 == 0:
                    px[x, y] = (220, 180, 70, 255)
        out.append(mt.harden(canvas))
    return out


def deploy_hat() -> None:
    src_act_m = SPRITE_ACC / MALE / f"{MALE}_{KR_BASE}.act"
    src_act_f = SPRITE_ACC / FEMALE / f"{FEMALE}_{KR_BASE}.act"
    src_spr_m = SPRITE_ACC / MALE / f"{MALE}_{KR_BASE}.spr"
    src_spr_f = SPRITE_ACC / FEMALE / f"{FEMALE}_{KR_BASE}.spr"
    for p in (src_spr_m, src_spr_f, src_act_m, src_act_f):
        assert p.is_file(), p

    frames_m = build_hat_frames(mt.decode_spr(src_spr_m))
    frames_f = build_hat_frames(mt.decode_spr(src_spr_f))
    # 預覽
    for tag, frames in (("m", frames_m), ("f", frames_f)):
        n = min(8, len(frames))
        strip = Image.new("RGBA", (frames[0].size[0] * n, frames[0].size[1]))
        for i in range(n):
            fr = frames[i]
            strip.paste(fr, (i * fr.size[0], 0), fr)
        strip.save(ROOT / "updater" / f"_preview_39138_8dir_{tag}.png")

    # 幀數≥8 用 palette 8 向；過多則 RGBA 保留原 ACT
    use_rgba = len(frames_m) > 16 or len(frames_f) > 16
    stems = [ACCNAME.lower(), ACCNAME, f"_{VIEW}"]
    for frames, gender, gacp, act_path in (
        (frames_m, MALE, MALE_ACP, src_act_m),
        (frames_f, FEMALE, FEMALE_ACP, src_act_f),
    ):
        spr_tmp = ROOT / "updater" / f"_tmp_39138_{gender.encode('latin-1').hex()}.spr"
        if use_rgba:
            vd.write_spr_rgba(spr_tmp, frames)
            actb = act_path.read_bytes()
        else:
            if len(frames) < 8:
                raise SystemExit(f"hat frames < 8: {len(frames)}")
            eight = frames[:8] if len(frames) >= 8 else frames
            # pad if somehow short
            while len(eight) < 8:
                eight.append(eight[-1])
            mt.write_spr_eight(spr_tmp, eight)
            actb = mt.patch_act_true_eight(act_path, eight)
        spr_bytes = spr_tmp.read_bytes()
        for folder, g in ((SPRITE_ACC / gender, gender), (SPRITE_ACC_ACP / gacp, gacp)):
            folder.mkdir(parents=True, exist_ok=True)
            for stem in stems:
                (folder / f"{g}{stem}.spr").write_bytes(spr_bytes)
                (folder / f"{g}{stem}.act").write_bytes(actb)
        spr_tmp.unlink(missing_ok=True)
        print("hat OK", "male" if gender == MALE else "female", "frames", len(frames), "rgba" if use_rgba else "pal8")


def deploy_icons(icons: list[Image.Image]) -> None:
    for i, it in enumerate(ITEMS):
        res = it["res"]
        icon = icons[i]
        bmp24 = mt.to_bmp24(icon, (24, 24))
        bmp75 = mt.to_bmp24(icon, (75, 100))
        for ui in (UI["desktop"], UI["unicode"], UI["web"]):
            mt.write_bmp(FREERO / "data" / "texture" / ui / "item" / f"{res}.bmp", bmp24)
            mt.write_bmp(FREERO / "data" / "texture" / ui / "collection" / f"{res}.bmp", bmp75)
        for folder in (ITEM["desktop"], ITEM["unicode"], ITEM["web"]):
            d = FREERO / "data" / "sprite" / folder
            d.mkdir(parents=True, exist_ok=True)
            mt.write_simple_drop_spr(d / f"{res}.spr", icon)
            donor = None
            for cand in (d / "rift_39100.act", d / "rift_39136.act", d / "rift_39105.act"):
                if cand.is_file():
                    donor = cand
                    break
            if donor:
                shutil.copy2(donor, d / f"{res}.act")
        print("icon", res, "OK")


def deploy_skill_icon() -> None:
    """新設計技能圖 → fr_triple_arrow.bmp（UI 根＋skillicon／三套名）。"""
    src = Image.open(SKILL_PREVIEW).convert("RGBA")
    # 去近黑底
    px = src.load()
    w, h = src.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 10:
                continue
            if r < 40 and g < 45 and b < 40:
                px[x, y] = (0, 0, 0, 0)
    # 去掉外框：內縮約 6%
    inset = int(min(w, h) * 0.06)
    src = src.crop((inset, inset, w - inset, h - inset))
    bmp = mt.to_bmp24(src, (24, 24))
    preview = ROOT / "updater" / "_preview_fr_triple_arrow_24.png"
    bmp.save(preview)
    for ui in (UI["desktop"], UI["unicode"], UI["web"]):
        base = FREERO / "data" / "texture" / ui
        mt.write_bmp(base / f"{SKILL_ICON}.bmp", bmp)
        mt.write_bmp(base / "skillicon" / f"{SKILL_ICON}.bmp", bmp)
    print("skill icon OK", SKILL_ICON)


def patch_acc_lub() -> None:
    files = [
        (
            FREERO / "data" / "luafiles514" / "lua files" / "datainfo" / "accessoryid.lub",
            "ACCESSORY_Voodoo_Hat = 2832,",
            f"ACCESSORY_Voodoo_Hat = 2832,\n\t{ACC_ENUM} = {VIEW},",
        ),
        (
            FREERO / "data" / "luafiles514" / "lua files" / "datainfo" / "accname.lub",
            '[ACCESSORY_IDs.ACCESSORY_Voodoo_Hat] = "_voodoo_hat",',
            '[ACCESSORY_IDs.ACCESSORY_Voodoo_Hat] = "_voodoo_hat",\n'
            f'\t[ACCESSORY_IDs.{ACC_ENUM}] = "{ACCNAME}",',
        ),
    ]
    # accname may use _Voodoo_Hat
    aname = FREERO / "data" / "luafiles514" / "lua files" / "datainfo" / "accname.lub"
    raw_a = aname.read_bytes().decode("latin-1")
    if "ACCESSORY_Voodoo_Hat" in raw_a and "_voodoo_hat" not in raw_a:
        # try alternate casing from earlier grep
        for alt in ('"_Voodoo_Hat"', '"_voodoo_hat"'):
            needle = f"[ACCESSORY_IDs.ACCESSORY_Voodoo_Hat] = {alt},"
            if needle in raw_a:
                files[1] = (
                    aname,
                    needle,
                    needle + f'\n\t[ACCESSORY_IDs.{ACC_ENUM}] = "{ACCNAME}",',
                )
                break

    for path, needle, insert in files:
        raw = path.read_bytes()
        text = raw.decode("latin-1")
        if ACC_ENUM in text:
            print("lub already", path.name)
            continue
        if needle not in text:
            raise SystemExit(f"needle missing {path}: {needle!r}")
        bak = path.with_suffix(path.suffix + ".bak_peregrine")
        if not bak.exists():
            bak.write_bytes(raw)
        path.write_bytes(text.replace(needle, insert, 1).encode("latin-1"))
        print("patched", path.name)


def T_factory():
    big5 = codecs.lookup("cp950")

    def T(s: str) -> str:
        return big5.encode(s)[0].decode("latin-1")

    return T


def patch_iteminfo() -> None:
    path = FREERO / "System" / "iteminfo_sak.lub"
    raw = path.read_bytes()
    bak = path.with_suffix(path.suffix + ".backup_peregrine")
    if not bak.exists():
        bak.write_bytes(raw)
    latin1 = raw.decode("latin-1")
    T = T_factory()

    # insert after 39136 block
    anchor = latin1.rfind("[39136] = {")
    if anchor < 0:
        raise SystemExit("cannot find [39136] in iteminfo")
    end = latin1.find("\n},", anchor)
    if end < 0:
        raise SystemExit("cannot find 39136 block end")
    end = end + 3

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
    print("iteminfo inserted", [it["id"] for it in ITEMS if f"[{it['id']}]" ])


def patch_skill_lubs() -> None:
    T = T_factory()
    skill_name = T("三重矢")
    # SkillID.lub
    sid_path = FREERO / "data" / "luafiles514" / "lua files" / "skillinfoz" / "SkillID.lub"
    sid = sid_path.read_bytes().decode("latin-1")
    if "FR_TRIPLE_ARROW" not in sid:
        bak = sid_path.with_suffix(sid_path.suffix + ".bak_peregrine")
        if not bak.exists():
            bak.write_bytes(sid_path.read_bytes())
        needle = "FR_MASS_RECOVERY = 10051,"
        if needle not in sid:
            needle = "FR_IMPACT_STUN = 10050,"
        if needle not in sid:
            raise SystemExit("SkillID missing FreeRO custom skill anchors")
        sid = sid.replace(
            needle,
            needle + f"\n\t{SKILL_AEGIS} = {SKILL_ID},",
            1,
        )
        sid_path.write_bytes(sid.encode("latin-1"))
        print("SkillID OK")
    else:
        print("SkillID already")

    # SkillInfoList.lub — append before final closing of SKILL_INFO_LIST if needed
    sil_path = FREERO / "data" / "luafiles514" / "lua files" / "skillinfoz" / "SkillInfoList.lub"
    sil = sil_path.read_bytes().decode("latin-1")
    if "SKID.FR_TRIPLE_ARROW" not in sil:
        bak = sil_path.with_suffix(sil_path.suffix + ".bak_peregrine")
        if not bak.exists():
            bak.write_bytes(sil_path.read_bytes())
        block = (
            f"\n\t[SKID.{SKILL_AEGIS}] = {{\n"
            f'\t\t"{SKILL_AEGIS}",\n'
            f"\t\tSkillName = \"{skill_name}\",\n"
            f"\t\tMaxLv = 1,\n"
            f"\t\tSpAmount = {{ 15 }},\n"
            f"\t\tbSeperateLv = false,\n"
            f"\t\tAttackRange = {{ 9 }}\n"
            f"\t}},\n"
        )
        marker = "[SKID.FR_MASS_RECOVERY] = {"
        idx = sil.rfind(marker)
        if idx < 0:
            marker = "[SKID.FR_IMPACT_STUN] = {"
            idx = sil.rfind(marker)
        if idx < 0:
            raise SystemExit("SkillInfoList missing FreeRO skill anchor")
        end = sil.find("\n\t},", idx)
        if end < 0:
            raise SystemExit("SkillInfoList FreeRO block end missing")
        end = end + len("\n\t},")
        sil = sil[:end] + block + sil[end:]
        sil_path.write_bytes(sil.encode("latin-1"))
        print("SkillInfoList OK")
    else:
        print("SkillInfoList already")

    # SkillDescript.lub
    sd_path = FREERO / "data" / "luafiles514" / "lua files" / "skillinfoz" / "SkillDescript.lub"
    sd = sd_path.read_bytes().decode("latin-1")
    if "SKID.FR_TRIPLE_ARROW" not in sd:
        bak = sd_path.with_suffix(sd_path.suffix + ".bak_peregrine")
        if not bak.exists():
            bak.write_bytes(sd_path.read_bytes())
        lines = [
            "三重矢",
            "MAX Lv : 1",
            "類型 : ^993300攻擊^000000",
            "目標 : ^777777敵方^000000",
            "射程 : ^7777779 格（受蒼鷹之眼影響）^000000",
            "內容 : ^777777連續射出三支箭矢。^000000",
            "^777777每一擊獨立結算，單段倍率等同二連矢 Lv10。^000000",
            "^777777共 3 下；顯示白字分段傷害與黃色總傷。^000000",
            "^777777消耗 SP 15；冷卻 0.5 秒。^000000",
            "^777777需裝備弓與箭。^000000",
            "^777777游隼裝六件齊備時習得；脫下即失去。^000000",
        ]
        enc_lines = [f'"{_encode_desc_line(x, T)}"' for x in lines]
        block = (
            f"\n\t[SKID.{SKILL_AEGIS}] = {{\n"
            f"\t\t" + ",\n\t\t".join(enc_lines) + "\n"
            f"\t}},\n"
        )
        marker = "[SKID.FR_MASS_RECOVERY] = {"
        idx = sd.rfind(marker)
        if idx < 0:
            marker = "[SKID.FR_IMPACT_STUN] = {"
            idx = sd.rfind(marker)
        if idx < 0:
            raise SystemExit("SkillDescript missing FreeRO skill anchor")
        end = sd.find("\n\t},", idx)
        if end < 0:
            raise SystemExit("SkillDescript FreeRO end missing")
        end = end + len("\n\t},")
        sd = sd[:end] + block + sd[end:]
        sd_path.write_bytes(sd.encode("latin-1"))
        print("SkillDescript OK")
    else:
        print("SkillDescript already")


def _encode_desc_line(line: str, T) -> str:
    """Preserve ^RRGGBB color codes; Big5-encode Chinese segments."""
    out = []
    i = 0
    while i < len(line):
        if line[i] == "^" and i + 7 <= len(line) and all(c in "0123456789abcdefABCDEF" for c in line[i + 1 : i + 7]):
            out.append(line[i : i + 7])  # ASCII color
            i += 7
            continue
        # gather until next color or end
        j = i
        while j < len(line):
            if line[j] == "^" and j + 7 <= len(line) and all(
                c in "0123456789abcdefABCDEF" for c in line[j + 1 : j + 7]
            ):
                break
            j += 1
        chunk = line[i:j]
        if chunk:
            # if pure ASCII keep; else Big5
            try:
                chunk.encode("ascii")
                out.append(chunk)
            except UnicodeEncodeError:
                out.append(T(chunk))
        i = j
    return "".join(out)


def verify() -> None:
    for it in ITEMS:
        res = it["res"]
        for ui in (UI["desktop"], UI["unicode"], UI["web"]):
            assert (FREERO / "data" / "texture" / ui / "item" / f"{res}.bmp").is_file(), res
        for folder in (ITEM["desktop"], ITEM["unicode"], ITEM["web"]):
            assert (FREERO / "data" / "sprite" / folder / f"{res}.spr").is_file(), res
    for ui in (UI["desktop"], UI["unicode"], UI["web"]):
        assert (FREERO / "data" / "texture" / ui / "skillicon" / f"{SKILL_ICON}.bmp").is_file()
    sil = (FREERO / "data" / "luafiles514" / "lua files" / "skillinfoz" / "SkillInfoList.lub").read_bytes().decode("latin-1")
    assert "FR_TRIPLE_ARROW" in sil
    print("verify OK")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    icons = crop_sheet_icons()
    assert len(icons) == 6
    deploy_icons(icons)
    deploy_hat()
    deploy_skill_icon()
    patch_acc_lub()
    patch_iteminfo()
    patch_skill_lubs()
    verify()
    print("peregrine client DONE")


if __name__ == "__main__":
    main()
