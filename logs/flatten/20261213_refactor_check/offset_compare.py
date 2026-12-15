"""offset_report: f3db587(커밋본) vs 지금 — 옛 실행(ot)은 결과가 같아야 하고, robust 는 T=Tw·바꿀 값 flat_drag_mm 이어야 함 (2026-12-13)."""
import importlib.util, json, os, shutil, sys, tempfile, time
from datetime import datetime
H = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(H, '..'))
LOG = open(os.path.join(H, 'offset_compare.log'), 'a', encoding='utf-8')
def log(m):
    LOG.write(f"{datetime.now().isoformat(timespec='seconds')} {m}\n"); print(m)
s = importlib.util.spec_from_file_location('off_old', os.path.join(H, 'offset_report_f3db587.py')); old = importlib.util.module_from_spec(s); s.loader.exec_module(old)
from paving_flatten import offset_report as new
t0 = time.time(); log('start')
KEYS = ['T', 'recommend', 'final', 'sd_before', 'sd_after', 'mean_before', 'mean_after', 'reasons', 'strokes', 'direct', 'model']
bad = 0
runs = [n for n in sorted(os.listdir(ROOT)) if n.endswith('_scr_flatten')]
for scr in runs:
    r = new.find_run(ROOT, scr)
    if not r or r['scr'].rsplit('/', 1)[-1] != scr:
        continue
    res = {}
    for name, mod in (('old', old), ('new', new)):
        tmp = tempfile.mkdtemp(); a = os.path.join(tmp, 'after'); shutil.copytree(r['after'], a)
        rc = mod.main(['--root', ROOT, '--scr', os.path.join(ROOT, scr), '--before', r['before'], '--drag', r['drag'], '--after', a, '--no-history'])
        res[name] = json.load(open(os.path.join(a, 'offset_report.json'))) if rc == 0 else None
        shutil.rmtree(tmp)
    o, n = res['old'], res['new']
    if o is None or n is None:
        log(f'{scr}: rc 실패 old={o is not None} new={n is not None}'); continue
    diff = [k for k in KEYS if o[k] != n[k]]
    bad += bool(diff)
    log(f"{scr}: planner {n['planner']} knob {n['knob']} 같음 {len(KEYS) - len(diff)}/{len(KEYS)} {diff}")
# robust 경로: 마지막으로 쓴 실행에 plan.planner=robust 를 넣은 run.json 으로
scr = [x for x in runs if new.find_run(ROOT, x) and new.find_run(ROOT, x)['scr'].endswith(x)][-1]
r = new.find_run(ROOT, scr)
tmp = tempfile.mkdtemp(); a = os.path.join(tmp, 'after'); shutil.copytree(r['after'], a); sd = os.path.join(tmp, 'scr'); os.mkdir(sd)
xs, zb, _, Tp = new.surf(r['before']); Tw = new.wall_mean(xs, zb)
json.dump(dict(config=dict(flat_drag_mm=1.5), flatten=dict(plan=dict(planner='robust', T=round(Tw, 3)))), open(os.path.join(sd, 'run.json'), 'w'))
new.main(['--root', ROOT, '--scr', sd, '--before', r['before'], '--drag', r['drag'], '--after', a, '--no-history'])
n = json.load(open(os.path.join(a, 'offset_report.json')))
ok = n['planner'] == 'robust' and n['knob'] == 'flat_drag_mm' and n['current'] == 1.5 and abs(n['T'] - round(Tw, 3)) < 1e-9 and 'flat_plan_dz' not in n['reasons'][-2] + n['reasons'][-1]
log(f"robust 경로 ({scr} 자료): T 점 {Tp:.3f} → Tw {n['T']}, knob {n['knob']}, 지금 {n['current']}, 권장 {n['recommend']}, 판정 {'OK' if ok else 'FAIL'}")
shutil.rmtree(tmp)
log(f'end ot 다른 실행 {bad}, robust {"OK" if ok else "FAIL"}, {time.time() - t0:.1f}s')
