import sys,time,shlex,tempfile,builtins,io,contextlib
R='/home/yg-gulbi/ws_cobot_pjt/C_1_project/ws_cobot_pjt/'; sys.path[:0]=[R+'ws_cobot1/src/paving_flatten',R+'ws_cobot1/src/paving_flatten/test']
from paving_flatten import plan_roller as Q; from paving_flatten.params import PARAMS
c=dict(PARAMS,start_y=-118.5); L=R+'logs/flatten/'
lanes,pts=Q.load(L+'20261215_212649_s05_roll',L+'20261215_213312_s04_surf',c); pts=[q for q in pts if q[0]!=654]
orig=Q.refine_x
for n in(300,1000,2000):
    Q.refine_x=lambda *a,**k:orig(*a,iters=n); t=time.time(); pl=Q.plan(lanes,pts,c); print(n,f'{time.time()-t:.0f}s',pl['predict'],pl['info']['x'],flush=True)
    if n==1000: keep=pl
pl=keep; Q.plot(pl,L+'20261216_integrate/replan.png'); print('\n'.join(Q.lines(pl)))
a=Q.drag_args(pl,dict(c,start_z=pl['start_z'])); print(a)
import test_drag_y as t; from paving_flatten import robot as rb, tool_frame as tf, drag_probe as dp
rb.RealRobot=t.Fake; tf.check_robot=lambda *a:(None,{}); dp.time.sleep=lambda s:None; code=0
with contextlib.redirect_stdout(io.StringIO()) as o:
    try: dp.main(['x','--ros-args',*shlex.split(a),'-p','tare_s:=0.001','-p','force_max_n:=30.0','-p','log_root:='+tempfile.mkdtemp()])
    except SystemExit as e: code=e.code
mv=t.moves(t.Fake.last); print('가짜 로봇 종료',code,'이동',len(mv),'최저 z',round(min(b[2] for _,b in mv),2))
