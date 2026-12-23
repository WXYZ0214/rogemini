#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
三轉技能格技能說明產生器
讀 tools/talent/skill_desc_data.json（本服 Pre-Re 實際數值）→ 改寫客戶端 SkillDescript 對應技能區塊

用法：
  python tools/talent/gen_skill_desc.py            只產生預覽 tools/talent/skill_desc_preview.txt（UTF-8）
  python tools/talent/gen_skill_desc.py --write    另外寫入本機「自由仙境」SkillDescript.lub＋skilldescript.lua（先備份）

只改本機客戶端；桌面 patch／網頁 webdata 須主人下令發布時再複製。
檔案為 CP950（Big5）：整檔以 bytes 處理，只替換技能區塊，其餘位元組原樣保留。
"""
import json
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "skill_desc_data.json")
PREVIEW = os.path.join(HERE, "skill_desc_preview.txt")
CLIENT_DIR = r"C:\Users\adi\Desktop\自由仙境\data\luafiles514\lua files\skillinfoz"
TARGETS = ["SkillDescript.lub", "skilldescript.lua"]

# 客戶端原本沒有說明的技能：新增區塊時的英文名
EN_TITLE = {"RK_PHANTOMTHRUST": "Phantom Thrust", "AB_SILENTIUM": "Silentium"}
KIND = {"weapon": "物理傷害", "magic": "魔法傷害", "misc": "特殊傷害", "buff": "輔助",
        "passive": "被動", "heal": "回復", "other": "特殊"}
# 注意事項裡只給工程看的句子（含這些字就不顯示）
JARGON = re.compile(r"skill_db|HitCount|Duration\d|\bdb\b|battle\.cpp|skill\.cpp|status\.cpp|程式|原始碼|"
                    r"天賦上限|資料庫上限|對玩家 ?-50%|DAMAGE_|RE_LVL|巨集|import|yml|SC_[A-Z]|EFST|"
                    r"推算|註解|未確認|不確定|clif|unit_|skill_get|status_get|AlterRange|旗標", re.I)
SUBST = {"−": "-", "≥": "≧", "≤": "≦", "・": "‧", "“": "「", "”": "」", '"': "'", "\\": "／",
         "⌊": "", "⌋": "（取整）", "成功率": "機率", "（Element: Weapon）": ""}


def sec(ms):
    s = ms / 1000.0
    return ("%g" % s) + " 秒"


# 注意事項改寫成玩家用語（先改寫，再斷句／過濾）
NOTE_FIX = [
    (r"本服程式不會卸除裝備（[^）]*），描述不可寫卸裝", "本服版本不會卸除裝備"),
    (r"本服程式沒有附加暈眩（[^）]*）", "本服版本不會造成暈眩"),
    (r"本服程式沒有附加冰凍效果", "本服版本不會造成冰凍"),
    (r"本服程式沒有附加燃燒", "本服版本不會造成燃燒"),
    (r"本服程式沒有附加恐懼", "本服版本不會造成恐懼"),
    (r"本服程式沒有 R 版的", "本服版本沒有"),
    (r"程式中沒有附加降防／降攻速狀態（[^）]*）", "本服版本不會附加降防／降攻速"),
    (r"程式註解：沒有描述中的 DEF 增加", "本服版本沒有 DEF 增加效果"),
    (r"本服版本不會傳送（[^）]*）", "本服版本不會傳送目標"),
    (r"import 修正 Lv1-5 為 3×3、Lv6-10 為 5×5", "範圍：Lv1～5 為 3×3、Lv6～10 為 5×5"),
    (r"沉默時間取神威祈福（[^）]*）同等級的 Duration2", "沉默時間與同等級的神威祈福相同"),
    (r"致盲持續 Duration1、降 AGI 持續 Duration2", "會使目標致盲並降低 AGI"),
    (r"（db Duration1=\d+）", ""),
    (r"回復間隔取自程式註解。?", ""),
    (r"使用 Duration2=0，", "在本服"),
    (r"但 db Duration1=0，狀態可能瞬間結束", "但在本服此狀態可能瞬間結束"),
    (r"對有 SC_CLOUD_POISON 的目標再 \+200×Lv%，但本服毒雲不給這個狀態，實際不會觸發",
     "對毒雲目標的 +200×Lv% 加成在本服不會觸發"),
    (r"import 將 Status 改為一般「中毒」（[^）]*），因此", "本服毒雲給的是一般「中毒」，"),
    (r"陷阱射程加成只作用在有 AlterRangeResearchTrap 旗標的技能", "陷阱射程加成只作用在部分陷阱技能"),
    (r"skill_db 未限制武器", "不限武器"),
    (r"\s*(?:skill_db )?HitCount=\d+ 為正值，總傷害乘 \d+", ""),
    (r"\s*div=(\d+) 為正值，總傷害乘 \d+", r"傷害再乘 \1"),
    (r"\s*div=(\d+) 為正值，", ""),
    (r"\s*div\+1", "多打 1 段"),
    (r"（該段只在 RENEWAL 編譯）", ""),
    (r"需裝備箭矢 DEX/300", "需裝備箭矢。DEX/300"),
    (r"（[A-Z]{2,4}_[A-Z0-9_]+）", ""),
    (r"Pre-Re 下", "本服"),
    (r"Pre-Re ?", "本服"),
]


def note_lines(s):
    out = []
    notes = s.get("notes", "")
    for a, b in NOTE_FIX:
        notes = re.sub(a, b, notes)
    notes = re.sub(r"(?<=[\u4e00-\u9fff）)])\s+(?=[\u4e00-\u9fff（(「])", "。", notes)
    notes = re.sub(r"(?<=×\d)\s+(?=[\u4e00-\u9fff])", "。", notes)
    for part in re.split(r"(?<=[。；])\s*|\s{2,}", notes):
        part = part.strip().rstrip("。；")
        if part and not JARGON.search(part):
            out.append(part + "。")
    return out


def cost_text(lv, keys):
    seg = []
    if "sp" in keys and lv["sp"]:
        seg.append("SP %d" % lv["sp"])
    if "hp" in keys and lv.get("hp"):
        seg.append("HP %d" % lv["hp"])
    if "cast_ms" in keys:
        seg.append("詠唱 " + sec(lv["cast_ms"]) if lv["cast_ms"] else "無詠唱")
    if "delay_ms" in keys and lv["delay_ms"]:
        seg.append("延遲 " + sec(lv["delay_ms"]))
    if "cooldown_ms" in keys and lv["cooldown_ms"]:
        seg.append("冷卻 " + sec(lv["cooldown_ms"]))
    if "duration_ms" in keys and lv.get("duration_ms"):
        seg.append("持續 " + sec(lv["duration_ms"]))
    return "／".join(seg)


def build(s, title):
    lvs = s["levels"]
    keys = ["sp", "hp", "cast_ms", "delay_ms", "cooldown_ms", "duration_ms"]
    same = [k for k in keys if len({l.get(k, 0) for l in lvs}) == 1]
    diff = [k for k in keys if k not in same]
    passive = s["kind"] == "passive" and all(not l.get(k) for l in lvs for k in keys)
    L = [title, "MAX Lv : %d" % s["cap"],
         "^777777取得方式 : 天賦樹三轉技能格（學到 Lv1，花天賦點升級）^000000",
         "系列 : ^777777%s^000000" % KIND.get(s["kind"], "特殊"),
         "內容 : ^777777%s^000000" % s["formula"]]
    for n in note_lines(s):
        L.append("^777777%s^000000" % n)
    if s.get("pvp_rate"):
        L.append("^FF0000本服調整：打玩家傷害 %+d%%（打怪不變）^000000" % s["pvp_rate"])
    if not passive:
        common = cost_text(lvs[0], same)
        if common:
            L.append("^0000FF各級相同：%s^000000" % common)
        if any(l["cast_ms"] for l in lvs):
            L.append("^777777詠唱時間會隨 DEX 縮短。^000000")
    for l in lvs:
        L.append("[Lv %d] : ^777777%s^000000" % (l["lv"], l["effect"]))
        if not passive and diff:
            c = cost_text(l, diff)
            if c:
                L.append("　^777777%s^000000" % c)
    return L


def clean(t):
    t = re.sub(r"\s*[（(][A-Z]{2,4}_[A-Z0-9_]+[)）]", "", t)
    for a, b in SUBST.items():
        t = t.replace(a, b)
    return t


def encode_line(t, name):
    b = clean(t).encode("cp950")
    # Big5 尾位元組 0x5C（如「功」「許」）在 Lua 字串會被當跳脫字元
    i = 0
    while i < len(b):
        if b[i] >= 0x81:
            if b[i + 1] == 0x5C:
                raise ValueError("%s：「%s」含尾位元組 0x5C 的字 %r" % (name, t, b[i:i + 2].decode("cp950")))
            i += 2
        else:
            i += 1
    return b


def block_bytes(title_b, lines, nl, name):
    # 標題沿用原檔位元組（技能名可能本來就含 0x5C 尾位元組字，例「搖擺舞」）
    parts = [title_b] + [encode_line(x, name) for x in lines[1:]]
    body = (b"," + nl).join(b"\t\t\"" + p + b"\"" for p in parts)
    return b"{" + nl + body + nl + b"\t},"


def main():
    write = "--write" in sys.argv
    data = json.load(open(DATA, encoding="utf-8"))["skills"]
    jobs = json.load(open(os.path.join(HERE, "web", "talent_skills.json"), encoding="utf-8"))["jobs"]
    listed = {n for j in jobs.values() for n in j["list"]}
    data = {k: v for k, v in data.items() if k in listed}
    files = {fn: open(os.path.join(CLIENT_DIR, fn), "rb").read() for fn in TARGETS}
    preview, missing = [], []
    new = dict(files)
    order = sorted(data, key=lambda k: data[k]["id"])
    for idx, aegis in enumerate(order):
        s = data[aegis]
        for fn in TARGETS:
            raw = new[fn]
            key = b"[SKID." + aegis.encode() + b"] = "
            st = raw.find(key)
            if st < 0:
                # 客戶端原本沒有說明：插在下一個（技能 id 較大）已有說明的技能前面
                anchor = next((raw.find(b"[SKID." + a.encode() + b"] = ") for a in order[idx + 1:]
                               if raw.find(b"[SKID." + a.encode() + b"] = ") >= 0), -1)
                if anchor < 0:
                    raise SystemExit("%s %s 找不到插入位置" % (fn, aegis))
                nl = b"\r\n" if raw[anchor - 3:anchor - 1] == b"\r\n" else b"\n"
                title_b = ("%s(%s)" % (s["name"], EN_TITLE.get(aegis, aegis))).encode("cp950")
                lines = build(s, title_b.decode("cp950"))
                ins = key + block_bytes(title_b, lines, nl, aegis) + nl + b"\t"
                new[fn] = raw[:anchor] + ins + raw[anchor:]
                if fn == TARGETS[0]:
                    missing.append(aegis)
                    preview.append("[%s] %s（新增）\n%s\n" % (aegis, s.get("confidence", ""),
                                                          "\n".join(clean(x) for x in lines)))
                continue
            ob = st + len(key)
            nxt = raw.find(b"[SKID.", ob)
            nxt = len(raw) if nxt < 0 else nxt
            end = raw.rfind(b"\t},", ob, nxt)
            if raw[ob:ob + 1] != b"{" or end < 0:
                raise SystemExit("%s %s 區塊格式不符" % (fn, aegis))
            old = raw[ob:end + 3]
            nl = b"\r\n" if b"\r\n" in old else b"\n"
            m = re.match(rb'\{\s*"([^"\r\n]*)"', old)
            title_b = m.group(1) if m else s["name"].encode("cp950")
            lines = build(s, title_b.decode("cp950"))
            blk = block_bytes(title_b, lines, nl, aegis)
            new[fn] = raw[:ob] + blk + raw[end + 3:]
            if fn == TARGETS[0]:
                preview.append("[%s] %s\n%s\n" % (aegis, s.get("confidence", ""),
                                                 "\n".join(clean(x) for x in lines)))
    with open(PREVIEW, "w", encoding="utf-8") as f:
        f.write("\n".join(preview))
    print("技能 %d 招；客戶端原本沒有說明、已新增 %d 招：%s" % (len(data), len(missing), missing))
    for fn in TARGETS:
        new[fn].decode("cp950")
        print("%s：%d → %d bytes" % (fn, len(files[fn]), len(new[fn])))
    print("預覽：%s" % PREVIEW)
    if write:
        tag = time.strftime("%Y%m%d_%H%M%S")
        for fn in TARGETS:
            p = os.path.join(CLIENT_DIR, fn)
            shutil.copyfile(p, p + ".backup_talentdesc_" + tag)
            with open(p, "wb") as f:
                f.write(new[fn])
        print("已寫入本機客戶端（備份 .backup_talentdesc_%s）" % tag)


if __name__ == "__main__":
    main()
