from rl import *
torch.set_num_threads(12); net=Net(); bc(net,['smoke/a.npz'],.4,val='smoke/v.npz'); report(net,64,'모방만'); ppo(net,1.0,B=512,T=8,every=.45,out='smoke/p.pt')
