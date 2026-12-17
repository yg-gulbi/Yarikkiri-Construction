"""같은 CPU 시간(코어 1개)으로 비교: 담금질만 / 강화학습만 / 강화학습+담금질 다듬기. 실측 8개 + 학습에 안 쓴 만든 지도 60개"""
import sys,os
os.environ['OMP_NUM_THREADS']='1'
from rl import *
from multiprocessing import get_context
from room2 import hold
import common; common.L=L
torch.set_num_threads(1); net=Net(d=64,nb=3); net.load_state_dict(torch.load('ppo.pt')); Vg,Vt=maps.make(np.random.default_rng(4242),60)
def job(a):
    i,sd=a; real_=i<8; g,top=(RGg[i],RGt[i]) if real_ else (Vg[i-8],Vt[i-8]); g=np.ascontiguousarray(g); top=float(top); torch.manual_seed(sd); o={}
    t=time.process_time(); _,b,p=decode(net,g[None],np.array([top],np.float32),256); tr=time.process_time()-t; o['강화학습만']=(float(b[0]),tr,p[0])
    for T in(tr,10.,30.):
        k='같은 시간' if T==tr else '%d초'%T
        j,s,_=lsearch(g,top,5,30,T,.1,.002,sd); o['담금질 '+k]=(j,T,s)
        if T>tr:
            for T0 in(.02,.1): j,s,_=lsearch(g,top,5,30,T-tr,T0,.002,sd,p[0]); o['강화학습+담금질(온도 %g) %s'%(T0,k)]=(min(j,float(b[0])),T,s if j<b[0] else p[0])
    h={k:hold(REAL[i//2],i%2,v[2])[0] for k,v in o.items()} if real_ else {}
    return i,{k:v[:2]+(len(v[2]),) for k,v in o.items()},h
if __name__=='__main__':
    print('start',datetime.datetime.now().isoformat(),flush=True); J=[(i,s) for i in range(68) for s in range(3 if i<8 else 1)]
    with get_context('fork').Pool(12) as P_: R=P_.map(job,J,chunksize=1)
    for k in R[0][1]:
        a=np.array([r[1][k] for r in R if r[0]<8]); b=np.array([r[1][k] for r in R if r[0]>=8]); h=[r[2][k] for r in R if r[0]<8]
        print('%-28s 실측 J %.3f 최악 %.3f 안 쓴 모래 %.3f 쓸기 %.1f | 만든 지도 60 J %.3f | CPU %.1fs'%(k,a[:,0].mean(),a[:,0].max(),np.mean(h),a[:,2].mean(),b[:,0].mean(),a[:,1].mean()))
    for x,y in(('강화학습만','담금질 같은 시간'),('강화학습+담금질(온도 0.02) 10초','담금질 10초'),('강화학습+담금질(온도 0.1) 10초','담금질 10초'),('강화학습+담금질(온도 0.02) 30초','담금질 30초'),('강화학습+담금질(온도 0.1) 30초','담금질 30초')):
        d=np.array([r[1][x][0]-r[1][y][0] for r in R if r[0]>=8]); e=np.array([np.mean([r[1][x][0]-r[1][y][0] for r in R if r[0]==i]) for i in range(8)]); print('%s - %s: 만든 지도 %.3f ± %.3f (이긴 수 %d/60), 실측 %.3f (%d/8)'%(x,y,d.mean(),1.96*d.std(ddof=1)/60**.5,(d<0).sum(),e.mean(),(e<0).sum()))
    print('end',datetime.datetime.now().isoformat())
