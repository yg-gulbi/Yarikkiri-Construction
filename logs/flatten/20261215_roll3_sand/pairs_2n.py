"""2 N 실행끼리 높이 비교 (1 mm 중앙값, 뒤 − 앞)"""
import sys,pandas as pd,numpy as np,os,datetime
print(datetime.datetime.now().isoformat(),sys.argv[1:]); z={}
for d in sys.argv[1:]:
    f=d+'/samples.csv'; D=pd.read_csv(f if os.path.exists(f) else f+'.gz')
    for k in D['pass'].unique():
        r=D[(D['pass']==k)&(D.phase=='roll')]
        if len(r): z[d[9:15]+f'#{k}']=r.groupby(np.floor(r.tcp_x)).tcp_z.median()
T=pd.DataFrame(z); print(T.groupby(T.index//10*10).mean().iloc[::-1].round(2).to_string())
c=list(z)
for a,b in zip(c,c[1:]):
    e=(z[b]-z[a]).dropna()
    for hi in(555,545):
        q=e[e.index<hi]; print(a,'->',b,f'x<{hi} 중앙값 {q.median():+.3f} |차| 중앙값 {q.abs().median():.3f} 90% {q.abs().quantile(.9):.3f} 최대 {q.abs().max():.3f} 상관 {z[a][q.index].corr(z[b][q.index]):.2f}')
