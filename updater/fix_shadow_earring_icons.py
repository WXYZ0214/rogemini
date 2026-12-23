# -*- coding: utf-8 -*-
"""
修復影子右飾耳環圖示誤用披肩（39134/39135/39136）。
View／ClassNum 已是 0；僅重畫 backpack／collection／drop。
游隼 39142 已有獨立圖，不改。
僅寫入本機「自由仙境」；不發布、不部署開服。
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "updater"))

import make_money_taste_set_39100 as mt  # noqa: E402
from check_custom_item_icons import ITEM, UI  # noqa: E402

FREERO = Path(r"C:\Users\adi\Desktop\自由仙境")
MAGENTA = (255, 0, 255)


def _pal(theme: str):
    if theme == "money":
        return {
            "outline": (90, 55, 10),
            "metal": (220, 170, 45),
            "metal_hi": (255, 235, 120),
            "gem": (255, 205, 55),
            "gem_hi": (255, 250, 180),
            "gem_sh": (170, 110, 20),
            "bead": (255, 70, 90),
        }
    if theme == "blood":
        return {
            "outline": (50, 10, 10),
            "metal": (160, 55, 55),
            "metal_hi": (220, 110, 110),
            "gem": (200, 35, 45),
            "gem_hi": (255, 120, 130),
            "gem_sh": (100, 15, 20),
            "bead": (255, 200, 60),
        }
    return {
        "outline": (40, 15, 70),
        "metal": (140, 90, 200),
        "metal_hi": (200, 150, 255),
        "gem": (130, 55, 190),
        "gem_hi": (210, 150, 255),
        "gem_sh": (60, 20, 100),
        "bead": (255, 210, 70),
    }


def draw_earring(theme: str, size: int = 24) -> Image.Image:
    """24×24 像素垂墜耳環（對齊游隼風格；非披肩輪廓）。"""
    p = _pal(theme)
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = im.load()

    def put(x, y, c):
        if 0 <= x < size and 0 <= y < size:
            px[x, y] = (*c, 255)

    # hang ring (top)
    for x, y in [(11, 2), (12, 2), (10, 3), (13, 3), (10, 4), (13, 4), (11, 5), (12, 5)]:
        put(x, y, p["metal_hi"])
    put(11, 3, p["outline"])
    put(12, 3, p["outline"])
    # stem
    for y in range(6, 9):
        put(11, y, p["metal"])
        put(12, y, p["metal_hi"])
    # teardrop body 9..19
    body = [
        (10, 9), (11, 9), (12, 9), (13, 9),
        (9, 10), (10, 10), (11, 10), (12, 10), (13, 10), (14, 10),
        (8, 11), (9, 11), (10, 11), (11, 11), (12, 11), (13, 11), (14, 11), (15, 11),
        (8, 12), (9, 12), (10, 12), (11, 12), (12, 12), (13, 12), (14, 12), (15, 12),
        (8, 13), (9, 13), (10, 13), (11, 13), (12, 13), (13, 13), (14, 13), (15, 13),
        (8, 14), (9, 14), (10, 14), (11, 14), (12, 14), (13, 14), (14, 14), (15, 14),
        (9, 15), (10, 15), (11, 15), (12, 15), (13, 15), (14, 15),
        (9, 16), (10, 16), (11, 16), (12, 16), (13, 16), (14, 16),
        (10, 17), (11, 17), (12, 17), (13, 17),
        (11, 18), (12, 18),
    ]
    for x, y in body:
        put(x, y, p["gem"])
    # outline edges
    for x, y in [
        (10, 9), (13, 9), (9, 10), (14, 10), (8, 11), (15, 11),
        (8, 14), (15, 14), (9, 16), (14, 16), (10, 17), (13, 17), (11, 18), (12, 18),
    ]:
        put(x, y, p["outline"])
    # shade / highlight
    for x, y in [(13, 12), (14, 12), (13, 13), (14, 13), (13, 14), (12, 15)]:
        put(x, y, p["gem_sh"])
    for x, y in [(10, 11), (11, 11), (10, 12)]:
        put(x, y, p["gem_hi"])
    put(10, 12, (255, 255, 255))
    put(11, 13, (255, 255, 255))
    # bottom bead
    put(11, 19, p["bead"])
    put(12, 19, p["bead"])
    put(11, 20, p["bead"])
    put(12, 20, p["bead"])
    put(11, 21, p["outline"])
    put(12, 21, p["outline"])
    return im


def deploy_one(res: str, theme: str) -> None:
    icon = draw_earring(theme)
    # preview
    icon.save(ROOT / "updater" / f"_preview_{res}_earring.png")
    bmp24 = mt.to_bmp24(icon, (24, 24))
    bmp75 = mt.to_bmp24(icon, (75, 100))
    tpl_spr, tpl_act = mt.find_drop_template()

    for ui_name in (UI["unicode"], UI["desktop"], UI["web"]):
        base = FREERO / "data" / "texture" / ui_name
        mt.write_bmp(base / "item" / f"{res}.bmp", bmp24)
        mt.write_bmp(base / "collection" / f"{res}.bmp", bmp75)
        # 若有 collection_icon 一併覆蓋（巫毒曾有）
        ci = base / "collection_icon" / f"{res}.bmp"
        if ci.is_file() or (base / "collection_icon").is_dir():
            mt.write_bmp(ci, bmp75)

    for item_name in (ITEM["unicode"], ITEM["desktop"], ITEM["web"]):
        spr_path = FREERO / "data" / "sprite" / item_name / f"{res}.spr"
        act_path = FREERO / "data" / "sprite" / item_name / f"{res}.act"
        mt.write_simple_drop_spr(spr_path, icon)
        shutil.copy2(tpl_act, act_path)

    print("deployed", res, theme)


def verify_not_same(a: int, b: int) -> None:
    import hashlib

    p_a = FREERO / "data" / "texture" / UI["desktop"] / "item" / f"rift_{a}.bmp"
    p_b = FREERO / "data" / "texture" / UI["desktop"] / "item" / f"rift_{b}.bmp"
    ha = hashlib.md5(p_a.read_bytes()).hexdigest()
    hb = hashlib.md5(p_b.read_bytes()).hexdigest()
    ok = ha != hb
    print(f"MD5 item rift_{a} vs rift_{b}: {'DIFF OK' if ok else 'SAME BAD'}")
    if not ok:
        raise SystemExit(1)


def main() -> None:
    deploy_one("rift_39134", "money")
    deploy_one("rift_39135", "blood")
    deploy_one("rift_39136", "voodoo")
    verify_not_same(39103, 39134)
    verify_not_same(39108, 39135)
    verify_not_same(39114, 39136)
    # 游隼應已不同
    verify_not_same(39140, 39142)
    print("done")


if __name__ == "__main__":
    main()
