# -*- coding: utf-8 -*-
"""掃描「以變數／callsub／callfunc 參數傳遞、實際會顯示給玩家」的英文殘留字串。

用法（在 repo 根目錄）：
    python3 tools/繁中化_re/dispscan.py [base commit]      # 預設 596893aa005978ace5866d6e632ff145b479011f
輸出：檔案:行號<TAB>來源（var 變數名／call 函式名 arg#N）<TAB>字串

判斷方式（保守、需人工複核）：
  1. 找出在 mes/select/menu/dispbottom/npctalk/unittalk/prompt 行出現的變數（displayed vars），
     並沿著「指派行引用了 displayed var」往回追（fixpoint）。
  2. displayed var 的指派行（set/setarray/=/+=）內的英文字串 → 報告。
  3. 函式／標籤內若 getarg(...) 出現在顯示行（或指派給 displayed var），
     則報告所有 callsub/callfunc 該函式的呼叫端字串參數。

以下幾類「看起來像顯示殘留」但不可翻：
    npctalk／unittalk 的目標 NPC 名（nightmare_biolab 的 .@talker_name$）、地圖代號（同時是 warp 目標）、
    replacestr／compare 的比對字串、refine UI 的 NPC 名（refine.txt 的 "Vestri"）。
"""
import os, re, sys, subprocess, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib

DISP = re.compile(r'(?<![A-Za-z0-9_.$#@])(mes|select|menu|dispbottom|npctalk|unittalk|prompt)\b')
VAR = re.compile(r'(\.?@?\$?[A-Za-z_][A-Za-z0-9_]*\$)(\[[^\]]*\])?')
ASSIGN = re.compile(r'(?:^|[;{]|\bset(?:array)?\b)\s*(\.?@?\$?[A-Za-z_][A-Za-z0-9_]*\$)(?:\[[^\]]*\])?\s*(\+?=)')
GETARG = re.compile(r'\bgetarg\s*\(\s*([^)]*)\)')
LIT = re.compile(r'"((?:[^"\\]|\\.)*)"')
CALLSUB = re.compile(r'(?<![A-Za-z0-9_])(callsub|callfunc)\s*\(?\s*([A-Za-z_][A-Za-z0-9_]*|"(?:[^"\\]|\\.)*")\s*,?')
LABEL = re.compile(r'^\s*([A-Za-z_][A-Za-z0-9_]*)\s*:\s*$')
FUNCDEF = re.compile(r'^function\s+script\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{')


def code(line):
    return line[:lib.comment_start(line)]


def split_args(s):
    out, depth, i, n, start, instr = [], 0, 0, len(s), 0, False
    while i < n:
        c = s[i]
        if instr:
            if c == '\\':
                i += 2
                continue
            if c == '"':
                instr = False
        else:
            if c == '"':
                instr = True
            elif c in '([{':
                depth += 1
            elif c in ')]}':
                depth -= 1
            elif c == ',' and depth == 0:
                out.append(s[start:i]); start = i + 1
        i += 1
    out.append(s[start:n])
    return out


def scan(path, func_display, out, collect_funcs=False):
    try:
        raw = open(path, 'rb').read()
        text = raw.decode('utf-8')
    except Exception:
        return
    lines = text.split('\n')
    codes = [code(l) for l in lines]
    displayed = set()
    disp_lines = [i for i, c in enumerate(codes) if DISP.search(c)]
    for i in disp_lines:
        displayed.update(m.group(1) for m in VAR.finditer(codes[i]))
    changed = True
    while changed:
        changed = False
        for i, c in enumerate(codes):
            m = ASSIGN.search(c)
            if not m:
                continue
            v = m.group(1)
            if v in displayed:
                continue
            rhs = c[m.end():]
            if any(m2.group(1) in displayed for m2 in VAR.finditer(rhs)):
                displayed.add(v); changed = True
    # 1+2: displayed var 的指派行
    for i, c in enumerate(codes):
        m = ASSIGN.search(c)
        if not m or m.group(1) not in displayed:
            continue
        for lm in LIT.finditer(c[m.end():]):
            t = lm.group(1)
            if lib.needs_translation(t):
                out.append((path, i + 1, 'var ' + m.group(1), t))
    # 3: getarg
    # 切出 script 區塊：function script X { ... } 或 NPC 本體 { ... }，並記錄標籤
    blocks = []   # (name, start, end)
    cur = None
    for i, l in enumerate(lines):
        fm = FUNCDEF.match(l)
        if fm:
            cur = [fm.group(1), i, len(lines) - 1]
            blocks.append(cur)
            continue
        lm = LABEL.match(l)
        if lm and cur and cur[0] != lm.group(1):
            cur[2] = i - 1
            cur = [lm.group(1), i, len(lines) - 1]
            blocks.append(cur)
    if collect_funcs:
        for name, a, b in blocks:
            hit = False
            for i in range(a, b + 1):
                c = codes[i]
                if GETARG.search(c) and (DISP.search(c) or any(m2.group(1) in displayed for m2 in VAR.finditer(c))):
                    hit = True
            if hit:
                func_display[name] = path
    return blocks, codes


def scan_calls(path, func_display, out):
    try:
        lines = open(path, 'rb').read().decode('utf-8').split('\n')
    except Exception:
        return
    codes = [code(l) for l in lines]
    i = 0
    while i < len(lines):
        c = codes[i]
        m = CALLSUB.search(c)
        if not m:
            i += 1
            continue
        name = m.group(2).strip('"')
        if name not in func_display:
            i += 1
            continue
        # 收集呼叫參數（可能跨行）
        seg = c[m.end():]
        j = i
        if '(' in c[m.start():m.end() + 1] or c[m.end() - 1:m.end() + 1] == '(':
            depth = 1
            while depth > 0 and j < len(codes) - 1:
                for ch in codes[j][m.end() if j == i else 0:]:
                    if ch == '(':
                        depth += 1
                    elif ch == ')':
                        depth -= 1
                        if depth == 0:
                            break
                if depth > 0:
                    j += 1
                    seg += ' ' + codes[j]
        for k, a in enumerate(split_args(seg)):
            for lm in LIT.finditer(a):
                t = lm.group(1)
                if lib.needs_translation(t):
                    out.append((path, i + 1 if j == i else i + 1, 'call %s arg#%d' % (name, k), t))
        i = j + 1


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else '596893aa005978ace5866d6e632ff145b479011f'
    files = subprocess.check_output(['git', 'diff', '--name-only', base, 'HEAD', '--', 'npc/'], text=True).split()
    files += subprocess.check_output(['git', 'diff', '--name-only', 'HEAD', '--', 'npc/'], text=True).split()
    files = sorted(set(f for f in files if f.endswith('.txt') and os.path.exists(f)))
    func_display = {}
    for root, _, fs in os.walk('npc'):
        for f in fs:
            if f.endswith('.txt'):
                p = os.path.join(root, f)
                try:
                    scan(p, func_display, [], collect_funcs=True)
                except Exception:
                    pass
    out = []
    for f in files:
        try:
            scan(f, func_display, out)
        except Exception as e:
            print('ERR', f, e)
        scan_calls(f, func_display, out)
    seen = set()
    for p, l, why, t in out:
        k = (p, why, t)
        if k in seen:
            continue
        seen.add(k)
        print('%s:%d\t%s\t%r' % (p, l, why, t))
    print('total', len(seen))


main()
