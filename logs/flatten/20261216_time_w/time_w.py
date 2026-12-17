"""시간 계수 4가지 × 세 방식 비교. 로봇 없음, 저장소 코드는 안 고침(메모리에서 plan_sweep 의 0.0005 만 바꿈). 강화학습 정책은 0.0005 로 배운 것 그대로."""
import os,sys,glob,json,datetime
for k in('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS'): os.environ[k]='1'
H=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[H+'/../20261216_rl_design',H+'/../../../ws_cobot1/src/paving_flatten']
import numpy as np,re
from multiprocessing import get_context
from common import *; import maps
from paving_flatten.sweep_model import simulate,load_cap
SRC=open(ps.__file__).read(); NEW=DATA+'new3/logs/flatten/20261216_'
WS=(.0005,.001,.002,.004); MS=('local','anneal','rl'); r=np.random.default_rng(31)
SC=[]
for t in('190333','192553','194637'):
    p=re.findall(r'\[surf\] \d+/30 x (\d+): 닿은 z ([\d.]+)',open(NEW+t+'_s04_surf/events.log').read()); SC.append((t,[float(a) for a,_ in p],[float(b) for _,b in p]))
G_,T_=maps.make(np.random.default_rng(20261217),9)
for i in range(9): ab=G_[i].astype(float)+21.2-float(T_[i]); SC.append(('만든%d'%i,[float(x) for x in maps.KX],[float(ab[x-355]) for x in maps.KX]))
SAND=r.uniform((0,.3,.15),(2,1,.5),(12,3))
def job(a):
    i,m,w=a; n,xs,zs=SC[i]; ns={'__name__':'ps_w','__file__':ps.__file__}; exec(compile(SRC.replace('0.0005',repr(w)),ps.__file__,'exec'),ns)
    sw,inf=ns['plan_robust'](xs,zs,dict(P,flat_robust_search=m,flat_anneal_max_s=900.)); g0=grid(xs,zs); T=sum(g0)/len(g0); S=[];Ls=[]
    for d,e,tan in [*ps.ROBUST_ENS,SAND[i]]:
        q=dict(P,flat_repose_tan=float(tan)); g=list(g0); Ls.append(simulate(g,[dict(x0=s['x0'],x1=s['x1'],cut=s['z']-d,cap=load_cap(s['z']-d,q)) for s in sw],T,fill_eff=e,wall_top=P['flat_wall_top_z'])); S.append(float(np.std(g[10:296])))
    t=sum(abs(s['x1']-s['x0']) for s in sw)/10+20*len(sw); return n,m,w,inf['robust']['search'],len(sw),t,float(np.mean(S[:12])),max(S[:12]),float(np.mean(Ls[:12])),S[12],Ls[12]
if __name__=='__main__':
    print('start',datetime.datetime.now().isoformat(),'계수',WS,flush=True); D=[]
    with get_context('fork').Pool(14) as p:
        for q in p.imap_unordered(job,[(i,m,w) for m in('anneal','local','rl') for i in range(12) for w in WS],chunksize=1): D.append(q); print(json.dumps(q,ensure_ascii=False),flush=True)
    for nm,f in(('실기 지도 3개',lambda n:n[0]!='만'),('전체 12개',lambda n:True)):
        print('##',nm)
        for m in MS:
            for w in WS: a=np.array([q[4:] for q in D if q[1]==m and q[2]==w and f(q[0])]); u={q[3] for q in D if q[1]==m and q[2]==w}; b=a.mean(0); print('  %-6s %.4f %s 쓸기 %.1f 시간 %.0f | 12가정 σ %.2f 최악 %.2f 잃음 %.1f | 숨긴 모래 σ %.2f 잃음 %.1f'%(m,w,u,*b))
    print('end',datetime.datetime.now().isoformat())
