"""정리 뒤 flatten_steps.make_plan 결과를 정리 전(before.json)과 비교 (2026-12-13)."""
import json, os, sys
from paving_flatten.params import PARAMS
from paving_flatten.flatten_steps import make_plan
from baseline_old import DIRS, LOGS

b = json.load(open('before.json', encoding='utf-8'))
bad = 0
for planner in ('robust', 'ot', 'greedy'):
    for n in DIRS:
        k = f'{planner}/{n}'
        pl = make_plan(os.path.join(LOGS, n), dict(PARAMS, flat_planner=planner))
        new = dict(T=round(pl['T'], 3), T_plan=round(pl['T_plan'], 3), drag_args=pl['drag_args'], predict={k: v for k, v in pl['predict'].items() if k != 'ens'})   # ens: 2026-12-13 추가 (12가지 가정 범위), before.json 에 없음
        same = new == b[k]
        bad += not same
        print(k, 'same' if same else 'DIFF')
print('diff', bad, '/', len(b))
sys.exit(1 if bad else 0)
