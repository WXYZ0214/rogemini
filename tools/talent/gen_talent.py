#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
天賦樹資料產生器
讀 tools/talent/web/talent_nodes.json、talent_skills.json -> 驗證 -> 產生 npc/custom/天賦系統_節點.txt

規則：
- id 需為正整數、不重複（允許不連續；未使用的 id 在 NPC 端 .exist 為 0）
- links 必須雙向（a 連 b 則 b 也要連 a）
- 除 start 外，每個節點都要能從 root 走 links 抵達
- effects（["bonus", 名稱, 值] 或 ["bonus2", 名稱, 參數, 值]）需在白名單內，
  名稱與常數參數會再對照 src/map/script_constants.hpp；沒有 effects 但有 stat/val 的舊格式視為 ["bonus", stat, val]
- 每個有效果的節點產生 F_TFx_<id> 函式（OnPCStatCalcEvent 呼叫）
- type=keystone 的節點標記 .ks[id]，每角色上限 meta.keystone_max（預設 3）
- req > 0 的節點標記 .req[id]：已點亮節點花費合計（不含技能升級）需達到 req 才能點
- type=skillslot 的節點必須有 slot（1～3），且與 talent_skills.json 的 slot_nodes 一致
- 技能格清單：技能名稱與 id 必須存在於 db/pre-re/skill_db.yml，max 不可超過該技能 MaxLevel

用法：python tools/talent/gen_talent.py
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
JSON_PATH = os.path.join(HERE, "web", "talent_nodes.json")
SKILLS_PATH = os.path.join(HERE, "web", "talent_skills.json")
SKILL_DB = os.path.join(ROOT, "db", "pre-re", "skill_db.yml")
CONST_PATH = os.path.join(ROOT, "src", "map", "script_constants.hpp")
OUT_PATH = os.path.join(ROOT, "npc", "custom", "天賦系統_節點.txt")

# 允許的 bonus（單參數）；Pre-Re 皆有效
BONUS1 = {
    "bStr", "bAgi", "bVit", "bInt", "bDex", "bLuk",
    "bMaxHP", "bMaxSP", "bMaxHPrate", "bMaxSPrate",
    "bAtkRate", "bMatkRate", "bAspdRate", "bBaseAtk",
    "bHit", "bFlee", "bFlee2", "bCritical", "bPerfectHitRate",
    "bDef", "bMdef", "bDefRate", "bCastrate", "bDelayrate",
    "bHPrecovRate", "bSPrecovRate", "bHealPower", "bAddItemHealRate",
    "bShortAtkRate", "bLongAtkRate", "bCritAtkRate", "bNearAtkDef", "bLongAtkDef",
    "bHPGainValue", "bMagicSPGainValue",
    "bNoSizeFix", "bNoCastCancel", "bNoKnockback",
}
# 允許的 bonus2；值為第一參數允許的常數前綴（None = 數字）
BONUS2 = {
    "bSubEle": "Ele_", "bAddClass": "Class_", "bResEff": "Eff_",
    "bIgnoreDefRaceRate": "RC_", "bIgnoreMdefRaceRate": "RC_",
    "bHPDrainRate": None,
}
MAX_SLOT = 3


def load_constants():
    # 腳本常數不分大小寫：export_constant(ELE_FIRE) 在腳本可寫 Ele_Fire
    with open(CONST_PATH, "r", encoding="utf-8", errors="replace") as f:
        src = f.read()
    names = set(m.lower() for m in re.findall(r'export_constant2\(\s*"(\w+)"', src))
    names |= set(m.lower() for m in re.findall(r'export_constant\(\s*(\w+)\s*\)', src))
    return names


def node_effects(n, consts):
    nid = int(n["id"])
    effs = n.get("effects")
    if not effs and n.get("stat"):
        effs = [["bonus", n["stat"], n.get("val", 0)]]
    out = []
    for e in effs or []:
        if not isinstance(e, list) or not e:
            fail("節點 %d 的 effects 格式錯誤：%r" % (nid, e))
        cmd, name = e[0], e[1] if len(e) > 1 else ""
        if name.lower() not in consts:
            fail("節點 %d 的 %s 不在 script_constants.hpp" % (nid, name))
        if cmd == "bonus":
            if name not in BONUS1 or len(e) != 3 or not isinstance(e[2], int):
                fail("節點 %d 的 bonus 不允許或參數錯誤：%r" % (nid, e))
            out.append("bonus %s,%d;" % (name, e[2]))
        elif cmd == "bonus2":
            if name not in BONUS2 or len(e) != 4 or not isinstance(e[3], int):
                fail("節點 %d 的 bonus2 不允許或參數錯誤：%r" % (nid, e))
            pre, arg = BONUS2[name], e[2]
            if pre is None:
                if not isinstance(arg, int):
                    fail("節點 %d 的 %s 第一參數必須是數字：%r" % (nid, name, e))
                out.append("bonus2 %s,%d,%d;" % (name, arg, e[3]))
            else:
                if not isinstance(arg, str) or not arg.startswith(pre) or arg.lower() not in consts:
                    fail("節點 %d 的 %s 第一參數必須是 %s* 常數：%r" % (nid, name, pre, e))
                out.append("bonus2 %s,%s,%d;" % (name, arg, e[3]))
        else:
            fail("節點 %d 的效果指令 %s 不支援" % (nid, cmd))
    return out


def fail(msg):
    print("[gen_talent] 錯誤：" + msg)
    sys.exit(1)


def lit(s):
    return '"%s"' % str(s).replace('"', '')


def load_skill_db():
    try:
        import yaml
    except ImportError:
        fail("需要 PyYAML（pip install pyyaml）來驗證技能清單")
    with open(SKILL_DB, "r", encoding="utf-8") as f:
        body = yaml.safe_load(f)["Body"]
    return {s["Name"]: s for s in body}


def main():
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    with open(SKILLS_PATH, "r", encoding="utf-8") as f:
        sk = json.load(f)

    root = int(data.get("meta", {}).get("root", 1))
    ks_max = int(data.get("meta", {}).get("keystone_max", 3))
    nodes = data["nodes"]
    by_id = {}
    fx = {}
    consts = load_constants()

    for n in nodes:
        nid = int(n["id"])
        if nid <= 0:
            fail("節點 id 必須為正整數：%r" % n)
        if nid in by_id:
            fail("重複的節點 id：%d" % nid)
        by_id[nid] = n
        fx[nid] = node_effects(n, consts)

    if root not in by_id:
        fail("root 節點 %d 不存在" % root)

    # links 雙向檢查
    for nid, n in by_id.items():
        for ln in n.get("links", []):
            ln = int(ln)
            if ln not in by_id:
                fail("節點 %d 連到不存在的節點 %d" % (nid, ln))
            if nid not in [int(x) for x in by_id[ln].get("links", [])]:
                fail("連線不對稱：%d->%d 但 %d 沒有連回 %d" % (nid, ln, ln, nid))

    # 可達性（從 root 以 links 做 BFS）
    seen = set()
    stack = [root]
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        for ln in by_id[cur].get("links", []):
            stack.append(int(ln))
    unreachable = [nid for nid in by_id if nid not in seen]
    if unreachable:
        fail("以下節點無法從 root 走到：%s" % unreachable)

    # 技能格節點
    slot_nodes = {int(k): int(v) for k, v in sk["meta"]["slot_nodes"].items()}
    if sorted(slot_nodes) != list(range(1, MAX_SLOT + 1)):
        fail("talent_skills.json slot_nodes 必須是 1～%d" % MAX_SLOT)
    for nid, n in by_id.items():
        if n.get("type") == "skillslot" or n.get("slot"):
            s = int(n.get("slot", 0))
            if n.get("type") != "skillslot" or slot_nodes.get(s) != nid:
                fail("節點 %d 的 type/slot 與 talent_skills.json slot_nodes 不一致" % nid)
    for s, nid in slot_nodes.items():
        if nid not in by_id:
            fail("技能格 %d 對應的節點 %d 不存在" % (s, nid))

    # 技能清單
    db = load_skill_db()
    upcost = {int(k): int(v) for k, v in sk["meta"]["upcost"].items()}
    if sorted(upcost) != list(range(2, 11)):
        fail("upcost 必須定義 Lv2～10")
    skills = sk["skills"]
    for name, s in skills.items():
        d = db.get(name)
        if not d:
            fail("技能 %s 不在 db/pre-re/skill_db.yml" % name)
        if int(d["Id"]) != int(s["id"]):
            fail("技能 %s id 不符（json %s／db %s）" % (name, s["id"], d["Id"]))
        if not 1 <= int(s["max"]) <= int(d.get("MaxLevel", 1)):
            fail("技能 %s max=%s 超出 1～%s" % (name, s["max"], d.get("MaxLevel")))
    aliases = {int(k): int(v) for k, v in sk["meta"].get("job_alias", {}).items()}
    rows = []
    for job, j in sk["jobs"].items():
        seen_sk = set()
        for name in j["list"]:
            if name not in skills:
                fail("職業 %s 清單的 %s 不在 skills" % (job, name))
            if name in seen_sk:
                fail("職業 %s 清單重複 %s" % (job, name))
            seen_sk.add(name)
            rows.append((int(job), skills[name]))
    for a, b in aliases.items():
        if str(b) not in sk["jobs"]:
            fail("job_alias %d -> %d 但 %d 沒有清單" % (a, b, b))

    lines = []
    lines.append("// =============================================================")
    lines.append("// 天賦樹節點資料（自動產生，請勿手改）")
    lines.append("// 來源：tools/talent/web/talent_nodes.json、talent_skills.json")
    lines.append("// 產生器：tools/talent/gen_talent.py")
    lines.append("// 陣列 index = 節點 id，.exist[id]=0 表示該號未使用；.fx[id]=1 表示有 F_TFx_<id> 加成函式")
    lines.append("// =============================================================")
    lines.append("-\tscript\tTalentData\t-1,{")
    lines.append("\tend;")
    lines.append("OnInit:")
    lines.append("\t.root = %d;" % root)
    lines.append("\t.max_id = %d;" % max(by_id))
    lines.append("\t.ks_max = %d;" % ks_max)
    for nid in sorted(by_id):
        n = by_id[nid]
        links = "#".join(str(int(x)) for x in n.get("links", []))
        st = ("\t.exist[%d] = 1; .cost[%d] = %d; .val[%d] = %d; .stat$[%d] = %s; .name$[%d] = %s; .link$[%d] = %s;"
              % (nid, nid, int(n.get("cost", 0)), nid, int(n.get("val", 0)), nid, lit(n.get("stat", "")),
                 nid, lit(n.get("name", "")), nid, lit(links)))
        if n.get("type") == "skillslot":
            st += " .slot[%d] = %d;" % (nid, int(n["slot"]))
        if n.get("type") == "keystone":
            st += " .ks[%d] = 1;" % nid
        if int(n.get("req", 0)) > 0:
            st += " .req[%d] = %d;" % (nid, int(n["req"]))
        if fx[nid]:
            st += " .fx[%d] = 1;" % nid
        lines.append(st)
    lines.append("\t// 三轉技能格：技能格 1～3 對應節點、升到 Lv n 的花費、職業別名、可選清單（平行陣列）")
    lines.append("\tsetarray .slot_node[1], %s;" % ", ".join(str(slot_nodes[s]) for s in range(1, MAX_SLOT + 1)))
    lines.append("\tsetarray .up_cost[2], %s;" % ", ".join(str(upcost[lv]) for lv in range(2, 11)))
    for a, b in sorted(aliases.items()):
        lines.append("\t.job_alias[%d] = %d;" % (a, b))
    for job in sorted(int(j) for j in sk["jobs"]):
        lines.append("\t.job_ok[%d] = 1;" % job)
    lines.append("\t.sk_n = %d;" % len(rows))
    lines.append("\tsetarray .sk_job[0], %s;" % ", ".join(str(r[0]) for r in rows))
    lines.append("\tsetarray .sk_id[0], %s;" % ", ".join(str(int(r[1]["id"])) for r in rows))
    lines.append("\tsetarray .sk_max[0], %s;" % ", ".join(str(int(r[1]["max"])) for r in rows))
    lines.append("\tsetarray .sk_name$[0], %s;" % ", ".join(lit(r[1]["name"]) for r in rows))
    lines.append("\tend;")
    lines.append("}")
    lines.append("")
    lines.append("// 各節點加成（由 TalentCore 的 OnPCStatCalcEvent 依已學節點呼叫）")
    for nid in sorted(by_id):
        if not fx[nid]:
            continue
        lines.append("function\tscript\tF_TFx_%d\t{" % nid)
        for b in fx[nid]:
            lines.append("\t" + b)
        lines.append("\treturn;")
        lines.append("}")
    lines.append("")

    text = "\r\n".join(lines)
    # NPC 資料檔：中文名稱以 Big5（CP950）寫入
    with open(OUT_PATH, "wb") as f:
        f.write(text.encode("cp950"))

    print("[gen_talent] 完成：%s" % OUT_PATH)
    print("[gen_talent] 節點數 %d，最大 id %d；加成函式 %d 個；關鍵天賦 %d 個（上限 %d）；技能格清單 %d 筆（%d 職業）"
          % (len(by_id), max(by_id), sum(1 for v in fx.values() if v),
             sum(1 for n in by_id.values() if n.get("type") == "keystone"), ks_max, len(rows), len(sk["jobs"])))


if __name__ == "__main__":
    main()
