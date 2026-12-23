import ctypes,sys
from ctypes import wintypes
k=ctypes.WinDLL('kernel32',use_last_error=True)
class COORD(ctypes.Structure):_fields_=[('X',ctypes.c_short),('Y',ctypes.c_short)]
class SR(ctypes.Structure):_fields_=[('L',ctypes.c_short),('T',ctypes.c_short),('R',ctypes.c_short),('B',ctypes.c_short)]
class CSBI(ctypes.Structure):_fields_=[('dwSize',COORD),('cur',COORD),('a',wintypes.WORD),('w',SR),('m',COORD)]
k.CreateFileW.restype=wintypes.HANDLE
k.FreeConsole()
if not k.AttachConsole(int(sys.argv[1])): print('attach fail');sys.exit(2)
h=k.CreateFileW('CONOUT$',0xC0000000,3,None,3,0,None)
i=CSBI();k.GetConsoleScreenBufferInfo(h,ctypes.byref(i))
out=open(sys.argv[2],'w',encoding='utf-8')
for y in range(0,i.cur.Y+1):
    b=ctypes.create_unicode_buffer(i.dwSize.X+1);n=wintypes.DWORD()
    k.ReadConsoleOutputCharacterW(h,b,i.dwSize.X,COORD(0,y),ctypes.byref(n));out.write(b.value[:n.value].rstrip()+'\n')
