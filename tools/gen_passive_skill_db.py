#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
由 tools/fr_passive_defs.py 產生 11 招通用被動技能的三端資料（可重複執行、具幂等性）
=================================================================================
1. db/import/skill_db.yml ＋ db/import-tmpl/skill_db.yml（雙寫 9508～9518）
2. db/import/item_db.yml ＋ db/import-tmpl/item_db.yml（雙寫 39192～39202）

用法： python3 tools/gen_passive_skill_db.py
特性：已存在相同技能／道具 ID 時只做「更新該區塊」＝直接跳過並提示，不會重複插入。
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fr_passive_defs import SKILLS  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL_DB = ("db/import/skill_db.yml", "db/import-tmpl/skill_db.yml")
ITEM_DB = ("db/import/item_db.yml", "db/import-tmpl/item_db.yml")
SKILL_ANCHOR = "    Status: Fr_Sword_Wave\n"
ITEM_ANCHOR = '      dispbottom "學會了「劍氣波」！";\n'


def skill_block() -> str:
    out = [
        "\n",
        "  # =============================================================\n",
        "  # FreeRO 自創：11 招「通用被動技能」（全職業可學；技能書 39192～39202 永久學會）\n",
        "  # 純被動：Type: None／TargetType: Passive；Flags.IsQuest 對齊 ALL_INCCARRY\n",
        "  #   → 非職業樹技、不佔技能點；客戶端「已學會且不在職業樹」自動進技能窗「其他」分頁。\n",
        "  # 加成寫在 src/map/status.cpp：status_get_hpbonus／status_get_spbonus／\n",
        "  #   status_calc_weight／status_calc_pc_sub（各招獨立判定、可疊加，等級固定 1、永久有效）。\n",
        "  # =============================================================\n",
    ]
    for s in SKILLS:
        out.append("  # %d %s（技能書 %d）：%s\n" % (s["sid"], s["title"], s["book_id"], s["effect_yaml"]))
        out.append("  - Id: %d\n" % s["sid"])
        out.append("    Name: %s\n" % s["name"])
        out.append("    Description: %s\n" % s["title"])
        out.append("    MaxLevel: 1\n")
        out.append("    Type: None\n")
        out.append("    TargetType: Passive\n")
        out.append("    Flags:\n")
        out.append("      IsQuest: true\n")
    return "".join(out)


def item_block() -> str:
    out = [
        "  #=============================================================\n",
        "  # 39192～39202 通用被動技能書組（11 本）：使用後永久學會 FR_PASSIVE_*（9508～9518）\n",
        "  # 全職業可學（Jobs: All）；已學會 → 退還書本並提示（防呆）；消耗書\n",
        "  #=============================================================\n",
    ]
    for s in SKILLS:
        out.append("  - Id: %d\n" % s["book_id"])
        out.append("    AegisName: %s\n" % s["book_aegis"])
        out.append("    Name: %s技能書\n" % s["title"])
        out.append("    Type: Usable\n")
        out.append("    Buy: 10\n")
        out.append("    Weight: 10\n")
        out.append("    Jobs:\n")
        out.append("      All: true\n")
        out.append("    Classes:\n")
        out.append("      All: true\n")
        out.append("    Script: |\n")
        out.append('      if (getskilllv("%s") > 0) {\n' % s["name"])
        out.append("        getitem %d,1;\n" % s["book_id"])
        out.append('        dispbottom "你已經學會「%s」了。";\n' % s["title"])
        out.append("        end;\n")
        out.append("      }\n")
        out.append('      skill "%s",1,SKILL_PERM_GRANT;\n' % s["name"])
        out.append("      specialeffect2 %s;\n" % s["ef"])
        out.append('      dispbottom "學會了「%s」！";\n' % s["title"])
    return "".join(out)


def append_block(path: str, anchor: str, block: str, marker: str) -> None:
    data = open(path, "rb").read().decode("utf-8")
    if marker in data:
        print("  跳過（已存在）：%s" % path)
        return
    if data.count(anchor) != 1:
        raise SystemExit("!! 找不到唯一錨點：%s（%d 次）" % (path, data.count(anchor)))
    new = data.replace(anchor, anchor + block)
    open(path, "wb").write(new.encode("utf-8"))
    print("  更新：%s（+%d bytes）" % (path, len(block.encode("utf-8"))))


def main() -> None:
    print("① 技能資料庫（skill_db.yml 雙寫）")
    for p in SKILL_DB:
        append_block(os.path.join(ROOT, p), SKILL_ANCHOR, skill_block(), "FR_PASSIVE_WEIGHT")
    print("② 道具資料庫（item_db.yml 雙寫）")
    for p in ITEM_DB:
        append_block(os.path.join(ROOT, p), ITEM_ANCHOR, item_block(), "FR_Passive_Weight_Book")
    print("完成。建議以 python3 -c \"import yaml\" 或 map-server 啟動訊息確認格式。")


if __name__ == "__main__":
    main()
