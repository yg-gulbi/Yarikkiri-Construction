import os,subprocess,time,random,ctypes as ct,numpy as np
from common import *; from paving_flatten import anneal as an
src=os.path.dirname(an.__file__)+'/anneal.c'; W=ps.WALL_X
for nm,fl in(('최종',['-ffp-contract=off']),):
    so=f'/tmp/claude-1000/s/501610592605/scratchpad/t_{len(fl)}{nm[0]}.so'; subprocess.run(['gcc','-O3','-march=native',*fl,'-shared','-fPIC',src,'-o',so,'-lm'],check=True); L=ct.CDLL(so); L.anneal.restype=ct.c_double
    rnd=random.Random(3); big=0; mx=0; n=0; sp=[]
    for m in REAL:
        g=grid(*load(m)); T=sum(g)/305; zs=[round(T+k,3) for k in ps.ROBUST_CUTS]
        cf=an.make_conf(305,dict(wall0=355,ev0=10,ev1=295,max_n=30,xn=362,xf=652,T=T,wall_top=21.2,pile_h=4.,pile_slope=.4,lost_w=.02,time_w=.0005),[[z-d for d,_,_ in ps.ROBUST_ENS] for z in zs],[[ps.load_cap(z-d,dict(P,flat_repose_tan=t)) for d,_,t in ps.ROBUST_ENS] for z in zs],[e for _,e,_ in ps.ROBUST_ENS])
        def J(sw,it=0): 
            p=(an.Sweep*30)(*[an.Sweep(*s) for s in sw]); k=ct.c_int(len(sw)); d=ct.c_long(); st=ct.c_int(0); return L.anneal((ct.c_double*305)(*g),ct.byref(cf),ct.c_long(it),ct.c_ulonglong(0),ct.byref(st),p,ct.byref(k),ct.byref(d))
        for _ in range(150):
            sw=[]
            while len(sw)<20:
                a,b=362+5*rnd.randrange(59),362+5*rnd.randrange(59)
                if abs(a-b)>=20: sw.append((a,b,rnd.randrange(5)))
            e=abs(J(sw)-ps.robust_score(g,[dict(x0=a,x1=b,z=zs[k]) for a,b,k in sw],T,P)); mx=max(mx,e); big+=e>1e-6; n+=1
        t=time.time(); J(sw,100000); sp.append(time.time()-t)
    print(nm,'J 차이 최대 %.2e, 1e-6 넘는 계획 %d/%d, 10만번 %.2fs'%(mx,big,n,sum(sp)/4))
