# -*- coding: utf-8 -*-
"""
同步 FluxCP 資料庫網站（http://freero.duckdns.org/db/）的資料。

資料來源（預設讀正式服「開服」，只讀不改）：
  道具／怪物：<來源>/db/item_db.yml、mob_db.yml 的 Footer Imports
              （預設 Pre-Re；加 --renewal 則走 R，對齊 2026-12-03 正式切 R）
  怪物技能：  Pre-Re＝db/pre-re；R＝db/re；皆再＋db/import/mob_skill_db.txt
  出沒地圖：  Pre-Re＝npc/pre-re/scripts_main.conf；R＝npc/re/scripts_main.conf
  中文說明／圖示：自由仙境 System/iteminfo_sak.lub、GRF 與散檔（依 DATA.INI）

用法：
  python 同步資料庫網站.py            全部同步（來源＝開服、Pre-Re）
  python 同步資料庫網站.py --renewal  來源＝開服、走 R（正式已切 R 時用）
  python 同步資料庫網站.py --src test 來源改成測服 Pandas-1.2.4
  python 同步資料庫網站.py --renewal --stage   建議：先匯暫存庫 ragnarok_webstage，驗證筆數後一次 RENAME 換上線
                                               （頁面不會查到半空表；舊表留在 ragnarok_webold 可回滾）
  需 Python 3.10（C:\\Program Files\\Python310，已裝 lupa＋pillow＋pyyaml）
  怪物顯示名：匯入後套 updater\\mob_name_tw.tsv（台版名；由 產生台版怪物名.py 產生，新怪上線後先重產再同步）
  python 同步資料庫網站.py --skip-icons --skip-mobimg   跳過圖示／怪物圖
  python 同步資料庫網站.py --names-only   只把 iteminfo 中文顯示名寫進官網 item_db／item_db2.name_english
                                           （英文官方名→中文；已是中文的保留；無顯示名保留原名；不改伺服器 YAML）
只會重建網站用的表（item_db、item_db2、mob_db、mob_db2、mob_skill_db、mob_skill_db2、cp_itemdesc），
遊戲端 use_sql_db: no，不讀這些表。
"""
import argparse, copy, ctypes, html, io, json, os, re, shutil, struct, subprocess, sys, tempfile, time, zlib
import urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

import yaml
from lupa import lua51
from PIL import Image

PANDAS = r"C:\Users\adi\Desktop\Pandas-1.2.4"
PROD = r"C:\Users\adi\Desktop\開服"
CLIENT = r"C:\Users\adi\Desktop\自由仙境"
WEB = r"C:\xampp\htdocs\db"
MYSQL = r"C:\xampp\mysql\bin\mysql.exe"
KR_UI = "유저인터페이스".encode("cp949")
MAX_DROPS = {"Drops": 10, "MvpDrops": 3}
WEB_TABLES = ("item_db", "item_db2", "mob_db", "mob_db2", "mob_skill_db", "mob_skill_db2", "cp_itemdesc")
STAGE_DB, OLD_DB = "ragnarok_webstage", "ragnarok_webold"
# 由 main() 依 --renewal 設定；yaml_chain／official_ids／技能／出沒地圖共用
USE_RENEWAL = False


def log(msg):
    print(time.strftime("[%H:%M:%S] ") + msg, flush=True)


# ---------------------------------------------------------------- DB
class Db:
    def __init__(self, root, dbname=None):
        cfg = {}
        for rel in (r"conf\inter_athena.conf", r"conf\import\inter_conf.txt"):
            p = os.path.join(root, rel)
            if os.path.isfile(p):
                for line in open(p, encoding="utf-8", errors="ignore"):
                    m = re.match(r"\s*(map_server_\w+)\s*:\s*(.*?)\s*$", line)
                    if m:
                        cfg[m.group(1)] = m.group(2)
        self.env = dict(os.environ, MYSQL_PWD=cfg["map_server_pw"])
        self.live = cfg["map_server_db"]
        self.name = dbname or self.live
        self.base = [MYSQL, "-h", cfg.get("map_server_ip", "127.0.0.1"), "-P", cfg.get("map_server_port", "3306"),
                     "-u", cfg["map_server_id"], "--default-character-set=utf8mb4", self.name]

    def _mysql(self, args, input_bytes=None, tries=5):
        last = None
        for i in range(tries):
            try:
                kw = {"env": self.env, "stdout": subprocess.PIPE, "stderr": subprocess.PIPE}
                if input_bytes is None:
                    kw["stdin"] = subprocess.DEVNULL
                else:
                    kw["input"] = input_bytes
                return subprocess.run(args, **kw)
            except OSError as e:
                last = e
                time.sleep(0.4 * (i + 1))
        raise SystemExit("mysql 子行程失敗（%s）" % last)

    def run(self, sql, label):
        r = self._mysql(self.base, input_bytes=sql.encode("utf-8"))
        if r.returncode:
            raise SystemExit("%s 失敗：%s" % (label, r.stderr.decode("utf-8", "replace")[:500]))

    def query(self, sql):
        r = self._mysql(self.base + ["-N", "-e", sql])
        if r.returncode:
            raise SystemExit("查詢失敗：%s" % r.stderr.decode("utf-8", "replace")[:500])
        return [l.split("\t") for l in r.stdout.decode("utf-8", "replace").splitlines()]


def sql_str(s):
    return "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'"


# ---------------------------------------------------------------- YAML 合併（模擬遊戲載入規則）
def load_yaml(path):
    with open(path, encoding="utf-8-sig") as f:
        lines = [l for l in f.read().split("\n") if not l.lstrip().startswith("#")]
    return yaml.safe_load("\n".join(lines)) or {}


def yaml_chain(root, rel, seen=None):
    """依 Body → Footer Imports 的順序展開。
    預設略過 Renewal；USE_RENEWAL 時略過 Prerenewal（對齊正式切 R）。"""
    seen = seen if seen is not None else set()
    path = os.path.join(root, rel.replace("/", "\\"))
    if path.lower() in seen or not os.path.isfile(path):
        return []
    seen.add(path.lower())
    doc = load_yaml(path)
    out = [(rel, doc)]
    skip = "prerenewal" if USE_RENEWAL else "renewal"
    for imp in ((doc.get("Footer") or {}).get("Imports") or []):
        # 無 Mode＝兩模式皆載入（import／共用）；有 Mode 才依現行模式略過另一邊
        mode = imp.get("Mode")
        if mode is not None and str(mode).lower() == skip:
            continue
        out += yaml_chain(root, imp["Path"], seen)
    return out


def merge_drops(old, new, maxn):
    slots = [None] * maxn
    for i, d in enumerate(old or []):
        if i < maxn:
            slots[i] = d
    i = next((n for n in range(maxn) if slots[n] is None), maxn)
    for d in new or []:
        d = dict(d)
        if "Index" in d:
            idx = int(d.pop("Index"))
        else:
            idx, i = i, i + 1
        if idx < maxn:
            slots[idx] = d
    return [d for d in slots if d is not None]


def deep_merge(dst, src):
    for k, v in src.items():
        if isinstance(v, dict) and isinstance(dst.get(k), dict):
            deep_merge(dst[k], v)
        else:
            dst[k] = copy.deepcopy(v)


def merge_db(chain, kind):
    db, version = {}, 1
    for rel, doc in chain:
        version = max(version, int((doc.get("Header") or {}).get("Version", 1)))
        for e in doc.get("Body") or []:
            eid = int(e["Id"])
            cur = db.setdefault(eid, {"Id": eid})
            for k, v in e.items():
                if kind == "mob" and k in MAX_DROPS:
                    cur[k] = merge_drops(cur.get(k), v, MAX_DROPS[k])
                elif isinstance(v, dict) and isinstance(cur.get(k), dict):
                    deep_merge(cur[k], v)
                else:
                    cur[k] = copy.deepcopy(v)
    out = []
    for eid in sorted(db):
        e = db[eid]
        for k in MAX_DROPS:
            if k in e and not e[k]:
                del e[k]
        if kind == "mob" and isinstance(e.get("Ai"), int):
            e["Ai"] = "%02d" % e["Ai"]
        out.append(e)
    return out, version


# ---------------------------------------------------------------- yaml2sql（在暫存目錄執行，避免覆蓋 repo 的 sql-files）
class _KEY(ctypes.Structure):
    from ctypes import wintypes as _w
    _fields_ = [("bKeyDown", _w.BOOL), ("wRepeatCount", _w.WORD), ("wVirtualKeyCode", _w.WORD),
                ("wVirtualScanCode", _w.WORD), ("uChar", _w.WCHAR), ("dwControlKeyState", _w.DWORD)]


class _REC(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("KeyEvent", _KEY), ("_pad", ctypes.c_byte * 16)]
    _fields_ = [("EventType", ctypes.c_ushort), ("Event", _U)]


def feed_console(pid):
    """由無主控台的子程序執行：附加到 yaml2sql 的主控台並送入 y 鍵。"""
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    if not k32.AttachConsole(pid):
        sys.exit(2)
    h = k32.CreateFileW("CONIN$", 0xC0000000, 3, None, 3, 0, None)
    recs = (_REC * 80)()
    for i in range(80):
        r = recs[i]
        r.EventType = 1
        r.Event.KeyEvent.bKeyDown = (i % 2 == 0)
        r.Event.KeyEvent.wRepeatCount = 1
        r.Event.KeyEvent.wVirtualKeyCode = 0x59
        r.Event.KeyEvent.uChar = "y"
    written = wintypes.DWORD()
    k32.WriteConsoleInputW(h, recs, 80, ctypes.byref(written))
    k32.CloseHandle(h)
    sys.exit(0 if written.value else 3)


def _send_y_to_console(pid):
    """Detach 既有主控台後 AttachConsole，寫入若干次 Y（對 getch 多段確認）。

    從 cmd／bat 啟動時父行程常仍附在原主控台；不先 FreeConsole 會得到
    ERROR_ACCESS_DENIED (5)，Y 送不進去、yaml2sql 一直停在 (Y/N)。
    失敗回傳 Win32 錯誤碼，成功 0。
    """
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.FreeConsole()  # 忽略失敗：本來就沒有主控台時也無妨
    if not k32.AttachConsole(pid):
        return ctypes.get_last_error() or 2
    try:
        h = k32.CreateFileW("CONIN$", 0xC0000000, 3, None, 3, 0, None)
        if h in (-1, wintypes.HANDLE(-1).value):
            return ctypes.get_last_error() or 3
        recs = (_REC * 20)()
        for i in range(20):
            r = recs[i]
            r.EventType = 1
            r.Event.KeyEvent.bKeyDown = (i % 2 == 0)
            r.Event.KeyEvent.wRepeatCount = 1
            r.Event.KeyEvent.wVirtualKeyCode = 0x59
            r.Event.KeyEvent.uChar = "y"
        written = wintypes.DWORD()
        k32.WriteConsoleInputW(h, recs, 20, ctypes.byref(written))
        k32.CloseHandle(h)
        return 0 if written.value else 3
    finally:
        k32.FreeConsole()


def run_yaml2sql(tmp):
    """執行 yaml2sql。

    現行 yaml2sql.exe **未**編譯 CONVERT_ALL（字串可見 Do you want to convert…），
    Win32 getch 讀主控台而非 stdin，故必須 CREATE_NEW_CONSOLE＋AttachConsole 送 Y。
    每個 yml 約問 1～2 次（convert／overwrite）；R 全庫可數分鐘。
    """
    exe = os.path.join(tmp, "yaml2sql.exe")
    # 獨立主控台：getch 才吃得到 WriteConsoleInput；管道 echo y| 無效
    p = subprocess.Popen([exe], cwd=tmp, creationflags=subprocess.CREATE_NEW_CONSOLE)
    # 等新主控台起來再 attach（太早會 ERROR_FILE_NOT_FOUND=2）
    time.sleep(1.0)
    deadline = time.time() + 900  # R 全庫可超過數分鐘
    last_log = 0
    while p.poll() is None and time.time() < deadline:
        err = _send_y_to_console(p.pid)
        now = time.time()
        if err and now - last_log > 15:
            log("yaml2sql：等待確認中（AttachConsole err=%s，可忽略若視窗仍在轉）" % err)
            last_log = now
        time.sleep(0.4)
    if p.poll() is None:
        try:
            p.wait(timeout=120)
        except subprocess.TimeoutExpired:
            p.kill()
            raise SystemExit("yaml2sql 逾時（未編 CONVERT_ALL；確認是否卡在 Y/N 視窗）")
    if p.returncode not in (0, None):
        raise SystemExit("yaml2sql 失敗 rc=%s" % p.returncode)


def official_ids(chain):
    """官方底檔 ID：Pre-Re 鏈＝db/pre-re；R 鏈＝db/re（含 pandas/re）。"""
    prefixes = ("db/re/", "db/pandas/re/") if USE_RENEWAL else ("db/pre-re/",)
    return {int(e["Id"]) for rel, doc in chain
            if any(rel.lower().startswith(p) for p in prefixes)
            for e in doc.get("Body") or []}


def folder_ids(src_root, dirs, prefix):
    ids = set()
    for d in dirs:
        folder = os.path.join(src_root, d)
        if not os.path.isdir(folder):
            continue
        for fn in os.listdir(folder):
            if fn.lower().startswith(prefix) and fn.lower().endswith(".yml"):
                text = open(os.path.join(folder, fn), encoding="utf-8-sig", errors="ignore").read()
                ids.update(int(x) for x in re.findall(r"^\s*-\s*Id:\s*(\d+)", text, re.M))
    return ids


def renewal_ids(src_root, prefix):
    return folder_ids(src_root, (r"db\re", r"db\pandas\re"), prefix)


def prerenewal_ids(src_root, prefix):
    return folder_ids(src_root, (r"db\pre-re",), prefix)


def catalog_item_ids():
    """`自創.md` §2.1／§2.2 表格列出的道具 ID（§2.3 大量匯入不算）。"""
    p = os.path.join(PANDAS, "自創.md")
    if not os.path.isfile(p):
        return set()
    m = re.search(r"^### 2\.1.*?(?=^### 2\.3|^## )", open(p, encoding="utf-8-sig").read(), re.M | re.S)
    return {int(x) for x in re.findall(r"^\|\s*(\d+)\s*\|", m.group(0), re.M)} if m else set()


def build_sql(src_root, tmp):
    item_chain, mob_chain = yaml_chain(src_root, "db/item_db.yml"), yaml_chain(src_root, "db/mob_db.yml")
    items, iver = merge_db(item_chain, "item")
    mobs, mver = merge_db(mob_chain, "mob")
    item_ids, mob_ids = {e["Id"] for e in items}, {e["Id"] for e in mobs}
    # 自創＝現行模式官方底＋另一模式官方底都沒有的 ID，加上自創總冊有列的；大量 R 服飾匯入不算
    other = prerenewal_ids if USE_RENEWAL else renewal_ids
    custom = {"item": (item_ids - official_ids(item_chain) - other(src_root, "item_db"))
                      | (catalog_item_ids() & item_ids),
              "mob": mob_ids - official_ids(mob_chain) - other(src_root, "mob_db")}
    log("合併完成：道具 %d、怪物 %d（模式＝%s）" % (len(items), len(mobs), "Renewal" if USE_RENEWAL else "Pre-Re"))

    def dump(rel, typ, ver, body):
        path = os.path.join(tmp, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            yaml.safe_dump({"Header": {"Type": typ, "Version": ver}, "Body": body}, f,
                           allow_unicode=True, sort_keys=False, width=100000, default_flow_style=False)

    # 現行 yaml2sql.exe 隨 map 已切 R（DBPATH=re/），dump 必須對齊；Pre-Re 模式仍寫 pre-re（需 Pre-R 版 yaml2sql）
    if USE_RENEWAL:
        dump(r"db\re\item_db_usable.yml", "ITEM_DB", iver, items)
        dump(r"db\re\mob_db.yml", "MOB_DB", mver, mobs)
        mode_dir, item_sql, mob_sql = "renewal", "05.item_db_re_usable.sql", "06.mob_db_re.sql"
    else:
        dump(r"db\pre-re\item_db_usable.yml", "ITEM_DB", iver, items)
        dump(r"db\pre-re\mob_db.yml", "MOB_DB", mver, mobs)
        mode_dir, item_sql, mob_sql = "pre-renewal", "05.item_db_usable.sql", "06.mob_db.sql"
    shutil.copytree(os.path.join(PANDAS, r"doc\yaml\sql"), os.path.join(tmp, r"doc\yaml\sql"))
    shutil.copyfile(os.path.join(PANDAS, "yaml2sql.exe"), os.path.join(tmp, "yaml2sql.exe"))
    for f in os.listdir(PANDAS):
        if f.lower().endswith(".dll"):
            shutil.copyfile(os.path.join(PANDAS, f), os.path.join(tmp, f))
    run_yaml2sql(tmp)
    pre = os.path.join(tmp, r"sql-files\main\creation\use_sql_db", mode_dir)
    for f in (item_sql, mob_sql):
        if not os.path.isfile(os.path.join(pre, f)):
            # 相容：若 exe 模式與 --renewal 不一致，試另一目錄檔名
            alt = os.path.join(tmp, r"sql-files\main\creation\use_sql_db",
                               "pre-renewal" if mode_dir == "renewal" else "renewal")
            raise SystemExit("yaml2sql 沒有產生 %s（目錄 %s；另見 %s：%s）" % (
                f, pre, alt, os.listdir(alt) if os.path.isdir(alt) else "無"))
    return pre, item_sql, mob_sql, len(items), len(mobs), custom


def move_custom(db, table, ids):
    """FluxCP 以資料來自 *_db2 判定「自創」：把非官方 ID 移到 2 表。"""
    if not ids:
        return
    cols = ",".join("`%s`" % r[0] for r in db.query("SHOW COLUMNS FROM `%s`" % table))
    id_list = ",".join(str(i) for i in sorted(ids))
    db.run("INSERT INTO `{t}2` ({c}) SELECT {c} FROM `{t}` WHERE id IN ({i});"
           "DELETE FROM `{t}` WHERE id IN ({i});".format(t=table, c=cols, i=id_list), table + " 自創")


def read_sql(p):
    return open(p, encoding="utf-8-sig").read().replace(") ENGINE=MyISAM;", ") ENGINE=MyISAM DEFAULT CHARSET=utf8mb4;")


def header_cols(text):
    return {c.lower() for c in re.findall(r"^\s*`(\w+)`\s+\w", text, re.M)}


def missing_col_alters(table, header, data):
    have, out, seen = header_cols(header), [], set()
    # 只看行首的 INSERT/REPLACE 欄位清單；道具 Script 內的 query_sql("INSERT INTO ... (`char_id`...)") 不算
    for m in re.finditer(r"^\s*(?:REPLACE|INSERT)\s+INTO `\w+` \(([^)]*)\)", data, re.M):
        for c in re.findall(r"`(\w+)`", m.group(1)):
            if c.lower() in have or c.lower() in seen:
                continue
            seen.add(c.lower())
            # 切 R 後欄位變多：凡合法識別字一律自動 ALTER（不再白名單擋死）
            if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", c):
                raise SystemExit("yaml2sql 產生了非法欄位名 %s.%s" % (table, c))
            log("補欄位 %s.%s" % (table, c))
            cl = c.lower()
            if cl in ("magic_attack", "view", "weight", "attack", "defense", "range", "slots", "matk",
                      "equip_level_min", "equip_level_max", "weapon_level", "armor_level",
                      "resistance", "magic_resistance", "hp", "sp", "level", "base_exp", "job_exp", "mvp_exp") \
                    or cl.endswith("_exp") or cl.endswith("_range") or cl.endswith("_level"):
                coltype = "int(11) DEFAULT NULL"
            elif cl in ("alias_name", "gender", "name_japanese", "name_aegis", "name_english", "sprite",
                        "faction", "ai", "class", "race", "element", "size") or cl.startswith("name_"):
                coltype = "varchar(100) DEFAULT NULL"
            else:
                coltype = "tinyint(1) unsigned DEFAULT NULL"
            out.append("ALTER TABLE `%s` ADD COLUMN `%s` %s;" % (table, c, coltype))
    return out


def _flux_table_sql(text, re_name, flux_name):
    """yaml2sql／doc 的 *_re 表名改成 FluxCP 用的 item_db／mob_db。"""
    return text.replace("`%s`" % re_name, "`%s`" % flux_name).replace(re_name, flux_name)


def sql_data_only(text):
    """去掉 yaml2sql 附帶的 DROP/CREATE（否則會蓋掉我們剛 ALTER 的新欄）。"""
    out, skipping = [], False
    for line in text.splitlines(True):
        if re.match(r"^\s*DROP\s+TABLE\b", line, re.I):
            continue
        if re.match(r"^\s*CREATE\s+TABLE\b", line, re.I):
            skipping = True
            continue
        if skipping:
            if ";" in line:
                skipping = False
            continue
        out.append(line)
    return "".join(out)


def import_item_mob(db, pre, tmp, item_sql="05.item_db_usable.sql", mob_sql="06.mob_db.sql"):
    doc = os.path.join(tmp, r"doc\yaml\sql")
    # R 模式：用 item_db_re／mob_db_re 表結構（含 job_* 三轉職、resistance），再改名給 FluxCP
    # Pre-R：沿用 item_db／mob_db；若資料仍帶少數 R 欄則 missing_col_alters 補 ALTER
    if USE_RENEWAL:
        item_hdr = _flux_table_sql(read_sql(os.path.join(doc, "item_db_re.sql")), "item_db_re", "item_db")
        item2_hdr = _flux_table_sql(read_sql(os.path.join(doc, "item_db2_re.sql")), "item_db2_re", "item_db2")
        mob_hdr = _flux_table_sql(read_sql(os.path.join(doc, "mob_db_re.sql")), "mob_db_re", "mob_db")
        mob2_hdr = _flux_table_sql(read_sql(os.path.join(doc, "mob_db2_re.sql")), "mob_db2_re", "mob_db2")
    else:
        item_hdr = read_sql(os.path.join(doc, "item_db.sql"))
        item2_hdr = read_sql(os.path.join(doc, "item_db2.sql"))
        mob_hdr = read_sql(os.path.join(doc, "mob_db.sql"))
        mob2_hdr = read_sql(os.path.join(doc, "mob_db2.sql"))

    # 只留 REPLACE/INSERT；結構一律走 CREATE→逐條 ALTER→資料（避免單次 stdin 多句時 ALTER 未生效）
    item_data = sql_data_only(_flux_table_sql(read_sql(os.path.join(pre, item_sql)), "item_db_re", "item_db"))
    item_alt = missing_col_alters("item_db", item_hdr, item_data)
    db.run(item_hdr, "item_db create")
    if item_alt:
        db.run("\n".join(item_alt), "item_db alter")
    db.run(item_data, "item_db")
    item2_have = header_cols(item2_hdr)
    db.run(item2_hdr, "item_db2 create")
    item2_alts = [a.replace("`item_db`", "`item_db2`") for a in item_alt
                  if a.split("`")[3].lower() not in item2_have]
    if item2_alts:
        db.run("\n".join(item2_alts), "item_db2 alter")

    mob_data = sql_data_only(_flux_table_sql(read_sql(os.path.join(pre, mob_sql)), "mob_db_re", "mob_db"))
    mob_alt = missing_col_alters("mob_db", mob_hdr, mob_data)
    # 主表與 2 表欄位必須一致（FluxCP 用 SELECT * 合併）
    for c in sorted(header_cols(mob2_hdr) - header_cols(mob_hdr)):
        if not any("`%s`" % c in a for a in mob_alt):
            mob_alt.append("ALTER TABLE `mob_db` ADD COLUMN `%s` tinyint(1) unsigned DEFAULT NULL;" % c)
    db.run(mob_hdr, "mob_db create")
    if mob_alt:
        db.run("\n".join(mob_alt), "mob_db alter")
    db.run(mob_data, "mob_db")
    mob2_have = header_cols(mob2_hdr)
    db.run(mob2_hdr, "mob_db2 create")
    mob2_alts = [a.replace("`mob_db`", "`mob_db2`") for a in mob_alt
                 if a.split("`")[3].lower() not in mob2_have]
    if mob2_alts:
        db.run("\n".join(mob2_alts), "mob_db2 alter")
    db.run("UPDATE mob_db SET size='Small' WHERE size IS NULL;"
           "UPDATE mob_db SET race='Formless' WHERE race IS NULL;"
           "UPDATE mob_db SET element='Neutral' WHERE element IS NULL;"
           "UPDATE mob_db SET element_level=1 WHERE element_level IS NULL;", "怪物預設值")


def import_mob_skills(db, src_root):
    rows = db.query("SELECT id FROM mob_db UNION ALL SELECT id FROM mob_db2")
    mob_ids = {int(r[0]) for r in rows}
    skills = {}
    base = r"db\re\mob_skill_db.txt" if USE_RENEWAL else r"db\pre-re\mob_skill_db.txt"
    for rel in (base, r"db\import\mob_skill_db.txt"):
        p = os.path.join(src_root, rel)
        if not os.path.isfile(p):
            continue
        for line in open(p, encoding="utf-8", errors="replace"):
            line = line.split("//", 1)[0].rstrip("\r\n")
            f = [x.strip() for x in line.split(",")]
            if len(f) < 19:
                continue
            try:
                mid = int(f[0])
            except ValueError:
                continue
            if mid <= 0 or mid not in mob_ids:
                continue
            if f[1] == "clear":
                skills.pop(mid, None)
                continue
            lst = skills.setdefault(mid, [])
            if len(lst) < 50:
                lst.append(f[:19])

    def num(s, default="0"):
        try:
            return str(int(s))
        except ValueError:
            return default

    ddl = """
DROP TABLE IF EXISTS `{t}`;
CREATE TABLE `{t}` (
  `MOB_ID` int(11) NOT NULL, `INFO` text NOT NULL, `STATE` text NOT NULL, `SKILL_ID` int(11) NOT NULL,
  `SKILL_LV` tinyint(4) NOT NULL, `RATE` smallint(6) NOT NULL, `CASTTIME` mediumint(9) NOT NULL, `DELAY` int(11) NOT NULL,
  `CANCELABLE` text NOT NULL, `TARGET` text NOT NULL, `CONDITION` text NOT NULL, `CONDITION_VALUE` text,
  `VAL1` mediumint(9) DEFAULT NULL, `VAL2` mediumint(9) DEFAULT NULL, `VAL3` mediumint(9) DEFAULT NULL,
  `VAL4` mediumint(9) DEFAULT NULL, `VAL5` mediumint(9) DEFAULT NULL, `EMOTION` text, `CHAT` text,
  KEY `MOB_ID` (`MOB_ID`)
) ENGINE=MyISAM DEFAULT CHARSET=utf8mb4;
"""
    vals = []
    for mid in sorted(skills):
        for f in skills[mid]:
            v = [str(mid), sql_str(f[1]), sql_str(f[2])] + [num(x) for x in f[3:8]]
            v += [sql_str(f[8]), sql_str(f[9]), sql_str(f[10]), sql_str(f[11])]
            v += [num(x, "NULL") for x in f[12:17]] + [sql_str(f[17]), sql_str(f[18])]
            vals.append("(" + ",".join(v) + ")")
    sql = ddl.format(t="mob_skill_db") + ddl.format(t="mob_skill_db2")
    for i in range(0, len(vals), 500):
        sql += "INSERT INTO `mob_skill_db` VALUES " + ",\n".join(vals[i:i + 500]) + ";\n"
    db.run(sql, "mob_skill_db")
    return len(vals)


# ---------------------------------------------------------------- 客戶端：說明、圖示
def load_iteminfo():
    lua = lua51.LuaRuntime(encoding=None)
    lua.execute(open(os.path.join(CLIENT, r"System\iteminfo_sak.lub"), "rb").read())
    return lua.globals()[b"tbl"]


def colorize(text):
    parts = re.split(r"\^([0-9A-Fa-f]{6})", text)
    out, open_font = [parts[0]], False
    for i in range(1, len(parts), 2):
        if open_font:
            out.append("</font>")
            open_font = False
        if parts[i].lower() != "000000":
            out.append("<font color='#%s'>" % parts[i])
            open_font = True
        out.append(parts[i + 1])
    if open_font:
        out.append("</font>")
    return "".join(out)


def import_descriptions(db, tbl, ids):
    def dec(b):
        return b.decode("cp950", errors="replace") if isinstance(b, bytes) else str(b)
    rows = []
    for k, v in tbl.items():
        if not isinstance(k, int) or k not in ids:
            continue
        d = v[b"identifiedDescriptionName"]
        if d is None:
            continue
        desc = colorize("<br />".join(html.escape(dec(d[i])) for i in range(1, len(d) + 1)))
        if desc.strip():
            rows.append((k, desc))
    sql = "TRUNCATE TABLE cp_itemdesc;\n"
    for i in range(0, len(rows), 300):
        sql += "INSERT INTO cp_itemdesc (itemid,itemdesc) VALUES " + \
               ",".join("(%d,%s)" % (k, sql_str(d)) for k, d in rows[i:i + 300]) + ";\n"
    db.run(sql, "cp_itemdesc")
    return len(rows)


_CJK = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")


def decode_display_name(b):
    """iteminfo identifiedDisplayName（Big5 bytes）→ 文字；解不出來或空白回 None。"""
    if not isinstance(b, bytes):
        return None
    for codec in ("cp950", "big5hkscs"):
        try:
            s = b.decode(codec).strip()
        except UnicodeDecodeError:
            continue
        if s and "\ufffd" not in s:
            return s
    return None


def apply_item_names(db, tbl, backup_path=None):
    """把 iteminfo 的 identifiedDisplayName 寫進官網 item_db／item_db2.name_english。

    只動 FluxCP 網站表，不碰伺服器 YAML／遊戲 Name。
    規則：沒有中文顯示名→保留原名；現有 name_english 已含中文（自創道具多為此）→保留不覆蓋；
    其餘（英文官方名）→換成中文顯示名；相同不重寫。回傳 (改成中文筆數, 略過保留中文筆數, 無顯示名筆數)。
    """
    changed, kept_cjk, no_disp, updates, olds = 0, 0, 0, {"item_db": [], "item_db2": []}, []
    for table in ("item_db", "item_db2"):
        for r in db.query("SELECT id,name_english FROM `%s`" % table):
            iid, cur = int(r[0]), r[1]
            v = tbl[iid] if iid in tbl else None
            new = decode_display_name(v[b"identifiedDisplayName"]) if v is not None else None
            if new is None:
                no_disp += 1
            elif new == cur:
                pass
            elif _CJK.search(cur):
                kept_cjk += 1
            else:
                updates[table].append((iid, new[:100]))
                olds.append("%s\t%d\t%s" % (table, iid, cur))
                changed += 1
    if backup_path and olds:
        os.makedirs(os.path.dirname(backup_path), exist_ok=True)
        with open(backup_path, "w", encoding="utf-8", newline="\n") as f:
            f.write("table\tid\told_name_english\n" + "\n".join(olds) + "\n")
    for table, rows in updates.items():
        for i in range(0, len(rows), 500):
            db.run("".join("UPDATE `%s` SET name_english=%s WHERE id=%d;\n" % (table, sql_str(n), k)
                           for k, n in rows[i:i + 500]), table + " 名稱")
    return changed, kept_cjk, no_disp


def apply_mob_names(db):
    """把 updater\\mob_name_tw.tsv（產生台版怪物名.py 產出）的台版名寫進官網 mob_db／mob_db2.name_english。

    只動網站表；name_japanese 保留原名（列表「韓服名稱」欄，搜尋舊名仍查得到）。
    自創怪（mob_db2）現名已是中文者保留不覆蓋。回傳 (改名筆數, 略過筆數)。
    """
    path = os.path.join(PANDAS, r"updater\mob_name_tw.tsv")
    if not os.path.isfile(path):
        log("找不到 %s，怪物名維持 YAML 原名" % path)
        return 0, 0
    names = {}
    for line in open(path, encoding="utf-8-sig").read().splitlines()[1:]:
        f = line.split("\t")
        if len(f) >= 3 and f[0].isdigit() and f[2].strip():
            names[int(f[0])] = f[2].strip()[:100]
    changed, skipped = 0, 0
    for table in ("mob_db", "mob_db2"):
        sql = []
        for r in db.query("SELECT id,name_english FROM `%s`" % table):
            mid, cur = int(r[0]), r[1]
            new = names.get(mid)
            if not new or new == cur:
                continue
            if table == "mob_db2" and _CJK.search(cur):
                skipped += 1
                continue
            sql.append("UPDATE `%s` SET name_english=%s WHERE id=%d;\n" % (table, sql_str(new), mid))
        for i in range(0, len(sql), 500):
            db.run("".join(sql[i:i + 500]), table + " 台版怪物名")
        changed += len(sql)
    return changed, skipped


class Grf:
    def __init__(self, path, want):
        self.f = open(path, "rb")
        h = self.f.read(46)
        ver = struct.unpack("<I", h[42:46])[0]
        if ver >= 0x300:
            # 0x300（GRF Editor 大檔）：64 位元表位移、檔數不扣 seed、表前多 4 位元組、每筆位移 8 位元組
            off, n = struct.unpack("<QI", h[30:42])
            self.f.seek(46 + off + 4)
            ent_fmt, ent_len = "<IIIBQ", 21
        else:
            off, seed, cnt = struct.unpack("<III", h[30:42])
            n = cnt - seed - 7
            self.f.seek(46 + off)
            ent_fmt, ent_len = "<IIIBI", 17
        csize, usize = struct.unpack("<II", self.f.read(8))
        table = zlib.decompress(self.f.read(csize))
        self.entries, p = {}, 0
        for _ in range(n):
            e = table.index(b"\0", p)
            low = table[p:e].lower()
            cs, csa, rs, flags, offs = struct.unpack(ent_fmt, table[e + 1:e + 1 + ent_len])
            p = e + 1 + ent_len
            if flags & 1 and want(low):
                self.entries[low] = (cs, csa, rs, flags, offs)

    def read(self, key):
        cs, csa, rs, flags, offs = self.entries[key]
        if flags & 6:
            return None
        self.f.seek(46 + offs)
        data = self.f.read(csa)
        return zlib.decompress(data[:cs]) if cs != rs or rs != csa else data


def client_sources(want, loose_index):
    order = []
    for line in open(os.path.join(CLIENT, "DATA.INI"), encoding="latin-1"):
        m = re.match(r"\s*\d+\s*=\s*(.+?)\s*$", line)
        if m:
            order.append(m.group(1))
    out = []
    for name in order:
        if name.lower() == "data":
            out.append(("loose", loose_index()))
        elif os.path.isfile(os.path.join(CLIENT, name)):
            out.append(("grf", Grf(os.path.join(CLIENT, name), want)))
    return out


def fetch(sources, key):
    for t, s in sources:
        if t == "loose" and key in s:
            return open(s[key], "rb").read()
        if t == "grf" and key in s.entries:
            data = s.read(key)
            if data:
                return data
    return None


def build_icons(tbl, ids):
    subs = {b"item": "icons", b"collection": "images"}
    prefix = {s: b"data\\texture\\" + KR_UI.lower() + b"\\" + s + b"\\" for s in subs}

    def want(low):
        return any(low.startswith(p) for p in prefix.values())

    def loose_index():
        idx, tex = {}, os.path.join(CLIENT, "data", "texture")
        for folder in os.listdir(tex):
            codec = None
            for c in ("cp949", "cp950", "latin-1"):
                try:
                    if folder.encode(c).lower() == KR_UI.lower():
                        codec = c
                        break
                except UnicodeEncodeError:
                    pass
            if not codec:
                continue
            for sub in subs:
                d = os.path.join(tex, folder, sub.decode())
                if os.path.isdir(d):
                    for fn in os.listdir(d):
                        try:
                            idx.setdefault(prefix[sub] + fn.encode(codec).lower(), os.path.join(d, fn))
                        except UnicodeEncodeError:
                            pass
        return idx

    sources = client_sources(want, loose_index)
    stats = {d: 0 for d in subs.values()}
    for d in subs.values():
        os.makedirs(os.path.join(WEB, "data", "items", d), exist_ok=True)
    for k, v in tbl.items():
        if not isinstance(k, int) or k not in ids:
            continue
        res = v[b"identifiedResourceName"]
        if not isinstance(res, bytes) or not res:
            continue
        for sub, d in subs.items():
            data = fetch(sources, prefix[sub] + res.lower() + b".bmp")
            if not data:
                continue
            try:
                im = Image.open(io.BytesIO(data)).convert("RGBA")
            except Exception:
                continue
            px = im.load()
            for y in range(im.size[1]):
                for x in range(im.size[0]):
                    r, g, b, a = px[x, y]
                    if r >= 250 and g <= 10 and b >= 250:
                        px[x, y] = (0, 0, 0, 0)
            im.save(os.path.join(WEB, "data", "items", d, "%d.png" % k))
            stats[d] += 1
    return stats


# ---------------------------------------------------------------- 怪物圖（DivinePride，只補缺的）
def fetch_mob_images(db, src_root):
    rows = db.query("SELECT id,name_aegis FROM mob_db UNION ALL SELECT id,name_aegis FROM mob_db2")
    by_aegis = {r[1].upper(): int(r[0]) for r in rows}
    src = {int(r[0]): int(r[0]) for r in rows}
    avail = os.path.join(src_root, r"db\import\mob_avail.yml")
    if os.path.isfile(avail):
        for e in (load_yaml(avail).get("Body") or []):
            mid, sid = by_aegis.get(str(e.get("Mob")).upper()), by_aegis.get(str(e.get("Sprite")).upper())
            if mid:
                if sid:
                    src[mid] = sid
                else:
                    src.pop(mid, None)
    out_dir = os.path.join(WEB, "data", "monsters")
    os.makedirs(out_dir, exist_ok=True)
    todo = [(m, s) for m, s in src.items() if not os.path.exists(os.path.join(out_dir, "%d.png" % m))]

    def job(item):
        mid, sid = item
        req = urllib.request.Request("https://static.divine-pride.net/images/mobs/png/%d.png" % sid,
                                     headers={"User-Agent": "Mozilla/5.0 FreeRO-DB"})
        for _ in range(3):
            try:
                with urllib.request.urlopen(req, timeout=20) as resp:
                    data = resp.read()
                if data[:8] == b"\x89PNG\r\n\x1a\n":
                    open(os.path.join(out_dir, "%d.png" % mid), "wb").write(data)
                    return True
                return False
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return False
                time.sleep(1)
            except Exception:
                time.sleep(1)
        return False

    with ThreadPoolExecutor(4) as ex:
        ok = sum(ex.map(job, todo))
    return ok, len(todo)


# ---------------------------------------------------------------- 出沒地圖
def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


def conf_entries(root, rel, seen=None):
    seen = seen if seen is not None else set()
    p = os.path.join(root, rel.replace("/", "\\"))
    if p.lower() in seen or not os.path.isfile(p):
        return
    seen.add(p.lower())
    raw = open(p, "rb").read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp950", errors="replace")
    for line in strip_comments(text).splitlines():
        m = re.match(r"\s*(\w+)\s*:\s*(.+?)\s*$", line)
        if not m:
            continue
        k, v = m.group(1).lower(), m.group(2)
        if k == "import":
            yield from conf_entries(root, v, seen)
        else:
            yield k, v


def build_spawns(db, src_root):
    maps_loaded = {v.lower() for k, v in conf_entries(src_root, "conf/maps_athena.conf") if k == "map"}
    files = []
    scripts_main = "npc/re/scripts_main.conf" if USE_RENEWAL else "npc/pre-re/scripts_main.conf"
    for k, v in conf_entries(src_root, scripts_main):
        v = v.replace("\\", "/")
        if k == "npc" and v.lower() == "clear":
            files = []
        elif k == "npc" and v.lower() not in {f.lower() for f in files}:
            files.append(v)
        elif k == "delnpc":
            files = [f for f in files if f.lower() != v.lower()]

    rows = db.query("SELECT id,name_aegis FROM mob_db UNION ALL SELECT id,name_aegis FROM mob_db2")
    mob_ids = {int(r[0]) for r in rows}
    by_aegis = {r[1].upper(): int(r[0]) for r in rows}
    line_re = re.compile(r"^([A-Za-z0-9_@\-.]+)(?:,[^\t]*)?\t(monster|boss_monster|miniboss_monster)\t([^\t]*)\t([^\t\r\n]+)")
    agg = {}
    for f in files:
        p = os.path.join(src_root, f.replace("/", "\\"))
        if not os.path.isfile(p):
            continue
        for line in strip_comments(open(p, "rb").read().decode("latin-1")).splitlines():
            m = line_re.match(line.strip(" "))
            if not m or m.group(1).lower() not in maps_loaded:
                continue
            w4 = m.group(4).split(",")
            if len(w4) < 2:
                continue
            sprite = w4[0].strip()
            try:
                mid = int(sprite, 0)
            except ValueError:
                mid = by_aegis.get(sprite.upper())
            try:
                num = int(w4[1])
                d1 = int(w4[2]) if len(w4) > 2 and w4[2].strip() else 5000
                d2 = int(w4[3]) if len(w4) > 3 and w4[3].strip() else 0
            except ValueError:
                continue
            if not mid or mid not in mob_ids or num < 1:
                continue
            a = agg.setdefault((mid, m.group(1).lower()), [0, d1, d2, m.group(2) == "boss_monster"])
            a[0] += num
            a[1] = min(a[1], d1)

    names = {}
    blobs = [open(os.path.join(CLIENT, r"data\mapnametable.txt"), "rb").read()] \
        if os.path.isfile(os.path.join(CLIENT, r"data\mapnametable.txt")) else []
    key = b"data\\mapnametable.txt"
    for g in ("FS.grf", "tro.grf"):
        p = os.path.join(CLIENT, g)
        if os.path.isfile(p):
            grf = Grf(p, lambda low: low == key)
            if key in grf.entries:
                blobs.append(grf.read(key) or b"")
    for blob in blobs:
        for line in blob.decode("cp950", errors="replace").splitlines():
            m = re.match(r"\s*([^#\s/]+?)\.rsw#([^#]*)#", line)
            if m and m.group(2).strip():
                names.setdefault(m.group(1).lower(), m.group(2).strip())

    spawns = {}
    for (mid, mp), (num, d1, d2, boss) in agg.items():
        spawns.setdefault(str(mid), []).append([mp, num, d1, d2, 1 if boss else 0])
    for v in spawns.values():
        v.sort(key=lambda x: (-x[1], x[0]))
    used = sorted({s[0] for v in spawns.values() for s in v})
    out = os.path.join(WEB, "data", "spawns.json")
    tmp_out = out + ".tmp"
    with open(tmp_out, "w", encoding="utf-8") as fh:
        json.dump({"spawns": spawns, "maps": {m: names.get(m, "") for m in used}}, fh,
                  ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp_out, out)
    return len(files), len(spawns), len(used)


# ---------------------------------------------------------------- main
def main():
    global USE_RENEWAL
    ap = argparse.ArgumentParser(description="同步 FluxCP 資料庫網站")
    ap.add_argument("--src", choices=("prod", "test"), default="prod", help="資料來源：prod＝開服（預設）、test＝Pandas 測服")
    ap.add_argument("--renewal", action="store_true", help="走 R 版 Imports／re 怪物技能／re 出沒地圖（正式已切 R 時用）")
    ap.add_argument("--post-only", action="store_true",
                    help="表已匯入時：只重算自創搬移＋說明／圖示／出沒／技能（不跑 yaml2sql）")
    ap.add_argument("--names-only", action="store_true",
                    help="只把 iteminfo 中文顯示名寫進官網 item_db／item_db2.name_english（不匯表、不動圖示／說明）")
    ap.add_argument("--skip-icons", action="store_true", help="不重建道具圖示／大圖")
    ap.add_argument("--skip-mobimg", action="store_true", help="不下載缺少的怪物圖")
    ap.add_argument("--stage", action="store_true",
                    help="先匯入暫存庫 %s，驗證筆數後一次 RENAME 換上線（舊表留在 %s 可回滾）" % (STAGE_DB, OLD_DB))
    ap.add_argument("--feed-console", type=int, help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.feed_console:
        feed_console(args.feed_console)
    if args.stage and (args.post_only or args.names_only):
        raise SystemExit("--stage 只能用在完整同步（不可搭配 --post-only／--names-only）")
    USE_RENEWAL = bool(args.renewal)
    src_root = PROD if args.src == "prod" else PANDAS
    log("資料來源：%s（%s）" % (src_root, "Renewal" if USE_RENEWAL else "Pre-Re"))

    db = Db(PROD)
    live_db = db
    if args.stage:
        live_db.run("DROP DATABASE IF EXISTS `{s}`; CREATE DATABASE `{s}` DEFAULT CHARACTER SET utf8mb4;"
                    "CREATE TABLE `{s}`.`cp_itemdesc` LIKE `{l}`.`cp_itemdesc`;".format(s=STAGE_DB, l=live_db.live),
                    "建立暫存庫")
        db = Db(PROD, STAGE_DB)
        log("暫存模式：先匯入 %s" % STAGE_DB)
    n_items = n_mobs = 0
    if args.names_only:
        bak = os.path.join(PANDAS, "backup", "官網item名稱_%s.tsv" % time.strftime("%Y%m%d_%H%M%S"))
        c, k, nd = apply_item_names(db, load_iteminfo(), bak)
        log("官網道具名稱：改成中文 %d、保留既有中文 %d、無中文顯示名保留原名 %d（舊值備份 %s）" % (c, k, nd, bak))
        return
    if args.post_only:
        log("post-only：略過 yaml2sql／匯表，重算自創並補說明／圖／出沒")
        item_chain = yaml_chain(src_root, "db/item_db.yml")
        mob_chain = yaml_chain(src_root, "db/mob_db.yml")
        items, _ = merge_db(item_chain, "item")
        mobs, _ = merge_db(mob_chain, "mob")
        item_ids, mob_ids = {e["Id"] for e in items}, {e["Id"] for e in mobs}
        other = prerenewal_ids if USE_RENEWAL else renewal_ids
        custom = {"item": (item_ids - official_ids(item_chain) - other(src_root, "item_db"))
                          | (catalog_item_ids() & item_ids),
                  "mob": mob_ids - official_ids(mob_chain) - other(src_root, "mob_db")}
        n_items, n_mobs = len(items), len(mobs)
        move_custom(db, "item_db", custom["item"])
        move_custom(db, "mob_db", custom["mob"])
        log("自創搬移完成（道具 %d、怪物 %d）" % (len(custom["item"]), len(custom["mob"])))
    else:
        tmp = tempfile.mkdtemp(prefix="fluxcp_sync_")
        try:
            pre, item_sql, mob_sql, n_items, n_mobs, custom = build_sql(src_root, tmp)
            import_item_mob(db, pre, tmp, item_sql, mob_sql)
            move_custom(db, "item_db", custom["item"])
            move_custom(db, "mob_db", custom["mob"])
            log("道具／怪物表已匯入（自創道具 %d、自創怪物 %d）" % (len(custom["item"]), len(custom["mob"])))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    c, k = apply_mob_names(db)
    log("台版怪物名：改名 %d、自創中文保留 %d" % (c, k))
    log("怪物技能 %d 條" % import_mob_skills(db, src_root))

    ids = {int(r[0]) for r in db.query("SELECT id FROM item_db UNION ALL SELECT id FROM item_db2")}
    tbl = load_iteminfo()
    log("中文說明 %d 筆" % import_descriptions(db, tbl, ids))
    c, k, nd = apply_item_names(db, tbl)
    log("官網道具名稱：改成中文 %d、保留既有中文 %d、無中文顯示名保留原名 %d" % (c, k, nd))
    if not args.skip_icons:
        st = build_icons(tbl, ids)
        log("道具圖示 %d 張、大圖 %d 張" % (st["icons"], st["images"]))
    if not args.skip_mobimg:
        ok, todo = fetch_mob_images(db, src_root)
        log("怪物圖：缺 %d 張，下載成功 %d 張" % (todo, ok))
    nf, nm, nmap = build_spawns(db, src_root)
    log("出沒地圖：腳本 %d 個、怪物 %d 種、地圖 %d 張" % (nf, nm, nmap))
    # FluxCP TemporaryTable 合併 item_db+item_db2／mob_db+mob_db2；欄位不一致會炸道具／怪物頁
    assert_pair_schemas(db, "item_db", "item_db2")
    assert_pair_schemas(db, "mob_db", "mob_db2")
    if args.stage:
        swap_stage(live_db, n_items, n_mobs)
    log("完成：道具 %d、怪物 %d" % (n_items, n_mobs))


def swap_stage(live_db, n_items, n_mobs):
    """暫存庫筆數合理才換上線；單一 RENAME 原子互換，頁面不會查到半空表。"""
    def count(schema, t):
        return int(live_db.query("SELECT COUNT(*) FROM `%s`.`%s`" % (schema, t))[0][0])
    new = {t: count(STAGE_DB, t) for t in WEB_TABLES}
    old = {t: count(live_db.live, t) for t in WEB_TABLES}
    log("筆數 上線→暫存：" + "、".join("%s %d→%d" % (t, old[t], new[t]) for t in WEB_TABLES))
    if new["item_db"] + new["item_db2"] != n_items or new["mob_db"] + new["mob_db2"] != n_mobs:
        raise SystemExit("暫存庫道具／怪物筆數與 YAML 合併結果不符，未換上線（暫存庫保留供檢查）")
    for t in ("item_db", "mob_db", "mob_skill_db", "cp_itemdesc"):
        if new[t] < old[t] * 0.9:
            raise SystemExit("%s 筆數比上線少超過 10%%（%d→%d），未換上線" % (t, old[t], new[t]))
    pairs = []
    for t in WEB_TABLES:
        pairs.append("`{l}`.`{t}` TO `{o}`.`{t}`".format(l=live_db.live, o=OLD_DB, t=t))
        pairs.append("`{s}`.`{t}` TO `{l}`.`{t}`".format(s=STAGE_DB, l=live_db.live, t=t))
    live_db.run("DROP DATABASE IF EXISTS `{o}`; CREATE DATABASE `{o}` DEFAULT CHARACTER SET utf8mb4;"
                "RENAME TABLE {p}; DROP DATABASE `{s}`;".format(o=OLD_DB, s=STAGE_DB, p=", ".join(pairs)),
                "RENAME 換上線")
    log("已換上線；舊表在 %s（回滾：RENAME 回 %s）" % (OLD_DB, live_db.live))


def assert_pair_schemas(db, a, b):
    """確認兩表欄位名＋順序一致（避免 FluxCP TemporaryTable 21S01）。"""
    qa = ("SELECT COLUMN_NAME FROM information_schema.columns "
          "WHERE table_schema=DATABASE() AND table_name='%s' "
          "ORDER BY ORDINAL_POSITION" % a)
    qb = qa.replace(a, b, 1)
    ca = [r[0] for r in db.query(qa)]
    cb = [r[0] for r in db.query(qb)]
    if ca != cb:
        only_a = [c for c in ca if c not in cb]
        only_b = [c for c in cb if c not in ca]
        raise SystemExit("schema mismatch %s(%d) vs %s(%d); only_%s=%s only_%s=%s"
                         % (a, len(ca), b, len(cb), a, only_a[:20], b, only_b[:20]))
    log("schema OK：%s／%s 皆 %d 欄" % (a, b, len(ca)))


if __name__ == "__main__":
    main()
