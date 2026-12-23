# -*- coding: utf-8 -*-
"""從 S__97484825.jpg 產出 39082 第一公會服飾圖示／掉落，並寫入自由仙境＋patch。"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_custom_item_icons import ITEM, UI  # noqa: E402

RES = "rift_39082"
SRC = Path(r"C:\Users\adi\Desktop\S__97484825.jpg")
ROOTS = [
    Path(r"C:\Users\adi\Desktop\自由仙境"),
    Path(r"C:\xampp\htdocs\patch"),
]
MAGENTA = (255, 0, 255)


def to_bmp24(im: Image.Image, size: tuple[int, int]) -> Image.Image:
    im = im.convert("RGBA")
    # 近似去白邊：近白變透明再鋪洋紅
    pixels = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = pixels[x, y]
            if a < 32 or (r > 245 and g > 245 and b > 245):
                pixels[x, y] = (*MAGENTA, 255)
            else:
                pixels[x, y] = (r, g, b, 255)
    # 貼到洋紅底再縮放
    canvas = Image.new("RGB", im.size, MAGENTA)
    canvas.paste(im.convert("RGB"), mask=None)
    # 用 RGBA paste
    base = Image.new("RGBA", im.size, (*MAGENTA, 255))
    base.paste(im, (0, 0), im)
    out = Image.new("RGB", size, MAGENTA)
    # 等比縮放置中
    im2 = base.convert("RGBA")
    im2.thumbnail(size, Image.Resampling.LANCZOS)
    # 透明→洋紅
    bg = Image.new("RGBA", im2.size, (*MAGENTA, 255))
    composed = Image.alpha_composite(bg, im2).convert("RGB")
    x = (size[0] - composed.size[0]) // 2
    y = (size[1] - composed.size[1]) // 2
    out.paste(composed, (x, y))
    return out


def write_bmp(path: Path, im: Image.Image) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, format="BMP")


def find_drop_template() -> tuple[Path, Path]:
    # 優先 patch / 自由仙境 Latin-1 아이템
    candidates = []
    for root in ROOTS:
        for folder in (ITEM["web"], ITEM["desktop"], ITEM["unicode"]):
            d = root / "data" / "sprite" / folder
            for name in ("사과", "apple"):
                spr = d / f"{name}.spr"
                act = d / f"{name}.act"
                if spr.is_file() and act.is_file():
                    return spr, act
            # any spr as fallback
            if d.is_dir():
                sprs = list(d.glob("*.spr"))
                if sprs:
                    spr = sprs[0]
                    act = spr.with_suffix(".act")
                    if act.is_file():
                        return spr, act
    # D:\rogrf
    rogrf = Path(r"D:\rogrf\data\sprite") / ITEM["web"]
    if rogrf.is_dir():
        for spr in rogrf.glob("*.spr"):
            act = spr.with_suffix(".act")
            if act.is_file():
                return spr, act
    raise FileNotFoundError("找不到可複製的掉落 spr/act")


def main() -> int:
    if not SRC.is_file():
        print("missing", SRC)
        return 1
    src = Image.open(SRC)
    # 取中央主視覺（略裁掉右側說明欄）
    w, h = src.size
    art = src.crop((int(w * 0.02), int(h * 0.05), int(w * 0.62), int(h * 0.70)))
    item_bmp = to_bmp24(art, (24, 24))
    coll_bmp = to_bmp24(art, (75, 100))

    spr_src, act_src = find_drop_template()
    print("drop template", spr_src)

    for root in ROOTS:
        for ui in (UI["unicode"], UI["desktop"], UI["web"]):
            write_bmp(root / "data" / "texture" / ui / "item" / f"{RES}.bmp", item_bmp)
            write_bmp(root / "data" / "texture" / ui / "collection" / f"{RES}.bmp", coll_bmp)
        for it in (ITEM["unicode"], ITEM["desktop"], ITEM["web"]):
            d = root / "data" / "sprite" / it
            d.mkdir(parents=True, exist_ok=True)
            shutil.copy2(spr_src, d / f"{RES}.spr")
            shutil.copy2(act_src, d / f"{RES}.act")
        print("wrote assets ->", root)

    # 工作區備份
    bak = Path(r"C:\Users\adi\Desktop\影子裝備\自製頭飾概念")
    bak.mkdir(parents=True, exist_ok=True)
    write_bmp(bak / f"{RES}_item.bmp", item_bmp)
    write_bmp(bak / f"{RES}_collection.bmp", coll_bmp)
    print("done", RES)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
