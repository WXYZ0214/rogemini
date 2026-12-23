# -*- coding: utf-8 -*-
"""Refined scan: only top-level string operands of mes/dispbottom, direct args of select(),
first arg of waitingroom.  Also records F_Navi() first args separately."""
import re, os, json, collections

ROOT = '/home/user/ro'
CONFS = ['npc/re/scripts_athena.conf','npc/re/scripts_guild.conf','npc/re/scripts_jobs.conf',
         'npc/re/scripts_mapflags.conf','npc/re/scripts_monsters.conf','npc/re/scripts_warps.conf']
CMD_RE = re.compile(r'(?<![\w.$#@])(mes|dispbottom|waitingroom|select)\s*(\()?')
LIT_RE = re.compile(r'"([^"]*)"')
COLOR_RE = re.compile(r'\^[0-9A-Fa-f]{6}')
WORD_RE = re.compile(r'[A-Za-z]{2,}')
CJK_RE = re.compile(r'[\u3400-\u9fff]')

def loaded_files():
    out = []
    for c in CONFS:
        for line in open(os.path.join(ROOT, c), encoding='utf-8', errors='replace'):
            s = line.strip()
            if s.startswith('npc:'):
                out.append(s[4:].strip().split('//')[0].strip())
    return out

def decode(path):
    b = open(path,'rb').read()
    for enc in ('utf-8','cp950','euc-kr','gbk'):
        try: return b.decode(enc), enc
        except UnicodeDecodeError: pass
    return b.decode('latin-1'), 'latin-1'

def needs(s):
    t = COLOR_RE.sub('', s)
    return bool(WORD_RE.search(t))

def expr_lits(text, start, end, base_depth):
    """literals at depth==base_depth within text[start:end]"""
    res = []
    depth = 0
    i = start
    while i < end:
        ch = text[i]
        if ch == '"':
            j = text.find('"', i+1)
            if j == -1 or j >= end: break
            if depth == base_depth:
                res.append((i+1, j, text[i+1:j]))
            i = j+1
            continue
        if ch == '(': depth += 1
        elif ch == ')': depth -= 1
        i += 1
    return res

def scan_text(text):
    lines = text.split('\n')
    hits = []
    for i, line in enumerate(lines):
        for cm in CMD_RE.finditer(line):
            cmd = cm.group(1)
            start = cm.end()
            semi = line.find(';', start)
            end = semi if semi != -1 else len(line)
            if cmd == 'select':
                if not cm.group(2):
                    continue
                depth = 1; j = start; joined = None
                while j < len(line) and depth > 0:
                    if line[j] == '(': depth += 1
                    elif line[j] == ')': depth -= 1
                    j += 1
                if depth > 0:
                    k = i+1; joined = line
                    while k < len(lines) and depth > 0:
                        joined += ' ' + lines[k]
                        for ch in lines[k]:
                            if ch == '(': depth += 1
                            elif ch == ')': depth -= 1
                        k += 1
                    depth = 1; j = start
                    while j < len(joined) and depth > 0:
                        if joined[j] == '(': depth += 1
                        elif joined[j] == ')': depth -= 1
                        j += 1
                    end = j
                    lits = expr_lits(joined, start, end, 1)
                    multi = True
                else:
                    end = j
                    lits = expr_lits(line, start, end, 1)
                    multi = False
            elif cmd == 'waitingroom':
                lits = expr_lits(line, start, end, 0)[:1]
                multi = False
            else:
                lits = expr_lits(line, start, end, 0)
                multi = False
            eng = [(n, t) for n, (_, _, t) in enumerate(lits) if needs(t)]
            if eng:
                hits.append({'line': i+1, 'cmd': cmd, 'lits': eng, 'multi': multi})
    # F_Navi first args
    fn = []
    for i, line in enumerate(lines):
        for m in re.finditer(r'F_Navi\s*\(', line):
            lits = expr_lits(line, m.end(), len(line), 0)
            if lits and needs(lits[0][2]):
                fn.append({'line': i+1, 'text': lits[0][2]})
    return hits, fn

def main():
    files = loaded_files()
    percat = collections.Counter(); perfile = {}; uniq = collections.Counter()
    tot = 0; fntot = 0
    for f in files:
        text, enc = decode(os.path.join(ROOT, f))
        hits, fn = scan_text(text)
        n = sum(len(h['lits']) for h in hits)
        perfile[f] = {'n': n, 'enc': enc, 'hits': hits, 'fn': fn, 'nl': text.count('\n')+1}
        tot += n; fntot += len(fn)
        percat[f.split('/')[2]] += n
        for h in hits:
            for _, t in h['lits']: uniq[t] += 1
    print('loaded', len(files), 'eng literals', tot, 'unique', len(uniq), 'F_Navi', fntot)
    for c, n in percat.most_common():
        print('  %-12s %6d  files=%d' % (c, n, sum(1 for f in perfile if f.split('/')[2]==c and perfile[f]['n']>0)))
    json.dump(perfile, open('/tmp/ro_work/scan2.json','w'), ensure_ascii=False)
    with open('/tmp/ro_work/perfile2.txt','w') as fh:
        for f, v in sorted(perfile.items(), key=lambda kv: -kv[1]['n']):
            fh.write('%6d %6d %-8s %s\n' % (v['n'], v['nl'], v['enc'], f))
    print('files with english:', sum(1 for v in perfile.values() if v['n']>0))

main()
