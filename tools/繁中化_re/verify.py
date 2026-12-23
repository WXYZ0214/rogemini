# -*- coding: utf-8 -*-
"""Verify a translated script against its git HEAD version.

usage: python3 verify.py <repo-relative path> [<path> ...]
Checks: only player-visible literals changed (skeleton identical), select option
layout preserved, UTF-8 without BOM, CRLF only, no U+FFFD, cp950-encodable.
"""
WORK = __import__('os').environ.get('RO_TW_WORK', __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import sys, os, subprocess, argparse, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import read_lines, find_contexts, needs_translation, COLOR_RE

ROOT = __import__('os').environ.get('RO_ROOT', __import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__)))))
MARK = '\x00'


def colon_pattern(s):
    return [seg == '' for seg in s.split(':')]


def skeleton(lines):
    ctx = find_contexts(lines)
    byline = {}
    for c in ctx:
        byline.setdefault(c['line'], []).append(c)
    out = []
    lits = []
    for li, line in enumerate(lines):
        cs = sorted(byline.get(li, []), key=lambda c: -c['start'])
        new = line
        for c in cs:
            new = new[:c['start']] + MARK + new[c['end']:]
        out.append(new)
        lits.append([(c['kind'], c['idx'], c['text']) for c in sorted(byline.get(li, []), key=lambda c: c['start'])])
    return out, lits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('paths', nargs='+')
    ap.add_argument('--ref', default='HEAD')
    a = ap.parse_args()
    bad = 0
    for p in a.paths:
        full = os.path.join(ROOT, p)
        raw = open(full, 'rb').read()
        orig_raw = subprocess.run(['git', '-C', ROOT, 'show', '%s:%s' % (a.ref, p)],
                                  capture_output=True).stdout
        errs = []
        if raw.startswith(b'\xef\xbb\xbf'):
            errs.append('BOM present')
        if b'\xef\xbf\xbd' in raw:
            errs.append('U+FFFD present')
        lf = raw.count(b'\n'); crlf = raw.count(b'\r\n')
        if lf and crlf != lf:
            errs.append('lone LF: %d' % (lf - crlf))
        try:
            raw.decode('utf-8')
        except UnicodeDecodeError as e:
            errs.append('not utf-8: %s' % e)
        try:
            raw.decode('utf-8').encode('cp950')
        except UnicodeEncodeError as e:
            errs.append('not cp950-encodable: %r' % raw.decode('utf-8', 'replace')[e.start:e.end])
        exlog = WORK + '/extras.json'
        ex = json.load(open(exlog, encoding='utf-8')).get(p, []) if os.path.exists(exlog) else []
        old_lines, _, _ = read_lines_from_bytes(orig_raw)
        for ent in ex:
            lno, old, new = ent[0], ent[1], ent[2]
            cnt = ent[3] if len(ent) > 3 else 1
            if lno is None:
                if sum(l.count(old) for l in old_lines) != cnt:
                    errs.append('extra %r found %d times in HEAD version (need %d)' % (old, sum(l.count(old) for l in old_lines), cnt))
                old_lines = [l.replace(old, new) if old in l else l for l in old_lines]
            else:
                if old_lines[lno - 1].count(old) != cnt:
                    errs.append('extra %r found %d times on HEAD line %d (need %d)' % (old, old_lines[lno - 1].count(old), lno, cnt))
                else:
                    old_lines[lno - 1] = old_lines[lno - 1].replace(old, new)
        new_lines, enc, le = read_lines(full)
        if len(old_lines) != len(new_lines):
            errs.append('line count %d -> %d' % (len(old_lines), len(new_lines)))
        else:
            so, lo = skeleton(old_lines)
            sn, ln = skeleton(new_lines)
            for i, (x, y) in enumerate(zip(so, sn), 1):
                if x != y:
                    errs.append('line %d skeleton changed: %r != %r' % (i, x[:90], y[:90]))
                    break
            for i, (x, y) in enumerate(zip(lo, ln), 1):
                if len(x) != len(y):
                    errs.append('line %d literal count changed' % i); break
                for (k1, i1, t1), (k2, i2, t2) in zip(x, y):
                    if k1 != k2 or i1 != i2:
                        errs.append('line %d context changed' % i); break
                    if k1 == 'select' and colon_pattern(t1) != colon_pattern(t2):
                        errs.append('line %d select layout changed: %r -> %r' % (i, t1, t2)); break
                    if sorted(COLOR_RE.findall(t1)) != sorted(COLOR_RE.findall(t2)):
                        errs.append('line %d colour codes changed: %r -> %r' % (i, t1, t2)); break
        ctx = find_contexts(new_lines)
        left = [c for c in ctx if needs_translation(c['text'])]
        status = 'OK ' if not errs else 'BAD'
        print('%s %-55s literals=%d  leftover-english=%d  %s' % (status, p, len(ctx), len(left), '; '.join(errs[:4])))
        bad += bool(errs)
    sys.exit(1 if bad else 0)


def read_lines_from_bytes(raw):
    from lib import decode_bytes
    text, enc = decode_bytes(raw)
    lines = text.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    return lines, enc, 'crlf'


main()
