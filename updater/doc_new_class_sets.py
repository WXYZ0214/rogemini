# -*- coding: utf-8 -*-
"""
同步更新 套裝.md、自創.md、record.md
記錄 6 大進階職業專屬套裝（39404～39439）與鳥狩三件套平衡。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# 1. 更新自創.md
zichuang_p = ROOT / "自創.md"
zc_text = zichuang_p.read_text(encoding="utf-8")

# 更新最大 ID
zc_text = zc_text.replace("目前用到 **39403**", "目前用到 **39439**")

# 在 39403 之後插入 36 件套裝
new_items_table = """| 39404 | 聖盾鎮壓戰錘 | Holy_Shield_Crush_Weapon | Shadowgear | 聖殿十字軍「聖盾鎮壓」六件套；Shadow_Weapon；Atk+25/Hit+10；`holy_39404` |
| 39405 | 聖盾鎮壓鎧甲 | Holy_Shield_Crush_Armor | Shadowgear | 同上；Shadow_Armor；Def+10/HP+5%；`holy_39405` |
| 39406 | 聖盾鎮壓神盾 | Holy_Shield_Crush_Shield | Shadowgear | 同上；Shadow_Shield；Def+15/Boss減傷+5%；`holy_39406` |
| 39407 | 聖盾鎮壓戰靴 | Holy_Shield_Crush_Shoes | Shadowgear | 同上；Shadow_Shoes；HP+5%/移動速度+5%；`holy_39407` |
| 39408 | 聖盾鎮壓耳環 | Holy_Shield_Crush_Earring | Shadowgear | 同上；Shadow_Right_Accessory；Vit+2/Int+1；`holy_39408` |
| 39409 | 聖盾鎮壓戒指 | Holy_Shield_Crush_Ring | Shadowgear | 同上；Shadow_Left_Accessory；Vit+2/自然回魔+8；`holy_39409` |
| 39410 | 鬥氣破山拳套 | Spirit_Mountain_Weapon | Shadowgear | 武術宗師「鬥氣破山」六件套；Shadow_Weapon；Atk+30/Aspd+5%；`chi_39410` |
| 39411 | 鬥氣破山斗服 | Spirit_Mountain_Armor | Shadowgear | 同上；Shadow_Armor；HP+5%/SP+5%；`chi_39411` |
| 39412 | 鬥氣破山腕甲 | Spirit_Mountain_Shield | Shadowgear | 同上；Shadow_Shield；Def+8/Hit+10；`chi_39412` |
| 39413 | 鬥氣破山步靴 | Spirit_Mountain_Shoes | Shadowgear | 同上；Shadow_Shoes；SP+5%/移動速度+5%；`chi_39413` |
| 39414 | 鬥氣破山耳環 | Spirit_Mountain_Earring | Shadowgear | 同上；Shadow_Right_Accessory；Str+2/Agi+2；`chi_39414` |
| 39415 | 鬥氣破山戒指 | Spirit_Mountain_Ring | Shadowgear | 同上；Shadow_Left_Accessory；Str+2/自然回魔+10；`chi_39415` |
| 39416 | 生化共鳴短刃 | Bio_Resonance_Weapon | Shadowgear | 創造者「生化共鳴」六件套；Shadow_Weapon；Atk+25/Matk+25；`bio_39416` |
| 39417 | 生化共鳴防護袍 | Bio_Resonance_Armor | Shadowgear | 同上；Shadow_Armor；Def+8/HP+8%；`bio_39417` |
| 39418 | 生化共鳴燒瓶盾 | Bio_Resonance_Shield | Shadowgear | 同上；Shadow_Shield；Def+10/Mdef+5；`bio_39418` |
| 39419 | 生化共鳴輕靴 | Bio_Resonance_Shoes | Shadowgear | 同上；Shadow_Shoes；HP+5%/SP+5%；`bio_39419` |
| 39420 | 生化共鳴耳環 | Bio_Resonance_Earring | Shadowgear | 同上；Shadow_Right_Accessory；Int+2/Dex+2；`bio_39420` |
| 39421 | 生化共鳴戒指 | Bio_Resonance_Ring | Shadowgear | 同上；Shadow_Left_Accessory；Int+2/自然回魔+10；`bio_39421` |
| 39422 | 元素狂湧魔導劍 | Elemental_Surge_Weapon | Shadowgear | 智者「元素狂湧」六件套；Shadow_Weapon；Atk+25/Matk+25/Aspd+5%；`surge_39422` |
| 39423 | 元素狂湧魔導袍 | Elemental_Surge_Armor | Shadowgear | 同上；Shadow_Armor；Def+6/Mdef+8；`surge_39423` |
| 39424 | 元素狂湧法典盾 | Elemental_Surge_Shield | Shadowgear | 同上；Shadow_Shield；Def+10/Mdef+5；`surge_39424` |
| 39425 | 元素狂湧法靴 | Elemental_Surge_Shoes | Shadowgear | 同上；Shadow_Shoes；SP+8%/移動速度+5%；`surge_39425` |
| 39426 | 元素狂湧耳環 | Elemental_Surge_Earring | Shadowgear | 同上；Shadow_Right_Accessory；Int+3/Agi+2；`surge_39426` |
| 39427 | 元素狂湧戒指 | Elemental_Surge_Ring | Shadowgear | 同上；Shadow_Left_Accessory；Int+3/自然回魔+12；`surge_39427` |
| 39428 | 毒牙瞬殺利刃 | Viper_Fang_Weapon | Shadowgear | 十字刺客「毒牙瞬殺」六件套；Shadow_Weapon；Atk+30/CRI+10；`viper_39428` |
| 39429 | 毒牙瞬殺皮甲 | Viper_Fang_Armor | Shadowgear | 同上；Shadow_Armor；Flee+15/HP+5%；`viper_39429` |
| 39430 | 毒牙瞬殺暗刺 | Viper_Fang_Shield | Shadowgear | 同上；Shadow_Shield；Atk+15/Hit+10；`viper_39430` |
| 39431 | 毒牙瞬殺潛靴 | Viper_Fang_Shoes | Shadowgear | 同上；Shadow_Shoes；移動速度+8%/Flee+10；`viper_39431` |
| 39432 | 毒牙瞬殺耳環 | Viper_Fang_Earring | Shadowgear | 同上；Shadow_Right_Accessory；Str+2/Luk+3；`viper_39432` |
| 39433 | 毒牙瞬殺戒指 | Viper_Fang_Ring | Shadowgear | 同上；Shadow_Left_Accessory；Str+2/自然回魔+8；`viper_39433` |
| 39434 | 血獅狂刃大劍 | Blood_Lion_Weapon | Shadowgear | 騎士領主「血獅狂刃」六件套；Shadow_Weapon；Atk+35/Aspd+5%；`lion_39434` |
| 39435 | 血獅狂刃重鎧 | Blood_Lion_Armor | Shadowgear | 同上；Shadow_Armor；Def+12/HP+8%；`lion_39435` |
| 39436 | 血獅狂刃護腕 | Blood_Lion_Shield | Shadowgear | 同上；Shadow_Shield；Atk+15/Def+8；`lion_39436` |
| 39437 | 血獅狂刃戰靴 | Blood_Lion_Shoes | Shadowgear | 同上；Shadow_Shoes；HP+5%/移動速度+5%；`lion_39437` |
| 39438 | 血獅狂刃耳環 | Blood_Lion_Earring | Shadowgear | 同上；Shadow_Right_Accessory；Str+3/Vit+2；`lion_39438` |
| 39439 | 血獅狂刃戒指 | Blood_Lion_Ring | Shadowgear | 同上；Shadow_Left_Accessory；Str+3/自然回魔+8；`lion_39439` |"""

target_39403 = "| 39403 | 冒險家背包 | Adventurer_Bag | Armor | Costume_Garment；View **51**（借書包紅）；`bAddMaxWeight,3000`；轉蛋 D/E/F 終極大獎 0.20%；本機 iteminfo 已寫、**未發布** |"
if target_39403 in zc_text and "39404" not in zc_text:
    zc_text = zc_text.replace(target_39403, target_39403 + "\n" + new_items_table)

# 追加變更紀錄
zc_history_row = "| 2026-10-17 | 新增 | 39404～39439 | 新增 6 大進階職業專屬旗艦影子套裝（聖盾鎮壓、鬥氣破山、生化共鳴、元素狂湧、毒牙瞬殺、血獅狂刃，共 36 件）；三套 UI/掉落圖、iteminfo_sak.lub、item_combos.yml、barters.yml、39253 隨機套裝箱已同步 |"
if "| 時間 | 動作 | 目標 | 說明 |" in zc_text and "39404～39439" not in zc_text:
    zc_text = zc_text.replace("| 時間 | 動作 | 目標 | 說明 |\n|------|------|------|------|\n", "| 時間 | 動作 | 目標 | 說明 |\n|------|------|------|------|\n" + zc_history_row + "\n")

zichuang_p.write_text(zc_text, encoding="utf-8")
print("自創.md 更新完成")

# 2. 更新套裝.md
taozhuang_p = ROOT / "套裝.md"
tz_text = taozhuang_p.read_text(encoding="utf-8")

# 更新兌換員與拆解員數量
tz_text = tz_text.replace("7 套共 42 件：金錢／嗜血／巫毒／游隼／鬥志／兄弟會／上古禁咒", "13 套共 78 件：金錢／嗜血／巫毒／游隼／鬥志／兄弟會／上古禁咒／聖盾鎮壓／鬥氣破山／生化共鳴／元素狂湧／毒牙瞬殺／血獅狂刃")
tz_text = tz_text.replace("開箱 42 件平均機率", "開箱 78 件平均機率")
tz_text = tz_text.replace("可拆＝Boss 池／兌換 **45** 件（42 自創影子＋鳥狩 3）", "可拆＝Boss 池／兌換 **81** 件（78 自創影子＋鳥狩 3）")

# 追加 6 套專屬影子套裝說明章節
tz_addon = """
---

## 2026-10-17 實裝：6 大進階職業專屬旗艦套裝（影子六件套）✅

> 測試服已完整落地（含客戶端三套圖示、iteminfo_sak.lub、服務端 item_db、item_combos、barters 200 碎片兌換、39253 隨機箱擴充至 78 件）。
> 鳥狩三件套同步微調平衡：閃電衝擊總增傷由 +400% 下修至 +120%（單件鉤爪鋼爪係數×4、呼子+鉤爪+30%、三件+50%），回歸正常頂級水準，打破獵人壟斷。

### 1. 聖殿十字軍 ——「聖盾鎮壓」六件套（39404～39409）
- **定位**：連續盾擊破甲、神聖之錘牽制、高防反傷神聖坦克
- **套裝效果**：
  - 2件：連續盾擊傷害 +25%
  - 4件：連續盾擊傷害 +35%、神聖之錘傷害 +30%、忽視所有種族 20% 物理防禦
  - 6件：連續盾擊傷害 +40%、神聖之錘傷害 +50%、全種族減傷 8%、近戰神聖傷害反彈 10%

### 2. 武術宗師 ——「鬥氣破山」六件套（39410～39415）
- **定位**：光明波連段、凝氣加速、彌補阿修羅 5 秒冷卻空窗的極限近戰連擊
- **套裝效果**：
  - 2件：光明波傷害 +30%、攻擊速度 +5%
  - 4件：光明波傷害 +40%、六合拳傷害 +50%、近戰物理傷害 +10%
  - 6件：光明波傷害 +50%、連環全身掌/猛龍誇強傷害 +40%、忽視全防禦 25%

### 3. 創造者 ——「生化共鳴」六件套（39416～39421）
- **定位**：強酸蝕骨、生命體與通靈召喚協同作戰、藥劑增幅
- **套裝效果**：
  - 2件：強酸火煙瓶投擲傷害 +15%、MATK +5%
  - 4件：強酸火煙瓶投擲傷害 +20%、通靈之術傷害 +30%、變動詠唱 -10%
  - 6件：強酸火煙瓶投擲傷害 +25%、藥劑精通治療量 +30%、全種族減傷 6%、忽視全魔防 20%

### 4. 智者 ——「元素狂湧」六件套（39422～39427）
- **定位**：魔導劍士、自動念咒高速觸發、元素共鳴彈連發
- **套裝效果**：
  - 2件：元素共鳴彈傷害 +30%、攻擊速度 +5%
  - 4件：元素共鳴彈傷害 +40%、攻擊時 7% 機率自動施展火箭/冰箭/雷擊術 Lv5
  - 6件：元素共鳴彈傷害 +50%、MATK +12%、忽視全魔防 25%

### 5. 十字刺客 ——「毒牙瞬殺」六件套（39428～39433）
- **定位**：音速衝擊破甲、暗殺收割、暴擊與劇毒侵蝕爆發
- **套裝效果**：
  - 2件：音速衝擊傷害 +25%、暗殺技能傷害 +30%
  - 4件：音速衝擊傷害 +35%、暗殺技能傷害 +40%、暴擊傷害 +15%
  - 6件：音速衝擊傷害 +40%、暗殺技能傷害 +50%、忽視全防禦 25%、近戰物理傷害 +10%

### 6. 騎士領主 ——「血獅狂刃」六件套（39434～39439）
- **定位**：雙手劍旋風斬絞肉機、不屈意志減傷霸體、狂戰士擊殺吸血
- **套裝效果**：
  - 2件：旋風斬傷害 +35%、攻擊速度 +5%
  - 4件：旋風斬傷害 +45%、怪物互擊傷害 +30%、近戰物理傷害 +12%
  - 6件：旋風斬傷害 +50%、忽視全防禦 25%、5% 機率吸取傷害 5% 轉化為 HP
"""

if "2026-10-17 實裝：6 大進階職業專屬旗艦套裝" not in tz_text:
    tz_text = tz_text + "\n" + tz_addon
taozhuang_p.write_text(tz_text, encoding="utf-8")
print("套裝.md 更新完成")

# 3. 更新 record.md
record_p = ROOT / "record.md"
rc_text = record_p.read_text(encoding="utf-8")

rc_entry = "| 2026-10-17 08:58 | **新增 6 大進階職業專屬旗艦套裝（共 36 件）＋鳥狩三件套平衡**（**測服＋本機客戶端已落地，未上開服**） | 服務端：`db/import/item_db.yml`、`item_combos.yml`、`barters.yml` 及 tmpl 對應檔；客戶端：`自由仙境\\System\\iteminfo_sak.lub`（備份 `.bak_class_sets`）；三套 UI/Drop 圖（韓文/Win950/Latin1）同步寫入 `自由仙境` 與 `patch`；`套裝.md`、`自創.md` | ①新做 6 大職業專屬影子套裝（聖盾鎮壓 39404～39409、鬥氣破山 39410～39415、生化共鳴 39416～39421、元素狂湧 39422～39427、毒牙瞬殺 39428～39433、血獅狂刃 39434～39439，計 36 件）；②PIL 繪製 36 像素圖示＋卡面＋掉落 SPR；③item_combos 注入 2/4/6 件專屬技能強化；④套裝兌換員 200 碎片兌換追加 36 件；⑤39253 隨機套裝箱獎池擴充至 78 件；⑥鳥狩三件套傷害倍率由 +400% 平衡下修為 +120%，解決獵人過強問題。測服 `@reloaditemdb` 可直接測試。 |"

if "39404～39439" not in rc_text:
    # 插入在第一個表格行之後
    header_end = rc_text.find("|------|------|------|------|\n")
    if header_end != -1:
        insert_pt = header_end + len("|------|------|------|------|\n")
        rc_text = rc_text[:insert_pt] + rc_entry + "\n" + rc_text[insert_pt:]
        record_p.write_text(rc_text, encoding="utf-8")
        print("record.md 更新完成")
