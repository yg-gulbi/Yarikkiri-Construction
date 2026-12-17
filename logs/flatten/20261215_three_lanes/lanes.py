"""3줄 높이 비교: 줄별 10 mm 평균, 줄 사이 차이, y 실제 범위, 옆으로 미는 힘 Fy, 기울기"""
import sys,os,datetime,numpy as np,pandas as pd
print(datetime.datetime.now().isoformat(),sys.argv[1:])
for d in sys.argv[1:]:
    f=d+'/samples.csv'; D=pd.read_csv(f if os.path.exists(f) else f+'.gz'); z={}
    for (l,k),P in D.groupby(['lane','pass']):
        r=P[P.phase=='roll']; b=P[P.phase=='base']
        if not len(r): continue
        n=f'y{r.tcp_y.mean():.0f}'; z[n]=r.groupby(np.floor(r.tcp_x)).tcp_z.median()
        print(d[9:15],'줄',l,'회',k,'y',r.tcp_y.min().round(2),r.tcp_y.max().round(2),'Fy',(r.ext_fy-b.ext_fy.mean()).quantile([.02,.5,.98]).round(2).tolist(),'Fz 절대',r.ext_fz.mean().round(2),'x',r.tcp_x.max().round(1),r.tcp_x.min().round(1),'rx',r.tcp_rx.mean().round(2),'settle',round(len(P[P.phase=='settle'])/1200,1))
    T=pd.DataFrame(z); print(T.groupby(T.index//10*10).mean().iloc[::-1].round(2).to_string()); print(T.describe().loc[['mean','std','min','max']].round(2).to_string())
    c=list(z)
    for i in range(len(c)):
        for j in range(i+1,len(c)):
            e=(T[c[j]]-T[c[i]]).dropna(); print(c[i],'->',c[j],f'평균차 {e.mean():+.2f} 중앙값|차| {e.abs().median():.2f} 최대 {e.abs().max():.2f} 상관 {T[c[i]].corr(T[c[j]]):.2f}')
