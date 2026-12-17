"""IT-PF-01: 같은 실측 지도에서 flat 브랜치 계획(날끝 z, 바닥 6.2) == main 정밀 모드 계획(GripperDA_v1 z = 날끝 − 4.70, 바닥 1.50).

사용: python3 -I it_pf_01_plan_equivalence.py <flat 브랜치 paving_flatten 패키지 폴더> <main paving_scraper 패키지 폴더> <s04_surf 폴더...>
  flat 브랜치 폴더는 git show 2ce046e:ws_cobot1/src/paving_flatten/... 로 꺼낸 것 (12-17 밤 scratchpad/ref_flat/paving_flatten).
합격: 쓸기 수·x0·x1 같음, 날 z 차이 4.70 ± 0.01, J 차이 ≤ 0.01.
"""
import json
import os
import sys
import time

TIP_D = 4.70
branch_pkg, main_pkg, dirs = sys.argv[1], sys.argv[2], sys.argv[3:]
sys.path[:0] = [branch_pkg, main_pkg]
from paving_flatten import flatten_steps as bfs   # noqa: E402
from paving_flatten.params import PARAMS as BP    # noqa: E402
from paving_scraper import flat_plan as fp        # noqa: E402
from paving_scraper.flat_precise import PRECISE_PARAMS as P   # noqa: E402

c_main = fp.flat_config(P["prec_floor_z"], start_dz=P["prec_entry_dz"], flat_planner=P["prec_planner"],
                        flat_robust_iters=int(P["prec_robust_iters"]), flat_robust_search=P["prec_search"],
                        flat_anneal_iters=int(P["prec_anneal_iters"]), flat_anneal_max_s=float(P["prec_anneal_max_s"]), flat_poll=None)
rows, ok_all = [], True
for d in dirs:
    pts = json.load(open(os.path.join(d, "summary.json")))["points"]
    t0 = time.monotonic()
    pb = bfs.make_plan(d, dict(BP))
    t1 = time.monotonic()
    tcp = [dict(x=q["x"], z_contact=None if q.get("z_contact") is None else q["z_contact"] - TIP_D,
                stop_reason=q.get("stop_reason")) for q in pts]
    pm = fp.make_plan(tcp, c_main)
    t2 = time.monotonic()
    sb, sm = pb["sweeps"], pm["sweeps"]
    jb, jm = pb["info"]["robust"]["J"], pm["info"]["robust"]["J"]
    same_n = len(sb) == len(sm)
    same_x = same_n and all(a["x0"] == b["x0"] and a["x1"] == b["x1"] for a, b in zip(sb, sm))
    dz = [round(a["z"] - b["z"], 4) for a, b in zip(sb, sm)]
    ok = same_x and all(abs(v - TIP_D) <= 0.01 for v in dz) and abs(jb - jm) <= 0.01
    ok_all &= ok
    r = dict(map=os.path.basename(d), n_branch=len(sb), n_main=len(sm), same_x=same_x, dz_min=min(dz) if dz else None,
             dz_max=max(dz) if dz else None, J_branch=jb, J_main=jm, iters_branch=pb["info"]["robust"]["iters"],
             iters_main=pm["info"]["robust"]["iters"], start_main=pm["info"]["robust"]["start"],
             search_err=pm["info"]["robust"]["search_error"], T_branch=round(pb["T_plan"], 3), T_main=round(pm["T_plan"], 3),
             s_branch=round(t1 - t0, 1), s_main=round(t2 - t1, 1), ok=ok,
             sweeps_branch=[(s["x0"], s["x1"], s["z"]) for s in sb], sweeps_main=[(s["x0"], s["x1"], s["z"]) for s in sm])
    rows.append(r)
    print(f"{r['map']}: 쓸기 {len(sb)}/{len(sm)} x같음 {same_x} dz {r['dz_min']}~{r['dz_max']} J {jb}/{jm} "
          f"반복 {r['iters_branch']}/{r['iters_main']} {r['s_branch']}s/{r['s_main']}s → {'합격' if ok else '불합격'}", flush=True)
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "it_pf_01_result.json")
json.dump(dict(test="IT-PF-01", tip_d=TIP_D, main_floor=P["prec_floor_z"], ok=ok_all, rows=rows), open(out, "w"), ensure_ascii=False, indent=1)
print(f"IT-PF-01 {'합격' if ok_all else '불합격'} → {out}")
