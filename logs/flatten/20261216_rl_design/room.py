"""확인: 탐색 시간·담금질·격자·최대 횟수를 바꾸면 J 가 얼마나 내려가나"""
import sys,time,datetime,json; from multiprocessing import Pool
from common import *
def job(a):
    m,fl,(name,gs,mx,t,T0),sd=a; g,top,T=real(m,fl); j,sw,e=lsearch(g,top,gs,mx,t,T0,.002,sd); return a,j,pyJ(m,fl,sw),len(sw),e
if __name__=='__main__':
    print('start',datetime.datetime.now().isoformat(),sys.argv[1:],flush=True); cfg=json.loads(sys.argv[1]); res={}
    with Pool(int(sys.argv[3])) as p:
        for a,j,pj,n,e in p.imap_unordered(job,[(m,f,tuple(c),s) for c in cfg for m in REAL for f in(0,1) for s in range(int(sys.argv[2]))],chunksize=1):
            res.setdefault(a[2],[]).append((a[0],a[1],j,pj,n,e))
    for c in map(tuple,cfg):
        r=res[c]; k=sorted({(x[0],x[1]) for x in r}); mn=lambda f:sum(f)/len(f)
        print('%-22s'%c[0],'J 평균 %.3f 최악 %.3f | 쓸기 %.1f (최대 %d) | 평가 %d | C-Python 차 %.4f |'%(mn([x[3] for x in r]),max(x[3] for x in r),mn([x[4] for x in r]),max(x[4] for x in r),mn([x[5] for x in r]),max(abs(x[2]-x[3]) for x in r)),' '.join('%.2f'%mn([x[3] for x in r if (x[0],x[1])==q]) for q in k),flush=True)
    print('end',datetime.datetime.now().isoformat())
