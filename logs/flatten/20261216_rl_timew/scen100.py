"""시나리오 100개(새 지도 + 계획이 모르는 실제 모래 성질)로 세 방법 비교. 로봇 없음"""
import os; os.environ['OMP_NUM_THREADS']='1'
from rl import *
from multiprocessing import get_context
from paving_flatten.sweep_model import simulate,load_cap
torch.set_num_threads(1); net=Net(d=64,nb=3); net.load_state_dict(torch.load('ppo.pt'))
K=100; G_,T_=maps.make(np.random.default_rng(20261217),K); r=np.random.default_rng(31); SAND=r.uniform((0,.3,.15),(2,1,.5),(K,3))
def real_run(g0,sw,T,s):
    d,e,tan=map(float,s); g=list(g0); q=dict(P,flat_repose_tan=tan); l=simulate(g,[dict(x0=s_['x0'],x1=s_['x1'],cut=s_['z']-d,cap=load_cap(s_['z']-d,q)) for s_ in sw],T,fill_eff=e,wall_top=P['flat_wall_top_z'])
    v=np.array(g[10:296]); t=sum(abs(s_['x1']-s_['x0']) for s_ in sw)/10+20*len(sw); return float(v.std()),l,float(v.std()+.02*l+0.002*t),t
def job(a):
    i,m=a; ab=G_[i].astype(float)+21.2-float(T_[i]); xs=[float(x) for x in maps.KX]; zs=[float(ab[x-355]) for x in maps.KX]; g0=grid(xs,zs); T=sum(g0)/305; t=time.process_time()
    if m=='강화학습':
        torch.manual_seed(i); best=9e9
        while time.process_time()-t<30:
            _,b,p=decode(net,G_[i:i+1],T_[i:i+1],256)
            if b[0]<best: best=b[0]; pl=p[0]
        sw=[dict(x0=a_,x1=b_,z=T+c_) for a_,b_,c_ in pl]; how='rl'
    else: sw,inf=ps.plan_robust(xs,zs,dict(P,flat_robust_search='local' if m=='지금 v2' else 'anneal',flat_anneal_max_s=900.)); how=inf['robust']['search']
    t=time.process_time()-t; s0=float(np.std(g0[10:296])); return i,m,how,s0,ps.robust_score(g0,sw,T,P),len(sw),t,*real_run(g0,sw,T,SAND[i])
if __name__=='__main__':
    print('start',datetime.datetime.now().isoformat(),flush=True); M=('지금 v2','담금질','강화학습'); D={}
    with get_context('fork').Pool(12) as p:
        for r_ in p.imap_unordered(job,[(i,m) for i in range(K) for m in M],chunksize=1): D[r_[0],r_[1]]=r_; print(json.dumps(r_,ensure_ascii=False),flush=True)
    print('처음 σ 평균 %.2f, 사용된 방식 %s'%(np.mean([D[i,M[0]][3] for i in range(K)]),{m:{D[i,m][2] for i in range(K)} for m in M}))
    A_={m:np.array([D[i,m][4:] for i in range(K)],float) for m in M}   # J 쓸기 CPU 실제σ 실제잃음 실제J 시간
    for m in M: a=A_[m]; print('##',m,'계획 J %.3f | 실제 모래 J %.3f (90%% %.2f, 최악 %.2f) σ %.2f 잃음 %.1f (90%% %.0f) | 쓸기 %.1f 시간 %.0fs | CPU %.0fs'%(a[:,0].mean(),a[:,5].mean(),np.percentile(a[:,5],90),a[:,5].max(),a[:,3].mean(),a[:,4].mean(),np.percentile(a[:,4],90),a[:,1].mean(),a[:,6].mean(),a[:,2].mean()))
    for c,n in((0,'계획 J'),(5,'실제 모래 J'),(3,'실제 σ'),(4,'실제 잃음')):
        S=np.stack([A_[m][:,c] for m in M]); print(n,'1등 횟수',dict(zip(M,np.bincount(S.argmin(0),minlength=3))),'|',' | '.join('%s-%s %.3f ± %.3f (이김 %d)'%(M[x],M[y],(S[x]-S[y]).mean(),1.96*(S[x]-S[y]).std(ddof=1)/10,(S[x]<S[y]).sum()) for x,y in((1,0),(2,0),(1,2))))
    print('end',datetime.datetime.now().isoformat())
