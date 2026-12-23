# -*- coding: utf-8 -*-
# Attach to map-server console (PID argv[1]) via CONIN$ and type a single command (argv[2]) + Enter, then dump console tail.
#
# Usage: console_reload.py <pid> <cmd|--dump-only> <outfile> [wait_seconds]
#   cmd examples: server:shutdown | admin:@reloadnpcfile npc/custom/foo.txt | reloaditemdb | help
# NEVER put an outfile path in argv[2] — that gets typed into the live map console.
import ctypes, os, re, sys, time
from ctypes import wintypes

USAGE = 'Usage: console_reload.py <pid> <cmd|--dump-only> <outfile> [wait_seconds]'

def looks_like_bare_filesystem_path(cmd):
    """True if cmd is almost certainly a Windows path mistaken for a console command."""
    c = (cmd or '').strip().strip('"').strip("'")
    if not c or c.startswith('--'):
        return False
    # Absolute drive path: C:\... or C:/...  (NOT console type "server:shutdown")
    if len(c) >= 3 and c[1] == ':' and c[2] in '\\/':
        return True
    if c.startswith('\\\\'):  # UNC
        return True
    # Existing relative/absolute path with separators, and not an @/admin console line
    if ('\\' in c or '/' in c) and '@' not in c and os.path.exists(c):
        # Allow console forms like "reloadnpcfile npc/custom/x.txt" only if first token has no path sep
        first = c.split(None, 1)[0]
        if ('\\' in first or '/' in first) or re.match(r'^[A-Za-z]:[\\/]', first):
            return True
    return False

if len(sys.argv) < 4:
    sys.stderr.write(USAGE + '\n')
    sys.stderr.write('REFUSE: need pid, cmd, outfile (got %d args)\n' % (len(sys.argv) - 1))
    sys.exit(1)

pid = int(sys.argv[1]); cmd = sys.argv[2]; outp = sys.argv[3]; wait = float(sys.argv[4]) if len(sys.argv) > 4 else 8

if looks_like_bare_filesystem_path(cmd):
    sys.stderr.write('REFUSE: argv[2] looks like a filesystem path, not a console command:\n  %r\n' % cmd)
    sys.stderr.write('Did you swap <cmd> and <outfile>? Correct:\n  python console_reload.py <pid> "<cmd|--dump-only>" <outfile> [wait]\n')
    sys.exit(3)
if cmd != '--dump-only' and not cmd.strip():
    sys.stderr.write('REFUSE: empty command (would only send Enter)\n')
    sys.exit(3)

k32 = ctypes.WinDLL('kernel32', use_last_error=True)
u32 = ctypes.WinDLL('user32')
class KEY(ctypes.Structure):
    _fields_ = [('bKeyDown', wintypes.BOOL), ('wRepeatCount', wintypes.WORD), ('wVirtualKeyCode', wintypes.WORD),
                ('wVirtualScanCode', wintypes.WORD), ('uChar', wintypes.WCHAR), ('dwControlKeyState', wintypes.DWORD)]
class U(ctypes.Union):
    _fields_ = [('KeyEvent', KEY), ('_pad', ctypes.c_byte * 16)]
class REC(ctypes.Structure):
    _fields_ = [('EventType', wintypes.WORD), ('Event', U)]
class COORD(ctypes.Structure):
    _fields_ = [('X', ctypes.c_short), ('Y', ctypes.c_short)]
class SMALL_RECT(ctypes.Structure):
    _fields_ = [('Left', ctypes.c_short), ('Top', ctypes.c_short), ('Right', ctypes.c_short), ('Bottom', ctypes.c_short)]
class CSBI(ctypes.Structure):
    _fields_ = [('dwSize', COORD), ('dwCursorPosition', COORD), ('wAttributes', wintypes.WORD), ('srWindow', SMALL_RECT), ('dwMaximumWindowSize', COORD)]
k32.CreateFileW.restype = wintypes.HANDLE
log = open(outp, 'w', encoding='utf-8')
def dump(hout, label, nlines=60):
    info = CSBI(); k32.GetConsoleScreenBufferInfo(hout, ctypes.byref(info))
    w = info.dwSize.X; cy = info.dwCursorPosition.Y
    start = max(0, cy - nlines + 1)
    log.write('=== %s (cursor row %d, width %d) ===\n' % (label, cy, w))
    for y in range(start, cy + 1):
        buf = ctypes.create_unicode_buffer(w + 1); n = wintypes.DWORD()
        k32.ReadConsoleOutputCharacterW(hout, buf, w, COORD(0, y), ctypes.byref(n))
        log.write('%5d| %s\n' % (y, buf.value[:n.value].rstrip()))
    log.flush(); return cy
k32.FreeConsole()
if not k32.AttachConsole(pid):
    log.write('AttachConsole failed %d\n' % ctypes.get_last_error()); sys.exit(2)
hin = k32.CreateFileW('CONIN$', 0xC0000000, 3, None, 3, 0, None)
hout = k32.CreateFileW('CONOUT$', 0xC0000000, 3, None, 3, 0, None)
pending = wintypes.DWORD(); k32.GetNumberOfConsoleInputEvents(hin, ctypes.byref(pending))
log.write('pending input events before: %d\n' % pending.value)
before = dump(hout, 'BEFORE', 15)
if pending.value:
    log.write('ABORT: console input buffer not empty\n'); log.close(); sys.exit(4)
if cmd == '--dump-only':
    dump(hout, 'DUMP', int(wait)); log.close(); sys.exit(0)
text = cmd + '\r'
recs = (REC * (len(text) * 2))()
for i, ch in enumerate(text):
    vk = 0x0D if ch == '\r' else (u32.VkKeyScanW(ch) & 0xFF)
    sc = u32.MapVirtualKeyW(vk, 0)
    for j, down in enumerate((True, False)):
        r = recs[i * 2 + j]; r.EventType = 1
        r.Event.KeyEvent.bKeyDown = down; r.Event.KeyEvent.wRepeatCount = 1
        r.Event.KeyEvent.wVirtualKeyCode = vk; r.Event.KeyEvent.wVirtualScanCode = sc
        r.Event.KeyEvent.uChar = ch; r.Event.KeyEvent.dwControlKeyState = 0
written = wintypes.DWORD()
ok = k32.WriteConsoleInputW(hin, recs, len(recs), ctypes.byref(written))
log.write('sent %r ok=%s written=%d/%d at %s\n' % (cmd, bool(ok), written.value, len(recs), time.strftime('%H:%M:%S')))
log.flush()
time.sleep(wait)
dump(hout, 'AFTER', 40)
k32.CloseHandle(hin); k32.CloseHandle(hout); k32.FreeConsole()
log.close()
