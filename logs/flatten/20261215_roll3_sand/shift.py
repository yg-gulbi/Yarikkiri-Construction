"""(1) 움직이기 시작할 때 힘이 얼마나 뜨는지 (2) 힘제어 기준(pre_rel) 대비 힘 (3) 0점을 내려가는 중에 잡으면 거짓 닿음이 없어지는지 재생"""
import pandas as pd,numpy as np,os,datetime
print('start',datetime.datetime.now().isoformat())
def rd(d):
    f=d+'/samples.csv'; return pd.read_csv(f if os.path.exists(f) else f+'.gz')
runs=['20261215_172741','20261215_173422','20261215_173601','20261215_173823','20261215_182125','20261215_183109','20261215_195937']
for t in runs:
    D=rd(t+'_s05_roll')
    for k in sorted(D['pass'].unique()):
        P=D[D['pass']==k]; w=P[P.phase=='down']; T=w.t.to_numpy()-w.t.iloc[0]; f=w.dfz.to_numpy(); z=w.tcp_z.to_numpy()
        pr=P[P.phase=='pre_rel'].dfz.mean(); r=P[P.phase.isin(['roll','hold'])]; rt=r.t-r.t.iloc[0]
        rel=[round(r.dfz[(rt>=a)&(rt<a+4)].mean()-pr,2) for a in range(4,int(rt.iloc[-1])-2,6)]
        out=[]
        for stop in(0.5,0.7,1.0):   # 기준 = 1.0~0.5 s 전 평균, 첫 1.5 s 는 판정 안 함
            hit=None; cs=np.concatenate([[0],np.cumsum(f)]); a=np.searchsorted(T,T-1.0); b=np.searchsorted(T,T-.5); m=np.where(b>a,(cs[b]-cs[a])/np.maximum(b-a,1),np.nan)
            ov=(f-m>=stop)&(T>1.5); run=0
            for i,o in enumerate(ov):
                run=run+1 if o else 0
                if run>=30: hit=z[i-29]; break
            out.append(None if hit is None else round(hit,2))
        mv=f[(T>.7)&(T<1.2)].mean() if T[-1]>1.2 else f[-100:].mean()
        print(t,k,f'0점 fz {P[P.phase=="base"].ext_fz.mean():+.2f} 움직인 뒤 +{mv:.2f} 닿음 z {z[-1]:.2f} 재생(0.5/0.7/1.0) {out} 잡음최대 {np.nanmax(np.where((T>1.5)&(z>z[-1]+1.0),f-m,np.nan)) if T[-1]>2 else np.nan:.2f} pre_rel {pr:+.2f} 굴림-pre_rel {rel}')
A=rd('20261215_195710_s05_roll'); a=A[A.phase=='air_roll_fwd']; print('공중 왕복 fwd dfz 10mm',a.groupby(a.tcp_x//10*10).dfz.mean().iloc[::-1].round(2).to_dict())
b=A[A.phase=='air_roll_back']; print('back',b.groupby(b.tcp_x//10*10).dfz.mean().iloc[::-1].round(2).to_dict())
print('end',datetime.datetime.now().isoformat())
