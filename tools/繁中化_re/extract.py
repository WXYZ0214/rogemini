# -*- coding: utf-8 -*-
"""List unique player-visible English literals of one script that are not yet in the TM.

usage: python3 extract.py <repo-relative path> [--tm tm.json] [--out sidecar.json]
prints:  idx <TAB> [xN] <TAB> literal
"""
WORK = __import__('os').environ.get('RO_TW_WORK', __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import sys, os, json, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import read_lines, find_contexts, needs_translation

ROOT = __import__('os').environ.get('RO_ROOT', __import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__)))))
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('path')
    ap.add_argument('--tm', default=WORK + '/tm_global.json')
    ap.add_argument('--out', default=None)
    ap.add_argument('--no-fnavi', action='store_true')
    a = ap.parse_args()
    tm = {}
    if os.path.exists(a.tm):
        tm = json.load(open(a.tm, encoding='utf-8'))
    lines, enc, le = read_lines(os.path.join(ROOT, a.path))
    ctx = find_contexts(lines)
    if a.no_fnavi:
        ctx = [c for c in ctx if c['kind'] != 'F_Navi']
    order = []
    info = {}
    for c in ctx:
        t = c['text']
        if not needs_translation(t) or t in tm:
            continue
        if t not in info:
            info[t] = {'idx': len(order) + 1, 'line': c['line'] + 1, 'kind': c['kind'], 'count': 0}
            order.append(t)
        info[t]['count'] += 1
    side = {str(info[t]['idx']): {'text': t, 'line': info[t]['line'], 'kind': info[t]['kind'],
                                  'count': info[t]['count']} for t in order}
    out = a.out or (WORK + '/side/' + a.path.replace('/', '__') + '.json')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(side, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    sys.stderr.write('%s: enc=%s le=%s lines=%d  english-unique=%d  occurrences=%d  sidecar=%s\n' % (
        a.path, enc, le, len(lines), len(order), sum(v['count'] for v in info.values()), out))
    for t in order:
        v = info[t]
        print('%d\t%s%s' % (v['idx'], ('x%d\t' % v['count']) if v['count'] > 1 else '', t))


main()
