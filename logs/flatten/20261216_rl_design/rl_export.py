"""ppo.pt → 패키지 rl_policy.npz, PyTorch 판과 같은지 확인, 실측·새 지도에서 세 방법"""
from rl import *; import datetime; from paving_flatten import rl_plan,anneal
print('start',datetime.datetime.now().isoformat()); net=Net(d=64,nb=3); sd=torch.load('ppo.pt'); net.load_state_dict(sd)
np.savez(os.path.dirname(rl_plan.__file__)+'/rl_policy.npz',condition=rl_plan.condition(P),**{k:v.numpy().astype(np.float32) for k,v in sd.items() if k not in('bad','ri') and not k.startswith('v.')})
pol=rl_plan.Policy(rl_plan.load_policy(P)); e=Env(*maps.make(np.random.default_rng(5),64)); w=0
for k in range(8):
    x=obs(e.G,e.top); G=e.G.astype(float); x2=np.concatenate([rl_plan.observe(G[b:b+1],0.,float(e.top[b])) for b in range(64)])
    with torch.inference_mode():
        a,_,_=net.act(x); Pp,g,_=net.enc(x); i=a[:,0].clamp(max=58); L3=[net.l0(Pp,g),net.l1(Pp,g,i),net.l2(Pp,g,i,a[:,1])]
    f,s,t=pol.logits(x2); I=i.numpy()
    for p_,q in zip(L3,(f(),s(I),t(I,a[:,1].numpy()))): q=np.exp(q-q.max(1,keepdims=True)); q/=q.sum(1,keepdims=True); w=max(w,np.abs(q-p_.exp().numpy()).max())
    x0,x1,c,st=dec(a.numpy()); e.step(x0,x1,c,~st)
print('고를 확률 차이 최대 (numpy - PyTorch): %.2e'%w)
for m in REAL:
    xs,zs=load(m)
    for how in('local','anneal','rl'):
        t=time.time(); sw,i=ps.plan_robust(xs,zs,dict(P,flat_robust_search=how)); r=i['robust']; print(m,how,'→',r['search'],r['search_error'],'J',r['J'],'쓸기',len(sw),'계획',r['iters'],'%.1fs'%(time.time()-t),flush=True)
print('end',datetime.datetime.now().isoformat())
