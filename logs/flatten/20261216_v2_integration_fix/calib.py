import sys,itertools
S=sys.argv[1]
exec(open(S+'/load.py').read().split("p=dict(PARAMS)")[0])
from statistics import mean
def pts(d):
    r=analyze(S+'/'+d)['rows']; return [(q['x'],q['z']) for q in r]
PR=[('19:44','20261214_194440_s04_surf','194401',['20261214_195310_s04_surf']),('19:59','20261214_200037_s04_surf','195959',['20261214_201231_s04_surf']),
    ('20:33','20261214_203425_s04_surf','203326',['20261214_204613_s04_surf']),('20:48','20261214_205011_s04_surf','204853',['20261214_210255_s04_surf'])]
DA=[]
for n,b,r,a in PR:
    B=pts(b); A=pts(a[0]); pl=json.load(open(f'{S}/scr_{r}.json'))['flatten']['plan']; DA.append((n,B,A,pl['sweeps'],pl['T']))
    bx=dict(B); c=[(x,z) for x,z in A if x in bx]
    print(f'{n}: 전 {len(B)}점 후 {len(A)}점 x {min(x for x,_ in A):.0f}~{max(x for x,_ in A):.0f}, 같은 점 평균 {mean(bx[x] for x,_ in c):.2f} -> {mean(z for _,z in c):.2f}, 변화 rms {mean((z-bx[x])**2 for x,z in c)**.5:.2f}, 쓸기 {len(pl["sweeps"])}')
def err(D,d,e,tan):
    n,B,A,sw,T=D; g=grid(*zip(*B))
    l=simulate(g,[dict(s,cut=s['z']-d,cap=(max(0.,21.2-s['z']+d)**2/(2*tan) if tan else None)) for s in sw],T,fill_eff=e)
    r=[g[int(round(x))-WALL_X[0]]-z for x,z in A]; return (mean(v*v for v in r))**.5, l*.075, mean(r)
G=list(itertools.product((-1,-.5,0,.5,1,1.5,2,2.5,3),(1.,.7,.5,.35,.2,.1,.05,.02),(0,.7,.5,.35,.2,.1)))
def fit(Ds): return min(G,key=lambda q:mean(err(D,*q)[0]**2 for D in Ds))
for q,t in ((fit(DA),'전체 맞춤'),((0,.5,.7),'벽15 + 기존 가정'),((0,.5,0),'넘침 없음')):
    print(t,'(더 파고듦, 메움, 각도tan 0=넘침없음)',q,[f'{D[0]} 오차 {err(D,*q)[0]:.2f} 편향 {err(D,*q)[2]:+.2f} 넘침 {err(D,*q)[1]:.0f}cm3' for D in DA])
print('하나 빼고 맞춘 뒤 뺀 것 예측:')
for i,D in enumerate(DA):
    q=fit(DA[:i]+DA[i+1:]); print('',D[0],q,f'오차 {err(D,*q)[0]:.2f} mm')
print('넘침 각도별 최선 rms:',{t:round(min(mean(err(D,d,e,t)[0]**2 for D in DA)**.5 for d,e,tt in G if tt==t),2) for t in (0,.7,.5,.35,.2,.1)})
