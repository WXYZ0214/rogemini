# -*- coding: utf-8 -*-
"""
將 6 大進階職業專屬套裝完整對齊舊套裝的共通性規格：
1. 2 件套：MaxHP +12%～20%、MaxSP +12%
2. 4 件套：核心屬性加成＋主力技能 +30%～40%
3. 5 件套：共通招牌【移動速度額外 +30%】（所有舊套裝必備）
4. 6 件套：滿套流派質變核心（強化自創 FR 技能、AutoSpell、破防、吸血反傷）
5. 同步更新 item_combos.yml（import + tmpl）、iteminfo_sak.lub（雙端）、套裝.md 與 record.md。
"""
import itertools
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FREERO = Path(r"C:\Users\adi\Desktop\自由仙境")
PATCH = Path(r"C:\xampp\htdocs\patch")

SETS = [
    {
        "name": "聖盾鎮壓",
        "jobs_str": "劍士／騎士／十字軍／騎士領主／聖殿十字軍。",
        "ids": list(range(39404, 39410)),
        "aegis": ["Holy_Shield_Crush_Weapon", "Holy_Shield_Crush_Armor", "Holy_Shield_Crush_Shield", "Holy_Shield_Crush_Shoes", "Holy_Shield_Crush_Earring", "Holy_Shield_Crush_Ring"],
        "names": ["聖盾鎮壓戰錘", "聖盾鎮壓鎧甲", "聖盾鎮壓神盾", "聖盾鎮壓戰靴", "聖盾鎮壓耳環", "聖盾鎮壓戒指"],
        "res": [f"holy_{i}" for i in range(39404, 39410)],
        "pos": ["影子武器", "影子鎧甲", "影子神盾", "影子戰靴", "影子耳環", "影子戒指"],
        "single_stats": [
            "ATK +25，HIT +10。",
            "DEF +10，MaxHP +5%。",
            "DEF +15，受到 BOSS 階級魔物傷害 -5%。",
            "MaxHP +5%，移動速度 +5%。",
            "VIT +2，INT +1。",
            "VIT +2，每 10 秒自然恢復 8 點 SP。"
        ],
        "combos": {
            2: """bonus bMaxHPrate,20;
      bonus bMaxSPrate,12;""",
            4: """bonus bMaxHPrate,20;
      bonus bMaxSPrate,12;
      bonus bDef,15;
      bonus bMdef,10;
      bonus2 bSkillAtk,"PA_SHIELDCHAIN",30;
      bonus2 bSkillAtk,"FR_HOLY_HAMMER",30;""",
            5: """bonus bMaxHPrate,20;
      bonus bMaxSPrate,12;
      bonus bDef,15;
      bonus bMdef,10;
      bonus2 bSkillAtk,"PA_SHIELDCHAIN",30;
      bonus2 bSkillAtk,"FR_HOLY_HAMMER",30;
      bonus bSpeedRate,30;""",
            6: """bonus bMaxHPrate,20;
      bonus bMaxSPrate,12;
      bonus bDef,15;
      bonus bMdef,10;
      bonus bSpeedRate,30;
      bonus2 bSkillAtk,"PA_SHIELDCHAIN",50;
      bonus2 bSkillAtk,"FR_HOLY_HAMMER",60;
      bonus2 bIgnoreDefRaceRate,RC_All,25;
      bonus2 bSubRace,RC_All,10;
      bonus bShortWeaponDamageReturn,15;
      bonus3 bAutoSpell,"FR_HOLY_HAMMER",1,50;
      bonus3 bAutoSpellWhenHit,"FR_HOLY_HAMMER",1,50;"""
        },
        "desc_tiers": [
            "2 件：MaxHP +20%、MaxSP +12%。",
            "4 件：DEF +15、MDEF +10、連續盾擊傷害 +30%、神聖之錘傷害 +30%。",
            "5 件：移動速度額外 +30%。",
            "6 件：連續盾擊傷害提升至 +50%、神聖之錘傷害 +60%、忽視全防禦 25%、受到全種族傷害 -10%、受到近戰物理攻擊時 15% 機率將傷害反彈；普攻或受擊時 5% 機率自動觸發「神聖之錘」。"
        ]
    },
    {
        "name": "鬥氣破山",
        "jobs_str": "服事／武僧／祭司／武術宗師／神官。",
        "ids": list(range(39410, 39416)),
        "aegis": ["Spirit_Mountain_Weapon", "Spirit_Mountain_Armor", "Spirit_Mountain_Shield", "Spirit_Mountain_Shoes", "Spirit_Mountain_Earring", "Spirit_Mountain_Ring"],
        "names": ["鬥氣破山拳套", "鬥氣破山斗服", "鬥氣破山腕甲", "鬥氣破山步靴", "鬥氣破山耳環", "鬥氣破山戒指"],
        "res": [f"chi_{i}" for i in range(39410, 39416)],
        "pos": ["影子武器", "影子鎧甲", "影子手甲", "影子戰靴", "影子耳環", "影子戒指"],
        "single_stats": [
            "ATK +30，ASPD +5%。",
            "MaxHP +5%，MaxSP +5%。",
            "DEF +8，HIT +10。",
            "MaxSP +5%，移動速度 +5%。",
            "STR +2，AGI +2。",
            "STR +2，每 10 秒自然恢復 10 點 SP。"
        ],
        "combos": {
            2: """bonus bMaxHPrate,12;
      bonus bMaxSPrate,20;""",
            4: """bonus bMaxHPrate,12;
      bonus bMaxSPrate,20;
      bonus bBaseAtk,35;
      bonus bAspdRate,5;
      bonus2 bSkillAtk,"MO_TRIPLEATTACK",50;
      bonus2 bSkillAtk,"MO_CHAINCOMBO",40;
      bonus2 bSkillAtk,"MO_COMBOFINISH",40;""",
            5: """bonus bMaxHPrate,12;
      bonus bMaxSPrate,20;
      bonus bBaseAtk,35;
      bonus bAspdRate,5;
      bonus2 bSkillAtk,"MO_TRIPLEATTACK",50;
      bonus2 bSkillAtk,"MO_CHAINCOMBO",40;
      bonus2 bSkillAtk,"MO_COMBOFINISH",40;
      bonus bSpeedRate,30;""",
            6: """bonus bMaxHPrate,12;
      bonus bMaxSPrate,20;
      bonus bBaseAtk,35;
      bonus bAspdRate,10;
      bonus bSpeedRate,30;
      bonus2 bSkillAtk,"MO_TRIPLEATTACK",50;
      bonus2 bSkillAtk,"MO_CHAINCOMBO",50;
      bonus2 bSkillAtk,"MO_COMBOFINISH",50;
      bonus2 bSkillAtk,"FR_WAVE_OF_LIGHT",60;
      bonus3 bAutoSpell,"FR_WAVE_OF_LIGHT",1,80;
      bonus2 bIgnoreDefRaceRate,RC_All,25;
      bonus bShortAtkRate,15;"""
        },
        "desc_tiers": [
            "2 件：MaxHP +12%、MaxSP +20%。",
            "4 件：ATK +35、ASPD +5%、六合拳／連環全身掌／猛龍誇強傷害 +40%。",
            "5 件：移動速度額外 +30%。",
            "6 件：光明波傷害 +60%、連擊技能傷害 +50%、近戰物理傷害 +15%、忽視全防禦 25%；普通攻擊時 8% 機率自動施展「光明波」。"
        ]
    },
    {
        "name": "生化共鳴",
        "jobs_str": "商人／鐵匠／鍊金術士／神工匠／創造者。",
        "ids": list(range(39416, 39422)),
        "aegis": ["Bio_Resonance_Weapon", "Bio_Resonance_Armor", "Bio_Resonance_Shield", "Bio_Resonance_Shoes", "Bio_Resonance_Earring", "Bio_Resonance_Ring"],
        "names": ["生化共鳴短刃", "生化共鳴防護袍", "生化共鳴燒瓶盾", "生化共鳴輕靴", "生化共鳴耳環", "生化共鳴戒指"],
        "res": [f"bio_{i}" for i in range(39416, 39422)],
        "pos": ["影子武器", "影子鎧甲", "影子盾牌", "影子戰靴", "影子耳環", "影子戒指"],
        "single_stats": [
            "ATK +25，MATK +25。",
            "DEF +8，MaxHP +8%。",
            "DEF +10，MDEF +5。",
            "MaxHP +5%，MaxSP +5%。",
            "INT +2，DEX +2。",
            "INT +2，每 10 秒自然恢復 10 點 SP。"
        ],
        "combos": {
            2: """bonus bMaxHPrate,12;
      bonus bMaxSPrate,12;""",
            4: """bonus bMaxHPrate,12;
      bonus bMaxSPrate,12;
      bonus bMatk,30;
      bonus bVariableCastrate,-10;
      bonus2 bSkillAtk,"CR_ACIDDEMONSTRATION",25;""",
            5: """bonus bMaxHPrate,12;
      bonus bMaxSPrate,12;
      bonus bMatk,30;
      bonus bVariableCastrate,-10;
      bonus2 bSkillAtk,"CR_ACIDDEMONSTRATION",25;
      bonus bSpeedRate,30;""",
            6: """bonus bMaxHPrate,12;
      bonus bMaxSPrate,12;
      bonus bMatk,30;
      bonus bVariableCastrate,-15;
      bonus bSpeedRate,30;
      bonus2 bSkillAtk,"CR_ACIDDEMONSTRATION",50;
      bonus2 bSkillAtk,"FR_SUMMON_ART",40;
      bonus2 bSkillHeal,"AM_POTIONRESEARCH",50;
      bonus2 bIgnoreMdefRaceRate,RC_All,20;
      bonus2 bSubRace,RC_All,8;
      bonus3 bAutoSpellWhenHit,"WZ_QUAGMIRE",2,60;"""
        },
        "desc_tiers": [
            "2 件：MaxHP +12%、MaxSP +12%。",
            "4 件：MATK +30、變動詠唱 -10%、強酸火煙瓶投擲傷害 +25%。",
            "5 件：移動速度額外 +30%。",
            "6 件：強酸火煙瓶投擲傷害提升至 +50%、通靈之術傷害 +40%、藥劑精通治療量 +50%、忽視全魔防 20%、全種族減傷 8%；受到攻擊時 6% 機率觸發泥沼陷阱。"
        ]
    },
    {
        "name": "元素狂湧",
        "jobs_str": "魔法師／巫師／賢者／超魔導士／智者。",
        "ids": list(range(39422, 39428)),
        "aegis": ["Elemental_Surge_Weapon", "Elemental_Surge_Armor", "Elemental_Surge_Shield", "Elemental_Surge_Shoes", "Elemental_Surge_Earring", "Elemental_Surge_Ring"],
        "names": ["元素狂湧魔導劍", "元素狂湧魔導袍", "元素狂湧法典盾", "元素狂湧法靴", "元素狂湧耳環", "元素狂湧戒指"],
        "res": [f"surge_{i}" for i in range(39422, 39428)],
        "pos": ["影子武器", "影子鎧甲", "影子盾牌", "影子戰靴", "影子耳環", "影子戒指"],
        "single_stats": [
            "ATK +25，MATK +25，ASPD +5%。",
            "DEF +6，MDEF +8。",
            "DEF +10，MDEF +5。",
            "MaxSP +8%，移動速度 +5%。",
            "INT +3，AGI +2。",
            "INT +3，每 10 秒自然恢復 12 點 SP。"
        ],
        "combos": {
            2: """bonus bMaxHPrate,12;
      bonus bMaxSPrate,12;""",
            4: """bonus bMaxHPrate,12;
      bonus bMaxSPrate,12;
      bonus bMatk,35;
      bonus bAspdRate,5;
      bonus2 bSkillAtk,"FR_ELEMENTAL_ORB",40;""",
            5: """bonus bMaxHPrate,12;
      bonus bMaxSPrate,12;
      bonus bMatk,35;
      bonus bAspdRate,5;
      bonus2 bSkillAtk,"FR_ELEMENTAL_ORB",40;
      bonus bSpeedRate,30;""",
            6: """bonus bMaxHPrate,12;
      bonus bMaxSPrate,12;
      bonus bMatk,40;
      bonus bMatkRate,12;
      bonus bAspdRate,10;
      bonus bSpeedRate,30;
      bonus2 bSkillAtk,"FR_ELEMENTAL_ORB",70;
      bonus3 bAutoSpell,"MG_COLDBOLT",5,100;
      bonus3 bAutoSpell,"MG_FIREBOLT",5,100;
      bonus3 bAutoSpell,"MG_LIGHTNINGBOLT",5,100;
      bonus3 bAutoSpell,"WZ_EARTHSPIKE",3,100;
      bonus2 bIgnoreMdefRaceRate,RC_All,25;"""
        },
        "desc_tiers": [
            "2 件：MaxHP +12%、MaxSP +12%。",
            "4 件：MATK +35、ASPD +5%、元素共鳴彈傷害 +40%。",
            "5 件：移動速度額外 +30%。",
            "6 件：元素共鳴彈傷害提升至 +70%、MATK +12%、攻速 +10%、忽視全魔防 25%；普通攻擊時 10% 機率自動施放「火箭術／冰箭術／雷擊術／地震術」。"
        ]
    },
    {
        "name": "毒牙瞬殺",
        "jobs_str": "盜賊／刺客／流氓／十字刺客／神行太保。",
        "ids": list(range(39428, 39434)),
        "aegis": ["Viper_Fang_Weapon", "Viper_Fang_Armor", "Viper_Fang_Shield", "Viper_Fang_Shoes", "Viper_Fang_Earring", "Viper_Fang_Ring"],
        "names": ["毒牙瞬殺利刃", "毒牙瞬殺皮甲", "毒牙瞬殺暗刺", "毒牙瞬殺潛靴", "毒牙瞬殺耳環", "毒牙瞬殺戒指"],
        "res": [f"viper_{i}" for i in range(39428, 39434)],
        "pos": ["影子武器", "影子鎧甲", "影子暗刺", "影子戰靴", "影子耳環", "影子戒指"],
        "single_stats": [
            "ATK +30，CRI +10。",
            "FLEE +15，MaxHP +5%。",
            "ATK +15，HIT +10。",
            "移動速度 +8%，FLEE +10。",
            "STR +2，LUK +3。",
            "STR +2，每 10 秒自然恢復 8 點 SP。"
        ],
        "combos": {
            2: """bonus bMaxHPrate,12;
      bonus bMaxSPrate,12;""",
            4: """bonus bMaxHPrate,12;
      bonus bMaxSPrate,12;
      bonus bBaseAtk,30;
      bonus bHit,15;
      bonus bFlee,20;
      bonus2 bSkillAtk,"AS_SONICBLOW",30;
      bonus2 bSkillAtk,"FR_ASSASSINATE",30;""",
            5: """bonus bMaxHPrate,12;
      bonus bMaxSPrate,12;
      bonus bBaseAtk,30;
      bonus bHit,15;
      bonus bFlee,20;
      bonus2 bSkillAtk,"AS_SONICBLOW",30;
      bonus2 bSkillAtk,"FR_ASSASSINATE",30;
      bonus bSpeedRate,30;""",
            6: """bonus bMaxHPrate,12;
      bonus bMaxSPrate,12;
      bonus bBaseAtk,40;
      bonus bHit,20;
      bonus bFlee,30;
      bonus bSpeedRate,30;
      bonus2 bSkillAtk,"AS_SONICBLOW",50;
      bonus2 bSkillAtk,"FR_ASSASSINATE",60;
      bonus bCritAtkRate,25;
      bonus bShortAtkRate,12;
      bonus2 bIgnoreDefRaceRate,RC_All,25;
      bonus3 bAutoSpell,"FR_DEADLY_POISON",1,70;"""
        },
        "desc_tiers": [
            "2 件：MaxHP +12%、MaxSP +12%。",
            "4 件：ATK +30、HIT +15、FLEE +20、音速衝擊／暗殺傷害 +30%。",
            "5 件：移動速度額外 +30%。",
            "6 件：音速衝擊傷害提升至 +50%、暗殺技能傷害 +60%、暴擊傷害 +25%、忽視全防禦 25%；普通攻擊時 7% 機率施展「致命毒素」。"
        ]
    },
    {
        "name": "血獅狂刃",
        "jobs_str": "劍士／騎士／十字軍／騎士領主／聖殿十字軍。",
        "ids": list(range(39434, 39440)),
        "aegis": ["Blood_Lion_Weapon", "Blood_Lion_Armor", "Blood_Lion_Shield", "Blood_Lion_Shoes", "Blood_Lion_Earring", "Blood_Lion_Ring"],
        "names": ["血獅狂刃大劍", "血獅狂刃重鎧", "血獅狂刃護腕", "血獅狂刃戰靴", "血獅狂刃耳環", "血獅狂刃戒指"],
        "res": [f"lion_{i}" for i in range(39434, 39440)],
        "pos": ["影子武器", "影子鎧甲", "影子手甲", "影子戰靴", "影子耳環", "影子戒指"],
        "single_stats": [
            "ATK +35，ASPD +5%。",
            "DEF +12，MaxHP +8%。",
            "ATK +15，DEF +8。",
            "MaxHP +5%，移動速度 +5%。",
            "STR +3，VIT +2。",
            "STR +3，每 10 秒自然恢復 8 點 SP。"
        ],
        "combos": {
            2: """bonus bMaxHPrate,20;
      bonus bMaxSPrate,12;""",
            4: """bonus bMaxHPrate,20;
      bonus bMaxSPrate,12;
      bonus bBaseAtk,40;
      bonus bAspdRate,5;
      bonus2 bSkillAtk,"KN_BOWLINGBASH",35;
      bonus2 bSkillAtk,"FR_WHIRLWIND_SLASH",40;""",
            5: """bonus bMaxHPrate,20;
      bonus bMaxSPrate,12;
      bonus bBaseAtk,40;
      bonus bAspdRate,5;
      bonus2 bSkillAtk,"KN_BOWLINGBASH",35;
      bonus2 bSkillAtk,"FR_WHIRLWIND_SLASH",40;
      bonus bSpeedRate,30;""",
            6: """bonus bMaxHPrate,20;
      bonus bMaxSPrate,12;
      bonus bBaseAtk,50;
      bonus bAspdRate,10;
      bonus bSpeedRate,30;
      bonus2 bSkillAtk,"KN_BOWLINGBASH",50;
      bonus2 bSkillAtk,"FR_WHIRLWIND_SLASH",65;
      bonus bShortAtkRate,15;
      bonus2 bIgnoreDefRaceRate,RC_All,25;
      bonus2 bHpDrainRate,80,8;"""
        },
        "desc_tiers": [
            "2 件：MaxHP +20%、MaxSP +12%。",
            "4 件：ATK +40、ASPD +5%、怪物互擊傷害 +35%、旋風斬傷害 +40%。",
            "5 件：移動速度額外 +30%。",
            "6 件：旋風斬傷害提升至 +65%、怪物互擊傷害 +50%、近戰物理傷害 +15%、忽視全防禦 25%；攻擊時 8% 機率吸取傷害 8% 轉化為自身 HP。"
        ]
    }
]

def T_factory():
    big5 = __import__("codecs").lookup("cp950")
    def T(s: str) -> str:
        return big5.encode(s)[0].decode("latin-1")
    return T

T = T_factory()

def build_combo_yaml_for_set(s) -> str:
    """生成對齊上古禁咒的完整 2/4/5/6 件組合 YAML 區塊"""
    items = s["aegis"]
    ids_str = ",".join(str(i) for i in s["ids"])
    name = s["name"]

    # 15 pairs for 2-pieces
    pairs_yaml = "\n".join("      - Combo:\n" + "".join(f"          - {it}\n" for it in pair) for pair in itertools.combinations(items, 2))

    # 15 quads for 4-pieces
    quads_yaml = "\n".join("      - Combo:\n" + "".join(f"          - {it}\n" for it in quad) for quad in itertools.combinations(items, 4))

    # 6 quints for 5-pieces
    quints_yaml = "\n".join("      - Combo:\n" + "".join(f"          - {it}\n" for it in quint) for quint in itertools.combinations(items, 5))

    # 1 6-piece
    all_6_yaml = "      - Combo:\n" + "".join(f"          - {it}\n" for it in items)

    block = f"""
  # {name}套裝階梯（影子六件；2/4/5移速+30/6核心質變）
  - Combos:
{pairs_yaml}
    Script: |
      .@c = isequippedcnt({ids_str});
      if (.@c == 2) {{
      	{s['combos'][2]}
      }}

  - Combos:
{quads_yaml}
    Script: |
      .@c = isequippedcnt({ids_str});
      if (.@c == 4) {{
      	{s['combos'][4]}
      }}

  - Combos:
{quints_yaml}
    Script: |
      .@c = isequippedcnt({ids_str});
      if (.@c == 5) {{
      	{s['combos'][5]}
      }}

  - Combos:
{all_6_yaml}
    Script: |
      {s['combos'][6]}
"""
    return block

def main():
    print("=== 更新 6 大進階職業專屬套裝為標準 2/4/5/6 階梯（含 5件移速+30% 與質變） ===")

    # 1. 重新生成 item_combos.yml
    all_new_combos = "".join(build_combo_yaml_for_set(s) for s in SETS)

    for c_path_rel in ["db/import/item_combos.yml", "db/import-tmpl/item_combos.yml"]:
        p = ROOT / c_path_rel
        if p.exists():
            text = p.read_text(encoding="utf-8")
            # 移除舊的簡易 6 套組合（若有）
            first_anchor = "# 聖盾鎮壓套裝"
            pos = text.find(first_anchor)
            if pos != -1:
                text = text[:pos]
            text = text.rstrip() + "\n" + all_new_combos
            p.write_text(text, encoding="utf-8")
            print(f"{c_path_rel} 完整 2/4/5/6 Combo 組合更新完成！")

    # 2. 更新 iteminfo_sak.lub 說明
    for lub_p in [FREERO / "System" / "iteminfo_sak.lub", PATCH / "System" / "iteminfo_sak.lub"]:
        if not lub_p.exists():
            continue
        text = lub_p.read_bytes().decode("latin-1")
        for s in SETS:
            for idx in range(6):
                iid = s["ids"][idx]
                iname = s["names"][idx]
                ires = s["res"][idx]
                ipos = s["pos"][idx]
                istat = s["single_stats"][idx]

                start = text.find(f"[{iid}] = {{")
                if start < 0:
                    continue
                end_brace = text.find("\n\t},\n", start)
                if end_brace < 0:
                    end_brace = text.find("\n},\n", start)
                if end_brace < 0:
                    continue
                end = end_brace + len("\n\t},\n")

                lines = [
                    f"{s['name']}專屬{ipos}。",
                    f"裝備位置：{ipos}。",
                    f"{istat}",
                    "----------------",
                    "^0055FF套裝效果：^000000",
                    s["desc_tiers"][0],
                    s["desc_tiers"][1],
                    s["desc_tiers"][2],
                    s["desc_tiers"][3],
                    f"裝備職業：{s['jobs_str']}"
                ]
                desc_joined = ",\n\t\t".join(f'"{T(l)}"' for l in lines)
                block = (
                    f"\t[{iid}] = {{\n"
                    f'\t\tunidentifiedDisplayName = "{T(iname)}",\n'
                    f'\t\tunidentifiedResourceName = "{ires}",\n'
                    f"\t\tunidentifiedDescriptionName = {{\n"
                    f'\t\t\t"{T("可以鑑定獲得詳細資訊。")}"\n'
                    f"\t\t}},\n"
                    f'\t\tidentifiedDisplayName = "{T(iname)}",\n'
                    f'\t\tidentifiedResourceName = "{ires}",\n'
                    f"\t\tidentifiedDescriptionName = {{\n"
                    f"\t\t\t{desc_joined}\n"
                    f"\t\t}},\n"
                    f"\t\tslotCount = 0,\n"
                    f"\t\tClassNum = 0,\n"
                    f"\t\tcostume = false\n"
                    f"\t}},\n"
                )
                text = text[:start] + block + text[end:]

        lub_p.write_bytes(text.encode("latin-1"))
        print(f"{lub_p} iteminfo 說明全面更新為 2/4/5(移速+30%)/6 標準！")

    # 3. 更新 套裝.md
    tz_p = ROOT / "套裝.md"
    tz_text = tz_p.read_text(encoding="utf-8")
    # 更新章節內容
    old_section_header = "## 2026-10-17 實裝：6 大進階職業專屬旗艦套裝"
    pos_tz = tz_text.find(old_section_header)
    if pos_tz != -1:
        tz_text = tz_text[:pos_tz]

    tz_new_section = """## 2026-10-17 實裝：6 大進階職業專屬旗艦套裝（影子六件套；2/4/5/6 階梯）✅

> 測試服已完整落地（含客戶端三套圖示、iteminfo_sak.lub、服務端 item_db、item_combos、barters 200 碎片兌換、39253 隨機箱擴充至 78 件）。
> 鳥狩三件套同步微調平衡：閃電衝擊總增傷由 +400% 下修至 +120%，解決獵人過強問題。
> **共通性規格全面對齊舊套裝**：
> - **2 件套**：MaxHP +12%～20%、MaxSP +12%
> - **4 件套**：主力屬性＋技能傷害 +30%～40%
> - **5 件套**：**【移動速度額外 +30%】**（比照金錢、嗜血、上古禁咒等全舊套裝招牌體驗）
> - **6 件套**：流派招牌質變（大幅強化自創技能、AutoSpell、破防、吸血反傷）

### 1. 聖殿十字軍 ——「聖盾鎮壓」六件套（39404～39409）
- **定位**：連續盾擊破甲、神聖之錘牽制、高防反傷神聖坦克
- **套裝效果**：
  - **2 件**：MaxHP +20%、MaxSP +12%
  - **4 件**：DEF +15、MDEF +10、連續盾擊傷害 +30%、神聖之錘傷害 +30%
  - **5 件**：**移動速度額外 +30%**
  - **6 件**：連續盾擊傷害提升至 +50%、神聖之錘傷害 +60%、忽視全防禦 25%、受到全種族傷害 -10%、受到近戰物理攻擊時 15% 機率將傷害反彈；普攻或受擊時 5% 機率自動觸發「神聖之錘」

### 2. 武術宗師 ——「鬥氣破山」六件套（39410～39415）
- **定位**：光明波連段、凝氣加速、彌補阿修羅 5 秒冷卻空窗的極限近戰連擊
- **套裝效果**：
  - **2 件**：MaxHP +12%、MaxSP +20%
  - **4 件**：ATK +35、ASPD +5%、六合拳／連環全身掌／猛龍誇強傷害 +40%
  - **5 件**：**移動速度額外 +30%**
  - **6 件**：光明波傷害 +60%、連擊技能傷害 +50%、近戰物理傷害 +15%、忽視全防禦 25%；普通攻擊時 8% 機率自動施展「光明波」

### 3. 創造者 ——「生化共鳴」六件套（39416～39421）
- **定位**：強酸蝕骨、生命體與通靈召喚協同作戰、藥劑增幅
- **套裝效果**：
  - **2 件**：MaxHP +12%、MaxSP +12%
  - **4 件**：MATK +30、變動詠唱 -10%、強酸火煙瓶投擲傷害 +25%
  - **5 件**：**移動速度額外 +30%**
  - **6 件**：強酸火煙瓶投擲傷害提升至 +50%、通靈之術傷害 +40%、藥劑精通治療量 +50%、忽視全魔防 20%、全種族減傷 8%；受到攻擊時 6% 機率觸發泥沼陷阱

### 4. 智者 ——「元素狂湧」六件套（39422～39427）
- **定位**：魔導劍士、自動念咒高速觸發、元素共鳴彈連發
- **套裝效果**：
  - **2 件**：MaxHP +12%、MaxSP +12%
  - **4 件**：MATK +35、ASPD +5%、元素共鳴彈傷害 +40%
  - **5 件**：**移動速度額外 +30%**
  - **6 件**：元素共鳴彈傷害提升至 +70%、MATK +12%、攻速 +10%、忽視全魔防 25%；普通攻擊時 10% 機率自動施放「火箭術／冰箭術／雷擊術／地震術」

### 5. 十字刺客 ——「毒牙瞬殺」六件套（39428～39433）
- **定位**：音速衝擊破甲、暗殺收割、暴擊與劇毒侵蝕爆發
- **套裝效果**：
  - **2 件**：MaxHP +12%、MaxSP +12%
  - **4 件**：ATK +30、HIT +15、FLEE +20、音速衝擊／暗殺傷害 +30%
  - **5 件**：**移動速度額外 +30%**
  - **6 件**：音速衝擊傷害提升至 +50%、暗殺技能傷害 +60%、暴擊傷害 +25%、忽視全防禦 25%；普通攻擊時 7% 機率施展「致命毒素」

### 6. 騎士領主 ——「血獅狂刃」六件套（39434～39439）
- **定位**：雙手劍旋風斬絞肉機、不屈意志減傷霸體、狂戰士擊殺吸血
- **套裝效果**：
  - **2 件**：MaxHP +20%、MaxSP +12%
  - **4 件**：ATK +40、ASPD +5%、怪物互擊傷害 +35%、旋風斬傷害 +40%
  - **5 件**：**移動速度額外 +30%**
  - **6 件**：旋風斬傷害提升至 +65%、怪物互擊傷害 +50%、近戰物理傷害 +15%、忽視全防禦 25%；攻擊時 8% 機率吸取傷害 8% 轉化為自身 HP
"""
    tz_text = tz_text.rstrip() + "\n\n" + tz_new_section
    tz_p.write_text(tz_text, encoding="utf-8")
    print("套裝.md 更新完成！")

    # 4. 更新 record.md
    rec_p = ROOT / "record.md"
    rc_text = rec_p.read_text(encoding="utf-8")
    r_entry = "| 2026-10-17 09:35 | **全面同步 6 套裝共通性（2/4/5移速+30%/6核心質變）** | `db/import/item_combos.yml`（import+tmpl）；雙端 `iteminfo_sak.lub`；`套裝.md` | ①補齊 2/4/5/6 階梯（2件 HP/SP、4件 核心面板+技能30%、5件 **移動速度額外+30%**、6件 流派質變/AutoSpell/破防/吸血）；②iteminfo 說明同步改寫；③所有職業套裝體驗與金錢、嗜血、上古禁咒完全對齊。 |"
    header_end = rc_text.find("|------|------|------|------|\n")
    if header_end != -1 and "全面同步 6 套裝共通性" not in rc_text:
        insert_pt = header_end + len("|------|------|------|------|\n")
        rc_text = rc_text[:insert_pt] + r_entry + "\n" + rc_text[insert_pt:]
        rec_p.write_text(rc_text, encoding="utf-8")
        print("record.md 更新完成！")

if __name__ == "__main__":
    main()
