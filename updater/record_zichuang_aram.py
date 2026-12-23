# -*- coding: utf-8 -*-
from pathlib import Path

p = Path("自創.md")
text = p.read_text(encoding="utf-8")
entry = "| ARAM 單中大亂鬥 instance（測服） | instance_db **Id 13**「單中大亂鬥」（來源圖 `bat_b01`、3600 秒、閒置 300 秒、`NoNpc`、`NoMapFlag`）；入口 NPC `prontera,148,230`「ARAM 大亂鬥使者」；核心機制：全技能無詠唱＋獨立 CD、DOTA 戰場金幣跳錢（`@dota_gold`）、基地軍火商購買多蘭裝備、監視箭塔（1830 弓箭守衛＋1633 監視者）、核心要塞塔（1950 弓箭守衛＋1975 監視大師）、主堡水晶（1914/1915 Nexus）、中路聖光回血神石（踩點範圍回血 50% / SP 40%）；詳見 `ARAM大亂鬥.md` | `db/import/instance_db.yml`、`npc/custom/單中大亂鬥.txt` |\n"

if "ARAM 單中大亂鬥 instance" not in text:
    anchor = "| 綿綿島肉鴿 instance"
    pos = text.find(anchor)
    if pos != -1:
        text = text[:pos] + entry + text[pos:]
        p.write_text(text, encoding="utf-8")
        print("自創.md updated with ARAM entry!")
