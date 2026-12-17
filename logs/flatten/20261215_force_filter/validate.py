"""실제 로그 검증. (1) 공중 줄끼리 빼면 0 근처로 평평해지는지 (2) 판 1회 곡선으로 2회 보정 → 변화분이 없어지는지"""
import sys,glob,itertools,datetime,numpy as np,pandas as pd
sys.path.insert(0,'../../ws_cobot1/src/paving_flatten')
from paving_flatten import force_baseline as fb
print('start',datetime.datetime.now().isoformat())
A={}
for t in ['20261212_173701','20261212_175604','20261213_102624','20261214_085207','20261212_172140']:
    D=pd.read_csv(f'{t}_s04_drag/samples.csv'); P=D[D.stroke==1]
    for ph in('pull','drag','sweep'):
        r=P[P.phase.astype(str).str.contains(ph)]
        if len(r)>50:break
    r=r[(r.tcp_x>526)]; A[t]=(r.tcp_x.to_numpy(),r.q3.to_numpy(),r.ext_fz.to_numpy())
for a,b in itertools.permutations(A,2):
    x,q,f=A[b]; c=fb.correct(x,q,f,fb.curve(*A[a])); ok=np.isfinite(c); print('공중',a,'->',b,fb.stats(x,np.where(ok,f,np.nan)),'=>',fb.stats(x,c))
G=fb.load('20261215_182125_s05_roll')
for a,b in((1,2),(2,1)):
    g,h=G[1,a,'roll'],G[1,b,'roll']; c=fb.correct(h['x'],h['q3'],h['dfz'],fb.curve(g['x'],g['q3'],g['dfz'])); c[h['x']>h['x'][0]-15]=np.nan
    ok=np.isfinite(c); print('판',a,'->',b,fb.stats(h['x'],np.where(ok,h['dfz'],np.nan)),'=>',fb.stats(h['x'],c))
print('end',datetime.datetime.now().isoformat())
