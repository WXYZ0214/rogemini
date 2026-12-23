# -*- coding: utf-8 -*-
"""mob_db 欄位定義：對應 src/map/mob.cpp MobDatabase::parseBodyNode。"""

from __future__ import annotations

# (key, 繁中標籤, 說明, 預設值顯示字串, 型別)
# 型別: int / str / choice / map_bool / drops / mvp_drops
FIELD_DEFS = [
    ("Id", "魔物 ID", "唯一編號。新增時必填。", "", "int"),
    ("AegisName", "伺服器名稱", "腳本／查詢用，勿含空白。新增必填。", "", "str"),
    ("Name", "顯示名稱", "英文／顯示名稱。新增必填。", "", "str"),
    ("JapaneseName", "日文名稱", "未填時預設等於 Name。", "(=Name)", "str"),
    ("Level", "等級", "魔物等級。", "1", "int"),
    ("Hp", "生命值", "最大 HP。", "1", "int"),
    ("Sp", "魔力值", "最大 SP。", "1", "int"),
    ("BaseExp", "基礎經驗", "擊殺基礎經驗。", "0", "int"),
    ("JobExp", "職業經驗", "擊殺職業經驗。", "0", "int"),
    ("MvpExp", "MVP 經驗", "MVP 經驗（有值通常視為 MVP）。", "0", "int"),
    ("Attack", "攻擊力", "Pre-Re：最小攻擊。", "0", "int"),
    ("Attack2", "攻擊力2", "Pre-Re：最大攻擊。", "0", "int"),
    ("Defense", "物理防禦", "減少近戰／遠距物理傷害。", "0", "int"),
    ("MagicDefense", "魔法防禦", "減少魔法傷害。", "0", "int"),
    ("Resistance", "物理抗性", "進階抗性欄位。", "0", "int"),
    ("MagicResistance", "魔法抗性", "進階抗性欄位。", "0", "int"),
    ("Str", "力量", "影響攻擊。", "1", "int"),
    ("Agi", "敏捷", "影響迴避。", "1", "int"),
    ("Vit", "體質", "影響防禦。", "1", "int"),
    ("Int", "智力", "影響魔攻。", "1", "int"),
    ("Dex", "靈巧", "影響命中。", "1", "int"),
    ("Luk", "幸運", "影響完全迴避等。", "1", "int"),
    ("AttackRange", "攻擊範圍", "普攻距離。", "0", "int"),
    ("SkillRange", "技能範圍", "技能施放範圍。", "0", "int"),
    ("ChaseRange", "追擊範圍", "追擊距離。", "0", "int"),
    ("Size", "體型", "小／中／大。內部 YAML 仍存 Small／Medium／Large。", "Small", "choice"),
    ("Race", "種族", "無形／不死／動物等。內部仍存英文鍵。", "Formless", "choice"),
    ("Element", "屬性", "無／水／地／火等。內部仍存英文鍵。", "Neutral", "choice"),
    ("ElementLevel", "屬性等級", "1～4。", "1", "int"),
    ("WalkSpeed", "行走速度", "數值愈大愈慢。", "DEFAULT_WALK_SPEED", "int"),
    ("AttackDelay", "攻擊延遲", "攻擊間隔（adelay）。", "0", "int"),
    ("AttackMotion", "攻擊動畫", "攻擊動作時間（amotion）。", "0", "int"),
    ("DamageMotion", "受傷動畫", "受傷動作時間（dmotion）。", "0", "int"),
    ("DamageTaken", "受傷倍率", "受到傷害比率，預設 100。", "100", "int"),
    ("Ai", "AI 類型", "Aegis AI 字串，如 06、09、21。", "06", "str"),
    ("Class", "分類", "一般／Boss／守護等。內部仍存英文鍵。", "Normal", "choice"),
]

SIZE_CHOICES = ["Small", "Medium", "Large"]
RACE_CHOICES = [
    "Formless", "Undead", "Brute", "Plant", "Insect", "Fish", "Demon",
    "Demihuman", "Angel", "Dragon", "Player",
]
ELEMENT_CHOICES = [
    "Neutral", "Water", "Earth", "Fire", "Wind", "Poison",
    "Holy", "Dark", "Ghost", "Undead",
]
CLASS_CHOICES = ["Normal", "Boss", "Guardian", "Battlefield", "Event"]

SIZE_LABELS = {
    "Small": "小",
    "Medium": "中",
    "Large": "大",
}
RACE_LABELS = {
    "Formless": "無形",
    "Undead": "不死",
    "Brute": "動物",
    "Plant": "植物",
    "Insect": "昆蟲",
    "Fish": "魚貝",
    "Demon": "惡魔",
    "Demihuman": "人形",
    "Angel": "天使",
    "Dragon": "龍族",
    "Player": "玩家",
}
ELEMENT_LABELS = {
    "Neutral": "無",
    "Water": "水",
    "Earth": "地",
    "Fire": "火",
    "Wind": "風",
    "Poison": "毒",
    "Holy": "聖",
    "Dark": "暗",
    "Ghost": "念",
    "Undead": "不死",
}
CLASS_LABELS = {
    "Normal": "一般",
    "Boss": "Boss",
    "Guardian": "守護者",
    "Battlefield": "戰場",
    "Event": "活動",
}

# 常見 Modes（MD_* 去掉前綴）；可自由增刪 key
COMMON_MODES = [
    "CanMove", "Looter", "Aggressive", "Assist", "CastSensorIdle", "Boss",
    "Plant", "CanAttack", "Detector", "CastSensorChase", "ChangeChase",
    "Angry", "ChangeTargetMelee", "ChangeTargetChase", "TargetWeak",
    "RandomTarget", "IgnoreMelee", "IgnoreMagic", "IgnoreRanged",
    "Mvp", "IgnoreMisc", "KnockBackImmune", "TeleportBlock", "FixedItemDrop",
    "StatusImmune", "SkillImmune",
]

MODE_LABELS = {
    "CanMove": "可移動",
    "Looter": "拾取物品",
    "Aggressive": "好戰",
    "Assist": "援護",
    "CastSensorIdle": "閒置感知施法",
    "Boss": "Boss 模式",
    "Plant": "植物模式",
    "CanAttack": "可攻擊",
    "Detector": "偵測隱匿",
    "CastSensorChase": "追擊感知施法",
    "ChangeChase": "改變追擊",
    "Angry": "易怒",
    "ChangeTargetMelee": "近戰換目標",
    "ChangeTargetChase": "追擊換目標",
    "TargetWeak": "優先弱者",
    "RandomTarget": "隨機目標",
    "IgnoreMelee": "無視近戰",
    "IgnoreMagic": "無視魔法",
    "IgnoreRanged": "無視遠距",
    "Mvp": "MVP",
    "IgnoreMisc": "無視雜項",
    "KnockBackImmune": "擊退免疫",
    "TeleportBlock": "禁止傳送",
    "FixedItemDrop": "固定掉落",
    "StatusImmune": "狀態免疫",
    "SkillImmune": "技能免疫",
}

# RaceGroups 常見 key（RC2_*）
COMMON_RACE_GROUPS = [
    "Goblin", "Kobold", "Orc", "Golem", "Guardian", "Ninja", "Gvg", "Battlefield",
    "Treasure", "Biolab", "Manuk", "Splendide", "Scaraba", "Malangdo",
    "ClassChange", "Hidden",
]

RACE_GROUP_LABELS = {
    "Goblin": "哥布林",
    "Kobold": "科布德",
    "Orc": "獸人",
    "Golem": "石魔",
    "Guardian": "守護者",
    "Ninja": "忍者",
    "Gvg": "GvG",
    "Battlefield": "戰場",
    "Treasure": "寶箱",
    "Biolab": "生化",
    "Manuk": "瑪努克",
    "Splendide": "斯普倫迪德",
    "Scaraba": "甲蟲",
    "Malangdo": "馬朗島",
    "ClassChange": "轉職相關",
    "Hidden": "隱藏",
}


def choice_display(key: str, labels: dict[str, str]) -> str:
    """英文鍵 → 下拉顯示（繁中＋鍵）。"""
    zh = labels.get(key, key)
    if zh == key:
        return key
    return f"{zh}（{key}）"


def choice_values(keys: list[str], labels: dict[str, str]) -> list[str]:
    return [choice_display(k, labels) for k in keys]


def choice_key_from_display(display: str, keys: list[str], labels: dict[str, str]) -> str:
    """下拉選中值 → YAML 英文鍵。"""
    raw = (display or "").strip()
    if not raw:
        return ""
    if raw in keys:
        return raw
    for k in keys:
        if choice_display(k, labels) == raw:
            return k
        if labels.get(k) == raw:
            return k
    # 容錯：使用者手動打英文鍵
    for k in keys:
        if k.lower() == raw.lower():
            return k
    return raw


def mode_label(key: str) -> str:
    zh = MODE_LABELS.get(key)
    return f"{zh}（{key}）" if zh else key


def race_group_label(key: str) -> str:
    zh = RACE_GROUP_LABELS.get(key)
    return f"{zh}（{key}）" if zh else key


SCALAR_KEYS = {f[0] for f in FIELD_DEFS}
SPECIAL_KEYS = {"RaceGroups", "Modes", "Drops", "MvpDrops"}
