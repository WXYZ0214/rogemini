# -*- coding: utf-8 -*-
"""Generate peregrine item_db + item_combos snippets and patch import/tmpl."""
from __future__ import annotations

from itertools import combinations
from pathlib import Path

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")

ITEM_SNIPPET = r'''
#=============================================================
# 弓手系套裝「游隼裝」〔服飾帽＋影子五件〕39137～39142
# Jobs：Archer／Hunter／Bard／Dancer＋Classes All（含神射手／搞笑／冷豔／Baby）
# 39137 Shadow_Weapon；39138 Costume_Head_Top；39139 Shadow_Armor；
# 39140 Shadow_Shield；39141 Shadow_Shoes；39142 Shadow_Right_Accessory。
# 階梯：2件 HP/SP+12%；4件 遠程傷+8%；6件 移速+30%＋三重矢 FR_TRIPLE_ARROW
#=============================================================
  - Id: 39137
    AegisName: Peregrine_Bow
    Name: 游隼長弓
    Type: Shadowgear
    Buy: 0
    Sell: 0
    Weight: 0
    Attack: 0
    Jobs:
      Archer: true
      Hunter: true
      Bard: true
      Dancer: true
    Classes:
      All: true
    Locations:
      Shadow_Weapon: true
    EquipLevelMin: 40
    Refineable: false
    Trade:
      NoSell: true
    Script: |
      bonus bHit,8;
      bonus bLongAtkRate,3;
  - Id: 39138
    AegisName: Peregrine_Hat
    Name: 游隼帽子
    Type: Armor
    Buy: 0
    Sell: 0
    Weight: 0
    Jobs:
      Archer: true
      Hunter: true
      Bard: true
      Dancer: true
    Classes:
      All: true
    Locations:
      Costume_Head_Top: true
    ArmorLevel: 1
    EquipLevelMin: 40
    Refineable: false
    View: 2833
    Trade:
      NoSell: true
    Script: |
      bonus2 bSPRegenRate,8,12000;
  - Id: 39139
    AegisName: Peregrine_Armor
    Name: 游隼衣服
    Type: Shadowgear
    Buy: 0
    Sell: 0
    Weight: 0
    Jobs:
      Archer: true
      Hunter: true
      Bard: true
      Dancer: true
    Classes:
      All: true
    Locations:
      Shadow_Armor: true
    EquipLevelMin: 40
    Refineable: false
    Trade:
      NoSell: true
    Script: |
      bonus2 bHPRegenRate,30,12000;
      bonus bAddItemHealRate,10;
  - Id: 39140
    AegisName: Peregrine_Muffler
    Name: 游隼披肩
    Type: Shadowgear
    Buy: 0
    Sell: 0
    Weight: 0
    Jobs:
      Archer: true
      Hunter: true
      Bard: true
      Dancer: true
    Classes:
      All: true
    Locations:
      Shadow_Shield: true
    EquipLevelMin: 40
    Refineable: false
    Trade:
      NoSell: true
    Script: |
      bonus bFlee,5;
      bonus bDex,1;
  - Id: 39141
    AegisName: Peregrine_Boots
    Name: 游隼鞋子
    Type: Shadowgear
    Buy: 0
    Sell: 0
    Weight: 0
    Jobs:
      Archer: true
      Hunter: true
      Bard: true
      Dancer: true
    Classes:
      All: true
    Locations:
      Shadow_Shoes: true
    EquipLevelMin: 40
    Refineable: false
    Trade:
      NoSell: true
    Script: |
      bonus bSpeedRate,20;
  - Id: 39142
    AegisName: Peregrine_Earring
    Name: 游隼耳環
    Type: Shadowgear
    Buy: 0
    Sell: 0
    Weight: 0
    Jobs:
      Archer: true
      Hunter: true
      Bard: true
      Dancer: true
    Classes:
      All: true
    Locations:
      Shadow_Right_Accessory: true
    EquipLevelMin: 40
    Refineable: false
    Trade:
      NoSell: true
    Script: |
      bonus bDex,2;
'''

SKILL_SNIPPET = r'''
  # FreeRO 自創：游隼六件「三重矢」（對齊二連矢 Multi_Hit；HitCount=3；單段=二連矢Lv10）
  - Id: 10052
    Name: FR_TRIPLE_ARROW
    Description: 三重矢
    MaxLevel: 1
    Type: Weapon
    TargetType: Attack
    Flags:
      AlterRangeVulture: true
    Range: -9
    Hit: Multi_Hit
    HitCount: 3
    Element: Weapon
    Duration1: 100
    CastTime: 0
    AfterCastActDelay: 0
    Cooldown: 500
    Requires:
      SpCost: 15
      Weapon:
        Bow: true
      Ammo:
        Arrow: true
      AmmoAmount: 1
'''


def build_combos() -> str:
    names = [
        "Peregrine_Bow",
        "Peregrine_Hat",
        "Peregrine_Armor",
        "Peregrine_Muffler",
        "Peregrine_Boots",
        "Peregrine_Earring",
    ]
    ids = "39137,39138,39139,39140,39141,39142"

    def block(n: int, script: list[str]) -> str:
        lines = ["  - Combos:"]
        for c in combinations(names, n):
            lines.append("      - Combo:")
            for name in c:
                lines.append(f"          - {name}")
        lines.append("    Script: |")
        for s in script:
            lines.append(f"      {s}")
        return "\n".join(lines)

    parts = [
        "  # 弓手系套裝「游隼裝」階梯（服飾帽＋影子五件；2/4/6；移速方案A；4件α遠程+8%）",
        block(
            2,
            [
                f".@pg = isequippedcnt({ids});",
                "if (.@pg == 2) {",
                "\tbonus bMaxHPrate,12;",
                "\tbonus bMaxSPrate,12;",
                "}",
            ],
        ),
        block(
            4,
            [
                f".@pg = isequippedcnt({ids});",
                "if (.@pg == 4) {",
                "\tbonus bMaxHPrate,12;",
                "\tbonus bMaxSPrate,12;",
                "\tbonus bLongAtkRate,8;",
                "}",
            ],
        ),
        block(
            6,
            [
                "bonus bMaxHPrate,12;",
                "bonus bMaxSPrate,12;",
                "bonus bLongAtkRate,8;",
                "bonus bSpeedRate,30;",
                "// 六件核心：三重矢（脫下 status_calc 會清臨時技能）",
                'skill "FR_TRIPLE_ARROW",1;',
            ],
        ),
    ]
    return "\n\n".join(parts) + "\n"


def patch_file(path: Path, marker: str, insert: str, already: str) -> None:
    raw = path.read_bytes()
    # strip BOM for search but preserve on write
    bom = b""
    if raw.startswith(b"\xef\xbb\xbf"):
        bom = raw[:3]
        text = raw[3:].decode("utf-8")
    else:
        text = raw.decode("utf-8")
    if already in text:
        print("skip already", path.name, already)
        return
    if marker not in text:
        raise SystemExit(f"marker missing in {path}: {marker!r}")
    # insert BEFORE marker (marker is next section)
    text = text.replace(marker, insert.rstrip() + "\n\n" + marker, 1)
    path.write_bytes(bom + text.encode("utf-8"))
    print("patched", path)


def append_before_eof_or_marker(path: Path, insert: str, already: str, markers: list[str]) -> None:
    raw = path.read_bytes()
    bom = b""
    if raw.startswith(b"\xef\xbb\xbf"):
        bom = raw[:3]
        text = raw[3:].decode("utf-8")
    else:
        text = raw.decode("utf-8")
    if already in text:
        print("skip already", path.name, already)
        return
    idx = -1
    used = None
    for m in markers:
        i = text.find(m)
        if i >= 0 and (idx < 0 or i < idx):
            idx = i
            used = m
    if idx < 0:
        # append at end
        text = text.rstrip() + "\n" + insert.rstrip() + "\n"
        print("appended EOF", path)
    else:
        text = text[:idx] + insert.rstrip() + "\n\n" + text[idx:]
        print("inserted before", used, path)
    path.write_bytes(bom + text.encode("utf-8"))


def main() -> None:
    item = ITEM_SNIPPET.strip("\n") + "\n"
    combos = build_combos()
    skill = SKILL_SNIPPET.strip("\n") + "\n"

    # item_db: insert before Falconer section
    for rel in ("db/import/item_db.yml", "db/import-tmpl/item_db.yml"):
        append_before_eof_or_marker(
            ROOT / rel,
            item,
            "Peregrine_Bow",
            [
                "#=============================================================\n# 鳥狩",
                "  - Id: 18985",
            ],
        )

    # item_combos: append before Falconer or at end of custom sets
    for rel in ("db/import/item_combos.yml", "db/import-tmpl/item_combos.yml"):
        append_before_eof_or_marker(
            ROOT / rel,
            combos,
            "Peregrine_Bow",
            [
                "  # 鳥狩",
                "          - Falconer_Flute",
            ],
        )

    # skill_db: after FR_IMPACT_STUN block — append at end is fine
    for rel in ("db/import/skill_db.yml", "db/import-tmpl/skill_db.yml"):
        path = ROOT / rel
        raw = path.read_bytes()
        bom = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
        text = raw[len(bom) :].decode("utf-8")
        if "FR_TRIPLE_ARROW" in text:
            print("skip already skill", path)
            continue
        if "FR_IMPACT_STUN" not in text:
            raise SystemExit(f"no FR_IMPACT in {path}")
        text = text.rstrip() + "\n" + skill
        path.write_bytes(bom + text.encode("utf-8"))
        print("appended skill", path)

    print("server yaml DONE")


if __name__ == "__main__":
    main()
