# 建 freero_locale.grf：自創散檔（UI 圖示／掉落／頭飾／披風）用 EUC-KR 原始路徑打包，任何系統語言都讀得到
# 來源＝patch filelist 內 CP950 資料夾的檔；改了這些散檔後要重跑本檔再發布（GRF 優先於散檔）
import ctypes,os,sys,struct,zlib,hashlib
sys.stdout.reconfigure(encoding='utf-8')
k=ctypes.windll.kernel32
def m2w(cp,raw):
    n=k.MultiByteToWideChar(cp,0,raw,len(raw),None,0);b=ctypes.create_unicode_buffer(n);k.MultiByteToWideChar(cp,0,raw,len(raw),b,n);return b.value
def w2m(cp,s):
    n=k.WideCharToMultiByte(cp,0,s,len(s),None,0,None,None);b=ctypes.create_string_buffer(n);k.WideCharToMultiByte(cp,0,s,len(s),b,n,None,None);return b.raw[:n]
PATCH=r'C:\xampp\htdocs\patch'
OUT=sys.argv[1] if len(sys.argv)>1 else os.path.join(os.environ['TEMP'],'freero_locale.grf')
tops={('texture',m2w(950,'유저인터페이스'.encode('cp949'))),('sprite',m2w(950,'아이템'.encode('cp949'))),('sprite',m2w(950,'악세사리'.encode('cp949'))),('sprite',m2w(950,'로브'.encode('cp949')))}
items=[];skip=0
for line in open(os.path.join(PATCH,'filelist.txt'),encoding='utf-8'):
    if line.startswith('#') or '|' not in line: continue
    rel=line.split('|')[0]; parts=rel.split('/')
    if len(parts)<4 or parts[0]!='data' or (parts[1],parts[2]) not in tops: continue
    raw=[]
    for p in parts:
        b=w2m(950,p)
        if m2w(950,b)!=p: raw=None;break
        raw.append(b)
    if raw is None: skip+=1;continue
    items.append((b'\\'.join(raw),os.path.join(PATCH,*parts)))
seen=set();ents=[];blob=bytearray();src_md5={}
for name,disk in items:
    key=name.lower()
    if key in seen: continue
    seen.add(key);d=open(disk,'rb').read();c=zlib.compress(d,9)
    ents.append((name,len(c),len(c),len(d),1,len(blob)));blob+=c;src_md5[name]=hashlib.md5(d).hexdigest()
idx=b''.join(n+b'\0'+struct.pack('<IIIBI',c,a,r,f,p) for n,c,a,r,f,p in ents)
ic=zlib.compress(idx,9)
hdr=b'Master of Magic'+bytes(15)+struct.pack('<IIII',len(blob),0,len(ents)+7,0x200)
open(OUT,'wb').write(hdr+bytes(blob)+struct.pack('<II',len(ic),len(idx))+ic)
open(os.path.join(os.environ['TEMP'],'freero_locale.grf.md5list'),'w',encoding='utf-8').write('\n'.join(n.hex()+' '+m for n,m in src_md5.items()))
print('entries',len(ents),'skipped',skip,'size_MB',round(os.path.getsize(OUT)/1048576,2),OUT)

