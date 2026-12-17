"""강화학습+센서로 얻을 수 있는 이득의 상한: 모래 성질(12가지 중 하나)을 미리 정확히 알고 계획했을 때의 J 평균 vs 모르고 한 번에 계획한 J"""
import sys,datetime; from multiprocessing import Pool
import common as c, ctypes as ct
c.L=ct.CDLL(c.HERE+'/ls2.so'); c.L.lsearch.restype=c.L.plan_J.restype=ct.c_float
def job(a):
    m,fl,k,t=a; g,top,T=c.real(m,fl); c.L.set_only(k); best=min((c.lsearch(g,top,5,20,t,.1,.002,s)[:2] for s in range(2)),key=lambda x:x[0]); return a,best
if __name__=='__main__':
    t=float(sys.argv[1]); print('start',datetime.datetime.now().isoformat(),sys.argv[1:],flush=True); R={}
    with Pool(int(sys.argv[2])) as p:
        for a,b in p.imap_unordered(job,[(m,f,k,t) for m in c.REAL for f in(0,1) for k in range(-1,12)],chunksize=1): R[a[:3]]=b
    tot=[0,0]
    for m in c.REAL:
        for f in(0,1):
            o=R[m,f,-1][0]; q=[R[m,f,k][0] for k in range(12)]; tot[0]+=o/8; tot[1]+=sum(q)/96
            print(m,f,'모르고 %.3f | 알고 %.3f |'%(o,sum(q)/12),' '.join('%.2f'%x for x in q))
    print('평균: 모르고 %.3f, 알고 %.3f, 차이(센서로 얻을 수 있는 상한) %.3f'%(*tot,tot[0]-tot[1])); print('end',datetime.datetime.now().isoformat())
