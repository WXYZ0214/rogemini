import sys,zlib,hashlib
sys.path.insert(0,r'C:\Users\adi\Desktop\Pandas-1.2.4\tools'); sys.stdout.reconfigure(encoding='utf-8')
from grf_reader import read_index
p=sys.argv[1]; v,n,ents=read_index(p); md5={bytes.fromhex(a):b for a,b in (l.split() for l in open(sys.argv[2] if len(sys.argv)>2 else p+'.md5list',encoding='utf-8'))}
f=open(p,'rb'); bad=0
for name,c,a,r,fl,pos in ents:
    f.seek(46+pos); d=zlib.decompress(f.read(c))
    if len(d)!=r or hashlib.md5(d).hexdigest()!=md5[name]: bad+=1
names={e[0].lower() for e in ents}
for t in ['data\\texture\\유저인터페이스\\item\\fr_wave_of_light_book.bmp','data\\texture\\유저인터페이스\\collection\\fr_wave_of_light_book.bmp','data\\sprite\\아이템\\fr_wave_of_light_book.spr']:
    print(t, t.encode('cp949').lower() in names)
print('ver',v,'count_field',n,'entries',len(ents),'bad',bad)
robes=[e[0] for e in ents if e[0].startswith('data\\sprite\\'.encode()+'로브'.encode('cp949'))]
print('robe entries',len(robes),robes[0].decode('cp949'))

