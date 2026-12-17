"""먼저 깎기 순서 비교. 실측 지도 3개 × 12가지 가정, plan_y 의 모래 모델. 사용: sim.py <로그 폴더> <패키지 폴더>"""
import sys,numpy as np
W=sys.argv[1]; sys.path.insert(0,sys.argv[2])
from paving_flatten import plan_roller as Q, plan_y as P
from paving_flatten.params import PARAMS
c=dict(PARAMS,start_y=-118.5)
M={}
for r,s in [('20261215_212649_s05_roll','20261215_213312_s04_surf'),('20261216_071657_s05_roll','20261216_072211_s04_surf'),('20261216_084836_s05_roll','20261216_085308_s04_surf')]:
    l,p=Q.load(f'{W}/{r}',f'{W}/{s}',c); M[r[:13]]=Q.make_map(l,p,1.28)[0]
b=slice(P.iy(P.band(0.)[0]),P.iy(P.band(0.)[-1])+1); R=slice(P.ix(395),P.ix(570)+1)
def slope(G):
    k=np.ones(11)/11; q=G[:,b,:]; q=np.apply_along_axis(lambda v:np.convolve(v,k,'same'),2,q[:,::8]); d=np.abs(q[:,:,10:]-q[:,:,:-10])/10
    return np.degrees(np.arctan(d[:,:,R].max((1,2))))
F,N,m=652.,361.,507.
S={'그대로':[], '먼→가까운 18,15':[(F,N,18),(F,N,15)], '먼→가 18,16.5,15':[(F,N,18),(F,N,16.5),(F,N,15)],
 '왕복 18,15':[(F,N,18),(N,F,15)], '왕복 18,16.5,15':[(F,N,18),(N,F,16.5),(F,N,15)],
 '가운데로 18,15':[(F,m,18),(N,m,18),(F,m,15),(N,m,15)], '가운데로 18,16.5,15':[(x,m,z) for z in(18,16.5,15) for x in(F,N)],
 '가운데로 15':[(F,m,15),(N,m,15)], '가운데로 18,16':[(F,m,18),(N,m,18),(F,m,16),(N,m,16)],
 '가운데 엇갈림 18,16,15':[(F,470,18),(N,545,18),(F,470,16),(N,545,16),(F,430,15),(N,585,15)],
 '가운데로 19,17.5,16,15':[(x,m,z) for z in(19,17.5,16,15) for x in(F,N)]}
for k,H in M.items(): print(k,'평균 %.1f 최고 %.1f'%(H[b].mean(),H[b].max()))
for n,sw in S.items():
    o=[]
    for H in M.values():
        G=P.ensemble(H); L=0
        for x0,x1,z in sw: L=L+P.apply(G,dict(axis='x',x0=x0,x1=x1,z=z,cut=z),z,c)
        a=slope(G); o.append('넘침 %.1f/%.1f cm³ 경사 %.0f/%.0f° 최고 %.1f σ %.2f'%(np.mean(L)/1e3,np.max(L)/1e3,a.mean(),a.max(),G[:,b].max((1,2)).mean(),P.flat2d(G).mean()))
    print('%-20s'%n,' | '.join(o))
