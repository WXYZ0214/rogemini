# -*- coding: utf-8 -*-
"""
上古禁咒套裝 39161～39166 專屬圖示（forbid_39161～66）。
主題：法師系、暗紫咒文／隕石／雷電／冰火；與鬥志 rift_39149～54 不同 MD5。
僅寫入本機「自由仙境」；不發布、不部署。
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
PREVIEW = ROOT / "tools" / "ancient_forbidden_set_preview"

ITEMS = [
    (39161, "forbid_39161", "forbid_39161_blade.png", 39149),
    (39162, "forbid_39162", "forbid_39162_ring.png", 39150),
    (39163, "forbid_39163", "forbid_39163_robe.png", 39151),
    (39164, "forbid_39164", "forbid_39164_muffler.png", 39152),
    (39165, "forbid_39165", "forbid_39165_boots.png", 39153),
    (39166, "forbid_39166", "forbid_39166_earring.png", 39154),
]


def ui_names() -> list[str]:
    names = [UI["unicode"], UI["desktop"], UI["web"]]
    wrong = UI.get("py_cp950_WRONG")
    if wrong and wrong not in names:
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
            elif r > 230 and g > 200 and b > 230 and abs(r - b) < 40:
                px[x, y] = (0, 0, 0, 0)
    bbox = im.getbbox()
    if bbox:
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


def deploy_item(item_id: int, res: str, src_name: str) -> str:
    src = ASSETS / src_name
    if not src.is_file():
        raise SystemExit(f"Missing asset: {src}")
    icon = load_rgba(src)
    PREVIEW.mkdir(parents=True, exist_ok=True)
    icon.save(PREVIEW / f"{res}_preview.png")
    bmp24 = mt.to_bmp24(icon, (24, 24))
    bmp75 = mt.to_bmp24(icon, (75, 100))
    bmp24.save(PREVIEW / f"{res}_24.png")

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

    p = FREERO / "data" / "texture" / UI["desktop"] / "item" / f"{res}.bmp"
    md5 = hashlib.md5(p.read_bytes()).hexdigest()
    print(f"OK {res} MD5={md5}")
    return md5


def verify() -> None:
    desk = FREERO / "data" / "texture" / UI["desktop"] / "item"
    for item_id, res, _src, fight_id in ITEMS:
        pf = desk / f"{res}.bmp"
        pb = desk / f"rift_{fight_id}.bmp"
        if not pf.is_file():
            raise SystemExit(f"FAIL missing {pf}")
        hf = hashlib.md5(pf.read_bytes()).hexdigest()
        if pb.is_file():
            hb = hashlib.md5(pb.read_bytes()).hexdigest()
            status = "DIFF OK" if hf != hb else "SAME BAD"
            print(f"COMPARE {res} vs rift_{fight_id}: {status}")
            if hf == hb:
                raise SystemExit(f"FAIL: {res} same as fighting spirit rift_{fight_id}")
    # 六件互不相同
    md5s = []
    for item_id, res, _src, _fight in ITEMS:
        md5s.append(hashlib.md5((desk / f"{res}.bmp").read_bytes()).hexdigest())
    if len(set(md5s)) != len(md5s):
        raise SystemExit("FAIL: duplicate MD5 among forbid_39161-66")


def main() -> None:
    md5s = {}
    for item_id, res, src, _fight in ITEMS:
        md5s[res] = deploy_item(item_id, res, src)
    verify()
    print("ALL DONE", md5s)


if __name__ == "__main__":
    main()
