"""정리 전 scraper_pick 계획 경로(409~488줄)를 그대로 옮겨 실측 로그의 계획 결과를 저장 (정리 전후 비교용, 2026-12-13)."""
import json, os, sys
from paving_flatten.scraper_pick import PARAMS
from paving_flatten.surface_report import analyze
from paving_flatten.plan_sweep import build_sweeps, grid, simulate, WALL_X

LOGS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIRS = ['20261213_155043_s04_surf', '20261213_161536_s04_surf', '20261213_113131_s04_surf', '20261213_113721_s04_surf', '20261212_172924_s04_surf']


def old(d, p):
    h = analyze(d)["T"]
    depths, sx, ln, lb = [], [], [], []
    a_ = analyze(d)
    sw_, info = build_sweeps([r_["x"] for r_ in a_["rows"]], [r_["z"] for r_ in a_["rows"]], h, p)
    for s_ in sw_:
        depths.append(round(p["start_z"] - s_["z"], 3)); sx.append(s_["x0"]); ln.append(round(s_["x0"] - s_["x1"], 1)); lb.append(s_["label"])
    xs_ = [r_["x"] for r_ in a_["rows"]]
    g_ = grid(xs_, [r_["z"] for r_ in a_["rows"]])
    h_ = info.get("T_plan") or h
    lost_ = simulate(g_, sw_, h_)
    pz_ = [round(max(p["floor_z"] + 1.0, g_[int(round(x_)) - WALL_X[0]]), 2) for x_ in xs_]
    pm_ = sum(pz_) / len(pz_)
    psd_ = (sum((v - pm_) ** 2 for v in pz_) / len(pz_)) ** 0.5
    args = (f'-p floor_z:={p["floor_z"]} -p floor_margin:={p["floor_margin"]} -p length_mm:={max(abs(v) for v in ln):.1f} '
            f'-p max_depth_mm:={max(depths) + 0.01:.2f} -p depths:="{depths}" -p starts_x:="{sx}" -p lengths:="{ln}" '
            f'-p test_id:=EXP-F06-FLAT -p pause_between:=false -p x_end_min:=355.0 -p skip_mm:=10.0 '
            f'-p labels:="[{", ".join(lb)}]"')
    return dict(T=round(h, 3), T_plan=round(h_, 3), drag_args=args, predict=dict(z=pz_, sd=round(psd_, 2), lost=round(lost_, 1)))


if __name__ == '__main__':
    out = {}
    for planner in ('robust', 'ot', 'greedy'):
        for n in DIRS:
            out[f'{planner}/{n}'] = old(os.path.join(LOGS, n), dict(PARAMS, flat_planner=planner))
    json.dump(out, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(len(out), 'saved')
