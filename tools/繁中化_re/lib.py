# -*- coding: utf-8 -*-
"""Shared helpers for the npc/re Traditional-Chinese translation pipeline.

Only string literals in player-visible contexts are ever touched:
  mes / dispbottom : operands of the expression (not arguments of nested calls)
  select( ... )    : every operand inside the parentheses (not args of nested calls)
  waitingroom      : first argument (room display name) only
  F_Navi( ... )    : first argument (shown by the function itself)
"""
WORK = __import__('os').environ.get('RO_TW_WORK', __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import re

CMD_RE = re.compile(r'(?<![\w.$#@])(mes|dispbottom|npctalk|unittalk|waitingroom|select|F_Navi)\b\s*')
SET_RE = re.compile(r'(?<![\w.$#@])set\s+(\.?@[\w$]+)\s*,')
SELVAR_RE = re.compile(r'(?<![\w.$#@])select\s*\(\s*(\.?@[\w$]+)')
COLOR_RE = re.compile(r'\^[0-9A-Fa-f]{6}')
WORD_RE = re.compile(r'[A-Za-z]{2,}')
CJK_RE = re.compile(r'[\u3400-\u9fff]')
KEEP_RE = re.compile(r'(?<![A-Za-z0-9])(zeny|pvp|mvp|hp|sp|exp|str|agi|vit|int|dex|luk|gm|npc|id|ro|kro|iro|te|lv|'
                     r'url|http|https|www|com|net|org|sql|php|html|lua|lub|bmp|png|gif|jpg|txt|yml|'
                     r'conf|exe|bat|ps1|md|mm|cm|km|kg|ml|sec|min|max|level|ap|atk|matk|def|mdef|'
                     r'crit|hit|flee|aspd|mhp|msp|cri|pet|homun|mercenary)(?![A-Za-z0-9])', re.IGNORECASE)


def decode_bytes(raw):
    for enc in ('utf-8', 'cp950', 'euc-kr', 'gbk'):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode('latin-1'), 'latin-1'


def read_lines(path):
    raw = open(path, 'rb').read()
    text, enc = decode_bytes(raw)
    crlf = raw.count(b'\r\n')
    lf = raw.count(b'\n')
    lines = text.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    return lines, enc, ('crlf' if lf and crlf == lf else 'lf')


def comment_start(line):
    """index of '//' outside a string literal, or len(line)."""
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        if ch == '"':
            j = line.find('"', i + 1)
            if j == -1:
                return n
            i = j + 1
            continue
        if ch == '/' and i + 1 < n and line[i + 1] == '/':
            return i
        i += 1
    return n


def _semi_outside(line, pos, cs):
    """index of the first ';' after pos that is outside a string literal (and before cs), or -1.

    A ';' inside a quoted string (e.g. mes "most shops are closed; ...") does not end the statement.
    """
    i = pos
    while i < cs:
        ch = line[i]
        if ch == '"':
            j = line.find('"', i + 1)
            if j == -1 or j >= cs:
                return -1
            i = j + 1
            continue
        if ch == ';':
            return i
        i += 1
    return -1


def _is_call_paren(text, i):
    """text[i] == '(' : is it the parenthesis of a function call?"""
    j = i - 1
    while j >= 0 and text[j] in ' \t':
        j -= 1
    if j < 0:
        return False
    return text[j] in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_$@)]'


def walk_literals(text, start, end, want):
    """Collect literals in text[start:end].

    want(kind) is called with the enclosing context: 'top' (no parenthesis),
    'group' (inside grouping parentheses / the command's own parentheses) or
    'call' (inside a nested function call).  Returned entries are
    (s, e, content, kind, depth).
    """
    res = []
    stack = []
    i = start
    while i < end:
        ch = text[i]
        if ch == '"':
            j = text.find('"', i + 1)
            if j == -1 or j >= end:
                break
            kind = 'top' if not stack else stack[-1]
            res.append((i + 1, j, text[i + 1:j], kind, len(stack)))
            i = j + 1
            continue
        if ch == '(':
            stack.append('call' if _is_call_paren(text, i) else 'group')
        elif ch == ')':
            if stack:
                stack.pop()
        i += 1
    return res


def _top_arg_spans(seg):
    """spans (start, end) of the top-level comma separated arguments of a command segment."""
    spans = []
    depth = 0
    start = 0
    i = 0
    n = len(seg)
    instr = False
    while i < n:
        ch = seg[i]
        if instr:
            if ch == '\\':
                i += 2
                continue
            if ch == '"':
                instr = False
        else:
            if ch == '"':
                instr = True
            elif ch in '([{':
                depth += 1
            elif ch in ')]}':
                depth -= 1
            elif ch == ',' and depth == 0:
                spans.append((start, i))
                start = i + 1
        i += 1
    spans.append((start, n))
    return spans


# npctalk "<message>"{,"<npc name>"{,<flag>}}  /  unittalk <unit>,"<message>"{,"<npc name>"{,<flag>}}
# The target NPC name must stay identical to the script header name, otherwise the bubble
# is never shown.  It is therefore never a translatable context (and never auto-filled from the TM).
TARGET_ARG = {'npctalk': 1, 'unittalk': 2}


def find_contexts(lines):
    """Return list of dicts: {line, start, end, kind, idx, text}."""
    out = []
    for li, line in enumerate(lines):
        cs = comment_start(line)
        for cm in CMD_RE.finditer(line, 0, cs):
            cmd = cm.group(1)
            pos = cm.end()
            while pos < cs and line[pos] in ' \t':
                pos += 1
            if cmd in ('mes', 'dispbottom', 'npctalk', 'unittalk'):
                if pos < cs and line[pos] == '(':
                    close = _balance(line, pos + 1)
                    if close is None or close > cs:
                        continue
                    seg = line[pos + 1:close - 1]
                    base = pos + 1
                else:
                    semi = _semi_outside(line, pos, cs)
                    end = semi if semi != -1 else cs
                    seg = line[pos:end]
                    base = pos
                skip = None
                if cmd in TARGET_ARG:
                    args = _top_arg_spans(seg)
                    if len(args) > TARGET_ARG[cmd]:
                        skip = args[TARGET_ARG[cmd]]
                n = 0
                for s, e, t, kind, depth in walk_literals(seg, 0, len(seg), None):
                    if kind == 'call':
                        continue
                    if skip is not None and skip[0] <= s < skip[1]:
                        continue
                    out.append({'line': li, 'start': base + s, 'end': base + e, 'kind': cmd, 'idx': n, 'text': t})
                    n += 1
            elif cmd in ('select', 'F_Navi'):
                if pos >= cs or line[pos] != '(':
                    continue
                close = _balance(line, pos + 1)
                if close is not None and close <= cs:
                    seg = line[pos + 1:close - 1]
                    base = pos + 1
                    n = 0
                    for s, e, t, kind, depth in walk_literals(seg, 0, len(seg), None):
                        if kind == 'call':
                            continue
                        if cmd == 'F_Navi' and (depth != 0 or n > 0):
                            continue
                        out.append({'line': li, 'start': base + s, 'end': base + e, 'kind': cmd, 'idx': n, 'text': t})
                        n += 1
                    continue
                # multi-line call
                joined = line
                offmap = [(li, c) for c in range(len(line))]
                k = li + 1
                close = None
                while k < len(lines):
                    joined += ' ' + lines[k]
                    offmap += [(k, -1)] + [(k, c) for c in range(len(lines[k]))]
                    close = _balance(joined, pos + 1)
                    if close is not None:
                        break
                    k += 1
                if close is None:
                    continue
                seg = joined[pos + 1:close - 1]
                base = pos + 1
                n = 0
                for s, e, t, kind, depth in walk_literals(seg, 0, len(seg), None):
                    if kind == 'call':
                        continue
                    if cmd == 'F_Navi' and (depth != 0 or n > 0):
                        continue
                    l1, c1 = offmap[base + s]
                    l2, c2 = offmap[base + e - 1]
                    if l1 == l2 and c1 >= 0 and c2 >= 0:
                        out.append({'line': l1, 'start': c1, 'end': c2 + 1, 'kind': cmd, 'idx': n, 'text': t})
                    n += 1
            elif cmd == 'waitingroom':
                semi = line.find(';', pos)
                end = semi if semi != -1 and semi < cs else cs
                seg = line[pos:end]
                for s, e, t, kind, depth in walk_literals(seg, 0, len(seg), None):
                    if kind != 'top':
                        continue
                    out.append({'line': li, 'start': pos + s, 'end': pos + e, 'kind': cmd, 'idx': 0, 'text': t})
                    break
    # menu strings built with `set .@menu$, "A:B"` and shown by `select(.@menu$)`
    svars = set()
    for line in lines:
        cs = comment_start(line)
        for m in SELVAR_RE.finditer(line, 0, cs):
            svars.add(m.group(1))
    if svars:
        for li, line in enumerate(lines):
            cs = comment_start(line)
            for m in SET_RE.finditer(line, 0, cs):
                if m.group(1) not in svars:
                    continue
                text = line
                offmap = [(li, c) for c in range(len(line))]
                k = li + 1
                while ';' not in text[m.end():] and k < len(lines):
                    text += ' ' + lines[k]
                    offmap += [(k, -1)] + [(k, c) for c in range(len(lines[k]))]
                    k += 1
                stop = min(comment_start(text), text.find(';', m.end()) if ';' in text[m.end():] else len(text))
                n = 0
                for s, e, t, kind, depth in walk_literals(text, m.end(), stop, None):
                    if kind == 'call':
                        continue
                    l1, c1 = offmap[s]
                    l2, c2 = offmap[e - 1]
                    if l1 == l2 and c1 >= 0 and c2 >= 0:
                        out.append({'line': l1, 'start': c1, 'end': c2 + 1, 'kind': 'select', 'idx': n, 'text': t})
                    n += 1
    return out


def _balance(text, start):
    """index just past the ')' closing a '(' assumed opened before `start`; None if unbalanced."""
    depth = 1
    i = start
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == '"':
            j = text.find('"', i + 1)
            if j == -1:
                return None
            i = j + 1
            continue
        if ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return None


SHORT_UPPER_RE = re.compile(r'(?<![A-Za-z0-9])[A-Z]{1,2}(?![A-Za-z0-9])')


def needs_translation(s):
    t = COLOR_RE.sub('', s)
    t = KEEP_RE.sub(' ', t)
    t = SHORT_UPPER_RE.sub(' ', t)
    return bool(WORD_RE.search(t))


def has_cjk(s):
    return bool(CJK_RE.search(s))
