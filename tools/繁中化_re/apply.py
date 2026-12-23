# -*- coding: utf-8 -*-
"""Apply translations to one script: UTF-8 (no BOM) + CRLF output.

usage: python3 apply.py <repo-relative path> --trans trans.tsv [--tm tm_global.json]
trans.tsv lines:  idx <TAB> translation
"""
WORK = __import__('os').environ.get('RO_TW_WORK', __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import sys, os, json, argparse, collections, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import read_lines, find_contexts, needs_translation, COLOR_RE

ROOT = __import__('os').environ.get('RO_ROOT', __import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__)))))
def colon_pattern(s):
    return [seg == '' for seg in s.split(':')]


def check(orig, zh, kind):
    errs = []
    if '"' in zh:
        errs.append('contains double quote')
    if '\n' in zh or '\r' in zh:
        errs.append('contains newline')
    if kind == 'select' and colon_pattern(orig) != colon_pattern(zh):
        errs.append('select option layout changed (%r -> %r)' % (orig, zh))
    if sorted(COLOR_RE.findall(orig)) != sorted(COLOR_RE.findall(zh)):
        errs.append('colour codes changed')
    try:
        zh.encode('cp950')
    except UnicodeEncodeError as e:
        errs.append('not cp950-encodable: %r' % zh[e.start:e.end])
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('path')
    ap.add_argument('--trans', required=True)
    ap.add_argument('--tm', default=WORK + '/tm_global.json')
    ap.add_argument('--no-fnavi', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--leftover', default=WORK + '/leftover.txt')
    ap.add_argument('--extra', action='append', default=[], help='"old|new" exact literal replacement (non-display line, e.g. NPC name in set)')
    ap.add_argument('--extra-file', help='JSON file with [[line_no_or_null, "old", "new"], ...] exact literal replacements')
    ap.add_argument('--allow-colon-change', action='store_true', help='permit an --extra that changes the number of half-width ":" (only for literals that are NOT menu fragments)')
    a = ap.parse_args()

    side = json.load(open(WORK + '/side/' + a.path.replace('/', '__') + '.json', encoding='utf-8'))
    ftm = {}
    conflicts = []
    for line in open(a.trans, encoding='utf-8'):
        line = line.rstrip('\n')
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        m = re.match(r'^(\d+)\s+(.*)$', line)
        if not m:
            print('BAD LINE (need: idx<space>text):', line[:80]); sys.exit(1)
        k, zh = m.group(1), m.group(2)
        if k not in side:
            print('UNKNOWN IDX', k, '->', zh[:60]); sys.exit(1)
        orig = side[k]['text']
        zh = zh.strip()
        errs = check(orig, zh, side[k]['kind'])
        if errs:
            print('REJECT idx %s (%r): %s' % (k, orig[:60], '; '.join(errs))); sys.exit(1)
        if orig in ftm and ftm[orig] != zh:
            conflicts.append((orig, ftm[orig], zh))
        ftm[orig] = zh
    if conflicts:
        print('CONFLICT inside file translations:')
        for o, x, y in conflicts:
            print('  ', repr(o), x, '|', y)
        sys.exit(1)

    gtm = {}
    if os.path.exists(a.tm):
        gtm = json.load(open(a.tm, encoding='utf-8'))
    merged = dict(gtm)
    merged.update(ftm)

    full = os.path.join(ROOT, a.path)
    lines, enc, le = read_lines(full)
    ctx = find_contexts(lines)
    if a.no_fnavi:
        ctx = [c for c in ctx if c['kind'] != 'F_Navi']
    byline = collections.defaultdict(list)
    for c in ctx:
        byline[c['line']].append(c)
    nrep = 0
    changed_lines = set()
    for li, cs in byline.items():
        cs = sorted(cs, key=lambda c: -c['start'])
        new = lines[li]
        for c in cs:
            zh = merged.get(c['text'])
            if zh is None or zh == c['text']:
                continue
            assert new[c['start']:c['end']] == c['text'], (a.path, li + 1, c)
            new = new[:c['start']] + zh + new[c['end']:]
            nrep += 1
            changed_lines.add(li + 1)
        lines[li] = new
    # leftovers
    ctx2 = find_contexts(lines)
    if a.no_fnavi:
        ctx2 = [c for c in ctx2 if c['kind'] != 'F_Navi']
    left = [c for c in ctx2 if needs_translation(c['text'])]
    print('%s: enc=%s le=%s -> utf-8/crlf; replaced=%d in %d lines; leftover english literals=%d (%d unique)' % (
        a.path, enc, le, nrep, len(changed_lines), len(left), len(set(c['text'] for c in left))))
    with open(a.leftover, 'a', encoding='utf-8') as fh:
        for c in left:
            fh.write('%s:%d\t%s\t%s\n' % (a.path, c['line'] + 1, c['kind'], c['text']))
    if a.dry_run:
        return
    entries = []
    for e in a.extra:
        parts = e.split('|')
        if len(parts) == 3:
            entries.append([int(parts[0]), parts[1], parts[2]])
        else:
            entries.append([None, parts[0], parts[1]])
    if a.extra_file:
        entries += json.load(open(a.extra_file, encoding='utf-8'))
    if entries:
        exlog = WORK + '/extras.json'
        ex = json.load(open(exlog, encoding='utf-8')) if os.path.exists(exlog) else {}
        cur = ex.setdefault(a.path, [])
        for ent in entries:
            lno, old, new = ent[0], ent[1], ent[2]
            cnt = ent[3] if len(ent) > 3 else 1
            if not (re.fullmatch(r'"[^"\n]*"', old) and re.fullmatch(r'"[^"\n]*"', new)):
                print('ABORT: extra must be complete string literals:', old, new); sys.exit(1)
            try:
                new.encode('cp950')
            except UnicodeEncodeError:
                print('ABORT: extra not cp950-encodable:', new); sys.exit(1)
            # select()/menu() split options on the half-width ':' only (src/map/script.cpp: menu_countoptions),
            # so turning a menu separator into '：' silently merges the options.
            if old.count(':') != new.count(':') and not a.allow_colon_change:
                print('ABORT: extra changes the number of half-width ":" (menu separators must stay ASCII, or pass --allow-colon-change if this literal is not a menu fragment):', old, new); sys.exit(1)
            if lno is None:
                n = sum(l.count(old) for l in lines)
                if n != 1:
                    print('ABORT: extra %r occurs %d times (need exactly 1 or give a line number)' % (old, n)); sys.exit(1)
                idxs = [i for i, l in enumerate(lines) if old in l]
            else:
                if lines[lno - 1].count(old) != cnt:
                    print('ABORT: extra %r found %d times on line %d (need %d)' % (old, lines[lno - 1].count(old), lno, cnt)); sys.exit(1)
                idxs = [lno - 1]
            for i in idxs:
                l = lines[i]
                pos = l.find(old)
                cs = l.find('//')
                if cs != -1 and cs < pos and '//' not in l[:cs]:
                    print('ABORT: extra %r is inside a comment' % old); sys.exit(1)
                lines[i] = l.replace(old, new)
            rec = [lno, old, new] + ([cnt] if cnt != 1 else [])
            if rec not in cur:
                cur.append(rec)
            print('  extra: %s -> %s' % (old, new))
        json.dump(ex, open(exlog, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    data = '\r\n'.join(lines).encode('utf-8')
    if b'\xef\xbf\xbd' in data:
        print('ABORT: FFFD in output'); sys.exit(1)
    open(full, 'wb').write(data)
    # grow the global TM (first translation wins; report clashes)
    added = clash = 0
    for o, z in ftm.items():
        if o not in gtm:
            gtm[o] = z; added += 1
        elif gtm[o] != z:
            clash += 1
            print('  tm clash (kept existing): %r  existing=%r  new=%r' % (o[:50], gtm[o], z))
    json.dump(gtm, open(a.tm, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('  global tm: +%d entries (clashes kept: %d), total %d' % (added, clash, len(gtm)))


main()
