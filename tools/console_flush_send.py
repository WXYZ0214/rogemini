# -*- coding: utf-8 -*-
# 2026-11-23 based on console_reload.py. Attach to map console, if the ONLY pending input is the known stale
# leftover (prefix given by --stale-prefix), FlushConsoleInputBuffer it, then type one command + Enter.
# No Ctrl events, no window close. Usage: console_flush_send.py <pid> <cmd> <out> [wait] [--stale-prefix=TEXT]
# 2026-12-03: refuse bare filesystem paths in <cmd> (same footgun as console_reload.py argv swap).
import ctypes, os, re, sys, time
from ctypes import wintypes

def looks_like_bare_filesystem_path(cmd):
    c = (cmd or '').strip().strip('"').strip("'")
    if not c or c.startswith('--'):
        return False
    if len(c) >= 3 and c[1] == ':' and c[2] in '\\/':
        return True
    if c.startswith('\\\\'):
        return True
    if ('\\' in c or '/' in c) and '@' not in c and os.path.exists(c):
        first = c.split(None, 1)[0]
        if ('\\' in first or '/' in first) or re.match(r'^[A-Za-z]:[\\/]', first):
            return True
    return False

args=[a for a in sys.argv[1:] if not a.startswith('--stale-prefix=')]
stale=[a.split('=',1)[1] for a in sys.argv[1:] if a.startswith('--stale-prefix=')]
if len(args) < 3:
    sys.stderr.write('Usage: console_flush_send.py <pid> <cmd|--flush-only|--enter> <out> [wait] [--stale-prefix=TEXT]\n')
    sys.exit(1)
pid=int(args[0]); cmd=args[1]; outp=args[2]; wait=float(args[3]) if len(args)>3 else 4
if looks_like_bare_filesystem_path(cmd):
    sys.stderr.write('REFUSE: argv cmd looks like a filesystem path, not a console command:\n  %r\n' % cmd)
    sys.exit(3)
k32=ctypes.WinDLL('kernel32',use_last_error=True); u32=ctypes.WinDLL('user32')
class KEY(ctypes.Structure):
    _fields_=[('bKeyDown',wintypes.BOOL),('wRepeatCount',wintypes.WORD),('wVirtualKeyCode',wintypes.WORD),('wVirtualScanCode',wintypes.WORD),('uChar',wintypes.WCHAR),('dwControlKeyState',wintypes.DWORD)]
class U(ctypes.Union):
    _fields_=[('KeyEvent',KEY),('_pad',ctypes.c_byte*16)]
class REC(ctypes.Structure):
    _fields_=[('EventType',wintypes.WORD),('Event',U)]
k32.CreateFileW.restype=wintypes.HANDLE
log=open(outp,'w',encoding='utf-8')
k32.FreeConsole()
if not k32.AttachConsole(pid):
    log.write('AttachConsole failed %d\n'%ctypes.get_last_error()); sys.exit(2)
hin=k32.CreateFileW('CONIN$',0xC0000000,3,None,3,0,None)
def pending():
    p=wintypes.DWORD(); k32.GetNumberOfConsoleInputEvents(hin,ctypes.byref(p)); return p.value
def peektext(n):
    recs=(REC*n)(); r=wintypes.DWORD(); k32.PeekConsoleInputW(hin,recs,n,ctypes.byref(r))
    return ''.join(x.Event.KeyEvent.uChar for x in recs[:r.value] if x.EventType==1 and x.Event.KeyEvent.bKeyDown), [x.EventType for x in recs[:r.value]]
n=pending(); log.write('pending before: %d\n'%n)
if n:
    txt,types=peektext(n); log.write('peek: %r\n'%txt)
    if stale and all(t==1 for t in types) and txt.startswith(stale[0]):
        ok=k32.FlushConsoleInputBuffer(hin); log.write('flushed stale ok=%s pending now %d\n'%(bool(ok),pending()))
    else:
        log.write('ABORT: pending input is not the known stale leftover\n'); log.close(); sys.exit(4)
if cmd!='--flush-only':
    text=('' if cmd=='--enter' else cmd)+'\r'; recs=(REC*(len(text)*2))()
    for i,ch in enumerate(text):
        vk=0x0D if ch=='\r' else (u32.VkKeyScanW(ch)&0xFF); sc=u32.MapVirtualKeyW(vk,0)
        for j,down in enumerate((True,False)):
            r=recs[i*2+j]; r.EventType=1; k=r.Event.KeyEvent
            k.bKeyDown=down; k.wRepeatCount=1; k.wVirtualKeyCode=vk; k.wVirtualScanCode=sc; k.uChar=ch; k.dwControlKeyState=0
    w=wintypes.DWORD(); ok=k32.WriteConsoleInputW(hin,recs,len(recs),ctypes.byref(w))
    log.write('sent %r ok=%s written=%d/%d at %s\n'%(cmd,bool(ok),w.value,len(recs),time.strftime('%H:%M:%S')))
    log.flush(); time.sleep(wait)
    log.write('pending after %.1fs: %d\n'%(wait,pending()))
k32.CloseHandle(hin); k32.FreeConsole(); log.close()