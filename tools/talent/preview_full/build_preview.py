# -*- coding: utf-8 -*-
# 天賦樹「完整版草案＋過渡格」網頁預覽資料產生器（只產生預覽用 talent_nodes.json，不動正式檔）
# 執行：python build_preview.py  → 同資料夾 talent_nodes.json
#       python build_preview.py --web  → 正式資料 ../web/talent_nodes.json（之後跑 gen_talent.py）
import json
import math
import os
import sys

SCALE = 2.0
KEYSTONE_MAX = 3  # 每角色最多可點的關鍵天賦數

# 本地座標模板（力區、角度 0°）：slot -> (x, y)
SLOT_POS = {
    1: (110, 0), 2: (200, 0), 3: (290, 0), 4: (390, 0),
    5: (470, -70), 6: (540, -130), 7: (610, -180), 8: (700, -210), 9: (830, -250),
    10: (470, 70), 11: (540, 130), 12: (610, 180), 13: (700, 210), 14: (830, 250),
    15: (315, 56), 16: (304, 99), 17: (288, 140), 18: (265, 179), 19: (238, 214),
    20: (790, 0),
}
BRIDGE_POS = (201, 249)

# 每區相同的連線（slot 對 slot）；0 = 天賦起點
SLOT_LINKS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (4, 5), (5, 6), (6, 7), (7, 8), (8, 9),
    (4, 10), (10, 11), (11, 12), (12, 13), (13, 14),
    (8, 20), (20, 13),
    (3, 15), (15, 16), (16, 17), (17, 18), (18, 19),
]

# 過渡格插在這些連線中間（順序對應各區 FILLERS 清單）
FILLER_EDGES = [(2, 3), (3, 4), (4, 5), (5, 6), (7, 8), (4, 10), (10, 11), (12, 13), (16, 17), (18, 19)]

# 小徑：從錨點往外長的死路支線，每條 5 格（id = 區×100 + 61～85）
# 前 3 條 = HP 小徑，由近到遠 HP +20／+30／+40／+50／+60；後 2 條 = 該區屬性小徑（STAT_SPURS）
# (錨點 slot, 方向角度（本地座標）, 第一格距離, 間距)
HP_RAMP = [20, 30, 40, 50, 60]
SPURS = [
    (9, -17, 70, 58),
    (14, 17, 70, 58),
    (20, 0, 70, 58),
    (7, -84, 42, 27),
    (12, 84, 42, 27),
]
HP_SPURS = 3

# 屬性小徑：區 → 2 條 (名稱, stat, 每格值, 說明)，每條 5 格同值
STAT_SPURS = {
    1: [("力量 +1", "bStr", 1, "STR +1"), ("攻擊 +3", "bBaseAtk", 3, "基礎 ATK +3")],
    6: [("體力 +1", "bVit", 1, "VIT +1"), ("防禦 +1", "bDef", 1, "DEF +1")],
    5: [("幸運 +1", "bLuk", 1, "LUK +1"), ("暴擊 +1", "bCritical", 1, "暴擊 +1")],
    4: [("智力 +1", "bInt", 1, "INT +1"), ("SP 回復 +3%", "bSPrecovRate", 3, "SP 自然恢復 +3%")],
    3: [("靈巧 +1", "bDex", 1, "DEX +1"), ("命中 +2", "bHit", 2, "HIT +2")],
    2: [("敏捷 +1", "bAgi", 1, "AGI +1"), ("迴避 +2", "bFlee", 2, "FLEE +2")],
}

# 三轉技能格（中圈，掛在 slot 4 外側的死路）：區 → (節點 id, 格號)；id 與測服 PoC 相同
SKILL_SLOTS = {1: (801, 1), 4: (802, 2), 6: (803, 3)}
SKILL_SLOT_POS = (490, 0)
SKILL_SLOT_COST = 5
# 技能格門檻：樹上已點亮節點的花費合計（不含技能升級）至少要多少點，才能點該格
SKILL_SLOT_REQ = {1: 20, 2: 40, 3: 60}

FILL = {
    "HP":    ("HP +30",  "bMaxHP", 30, "最大HP +30"),
    "SP":    ("SP +10",  "bMaxSP", 10, "最大SP +10"),
    "DEF1":  ("防禦 +1", "bDef",   1,  "DEF +1"),
    "DEF2":  ("防禦 +2", "bDef",   2,  "DEF +2"),
    "MDEF":  ("魔防 +1", "bMdef",  1,  "MDEF +1"),
}


def n(slot, name, typ, cost, stat, val, desc, effects):
    return {"slot": slot, "name": name, "type": typ, "cost": cost, "stat": stat, "val": val,
            "desc": desc, "effects": effects}


def B(c, v):
    return ["bonus", c, v]


def B2(c, a, v):
    return ["bonus2", c, a, v]


def small3(slots, name, stat, val, desc):
    return [n(s, name, "small", 1, stat, val, desc, [B(stat, val)]) for s in slots]


SECTORS = [
    {
        "s": 1, "key": "str", "angle": 0, "next": 6,
        "nodes": small3([1, 2, 3], "力量", "bStr", 1, "STR +1") + [
            n(4, "蠻力", "notable", 2, "bShortAtkRate", 2, "近戰物理傷害 +2%", [B("bShortAtkRate", 2)]),
        ] + small3([5, 6, 7], "近戰強化", "bShortAtkRate", 1, "近戰物理傷害 +1%") + [
            n(8, "破甲", "notable", 2, "bIgnoreDefRaceRate", 8, "無視物理防禦 8%（全種族，含 MVP）",
              [B2("bIgnoreDefRaceRate", "RC_All", 8)]),
            n(9, "狂戰之心", "keystone", 3, "bShortAtkRate", 6, "近戰物理傷害 +6%；代價：DEF −20%",
              [B("bShortAtkRate", 6), B("bDefRate", -20)]),
        ] + small3([10, 11, 12], "蠻勁", "bBaseAtk", 5, "基礎 ATK +5") + [
            n(13, "屠王者", "notable", 2, "bAddClass", 4, "對 Boss 物理傷害 +4%", [B2("bAddClass", "Class_Boss", 4)]),
            n(14, "巨人之握", "keystone", 3, "bNoSizeFix", 1, "無視武器體型修正；代價：ASPD −5%",
              [B("bNoSizeFix", 1), B("bAspdRate", -5)]),
        ] + small3([15, 16], "精準", "bHit", 4, "HIT +4") + small3([17, 18], "力量", "bStr", 1, "STR +1") + [
            n(19, "嗜血本能", "notable", 2, "bHPDrainRate", 5, "物理攻擊 2% 機率吸收傷害 5% 為 HP",
              [B2("bHPDrainRate", 20, 5)]),
            n(20, "破壞精通", "notable", 3, "bStr", 3, "STR +3、近戰物理傷害 +1%",
              [B("bStr", 3), B("bShortAtkRate", 1)]),
        ],
        "fillers": ["HP", "DEF1", "HP", "DEF1", "DEF2", "HP", "DEF1", "HP", "HP", "DEF1"],
    },
    {
        "s": 6, "key": "vit", "angle": 60, "next": 5,
        "nodes": small3([1, 2, 3], "體力", "bVit", 1, "VIT +1") + [
            n(4, "強壯", "notable", 2, "bMaxHPrate", 3, "最大HP +3%", [B("bMaxHPrate", 3)]),
        ] + small3([5, 6, 7], "生命", "bMaxHPrate", 1, "最大HP +1%") + [
            n(8, "再生", "notable", 2, "bHPrecovRate", 15, "HP 自然恢復 +15%", [B("bHPrecovRate", 15)]),
            n(9, "不屈意志", "keystone", 3, "bMaxHPrate", 8, "最大HP +8%；代價：ASPD −5%",
              [B("bMaxHPrate", 8), B("bAspdRate", -5)]),
        ] + small3([10, 11, 12], "鐵甲", "bDef", 2, "DEF +2") + [
            n(13, "鐵壁", "notable", 2, "bNearAtkDef", 3, "受到近戰物理傷害 −3%", [B("bNearAtkDef", 3)]),
            n(14, "不動要塞", "keystone", 3, "bNoKnockback", 1, "不會被擊退、受到遠程物理傷害 −5%；代價：FLEE −30",
              [B("bNoKnockback", 1), B("bLongAtkDef", 5), B("bFlee", -30)]),
            n(15, "火抗性", "small", 1, "bSubEle", 4, "火屬性傷害抗性 +4%", [B2("bSubEle", "Ele_Fire", 4)]),
            n(16, "水抗性", "small", 1, "bSubEle", 4, "水屬性傷害抗性 +4%", [B2("bSubEle", "Ele_Water", 4)]),
            n(17, "風抗性", "small", 1, "bSubEle", 4, "風屬性傷害抗性 +4%", [B2("bSubEle", "Ele_Wind", 4)]),
            n(18, "地抗性", "small", 1, "bSubEle", 4, "地屬性傷害抗性 +4%", [B2("bSubEle", "Ele_Earth", 4)]),
            n(19, "元素護體", "notable", 2, "bSubEle", 2, "全屬性傷害抗性 +2%", [B2("bSubEle", "Ele_All", 2)]),
            n(20, "堅韌精通", "notable", 3, "bVit", 3, "VIT +3、MDEF +3", [B("bVit", 3), B("bMdef", 3)]),
        ],
        "fillers": ["HP", "DEF1", "HP", "MDEF", "DEF2", "HP", "MDEF", "HP", "MDEF", "DEF1"],
    },
    {
        "s": 5, "key": "luk", "angle": 120, "next": 4,
        "nodes": small3([1, 2, 3], "幸運", "bLuk", 1, "LUK +1") + [
            n(4, "好運", "notable", 2, "bCritical", 3, "暴擊 +3", [B("bCritical", 3)]),
        ] + small3([5, 6, 7], "會心", "bCritical", 1, "暴擊 +1") + [
            n(8, "致命", "notable", 2, "bCritAtkRate", 4, "暴擊傷害 +4%", [B("bCritAtkRate", 4)]),
            n(9, "死神之眼", "keystone", 3, "bCritAtkRate", 8, "暴擊傷害 +8%、暴擊 +2；代價：DEF −15%",
              [B("bCritAtkRate", 8), B("bCritical", 2), B("bDefRate", -15)]),
            n(10, "暈眩抗性", "small", 1, "bResEff", 5, "暈眩抗性 +5%", [B2("bResEff", "Eff_Stun", 500)]),
            n(11, "冰凍抗性", "small", 1, "bResEff", 5, "冰凍抗性 +5%", [B2("bResEff", "Eff_Freeze", 500)]),
            n(12, "沉默抗性", "small", 1, "bResEff", 5, "沉默抗性 +5%", [B2("bResEff", "Eff_Silence", 500)]),
            n(13, "幸運兒", "notable", 2, "bFlee2", 3, "完全迴避 +3", [B("bFlee2", 3)]),
            n(14, "命運庇護", "keystone", 3, "bResEff", 10, "暈眩／冰凍／石化／睡眠／沉默／詛咒抗性各 +10%；代價：暴擊 −5",
              [B2("bResEff", e, 1000) for e in ("Eff_Stun", "Eff_Freeze", "Eff_Stone", "Eff_Sleep", "Eff_Silence", "Eff_Curse")]
              + [B("bCritical", -5)]),
        ] + small3([15, 16], "幸運迴避", "bFlee2", 1, "完全迴避 +1") + small3([17, 18], "幸運", "bLuk", 1, "LUK +1") + [
            n(19, "掠奪者", "notable", 2, "bHPGainValue", 30, "物理擊殺回 HP +30、魔法擊殺回 SP +3",
              [B("bHPGainValue", 30), B("bMagicSPGainValue", 3)]),
            n(20, "命運精通", "notable", 3, "bLuk", 3, "LUK +3、暴擊 +2", [B("bLuk", 3), B("bCritical", 2)]),
        ],
        "fillers": ["HP", "SP", "HP", "SP", "HP", "SP", "HP", "SP", "HP", "SP"],
    },
    {
        "s": 4, "key": "int", "angle": 180, "next": 3,
        "nodes": small3([1, 2, 3], "智力", "bInt", 1, "INT +1") + [
            n(4, "奧術", "notable", 2, "bMatkRate", 2, "MATK +2%", [B("bMatkRate", 2)]),
        ] + small3([5, 6, 7], "魔力強化", "bMatkRate", 1, "MATK +1%") + [
            n(8, "元素共鳴", "notable", 2, "bInt", 2, "INT +2、MATK +1%", [B("bInt", 2), B("bMatkRate", 1)]),
            n(9, "賢者之證", "keystone", 3, "bMatkRate", 6, "MATK +6%；代價：最大HP −10%",
              [B("bMatkRate", 6), B("bMaxHPrate", -10)]),
        ] + small3([10, 11, 12], "魔力", "bMaxSPrate", 2, "最大SP +2%") + [
            n(13, "聖光", "notable", 2, "bHealPower", 5, "治癒類技能效果 +5%", [B("bHealPower", 5)]),
            n(14, "靜謐詠唱", "keystone", 3, "bNoCastCancel", 1, "詠唱不被打斷（攻城戰無效）；代價：詠唱時間 +15%",
              [B("bNoCastCancel", 1), B("bCastrate", 15)]),
        ] + small3([15, 16], "魔防", "bMdef", 2, "MDEF +2") + small3([17, 18], "冥想", "bSPrecovRate", 5, "SP 自然恢復 +5%") + [
            n(19, "破魔", "notable", 2, "bIgnoreMdefRaceRate", 8, "魔法無視魔防 8%（全種族）",
              [B2("bIgnoreMdefRaceRate", "RC_All", 8)]),
            n(20, "奧術精通", "notable", 3, "bInt", 3, "INT +3、最大SP +3%", [B("bInt", 3), B("bMaxSPrate", 3)]),
        ],
        "fillers": ["SP", "MDEF", "SP", "SP", "MDEF", "SP", "MDEF", "SP", "SP", "MDEF"],
    },
    {
        "s": 3, "key": "dex", "angle": 240, "next": 2,
        "nodes": small3([1, 2, 3], "靈巧", "bDex", 1, "DEX +1") + [
            n(4, "專注", "notable", 2, "bHit", 10, "HIT +10", [B("bHit", 10)]),
        ] + small3([5, 6, 7], "遠程強化", "bLongAtkRate", 1, "遠程物理傷害 +1%") + [
            n(8, "穿雲", "notable", 2, "bLongAtkRate", 2, "遠程物理傷害 +2%、HIT +5", [B("bLongAtkRate", 2), B("bHit", 5)]),
            n(9, "鷹眼", "keystone", 3, "bLongAtkRate", 7, "遠程物理傷害 +7%；代價：近戰物理傷害 −10%",
              [B("bLongAtkRate", 7), B("bShortAtkRate", -10)]),
        ] + small3([10, 11, 12], "速唸", "bCastrate", -1, "詠唱時間 −1%") + [
            n(13, "流暢", "notable", 2, "bDelayrate", -3, "技能後延遲 −3%", [B("bDelayrate", -3)]),
            n(14, "精密施法", "keystone", 3, "bCastrate", -8, "詠唱時間 −8%；代價：最大SP −10%",
              [B("bCastrate", -8), B("bMaxSPrate", -10)]),
        ] + small3([15, 16], "精準", "bHit", 4, "HIT +4") + small3([17, 18], "靈巧", "bDex", 1, "DEX +1") + [
            n(19, "獵人直覺", "notable", 2, "bPerfectHitRate", 5, "物理攻擊 5% 機率無視 FLEE 必中", [B("bPerfectHitRate", 5)]),
            n(20, "精準精通", "notable", 3, "bDex", 3, "DEX +3、HIT +5", [B("bDex", 3), B("bHit", 5)]),
        ],
        "fillers": ["HP", "SP", "HP", "SP", "HP", "SP", "HP", "SP", "HP", "SP"],
    },
    {
        "s": 2, "key": "agi", "angle": 300, "next": 1,
        "nodes": small3([1, 2, 3], "敏捷", "bAgi", 1, "AGI +1") + [
            n(4, "輕身", "notable", 2, "bAspdRate", 2, "ASPD +2%", [B("bAspdRate", 2)]),
        ] + small3([5, 6, 7], "閃避", "bFlee", 4, "FLEE +4") + [
            n(8, "殘影", "notable", 2, "bFlee2", 3, "完全迴避 +3", [B("bFlee2", 3)]),
            n(9, "幻影步", "keystone", 3, "bFlee", 20, "FLEE +20、完全迴避 +2；代價：最大HP −10%",
              [B("bFlee", 20), B("bFlee2", 2), B("bMaxHPrate", -10)]),
        ] + small3([10, 11, 12], "疾速", "bAspdRate", 1, "ASPD +1%") + [
            n(13, "連擊", "notable", 2, "bAspdRate", 1, "ASPD +1%、HIT +5", [B("bAspdRate", 1), B("bHit", 5)]),
            n(14, "疾風之刃", "keystone", 3, "bAspdRate", 4, "ASPD +4%；代價：受到近戰物理傷害 +5%",
              [B("bAspdRate", 4), B("bNearAtkDef", -5)]),
        ] + small3([15, 16], "靈動", "bFlee", 3, "FLEE +3") + small3([17, 18], "敏捷", "bAgi", 1, "AGI +1") + [
            n(19, "避風", "notable", 2, "bLongAtkDef", 4, "受到遠程物理傷害 −4%", [B("bLongAtkDef", 4)]),
            n(20, "疾風精通", "notable", 3, "bAgi", 3, "AGI +3、ASPD +1%", [B("bAgi", 3), B("bAspdRate", 1)]),
        ],
        "fillers": ["HP", "DEF1", "HP", "SP", "HP", "HP", "DEF1", "HP", "SP", "HP"],
    },
]

# 橋節點：自己這一區的 s19 → 橋 → 順時針下一區的 s03
BRIDGES = {
    1: (701, "鬥士", "bStr", 1, "STR +1、VIT +1、最大HP +1%", [B("bStr", 1), B("bVit", 1), B("bMaxHPrate", 1)]),
    6: (702, "藥師", "bVit", 1, "VIT +1、LUK +1、藥水回復量 +5%", [B("bVit", 1), B("bLuk", 1), B("bAddItemHealRate", 5)]),
    5: (703, "祕術賭徒", "bLuk", 1, "LUK +1、INT +1、MATK +1%", [B("bLuk", 1), B("bInt", 1), B("bMatkRate", 1)]),
    4: (704, "魔導射手", "bInt", 1, "INT +1、DEX +1、詠唱時間 −2%", [B("bInt", 1), B("bDex", 1), B("bCastrate", -2)]),
    3: (705, "游俠", "bDex", 1, "DEX +1、AGI +1、遠程物理傷害 +1%", [B("bDex", 1), B("bAgi", 1), B("bLongAtkRate", 1)]),
    2: (706, "劍舞", "bAgi", 1, "AGI +1、STR +1、ASPD +1%", [B("bAgi", 1), B("bStr", 1), B("bAspdRate", 1)]),
}


def rot(p, deg):
    a = math.radians(deg)
    x, y = p
    return (round((x * math.cos(a) - y * math.sin(a)) * SCALE), round((x * math.sin(a) + y * math.cos(a)) * SCALE))


def main():
    nodes = {}
    links = set()

    def link(a, b):
        links.add((min(a, b), max(a, b)))

    nodes[1] = {"id": 1, "name": "天賦起點", "type": "start", "x": 0, "y": 0, "cost": 0, "stat": "", "val": 0,
                "desc": "", "effects": []}

    def sid(sec, slot):
        return 1 if slot == 0 else sec["s"] * 100 + slot

    for sec in SECTORS:
        assert len(sec["nodes"]) == 20 and len(sec["fillers"]) == len(FILLER_EDGES)
        for d in sec["nodes"]:
            i = sid(sec, d["slot"])
            x, y = rot(SLOT_POS[d["slot"]], sec["angle"])
            nodes[i] = {"id": i, "name": d["name"], "type": d["type"], "x": x, "y": y, "cost": d["cost"],
                        "stat": d["stat"], "val": d["val"], "desc": d["desc"], "effects": d["effects"],
                        "branch": sec["key"]}
        edges = list(SLOT_LINKS)
        for k, (a, b) in enumerate(FILLER_EDGES):
            edges.remove((a, b))
            fid = sec["s"] * 100 + 50 + k + 1
            name, stat, val, desc = FILL[sec["fillers"][k]]
            pa, pb = rot(SLOT_POS[a], sec["angle"]), rot(SLOT_POS[b], sec["angle"])
            nodes[fid] = {"id": fid, "name": name, "type": "minor", "x": round((pa[0] + pb[0]) / 2),
                          "y": round((pa[1] + pb[1]) / 2), "cost": 1, "stat": stat, "val": val, "desc": desc,
                          "effects": [B(stat, val)], "branch": sec["key"]}
            link(sid(sec, a), fid)
            link(fid, sid(sec, b))
        for a, b in edges:
            link(sid(sec, a), sid(sec, b))
        for k, (anchor, deg, first, step) in enumerate(SPURS):
            ax, ay = SLOT_POS[anchor]
            prev = sid(sec, anchor)
            for j, hp in enumerate(HP_RAMP):
                d = first + step * j
                lp = (ax + d * math.cos(math.radians(deg)), ay + d * math.sin(math.radians(deg)))
                x, y = rot(lp, sec["angle"])
                hid = sec["s"] * 100 + 61 + k * len(HP_RAMP) + j
                if k < HP_SPURS:
                    name, stat, val, desc = "HP +%d" % hp, "bMaxHP", hp, "最大HP +%d" % hp
                else:
                    name, stat, val, desc = STAT_SPURS[sec["s"]][k - HP_SPURS]
                nodes[hid] = {"id": hid, "name": name, "type": "minor", "x": x, "y": y, "cost": 1,
                              "stat": stat, "val": val, "desc": desc,
                              "effects": [B(stat, val)], "branch": sec["key"]}
                link(prev, hid)
                prev = hid
        if sec["s"] in SKILL_SLOTS:
            kid, slot = SKILL_SLOTS[sec["s"]]
            x, y = rot(SKILL_SLOT_POS, sec["angle"])
            nodes[kid] = {"id": kid, "name": "技能格 " + "I" * slot, "type": "skillslot",
                          "slot": slot, "x": x, "y": y, "cost": SKILL_SLOT_COST, "stat": "", "val": 0,
                          "req": SKILL_SLOT_REQ[slot],
                          "desc": "需先在天賦樹點亮合計 %d 點的節點（不含技能升級）才能開啟"
                                  % SKILL_SLOT_REQ[slot],
                          "effects": [], "branch": "skill"}
            link(sid(sec, 4), kid)
        bid, name, stat, val, desc, eff = BRIDGES[sec["s"]]
        x, y = rot(BRIDGE_POS, sec["angle"])
        nodes[bid] = {"id": bid, "name": name, "type": "notable", "x": x, "y": y, "cost": 2, "stat": stat,
                      "val": val, "desc": desc, "effects": eff, "branch": "neutral"}
        link(sid(sec, 19), bid)
        link(bid, sec["next"] * 100 + 3)

    adj = {i: set() for i in nodes}
    for a, b in links:
        assert a in nodes and b in nodes, (a, b)
        adj[a].add(b)
        adj[b].add(a)
    seen, stack = {1}, [1]
    while stack:
        for m in adj[stack.pop()]:
            if m not in seen:
                seen.add(m)
                stack.append(m)
    assert len(seen) == len(nodes), "有節點連不到起點"

    out = []
    for i in sorted(nodes):
        d = dict(nodes[i])
        d["links"] = sorted(adj[i])
        out.append(d)

    here = os.path.dirname(os.path.abspath(__file__))
    if "--web" in sys.argv:
        data = {"meta": {"version": 2, "root": 1, "keystone_max": KEYSTONE_MAX,
                         "note": "完整版天賦樹（build_preview.py --web 產生；改完跑 gen_talent.py）"},
                "nodes": out}
        path = os.path.join(here, "..", "web", "talent_nodes.json")
    else:
        data = {"meta": {"version": 2, "root": 1, "preview": True, "keystone_max": KEYSTONE_MAX,
                         "note": "完整版草案＋過渡格預覽（build_preview.py 產生；非正式資料）"},
                "nodes": out}
        path = os.path.join(here, "talent_nodes.json")
    with open(path, "w", encoding="utf-8") as f:
        f.write("{\n  \"meta\": " + json.dumps(data["meta"], ensure_ascii=False) + ",\n  \"nodes\": [\n")
        f.write(",\n".join("    " + json.dumps(d, ensure_ascii=False) for d in out))
        f.write("\n  ]\n}\n")

    cnt = {}
    for d in out:
        cnt[d["type"]] = cnt.get(d["type"], 0) + 1
    tot = {}
    for d in out:
        if d["type"] == "minor":
            tot[d["stat"]] = tot.get(d["stat"], 0) + d["val"]
    print("節點", len(out), cnt, "全樹總花費", sum(d["cost"] for d in out))
    print("過渡格全滿合計", tot)
    hp_nodes = [d for d in out if d["type"] == "minor" and d["stat"] == "bMaxHP"]
    print("HP 小格 %d 格、花 %d 點、全滿 HP +%d" % (len(hp_nodes), sum(d["cost"] for d in hp_nodes),
                                            sum(d["val"] for d in hp_nodes)))
    # 版面檢查：節點太近、連線交叉
    pos = {d["id"]: (d["x"], d["y"]) for d in out}
    ids = sorted(pos)
    close = []
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            dd = math.hypot(pos[a][0] - pos[b][0], pos[a][1] - pos[b][1])
            if dd < 60:
                close.append((round(dd), a, b))
    print("距離 < 60 的節點對", sorted(close)[:15], "共", len(close))

    def cross(p1, p2, p3, p4):
        def o(a, b, c):
            return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        return o(p1, p2, p3) * o(p1, p2, p4) < 0 and o(p3, p4, p1) * o(p3, p4, p2) < 0
    el = sorted(links)
    xs = []
    for i, (a, b) in enumerate(el):
        for c, e in el[i + 1:]:
            if len({a, b, c, e}) == 4 and cross(pos[a], pos[b], pos[c], pos[e]):
                xs.append(((a, b), (c, e)))
    print("交叉連線", xs[:10], "共", len(xs))


if __name__ == "__main__":
    main()
