#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
11 招通用被動技能：三端一致性檢查（CI／改完跑一次）
====================================================
檢查項目：
  1. src/map/skill.hpp        — FR_PASSIVE_* 枚舉 ID 與 tools/fr_passive_defs.py 相符
  2. src/map/status.cpp       — 每招都有對應的 pc_checkskill 加成（負重／六維／HIT／HP／SP 位置）
  3. db/import(-tmpl)/skill_db.yml — Id／Name 齊全、IsQuest、Passive
  4. db/import(-tmpl)/item_db.yml  — 書本 ID／AegisName／SKILL_PERM_GRANT／退還邏輯
  5. client_patch/11_passive_skills — 片段含每招技能名與書本資源名
  6. client_assets                  — 每招技能圖＋書本圖（24×24）＋收藏圖（75×75）且 MD5 互異

用法： python3 tools/check_passive_skills.py     （全部通過時 exit code = 0）
"""
from __future__ import annotations

import hashlib
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fr_passive_defs import SKILLS  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors: list[str] = []
notes: list[str] = []


def read(rel: str) -> str:
    with open(os.path.join(ROOT, rel), "rb") as fh:
        return fh.read().decode("utf-8")


def check(cond: bool, msg: str) -> None:
    if not cond:
        errors.append(msg)


def main() -> None:
    # 1. skill.hpp
    hpp = read("src/map/skill.hpp")
    for s in SKILLS:
        check(re.search(r"\b%s = %d," % (s["name"], s["sid"]), hpp) is not None,
              "skill.hpp 缺少 %s = %d" % (s["name"], s["sid"]))

    # 2. status.cpp
    cpp = read("src/map/status.cpp")
    for s in SKILLS:
        check(cpp.count("pc_checkskill(sd, %s)" % s["name"]) >= 1,
              "status.cpp 未使用 %s" % s["name"])
    checks_expected = {
        "FR_PASSIVE_HP_1": 1, "FR_PASSIVE_HP_2": 1, "FR_PASSIVE_SP_1": 1, "FR_PASSIVE_SP_2": 1,
        "FR_PASSIVE_WEIGHT": 2,   # Pandas_Extreme_Computing 開／關兩分支
        "FR_PASSIVE_STR": 1, "FR_PASSIVE_AGI": 1, "FR_PASSIVE_INT": 1, "FR_PASSIVE_LUK": 1,
        "FR_PASSIVE_HIT_DEX": 2,  # DEX（六維）＋ HIT
        "FR_PASSIVE_VIT_DEX": 1,
    }
    for name, want in checks_expected.items():
        got = cpp.count("pc_checkskill(sd, %s)" % name)
        check(got == want, "status.cpp %s 出現 %d 次（預期 %d）" % (name, got, want))
    # 加成數值
    for needle, label in [
        ("bonus += 200;", "MaxHP +200"), ("bonus += 600;", "MaxHP +600"),
        ("bonus += 100;", "MaxSP +100"), ("bonus += 300;", "MaxSP +300"),
        ("sd->max_weight += 4000;", "負重 +4000（非 PEC 分支）"),
        ("add_max_weight += 4000;", "負重 +4000（PEC 分支）"),
        ("base_status->hit += 10;", "HIT +10"),
        ("base_status->str += 5;", "STR +5"), ("base_status->agi += 5;", "AGI +5"),
        ("base_status->int_ += 5;", "INT +5"), ("base_status->luk += 5;", "LUK +5"),
        ("base_status->dex += 5;", "DEX +5"), ("base_status->vit += 5;", "VIT +5"),
    ]:
        check(needle in cpp, "status.cpp 找不到加成：%s（%s）" % (needle, label))

    # 3. skill_db.yml
    for rel in ("db/import/skill_db.yml", "db/import-tmpl/skill_db.yml"):
        txt = read(rel)
        for s in SKILLS:
            block = re.search(r"- Id: %d\n(.*?)(?=\n  - Id: |\Z)" % s["sid"], txt, re.S)
            check(block is not None, "%s 缺少技能 %d" % (rel, s["sid"]))
            if not block:
                continue
            b = block.group(1)
            check("Name: %s" % s["name"] in b, "%s %d 名稱不符" % (rel, s["sid"]))
            check("IsQuest: true" in b, "%s %d 缺 Flags.IsQuest" % (rel, s["sid"]))
            check("TargetType: Passive" in b, "%s %d 缺 TargetType: Passive" % (rel, s["sid"]))
            check("MaxLevel: 1" in b, "%s %d 缺 MaxLevel: 1" % (rel, s["sid"]))
            check("Status:" not in b, "%s %d 不應有 Status（純被動無 SC）" % (rel, s["sid"]))

    # 4. item_db.yml
    for rel in ("db/import/item_db.yml", "db/import-tmpl/item_db.yml"):
        txt = read(rel)
        for s in SKILLS:
            block = re.search(r"- Id: %d\n(.*?)(?=\n  - Id: |\Z)" % s["book_id"], txt, re.S)
            check(block is not None, "%s 缺少道具 %d" % (rel, s["book_id"]))
            if not block:
                continue
            b = block.group(1)
            check("AegisName: %s" % s["book_aegis"] in b, "%s %d AegisName 不符" % (rel, s["book_id"]))
            check("All: true" in b, "%s %d 未開放全職業" % (rel, s["book_id"]))
            check('skill "%s",1,SKILL_PERM_GRANT;' % s["name"] in b,
                  "%s %d 缺 SKILL_PERM_GRANT" % (rel, s["book_id"]))
            check("getskilllv(\"%s\") > 0" % s["name"] in b, "%s %d 缺已學會防呆" % (rel, s["book_id"]))
            check("getitem %d,1;" % s["book_id"] in b, "%s %d 缺退還 getitem" % (rel, s["book_id"]))

    # 5. 客戶端片段
    snip_dir = os.path.join(ROOT, "client_patch", "11_passive_skills")
    for f in ["SkillID.snippet.lua", "SkillInfoList.snippet.lub",
              "SkillDescript.snippet.lub", "iteminfo.snippet.lub"]:
        p = os.path.join(snip_dir, f)
        check(os.path.exists(p), "缺少客戶端片段 %s" % f)
        if not os.path.exists(p):
            continue
        txt = open(p, encoding="utf-8").read()
        for sk in SKILLS:
            key = sk["book_res"] if f == "iteminfo.snippet.lub" else sk["name"]
            check(key in txt, "%s 缺少 %s" % (f, key))
        check("Type = \"Quest\"" not in txt, "%s 不應有 Type = \"Quest\"" % f)
    # iteminfo 描述逗號（除最後一行外都要有）
    info = open(os.path.join(snip_dir, "iteminfo.snippet.lub"), encoding="utf-8").read()
    for m in re.finditer(r"identifiedDescriptionName = \{\n(.*?)\n\t\t\},", info, re.S):
        lines = m.group(1).splitlines()
        for i, ln in enumerate(lines[:-1]):
            check(ln.rstrip().endswith(","), "iteminfo 說明第 %d 行缺逗號：%s" % (i + 1, ln.strip()))

    # 6. 美術圖
    md5s: dict[str, list[str]] = {}
    for s in SKILLS:
        d = os.path.join(ROOT, "client_assets", s["name"])
        pairs = [(os.path.join(d, s["name"] + ".bmp"), (24, 24)),
                 (os.path.join(d, "item", s["book_res"] + ".bmp"), (24, 24)),
                 (os.path.join(d, "collection", s["book_res"] + ".bmp"), (75, 75))]
        for path, size in pairs:
            check(os.path.exists(path), "缺少圖檔 %s" % os.path.relpath(path, ROOT))
            if not os.path.exists(path):
                continue
            data = open(path, "rb").read()
            md5s.setdefault(hashlib.md5(data).hexdigest(), []).append(os.path.relpath(path, ROOT))
            try:
                from PIL import Image
                with Image.open(path) as im:
                    check(im.size == size, "%s 尺寸 %s（預期 %s）" % (os.path.relpath(path, ROOT), im.size, size))
            except ImportError:
                notes.append("未安裝 pillow，略過尺寸檢查")
    dups = {k: v for k, v in md5s.items() if len(v) > 1}
    for k, v in dups.items():
        errors.append("圖檔重複（同 MD5，違反「每招獨立繪製」）：%s" % ", ".join(v))

    # 匯總
    print("=" * 62)
    print("FreeRO 11 招通用被動技能：三端一致性檢查")
    print("=" * 62)
    for n in notes:
        print("  · " + n)
    if errors:
        print("\n✗ 發現 %d 個問題：" % len(errors))
        for e in errors:
            print("   - " + e)
        sys.exit(1)
    print("\n✓ 全部通過：技能 %d 招、技能書 %d 本、圖檔 %d 張（互異）"
          % (len(SKILLS), len(SKILLS), sum(len(v) for v in md5s.values())))


if __name__ == "__main__":
    main()
