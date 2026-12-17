"""모방학습용 계획 만들기: 만든 지도마다 담금질 탐색 t 초. 사용: gen.py 출력 장수 t초 격자 최대쓸기 프로세스 seed"""
import sys,time,datetime,numpy as np; from multiprocessing import Pool
from common import *; import maps
def job(a):
    sd,t,gs,mx=a; g,top=maps.make(np.random.default_rng(sd),1); j,sw,_=lsearch(g[0],float(top[0]),gs,mx,t,.1,.002,sd); p=np.zeros((64,3),np.float32); p[:len(sw)]=sw; return g[0],top[0],p,len(sw),j
if __name__=='__main__':
    o,n,t,gs,mx,w,sd=sys.argv[1],int(sys.argv[2]),float(sys.argv[3]),*map(int,sys.argv[4:8]); print('start',datetime.datetime.now().isoformat(),sys.argv[1:],flush=True)
    with Pool(w) as p: R=p.map(job,[(sd*1000000+i,t,gs,mx) for i in range(n)],chunksize=4)
    np.savez(o,g=np.stack([r[0] for r in R]),top=np.array([r[1] for r in R]),p=np.stack([r[2] for r in R]),n=np.array([r[3] for r in R]),j=np.array([r[4] for r in R]))
    print('J 평균 %.3f, 쓸기 평균 %.1f 최대 %d'%(np.mean([r[4] for r in R]),np.mean([r[3] for r in R]),max(r[3] for r in R)),'end',datetime.datetime.now().isoformat())
