# -*- coding: utf-8 -*-
"""Build en->zh item name map from db/*.yml (AegisName/Name) + tools/python/db/zh-tw/itemname.txt."""
WORK = __import__('os').environ.get('RO_TW_WORK', __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import re, glob, json, collections
ROOT = __import__('os').environ.get('RO_ROOT', __import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__)))))
tw={}
for line in open(ROOT+'/tools/python/db/zh-tw/itemname.txt',encoding='utf-8',errors='replace'):
    k,_,v=line.strip().partition(',')
    if k.isdigit(): tw[int(k)]=v
CJK=re.compile(r'[\u3400-\u9fff]')
def norm(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())
en2zh=collections.defaultdict(collections.Counter)
idname={}
for path in sorted(glob.glob(ROOT+'/db/**/item_db*.yml', recursive=True)):
    if '/import/' in path: continue
    lines=open(path,encoding='utf-8').read().split('\n')
    cur=None; aeg=None; nm=None
    def flush():
        if cur is None: return
        zh = tw.get(cur)
        if not zh and nm and CJK.search(nm): zh = nm
        if not zh: return
        idname[cur]=zh
        for key in (aeg, nm):
            if key and not CJK.search(key):
                en2zh[norm(key)][zh]+=1
    for l in lines:
        m=re.match(r'\s*- Id:\s*(\d+)', l)
        if m:
            flush(); cur=int(m.group(1)); aeg=None; nm=None; continue
        m=re.match(r'\s*AegisName:\s*(.+)', l)
        if m and cur is not None and aeg is None: aeg=m.group(1).strip()
        m=re.match(r'\s*Name:\s*(.+)', l)
        if m and cur is not None and nm is None: nm=m.group(1).strip()
    flush()
out={k:c.most_common(1)[0][0] for k,c in en2zh.items() if k}
json.dump({'en2zh':out,'id2zh':{str(k):v for k,v in idname.items()}}, open(WORK + '/items.json','w',encoding='utf-8'), ensure_ascii=False)
print('en keys', len(out), 'ids', len(idname))
