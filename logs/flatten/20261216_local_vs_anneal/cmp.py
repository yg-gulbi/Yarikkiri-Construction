"""실기 6번의 전후 높이에 가장 맞는 모래 가정을 찾고, 그 모래에서 local·anneal 계획 비교. 로봇 없음"""
import os,sys,glob,json,datetime,itertools
for k in('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS'): os.environ[k]='1'
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H+'/../../../ws_cobot1/src/paving_flatten')
import numpy as np
from multiprocessing import get_context
from paving_flatten import plan_sweep as ps
from paving_flatten.params import PARAMS as P
from paving_flatten.sweep_model import simulate,load_cap,grid
D='/tmp/claude-1000/s/501610592605/scratchpad/'; R=[]
for f in sorted(glob.glob(D+'new[34]/logs/flatten/*_scr_flatten/run.json')):
    j=json.load(open(f)); q=j.get('flatten') or {}
    a=(q.get('after') or {}).get('z'); xs=j.get('config',{}).get('flat_xs')
    if not xs or not a or len(a)!=30 or None in a: continue
    R.append(dict(n=f.split('/')[-2][9:15],m=q['plan']['robust'].get('search','local_old'),xs=xs,b=q['before']['z'],a=a,sw=q['plan']['sweeps'],T=q['plan']['T_plan']))
def sim(b,xs,sw,T,s):
    d,e,t=s; c=dict(P,flat_repose_tan=t); g=list(grid(xs,b)); l=simulate(g,[dict(x0=s_['x0'],x1=s_['x1'],cut=s_['z']-d,cap=load_cap(s_['z']-d,c)) for s_ in sw],T,fill_eff=e,wall_top=P['flat_wall_top_z']); return np.array(g),l
SK={'192532':[652],'203512':[400]}   # 순간 진동으로 잘못 잰 것으로 보이는 점
def err(r,s):
    g,_=sim(r['b'],r['xs'],r['sw'],r['T'],s); k=[i for i,x in enumerate(r['xs']) if x not in SK.get(r['n'],[])]
    p=np.array([g[int(r['xs'][i])-355] for i in k]); a=np.array(r['a'])[k]; return np.sqrt(((p-a)**2).mean()),np.sqrt((((p-p.mean())-(a-a.mean()))**2).mean()),(a-p).mean(),p.std(),a.std()
GR=list(itertools.product(np.arange(-1.5,2.6,.5),(.3,.5,.7,.85,1.),(.1,.15,.2,.35,.5,.7)))
def fit(s): return s,[err(r,s)[:2] for r in R]
def plan(a):
    i,m,sd=a; r=R[i]; sw,inf=ps.plan_robust(r['xs'],r['b'],dict(P,flat_robust_search=m,flat_robust_seed=sd,flat_anneal_max_s=900.)); g=grid(r['xs'],r['b']); return i,m,sd,sw,sum(g)/len(g)
if __name__=='__main__':
    print('start',datetime.datetime.now().isoformat(),[(r['n'],r['m'],len(r['sw'])) for r in R],flush=True)
    with get_context('fork').Pool(14) as p:
        F=p.map(fit,GR); E=np.array([[e[0] for e in f[1]] for f in F]); o=E.mean(1).argsort()
        print('맞는 모래 (δ,η,tan) 순서, 실행별 차이 RMS mm'); [print('  ',tuple(round(float(v),2) for v in GR[i]),E[i].mean().round(2),E[i].round(2)) for i in o[:10]]
        for s in ps.ROBUST_ENS: i=min(range(len(GR)),key=lambda i:sum(abs(x-y) for x,y in zip(GR[i],s))); print('   12가정',s,E[i].mean().round(2))
        print('기준: 전 그대로일 때',[round(float(np.sqrt(np.mean((np.array(r['a'])-r['b'])**2))),2) for r in R],'평평하다고 할 때',[round(float(np.std(r['a'])),2) for r in R])
        best=[GR[i] for i in o[:20]]
        for r in R: e=np.array([err(r,s) for s in best]).mean(0); print('  ',r['n'],r['m'],'예상 σ %.2f 실제 %.2f, 높이 차 평균 %+.2f'%(e[3],e[4],e[2]))
        A=p.map(plan,[(i,m,s) for m in('anneal','local') for i in range(len(R)) for s in range(4)],chunksize=1)
    print('## 맞는 모래 20개에서 두 방식 (지형 %d × 무작위 4)'%len(R)); V={}
    for i,m,sd,sw,T in A:
        z=[sim(R[i]['b'],R[i]['xs'],sw,T,s) for s in best]; V[i,m,sd]=[np.mean([g[10:296].std() for g,_ in z]),np.mean([g.std() for g,_ in z]),np.mean([l for _,l in z]),len(sw),sum(abs(s['x1']-s['x0']) for s in sw)/10+20*len(sw),np.mean([g[7] for g,_ in z])-T,np.mean([g[297] for g,_ in z])-T]
    for m in('anneal','local'):
        print(m,'σ(365~650) %.2f σ전체 %.2f 잃음 %.1f 쓸기 %.1f 시간 %.0f 끝362 %+.2f 끝652 %+.2f'%tuple(np.mean([v for k,v in V.items() if k[1]==m],0)))
        for i,r in enumerate(R): a=np.array([V[i,m,s] for s in range(4)]); print('    ',r['n'],'σ %.2f (%.2f~%.2f) 쓸기 %.1f'%(a[:,0].mean(),a[:,0].min(),a[:,0].max(),a[:,3].mean()))
    print('end',datetime.datetime.now().isoformat())
