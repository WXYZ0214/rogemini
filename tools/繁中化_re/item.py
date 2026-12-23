# -*- coding: utf-8 -*-
WORK = __import__('os').environ.get('RO_TW_WORK', __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import sys, json, re
d=json.load(open(WORK + '/items.json',encoding='utf-8'))
en2zh=d['en2zh']; id2zh=d['id2zh']
def norm(s): return re.sub(r'[^a-z0-9]', '', s.lower())
for a in sys.argv[1:]:
    if a.isdigit():
        print(a, id2zh.get(a,'?'))
    else:
        z=en2zh.get(norm(a))
        print('%s -> %s' % (a, z if z else '??'))
