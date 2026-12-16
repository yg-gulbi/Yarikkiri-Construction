"""평탄화(action:=flatten) 단계별 계산 — 로봇 없이 시험 가능 (2026-12-13 정리: scraper_pick.py 에서 옮김).

scraper_pick 의 순서:
  1. 측정   surface_probe 27점                          → summarize_surface(d)   : 점별 z, 평균·σ
  2. 지도·T surface_report.analyze(d)                   → make_plan 안에서
  3. 계획   plan_sweep.build_sweeps (flat_planner)      → make_plan(d, p)        : 쓸기 목록, 예상(이상 모델 + 12가지 가정 범위), drag_probe 인자
  4. 승인   plan_lines / approval_lines 출력 → Enter 진행, Ctrl+C 반납 (scraper_pick)
  5. 쓸기   drag_probe 에 make_plan 의 drag_args 를 넘김 (scraper_pick)
  6. 재측정 surface_probe 27점 → compare_lines(before, after, xs)
"""
import json
import os

from paving_flatten.plan_sweep import ROBUST_ENS, build_sweeps
from paving_flatten.surface_report import analyze
from paving_flatten.sweep_model import WALL_X, grid, load_cap, simulate


def summarize_surface(d, floor_z):
    """surface_probe summary.json → 점별 z 와 평균·σ·범위.

    하한(floor_z + 1)까지 내려가도 닿지 않은 점(stop_reason floor)은 자갈이 거의 없는 곳 → 하한 값으로 넣는다(위 한계).
    그 밖에 닿은 높이를 못 찾은 점은 뺀다. (실기 113131: x 585·545 가 빈 곳인데 빼서 평균이 높게 나옴)"""
    try:
        with open(os.path.join(d, "summary.json"), encoding="utf-8") as f:
            pts = json.load(f).get("points", [])
    except (OSError, TypeError, ValueError):
        return None
    empty = floor_z + 1.0
    zz = [q.get("z_contact") if q.get("z_contact") is not None else (empty if q.get("stop_reason") == "floor" else None)
          for q in pts]
    ok = [v for v in zz if v is not None]
    if not ok:
        return {"n": 0, "z": zz}
    m = sum(ok) / len(ok)
    return {"n": len(ok), "z": zz, "mean": m, "min": min(ok), "max": max(ok),
            "sd": (sum((v - m) ** 2 for v in ok) / len(ok)) ** 0.5}


def to_drag_args(sweeps, p):
    """쓸기 목록 → drag_probe 인자 (꽂는 깊이 = start_z − 날 z, 길이 + = −X 당김).
    양 끝(flat_far_x·flat_end_x)에 있는 x 만 벽 쪽으로 flat_end_extra_mm 더 보낸다. 측정·계획의 x 는 그대로 (rl 정책이 배운 끝 x 유지)."""
    far, end, ex = p["flat_far_x"], p["flat_end_x"], p["flat_end_extra_mm"]
    go = lambda x: x + ex if x >= far else x - ex if x <= end else x  # noqa: E731
    depths = [round(p["start_z"] - s["z"], 3) for s in sweeps]
    sx = [go(s["x0"]) for s in sweeps]
    ln = [round(go(s["x0"]) - go(s["x1"]), 1) for s in sweeps]
    lb = [s["label"] for s in sweeps]
    return (f'-p floor_z:={p["floor_z"]} -p floor_margin:={p["floor_margin"]} -p length_mm:={max(abs(v) for v in ln):.1f} '
            f'-p max_depth_mm:={max(depths) + 0.01:.2f} -p depths:="{depths}" -p starts_x:="{sx}" -p lengths:="{ln}" '
            f'-p test_id:=EXP-F06-FLAT -p pause_between:=false -p x_end_min:=355.0 -p skip_mm:=10.0 '
            f'-p labels:="[{", ".join(lb)}]"')


def _sd(v):
    m = sum(v) / len(v)
    return (sum((x - m) ** 2 for x in v) / len(v)) ** 0.5


def predict_ens(xs, zs, sweeps, T, p):
    """12가지 가정(δ 0.5~1.5 × η 1·0.5 × 더미 각도 tan 0.2·0.35, ROBUST_ENS)마다 잰 점 위치의 예상 σ → 평균·가장 나쁜 값·잃음 평균.
    실제 δ(날이 더 들어가는 깊이)·η(구멍 채움)를 모르므로 이상 모델(δ = flat_drag_mm, η 1) 하나보다 이 범위가 승인 판단에 맞다."""
    sds, lost = [], []
    for dl, e, tan in ROBUST_ENS:
        pt = dict(p, flat_repose_tan=tan)
        g = grid(xs, zs)
        lost.append(simulate(g, [dict(s, cut=s["z"] - dl, cap=load_cap(s["z"] - dl, pt)) for s in sweeps], T, fill_eff=e))
        sds.append(_sd([max(p["floor_z"] + 1.0, g[int(round(x)) - WALL_X[0]]) for x in xs]))
    return dict(sd_mean=round(sum(sds) / len(sds), 2), sd_worst=round(max(sds), 2), lost_mean=round(sum(lost) / len(lost), 1))


def make_plan(d, p):
    """처음 잰 윗면 로그 d → 계획. 반환 dict(T, T_plan, sweeps, info, predict, drag_args)."""
    a = analyze(d)
    T = a["T"]   # 사다리꼴 평균 (surface_report 와 같은 값, 빈 곳 = floor_z + 1 포함)
    xs, zs = [r["x"] for r in a["rows"]], [r["z"] for r in a["rows"]]
    sweeps, info = build_sweeps(xs, zs, T, p)
    T_plan = info.get("T_plan") or T   # robust 는 벽~벽 평균 Tw 로 계획·예상
    g = grid(xs, zs)
    lost = simulate(g, sweeps, T_plan)
    pz = [round(max(p["floor_z"] + 1.0, g[int(round(x)) - WALL_X[0]]), 2) for x in xs]
    return dict(T=T, T_plan=T_plan, sweeps=sweeps, info=info,
                predict=dict(z=pz, sd=round(_sd(pz), 2), lost=round(lost, 1), ens=predict_ens(xs, zs, sweeps, T_plan, p)),
                drag_args=to_drag_args(sweeps, p))


def plan_lines(pl, before, p):
    """계획 요약 출력 줄 (승인 전)."""
    sw, info, pr, Tp = pl["sweeps"], pl["info"], pl["predict"], pl["T_plan"]
    over = sum(s.get("overflow", 0.0) for s in sw)
    L = [f"[scr] 예상 결과 (시뮬레이션 모델): σ {before['sd']:.2f} → {pr['sd']:.2f} mm, 벽 밖으로 잃는 양 {pr['lost']:.0f} mm²"
         + (f" (그중 상한 넘어 옆 벽 너머 {over:.0f})" if over else ""),
         f"[scr] 예상 범위 (12가지 가정 δ 0.5~1.5 mm × 구멍 채움 η 1·0.5 × 더미 각도 2): σ 평균 {pr['ens']['sd_mean']:.2f}, "
         f"가장 나쁜 {pr['ens']['sd_worst']:.2f} mm, 잃는 양 평균 {pr['ens']['lost_mean']:.0f} mm² — 실제 δ·η 를 몰라서 위 한 값보다 이 범위로 판단"]
    if info["planner"] == "robust":
        rb = info["robust"]
        if rb["search_error"]:
            L.append(f"[scr] 주의: 고른 탐색 방법을 못 써서 {rb['search']} 로 계획함 ({rb['search_error']})")
        L.append(f"[scr] 계획 방식 robust ({dict(rl='강화학습', anneal='담금질', local='강건 지역 탐색')[rb['search']]}): 출발 {rb['start']} (12가지 가정 평균 J {rb['seed_J']}), "
                 f"{rb['iters']}번 탐색 → J {rb['J']}, 쓸기 {len(sw)}번, 목표 Tw {Tp:.2f} (벽~벽 평균)")
        for k, s in enumerate(sw, 1):
            L.append(f"[scr] 쓸기 {k}: x {s['x0']:.0f} → {s['x1']:.0f}, 날 z {s['z']:.2f} (깎는 높이 Tw{s['cut'] - Tp:+.1f})"
                     + (f", 넘침 예상 {s['overflow']:.0f} mm²" if s.get("overflow") else ""))
    else:
        far_v, near_v = info["balance_far_near"]
        pull = info["finish_first_dir"] == "-X"
        L.append(f"[scr] 계획 뒤 추정 남는 양: 먼 쪽(x > {p['flat_mid_x']:.0f}) {far_v:+.0f} mm², 가까운 쪽 {near_v:+.0f} mm² → "
                 f"마무리 {len(info['z_finish'])}번 왕복, 첫 번째 {'먼 쪽 → 가까운 쪽 (−X 당기기)' if pull else '가까운 쪽 → 먼 쪽 (+X 밀기)'}, "
                 f"z {info['z_finish']}, 벽 쪽 도착은 끝에서 {info['end_margin']:g} mm 앞")
    L.append(f"[scr] 계획 방식 {info['planner']}, 한 번에 옮기는 양 상한 {info['load_cap']:.0f} mm² "
             f"(날 앞 더미가 벽 윗면 z {p['flat_wall_top_z']:g} − {p['flat_wall_margin']:g} 아래, 안식각 tan {p['flat_repose_tan']:g})")
    for k, s in enumerate(info["strokes"], 1):
        lo = f", 다 못 채움 {s['left_over']:.0f} mm²" if s["left_over"] else ""
        L.append(f"[scr] 계획 {k}: 남는 곳 x {s['from'][0]:.0f}~{s['from'][1]:.0f} (양 {s['vol']:.0f} mm²) → 모자란 곳 "
                 f"x {s['to'][0]:.0f}~{s['to'][1]:.0f}{lo}")
    if not info["strokes"] and info["planner"] != "robust":
        L.append("[scr] 계획 쓸기 없음 (남는 곳 또는 모자란 곳이 ±0.5 mm 안) → 마무리 왕복만")
    return L


def approval_lines(pl, d):
    """승인 화면: 쓸기마다 꽂는 x, 방향, 드는 x."""
    L = ["", "[scr] ===== 쓸기 계획 (승인 대기) =====", f"[scr] 높이 지도: 위 표 · 그림 {d}/surface_report.png"]
    n_fin = sum(s["label"].startswith("finish") for s in pl["sweeps"])
    for k, s in enumerate(pl["sweeps"], 1):
        if k == 1:
            L.append(f"[scr] 계획쓸기 {len(pl['sweeps']) - n_fin}번")
        if s["label"].startswith("finish") and k == len(pl["sweeps"]) - n_fin + 1:
            L.append(f"[scr] 기본쓸기(마무리 왕복) {n_fin}번")
        n = round(s["x0"] - s["x1"], 1)
        L.append(f"[scr]  {k:2d}. {s['label']}: x {s['x0']:.1f}에 꽂아 {'−X 당김' if n > 0 else '+X 밂'} → x {s['x0'] - n:.1f}에서 듦 "
                 f"({abs(n):.0f} mm)")
    if not n_fin:
        L.append("[scr] 기본쓸기(마무리 왕복) 없음" + (" — robust 는 탐색이 마지막 쓸기까지 정함" if pl["info"]["planner"] == "robust" else ""))
    L.append("[scr] 양 끝 x 는 벽 쪽으로 flat_end_extra_mm 만큼 더 감 (위 x 는 계획 값)")
    L.append("[scr] 예상 지도: live_view 화면 (ros2 run paving_flatten live_view)")
    return L


def compare_lines(before, after, xs):
    """쓰기 전·후 재측정 비교 줄."""
    b, a = before, after
    L = [f"평탄화 전 σ {b['sd']:.2f} 범위 {b['max'] - b['min']:.2f} 평균 {b['mean']:.2f} → "
         f"후 σ {a['sd']:.2f} 범위 {a['max'] - a['min']:.2f} 평균 {a['mean']:.2f} (mm, {a['n']}점)"]
    for x, zb, za in zip(xs, b["z"], a["z"]):
        L.append(f"  x {x:.0f}: {zb if zb is None else round(zb, 2)} → {za if za is None else round(za, 2)}")
    return L
