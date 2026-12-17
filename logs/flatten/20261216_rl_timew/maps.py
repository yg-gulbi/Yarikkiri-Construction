"""학습용 모래 지도 만들기. 2026-12-16 21:35 범위 넓힘: σ 5.2→9.5(자르기 전), 물결 간격 220→330 (가운데가 빈 실기 지형 σ 5.8~6.1 포함). 실측 4개(σ 2.6~4.8, 물결 간격 약 80~120 mm)를 참고해 넓게. 실측 지도는 학습에 쓰지 않고 시험에만."""
import numpy as np
KX=np.array([361]+list(range(370,641,10))+[654]); X=np.arange(355,660)
def make(rng,n):
    out=np.empty((n,305),np.float32); top=np.empty(n,np.float32)
    for i in range(n):
        T=rng.uniform(13.5,16); z=np.zeros(30)
        for _ in range(rng.integers(1,4)): z+=rng.uniform(.3,1)*np.sin(2*np.pi*KX/rng.uniform(60,330)+rng.uniform(0,2*np.pi))
        z+=rng.uniform(-1,1)*rng.uniform(0,1)*(KX-507)/145          # 한쪽으로 기운 모래
        z=(z-z.mean())/z.std()*rng.uniform(1,9.5)+rng.normal(0,rng.uniform(.2,1.2),30)
        g=np.interp(X,KX,np.clip(z,7.2-T,23.5-T)); m=g.mean(); out[i]=g-m; top[i]=21.2-T-m
    return out,top
