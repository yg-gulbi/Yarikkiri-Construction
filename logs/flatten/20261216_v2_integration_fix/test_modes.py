import sys,json,os,pytest
sys.path.insert(0,'/home/yg-gulbi/ws_cobot_pjt/C_1_project/flatten_v2/ws_cobot1/src/paving_flatten/test')
import test_flatten_result as T
from paving_flatten import tool_frame as tf, scraper_pick as sp
from paving_flatten.params import PARAMS
def go(mp,tmp,rcs,**over):
    for k,v in over.items(): mp.setitem(PARAMS,k,v)
    real=os.listdir
    mp.setattr(T.os,'listdir',lambda d:[('x_scr_flatten' if 0 else x) for x in real(d)])
    class It(list): pass
    try: rec,run=T.run_pick(mp,tmp,rcs)
    except IndexError:
        d=[x for x in real(tmp) if '_scr_' in x][0]; run=json.load(open(tmp/d/'run.json')); rec=None
    return rec,run
class Raise:
    def __init__(s,seq): s.q=list(seq)
    def __iter__(s): return s
    def __next__(s):
        v=s.q.pop(0)
        if v=='^C': raise KeyboardInterrupt
        return v
@pytest.mark.parametrize('rcs',[['^C',0],[0,'^C',0],[0,0,'^C',0]])
def test_ctrl_c_returns(monkeypatch,tmp_path,rcs):
    rec,run=go(monkeypatch,tmp_path,Raise(rcs))
    assert run['result']=='user_stop_returned'
    mv=[m[1:] for m in rec if m[0]=='move']; tips=[tf.tip_from_tcp(m,-4.7) for m in mv]
    low=min(range(len(tips)),key=lambda i:0 if i==len(tips)-3 else 1)
    assert any(abs(t[0]-572.2)<.01 and abs(t[1]+220)<.01 and abs(t[2]-7.5)<.01 for t in tips[-4:]), tips[-4:]
    assert rec[-3][0]!='run'
@pytest.mark.parametrize('mode',['test','return'])
@pytest.mark.parametrize('tool,d,xyz',[('scraper',-4.7,(572.2,-220,7.5)),('roller',35.3,(508.2,-201,8.0))])
def test_modes(monkeypatch,tmp_path,mode,tool,d,xyz):
    sent=[]; o=tf.tcp_from_tip
    monkeypatch.setattr(tf,'tcp_from_tip',lambda p,dd:(sent.append((list(p),dd)),o(p,dd))[1])
    rec,run=go(monkeypatch,tmp_path,[],mode=mode,tool=tool)
    assert run['result']=='ok'
    m=[p for p,dd in sent if abs(dd-d)<1e-6]
    assert any(all(abs(a-b)<.01 for a,b in zip(p,xyz)) for p in m)
def test_tcp_length_wrong(monkeypatch,tmp_path):
    monkeypatch.setattr(T.tf,'FIXED_TCP_Z',280.0)
    o=tf.check_pair
    monkeypatch.setattr(tf,'check_pair',lambda pair,info:o((tf.tip_from_tcp(pair[1],281.),pair[1]),info))
    rec,run=go(monkeypatch,tmp_path,[]); assert 'GripperDA_v1' in run['result'] and rec==[]
