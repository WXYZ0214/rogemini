# -*- coding: utf-8 -*-
"""
產生官網（FluxCP /db/）用的台版怪物名對照表 updater\\mob_name_tw.tsv（UTF-8）。

只給網站顯示用：同步資料庫網站.py 匯入時把 mob_db／mob_db2.name_english 換成這裡的名稱，
不改遊戲 mob_db yml、不碰客戶端。

來源（優先順序）：
  1. 官方怪：divine-pride 怪物頁「twRO - Chinese」名稱（台服官方名；結果快取在 mob_name_tw_dp_cache.json）
  2. 自創怪：已是中文的保留；英文的用 db/import/mob_db.yml 的 JapaneseName 或本檔 MANUAL
  3. 台服資料抓不到的官方怪：本檔 MANUAL（比照台服同系列命名自譯，tsv 的 source 標 manual）
台服把同 ID 拿去做自家活動怪的（REUSED）不套用，官網保留原名。

用法（需網路；只讀網站表，不寫資料庫）：
  "C:\\Program Files\\Python310\\python.exe" 產生台版怪物名.py           只抓快取沒有的 ID
  "C:\\Program Files\\Python310\\python.exe" 產生台版怪物名.py --refetch 全部重抓
產生後再跑 同步資料庫網站.py --renewal --stage 套用。
"""
import argparse, html, importlib.util, json, os, re, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "mob_name_tw_dp_cache.json")
OUT = os.path.join(HERE, "mob_name_tw.tsv")
IMPORT_MOB = os.path.join(os.path.dirname(HERE), r"db\import\mob_db.yml")
CJK = re.compile(r"[\u3400-\u9fff]")
HANGUL = re.compile(r"[\uac00-\ud7a3]")

# 台服把同一 ID 用在自家活動／別的怪（與本服怪不同），不套用
REUSED = {1395, 1396, 1397, 1398, 1750, 1812, 1817, 1851, 1901, 3670,
          20620, 20622, 20626, 20654, 20655, 20656, 20657, 20658, 20660, 20661, 20662, 20663, 20664}

# 台服資料抓不到或須修正者（自譯，比照台服同系列用語）
MANUAL = {
    2352: "RSX-0805",
    21866: "春之寶珠", 21867: "夏之寶珠", 21868: "秋之寶珠", 21869: "冬之寶珠", 21887: "寶珠",
    20572: "希梅爾茲幻影", 20573: "闇答萊屍幻影",
    22612: "魁儡(中型,MRES 3000)",  # 台服原文誤植為 MRES 2000
}
for base, elem in ((22208, "地"), (22212, "火"), (22232, "水"), (22236, "風")):
    for i, size in enumerate(("小", "", "巨大", "變異")):
        MANUAL[base + i] = "汙染%s%s精靈" % (size, elem)

# 自創 ECO 生物圈怪：草原／死靈兩組 ID 與台服一致，直接用台服名；
# 火燄組（21557～21564）與台服錯位，改用「火燄＋本體怪台版名」
ECO_ALIGNED = [(21548, 21555), (21572, 21579)]
ECO_PREFIX = [((21557, 21564), "火燄")]


def load_sync():
    spec = importlib.util.spec_from_file_location("sync", os.path.join(HERE, "同步資料庫網站.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def fetch(mid):
    url = "https://www.divine-pride.net/database/monster/%d/?server=twRO" % mid
    for _ in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 FreeRO-DB"})
            b = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
            t = re.search(r">\s*twRO - Chinese\s*</div>\s*<h3[^>]*>\s*<img[^>]*>\s*(.*?)\s*</h3>", b, re.S)
            return mid, html.unescape(t.group(1)).strip() if t else ""
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return mid, ""
            time.sleep(2)
        except Exception:
            time.sleep(2)
    return mid, None


def import_japanese_names():
    out, cur = {}, None
    for line in open(IMPORT_MOB, encoding="utf-8-sig"):
        m = re.match(r"- Id: (\d+)", line)
        if m:
            cur = int(m.group(1))
            continue
        m = re.match(r"  JapaneseName: (.+?)\s*$", line)
        if m and cur:
            out[cur] = m.group(1).strip("'\"")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refetch", action="store_true")
    args = ap.parse_args()
    sync = load_sync()
    db = sync.Db(sync.PROD)
    rows = db.query("SELECT id,name_aegis,name_english,'mob_db' FROM mob_db "
                    "UNION ALL SELECT id,name_aegis,name_english,'mob_db2' FROM mob_db2")
    mobs = {int(r[0]): (r[1], r[2], r[3]) for r in rows}
    cache = {} if args.refetch or not os.path.isfile(CACHE) else \
        {int(k): v for k, v in json.load(open(CACHE, encoding="utf-8")).items()}
    todo = [i for i in mobs if i not in cache]
    print("怪物 %d 隻，需抓 divine-pride %d 隻" % (len(mobs), len(todo)))
    with ThreadPoolExecutor(3) as ex:
        for mid, nm in ex.map(fetch, todo):
            if nm is not None:
                cache[mid] = nm
    json.dump({str(k): v for k, v in sorted(cache.items())}, open(CACHE, "w", encoding="utf-8"),
              ensure_ascii=False, indent=0)

    def tw_ok(n):
        return bool(n) and CJK.search(n) and not HANGUL.search(n)

    by_aegis = {v[0].upper(): i for i, v in mobs.items() if v[2] == "mob_db"}
    jp = import_japanese_names()
    out = []
    for mid in sorted(mobs):
        aegis, cur, table = mobs[mid]
        name, src = None, None
        if mid in MANUAL:
            name, src = MANUAL[mid], "manual"
        elif table == "mob_db2":
            if CJK.search(cur):
                continue
            eco = next((p for (a, b), p in ECO_PREFIX if a <= mid <= b), None)
            if any(a <= mid <= b for a, b in ECO_ALIGNED) and tw_ok(cache.get(mid)):
                name, src = cache[mid], "twRO"
            elif eco and aegis.upper().startswith("ECO_"):
                bid = by_aegis.get(aegis.upper()[4:])
                if bid and tw_ok(cache.get(bid)):
                    name, src = eco + cache[bid], "eco+twRO"
            elif tw_ok(jp.get(mid)):
                name, src = jp[mid], "import JapaneseName"
        elif mid not in REUSED and tw_ok(cache.get(mid)):
            name, src = cache[mid], "twRO"
        elif mid not in REUSED and cache.get(mid) and not CJK.search(cur):
            name, src = cache[mid], "twRO(英數原名)"
        if name and name != cur:
            out.append((mid, aegis, name, src, cur))
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("id\taegis\tname_tw\tsource\told_name\n")
        for r in out:
            f.write("\t".join(str(x).replace("\t", " ") for x in r) + "\n")
    cnt = {}
    for r in out:
        cnt[r[3]] = cnt.get(r[3], 0) + 1
    print("寫出 %d 筆：%s → %s" % (len(out), cnt, OUT))


if __name__ == "__main__":
    main()
