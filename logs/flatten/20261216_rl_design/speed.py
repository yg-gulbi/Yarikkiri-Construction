from rl import *
net=Net(); print('파라미터',sum(p.numel() for p in net.parameters()))
d=np.load('smoke/a.npz'); X,Y,G=expand('smoke/a.npz',net); p,n=d['p'],d['n']; x0,x1,c,_=dec(Y[:1].numpy()); print('첫 액션',p[0,0],x0,x1,c); x,y=flip(*flip(X[:500].float(),Y[:500],net),net); print('뒤집기 두 번 같음',bool((y==Y[:500]).all()))
x=torch.randn(2048,4,305); y=Y[torch.randint(len(Y),(2048,))]
for th in(4,8,12,16):
    torch.set_num_threads(th); t=time.time()
    with torch.inference_mode(): [net.act(x) for _ in range(6)]
    a=6*2048/(time.time()-t); t=time.time()
    for _ in range(6): q,H,v=net.logp(x,y); (q.mean()+H.mean()+v.mean()).backward()
    print('스레드',th,'고르기 %.0f/초, 학습 %.0f/초'%(a,6*2048/(time.time()-t)))
