"""x 555~395 에서 두 실행의 높이 차 (1 mm 중앙값 기준, 앞 15 mm·25 mm 제외), 뒤 − 앞"""
import pandas as pd,numpy as np,datetime
print('start',datetime.datetime.now().isoformat()); z={}
for t in ['195937','200754','201128','203111','204004']:
    D=pd.read_csv(f'20261215_{t}_s05_roll/samples.csv'); r=D[(D['pass']==1)&(D.phase=='roll')]; z[t]=r.groupby(np.floor(r.tcp_x)).tcp_z.median()
for a,b in(('195937','200754'),('200754','201128'),('201128','203111'),('203111','204004')):
    for hi in(555,545):
        e=(z[b]-z[a]).dropna(); e=e[e.index<hi]; s=lambda w:e.rolling(w,center=True).mean().dropna()
        print(a,'->',b,f'x<{hi}: 중앙값 {e.median():+.3f} |차| 중앙값 {e.abs().median():.3f} 90% {e.abs().quantile(.9):.3f} 최대 {e.abs().max():.3f} | 20mm 평균 |차| 중앙값 {s(20).abs().median():.3f} 상관 {z[a][e.index].corr(z[b][e.index]):.2f}')
print('end',datetime.datetime.now().isoformat())
