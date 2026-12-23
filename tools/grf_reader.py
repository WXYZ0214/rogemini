import struct,zlib,sys
sys.stdout.reconfigure(encoding='utf-8')
def read_index(p):
    f=open(p,'rb');h=f.read(46);assert h[:15]==b'Master of Magic',h[:16]
    off,a,b,ver=struct.unpack('<IIII',h[30:46]);f.seek(46+off);cs,rs=struct.unpack('<II',f.read(8));idx=zlib.decompress(f.read(cs))
    ents=[];i=0
    while i<len(idx):
        j=idx.index(b'\0',i);name=idx[i:j];c,ar,r,fl,pos=struct.unpack('<IIIBI',idx[j+1:j+18]);ents.append((name,c,ar,r,fl,pos));i=j+18
    return hex(ver),a-b-7,ents
if __name__=='__main__':
    for p in sys.argv[1:]:
        v,n,e=read_index(p);print(p,v,n,len(e))
        for x in e[:6]: print('  ',x[0],x[0].decode('cp949','replace'),x[3],x[4])
