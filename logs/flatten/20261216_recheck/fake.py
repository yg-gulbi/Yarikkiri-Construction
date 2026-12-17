"""다시 재기 흐름 확인. rclpy 노드·로봇을 모두 가짜로 바꿔 ROS 통신 없음"""
import sys,types,datetime,tempfile,json,glob
from unittest import mock
import paving_flatten.surface_probe as sp, paving_flatten.tool_frame as tf, paving_flatten.robot as rb
print('start',datetime.datetime.now().isoformat())
XS=[420.,410.,400.,390.]; SAND={420.:13.5,410.:13.6,400.:13.5,390.:13.8}; out=tempfile.mkdtemp()
class Node:
    def __init__(s,n): pass
    def declare_parameter(s,k,d): return types.SimpleNamespace(value={'xs':XS,'log_root':out}.get(k,d))
    def destroy_node(s): pass
class Fake:
    def __init__(s,*a): s.p=[420.,-118.5,26.2,0.,0.,0.]; s.to=None; s.n={}; s.last_joint=None; s.k=0
    def wait(s): return []
    def check_fixed(s): return None,{}
    def get_pose(s): return list(s.p)
    def move_line(s,q,v,a,wait=True):
        if wait: s.p=list(q); s.to=None
        else: s.to=list(q); s.step=.02*(10 if v>5 else 1); s.n[q[0]]=s.n.get(q[0],0)+(v<5)
        return True
    def is_moving(s): return s.to is not None
    def stop(s,m): s.to=None; return True
    def close(s): pass
    def read(s,t=None):
        if s.to:
            s.p[2]-=s.step
            if s.p[2]<=s.to[2]: s.p[2]=s.to[2]; s.to=None
        x,z=s.p[0],s.p[2]; f=max(0.,SAND[x]-z)*4
        if x==400. and s.n.get(x)==1 and 19.9<z<20.1: f+=1.5   # 첫 번째만 순간 진동
        return list(s.p),[0,0,f,0,0,0]
with mock.patch.object(sp,'Node',Node),mock.patch.object(sp.rclpy,'init'),mock.patch.object(sp.rclpy,'try_shutdown'),mock.patch.object(tf,'TipRobot',lambda r,k:r),mock.patch.object(rb,'RealRobot',Fake): sp.main([])
d=glob.glob(out+'/*_s04_surf')[0]
print([(q['x'],round(q['z_contact'],2),q.get('recheck')) for q in json.load(open(d+'/summary.json'))['points']]); print('end',datetime.datetime.now().isoformat())
