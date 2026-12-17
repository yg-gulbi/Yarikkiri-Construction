"""강화학습 설계 확인용 공통: 지도 읽기, 만든 지도, C 함수. 로봇 없음."""
import sys,os,ctypes as ct,numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE+'/../../../ws_cobot1/src/paving_flatten')
from paving_flatten import plan_sweep as ps
from paving_flatten.params import PARAMS as P
from paving_flatten.surface_report import analyze
from paving_flatten.sweep_model import grid
DATA='/tmp/claude-1000/s/501610592605/scratchpad/'; REAL=('205011','200037','203425','194440')
class A(ct.Structure): _fields_=[('x0',ct.c_int),('x1',ct.c_int),('c',ct.c_float)]
L=ct.CDLL(HERE+'/ls.so'); L.lsearch.restype=L.plan_J.restype=ct.c_float; fp=ct.POINTER(ct.c_float)
F=ct.c_float
def ptr(a,t=ct.c_float): return a.ctypes.data_as(ct.POINTER(t))
def load(m,fl=0):
    r=analyze(DATA+f'20261214_{m}_s04_surf')['rows']; xs=[q['x'] for q in r]; zs=[q['z'] for q in r]
    if fl: xs=[1014-x for x in xs]
    return xs,zs
def real(m,fl=0):   # (T 를 뺀 1 mm 지도, 벽 윗면-T, T)
    g=np.array(grid(*load(m,fl))); T=g.mean(); return (g-T).astype(np.float32),float(P['flat_wall_top_z']-T),T
def lsearch(g,top,gs,maxn,tmax,T0=0,T1=.002,seed=0,start=None):
    p=(A*64)(*[A(*a) for a in(start or [])]); n=ct.c_int(len(start or [])); e=ct.c_long()
    j=L.lsearch(ptr(g),F(top),gs,maxn,ct.c_double(tmax),F(T0),F(T1),ct.c_ulonglong(seed),p,ct.byref(n),ct.byref(e))
    return j,[(p[i].x0,p[i].x1,p[i].c) for i in range(n.value)],e.value
def pyJ(m,fl,sw):   # 저장소 코드(plan_sweep.robust_score)로 다시 계산한 J
    g=grid(*load(m,fl)); T=sum(g)/len(g); return ps.robust_score(g,[dict(x0=a,x1=b,z=min(max(T+c,8.2),20.2)) for a,b,c in sw],T,P)
