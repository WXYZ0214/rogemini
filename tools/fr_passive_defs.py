#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FreeRO 11 招通用被動技能（9508～9518）＋技能書（39192～39202）
=================================================================
單一資料來源（single source of truth）。以下產生器都讀這裡，避免三端不一致：

  tools/gen_passive_skill_db.py                → db/import(-tmpl)/skill_db.yml、item_db.yml
  tools/gen_passive_skill_icons.py             → client_assets/ 美術圖（技能圖／書本圖）
  tools/gen_passive_skill_client_snippets.py   → client_patch/11_passive_skills/ 客戶端片段

修改技能名稱／數值時只改本檔，再重跑對應產生器。
"""
from __future__ import annotations

# 三端共同資料：技能 ID／AegisName／中文名／技能書道具 ID／書本資源名／效果／書本說明
SKILLS = [
    dict(
        sid=9508, name="FR_PASSIVE_WEIGHT", title="負重增加", book_id=39192,
        book_aegis="FR_Passive_Weight_Book", book_res="fr_passive_weight_book",
        effect="最大負重 +4,000", effect_yaml="負重增加（最大負重 +4000；status_calc_weight）",
        desc=["最大負重常駐 +4,000。", "全職業可學；被動技能，學會後永久綁定。"],
        motif="weight", bg=((36, 34, 30), (16, 15, 13)), glow=(196, 148, 66),
        cover=(122, 84, 44), band=(214, 170, 96), ef="EF_ENERGYCOAT",
    ),
    dict(
        sid=9509, name="FR_PASSIVE_AGI", title="敏捷提升", book_id=39193,
        book_aegis="FR_Passive_Agi_Book", book_res="fr_passive_agi_book",
        effect="AGI +5", effect_yaml="敏捷提升（AGI +5）",
        desc=["AGI +5。", "全職業可學；被動技能，學會後永久綁定。"],
        motif="boot", bg=((16, 42, 40), (8, 18, 22)), glow=(64, 220, 196),
        cover=(28, 118, 108), band=(150, 246, 222), ef="EF_INCAGILITY",
    ),
    dict(
        sid=9510, name="FR_PASSIVE_STR", title="力量提升", book_id=39194,
        book_aegis="FR_Passive_Str_Book", book_res="fr_passive_str_book",
        effect="STR +5", effect_yaml="力量提升（STR +5）",
        desc=["STR +5。", "全職業可學；被動技能，學會後永久綁定。"],
        motif="arm", bg=((48, 22, 20), (18, 9, 10)), glow=(255, 110, 74),
        cover=(150, 46, 38), band=(255, 168, 120), ef="EF_POTION_BERSERK",
    ),
    dict(
        sid=9511, name="FR_PASSIVE_INT", title="智慧提升", book_id=39195,
        book_aegis="FR_Passive_Int_Book", book_res="fr_passive_int_book",
        effect="INT +5", effect_yaml="智慧提升（INT +5）",
        desc=["INT +5。", "全職業可學；被動技能，學會後永久綁定。"],
        motif="tome", bg=((34, 22, 54), (13, 9, 22)), glow=(168, 122, 255),
        cover=(86, 52, 150), band=(206, 178, 255), ef="EF_MAGNIFICAT",
    ),
    dict(
        sid=9512, name="FR_PASSIVE_LUK", title="幸運之星", book_id=39196,
        book_aegis="FR_Passive_Luk_Book", book_res="fr_passive_luk_book",
        effect="LUK +5", effect_yaml="幸運之星（LUK +5）",
        desc=["LUK +5。", "全職業可學；被動技能，學會後永久綁定。"],
        motif="clover", bg=((40, 38, 16), (15, 15, 8)), glow=(255, 218, 92),
        cover=(96, 128, 40), band=(255, 226, 120), ef="EF_GLORIA",
    ),
    dict(
        sid=9513, name="FR_PASSIVE_HIT_DEX", title="命中提升", book_id=39197,
        book_aegis="FR_Passive_Hit_Dex_Book", book_res="fr_passive_hit_dex_book",
        effect="DEX +5、HIT +10", effect_yaml="命中提升（DEX +5、HIT +10）",
        desc=["DEX +5、HIT +10。", "全職業可學；被動技能，學會後永久綁定。"],
        motif="target", bg=((46, 26, 16), (17, 10, 8)), glow=(255, 162, 70),
        cover=(178, 92, 30), band=(255, 206, 132), ef="EF_HOLYHIT",
    ),
    dict(
        sid=9514, name="FR_PASSIVE_VIT_DEX", title="鋼鐵防護", book_id=39198,
        book_aegis="FR_Passive_Vit_Dex_Book", book_res="fr_passive_vit_dex_book",
        effect="VIT +5、DEX +5", effect_yaml="鋼鐵防護（VIT +5、DEX +5）",
        desc=["VIT +5、DEX +5。", "全職業可學；被動技能，學會後永久綁定。"],
        motif="shield", bg=((22, 32, 44), (10, 14, 20)), glow=(126, 180, 226),
        cover=(60, 92, 132), band=(186, 216, 246), ef="EF_ENDURE",
    ),
    dict(
        sid=9515, name="FR_PASSIVE_HP_1", title="生命提升", book_id=39199,
        book_aegis="FR_Passive_Hp1_Book", book_res="fr_passive_hp1_book",
        effect="MaxHP +200", effect_yaml="生命提升（MaxHP +200；status_get_hpbonus）",
        desc=["MaxHP +200。", "與「高級生命提升」同時學會可疊加（合計 +800）。",
              "全職業可學；被動技能，學會後永久綁定。"],
        motif="heart", bg=((46, 18, 24), (17, 8, 11)), glow=(255, 96, 118),
        cover=(158, 40, 60), band=(255, 160, 176), ef="EF_HEAL",
    ),
    dict(
        sid=9516, name="FR_PASSIVE_HP_2", title="高級生命提升", book_id=39200,
        book_aegis="FR_Passive_Hp2_Book", book_res="fr_passive_hp2_book",
        effect="MaxHP +600", effect_yaml="高級生命提升（MaxHP +600；與生命提升疊加 +800）",
        desc=["MaxHP +600。", "與「生命提升」同時學會可疊加（合計 +800）。",
              "全職業可學；被動技能，學會後永久綁定。"],
        motif="heart_wing", bg=((56, 16, 24), (20, 6, 11)), glow=(255, 140, 96),
        cover=(178, 46, 62), band=(255, 208, 120), ef="EF_LEVEL99",
    ),
    dict(
        sid=9517, name="FR_PASSIVE_SP_1", title="魔力提升", book_id=39201,
        book_aegis="FR_Passive_Sp1_Book", book_res="fr_passive_sp1_book",
        effect="MaxSP +100", effect_yaml="魔力提升（MaxSP +100；status_get_spbonus）",
        desc=["MaxSP +100。", "與「高級魔力提升」同時學會可疊加（合計 +400）。",
              "全職業可學；被動技能，學會後永久綁定。"],
        motif="drop", bg=((16, 30, 54), (8, 12, 24)), glow=(96, 176, 255),
        cover=(38, 76, 156), band=(160, 214, 255), ef="EF_MAGICROD",
    ),
    dict(
        sid=9518, name="FR_PASSIVE_SP_2", title="高級魔力提升", book_id=39202,
        book_aegis="FR_Passive_Sp2_Book", book_res="fr_passive_sp2_book",
        effect="MaxSP +300", effect_yaml="高級魔力提升（MaxSP +300；與魔力提升疊加 +400）",
        desc=["MaxSP +300。", "與「魔力提升」同時學會可疊加（合計 +400）。",
              "全職業可學；被動技能，學會後永久綁定。"],
        motif="crystal", bg=((24, 20, 60), (9, 8, 24)), glow=(146, 148, 255),
        cover=(60, 52, 168), band=(198, 190, 255), ef="EF_ABSORBSPIRIT",
    ),
]
# EF_ABSORBSPIRIT 不存在 → 修正為 EF_ABSORBSPIRITS（見下）
for _s in SKILLS:
    if _s["ef"] == "EF_ABSORBSPIRIT":
        _s["ef"] = "EF_ABSORBSPIRITS"

BY_ID = {s["sid"]: s for s in SKILLS}
BY_NAME = {s["name"]: s for s in SKILLS}
