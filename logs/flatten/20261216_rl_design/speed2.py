from rl import *
Y=expand('smoke/a.npz',Net())[1]
for d,nb in((96,4),(64,3)):
    net=Net(d=d,nb=nb)
    for th in(8,12):
        torch.set_num_threads(th)
        for bs in(128,256,512,1024):
            x=torch.randn(bs,4,305); y=Y[torch.randint(len(Y),(bs,))]; k=max(4,4096//bs); t=time.time()
            with torch.inference_mode(): [net.act(x) for _ in range(k)]
            a=k*bs/(time.time()-t); t=time.time()
            for _ in range(k): q,H,v=net.logp(x,y); (q.mean()+H.mean()+v.mean()).backward()
            print('d',d,'층',nb,'스레드',th,'묶음',bs,'고르기 %.0f, 학습 %.0f'%(a,k*bs/(time.time()-t)),flush=True)
