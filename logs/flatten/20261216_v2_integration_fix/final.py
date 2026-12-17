import sys
from multiprocessing import Pool
S=sys.argv[1]
exec(open(S+'/layer.py').read().split("CF=[")[0])
def mod2(ens,lay,w):
    if ens!='cal': return mod(ens,lay,w)
    global src
    k=src; src=rp(src,'for d in (-0.5, 0.0, 0.5, 1.0) for e in (1.0, 0.5, 0.2)','for d in (0.5, 1.0, 1.5) for e in (1.0, 0.7, 0.5)')
    try: return mod('new',lay,w)
    finally: src=k
L=(0.,1.,2.,3.,4.5)
CF=[('옛 ENS (12-14)','old',None,.005,31.2,3.,.7,10,1500),('수정본','new',None,.005,31.2,3.,.7,10,1500),
 ('실측맞춤, 벽15','cal',None,.005,21.2,0.,.2,10,1500),('실측맞춤, 벽15, 층층이 n14','cal',L,.02,21.2,0.,.2,14,2500),
 ('실측맞춤, 벽15 여유1, 층층이 n20','cal',L,.02,21.2,1.,.2,20,3000),('벽15 엄격(35도), 층층이 n30','cal',L,.02,21.2,0.,.7,30,4000)]
def job(a):
    cf,d=a; name,ens,lay,w,wt,mg,tan,n,it=cf
    r=analyze(S+'/'+d); xs=[q['x'] for q in r['rows']]; zs=[q['z'] for q in r['rows']]
    q=dict(PARAMS,flat_wall_top_z=wt,flat_wall_margin=mg,flat_repose_tan=tan,flat_robust_max=n,flat_robust_iters=it)
    sw,i=mod2(ens,lay,w).build_sweeps(xs,zs,r['T'],q); T=i['T_plan']; g=grid(xs,zs); pk=[]; end=0
    for s in sw:
        pk.append(peak(g,s,T,1.,1.)); end+=simulate(g,[dict(s,cut=s['z']-1.,cap=None)],T,fill_eff=1.)
    v=g[10:296]; m=sum(v)/len(v)
    return name,(sum((b-m)**2 for b in v)/len(v))**.5,max(pk)*.075,sum(b>99 for b in pk),end*.075,len(sw),sum(abs(s['x1']-s['x0'])/10+12 for s in sw)/60
if __name__=='__main__':
    print('맞춘 값(1 mm 더 파고듦, 메움 1.0)으로 평가. 측정 3개')
    with Pool() as P: R=P.map(job,[(c,d) for c in CF for d in D],chunksize=1)
    for k in range(0,len(R),3):
        q=R[k:k+3]; print(f'{q[0][0]} | sd',[round(a[1],2) for a in q],'| 최대 실은 양 cm3',[round(a[2],1) for a in q],'| 99mm2(7.4cm3) 초과 쓸기',[a[3] for a in q],'| 끝벽 넘침 cm3',[round(a[4],1) for a in q],'| 쓸기',[a[5] for a in q],'분',[round(a[6],1) for a in q])
