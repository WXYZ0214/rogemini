# -*- coding: utf-8 -*-
"""Build tr/<name>.tsv from a python dict (M = {original: translation}).

usage: python3 mktsv.py <dict.py> <sidecar.json> <out.tsv>
The dict must cover every entry of the sidecar (1-based idx); nothing may be left over.
"""
import sys, json, importlib.util

spec = importlib.util.spec_from_file_location('m', sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
M = mod.M
d = json.load(open(sys.argv[2], encoding='utf-8'))
# PARTIAL = True in the dict module: allow translating only part of the sidecar (large files done in passes)
PARTIAL = getattr(mod, 'PARTIAL', False)
out, miss = [], []
# a dict keyed by the sidecar idx (ints) is accepted as well: {idx: translation}
byidx = bool(M) and all(isinstance(k, int) for k in M)
for k in sorted(d, key=int):
    t = d[k]['text']
    zh = M.get(int(k)) if byidx else M.get(t)
    if zh is not None:
        out.append('%s %s' % (k, zh))
    elif not PARTIAL:
        miss.append((k, t))
if miss:
    print('MISSING:', miss)
    raise SystemExit(1)
unused = set() if byidx else set(M) - set(d[k]['text'] for k in d)
if unused:
    print('UNUSED:', unused)
    raise SystemExit(1)
open(sys.argv[3], 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print('wrote %d entries -> %s' % (len(out), sys.argv[3]))
