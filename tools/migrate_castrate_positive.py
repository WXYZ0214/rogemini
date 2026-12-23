# -*- coding: utf-8 -*-
"""
隨機附魔 261 VAR_CASTRATE（詠唱時間）改存正數的 DB 遷移工具。

  python tools\\migrate_castrate_positive.py            # 預設 dry-run：只 SELECT，輸出 backup\\castpos_preview_<時間>.txt
  python tools\\migrate_castrate_positive.py --apply    # 正式遷移（須主人下令、map/char-server 已全部停止）
  python tools\\migrate_castrate_positive.py --include-logs   # 連 picklog／guild_storage_log 也掃描（picklog 數百萬列，避免線上時段跑）；搭配 --apply 則一起翻正

--apply 流程：檢查 map-server.exe／char-server.exe 都不在執行 → 手動輸入 MIGRATE 確認
→ 受影響列完整備份（restore_options.sql 只還原 261 數值、<表>.sql 為 mysqldump --replace 完整列、<表>.tsv）到 backup\\castpos_<時間>\\
→ UPDATE ... SET option_valN = -option_valN WHERE option_idN=261 AND option_valN<0
→ 再 SELECT 驗證剩 0 筆。

連線比照 tools\\db.py：讀 開服\\conf\\inter_athena.conf 的 map_server_*，以 MYSQL_PWD 環境變數傳給 mysql.exe，
任何輸出都會遮蔽帳密。
"""
import argparse
import datetime
import os
import re
import subprocess
import sys

OPTION_ID = 261
LOG_TABLES = {'picklog', 'guild_storage_log'}
CONF = r'C:\Users\adi\Desktop\開服\conf\inter_athena.conf'
CONF_IMPORT = r'C:\Users\adi\Desktop\開服\conf\import\inter_conf.txt'
MYSQL = r'C:\xampp\mysql\bin\mysql.exe'
MYSQLDUMP = r'C:\xampp\mysql\bin\mysqldump.exe'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKUP_DIR = os.path.join(ROOT, 'backup')
GUARD_PROCESSES = ('map-server.exe', 'char-server.exe')

sys.stdout.reconfigure(encoding='utf-8')


def load_cfg():
    cfg = {}
    for path in (CONF, CONF_IMPORT):
        if not os.path.isfile(path):
            continue
        for line in open(path, encoding='utf-8', errors='replace'):
            if line.lstrip().startswith('//'):
                continue
            m = re.match(r'\s*(map_server_(?:ip|port|id|pw|db))\s*:\s*(\S*)', line)
            if m:
                cfg[m.group(1)] = m.group(2)
    missing = [k for k in ('map_server_ip', 'map_server_port', 'map_server_id', 'map_server_pw', 'map_server_db') if k not in cfg]
    if missing:
        sys.exit('ERROR: inter_athena.conf 缺少設定：' + ', '.join(missing))
    return cfg


CFG = load_cfg()


def mask(text):
    for k in ('map_server_pw', 'map_server_id'):
        if CFG.get(k):
            text = text.replace(CFG[k], '<hidden>')
    return text


def run_env():
    env = dict(os.environ)
    env['MYSQL_PWD'] = CFG['map_server_pw']
    return env


def conn_args():
    return ['-h', CFG['map_server_ip'], '-P', CFG['map_server_port'], '-u', CFG['map_server_id'],
            '--default-character-set=utf8mb4']


def sql(query):
    """執行 SQL，回傳 rows（list of list），第一列為欄名。"""
    cmd = [MYSQL] + conn_args() + ['-B', CFG['map_server_db']]
    p = subprocess.run(cmd, input=query.encode('utf-8'), stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=run_env())
    out = mask(p.stdout.decode('utf-8', errors='replace'))
    err = mask(p.stderr.decode('utf-8', errors='replace'))
    if p.returncode != 0:
        sys.exit('ERROR: mysql 失敗：' + err.strip())
    return [line.split('\t') for line in out.splitlines() if line != '']


def find_tables():
    rows = sql("SELECT TABLE_NAME, COLUMN_NAME FROM information_schema.COLUMNS "
               "WHERE TABLE_SCHEMA=DATABASE() AND COLUMN_NAME REGEXP '^option_(id|val)[0-9]+$' "
               "ORDER BY TABLE_NAME, COLUMN_NAME;")[1:]
    cols = {}
    for t, c in rows:
        cols.setdefault(t, set()).add(c)
    tables = {}
    for t, cs in cols.items():
        slots = sorted(int(c[len('option_id'):]) for c in cs
                       if c.startswith('option_id') and ('option_val' + c[len('option_id'):]) in cs)
        if slots:
            tables[t] = slots
    return tables


def table_columns(table):
    rows = sql("SELECT COLUMN_NAME, COLUMN_KEY FROM information_schema.COLUMNS "
               "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='%s' ORDER BY ORDINAL_POSITION;" % table)[1:]
    return [r[0] for r in rows], [r[0] for r in rows if r[1] == 'PRI']


def neg_cond(n):
    return 'option_id%d=%d AND option_val%d<0' % (n, OPTION_ID, n)


def any_neg_cond(slots):
    return ' OR '.join('(%s)' % neg_cond(n) for n in slots)


def count_neg(tables):
    """回傳 {table: {slot: count}}；每表只掃一次。"""
    res = {}
    for t, slots in tables.items():
        q = 'SELECT %s FROM `%s`;' % (', '.join('IFNULL(SUM(%s),0)' % neg_cond(n) for n in slots), t)
        vals = sql(q)[1]
        res[t] = {n: int(v) for n, v in zip(slots, vals)}
    return res


def count_pos(tables):
    res = {}
    for t, slots in tables.items():
        cond = ' OR '.join('(option_id%d=%d AND option_val%d>0)' % (n, OPTION_ID, n) for n in slots)
        res[t] = int(sql('SELECT COUNT(*) FROM `%s` WHERE %s;' % (t, cond))[1][0])
    return res


def running_guard_processes():
    p = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out = p.stdout.decode('mbcs', errors='replace').lower()
    return [name for name in GUARD_PROCESSES if '"%s"' % name in out]


def write_preview(path, tables, neg, pos, skipped):
    total = 0
    lines = ['# 261 VAR_CASTRATE 負值預覽（dry-run，只 SELECT）',
             '# 產生時間：' + datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
             '# 條件：option_idN=%d AND option_valN<0' % OPTION_ID,
             '# 未掃描（log 表，需 --include-logs）：' + (', '.join(skipped) or '無'), '']
    lines.append('## 各表筆數（每欄位）')
    for t in sorted(tables):
        per = neg.get(t, {})
        tsum = sum(per.values())
        total += tsum
        flag = '（log 表）' if t in LOG_TABLES else ''
        lines.append('%-20s 合計 %4d  ｜ %s ｜ 已是正值的列 %d %s' % (
            t, tsum, ' '.join('slot%d=%d' % (n, per.get(n, 0)) for n in tables[t]), pos.get(t, 0), flag))
    non_log = sum(sum(neg.get(t, {}).values()) for t in tables if t not in LOG_TABLES)
    lines.append('')
    lines.append('總計（欄位次數）：%d；非 log 表：%d' % (total, non_log))
    lines.append('')
    lines.append('## 明細')
    for t in sorted(tables):
        if not sum(neg.get(t, {}).values()):
            continue
        cols, pk = table_columns(t)
        keep = pk + [c for c in ('char_id', 'account_id', 'guild_id', 'nameid', 'refine', 'unique_id', 'status')
                     if c in cols and c not in pk]
        for n in tables[t]:
            if not neg.get(t, {}).get(n):
                continue
            rows = sql('SELECT %s, option_id%d, option_val%d FROM `%s` WHERE %s ORDER BY 1;' % (
                ', '.join('`%s`' % c for c in keep), n, n, t, neg_cond(n)))
            lines.append('### %s slot%d（%d 筆）' % (t, n, len(rows) - 1))
            lines.extend('\t'.join(r) for r in rows)
            lines.append('')
    with open(path, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('\n'.join(lines) + '\n')
    return total, non_log


def backup_rows(folder, tables):
    os.makedirs(folder, exist_ok=True)
    restore = ['-- 只還原 261 的 option_valN（把翻正的值改回原本負值）；完整列見 <表>.sql（mysqldump --replace）']
    for t, slots in tables.items():
        _, pk = table_columns(t)
        if not pk:
            sys.exit('ERROR: %s 沒有主鍵，無法產生精準還原檔，停止。' % t)
        for n in slots:
            rows = sql('SELECT %s, option_val%d FROM `%s` WHERE %s;' % (
                ', '.join('`%s`' % c for c in pk), n, t, neg_cond(n)))[1:]
            for r in rows:
                key = ' AND '.join("`%s`='%s'" % (c, v.replace("'", "''")) for c, v in zip(pk, r[:-1]))
                restore.append('UPDATE `%s` SET option_val%d=%s WHERE %s AND option_id%d=%d;' % (
                    t, n, r[-1], key, n, OPTION_ID))
    with open(os.path.join(folder, 'restore_options.sql'), 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('\n'.join(restore) + '\n')
    print('  還原檔 %s（%d 筆 UPDATE）' % (os.path.relpath(os.path.join(folder, 'restore_options.sql'), ROOT), len(restore) - 1))
    for t, slots in tables.items():
        where = any_neg_cond(slots)
        rows = sql('SELECT * FROM `%s` WHERE %s;' % (t, where))
        with open(os.path.join(folder, t + '.tsv'), 'w', encoding='utf-8', newline='\r\n') as f:
            f.write('\n'.join('\t'.join(r) for r in rows) + '\n')
        dump = os.path.join(folder, t + '.sql')
        cmd = [MYSQLDUMP] + conn_args() + ['--single-transaction', '--quick', '--no-create-info', '--skip-triggers',
                                           '--replace', '--where=' + where, CFG['map_server_db'], t]
        with open(dump, 'wb') as f:
            p = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE, env=run_env())
        if p.returncode != 0:
            sys.exit('ERROR: mysqldump %s 失敗：%s' % (t, mask(p.stderr.decode('utf-8', errors='replace')).strip()))
        print('  備份 %-20s %d 列 → %s' % (t, len(rows) - 1 if rows else 0, os.path.relpath(dump, ROOT)))


def main():
    ap = argparse.ArgumentParser(description='261 VAR_CASTRATE 負值 → 正值 遷移（預設 dry-run）')
    ap.add_argument('--apply', action='store_true', help='實際 UPDATE（須主人下令、伺服器已停）')
    ap.add_argument('--include-logs', action='store_true', help='連 picklog／guild_storage_log 也翻正')
    args = ap.parse_args()

    os.makedirs(BACKUP_DIR, exist_ok=True)
    ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    tables = find_tables()
    if not tables:
        sys.exit('ERROR: 找不到任何含 option_idN/option_valN 的表')
    skipped = sorted(t for t in tables if t in LOG_TABLES and not args.include_logs)
    tables = {t: s for t, s in tables.items() if t not in skipped}
    if skipped:
        print('略過 log 表（picklog 數百萬列，避免掃描拖慢線上 DB；要納入請加 --include-logs）：' + ', '.join(skipped))

    neg = count_neg(tables)
    pos = count_pos(tables)
    preview = os.path.join(BACKUP_DIR, 'castpos_preview_%s.txt' % ts)
    total, non_log = write_preview(preview, tables, neg, pos, skipped)
    for t in sorted(tables):
        s = sum(neg.get(t, {}).values())
        print('%-20s %4d%s' % (t, s, '  (log)' if t in LOG_TABLES else ''))
    print('總計 %d（非 log 表 %d）' % (total, non_log))
    print('預覽：' + os.path.relpath(preview, ROOT))

    if not args.apply:
        print('dry-run 完成，未寫入任何資料。')
        return

    running = running_guard_processes()
    if running:
        sys.exit('拒絕執行：%s 仍在執行（測服與正式共用同一 DB，任一 map/char-server 存檔都會蓋掉遷移）。請先全部關服。'
                 % ', '.join(running))

    targets = tables
    target_total = sum(sum(neg.get(t, {}).values()) for t in targets)
    if target_total == 0:
        print('沒有需要遷移的列。')
        return
    print('即將把 %d 個表、共 %d 個欄位的 261 負值翻成正值。' % (len(targets), target_total))
    if input('確認所有 map-server／char-server 已停止、DB 已另行完整備份？輸入 MIGRATE 繼續：').strip() != 'MIGRATE':
        sys.exit('已取消。')

    folder = os.path.join(BACKUP_DIR, 'castpos_%s' % ts)
    backup_rows(folder, {t: targets[t] for t in targets if sum(neg.get(t, {}).values())})

    stmts = ['START TRANSACTION;']
    for t, slots in targets.items():
        for n in slots:
            if neg.get(t, {}).get(n):
                stmts.append('UPDATE `%s` SET option_val%d = -option_val%d WHERE %s;' % (t, n, n, neg_cond(n)))
                stmts.append("SELECT '%s' t, %d n, ROW_COUNT() changed;" % (t, n))
    stmts.append('COMMIT;')
    for r in sql('\n'.join(stmts)):
        print('  ' + '\t'.join(r))

    after = count_neg(targets)
    left = sum(sum(v.values()) for v in after.values())
    print('驗證：剩餘負值 %d 筆' % left)
    print('備份資料夾：' + os.path.relpath(folder, ROOT))
    if left:
        sys.exit('WARNING: 仍有負值未遷移，請檢查！')


if __name__ == '__main__':
    main()
