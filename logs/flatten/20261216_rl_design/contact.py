"""쓸기 중 닿음 여부(0/1)로 모래 가정의 비중을 고치면 J 가 얼마나 내려가나. 실제 모래는 12가지에 없는 값으로 둔다.
방법: 한번에 = 처음 계획 그대로 / 다시계획 = 매 쓸기 뒤 다시 계획, 신호는 안 씀(대조) / 닿음 = 신호로 비중 고침 + 다시 계획 / 알고 = 실제 모래를 아는 경우(상한)"""
import sys,datetime,numpy as np; from multiprocessing import Pool
import common as c, ctypes as ct
from common import ptr,ps
L=ct.CDLL(c.HERE+'/cl.so'); L.replan.restype=L.lsearch.restype=ct.c_float; F=ct.c_float
E=np.array(ps.ROBUST_ENS,np.float32); D_,E_,T_=[E[:,i].copy() for i in range(3)]
def replan(G,w,d,e,t,top,sec,T0,seed,start):
    p=(c.A*64)(*[c.A(*a) for a in start]); n=ct.c_int(len(start)); G=np.ascontiguousarray(G,np.float32); w=np.asarray(w,np.float32)
    j=L.replan(ptr(G),len(G),ptr(w),ptr(d),ptr(e),ptr(t),F(top),30,ct.c_double(sec),F(T0),F(.002),ct.c_ulonglong(seed),p,ct.byref(n)); return j,[(p[i].x0,p[i].x1,p[i].c) for i in range(n.value)]
def apply(G,d,e,t,top,a):
    l=np.zeros(len(G),np.float32); k=np.zeros((len(G),305),np.uint8); L.apply_k(ptr(G),len(G),ptr(d),ptr(e),ptr(t),F(top),a[0],a[1],F(a[2]),ptr(l),k.ctypes.data_as(ct.POINTER(ct.c_uint8))); return l,k
def bins(k,a): lo,hi=sorted(a[:2]); return k[...,lo-355:hi-355+1][...,:((hi-lo+1)//10)*10].reshape(*k.shape[:-1],-1,10).mean(-1)
def job(q):
    m,fl,(d,e,t),mode,noise,sd=q; rng=np.random.default_rng(sd); g,top,_=c.real(m,fl); tr=[np.array([v],np.float32) for v in(d,e,t)]; w=np.ones(12,np.float32)/12
    _,plan,_n=None,None,None
    if mode=='알고': plan=replan(g[None],[1.],*tr,top,6,.1,sd,c.lsearch(g,top,5,30,.2,.1,.002,sd)[1])[1]
    else: plan=c.lsearch(g,top,5,30,8,.1,.002,sd)[1]
    G=np.repeat(g[None],12,0).copy(); R=g[None].copy(); loss=tm=0; n=0
    while plan and n<30:
        a=plan[0]; plan=plan[1:]; l,k=apply(R,*tr,top,a); loss+=l[0]; tm+=abs(a[1]-a[0])/10+20; n+=1
        if mode in('알고','한번에'): continue
        _,km=apply(G,D_,E_,T_,top,a)
        if mode=='닿음':
            s=int(rng.integers(-noise,noise+1)) if noise else 0; o=np.roll(k[0],s); ob=bins(o,a)>.5; fl_=rng.random(ob.shape)<(.05 if noise else 0); ob=ob^fl_
            mis=np.abs(bins(km,a)-ob).sum(1); w=w*np.exp(-1.0*(mis-mis.min())); w/=w.sum(); w=.98*w+.02/12
        plan=replan(G,w,D_,E_,T_,top,.7,.03,sd*100+n,plan)[1]
    v=R[0,10:296]; return q,float(v.std()),float(loss),n,float(v.std()+.02*loss+.0005*tm),float(w.max())
if __name__=='__main__':
    print('start',datetime.datetime.now().isoformat(),sys.argv[1:],flush=True); r=np.random.default_rng(11); K=int(sys.argv[1])
    for nm,lo,hi in(('계획이 가정한 범위 안 (δ 0.5~1.5, η 0.5~1, tan 0.2~0.35)',(.5,.5,.2),(1.5,1,.35)),('더 넓은 범위 (δ 0~2, η 0.3~1, tan 0.15~0.5)',(0,.3,.15),(2,1,.5))):
        tr=[tuple(r.uniform(lo,hi)) for _ in range(K)]; J=[(m,f,x,md,ns,i) for md,ns in(('한번에',0),('다시계획',0),('닿음',0),('닿음',5),('알고',0)) for m in c.REAL for f in(0,1) for i,x in enumerate(tr)]; R={}
        with Pool(14) as p:
            for q,*v in p.imap_unordered(job,J,chunksize=1): R.setdefault((q[3],q[4]),[]).append(v)
        print('##',nm,K,'가지 모래 × 지도 8')
        for k,v in R.items(): a=np.array(v); print('  %-5s 잡음 %d | J %.3f (90%% %.2f) σ %.2f 잃음 %.1f 쓸기 %.1f | 가장 큰 비중 %.2f'%(k[0],k[1],a[:,3].mean(),np.percentile(a[:,3],90),a[:,0].mean(),a[:,1].mean(),a[:,2].mean(),a[:,4].mean()),flush=True)
    print('end',datetime.datetime.now().isoformat())
