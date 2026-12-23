# -*- coding: utf-8 -*-
import os
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance

os.makedirs('tools/out_icons', exist_ok=True)

# Sources
img_kill_mode_item = Image.open(r'C:\Users\adi\.gemini\antigravity\brain\ffdb7e6d-8bd3-4c4c-9183-2c7936ef6b87\kill_mode_elixir_icon_1793292302798.jpg')
img_kill_guard_item = Image.open(r'C:\Users\adi\.gemini\antigravity\brain\ffdb7e6d-8bd3-4c4c-9183-2c7936ef6b87\kill_guard_elixir_icon_1793292307269.jpg')
img_kill_mode_buff = Image.open(r'C:\Users\adi\.gemini\antigravity\brain\ffdb7e6d-8bd3-4c4c-9183-2c7936ef6b87\kill_mode_buff_icon_1793292312081.jpg')
img_kill_guard_buff = Image.open(r'C:\Users\adi\.gemini\antigravity\brain\ffdb7e6d-8bd3-4c4c-9183-2c7936ef6b87\kill_guard_icon_1793292314908.jpg')

# 1. Helper: extract alpha mask from dark background
def extract_foreground(img, bg_threshold=28, smooth=2):
    arr = np.array(img, dtype=float)
    # Estimate background from corners
    corners = np.vstack([arr[:20, :20], arr[:20, -20:], arr[-20:, :20], arr[-20:, -20:]])
    bg_color = np.median(corners.reshape(-1, 3), axis=0)
    
    diff = np.sqrt(np.sum((arr - bg_color)**2, axis=2))
    # Soft alpha
    alpha = np.clip((diff - bg_threshold) * (255.0 / 40.0), 0, 255).astype(np.uint8)
    
    alpha_img = Image.fromarray(alpha)
    if smooth > 0:
        alpha_img = alpha_img.filter(ImageFilter.GaussianBlur(smooth))
    
    rgba = img.convert('RGBA')
    rgba.putalpha(alpha_img)
    return rgba

# 2. Build Collection BMP (75x100)
def make_collection(img, frame_accent=(65, 65, 80)):
    # 75x100 base
    base = Image.new('RGB', (75, 100), (22, 22, 28))
    draw_arr = np.array(base)
    
    # Draw classic RO card frame
    # outer line y=2, x=2 to y=97, x=72
    draw_arr[2, 2:73] = frame_accent
    draw_arr[97, 2:73] = frame_accent
    draw_arr[2:98, 2] = frame_accent
    draw_arr[2:98, 72] = frame_accent
    
    # inner accent y=4, x=4
    inner_col = (int(frame_accent[0]*0.65), int(frame_accent[1]*0.65), int(frame_accent[2]*0.65))
    draw_arr[4, 4:71] = inner_col
    draw_arr[95, 4:71] = inner_col
    draw_arr[4:96, 4] = inner_col
    draw_arr[4:96, 70] = inner_col
    
    base = Image.fromarray(draw_arr)
    
    # Extract foreground
    fg = extract_foreground(img, bg_threshold=25, smooth=1.5)
    
    # Crop to content bounding box
    bbox = fg.getbbox()
    if bbox:
        fg_crop = fg.crop(bbox)
    else:
        fg_crop = fg
        
    # Scale to fit inside 62x82 (preserving aspect ratio)
    target_w, target_h = 62, 82
    fg_crop.thumbnail((target_w, target_h), Image.Resampling.LANCZOS)
    
    # Center on canvas
    pos_x = (75 - fg_crop.width) // 2
    pos_y = (100 - fg_crop.height) // 2
    
    base.paste(fg_crop, (pos_x, pos_y), fg_crop)
    return base

# 3. Build Item BMP (24x24) with magenta background (255, 0, 255)
def make_item_icon(img):
    fg = extract_foreground(img, bg_threshold=28, smooth=1.0)
    bbox = fg.getbbox()
    if bbox:
        fg_crop = fg.crop(bbox)
    else:
        fg_crop = fg
        
    # Scale to ~20x20
    fg_crop.thumbnail((20, 20), Image.Resampling.LANCZOS)
    
    # Enhance sharpness and contrast for 24x24 pixel grid
    enhancer = ImageEnhance.Sharpness(fg_crop)
    fg_crop = enhancer.enhance(1.8)
    contrast = ImageEnhance.Contrast(fg_crop)
    fg_crop = contrast.enhance(1.2)
    
    # Base 24x24 magenta
    base = Image.new('RGB', (24, 24), (255, 0, 255))
    
    pos_x = (24 - fg_crop.width) // 2
    pos_y = (24 - fg_crop.height) // 2
    
    # Add subtle 1-pixel dark outline behind the item
    fg_alpha = np.array(fg_crop.split()[3])
    mask_bool = fg_alpha > 50
    outline_img = Image.new('RGBA', (fg_crop.width + 2, fg_crop.height + 2), (0, 0, 0, 0))
    outline_arr = np.array(outline_img)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dx == 0 and dy == 0: continue
            y_s = dy + 1
            x_s = dx + 1
            outline_arr[y_s:y_s+fg_crop.height, x_s:x_s+fg_crop.width, :3] = (15, 12, 18)
            outline_arr[y_s:y_s+fg_crop.height, x_s:x_s+fg_crop.width, 3] = np.maximum(
                outline_arr[y_s:y_s+fg_crop.height, x_s:x_s+fg_crop.width, 3],
                (fg_alpha * 0.7).astype(np.uint8)
            )
    outline_img = Image.fromarray(outline_arr)
    base.paste(outline_img, (pos_x - 1, pos_y - 1), outline_img)
    
    # Paste foreground
    base.paste(fg_crop, (pos_x, pos_y), fg_crop)
    return base

# 4. Build Status TGA (32x32 RGBA)
def make_status_tga(img):
    fg = extract_foreground(img, bg_threshold=22, smooth=1.0)
    bbox = fg.getbbox()
    if bbox:
        fg_crop = fg.crop(bbox)
    else:
        fg_crop = fg
        
    # Scale to ~28x28
    fg_crop.thumbnail((28, 28), Image.Resampling.LANCZOS)
    
    enhancer = ImageEnhance.Sharpness(fg_crop)
    fg_crop = enhancer.enhance(1.6)
    contrast = ImageEnhance.Contrast(fg_crop)
    fg_crop = contrast.enhance(1.15)
    
    base = Image.new('RGBA', (32, 32), (0, 0, 0, 0))
    pos_x = (32 - fg_crop.width) // 2
    pos_y = (32 - fg_crop.height) // 2
    
    base.paste(fg_crop, (pos_x, pos_y), fg_crop)
    return base

# Generate Kill Mode Assets
col_kill_mode = make_collection(img_kill_mode_item, frame_accent=(160, 40, 50))
item_kill_mode = make_item_icon(img_kill_mode_item)
tga_kill_mode = make_status_tga(img_kill_mode_buff)

col_kill_mode.save('tools/out_icons/collection_fr_kill_mode.bmp')
item_kill_mode.save('tools/out_icons/item_fr_kill_mode.bmp')
tga_kill_mode.save('tools/out_icons/FR_KILL_MODE.tga')

# Generate Kill Guard Assets
col_kill_guard = make_collection(img_kill_guard_item, frame_accent=(70, 130, 200))
item_kill_guard = make_item_icon(img_kill_guard_item)
tga_kill_guard = make_status_tga(img_kill_guard_buff)

col_kill_guard.save('tools/out_icons/collection_fr_kill_guard.bmp')
item_kill_guard.save('tools/out_icons/item_fr_kill_guard.bmp')
tga_kill_guard.save('tools/out_icons/FR_KILL_GUARD.tga')

print('All 6 icons generated successfully into tools/out_icons!')
