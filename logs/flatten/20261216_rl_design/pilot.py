"""1단계 시험: 모방 → PPO. 실측 지도는 시험에만"""
from rl import *
import subprocess
torch.set_num_threads(int(os.environ.get('TH','12'))); print('start',datetime.datetime.now().isoformat(),sys.argv[1:],'토치 스레드',torch.get_num_threads(),flush=True)
torch.manual_seed(0); net=Net(d=64,nb=3); print('파라미터',sum(p.numel() for p in net.parameters()),flush=True)
bc(net,sys.argv[1].split(','),float(sys.argv[2]),val=sys.argv[3]); torch.save(net.state_dict(),'bc.pt'); report(net,tag='모방만')
ppo(net,float(sys.argv[4]),out='ppo.pt'); net.load_state_dict(torch.load('ppo.pt')); b,p=report(net,1024,tag='PPO 가장 좋은 것')
for i,(m,f) in enumerate((m,f) for m in REAL for f in(0,1)): print(m,f,'J %.3f (Python %.3f) 쓸기 %d'%(b[i],pyJ(m,f,p[i]),len(p[i])),p[i],flush=True)
print('end',datetime.datetime.now().isoformat())
