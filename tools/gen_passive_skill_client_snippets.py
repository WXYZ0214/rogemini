#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
產生 11 招通用被動技能的「客戶端」片段（給 Windows 端套用）
===============================================================
輸出到 client_patch/11_passive_skills/：

  SkillID.snippet.lua            → 追加到 SkillID.lub 與 skillid.lua
  SkillInfoList.snippet.lub      → 追加到 SkillInfoList.lub
  SkillDescript.snippet.lub      → 追加到 SkillDescript.lub 與 skilldescript.lua
  iteminfo.snippet.lub           → 追加到 System/iteminfo_sak.lub
  SkillInfoList.icons.md         → 三套 UI 圖檔擺放清單

用法： python3 tools/gen_passive_skill_client_snippets.py
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fr_passive_defs import SKILLS  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "client_patch", "11_passive_skills")


def skill_id_snippet() -> str:
    # 純 ASCII 註解：SkillID.lub 其餘內容皆為 ASCII，套用腳本以 ASCII 寫回最安全
    lines = ["\n\t-- FreeRO custom passive skills 9508-9518 (books 39192-39202, SKILL_PERM_GRANT)\n"]
    for s in SKILLS:
        lines.append("\t%s = %d,\n" % (s["name"], s["sid"]))
    return "".join(lines)


def skill_info_snippet() -> str:
    out = []
    for s in SKILLS:
        out.append("\n\t[SKID.%s] = {\n" % s["name"])
        out.append('\t\t"%s",\n' % s["name"])          # 第一字串＝技能圖名 → texture\<UI>\item\<name>.bmp
        out.append('\t\tSkillName = "%s",\n' % s["title"])
        out.append("\t\tMaxLv = 1,\n")
        out.append("\t\tSpAmount = { 0 },\n")
        out.append("\t\tbSeperateLv = false,\n")
        out.append("\t\tAttackRange = { 1 }\n")
        out.append("\t},\n")
    return "".join(out)


def skill_descript_snippet() -> str:
    out = []
    for s in SKILLS:
        out.append("\n\t[SKID.%s] = {\n" % s["name"])
        body = list(s["desc"]) + ["被動技能：效果常駐，無需施放、不消耗 SP。"]
        for i, line in enumerate(body):
            comma = "," if i < len(body) - 1 else ""
            out.append('\t\t"%s"%s\n' % (line, comma))
        out.append("\t},\n")
    return "".join(out)


def iteminfo_snippet() -> str:
    out = []
    for s in SKILLS:
        out.append("[%d] = {\n" % s["book_id"])
        out.append('\t\tunidentifiedDisplayName = "%s技能書",\n' % s["title"])
        out.append('\t\tunidentifiedResourceName = "%s",\n' % s["book_res"])
        out.append("\t\tunidentifiedDescriptionName = {\n")
        out.append('\t\t\t"可以鑑定獲得詳細情報。"\n')
        out.append("\t\t},\n")
        out.append('\t\tidentifiedDisplayName = "%s技能書",\n' % s["title"])
        out.append('\t\tidentifiedResourceName = "%s",\n' % s["book_res"])
        out.append("\t\tidentifiedDescriptionName = {\n")
        body = ["使用後永久學會被動技能「%s」。" % s["title"], "%s。" % s["effect"]]
        body += list(s["desc"][1:]) + ["重量: ^77777710^000000"]
        for i, line in enumerate(body):
            comma = "," if i < len(body) - 1 else ""
            out.append('\t\t\t"%s"%s\n' % (line, comma))
        out.append("\t\t},\n")
        out.append("\t\tslotCount = 0,\n")
        out.append("\t\tClassNum = 0,\n")
        out.append("\t\tcostume = false\n")
        out.append("\t},\n")
    return "".join(out)


def icons_md() -> str:
    lines = ["# 11 招通用被動技能：客戶端圖檔擺放清單\n",
             "\n每個 `<UI>` 都要放（三套 UI 讀法見 `自創技能.md` §3.4）：\n",
             "\n| UI 資料夾（實際名稱） | 說明 |\n|---|---|\n",
             "| `유저인터페이스` | 韓文 Unicode |\n",
             "| `嶸盪檣攪檜蝶`（Win950 讀法） | 桌面客戶端 |\n",
             "| `嶸盪檣攪む檜蝶` | 桌面客戶端（含 U+F6F4 變體） |\n",
             "| `À¯ÀúÀÎÅÍÆäÀÌ½º` | 網頁 Latin-1 讀法 |\n",
             "\n## 檔案對照\n",
             "\n| 來源（本 repo） | 客戶端路徑 |\n|---|---|\n"]
    for s in SKILLS:
        lines.append("| `client_assets/%s/%s.bmp` | `texture\\<UI>\\item\\%s.bmp` |\n"
                     % (s["name"], s["name"], s["name"]))
        lines.append("| `client_assets/%s/%s.bmp` | `texture\\<UI>\\skillicon\\%s.bmp`（建議） |\n"
                     % (s["name"], s["name"], s["name"]))
        lines.append("| `client_assets/%s/%s.bmp` | `texture\\<UI>\\%s.bmp`（UI 根複本，建議） |\n"
                     % (s["name"], s["name"], s["name"]))
        lines.append("| `client_assets/%s/item/%s.bmp` | `texture\\<UI>\\item\\%s.bmp` |\n"
                     % (s["name"], s["book_res"], s["book_res"]))
        lines.append("| `client_assets/%s/item/%s.bmp` | `texture\\<UI>\\%s.bmp`（UI 根複本，建議） |\n"
                     % (s["name"], s["book_res"], s["book_res"]))
        lines.append("| `client_assets/%s/collection/%s.bmp` | `texture\\<UI>\\collection\\%s.bmp` |\n"
                     % (s["name"], s["book_res"], s["book_res"]))
    lines.append("\n> 注意：`texture\\<UI>\\item\\` 兩個檔案（技能圖 `FR_PASSIVE_*.bmp` 與書本圖 `fr_passive_*_book.bmp`）"
                 "檔名不可互換；書本圖名＝`item_db.yml` 的 `identifiedResourceName`。\n")
    lines.append("> 純被動技能無狀態（無 SC／無時效）→ **不需要** stateicon／effect tga（對齊 `ALL_INCCARRY`）。\n")
    return "".join(lines)


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    files = {
        "SkillID.snippet.lua": skill_id_snippet(),
        "SkillInfoList.snippet.lub": skill_info_snippet(),
        "SkillDescript.snippet.lub": skill_descript_snippet(),
        "iteminfo.snippet.lub": iteminfo_snippet(),
        "SkillInfoList.icons.md": icons_md(),
    }
    for name, content in files.items():
        path = os.path.join(OUT, name)
        with open(path, "wb") as fh:
            fh.write(content.encode("utf-8"))
        print("產出", os.path.relpath(path, ROOT), len(content.encode("utf-8")), "bytes")


if __name__ == "__main__":
    main()
