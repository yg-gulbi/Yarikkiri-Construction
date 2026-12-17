"""계단 순간 원시값 + 전환 조건(특이값) 계산."""
import sys,datetime,numpy as np,pandas as pd,json
sys.path.insert(0,'ws_cobot1/src/paving_flatten')
from paving_flatten import core
print('start',datetime.datetime.now().isoformat())
pd.set_option('display.width',250); pd.set_option('display.max_rows',500); pd.set_option('display.max_columns',40)
r=pd.read_csv(sys.argv[1]+'/jumps.csv')
m=r[(r.dx.abs()<3)&(r.dMy.abs()>.3)&(r.dt_ms<5000)&r.phase.isin(['drag','roll','return','lift','shift','descend'])]
print('이동 중 계단',len(m)); print(m.groupby(['host','phase'])[['x','q3','dFx','dt_ms','maxgap1s_ms']].describe().T.to_string())
for h,g in m.groupby('host'):
    print(h,'n',len(g),'계단 샘플 간격>100ms',(g.dt_ms>100).sum(),' ±0.5s 안 >100ms',(g.maxgap1s_ms>100).sum(),'>200',(g.maxgap1s_ms>200).sum())
print(m[m.host=='server'].round(2).to_string())
def J(q,tcp):
    # joint_wrench: W=inv(J^T) tau -> 단위 토크로 역행렬을 얻어 J 복원
    M=np.array([core.joint_wrench(q,list(e),tcp) for e in np.eye(6)]).T
    return np.linalg.inv(M).T
out=[]
for _,a in m.dropna(subset=['q3']).iterrows():
    q=[a[f'q{i}'] for i in range(1,7)]; o=dict(host=a.host,run=a.run,phase=a.phase,x=a.x,z=a.z,q3=a.q3,q5=a.q5)
    for L in (0,173.5,280,315.3,453.5):
        j=J(q,L); s=np.linalg.svd(j,compute_uv=0); o[f'smin{L:g}']=s[-1]; o[f'cond{L:g}']=s[0]/s[-1]; o[f'det']=abs(np.linalg.det(j))
    out.append(o)
o=pd.DataFrame(out); o['day']=o.run.str[:8]; o['kind']=o.run.str[-5:]
num=[c for c in o if o[c].dtype.kind=='f']
s=o[num].agg(['mean','std','min','max']).T; s['cv%']=100*s['std']/s['mean']; print(s.round(5).to_string())
print(o.groupby(['day','kind','phase'])[['x','z','q3','q5','det','smin0','smin280','smin453.5']].agg(['mean','std','count']).round(4).T.to_string())
for run,ks in (('20261215_182125_s05_roll','samples.csv.gz'),('20261215_183109_s05_roll','samples.csv')):
    d=pd.read_csv(f'logs/flatten/{run}/{ks}'); print('\n==',run)
    for p,g in d[d.phase=='roll'].groupby('pass'):
        dt=g.t.diff()*1e3; n=g[(g.tcp_x>570)&(g.tcp_x<585)]; dn=dt[n.index]
        same=(g[['tcp_x','tcp_y','tcp_z','ext_fx','ext_fy','ext_fz','jw_fx','jw_fz']].diff().abs().sum(axis=1)==0)
        st=same[n.index]; runlen=(st.groupby((~st).cumsum()).sum()).max()
        print('pass',p,'x570~585 샘플',len(n),'간격 중앙/최대 ms',round(dn.median(),2),round(dn.max(),2),'| 전체 최대',round(dt.max(),2),'같은 값 최장 연속',runlen)
        D=g.ext_fx.diff().abs(); big=D[n.index].nlargest(8).index.sort_values(); print('Fx 큰 변화',[(round(g.t[i],4),round(g.tcp_x[i],2),round(g.q3[i],2),round(g.ext_fx[i]-g.ext_fx[i-1],2)) for i in big])
        # 먼 쪽/가까운 쪽 왕복 횟수
        hi=(n.ext_fx>2.2).astype(int); print('Fx 2.2N 경계 통과 횟수',int(hi.diff().abs().sum()))
        k=n.ext_fx.diff().abs().idxmax(); c=['t','tcp_x','tcp_z','q3','ext_fx','ext_fz','ext_mx','ext_my','jw_fx','jw_fz']; print(g.loc[k-8:k+8,c].to_string())
print('end',datetime.datetime.now().isoformat())
