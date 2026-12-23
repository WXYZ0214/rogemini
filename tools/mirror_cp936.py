import ctypes,os,sys,shutil
sys.stdout.reconfigure(encoding='utf-8')
k=ctypes.windll.kernel32
def m2w(cp,raw):
    n=k.MultiByteToWideChar(cp,0,raw,len(raw),None,0);b=ctypes.create_unicode_buffer(n);k.MultiByteToWideChar(cp,0,raw,len(raw),b,n);return b.value
def w2m(cp,s):
    n=k.WideCharToMultiByte(cp,0,s,len(s),None,0,None,None);b=ctypes.create_string_buffer(n);k.WideCharToMultiByte(cp,0,s,len(s),b,n,None,None);return b.raw[:n]
# 簡中 Windows（ACP 936）玩家：freero 用 CreateFileA 把 EUC-KR 路徑當 GBK 解，需要第四套資料夾名
DO=len(sys.argv)>1 and sys.argv[1]=='do'
SRC=r'C:\xampp\htdocs\patch\data'
DSTS=[r'C:\xampp\htdocs\patch\data',r'C:\Users\adi\Desktop\自由仙境\data']
tops=[('texture','유저인터페이스'),('sprite','아이템'),('sprite','악세사리')]
plan=[];skip=0
for sub,kr in tops:
    src=os.path.join(SRC,sub,m2w(950,kr.encode('cp949')))
    for r,ds,fs in os.walk(src):
      for f in fs:
        sp=os.path.join(r,f); parts=os.path.relpath(sp,os.path.join(SRC,sub)).split(os.sep); out=[];ok=True
        for p in parts:
          b=w2m(950,p); q=m2w(936,b)
          if m2w(950,b)!=p or w2m(936,q)!=b: ok=False;break
          out.append(q)
        if not ok: skip+=1;continue
        plan.append((sp,sub,out))
print('files',len(plan),'skipped',skip)
if DO:
  c=0
  for sp,sub,out in plan:
    data=open(sp,'rb').read()
    for d in DSTS:
      dp=os.path.join(d,sub,*out)
      if os.path.exists(dp) and open(dp,'rb').read()==data: continue
      os.makedirs(os.path.dirname(dp),exist_ok=True); shutil.copy2(sp,dp); c+=1
  print('copied',c)
