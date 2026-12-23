# -*- coding: utf-8 -*-
"""
一鍵生成 6 大進階職業專屬旗艦套裝（36 件自創影子裝備）＋鳥狩三件套數值平衡。
涵蓋：
1. 36 件裝備圖示（24x24 BMP、75x100 BMP）與三套編碼資料夾路徑（韓文、繁中Win950、網頁Latin-1）
2. 掉落 SPR / ACT 自動複製部署至三套資料夾
3. 安全注入客戶端 System/iteminfo_sak.lub（Latin-1 / CP950 模式）
4. 服務端 db/import/item_db.yml 與 db/import-tmpl/item_db.yml（單一 BOM）
5. 服務端 db/import/item_combos.yml 與 db/import-tmpl/item_combos.yml（6 套 combo 效果＋鳥狩平衡）
6. 服務端 db/import/barters.yml（套裝兌換員 200 碎片）
7. 隨機套裝箱 39253 獎池更新
"""
import os
import sys
import shutil
import struct
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_custom_item_icons import UI, ITEM, ROOTS
import make_money_taste_set_39100 as mt

FREERO = ROOTS["freero"]
PATCH = ROOTS["patch"]
BASE_DIR = Path(__file__).resolve().parents[1]

# 6 套定義
SETS = [
    {
        "key": "holy",
        "name_prefix": "聖盾鎮壓",
        "jobs": ["Crusader", "Knight", "Swordman"],
        "color_main": (230, 190, 40),       # 神聖金
        "color_accent": (255, 240, 150),
        "color_dark": (150, 110, 10),
        "desc_theme": "聖殿十字軍專用神聖防衛與連續盾擊套裝。",
        "ids": list(range(39404, 39410)),
        "aegis_base": "Holy_Shield_Crush",
        "res_base": "holy_39404",
        "items": [
            ("戰錘", "Weapon", "Shadow_Weapon", "bonus bBaseAtk,25; bonus bHit,10;"),
            ("鎧甲", "Armor", "Shadow_Armor", "bonus bDef,10; bonus bMaxHPrate,5;"),
            ("神盾", "Shield", "Shadow_Shield", "bonus bDef,15; bonus2 bSubRace,RC_Boss,5;"),
            ("戰靴", "Shoes", "Shadow_Shoes", "bonus bMaxHPrate,5; bonus bSpeedRate,5;"),
            ("耳環", "Earring", "Shadow_Right_Accessory", "bonus bVit,2; bonus bInt,1;"),
            ("戒指", "Ring", "Shadow_Left_Accessory", "bonus bVit,2; bonus bSPRegenRate,8;")
        ],
        "combos": [
            (2, 'bonus2 bSkillAtk,"PA_SHIELDCHAIN",25;'),
            (4, 'bonus2 bSkillAtk,"PA_SHIELDCHAIN",35; bonus2 bSkillAtk,"FR_HOLY_HAMMER",30; bonus2 bIgnoreDefRaceRate,RC_All,20;'),
            (6, 'bonus2 bSkillAtk,"PA_SHIELDCHAIN",40; bonus2 bSkillAtk,"FR_HOLY_HAMMER",50; bonus2 bSubRace,RC_All,8; bonus bShortWeaponDamageReturn,10;')
        ]
    },
    {
        "key": "chi",
        "name_prefix": "鬥氣破山",
        "jobs": ["Monk", "Priest", "Acolyte"],
        "color_main": (235, 120, 20),       # 鬥氣澄橘
        "color_accent": (255, 200, 100),
        "color_dark": (140, 60, 5),
        "desc_theme": "武術宗師專用連擊聚氣與光明波套裝。",
        "ids": list(range(39410, 39416)),
        "aegis_base": "Spirit_Mountain",
        "res_base": "chi_39410",
        "items": [
            ("拳套", "Weapon", "Shadow_Weapon", "bonus bBaseAtk,30; bonus bAspdRate,5;"),
            ("斗服", "Armor", "Shadow_Armor", "bonus bMaxSPrate,5; bonus bMaxHPrate,5;"),
            ("腕甲", "Shield", "Shadow_Shield", "bonus bDef,8; bonus bHit,10;"),
            ("步靴", "Shoes", "Shadow_Shoes", "bonus bMaxSPrate,5; bonus bSpeedRate,5;"),
            ("耳環", "Earring", "Shadow_Right_Accessory", "bonus bStr,2; bonus bAgi,2;"),
            ("戒指", "Ring", "Shadow_Left_Accessory", "bonus bStr,2; bonus bSPRegenRate,10;")
        ],
        "combos": [
            (2, 'bonus2 bSkillAtk,"FR_WAVE_OF_LIGHT",30; bonus bAspdRate,5;'),
            (4, 'bonus2 bSkillAtk,"FR_WAVE_OF_LIGHT",40; bonus2 bSkillAtk,"MO_TRIPLEATTACK",50; bonus bShortAtkRate,10;'),
            (6, 'bonus2 bSkillAtk,"FR_WAVE_OF_LIGHT",50; bonus2 bSkillAtk,"MO_CHAINCOMBO",40; bonus2 bSkillAtk,"MO_COMBOFINISH",40; bonus2 bIgnoreDefRaceRate,RC_All,25;')
        ]
    },
    {
        "key": "bio",
        "name_prefix": "生化共鳴",
        "jobs": ["Alchemist", "Blacksmith", "Merchant"],
        "color_main": (40, 190, 80),        # 翡翠毒翠
        "color_accent": (140, 255, 160),
        "color_dark": (10, 100, 35),
        "desc_theme": "創造者專用生化藥劑與人偶召喚共鳴套裝。",
        "ids": list(range(39416, 39422)),
        "aegis_base": "Bio_Resonance",
        "res_base": "bio_39416",
        "items": [
            ("短刃", "Weapon", "Shadow_Weapon", "bonus bBaseAtk,25; bonus bMatk,25;"),
            ("防護袍", "Armor", "Shadow_Armor", "bonus bDef,8; bonus bMaxHPrate,8;"),
            ("燒瓶盾", "Shield", "Shadow_Shield", "bonus bDef,10; bonus bMdef,5;"),
            ("輕靴", "Shoes", "Shadow_Shoes", "bonus bMaxHPrate,5; bonus bMaxSPrate,5;"),
            ("耳環", "Earring", "Shadow_Right_Accessory", "bonus bInt,2; bonus bDex,2;"),
            ("戒指", "Ring", "Shadow_Left_Accessory", "bonus bInt,2; bonus bSPRegenRate,10;")
        ],
        "combos": [
            (2, 'bonus2 bSkillAtk,"CR_ACIDDEMONSTRATION",15; bonus bMatkRate,5;'),
            (4, 'bonus2 bSkillAtk,"CR_ACIDDEMONSTRATION",20; bonus2 bSkillAtk,"FR_SUMMON_ART",30; bonus bVariableCastrate,-10;'),
            (6, 'bonus2 bSkillAtk,"CR_ACIDDEMONSTRATION",25; bonus2 bSkillHeal,"AM_POTIONRESEARCH",30; bonus2 bSubRace,RC_All,6; bonus2 bIgnoreMdefRaceRate,RC_All,20;')
        ]
    },
    {
        "key": "surge",
        "name_prefix": "元素狂湧",
        "jobs": ["Sage", "Wizard", "Mage"],
        "color_main": (20, 160, 230),       # 奧術水藍
        "color_accent": (150, 225, 255),
        "color_dark": (10, 75, 140),
        "desc_theme": "智者專用自動念咒與元素共鳴魔導劍士套裝。",
        "ids": list(range(39422, 39428)),
        "aegis_base": "Elemental_Surge",
        "res_base": "surge_39422",
        "items": [
            ("魔導劍", "Weapon", "Shadow_Weapon", "bonus bBaseAtk,25; bonus bMatk,25; bonus bAspdRate,5;"),
            ("魔導袍", "Armor", "Shadow_Armor", "bonus bDef,6; bonus bMdef,8;"),
            ("法典盾", "Shield", "Shadow_Shield", "bonus bDef,10; bonus bMdef,5;"),
            ("法靴", "Shoes", "Shadow_Shoes", "bonus bMaxSPrate,8; bonus bSpeedRate,5;"),
            ("耳環", "Earring", "Shadow_Right_Accessory", "bonus bInt,3; bonus bAgi,2;"),
            ("戒指", "Ring", "Shadow_Left_Accessory", "bonus bInt,3; bonus bSPRegenRate,12;")
        ],
        "combos": [
            (2, 'bonus2 bSkillAtk,"FR_ELEMENTAL_ORB",30; bonus bAspdRate,5;'),
            (4, 'bonus2 bSkillAtk,"FR_ELEMENTAL_ORB",40; bonus2 bAutoSpell,"MG_COLDBOLT",5,70; bonus2 bAutoSpell,"MG_FIREBOLT",5,70; bonus2 bAutoSpell,"MG_LIGHTNINGBOLT",5,70;'),
            (6, 'bonus2 bSkillAtk,"FR_ELEMENTAL_ORB",50; bonus bMatkRate,12; bonus2 bIgnoreMdefRaceRate,RC_All,25;')
        ]
    },
    {
        "key": "viper",
        "name_prefix": "毒牙瞬殺",
        "jobs": ["Assassin", "Thief"],
        "color_main": (160, 45, 215),       # 毒暗紫
        "color_accent": (220, 140, 255),
        "color_dark": (80, 15, 115),
        "desc_theme": "十字刺客專用音速暗殺與致命毒刃套裝。",
        "ids": list(range(39428, 39434)),
        "aegis_base": "Viper_Fang",
        "res_base": "viper_39428",
        "items": [
            ("利刃", "Weapon", "Shadow_Weapon", "bonus bBaseAtk,30; bonus bCritical,10;"),
            ("皮甲", "Armor", "Shadow_Armor", "bonus bFlee,15; bonus bMaxHPrate,5;"),
            ("暗刺", "Shield", "Shadow_Shield", "bonus bBaseAtk,15; bonus bHit,10;"),
            ("潛靴", "Shoes", "Shadow_Shoes", "bonus bSpeedRate,8; bonus bFlee,10;"),
            ("耳環", "Earring", "Shadow_Right_Accessory", "bonus bStr,2; bonus bLuk,3;"),
            ("戒指", "Ring", "Shadow_Left_Accessory", "bonus bStr,2; bonus bSPRegenRate,8;")
        ],
        "combos": [
            (2, 'bonus2 bSkillAtk,"AS_SONICBLOW",25; bonus2 bSkillAtk,"FR_ASSASSINATE",30;'),
            (4, 'bonus2 bSkillAtk,"AS_SONICBLOW",35; bonus2 bSkillAtk,"FR_ASSASSINATE",40; bonus bCritAtkRate,15;'),
            (6, 'bonus2 bSkillAtk,"AS_SONICBLOW",40; bonus2 bSkillAtk,"FR_ASSASSINATE",50; bonus2 bIgnoreDefRaceRate,RC_All,25; bonus bShortAtkRate,10;')
        ]
    },
    {
        "key": "lion",
        "name_prefix": "血獅狂刃",
        "jobs": ["Knight", "Crusader", "Swordman"],
        "color_main": (210, 30, 30),        # 狂暴鮮血紅
        "color_accent": (255, 120, 120),
        "color_dark": (110, 10, 10),
        "desc_theme": "騎士領主專用雙手狂戰與旋風斬嗜血套裝。",
        "ids": list(range(39434, 39440)),
        "aegis_base": "Blood_Lion",
        "res_base": "lion_39434",
        "items": [
            ("大劍", "Weapon", "Shadow_Weapon", "bonus bBaseAtk,35; bonus bAspdRate,5;"),
            ("重鎧", "Armor", "Shadow_Armor", "bonus bDef,12; bonus bMaxHPrate,8;"),
            ("護腕", "Shield", "Shadow_Shield", "bonus bBaseAtk,15; bonus bDef,8;"),
            ("戰靴", "Shoes", "Shadow_Shoes", "bonus bMaxHPrate,5; bonus bSpeedRate,5;"),
            ("耳環", "Earring", "Shadow_Right_Accessory", "bonus bStr,3; bonus bVit,2;"),
            ("戒指", "Ring", "Shadow_Left_Accessory", "bonus bStr,3; bonus bSPRegenRate,8;")
        ],
        "combos": [
            (2, 'bonus2 bSkillAtk,"FR_WHIRLWIND_SLASH",35; bonus bAspdRate,5;'),
            (4, 'bonus2 bSkillAtk,"FR_WHIRLWIND_SLASH",45; bonus2 bSkillAtk,"KN_BOWLINGBASH",30; bonus bShortAtkRate,12;'),
            (6, 'bonus2 bSkillAtk,"FR_WHIRLWIND_SLASH",50; bonus2 bIgnoreDefRaceRate,RC_All,25; bonus2 bHpDrainRate,50,5;')
        ]
    }
]

def T_factory():
    big5 = __import__("codecs").lookup("cp950")
    def T(s: str) -> str:
        return big5.encode(s)[0].decode("latin-1")
    return T

def draw_item_icon(slot_idx: int, color_main, color_accent, color_dark) -> Image.Image:
    """繪製 24x24 像素材質圖示，洋紅 (255,0,255) 底"""
    im = Image.new("RGBA", (24, 24), (255, 0, 255, 255))
    draw = ImageDraw.Draw(im)

    # 依部位繪製辨識輪廓
    if slot_idx == 0: # 武器 (劍/刃)
        draw.polygon([(4, 19), (6, 20), (19, 7), (17, 5)], fill=color_dark)
        draw.polygon([(6, 17), (7, 18), (18, 7), (17, 6)], fill=color_main)
        draw.line([(8, 15), (16, 7)], fill=color_accent, width=1)
        draw.line([(3, 17), (7, 21)], fill=(70, 70, 70), width=2) # 握柄
    elif slot_idx == 1: # 鎧甲 (胸甲)
        draw.polygon([(6, 5), (17, 5), (19, 12), (16, 19), (7, 19), (4, 12)], fill=color_dark)
        draw.polygon([(7, 7), (16, 7), (17, 12), (15, 17), (8, 17), (6, 12)], fill=color_main)
        draw.rectangle([(10, 9), (13, 14)], fill=color_accent)
    elif slot_idx == 2: # 盾牌 / 護腕
        draw.polygon([(5, 5), (18, 5), (19, 12), (12, 20), (4, 12)], fill=color_dark)
        draw.polygon([(7, 7), (16, 7), (17, 12), (12, 18), (6, 12)], fill=color_main)
        draw.line([(12, 8), (12, 16)], fill=color_accent, width=2)
        draw.line([(8, 11), (15, 11)], fill=color_accent, width=2)
    elif slot_idx == 3: # 靴子
        draw.polygon([(6, 5), (12, 5), (12, 13), (17, 15), (17, 19), (5, 19)], fill=color_dark)
        draw.polygon([(7, 7), (11, 7), (11, 14), (16, 16), (16, 18), (6, 18)], fill=color_main)
        draw.rectangle([(8, 9), (10, 11)], fill=color_accent)
    elif slot_idx == 4: # 耳環 (水滴/晶石)
        draw.ellipse([(9, 3), (14, 8)], outline=(200, 200, 200), width=1)
        draw.polygon([(11, 8), (15, 13), (11, 19), (8, 13)], fill=color_dark)
        draw.polygon([(11, 9), (14, 13), (11, 18), (9, 13)], fill=color_main)
        draw.point([(11, 12), (12, 13)], fill=color_accent)
    else: # 戒指 (指環)
        draw.ellipse([(6, 6), (17, 17)], fill=color_dark)
        draw.ellipse([(8, 8), (15, 15)], fill=(255, 0, 255, 255))
        draw.arc([(6, 6), (17, 17)], 180, 360, fill=color_main, width=2)
        draw.rectangle([(10, 4), (13, 7)], fill=color_accent)

    return im

def build_collection_bmp(icon24: Image.Image) -> Image.Image:
    """由 24x24 擴展繪製 75x100 說明大圖卡面"""
    bg = Image.new("RGB", (75, 100), (28, 28, 35))
    draw = ImageDraw.Draw(bg)
    draw.rectangle([(2, 2), (72, 97)], outline=(60, 60, 75), width=1)
    draw.rectangle([(4, 4), (70, 95)], outline=(45, 45, 55), width=1)

    # 放大 icon (40x40) 置中
    scaled = icon24.resize((40, 40), Image.NEAREST)
    px = scaled.load()
    for y in range(40):
        for x in range(40):
            r, g, b, a = px[x, y]
            if mt.near_magenta(r, g, b):
                continue
            bg.putpixel((17 + x, 30 + y), (r, g, b))
    return bg

def main():
    print("=== 開始生成 6 大進階職業專屬套裝資產 ===")
    tpl_spr, tpl_act = mt.find_drop_template()
    T = T_factory()

    # 1. 生成圖示與 SPR/ACT
    ui_dirs = [UI["unicode"], UI["desktop"], UI["web"]]
    item_dirs = [ITEM["unicode"], ITEM["desktop"], ITEM["web"]]

    all_roots = [FREERO]
    if PATCH.is_dir():
        all_roots.append(PATCH)

    for s in SETS:
        for idx, (slot_name, item_kind, loc, script) in enumerate(s["items"]):
            item_id = s["ids"][idx]
            res = f"{s['key']}_{item_id}"
            icon = draw_item_icon(idx, s["color_main"], s["color_accent"], s["color_dark"])
            bmp24 = mt.to_bmp24(icon, (24, 24))
            bmp75 = build_collection_bmp(icon)

            # 部署至各端
            for root in all_roots:
                for ui in ui_dirs:
                    mt.write_bmp(root / "data" / "texture" / ui / "item" / f"{res}.bmp", bmp24)
                    mt.write_bmp(root / "data" / "texture" / ui / "collection" / f"{res}.bmp", bmp75)
                for itm in item_dirs:
                    spr_p = root / "data" / "sprite" / itm / f"{res}.spr"
                    act_p = root / "data" / "sprite" / itm / f"{res}.act"
                    mt.write_simple_drop_spr(spr_p, icon)
                    shutil.copy2(tpl_act, act_p)
            print(f"[{item_id}] {s['name_prefix']}{slot_name} ({res}) 圖示與 Sprite 部署完成")

    # 2. 注入 iteminfo_sak.lub
    iteminfo_path = FREERO / "System" / "iteminfo_sak.lub"
    raw_lub = iteminfo_path.read_bytes()
    bak_lub = iteminfo_path.with_suffix(".lub.bak_class_sets")
    if not bak_lub.exists():
        bak_lub.write_bytes(raw_lub)
    latin1_lub = raw_lub.decode("latin-1")

    # 定位插入點：function add_homepage 前
    anchor = "function add_homepage(v)"
    insert_pos = latin1_lub.find(anchor)
    if insert_pos < 0:
        raise SystemExit("iteminfo_sak.lub 找不到插入點！")

    # 回退到 table 結尾 }\r\n 之前
    table_end_idx = latin1_lub.rfind("}\r\n", 0, insert_pos)
    if table_end_idx < 0:
        table_end_idx = latin1_lub.rfind("}\n", 0, insert_pos)

    new_lub_blocks = []
    for s in SETS:
        jobs_str = "、".join(s["jobs"])
        for idx, (slot_name, item_kind, loc, script) in enumerate(s["items"]):
            item_id = s["ids"][idx]
            res = f"{s['key']}_{item_id}"
            full_name = f"{s['name_prefix']}{slot_name}"

            desc_lines = [
                f"{full_name}。",
                f"{s['desc_theme']}",
                "裝備於影子裝備欄位。",
                f"系列: 影子裝備",
                f"重量: 0",
                f"要求等級: 40",
                f"裝備職業: {jobs_str}"
            ]
            desc_joined = ",\n\t\t".join(f'"{T(line)}"' for line in desc_lines)
            block = (
                f"\t[{item_id}] = {{\n"
                f'\t\tunidentifiedDisplayName = "{T(full_name)}",\n'
                f'\t\tunidentifiedResourceName = "{res}",\n'
                f"\t\tunidentifiedDescriptionName = {{\n"
                f'\t\t\t"{T("可以鑑定獲得詳細資訊。")}"\n'
                f"\t\t}},\n"
                f'\t\tidentifiedDisplayName = "{T(full_name)}",\n'
                f'\t\tidentifiedResourceName = "{res}",\n'
                f"\t\tidentifiedDescriptionName = {{\n"
                f"\t\t\t{desc_joined}\n"
                f"\t\t}},\n"
                f"\t\tslotCount = 0,\n"
                f"\t\tClassNum = 0,\n"
                f"\t\tcostume = false\n"
                f"\t}},\n"
            )
            new_lub_blocks.append(block)

    all_blocks_str = "".join(new_lub_blocks)
    updated_latin1_lub = latin1_lub[:table_end_idx] + all_blocks_str + latin1_lub[table_end_idx:]
    iteminfo_path.write_bytes(updated_latin1_lub.encode("latin-1"))
    print("iteminfo_sak.lub 36 筆資料安全注入成功！")

    # 3. 更新 item_db.yml 與 import-tmpl
    yaml_entries = []
    for s in SETS:
        for idx, (slot_name, item_kind, loc, script) in enumerate(s["items"]):
            item_id = s["ids"][idx]
            full_name = f"{s['name_prefix']}{slot_name}"
            aegis = f"{s['aegis_base']}_{item_kind}"
            jobs_yaml = "\n".join(f"      {j}: true" for j in s["jobs"])
            entry = f"""  - Id: {item_id}
    AegisName: {aegis}
    Name: {full_name}
    Type: Shadowgear
    Buy: 0
    Sell: 0
    Weight: 0
    Jobs:
{jobs_yaml}
    Classes:
      All: true
    Locations:
      {loc}: true
    ArmorLevel: 1
    EquipLevelMin: 40
    Refineable: false
    Trade:
      NoSell: true
    Script: |
      {script}"""
            yaml_entries.append(entry)

    all_yaml_str = "\n" + "\n".join(yaml_entries) + "\n"

    for yml_rel in ["db/import/item_db.yml", "db/import-tmpl/item_db.yml"]:
        p = BASE_DIR / yml_rel
        if p.exists():
            content = p.read_bytes()
            if f"Id: {SETS[0]['ids'][0]}".encode("utf-8") not in content:
                p.write_bytes(content + all_yaml_str.encode("utf-8"))
                print(f"{yml_rel} 追加 36 件套裝裝備成功")

    # 4. 更新 item_combos.yml (含 6 新套 combo + 鳥狩套裝數值平衡)
    combo_entries = []
    for s in SETS:
        combo_name = f"{s['name_prefix']}套裝"
        id_list_str = ",".join(str(i) for i in s["ids"])
        c_block = f"""
  # {combo_name}（進階職業專屬旗艦套裝）
  - Combos:
      - Combo:
          - {s['aegis_base']}_{s['items'][0][1]}
          - {s['aegis_base']}_{s['items'][1][1]}
    Script: |
      .@c = isequippedcnt({id_list_str});
      if (.@c >= 2) {{
        {s['combos'][0][1]}
      }}
      if (.@c >= 4) {{
        {s['combos'][1][1]}
      }}
      if (.@c >= 6) {{
        {s['combos'][2][1]}
      }}"""
        combo_entries.append(c_block)

    all_combos_str = "\n".join(combo_entries) + "\n"

    for combo_rel in ["db/import/item_combos.yml", "db/import-tmpl/item_combos.yml"]:
        cp = BASE_DIR / combo_rel
        if cp.exists():
            c_text = cp.read_text(encoding="utf-8")

            # 鳥狩數值微調（防破壞平衡）：100->30, 200->50
            c_text = c_text.replace('bonus2 bSkillAtk,"HT_BLITZBEAT",100;', 'bonus2 bSkillAtk,"HT_BLITZBEAT",30;')
            c_text = c_text.replace('bonus2 bSkillAtk,"HT_BLITZBEAT",200;', 'bonus2 bSkillAtk,"HT_BLITZBEAT",50;')

            if SETS[0]["name_prefix"] not in c_text:
                c_text = c_text + all_combos_str
            cp.write_text(c_text, encoding="utf-8")
            print(f"{combo_rel} 套裝 Combo 效果與鳥狩平衡已更新")

    # 同步微調 item_db.yml 中 Falconer_Claw 的鋼爪係數（*10 -> *4）
    for yml_rel in ["db/import/item_db.yml", "db/import-tmpl/item_db.yml"]:
        p = BASE_DIR / yml_rel
        if p.exists():
            y_text = p.read_text(encoding="utf-8")
            if 'getskilllv("HT_STEELCROW")*10' in y_text:
                y_text = y_text.replace('getskilllv("HT_STEELCROW")*10', 'getskilllv("HT_STEELCROW")*4')
                p.write_text(y_text, encoding="utf-8")
                print(f"{yml_rel} 鳥狩鉤爪單件係數調整為 Lv*4")

    # 5. 更新 barters.yml（加入套裝碎片 200 兌換項）
    barter_p = BASE_DIR / "db/import/barters.yml"
    if barter_p.exists():
        b_text = barter_p.read_text(encoding="utf-8")
        new_barter_items = []
        for s in SETS:
            for idx, (slot_name, item_kind, loc, script) in enumerate(s["items"]):
                item_id = s["ids"][idx]
                aegis = f"{s['aegis_base']}_{item_kind}"
                if f"Name: {aegis}" not in b_text:
                    new_barter_items.append(f"""      - Index: {item_id - 39404 + 43}
        Item:
          Name: {aegis}
          Amount: 1
        Requirements:
          - Name: Suit_Fragment
            Amount: 200""")
        if new_barter_items:
            b_text = b_text + "\n" + "\n".join(new_barter_items) + "\n"
            barter_p.write_text(b_text, encoding="utf-8")
            print("db/import/barters.yml 追加 36 件套裝兌換項完成")

    # 6. 更新隨機套裝箱 39253 陣列
    all_new_ids_str = ",".join(str(i) for s in SETS for i in s["ids"])
    for yml_rel in ["db/import/item_db.yml", "db/import-tmpl/item_db.yml"]:
        p = BASE_DIR / yml_rel
        if p.exists():
            y_text = p.read_text(encoding="utf-8")
            # 找到 39253 的 setarray .@suit
            pos_box = y_text.find("Id: 39253")
            if pos_box != -1:
                pos_arr = y_text.find("setarray .@suit[0],", pos_box)
                if pos_arr != -1:
                    end_arr = y_text.find(";", pos_arr)
                    curr_arr = y_text[pos_arr:end_arr]
                    if str(SETS[0]["ids"][0]) not in curr_arr:
                        updated_arr = curr_arr + "," + all_new_ids_str
                        y_text = y_text[:pos_arr] + updated_arr + y_text[end_arr:]
                        p.write_text(y_text, encoding="utf-8")
                        print(f"{yml_rel} 39253 隨機套裝箱獎池已擴充至 78 件")

    print("\n[OK] 全部 6 大進階職業專屬套裝（共 36 件）已完整生成並就緒！")

if __name__ == "__main__":
    main()
