"""2차 평탄화를 메서드 단위로 가상 실행: 실제 scraper_pick·surface_probe·drag_probe 코드 + 가짜 로봇 + 가상 시계. ROS 통신 없음.
사용: vsim.py <코드 폴더> <윗면 로그 폴더> <이름>"""
import sys,os,types,math,json,time as RT,tempfile,contextlib,io,collections
code,surf,name=sys.argv[1:4]; sys.path.insert(0,code)
import yaml
from datetime import datetime as DT, timedelta, timezone
NEW=os.path.exists(code+'/paving_flatten/tool_frame.py'); FL=[]
sys.path.append('/home/yg-gulbi/ws_cobot_pjt/C_1_project/flatten_v2/ws_cobot1/src/paving_flatten')
if NEW: from paving_flatten import tool_frame as TF
else:
    import importlib.util as iu; _s=iu.spec_from_file_location('tfx','/home/yg-gulbi/ws_cobot_pjt/C_1_project/flatten_v2/ws_cobot1/src/paving_flatten/paving_flatten/tool_frame.py'); TF=iu.module_from_spec(_s); _s.loader.exec_module(TF)
OUT=(lambda q:TF.tcp_from_tip(q,-4.7)) if NEW else list
def IN(q):
    q=[float(v) for v in q]; FL.append(TF.tcp_from_tip(q,280. if NEW else 275.3)); return TF.tip_from_tcp(q,-4.7) if NEW else q
CK=[0.0]; BASE=DT(2099,1,1,tzinfo=timezone.utc)
VT=types.SimpleNamespace(monotonic=lambda:CK[0],time=RT.time,strftime=RT.strftime,sleep=lambda s:CK.__setitem__(0,CK[0]+s))
class VD:
    @staticmethod
    def now(tz=None): return BASE+timedelta(seconds=CK[0])
from paving_flatten import scraper_pick as sp, surface_probe as su, drag_probe as dp, run_log, robot, core, flatten_steps as fs
from paving_flatten.surface_report import analyze
from paving_flatten.sweep_model import grid,simulate,WALL_X
run_log.datetime=VD; run_log._git=lambda *a:''
rows=analyze(surf)['rows']; G=grid([q['x'] for q in rows],[q['z'] for q in rows])
H=lambda x:G[min(max(int(round(x))-WALL_X[0],0),len(G)-1)]
pos=[572.2,-220.0,77.5,171.8,179.02,82.32]; seg=None; mode='scr'; cat=collections.Counter(); log=[]
def prof(D,v,a):
    if D<=0: return 0,lambda t:1.
    ta=v/a; da=v*v/a
    if da>D: ta=math.sqrt(D/a); v=a*ta; T=2*ta
    else: T=2*ta+(D-da)/v
    def s(t):
        if t>=T: return 1.
        if t<ta: return .5*a*t*t/D
        if t>T-ta: return 1-.5*a*(T-t)**2/D
        return (.5*a*ta*ta+v*(t-ta))/D
    return T,s
def now_pose():
    if seg is None: return list(pos)
    p0,p1,t0,T,s,_=seg; k=s(CK[0]-t0); return [a+(b-a)*k for a,b in zip(p0,p1)]
def end(stop=False):
    global seg
    if seg is None: return
    p0,p1,t0,T,s,v=seg
    pos[:]=now_pose(); el=min(CK[0]-t0,T)
    k=('재기 하강' if mode=='surf' and v<=1 else '쓸기' if mode=='drag' and v==10 and abs(p1[0]-p0[0])>1 else '꽂기' if mode=='drag' and v<=2 else '공중·이동')
    cat[mode,k]+=el
    if k=='쓸기' and not stop: simulate(G,[dict(x0=p0[0],x1=p1[0],cut=p1[2]-1.,cap=None)],sum(G)/len(G),fill_eff=1.)
    seg=None
def start(p,v,a):
    global seg
    end(); p=list(p); D=math.dist(pos[:3],p[:3]); ang=max(abs(x-y) for x,y in zip(pos[3:],p[3:]))
    T,s=prof(D,v,a)
    if ang>.5: T=max(T,ang/30+.5)
    if pos[0]>621 and p[2]>60 and pos[2]<60: raise RuntimeError('먼 쪽에서 높이 올림')
    if abs(p[0]-pos[0])>1 and pos[2]<H(pos[0]) and v>10: log.append(f'!! 모래 속 빠른 이동 {pos[:3]}->{p[:3]}')
    if v>20 and abs(p[0]-pos[0])>1:
        lo=int(min(p[0],pos[0])); hi=int(max(p[0],pos[0])); z=min(p[2],pos[2])
        if z<100 and 355<=lo and max(H(x) for x in range(lo,hi+1))>z: log.append(f'!! 빠른 수평 이동이 모래보다 낮음 z {z:.1f}')
    seg=(list(pos),p,CK[0],T,s,v)
def moving():
    if seg and CK[0]-seg[2]>=seg[3]: end()
    return seg is not None
class Sim:
    last_joint=[0.]*18
    def __init__(s,*a): pass
    def wait(s,*a): return []
    def check_tool_tcp(s,*a): return None
    def read(s,timeout=None):
        CK[0]+=.011; p=now_pose(); f=[0.]*6
        if mode=='surf' and p[2]<H(p[0]): f[2]=3*(H(p[0])-p[2])
        return OUT(p),f
    def get_pose(s): return s.read()[0]
    def move_line(s,p,v,a,wait=True):
        CK[0]+=.02; start(IN(p),v,a)
        while wait and s.is_moving(): pass
        return True
    def is_moving(s): CK[0]+=.004; return moving()
    def stop(s,m=2): CK[0]+=.05; end(True); return True
    def close(s): pass
    def _call(s,*a): q=OUT(now_pose()); return types.SimpleNamespace(data=types.SimpleNamespace(actual_tcp_position=q,actual_flange_position=TF.tcp_from_tip(q,280.)))
robot.RealRobot=Sim
class Node:
    def __init__(s,*a,**k): s.o=OV
    def declare_parameter(s,k,v):
        x=s.o.get(k,v); return types.SimpleNamespace(value=type(v)(x) if isinstance(v,(float,int,bool)) else x)
    def get_logger(s): return types.SimpleNamespace(info=lambda m:None,warning=lambda m:None,error=lambda m:None)
    def destroy_node(s): pass
    def create_client(s,*a): return types.SimpleNamespace(wait_for_service=lambda timeout_sec:True,call_async=lambda q:types.SimpleNamespace(done=lambda:True,result=lambda:Sim()._call()))
OV={}; import rclpy.node as _rn; _rn.Node=Node
R=types.SimpleNamespace(init=lambda **k:None,create_node=Node,ok=lambda:False,shutdown=lambda:None,try_shutdown=lambda:None,spin_until_future_complete=lambda *a,**k:None)
for m in (sp,su,dp):
    m.time=VT; m.rclpy=R
    if hasattr(m,'Node'): m.Node=Node
sel=dict(tcp='GripperDA_v1',tool='Tool Weight',mode=1)
def movel(p,vel,acc,ref,mod):
    start(IN(p),vel,acc)
    while moving(): CK[0]+=.01
    return 0
NSET=[0]
def put(k):
    def f(v,*a): NSET[0]+=1; CK[0]+=.03; sel[k]=v; return 0
    return f
class D(types.ModuleType):
    def __getattr__(s,n):
        if n.startswith('_ros2_'): return types.SimpleNamespace(wait_for_service=lambda timeout_sec:True)
        raise AttributeError(n)
d=D('DSR_ROBOT2');  d.__dict__.update(movel=movel,wait=VT.sleep,get_current_posx=lambda *a:(OUT(now_pose()),0),check_motion=lambda:int(moving()),
  set_digital_output=lambda n,v:0,set_tcp=put('tcp'),set_tool=put('tool'),get_tcp=lambda:sel['tcp'],get_tool=lambda:sel['tool'],set_robot_mode=put('mode'),
  get_robot_mode=lambda:sel['mode'],add_tcp=lambda *a:0,del_tcp=lambda *a:0,add_tool=lambda *a:0,del_tool=lambda *a:0,DR_BASE=0,DR_MV_MOD_ABS=0)
c=types.ModuleType('DR_common2'); c.posx=list; sys.modules.update(DSR_ROBOT2=d,DR_common2=c)
class Popen:
    def __init__(s,cmd):
        global OV,mode
        OV={a.split(':=',1)[0]:yaml.safe_load(a.split(':=',1)[1]) for a in cmd if ':=' in a}; n=cmd[3]; mode='surf' if n=='surface_probe' else 'drag'
        t=CK[0]; CK[0]+=1.; s.rc=0
        try: {'surf':su,'drag':dp}[mode].main()
        except SystemExit as e: s.rc=e.code or 0
        node_t.append((n,CK[0]-t)); cat[mode,'합']+=CK[0]-t; mode='scr'
    def wait(s,timeout=None): return s.rc
    def kill(s): pass
node_t=[]; sp.subprocess=types.SimpleNamespace(Popen=Popen,TimeoutExpired=TimeoutError)
NM={'register','to_pick_open','pick_up','measure','to_far_end','back_to_start','put_back','select','restore'}; st={}; meth=[]
def pf(fr,ev,arg):
    if ev in('call','return') and fr.f_code.co_name in NM and fr.f_code.co_filename.endswith('scraper_pick.py'):
        if ev=='call': st[id(fr)]=CK[0]
        else: meth.append((fr.f_code.co_name,st.pop(id(fr),CK[0]),CK[0]))
mp=fs.make_plan
def make_plan(a,b):
    sys.setprofile(None); t=RT.time(); r=mp(a,b); e=RT.time()-t; meth.append(('make_plan',CK[0],CK[0]+e)); CK[0]+=e; nsw.append(len(r['sweeps'])); sys.setprofile(pf); return r
nsw=[]; fs.make_plan=make_plan
tmp=tempfile.mkdtemp(); OV=dict(action='flatten',interactive=False,log_root=tmp,flat_robust_search=os.environ['HOW']); sys.argv=['scraper_pick']
buf=io.StringIO(); sys.setprofile(pf)
with contextlib.redirect_stdout(buf): sp.main()
sys.setprofile(None)
for x in sorted(os.listdir(tmp)):
    if x.endswith('s04_surf'): q=json.load(open(f'{tmp}/{x}/summary.json'))['points']; print('  측정',len(q),'점, 다시 잼',[(v['x'],round(v['z_contact'],1)) for v in q if v.get('again')],'높이',[round(v['z_contact'] or 0,1) for v in q])
ds=[x for x in os.listdir(tmp) if x.endswith('_scr_flatten')]; run=json.load(open(f'{tmp}/{ds[0]}/run.json')); f=run.get('flatten',{})
print(f"=== {name}: 결과 {run['result']}, 전체 {CK[0]/60:.1f}분, 쓸기 {nsw}, σ {f.get('before',{}).get('sd',0):.2f} → {(f.get('after') or {}).get('sd',0):.2f}")
top=[m for m in meth if m[0]!='select' or not any(o[0] in('pick_up','put_back','restore') and o[1]<=m[1] and m[2]<=o[2] for o in meth)]
for n,a,b in sorted(top,key=lambda m:m[1]): print(f'  {n:14s} {b-a:7.1f} s')
print('  가상 모래 실제 σ(365~650)',round((lambda v:(sum((b-sum(v)/len(v))**2 for b in v)/len(v))**.5)(G[10:296]),2)); print('  명령',(f.get('after') or {}).get('z'))
print('  하위 노드',[(n,round(t,1)) for n,t in node_t]); print('  내역',{f'{a} {b}':round(v,1) for (a,b),v in sorted(cat.items())}); print('  경고',sorted(set(log)) or '없음')

if NEW: assert sel==dict(tcp='GripperDA_v1',tool='Tool Weight',mode=1); print('  전환 호출 수',NSET[0])
json.dump(FL,open('/tmp/claude-1000/s/501610592605/scratchpad/fl_'+name+'.json','w'))
print('  계획 방법',run['flatten']['plan']['robust']['search'],repr(run['flatten']['plan']['robust']['search_error']),[l for l in open(f'{tmp}/{ds[0]}/events.log') if '쓸기 계획 방법' in l])
