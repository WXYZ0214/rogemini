# -*- coding: utf-8 -*-
"""
把 updater\\mob_name_tw.tsv 的台版怪物名做成遊戲用的 db/import/mob_db_tw_name.yml（只含 Id／Name／JapaneseName）。

本服 conf/battle/monster.conf override_mob_names: 2 → 場上怪名、@mobinfo 用 JapaneseName（jname）；
import 覆寫已存在的 Id 時只給 Name 不會連動 jname，所以兩個欄位都寫。
db/mob_db.yml 的 Footer 須在 db/import/mob_db.yml 之後載入本檔（名稱以本檔為準，數值不受影響）。

規則：
  官方怪（db/re/mob_db.yml 有的 Id）：tsv 有列的用 tsv；沒列但快取的台版名有效、且不在 REUSED → 用快取名
  自創怪：遊戲現名（jname）已是中文者保留；英文的才用 tsv
  其餘 jname≠Name 且 Name 是中文（官方截斷名、自創 jname 仍英文）→ jname 對齊 Name（與網站一致）
  Big5（cp950）轉不出來或超過 23 位元組的不寫，印出清單
用法：
  "C:\\Program Files\\Python310\\python.exe" 產生遊戲台版怪物名yml.py          產生並驗證
  "C:\\Program Files\\Python310\\python.exe" 產生遊戲台版怪物名yml.py --check  只模擬載入、不寫檔
"""
import argparse, importlib.util, json, os, re, sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, r"db\import\mob_db_tw_name.yml")
CJK = re.compile(r"[\u3400-\u9fff]")


def load_body(path):
    with open(path, encoding="utf-8-sig") as f:
        return (yaml.load(f, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {}).get("Body") or []


def simulate(files):
    """照 Pandas MobDatabase::parseBodyNode 的名稱規則合併：新 Id 未給 JapaneseName 時 jname=Name。"""
    mobs = {}
    for p in files:
        for e in load_body(p):
            mid = int(e["Id"])
            m = mobs.get(mid)
            if m is None:
                m = mobs[mid] = {"src": os.path.basename(os.path.dirname(p)) + "/" + os.path.basename(p)}
                m["name"] = str(e.get("Name"))
                m["jname"] = str(e["JapaneseName"]) if "JapaneseName" in e else m["name"]
            else:
                if "Name" in e:
                    m["name"] = str(e["Name"])
                if "JapaneseName" in e:
                    m["jname"] = str(e["JapaneseName"])
            for k, v in e.items():
                if k not in ("Id", "Name", "JapaneseName"):
                    m.setdefault("fields", {})[k] = v
    return mobs


def big5_ok(s):
    try:
        return len(s.encode("cp950")) <= 23
    except UnicodeEncodeError:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    spec = importlib.util.spec_from_file_location("gen", os.path.join(HERE, "產生台版怪物名.py"))
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    cache = {int(k): v for k, v in json.load(open(gen.CACHE, encoding="utf-8")).items()}
    tsv = {}
    for line in open(gen.OUT, encoding="utf-8-sig").read().splitlines()[1:]:
        f = line.split("\t")
        if len(f) >= 3 and f[0].isdigit():
            tsv[int(f[0])] = f[2]

    re_path = os.path.join(ROOT, r"db\re\mob_db.yml")
    imp_path = os.path.join(ROOT, r"db\import\mob_db.yml")
    official = {int(e["Id"]) for e in load_body(re_path)}
    before = simulate([re_path, imp_path])

    out, bad = [], []
    for mid in sorted(before):
        m = before[mid]
        if mid in official:
            tw = tsv.get(mid)
            if tw is None and mid not in gen.REUSED and cache.get(mid) == m["name"]:
                tw = m["name"]
        else:
            tw = None if CJK.search(m["jname"]) else tsv.get(mid)
        if tw is None and m["jname"] != m["name"] and CJK.search(m["name"]) and mid not in gen.REUSED \
                and (mid in official or not CJK.search(m["jname"])):
            tw = m["name"]
        if not tw or (m["name"] == tw and m["jname"] == tw):
            continue
        if not big5_ok(tw):
            bad.append((mid, tw, m["jname"]))
            continue
        out.append((mid, tw, m["name"], m["jname"]))

    print("模擬載入 re＋import：%d 隻；需改名 %d 隻；Big5 不合格 %d 隻" % (len(before), len(out), len(bad)))
    for b in bad:
        print("  Big5 不合格（未寫）：", b)
    if args.check:
        return

    tmp = OUT + ".new"
    with open(tmp, "w", encoding="utf-8-sig", newline="\n") as f:
        f.write("# 台版怪物名（2026-12-22 主人定案；由 updater\\產生遊戲台版怪物名yml.py 產生，勿手改）\n")
        f.write("# 只覆寫 Name／JapaneseName；須在 db/import/mob_db.yml 之後載入（見 db/mob_db.yml Footer）\n")
        f.write("Header:\n  Type: MOB_DB\n  Version: 3\n\nBody:\n")
        for mid, tw, old_n, old_j in out:
            # Pandas 先把 yml 轉 Big5 再解析：雙引號內 Big5 低位 0x5C（髏、α…）會變成跳脫字元，改用單引號
            eb = tw.encode('cp950')
            if any(eb[i] == 0x5C and eb[i - 1] >= 0x81 for i in range(1, len(eb))):
                q = "'" + tw.replace("'", "''") + "'"
            else:
                q = json.dumps(tw, ensure_ascii=False)
            f.write("  - Id: %d\n    Name: %s\n    JapaneseName: %s\n" % (mid, q, q))
    os.replace(tmp, OUT)

    after = simulate([re_path, imp_path, OUT])
    wrong = [mid for mid, tw, _, _ in out if after[mid]["name"] != tw or after[mid]["jname"] != tw]
    lost = [mid for mid in before if before[mid].get("fields") != after[mid].get("fields")]
    print("寫出 %s；驗證：名稱不符 %d、數值變動 %d、總數 %d→%d" % (OUT, len(wrong), len(lost), len(before), len(after)))
    if wrong or lost or len(before) != len(after):
        sys.exit(1)


if __name__ == "__main__":
    main()
