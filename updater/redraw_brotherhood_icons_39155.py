# -*- coding: utf-8 -*-
"""
兄弟會套裝 39155～39160 ＋ FR_BROTHERHOOD_CALL 圖示重畫。
主題：流氓／暗綠紫黑／匕首／面具（與鬥志／嗜血明顯不同）。
僅寫入本機「自由仙境」；不發布、不部署開服。
"""
from __future__ import annotations

import hashlib
import shutil
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "updater"))

import make_money_taste_set_39100 as mt  # noqa: E402
from check_custom_item_icons import ITEM, UI  # noqa: E402

FREERO = Path(r"C:\Users\adi\Desktop\自由仙境")
ASSETS = Path(r"C:\Users\adi\.cursor\projects\c-Users-adi-Desktop-Pandas-1-2-4\assets")
PREVIEW = ROOT / "tools" / "brotherhood_set_preview"
SKILL = "FR_BROTHERHOOD_CALL"
BURNING = "FR_BURNING_SPIRIT"

ITEMS = [
    (39155, "brotherhood_39155_blade.png"),
    (39156, "brotherhood_39156_ring.png"),
    (39157, "brotherhood_39157_armor.png"),
    (39158, "brotherhood_39158_muffler.png"),
    (39159, "brotherhood_39159_boots.png"),
    (39160, "brotherhood_39160_earring.png"),
]


def ui_names() -> list[str]:
    names = [UI["unicode"], UI["desktop"], UI["web"]]
    wrong = UI.get("py_cp950_WRONG")
    if wrong and wrong not in names:
        # 舊誤建む資料夾若存在也一併覆蓋，避免殘留鬥志圖
        if (FREERO / "data" / "texture" / wrong).is_dir():
            names.append(wrong)
    return names


def load_rgba(path: Path) -> Image.Image:
    im = Image.open(path).convert("RGBA")
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 10:
                continue
            if mt.near_magenta(r, g, b):
                px[x, y] = (0, 0, 0, 0)
            # 近白／淺粉邊也清掉（AI 圖常見）
            elif r > 230 and g > 200 and b > 230 and abs(r - b) < 40:
                px[x, y] = (0, 0, 0, 0)
    bbox = im.getbbox()
    if bbox:
        # 略留邊，避免裁太貼
        x0, y0, x1, y1 = bbox
        pad = max(2, int(min(w, h) * 0.02))
        im = im.crop(
            (
                max(0, x0 - pad),
                max(0, y0 - pad),
                min(w, x1 + pad),
                min(h, y1 + pad),
            )
        )
    return im


def deploy_item(item_id: int, src_name: str) -> str:
    src = ASSETS / src_name
    assert src.is_file(), src
    icon = load_rgba(src)
    PREVIEW.mkdir(parents=True, exist_ok=True)
    icon.save(PREVIEW / f"rift_{item_id}_preview.png")
    bmp24 = mt.to_bmp24(icon, (24, 24))
    bmp75 = mt.to_bmp24(icon, (75, 100))
    bmp24.save(PREVIEW / f"rift_{item_id}_24.png")
    res = f"rift_{item_id}"

    for ui in ui_names():
        base = FREERO / "data" / "texture" / ui
        mt.write_bmp(base / "item" / f"{res}.bmp", bmp24)
        mt.write_bmp(base / "collection" / f"{res}.bmp", bmp75)
        ci_dir = base / "collection_icon"
        if ci_dir.is_dir():
            mt.write_bmp(ci_dir / f"{res}.bmp", bmp75)

    tpl_spr, tpl_act = mt.find_drop_template()
    for folder in (ITEM["unicode"], ITEM["desktop"], ITEM["web"]):
        d = FREERO / "data" / "sprite" / folder
        d.mkdir(parents=True, exist_ok=True)
        mt.write_simple_drop_spr(d / f"{res}.spr", icon)
        shutil.copy2(tpl_act, d / f"{res}.act")

    md5 = hashlib.md5((FREERO / "data" / "texture" / UI["desktop"] / "item" / f"{res}.bmp").read_bytes()).hexdigest()
    print(f"OK {res} MD5={md5}")
    return md5


def deploy_skill() -> str:
    src = ASSETS / "brotherhood_FR_BROTHERHOOD_CALL.png"
    assert src.is_file(), src
    icon = load_rgba(src)
    PREVIEW.mkdir(parents=True, exist_ok=True)
    icon.save(PREVIEW / f"{SKILL}_preview.png")
    bmp = mt.to_bmp24(icon, (24, 24))
    bmp.save(PREVIEW / f"{SKILL}_24.png")

    for ui in ui_names():
        base = FREERO / "data" / "texture" / ui
        mt.write_bmp(base / f"{SKILL}.bmp", bmp)
        mt.write_bmp(base / "item" / f"{SKILL}.bmp", bmp)
        mt.write_bmp(base / "skillicon" / f"{SKILL}.bmp", bmp)
        # 小寫備援（NTFS 同檔，但若曾有獨立小寫殘檔就蓋）
        low = SKILL.lower()
        mt.write_bmp(base / f"{low}.bmp", bmp)
        mt.write_bmp(base / "item" / f"{low}.bmp", bmp)
        mt.write_bmp(base / "skillicon" / f"{low}.bmp", bmp)

    p = FREERO / "data" / "texture" / UI["desktop"] / "item" / f"{SKILL}.bmp"
    md5 = hashlib.md5(p.read_bytes()).hexdigest()
    print(f"OK {SKILL} MD5={md5}")
    return md5


def verify() -> None:
    desk = FREERO / "data" / "texture" / UI["desktop"] / "item"
    bh = hashlib.md5((desk / f"{SKILL}.bmp").read_bytes()).hexdigest()
    burn_path = desk / f"{BURNING}.bmp"
    if burn_path.is_file():
        burn = hashlib.md5(burn_path.read_bytes()).hexdigest()
        print(f"COMPARE skill {SKILL}={bh}")
        print(f"COMPARE skill {BURNING}={burn}")
        if bh == burn:
            raise SystemExit("FAIL: skill MD5 still same as FR_BURNING_SPIRIT")
        print("DIFF OK vs burning spirit")
    else:
        print("WARN: FR_BURNING_SPIRIT.bmp missing on desktop UI; skip compare")

    # 與對應鬥志件比較（39155 vs 39149 利刃；其餘對齊 39150～54）
    pairs = [
        (39155, 39149),
        (39156, 39150),
        (39157, 39151),
        (39158, 39152),
        (39159, 39153),
        (39160, 39154),
    ]
    for a, b in pairs:
        pa = desk / f"rift_{a}.bmp"
        pb = desk / f"rift_{b}.bmp"
        if not pa.is_file() or not pb.is_file():
            print(f"SKIP compare rift_{a}/rift_{b} missing")
            continue
        ha = hashlib.md5(pa.read_bytes()).hexdigest()
        hb = hashlib.md5(pb.read_bytes()).hexdigest()
        status = "DIFF OK" if ha != hb else "SAME BAD"
        print(f"COMPARE rift_{a} vs rift_{b}: {status} ({ha[:8]}… / {hb[:8]}…)")
        if ha == hb:
            raise SystemExit(f"FAIL: rift_{a} still same as fighting spirit rift_{b}")


def main() -> None:
    md5s = {}
    for item_id, name in ITEMS:
        md5s[item_id] = deploy_item(item_id, name)
    md5s[SKILL] = deploy_skill()
    verify()
    print("ALL DONE", md5s)


if __name__ == "__main__":
    main()
