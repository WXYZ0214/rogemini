# -*- coding: utf-8 -*-
"""產生「創建道具」客戶端黑名單（隨身管家 gm_create_item 用）
用法：python gen_createitem_blocklist.py [--lub 路徑] [--client 客戶端資料夾] [--db 伺服器根目錄] [--out npc檔]
預設讀「已發布」的 C:\\xampp\\htdocs\\patch\\System\\iteminfo_sak.lub、桌面 自由仙境 的 GRF（依 DATA.INI）與 data 資料夾，
伺服器道具清單讀 <db>\\db\\pre-re\\item_db_*.yml + db\\import\\item_db.yml。
擋：1=客戶端 lub 沒有這個編號 2=名稱空白或 (null) 3=道具圖示 bmp 在所有 GRF 與 data 資料夾都找不到
輸出 npc/custom/createitem_blocklist.txt（Big5+CRLF），NPC 名 CreateItemBlock，變數 .bad[道具ID]=原因碼。
每次發布客戶端更新（改 iteminfo_sak.lub 或 GRF）後要重跑，再對正式服 admin:@reloadnpcfile npc/custom/createitem_blocklist.txt
"""
import sys, os, re, argparse, configparser
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from grf_reader import read_index
sys.stdout.reconfigure(encoding='utf-8')
ap = argparse.ArgumentParser()
ap.add_argument('--lub', default=r'C:\xampp\htdocs\patch\System\iteminfo_sak.lub')
ap.add_argument('--client', default=r'C:\Users\adi\Desktop\自由仙境')
ap.add_argument('--db', default=r'C:\Users\adi\Desktop\開服')
ap.add_argument('--out', default=None)
ap.add_argument('--no-icon', action='store_true', help='不檢查圖示')
a = ap.parse_args()
out = a.out or os.path.join(a.db, 'npc', 'custom', 'createitem_blocklist.txt')

# 伺服器道具
srv = set()
dbfiles = [os.path.join(a.db, 'db', 'pre-re', f) for f in ('item_db_usable.yml', 'item_db_equip.yml', 'item_db_etc.yml')] + [os.path.join(a.db, 'db', 'import', 'item_db.yml')]
for p in dbfiles:
    for m in re.finditer(rb'^\s*-\s*Id:\s*(\d+)', open(p, 'rb').read(), re.M):
        srv.add(int(m.group(1)))

# 客戶端 lub
raw = open(a.lub, 'rb').read()
starts = [(m.start(), int(m.group(1))) for m in re.finditer(rb'^[ \t]*\[(\d+)\][ \t]*=[ \t]*\{', raw, re.M)]
pn = re.compile(rb'(?<![A-Za-z])identifiedDisplayName\s*=\s*"(.*?)"')
pr = re.compile(rb'(?<![A-Za-z])identifiedResourceName\s*=\s*"(.*?)"')
cli = {}
for k, (s, iid) in enumerate(starts):
    e = starts[k + 1][0] if k + 1 < len(starts) else len(raw)
    m = pn.search(raw, s, e); r = pr.search(raw, s, e)
    cli[iid] = (m.group(1) if m else b'', r.group(1) if r else b'')

# 圖示檔名集合
icons = set()
UI = '유저인터페이스'.encode('cp949')
pre = (b'data\\texture\\' + UI + b'\\item\\').lower()
if not a.no_icon:
    cfg = configparser.ConfigParser(); cfg.read(os.path.join(a.client, 'DATA.INI'), encoding='latin-1')
    grfs = [v for k, v in cfg['Data'].items() if v.lower().endswith('.grf')]
    for g in grfs:
        p = os.path.join(a.client, g)
        if not os.path.exists(p): continue
        _, _, ents = read_index(p)
        for x in ents:
            n = x[0].replace(b'/', b'\\').lower()
            if n.startswith(pre) and n.endswith(b'.bmp'): icons.add(n[len(pre):-4])
    for r, d, f in os.walk(os.path.join(a.client, 'data', 'texture')):
        if os.path.basename(r).lower() != 'item': continue
        for fn in f:
            if not fn.lower().endswith('.bmp'): continue
            for enc in ('latin-1', 'cp949', 'cp950'):
                try: icons.add(fn[:-4].encode(enc).lower())
                except Exception: pass

bad = {}
for iid in sorted(srv):
    if iid not in cli: bad[iid] = 1; continue
    name, res = cli[iid]
    if name.strip() in (b'', b'(null)', b'null'): bad[iid] = 2; continue
    if not a.no_icon and res.lower() not in icons: bad[iid] = 3
cnt = {c: sum(1 for v in bad.values() if v == c) for c in (1, 2, 3)}

L = ['//===== 自由仙境：創建道具客戶端黑名單（自動產生，勿手改）=====',
     '// 產生工具：Pandas-1.2.4\\tools\\gen_createitem_blocklist.py',
     '// 來源 lub：' + a.lub,
     '// 伺服器道具 %d、客戶端 lub %d、圖示 %d；擋 %d（1=客戶端無此編號 %d、2=名稱空白/(null) %d、3=圖示不存在 %d）' % (len(srv), len(cli), len(icons), len(bad), cnt[1], cnt[2], cnt[3]),
     '// 供 vip_autofarm.txt gm_create_item 用 getvariableofnpc(.bad[id],"CreateItemBlock") 查詢',
     '-\tscript\tCreateItemBlock\t-1,{',
     '\tend;',
     'OnInit:',
     '\tcleararray .bad, 0, 0;']
ids = sorted(bad)
for i in range(0, len(ids), 20):
    L.append('\t' + ''.join('.bad[%d]=%d;' % (x, bad[x]) for x in ids[i:i + 20]))
L += ['\t.count = %d;' % len(bad), '\tend;', '}', '']
open(out, 'wb').write('\r\n'.join(L).encode('cp950'))
print('server', len(srv), 'client', len(cli), 'icons', len(icons), 'blocked', len(bad), cnt)
for t in (7260, 6994, 22945, 501, 39486, 39488):
    print(t, 'in_srv' if t in srv else 'NOT_srv', bad.get(t, 0))
print('out', out)