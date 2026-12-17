"""강화학습 설계 시험: 정책+가치 신경망, 담금질 계획 모방 → PPO. 로봇 없음, 시뮬레이션만."""
import sys,os,time,datetime,math,json,numpy as np,torch,torch.nn as nn,torch.nn.functional as Fn
from common import *; import maps
CUT=np.array([0,1,2,3,4.5],np.float32)
def ip(a): return a.ctypes.data_as(ct.POINTER(ct.c_int))
class Net(nn.Module):
    """입력 B×4×305 (평균 높이, 퍼진 정도, 왼쪽부터 쌓은 양, 벽-T) → 시작 x(59자리+끝내기) → 끝 x → 높이 순서로 고름. 따로 남은 개선량(가치)도 냄"""
    def __init__(s,d=96,nb=4,p=64):
        super().__init__(); s.n=59; s.gs=5; s.emb=nn.Linear(60,d); s.pos=nn.Parameter(torch.randn(30,d)*.02)
        ml=lambda a,h,b:nn.Sequential(nn.Linear(a,h),nn.GELU(),nn.Linear(h,b))
        s.n1=nn.ModuleList(nn.LayerNorm(d) for _ in range(nb)); s.n2=nn.ModuleList(nn.LayerNorm(d) for _ in range(nb)); s.tm=nn.ModuleList(ml(30,60,30) for _ in range(nb)); s.cm=nn.ModuleList(ml(d,2*d,d) for _ in range(nb))
        s.up=nn.Linear(d,2*p); s.g=nn.Linear(2*d,p); s.q0=ml(p,p,1); s.st=nn.Linear(p,1); s.q1=ml(2*p,p,p); s.k1=nn.Linear(p,p); s.rel=nn.Parameter(torch.zeros(117)); s.q2=ml(3*p,p,5); s.v=ml(2*d,d,1); s.p=p
        i=torch.arange(59); s.register_buffer('bad',(i[:,None]-i[None]).abs()<4); s.register_buffer('ri',i[None]-i[:,None]+58)
    def enc(s,x):
        t=s.emb(x.unfold(2,15,10).transpose(1,2).flatten(2))+s.pos
        for n1,n2,tm,cm in zip(s.n1,s.n2,s.tm,s.cm): t=t+tm(n1(t).transpose(1,2)).transpose(1,2); t=t+cm(n2(t))
        h=torch.cat([t.mean(1),t.amax(1)],1); g=s.g(h); return s.up(t).view(len(x),60,s.p)[:,:59]+g[:,None],g,s.v(h)[:,0]
    def l0(s,P,g): return torch.cat([s.q0(P)[:,:,0],s.st(g)],1).log_softmax(1)
    def l1(s,P,g,i): r=torch.arange(len(P)); e=P[r,i]; return ((s.k1(P)@s.q1(torch.cat([e,g],1))[:,:,None])[:,:,0]/8+s.rel[s.ri[i]]).masked_fill(s.bad[i],-1e9).log_softmax(1)
    def l2(s,P,g,i,j): r=torch.arange(len(P)); return s.q2(torch.cat([P[r,i],P[r,j],g],1)).log_softmax(1)
    def act(s,x,greedy=None,temp=1.):
        P,g,v=s.enc(x); f=lambda l:(a:=torch.multinomial((l/temp).softmax(1),1)[:,0]) if greedy is None else torch.where(greedy,l.argmax(1),torch.multinomial((l/temp).softmax(1),1)[:,0])
        G=lambda l,a:l.gather(1,a[:,None])[:,0]; l=s.l0(P,g); a0=f(l); lp=G(l,a0); st=a0==59; i=a0.clamp(max=58); l=s.l1(P,g,i); a1=f(l); lp=lp+G(l,a1)*~st; l=s.l2(P,g,i,a1); a2=f(l); return torch.stack([a0,a1,a2],1),lp+G(l,a2)*~st,v
    def logp(s,x,a):
        P,g,v=s.enc(x); G=lambda l,a:l.gather(1,a[:,None])[:,0]; H=lambda l:-(l.exp()*l.clamp(min=-50)).sum(1); l=s.l0(P,g); st=a[:,0]==59; i=a[:,0].clamp(max=58); u=s.l1(P,g,i); w=s.l2(P,g,i,a[:,1]); k=(~st).float()
        return G(l,a[:,0])+k*(G(u,a[:,1])+G(w,a[:,2])),H(l)+k*(H(u)+H(w)),v
def obs(G,top):
    B=len(G); o=np.empty((B,2,305),np.float32); L.env_obs(ptr(G),B,ptr(o)); x=np.empty((B,4,305),np.float32)
    x[:,0]=o[:,0]/5; x[:,1]=o[:,1]/2; x[:,2]=np.cumsum(o[:,0],1)/200; x[:,3]=top[:,None]/6; return torch.from_numpy(x)
class Env:
    def __init__(s,g,top,limit=30): s.B=len(g); s.G=np.repeat(g[:,None],12,1).astype(np.float32).copy(); s.top=top.astype(np.float32).copy(); s.sd=g[:,10:296].std(1).astype(np.float32).copy(); s.loss=np.zeros(s.B,np.float32); s.t=np.zeros(s.B,np.float32); s.n=np.zeros(s.B,int); s.limit=limit
    def put(s,i,g,top): s.G[i]=g[:,None]; s.top[i]=top; s.sd[i]=g[:,10:296].std(1); s.loss[i]=0; s.t[i]=0; s.n[i]=0
    def J(s): return s.sd+.02*s.loss+0.002*s.t
    def step(s,x0,x1,c,act):
        l=np.zeros(s.B,np.float32); sd=s.sd.copy(); x0=np.ascontiguousarray(x0,np.int32); x1=np.ascontiguousarray(x1,np.int32); c=np.ascontiguousarray(c,np.float32); a=act.astype(np.uint8)
        L.env_step(ptr(s.G),ptr(s.top),ip(x0),ip(x1),ptr(c),ptr(a,ct.c_uint8),s.B,ptr(l),ptr(sd)); s.sd=sd; s.loss+=l; s.t+=act*(np.abs(x1-x0)/10+20); s.n+=act
def dec(a): st=a[:,0]==59; return np.where(st,362,362+5*a[:,0]),np.where(st,382,362+5*a[:,1]),np.where(st,0,CUT[a[:,2]]),st
def enc(x0,x1,c): return np.stack([np.rint((x0-362)/5),np.rint((x1-362)/5),np.abs(c[...,None]-CUT).argmin(-1)],-1).astype(np.int64)
@torch.inference_mode()
def decode(net,g,top,N,limit=30,temp=1.):
    """지도마다 N 개 계획을 뽑아(첫 번째는 가장 점수 높은 쓸기만) J 가장 낮은 것. 반환 J(그대로 고른 것), J(N 개 중), 계획"""
    M=len(g); e=Env(np.repeat(g,N,0),np.repeat(top,N,0),limit); act=np.ones(e.B,bool); H=[]
    for _ in range(limit):
        idx=np.nonzero(act)[0]
        if not len(idx): break
        a=net.act(obs(e.G[idx],e.top[idx]),torch.from_numpy(idx%N==0),temp)[0].numpy(); full=np.full((e.B,3),59); full[:,1:]=0; full[idx]=a; x0,x1,c,st=dec(full); act=act&~st; e.step(x0,x1,c,act); H.append((x0,x1,c,act.copy()))
    J=e.J().reshape(M,N); b=J.argmin(1); P_=[[(int(h[0][m*N+b[m]]),int(h[1][m*N+b[m]]),float(h[2][m*N+b[m]])) for h in H if h[3][m*N+b[m]]] for m in range(M)]; return J[:,0],J.min(1),P_
RG=[real(m,f) for m in REAL for f in(0,1)]; RGg=np.stack([r[0] for r in RG]); RGt=np.array([r[1] for r in RG],np.float32)
def report(net,N=256,tag=''):
    t=time.time(); a,b,p=decode(net,RGg,RGt,N); va,vb,_=decode(net,*VAL,32); print(datetime.datetime.now().strftime('%H:%M:%S'),tag,'| 실측 8개: 하나만 %.3f, %d개 중 %.3f (쓸기 %.1f) | 만든 지도 100개: 하나만 %.3f, 32개 중 %.3f | %.1fs'%(a.mean(),N,b.mean(),np.mean([len(q) for q in p]),va.mean(),vb.mean(),time.time()-t),flush=True); return b,p
VAL=maps.make(np.random.default_rng(999),100)
def expand(f,net):   # 계획 → (상태, 액션, 남은 개선량)
    d=np.load(f); g,top,p,n=d['g'],d['top'],d['p'],d['n']; e=Env(g,top,64); X=[];Y=[];J=[];M=[]
    for k in range(n.max()+1):
        al=n>=k; st=n==k; X.append(obs(e.G,e.top).half()); J.append(e.J().copy()); M.append(al)
        y=enc(p[:,min(k,63),0],p[:,min(k,63),1],p[:,min(k,63),2]); y[st]=(59,0,0); y=np.maximum(y,0); Y.append(y); act=n>k; e.step(np.where(act,p[:,min(k,63),0],362),np.where(act,p[:,min(k,63),1],382),np.where(act,p[:,min(k,63),2],0),act)
    fin=e.J(); M=np.stack(M); X=torch.stack(X); return X[torch.from_numpy(M)],torch.from_numpy(np.stack(Y)[M]),torch.from_numpy((np.stack(J)-fin)[M])
def flip(x,y,net):   # 좌우 뒤집기: 벽·쓸기 범위가 x=507 에 대칭
    x=x.flip(2).clone(); x[:,2]=torch.cumsum(x[:,0],1)*5/200; y=torch.where(y[:,:1]==59,y,torch.stack([58-y[:,0],58-y[:,1],y[:,2]],1)); return x,y
def bc(net,files,mins,lr=1e-3,bs=1024,val=None):
    D=[expand(f,net) for f in files]; X,Y,G=(torch.cat(q) for q in zip(*D)); op=torch.optim.AdamW(net.parameters(),lr,weight_decay=1e-4); t0=time.time(); k=0; print('모방 자료',len(X),flush=True); s=[0,0,0]; V=expand(val,net) if val else None; nx=.2
    while (f:=(time.time()-t0)/60/mins)<1:
        for q in op.param_groups: q['lr']=lr*min(1,k/200)*(.5+.5*math.cos(math.pi*f))
        i=torch.randint(len(X),(bs,)); x,y=X[i].float(),Y[i]
        if k%2: x,y=flip(x,y,net)
        q,_,v=net.logp(x,y); l=-q.mean(); lv=Fn.smooth_l1_loss(v,G[i]); op.zero_grad(); (l+lv).backward(); nn.utils.clip_grad_norm_(net.parameters(),1.); op.step(); k+=1; s[0]+=l.item(); s[1]+=lv.item(); s[2]+=1
        if f>nx or f>=1:
            nx+=.2; m=''
            if V:
                with torch.inference_mode(): q,_,v=net.logp(V[0][:6000].float(),V[1][:6000]); m='시험 %.3f, 값 오차 %.3f'%(-q.mean(),(v-V[2][:6000]).abs().mean())
            print('  %d번 %.0fs 학습 %.3f %s'%(k,time.time()-t0,s[0]/s[2],m),flush=True); s=[0,0,0]
def ppo(net,mins,B=1024,T=16,lr=2e-4,ep=3,mb=2048,lam=.95,clip=.2,ent=(2e-3,2e-4),limit=30,out='ppo.pt',every=3,seed=1):
    rng=np.random.default_rng(seed); e=Env(*maps.make(rng,B),limit); op=torch.optim.Adam(net.parameters(),lr); t0=time.time(); it=0; nx=every; fin=[]; best=9
    pool=maps.make(rng,20000); pi=0
    while (f:=(time.time()-t0)/60/mins)<1:
        for q in op.param_groups: q['lr']=lr*(1-.8*f)
        ec=ent[0]*(ent[1]/ent[0])**f; XS,AS,LP,VS,RS,DN=[],[],[],[],[],[]
        with torch.inference_mode():
            for _ in range(T):
                x=obs(e.G,e.top); a,lp,v=net.act(x); x0,x1,c,st=dec(a.numpy()); j0=e.J(); act=~st
                e.step(x0,x1,c,act); r=j0-e.J(); dn=st|(e.n>=e.limit); XS.append(x); AS.append(a); LP.append(lp); VS.append(v); RS.append(torch.from_numpy(r.astype(np.float32))); DN.append(torch.from_numpy(dn))
                if dn.any():
                    i=np.nonzero(dn)[0]; fin+=[(a_,b_) for a_,b_ in zip(e.J()[i],e.n[i])]; w=(pi+np.arange(len(i)))%20000; pi+=len(i); fl=rng.random(len(i))<.5; g=pool[0][w].copy(); g[fl]=g[fl][:,::-1]; e.put(i,g,pool[1][w])
            nv=net.enc(obs(e.G,e.top))[2]; adv=torch.zeros(T,B); ga=torch.zeros(B)
            for t in reversed(range(T)): nd=(~DN[t]).float(); ga=RS[t]+nd*(nv-0)-VS[t]+lam*nd*ga; adv[t]=ga; nv=VS[t]
        X=torch.cat(XS).clone(); A_=torch.cat(AS).clone(); P0=torch.cat(LP).clone(); ad=adv.flatten(); R=(ad+torch.cat(VS)).clone(); adn=((ad-ad.mean())/(ad.std()+1e-6)).clone(); kl=[]
        for _ in range(ep):
            for i in torch.randperm(len(X)).split(mb):
                q,H,v=net.logp(X[i],A_[i]); H=H.mean(); rt=(q-P0[i]).exp(); z=adn[i]
                l=-torch.min(rt*z,rt.clamp(1-clip,1+clip)*z).mean()+.5*Fn.smooth_l1_loss(v,R[i],beta=.2)*5-ec*H; op.zero_grad(); l.backward(); nn.utils.clip_grad_norm_(net.parameters(),.5); op.step(); kl.append((P0[i]-q).mean().item())
            if np.mean(kl[-8:])>.03: break
        it+=1
        if (time.time()-t0)/60>nx:
            nx+=every; q=np.array(fin); fin=[]; b,_=report(net,tag='PPO %d회 %.1fM걸음 | 학습중 J %.3f 쓸기 %.1f 엔트로피 %.2f KL %.3f'%(it,it*B*T/1e6,q[:,0].mean(),q[:,1].mean(),H.item(),np.mean(kl)))
            if b.mean()<best: best=b.mean(); torch.save(net.state_dict(),out)
