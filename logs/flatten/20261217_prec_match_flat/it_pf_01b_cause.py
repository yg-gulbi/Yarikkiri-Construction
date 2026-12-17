"""IT-PF-01 불합격(쓸기 x 가 다름) 원인 가르기. it_pf_01_result.json 의 flat 브랜치 계획을 기준으로 씀.

(A) 같은 숫자: main 계획기에 브랜치와 똑같은 날끝 z·바닥 6.2 를 넣음 → 브랜치 계획과 x0·x1·z·J 가 완전히 같으면 계획 로직이 같음.
(B) 끝자리만 다른 숫자: 브랜치 계획기 자신에 z → (z − 4.70) + 4.70 (부동소수 왕복, 값은 1e-15 수준만 다름) 을 넣음
    → 브랜치 자신의 계획이 바뀌면, 담금질이 입력 끝자리에 민감해서 좌표만 옮겨도 다른 (비슷한 J 의) 계획이 나오는 것.
사용: python3 -I it_pf_01b_cause.py <브랜치 paving_flatten 폴더> <main paving_scraper 폴더> <임시 폴더> <s04_surf 폴더...>
"""
import json
import os
import shutil
import sys
import time

branch_pkg, main_pkg, tmp, dirs = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
sys.path[:0] = [branch_pkg, main_pkg]
from paving_flatten import flatten_steps as bfs   # noqa: E402
from paving_flatten.params import PARAMS as BP    # noqa: E402
from paving_scraper import flat_plan as fp        # noqa: E402
from paving_scraper.flat_precise import PRECISE_PARAMS as P   # noqa: E402

here = os.path.dirname(os.path.abspath(__file__))
# 지도 7개를 동시에 돌리므로 시간 제한(60 s)에 걸려 반복이 덜 끝나지 않게 늘림. 120만 번을 다 돌면 결과는 시간 제한과 무관 (반복 수로 확인).
MAX_S = 600.0
ref = {r["map"]: r for r in json.load(open(os.path.join(here, "it_pf_01_result.json")))["rows"]}
c_same = fp.flat_config(6.2, start_dz=P["prec_entry_dz"], flat_planner=P["prec_planner"],
                        flat_robust_iters=int(P["prec_robust_iters"]), flat_robust_search=P["prec_search"],
                        flat_anneal_iters=int(P["prec_anneal_iters"]), flat_anneal_max_s=MAX_S, flat_poll=None)


def key(sw):
    return [(s[0], s[1], round(s[2], 6)) for s in sw]


rows = []
for d in dirs:
    m = os.path.basename(d)
    rb = ref[m]
    base = key(rb["sweeps_branch"])
    pts = json.load(open(os.path.join(d, "summary.json")))["points"]
    # (A) main 계획기, 같은 숫자
    t0 = time.monotonic()
    pa = fp.make_plan([dict(x=q["x"], z_contact=q.get("z_contact"), stop_reason=q.get("stop_reason")) for q in pts], c_same)
    sa = key([(s["x0"], s["x1"], s["z"]) for s in pa["sweeps"]])
    ja, ia = pa["info"]["robust"]["J"], pa["info"]["robust"]["iters"]
    t1 = time.monotonic()
    # (B) 브랜치 계획기, 끝자리만 다른 숫자
    td = os.path.join(tmp, m)
    os.makedirs(td, exist_ok=True)
    shutil.copy(os.path.join(d, "run.json"), td)
    summ = json.load(open(os.path.join(d, "summary.json")))
    changed = 0
    for q in summ["points"]:
        if q.get("z_contact") is not None:
            z2 = (q["z_contact"] - 4.70) + 4.70
            changed += z2 != q["z_contact"]
            q["z_contact"] = z2
    json.dump(summ, open(os.path.join(td, "summary.json"), "w"))
    pb = bfs.make_plan(td, dict(BP, flat_anneal_max_s=MAX_S))
    sb = key([(s["x0"], s["x1"], s["z"]) for s in pb["sweeps"]])
    jb, ib = pb["info"]["robust"]["J"], pb["info"]["robust"]["iters"]
    t2 = time.monotonic()
    r = dict(map=m, J_branch=rb["J_branch"], J_main_shift=rb["J_main"],
             A_same=sa == base, A_J=ja, A_iters=ia, A_s=round(t1 - t0, 1),
             B_changed_z=changed, B_same=sb == base, B_J=jb, B_iters=ib, B_n=len(sb), B_s=round(t2 - t1, 1))
    rows.append(r)
    print(f"{m}: (A) 같은 숫자 → main 계획 {'완전히 같음' if r['A_same'] else '다름'} J {ja} (브랜치 {rb['J_branch']}, 반복 {ia}) | "
          f"(B) 끝자리 바뀐 z {changed}/{len(pts)}개 → 브랜치 자신의 계획 {'같음' if r['B_same'] else '바뀜'} J {jb} 쓸기 {len(sb)}번 (반복 {ib})", flush=True)
out = os.path.join(here, "it_pf_01b_" + "_".join(r["map"][:15] for r in rows) + ".json")
json.dump(dict(test="IT-PF-01b", rows=rows), open(out, "w"), ensure_ascii=False, indent=1)
print(f"→ {out}")
