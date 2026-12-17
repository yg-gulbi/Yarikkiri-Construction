import csv,gzip,os,numpy as np
H=os.path.dirname(os.path.abspath(__file__)); L=os.path.dirname(H)+'/'
def load(d):
    f=L+d+'/samples.csv'; o=gzip.open(f+'.gz','rt') if os.path.exists(f+'.gz') else open(f)
    return list(csv.DictReader(o))
F=lambda r,k:float(r[k])
out={}
for d in('20261215_214341_s04_drag','20261215_215010_s04_drag','20261215_215224_s04_drag'):
    R=load(d); print('==',d,len(R)); seg=[]; 
    for r in R:
        k=(r['stroke'],r['phase'])
        if not seg or seg[-1][0]!=k: seg.append((k,[]))
        seg[-1][1].append(r)
    base=None
    for k,q in seg:
        A=np.array([[F(r,c) for c in('t','tcp_x','tcp_y','tcp_z','ext_fx','ext_fy','ext_fz','q6')] for r in q])
        if k[1] in('base','y_base'): base=A[:,4:7].mean(0); continue
        if k[1] in('descend','drag','y_descend','y_drag'):
            D=A[:,4:7]-base; m=np.linalg.norm(D,axis=1); i=m.argmax()
            print(k,f'x {A[0,1]:.1f}→{A[-1,1]:.1f} y {A[0,2]+118.9:+.1f}→{A[-1,2]+118.9:+.1f} z {np.median(A[:,3]):.2f}({A[:,3].min():.2f}~{A[:,3].max():.2f}) q6 {A[0,7]:.0f} 힘 최대 {m.max():.1f} N @x{A[i,1]:.0f} y{A[i,2]+118.9:+.0f} (Fx {D[i,0]:+.1f} Fy {D[i,1]:+.1f} Fz {D[i,2]:+.1f}) 평균 {D.mean(0).round(2)}')
            out[(d,k)]=(A,D)
    print('마지막',seg[-1][0],[seg[-1][1][-1][c] for c in('t','tcp_x','tcp_y','tcp_z')])
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['font.family']=['Noto Sans CJK KR','DejaVu Sans']; plt.rcParams['axes.unicode_minus']=False
f,a=plt.subplots(2,1,figsize=(10,8),constrained_layout=True); dry,real='20261215_215010_s04_drag','20261215_215224_s04_drag'
def segs(d,ph):
    q=[]; b=None
    for r in load(d):
        if r['phase']=='y_base':
            b=(b or [])+[F(r,'ext_fy')] if not q or q[-1][2] else [F(r,'ext_fy')]
            if q: q[-1][2]=True
            nb=b
        elif r['phase']==ph:
            if not q or q[-1][2]: q.append([[],[],False]); m=np.mean(b); b=None
            q[-1][0].append(F(r,'tcp_y')+118.9); q[-1][1].append(F(r,'ext_fy')-m)
    return q
for d,c,n in((dry,'#8a8a8a','공중'),(real,'#2a78d6','모래')):
    for i,(y,v,_) in enumerate(segs(d,'y_drag'),1): a[0].plot(y,v,color=c,ls='-' if i==1 else '--',label=f'{n} {i}번')
a[0].axvline(40.1,color='k'); a[0].axvline(-40.1,color='k'); a[0].set_xlabel('y 가운데 기준 mm (+ 왼쪽, 검은 선 = 옆벽)'); a[0].set_ylabel('Fy 변화 N'); a[0].set_title('90° 쓸기: 공중과 모래'); a[0].legend()
for (d,k),(A,D) in out.items():
    if d==real and k[1]=='drag': a[1].plot(A[:,1],np.linalg.norm(D,axis=1),lw=1.2,label=f'{k[0]}번')
a[1].set_xlabel('x mm'); a[1].set_ylabel('힘 크기 N (시작 기준)'); a[1].set_title('길이 방향 1~9번'); a[1].legend(ncol=5,fontsize=8); f.savefig(H+'/force.png',dpi=100)
