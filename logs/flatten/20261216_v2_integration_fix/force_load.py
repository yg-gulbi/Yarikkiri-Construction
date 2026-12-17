"""쓸기별 저항력 R(쓰는 반대 방향 힘, summary.json)과 모래 모델이 예측한 실은 양 비교. 12-14 V5 쓸기, 30점 지도. 로그만 읽음"""
import sys,json,datetime
import numpy as np
S='/tmp/claude-1000/s/501610592605/scratchpad/';sys.path.insert(0,'ws_cobot1/src/paving_flatten')
from paving_flatten.surface_report import analyze
from paving_flatten.sweep_model import grid,simulate
print('start',datetime.datetime.now())
P=[('194440','20261214_194937',S+'scr_194401.json'),('200037','20261214_200845',S+'scr_195959.json'),('201949','20261214_202834',S+'fs/20261214_201836_scr_flatten.json'),('203425','20261214_204238',S+'scr_203326.json'),('205011','20261214_205925',S+'scr_204853.json')]
def rows(dl,eta):
    out=[]
    for m,d,r in P:
        a=analyze(S+f'20261214_{m}_s04_surf')['rows'];g=grid([q['x'] for q in a],[q['z'] for q in a])
        pl=json.load(open(r))['flatten']['plan'];T=pl['T'];st={q['stroke']:q for q in json.load(open(S+f'fs/su_{d}.json'))['strokes']}
        for k,s in enumerate(pl['sweeps'],1):
            cz=s['z']-dl;sg=1 if s['x1']>s['x0'] else -1;h=list(g);c=0;ld=[];dg=[]
            for X in range(int(round(s['x0'])),int(round(s['x1']))+sg,sg):
                i=X-355
                if not 0<=i<305:continue
                e=max(0,h[i]-cz);c+=e;h[i]=min(h[i],cz);lo=min(T,cz)
                if h[i]<lo and c>0: v=min(lo-h[i],c)*eta;h[i]+=v;c-=v
                ld.append(c);dg.append(e)
            q=st.get(k,{}).get('stats') or {}
            if q.get('R_mean') is not None: out.append((m,k,q['R_mean'],q['R_p95'],np.mean(ld),max(ld),np.mean(dg),max(dg),abs(s['x1']-s['x0']),sg))
            simulate(g,[dict(x0=s['x0'],x1=s['x1'],cut=cz,cap=None)],T,fill_eff=eta)
    return out
c=lambda a,b:np.corrcoef(a,b)[0,1];rk=lambda v:np.argsort(np.argsort(v)).astype(float)
def cv(run,V,y):
    e=np.empty(len(y))
    for m in set(run):
        w=run==m;D=lambda q:np.column_stack([np.ones(q.sum())]+[v[q] for v in V]);k=np.linalg.lstsq(D(~w),y[~w],rcond=None)[0];e[w]=y[w]-D(w)@k
    return (e**2).mean()**.5
rs=np.random.default_rng(0)
for dl,eta in ((1,1),(1,.5),(.5,1),(1.5,1)):
    o=rows(dl,eta);run=np.array([q[0] for q in o]);k=np.array([q[1] for q in o]);Rm,Rp,lm,lx,dm,dx,ln,sg=np.array([q[2:] for q in o],float).T
    bs=[]
    for _ in range(3000):
        i=rs.integers(0,len(o),len(o));bs.append(c(Rm[i],lm[i]))
    print(f'## δ{dl} η{eta} 쓸기 {len(o)}: 평균R-평균적재 r {c(Rm,lm):.2f} (95% {np.percentile(bs,2.5):.2f}~{np.percentile(bs,97.5):.2f}, 순위 {c(rk(Rm),rk(lm)):.2f}), p95R-최대적재 {c(Rp,lx):.2f}, 평균R-평균깎기 {c(Rm,dm):.2f}, 평균R-길이 {c(Rm,ln):.2f}')
    print('   실행별',{m:(int((run==m).sum()),round(c(Rm[run==m],lm[run==m]),2)) for m in sorted(set(run))},'앞 1~4 %.2f, 뒤 %.2f'%(c(Rm[k<=4],lm[k<=4]),c(Rm[k>4],lm[k>4])))
    print('   적재 예측 오차 rms mm²(다른 실행으로 맞춤): 평균만 %.1f, R %.1f, 길이 %.1f, R+길이 %.1f'%(cv(run,[],lm),cv(run,[Rm],lm),cv(run,[ln],lm),cv(run,[Rm,ln],lm)))
    if (dl,eta)==(1,1):
        for q in o: print('   ',q[0],q[1],'R %.2f p95 %.2f | 적재 평균 %.0f 최대 %.0f | 깎기 평균 %.2f 최대 %.1f | 길이 %.0f %+d'%q[2:])
        z=lx<3;print('    적재 거의 0(<3) 쓸기',z.sum(),'평균R',np.round(Rm[z],2),'/ 나머지 평균R %.2f sd %.2f'%(Rm[~z].mean(),Rm[~z].std()))
        print('    적재 있는 쓸기만: r %.2f'%c(Rm[~z],lm[~z]))
print('end',datetime.datetime.now())
