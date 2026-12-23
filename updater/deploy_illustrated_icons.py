# -*- coding: utf-8 -*-
"""
將 6 套職業專屬原畫圖集精準裁切、去背並生成 24x24 背包圖與 75x100 說明大圖。
覆蓋寫入本機「自由仙境」與「xampp/htdocs/patch」的三套編碼資料夾路徑。
"""
import os
import shutil
from pathlib import Path
from PIL import Image, ImageFilter, ImageEnhance

ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(r"C:\Users\adi\.cursor\projects\c-Users-adi-Desktop-Pandas-1-2-4\assets")
FREERO = Path(r"C:\Users\adi\Desktop\自由仙境")
PATCH = Path(r"C:\xampp\htdocs\patch")

import sys
sys.path.insert(0, str(ROOT / "updater"))
from check_custom_item_icons import UI

SOURCE_SHEETS = [
    {
        "key": "holy",
        "archive_name": "holy_shield_icons_sheet.png",
        "src_path": Path(r"C:\Users\adi\.gemini\antigravity\brain\9b81a485-2872-4360-a0bd-888ee4e252a0\holy_shield_crush_icons_1792200189664.jpg"),
        "ids": list(range(39404, 39410))
    },
    {
        "key": "chi",
        "archive_name": "spirit_mountain_icons_sheet.png",
        "src_path": Path(r"C:\Users\adi\.gemini\antigravity\brain\9b81a485-2872-4360-a0bd-888ee4e252a0\spirit_mountain_set_icons_1792200190320.jpg"),
        "ids": list(range(39410, 39416))
    },
    {
        "key": "bio",
        "archive_name": "bio_resonance_icons_sheet.png",
        "src_path": Path(r"C:\Users\adi\.gemini\antigravity\brain\9b81a485-2872-4360-a0bd-888ee4e252a0\bio_resonance_shadow_set_icons_1792200194429.jpg"),
        "ids": list(range(39416, 39422))
    },
    {
        "key": "surge",
        "archive_name": "elemental_surge_icons_sheet.png",
        "src_path": Path(r"C:\Users\adi\.gemini\antigravity\brain\9b81a485-2872-4360-a0bd-888ee4e252a0\elemental_surge_shadow_set_notext_1792200211567.jpg"),
        "ids": list(range(39422, 39428))
    },
    {
        "key": "viper",
        "archive_name": "viper_fang_icons_sheet.png",
        "src_path": Path(r"C:\Users\adi\.gemini\antigravity\brain\9b81a485-2872-4360-a0bd-888ee4e252a0\viper_fang_shadow_set_icons_1792200192049.jpg"),
        "ids": list(range(39428, 39434))
    },
    {
        "key": "lion",
        "archive_name": "blood_lion_icons_sheet.png",
        "src_path": Path(r"C:\Users\adi\.gemini\antigravity\brain\9b81a485-2872-4360-a0bd-888ee4e252a0\blood_lion_shadow_set_icons_1792200191521.jpg"),
        "ids": list(range(39434, 39440))
    }
]

def is_magenta_bg(r, g, b):
    # Magenta has high R and B, low G, and R ~= B
    return (g < 85) and (abs(r - b) < 65) and (r > 80 and b > 80)

def crop_item(cell_im: Image.Image) -> Image.Image:
    """去除洋紅底並裁切出物品本體"""
    im = cell_im.convert("RGBA")
    w, h = im.size
    px = im.load()
    for y in range(h):
        for x in range(w):
            r, g, b, _a = px[x, y]
            if is_magenta_bg(r, g, b):
                px[x, y] = (0, 0, 0, 0)

    bbox = im.getbbox()
    if bbox:
        # 預留 2 像素邊界
        x0, y0, x1, y1 = bbox
        x0 = max(0, x0 - 2)
        y0 = max(0, y0 - 2)
        x1 = min(w, x1 + 2)
        y1 = min(h, y1 + 2)
        return im.crop((x0, y0, x1, y1))
    return im

def to_bmp24_icon(item_rgba: Image.Image) -> Image.Image:
    """縮放為 24x24，置於 #FF00FF 洋紅底上"""
    # 等比縮放適應 22x22 以內
    iw, ih = item_rgba.size
    scale = min(22.0 / iw, 22.0 / ih)
    nw = max(1, int(round(iw * scale)))
    nh = max(1, int(round(ih * scale)))
    scaled = item_rgba.resize((nw, nh), Image.LANCZOS)

    # 輕微銳化提升像素邊緣清晰度
    enhancer = ImageEnhance.Sharpness(scaled)
    scaled = enhancer.enhance(1.4)

    # 置於 24x24 洋紅底 (255, 0, 255)
    bg = Image.new("RGBA", (24, 24), (255, 0, 255, 255))
    x_offset = (24 - nw) // 2
    y_offset = (24 - nh) // 2
    bg.paste(scaled, (x_offset, y_offset), scaled)
    return bg.convert("RGB")

def to_bmp75_collection(item_rgba: Image.Image) -> Image.Image:
    """生成 75x100 說明大圖卡面"""
    bg = Image.new("RGB", (75, 100), (22, 22, 28))
    # 邊框線
    from PIL import ImageDraw
    draw = ImageDraw.Draw(bg)
    draw.rectangle([(2, 2), (72, 97)], outline=(65, 65, 80), width=1)
    draw.rectangle([(4, 4), (70, 95)], outline=(40, 40, 50), width=1)

    # 等比縮放適應 56x56
    iw, ih = item_rgba.size
    scale = min(56.0 / iw, 56.0 / ih)
    nw = max(1, int(round(iw * scale)))
    nh = max(1, int(round(ih * scale)))
    scaled = item_rgba.resize((nw, nh), Image.LANCZOS)

    x_offset = (75 - nw) // 2
    y_offset = 20 + (56 - nh) // 2
    bg.paste(scaled.convert("RGB"), (x_offset, y_offset), scaled)
    return bg

def main():
    print("=== 開始裁切並部署 6 大職業高精度原畫圖集 ===")
    ASSETS.mkdir(parents=True, exist_ok=True)

    ui_dirs = [UI["unicode"], UI["desktop"], UI["web"]]
    roots = [FREERO]
    if PATCH.is_dir():
        roots.append(PATCH)

    for set_info in SOURCE_SHEETS:
        key = set_info["key"]
        src = set_info["src_path"]
        arch = ASSETS / set_info["archive_name"]

        # 歸檔至 assets
        if src.is_file() and not arch.is_file():
            shutil.copy2(src, arch)

        sheet_im = Image.open(src).convert("RGB")
        sw, sh = sheet_im.size
        cw, ch = sw // 3, sh // 2

        print(f"\n--- 處理 {key} 套裝原圖 ({sw}x{sh}) ---")
        item_idx = 0
        for row in range(2):
            for col in range(3):
                item_id = set_info["ids"][item_idx]
                res_name = f"{key}_{item_id}"

                # 略微內縮 10px 避開邊界黑邊/暗角
                x0 = col * cw + 10
                y0 = row * ch + 10
                x1 = (col + 1) * cw - 10
                y1 = (row + 1) * ch - 10

                cell_crop = sheet_im.crop((x0, y0, x1, y1))
                item_rgba = crop_item(cell_crop)

                bmp24 = to_bmp24_icon(item_rgba)
                bmp75 = to_bmp75_collection(item_rgba)

                # 寫入所有資料夾
                for r in roots:
                    for u in ui_dirs:
                        item_p = r / "data" / "texture" / u / "item" / f"{res_name}.bmp"
                        coll_p = r / "data" / "texture" / u / "collection" / f"{res_name}.bmp"
                        item_p.parent.mkdir(parents=True, exist_ok=True)
                        coll_p.parent.mkdir(parents=True, exist_ok=True)
                        bmp24.save(item_p, format="BMP")
                        bmp75.save(coll_p, format="BMP")

                print(f"[{item_id}] {res_name} (原畫剪裁 bbox={item_rgba.size}) -> 24x24 & 75x100 部署成功！")
                item_idx += 1

    print("\n[OK] 全部 36 張高精度原畫裝備圖示已完美替換並覆蓋就緒！")

if __name__ == "__main__":
    main()
