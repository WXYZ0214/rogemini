# -*- coding: utf-8 -*-
"""
【2026-10-15 主人決定保留重複、本工具未使用】
附魔維持「同屬性可重複」，src 的不重複改動已撤回；本工具只跑過 --dry-run，從未 --apply。
保留備查，刪除須主人同意。

合併「同一件道具內重複的隨機附魔 option ID」。

規則：同一件道具裡相同的 option_id 合成一條、數值相加，param 取第一條；
其餘條目依原順序往前補齊，後面空格清成 0（效果總和不變）。
例外：MAX_MERGE_OPTIONS（255 移動速度＝bSpeedRate 不疊加）取較大值。

用法（在 Pandas-1.2.4 根目錄）：
  python tools\\merge_dup_randopt.py              # 等同 --dry-run：只產生預覽報表，不寫 DB
  python tools\\merge_dup_randopt.py --dry-run
  python tools\\merge_dup_randopt.py --apply      # 真的寫入（須停服、主人下令）

--apply 會：
  1. 拒絕執行：只要有任何 map-server.exe／char-server.exe 在跑（測服或正式）。
     伺服器記憶體裡的道具會在存檔時蓋回舊值。
  2. 把受影響列備份到 backup\\randopt_merge_<時間>\\
     （restore_options.sql＝只還原附魔欄位；rows_<表>.sql＝mysqldump 完整列）
  3. LOCK TABLES 後逐列 UPDATE（WHERE 帶主鍵＋原本 15 個附魔欄位，避免蓋到期間被改的列）。
     多數表是 MyISAM，不支援交易回滾；失敗時用 restore_options.sql 還原。
  4. 重新 SELECT 驗證：0 件重複、每列都是預期的新值。

帳密：從 開服\\conf\\inter_athena.conf（＋import 覆寫檔）讀 map_server_*，
以環境變數 MYSQL_PWD 傳給 mysql.exe，不寫入任何檔案或輸出。
"""
import argparse
import csv
import datetime
import io
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROD = r'C:\Users\adi\Desktop\開服'
CONF = os.path.join(PROD, 'conf', 'inter_athena.conf')
MYSQL = r'C:\xampp\mysql\bin\mysql.exe'
MYSQLDUMP = r'C:\xampp\mysql\bin\mysqldump.exe'
MAX_OPT = 5
INT16_MIN, INT16_MAX = -32768, 32767

# 關鍵附魔：每件最多 1 條（只在 Slot 1 池）
KEY_OPTIONS = {256, 257, 264, 265, 266, 267, 268, 269} | set(range(176, 185))

# 不疊加、取最大值的附魔：合併時取較大值才會「效果不變」
# 255 VAR_MOVERATE＝bSpeedRate（pc.cpp: speed_rate = min(speed_rate, -val)）
MAX_MERGE_OPTIONS = {255}

# 表名 -> (主鍵欄位, 擁有者欄位或運算式, 擁有者標籤)
TABLES = {
    'inventory':        (['id'], 'char_id', 'char_id'),
    'cart_inventory':   (['id'], 'char_id', 'char_id'),
    'storage':          (['id'], 'account_id', 'account_id'),
    'guild_storage':    (['id'], 'guild_id', 'guild_id'),
    'stor1':            (['id'], 'account_id', 'account_id'),
    'stor2':            (['id'], 'account_id', 'account_id'),
    'stor3':            (['id'], 'account_id', 'account_id'),
    'mail_attachments': (['id', 'index'], '(SELECT m.dest_id FROM `mail` m WHERE m.id = t.id)', 'mail_dest_char_id'),
    'auction':          (['auction_id'], 'seller_id', 'seller_id'),
    'consign_items':    (['id'], 'char_id', 'char_id'),
}
# 歷史紀錄表：保留原樣，不合併
LOG_TABLES = {'picklog', 'guild_storage_log'}

OPT_COLS = []
for _i in range(MAX_OPT):
    OPT_COLS += ['option_id%d' % _i, 'option_val%d' % _i, 'option_parm%d' % _i]

DUP_COND = ('((option_id0<>0 AND option_id0 IN (option_id1,option_id2,option_id3,option_id4))'
            ' OR (option_id1<>0 AND option_id1 IN (option_id2,option_id3,option_id4))'
            ' OR (option_id2<>0 AND option_id2 IN (option_id3,option_id4))'
            ' OR (option_id3<>0 AND option_id3=option_id4))')


def q(name):
    return '`%s`' % name


# ---------------------------------------------------------------- DB 連線
def read_conf():
    cfg = {}
    files = [CONF]
    for path in files:
        if not os.path.isfile(path):
            continue
        for line in open(path, encoding='utf-8', errors='replace'):
            if line.lstrip().startswith('//'):
                continue
            m = re.match(r'\s*(map_server_(?:ip|port|id|pw|db))\s*:\s*(\S*)', line)
            if m:
                cfg[m.group(1)] = m.group(2)
            m = re.match(r'\s*import\s*:\s*(\S+)', line)
            if m:
                files.append(os.path.join(PROD, m.group(1).replace('/', os.sep)))
    for k in ('map_server_ip', 'map_server_port', 'map_server_id', 'map_server_pw', 'map_server_db'):
        if k not in cfg:
            sys.exit('conf 缺少 %s' % k)
    return cfg


CFG = read_conf()


def _mask(text):
    for k in ('map_server_pw', 'map_server_id'):
        if CFG.get(k):
            text = text.replace(CFG[k], '<hidden>')
    return text


def _env():
    env = dict(os.environ)
    env['MYSQL_PWD'] = CFG['map_server_pw']
    return env


def mysql(sql, check=True):
    """執行 SQL，回傳 [[欄位字串, ...], ...]（-B -N，tab 分隔）。"""
    cmd = [MYSQL, '-h', CFG['map_server_ip'], '-P', CFG['map_server_port'], '-u', CFG['map_server_id'],
           '--default-character-set=utf8mb4', '-B', '-N', CFG['map_server_db']]
    p = subprocess.run(cmd, input=sql.encode('utf-8'), stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=_env())
    out = _mask(p.stdout.decode('utf-8', errors='replace'))
    err = _mask(p.stderr.decode('utf-8', errors='replace'))
    if check and p.returncode != 0:
        raise RuntimeError('mysql 失敗 (exit %d): %s' % (p.returncode, err.strip()))
    rows = [line.split('\t') for line in out.splitlines() if line != '']
    return rows, p.returncode, err


def mysqldump(table, where, outfile):
    cmd = [MYSQLDUMP, '-h', CFG['map_server_ip'], '-P', CFG['map_server_port'], '-u', CFG['map_server_id'],
           '--default-character-set=utf8mb4', '--no-create-info', '--skip-extended-insert', '--replace',
           '--single-transaction', '--skip-triggers', '--where=' + where, CFG['map_server_db'], table]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=_env())
    if p.returncode != 0:
        raise RuntimeError('mysqldump %s 失敗: %s' % (table, _mask(p.stderr.decode('utf-8', errors='replace')).strip()))
    with open(outfile, 'wb') as f:
        f.write(p.stdout)


# ---------------------------------------------------------------- 合併邏輯
def merge(opts):
    """opts: [(id, val, parm)] x5 → (新 5 條, 是否溢位)。"""
    merged = []
    overflow = False
    for oid, val, parm in opts:
        if oid == 0:
            continue
        for m in merged:
            if m[0] == oid:
                m[1] = max(m[1], val) if oid in MAX_MERGE_OPTIONS else m[1] + val
                if m[1] < INT16_MIN or m[1] > INT16_MAX:
                    overflow = True
                break
        else:
            merged.append([oid, val, parm])
    while len(merged) < MAX_OPT:
        merged.append([0, 0, 0])
    return [tuple(m) for m in merged], overflow


def has_dup(opts):
    ids = [o[0] for o in opts if o[0] != 0]
    return len(ids) != len(set(ids))


def load_option_names():
    names = {}
    try:
        import yaml
    except ImportError:
        return names
    for rel in (r'db\import\item_randomopt_db.yml', r'db\re\item_randomopt_db.yml'):
        path = os.path.join(ROOT, rel)
        if not os.path.isfile(path):
            continue
        try:
            for e in yaml.safe_load(open(path, encoding='utf-8-sig'))['Body']:
                names.setdefault(int(e['Id']), e['Option'])
        except Exception:
            pass
    return names


OPT_NAMES = load_option_names()


def fmt_opts(opts):
    parts = []
    for oid, val, parm in opts:
        if oid == 0:
            parts.append('-')
        else:
            s = '%d:%d' % (oid, val)
            if parm:
                s += '(p%d)' % parm
            parts.append(s)
    return ' | '.join(parts)


# ---------------------------------------------------------------- 讀取資料
def discover_tables():
    rows, _, _ = mysql("SELECT TABLE_NAME, ENGINE FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() "
                       "AND TABLE_NAME IN (SELECT TABLE_NAME FROM information_schema.COLUMNS "
                       "WHERE TABLE_SCHEMA=DATABASE() AND COLUMN_NAME='option_id0');")
    return {r[0]: r[1] for r in rows}


def fetch_plan(engines):
    plan = []   # dict per row
    for table, (pks, owner, owner_label) in TABLES.items():
        if table not in engines:
            continue
        cols = ', '.join(['t.' + q(c) for c in pks] + [owner + ' AS owner', 't.nameid'] + ['t.' + c for c in OPT_COLS])
        rows, _, _ = mysql('SELECT %s FROM %s t WHERE %s ORDER BY %s;' % (
            cols, q(table), DUP_COND.replace('option_', 't.option_'), ', '.join('t.' + q(c) for c in pks)))
        for r in rows:
            n = len(pks)
            pk = [int(x) for x in r[:n]]
            owner_v = r[n]
            nameid = int(r[n + 1])
            vals = [int(x) for x in r[n + 2:]]
            old = [(vals[i * 3], vals[i * 3 + 1], vals[i * 3 + 2]) for i in range(MAX_OPT)]
            new, overflow = merge(old)
            plan.append({'table': table, 'pks': pks, 'pk': pk, 'owner_label': owner_label, 'owner': owner_v,
                         'nameid': nameid, 'old': old, 'new': new, 'overflow': overflow,
                         'key_after': sum(1 for o in new if o[0] in KEY_OPTIONS)})
    return plan


def count_dups(engines):
    res = {}
    for table in sorted(engines):
        rows, _, _ = mysql('SELECT COUNT(*) FROM %s WHERE %s;' % (q(table), DUP_COND))
        res[table] = int(rows[0][0])
    return res


# ---------------------------------------------------------------- 報表
def write_report(path, plan, engines, mode):
    by_table = {}
    for p in plan:
        by_table.setdefault(p['table'], []).append(p)
    out = io.StringIO()
    out.write('隨機附魔重複 option ID 合併 — %s\n' % mode)
    out.write('產生時間：%s\n' % datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    out.write('資料庫：%s@%s:%s\n' % (CFG['map_server_db'], CFG['map_server_ip'], CFG['map_server_port']))
    out.write('規則：同 ID 合成一條、數值相加、param 取第一條，依原順序往前補齊，後面清 0。\n')
    out.write('例外：%s 為不疊加 bonus，合併時取較大值（效果不變）。\n' % ', '.join(str(i) for i in sorted(MAX_MERGE_OPTIONS)))
    out.write('格式：id:數值(p=param)，5 格以 | 分隔，- 為空格。\n\n')

    out.write('== 各表受影響列數 ==\n')
    for table in TABLES:
        if table in engines:
            out.write('  %-18s %5d 列  (%s)\n' % (table, len(by_table.get(table, [])), engines[table]))
    out.write('  %-18s %5d 列\n' % ('合計', len(plan)))
    extra = sorted(set(engines) - set(TABLES) - LOG_TABLES)
    if extra:
        out.write('  !! 發現未列入工具的表（含 option_id0）：%s\n' % ', '.join(extra))
    out.write('  （歷史紀錄表 %s 不合併）\n\n' % ', '.join(sorted(LOG_TABLES)))

    overflow = [p for p in plan if p['overflow']]
    key_multi = [p for p in plan if p['key_after'] > 1]
    still_dup = [p for p in plan if has_dup(p['new'])]
    out.write('== 檢查 ==\n')
    out.write('  合併後數值超出 int16 (-32768~32767)：%d 列（這些列 --apply 會跳過）\n' % len(overflow))
    out.write('  合併後關鍵附魔 > 1 條：%d 列\n' % len(key_multi))
    out.write('  合併後仍有重複：%d 列\n' % len(still_dup))
    vals = [o[1] for p in plan for o in p['new'] if o[0]]
    if vals:
        out.write('  合併後數值範圍：%d ～ %d\n' % (min(vals), max(vals)))
    out.write('\n')
    for p in overflow + key_multi:
        out.write('  !! %s %s %s\n' % (p['table'], p['pk'], fmt_opts(p['new'])))

    out.write('== 明細 ==\n')
    for table in TABLES:
        rows = by_table.get(table, [])
        if not rows:
            continue
        out.write('\n[%s] %d 列\n' % (table, len(rows)))
        for p in rows:
            pk = ','.join('%s=%d' % (c, v) for c, v in zip(p['pks'], p['pk']))
            out.write('%s %s=%s nameid=%d%s\n' % (pk, p['owner_label'], p['owner'], p['nameid'],
                                                 '  [跳過:溢位]' if p['overflow'] else ''))
            out.write('    原：%s\n' % fmt_opts(p['old']))
            out.write('    新：%s\n' % fmt_opts(p['new']))

    ids = sorted({o[0] for p in plan for o in p['old'] if o[0]})
    if ids:
        out.write('\n== 出現的 option ID 對照 ==\n')
        for oid in ids:
            out.write('  %4d %s%s\n' % (oid, OPT_NAMES.get(oid, '?'), '  [關鍵]' if oid in KEY_OPTIONS else ''))
    with open(path, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(out.getvalue())


# ---------------------------------------------------------------- --apply
def running_servers():
    found = []
    for exe in ('map-server.exe', 'char-server.exe'):
        p = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq %s' % exe, '/FO', 'CSV', '/NH'],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        text = p.stdout.decode('mbcs', errors='replace')
        for row in csv.reader(text.splitlines()):
            if row and row[0].lower() == exe:
                found.append('%s PID %s' % (row[0], row[1]))
    return found


def pk_where(p, alias=''):
    return ' AND '.join('%s%s=%d' % (alias, q(c), v) for c, v in zip(p['pks'], p['pk']))


def opt_set(opts):
    parts = []
    for i, (oid, val, parm) in enumerate(opts):
        parts += ['option_id%d=%d' % (i, oid), 'option_val%d=%d' % (i, val), 'option_parm%d=%d' % (i, parm)]
    return ', '.join(parts)


def opt_match(opts):
    return opt_set(opts).replace(', ', ' AND ')


def do_apply(plan, engines, ts, assume_yes):
    procs = running_servers()
    if procs:
        print('拒絕執行：下列伺服器進程仍在執行（測服或正式皆不可）：')
        for s in procs:
            print('  ' + s)
        print('請先公告並關閉所有 map-server／char-server 後再執行。')
        return 3
    extra = sorted(set(engines) - set(TABLES) - LOG_TABLES)
    if extra:
        print('拒絕執行：發現未列入工具的表 %s，請先確認再加入 TABLES。' % ', '.join(extra))
        return 4

    todo = [p for p in plan if not p['overflow']]
    skipped = [p for p in plan if p['overflow']]
    if not todo:
        print('沒有需要合併的列。')
        return 0
    if any(p['key_after'] > 1 for p in todo):
        print('拒絕執行：有列合併後關鍵附魔 > 1 條，請先看報表。')
        return 5

    if not assume_yes:
        ans = input('將更新 %d 列（跳過 %d 列溢位）。輸入 MERGE 確認：' % (len(todo), len(skipped)))
        if ans.strip() != 'MERGE':
            print('已取消。')
            return 1

    bdir = os.path.join(ROOT, 'backup', 'randopt_merge_%s' % ts)
    os.makedirs(bdir, exist_ok=False)
    write_report(os.path.join(bdir, 'plan.txt'), plan, engines, '--apply 執行前計畫')

    # 1) 還原檔：只還原附魔欄位
    with open(os.path.join(bdir, 'restore_options.sql'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('-- 還原 randopt merge %s：把附魔欄位改回合併前\n' % ts)
        for p in todo:
            f.write('UPDATE %s SET %s WHERE %s;\n' % (q(p['table']), opt_set(p['old']), pk_where(p)))
    # 2) 完整列備份（mysqldump REPLACE）
    by_table = {}
    for p in todo:
        by_table.setdefault(p['table'], []).append(p)
    for table, rows in by_table.items():
        if len(rows[0]['pks']) == 1:
            where = '%s IN (%s)' % (q(rows[0]['pks'][0]), ','.join(str(p['pk'][0]) for p in rows))
        else:
            where = '(%s) IN (%s)' % (','.join(q(c) for c in rows[0]['pks']),
                                     ','.join('(%s)' % ','.join(str(v) for v in p['pk']) for p in rows))
        out = os.path.join(bdir, 'rows_%s.sql' % table)
        mysqldump(table, where, out)
        n = open(out, encoding='utf-8', errors='replace').read().count('REPLACE INTO')
        if n != len(rows):
            print('備份筆數不符：%s 預期 %d 實際 %d，中止（尚未寫入任何資料）。' % (table, len(rows), n))
            return 6
    print('備份完成：%s' % bdir)

    # 3) 寫入
    tables = sorted(by_table)
    sql = ['SET autocommit=0;', 'SET @n=0;',
           'LOCK TABLES %s;' % ', '.join('%s WRITE' % q(t) for t in tables)]
    for p in todo:
        sql.append('UPDATE %s SET %s WHERE %s AND %s;' % (q(p['table']), opt_set(p['new']), pk_where(p), opt_match(p['old'])))
        sql.append('SET @n=@n+ROW_COUNT();')
    sql += ['COMMIT;', 'UNLOCK TABLES;', 'SELECT @n;']
    rows, rc, err = mysql('\n'.join(sql), check=False)
    updated = int(rows[-1][0]) if rc == 0 and rows else -1
    log = ['apply %s' % ts, 'mysql exit=%d' % rc, 'updated=%d expected=%d' % (updated, len(todo))]
    if err.strip():
        log.append('stderr: ' + err.strip())

    # 4) 驗證
    ok = rc == 0 and updated == len(todo)
    mismatch = 0
    for p in todo:
        r, _, _ = mysql('SELECT %s FROM %s WHERE %s;' % (', '.join(OPT_COLS), q(p['table']), pk_where(p)))
        if not r:
            mismatch += 1
            continue
        v = [int(x) for x in r[0]]
        if [(v[i * 3], v[i * 3 + 1], v[i * 3 + 2]) for i in range(MAX_OPT)] != list(p['new']):
            mismatch += 1
    dups = count_dups(engines)
    remain = sum(n for t, n in dups.items() if t not in LOG_TABLES)
    log.append('verify mismatch=%d remain_dup(非紀錄表)=%d skipped_overflow=%d' % (mismatch, remain, len(skipped)))
    log.append('dup counts: ' + ', '.join('%s=%d' % kv for kv in dups.items()))
    ok = ok and mismatch == 0 and remain == len(skipped)
    log.append('RESULT: ' + ('OK' if ok else 'FAILED — 請用 restore_options.sql 還原並回報'))
    with open(os.path.join(bdir, 'apply_log.txt'), 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('\n'.join(log) + '\n')
    print('\n'.join(log))
    return 0 if ok else 2


def main():
    ap = argparse.ArgumentParser(description='合併同一件道具內重複的隨機附魔 option ID')
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--dry-run', action='store_true', help='（預設）只產生預覽報表')
    g.add_argument('--apply', action='store_true', help='備份後寫入 DB（須停服）')
    ap.add_argument('--yes', action='store_true', help='--apply 時略過 MERGE 確認輸入')
    args = ap.parse_args()

    sys.stdout.reconfigure(encoding='utf-8')
    ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    engines = discover_tables()
    plan = fetch_plan(engines)

    if args.apply:
        sys.exit(do_apply(plan, engines, ts, args.yes))

    path = os.path.join(ROOT, 'backup', 'randopt_merge_preview_%s.txt' % ts)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    write_report(path, plan, engines, '--dry-run 預覽（未寫入 DB）')
    by_table = {}
    for p in plan:
        by_table[p['table']] = by_table.get(p['table'], 0) + 1
    print('dry-run：未寫入資料庫。')
    for table in TABLES:
        if table in engines:
            print('  %-18s %5d 列' % (table, by_table.get(table, 0)))
    print('  合計 %d 列；溢位 %d；合併後關鍵附魔>1 條 %d；合併後仍重複 %d' % (
        len(plan), sum(p['overflow'] for p in plan), sum(p['key_after'] > 1 for p in plan),
        sum(has_dup(p['new']) for p in plan)))
    print('報表：%s' % path)


if __name__ == '__main__':
    main()
