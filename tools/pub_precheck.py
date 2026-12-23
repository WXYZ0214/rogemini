# -*- coding: utf-8 -*-
# Read-only: what would each publisher change right now?
import importlib.util, sys
from pathlib import Path
U = Path(r'C:\Users\adi\Desktop\Pandas-1.2.4\updater')
def load(name, fn):
    spec = importlib.util.spec_from_file_location(name, U / fn); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
d = load('desk', '發布客戶端更新.py')
recs = d.scan_patch_slim()
old = d.read_manifest(d.PATCH_DIR / d.MANIFEST_NAME)
oldweb = d.read_manifest(d.WEB_DIR / d.MANIFEST_NAME)
new = {r: (dg, sz) for r, (dg, sz, _) in recs.items()}
print('desktop: patch filelist entries', len(old), 'scan', len(new), 'rogrf filelist', len(oldweb))
diff = sorted(set(old) ^ set(new)) + sorted(r for r in set(old) & set(new) if old[r] != new[r])
print('patch manifest vs current patch scan differences:', diff[:30], len(diff))
print('rogrf manifest == patch manifest:', oldweb == old)
needcopy = []
for r, (dg, sz, src) in recs.items():
    dst = d.WEB_DIR / Path(r)
    if not (dst.is_file() and dst.stat().st_size == sz and d.md5_file(dst) == dg):
        needcopy.append(r)
print('files that would be copied to rogrf:', needcopy[:30], len(needcopy))
w = load('web', '發布網頁說明補丁.py')
wdiff = []
for rel in w.MANIFEST:
    s = w.SRC / rel; t = w.DST / rel
    if not s.is_file():
        continue
    if not t.is_file() or w.md5_file(s) != w.md5_file(t):
        wdiff.append(rel)
print('webdata: files differing from 自由仙境:', wdiff)
