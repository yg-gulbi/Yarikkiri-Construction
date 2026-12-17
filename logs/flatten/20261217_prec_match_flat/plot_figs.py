"""정밀모드_flat맞춤_2026-12-17.md 그림 2장.

그림 1 (fig1_floor_clip_run105.png): main run 105 아래쪽 인도 첫 재기 단면. 바닥 5.79 → 재기 하한 6.79 에서 멈춘 점(모래에 안 닿음)을 따로 표시.
그림 2 (fig2_sigma_before_after.png): 평탄화 전 σ vs 후 σ. main 12-17 (바닥 5.79 / 2.62) 과 flat 브랜치 (12-16 저녁 6회 + 12-17 21:35).
사용: python3 -I plot_figs.py <paving.db> <runs_main_vs_flat.csv> <출력 폴더>
"""
import csv
import os
import re
import sqlite3
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt   # noqa: E402
from matplotlib import font_manager   # noqa: E402

db, runs_csv, out = sys.argv[1:4]
FONT = "Noto Sans CJK JP"   # 같은 .ttc 의 첫 글꼴 이름 (한글 글리프는 KR 과 같음)
assert any(FONT in f.name for f in font_manager.fontManager.ttflist), FONT
plt.rcParams.update({"font.family": FONT, "font.size": 10, "axes.unicode_minus": False})
INK, INK2, GRID, AXIS, SURF = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#ffffff"
S1, S2, S3 = "#257de0", "#f47230", "#00b894"   # 기본 팔레트 1~3번 (산점도 3개까지 모든 쌍 검증됨, references/palette.md)


def chrome(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(AXIS)
        ax.spines[s].set_linewidth(1)
    ax.grid(True, color=GRID, linewidth=0.8, linestyle="-")
    ax.set_axisbelow(True)
    ax.tick_params(colors=INK2, length=0)


def ref_line(ax, y, text, x_text, va="bottom", ha="right"):
    ax.axhline(y, color=INK2, linewidth=1.5, linestyle=(0, (6, 4)), zorder=1)
    ax.text(x_text, y + (0.15 if va == "bottom" else -0.15), text, color=INK2, fontsize=9, ha=ha, va=va)


# ---- 그림 1: run 105 아래쪽 첫 재기 ----
c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
area, started, pts = None, False, []
for (m,) in c.execute("select message from events where run_id=105 and kind='node' and message like '[dsr01.paving_flat]%' order by id"):
    a = re.search(r"(위쪽 인도|아래쪽 인도) 재기 시작 높이로 천천히 내림 → .* Z ([-\d.]+)", m)
    if a:
        area = a.group(1)
    if area != "아래쪽 인도":
        continue
    if "계획 robust anneal" in m:
        break
    p = re.search(r"재기 x ([\d.]+): 닿은 z (없음|[-\d.]+) \(멈춘 이유 (\w+), 최저 z ([-\d.]+)", m)
    if p:
        pts.append((float(p.group(1)), None if p.group(2) == "없음" else float(p.group(2)), p.group(3), float(p.group(4))))
assert len(pts) == 30, len(pts)
FLOOR_OLD, FLOOR_NEW = 5.79, 1.50
lim_old, lim_new = FLOOR_OLD + 1.0, FLOOR_NEW + 1.0
pts.sort()
hit = [(x, z) for x, z, r, _ in pts if z is not None]
clip = [(x, zmin) for x, z, r, zmin in pts if z is None and r == "floor"]
fig, ax = plt.subplots(figsize=(9.6, 5.0), dpi=150)
fig.patch.set_facecolor(SURF)
chrome(ax)
# 닿은 점끼리만 잇는다 (하한에서 멈춘 점은 모래 높이가 아니므로 선으로 잇지 않음)
seg = []
for x, z, r, _ in pts:
    if z is None:
        if len(seg) > 1:
            ax.plot(*zip(*seg), color=S1, linewidth=2, solid_capstyle="round", solid_joinstyle="round", zorder=2)
        seg = []
    else:
        seg.append((x, z))
if len(seg) > 1:
    ax.plot(*zip(*seg), color=S1, linewidth=2, solid_capstyle="round", solid_joinstyle="round", zorder=2)
ax.scatter(*zip(*hit), s=46, color=S1, edgecolor=SURF, linewidth=1.5, zorder=3, label=f"모래에 닿음 ({len(hit)}점, 닿은 z)")
ax.scatter(*zip(*clip), s=46, facecolor=SURF, edgecolor=S1, linewidth=1.8, marker="v", zorder=3,
           label=f"하한까지 내려가도 안 닿아 멈춤 ({len(clip)}점, 최저 z) — 실제 모래는 이보다 아래")
x_left = 356   # 왼쪽 아래 (x 356~430, z 3~6.6) 는 점이 없음
ref_line(ax, lim_old, f"run 105 재기 하한 {lim_old:.2f} = 바닥 {FLOOR_OLD:.2f} + 1", x_left, va="top", ha="left")
ref_line(ax, lim_new, f"고친 뒤 재기 하한 {lim_new:.2f} = 바닥 {FLOOR_NEW:.2f} + 1  (flat 브랜치 날끝 7.20 − 4.70)", x_left, ha="left")
ax.set_xlim(352, 662)
ax.set_ylim(0, max(z for _, z in hit) + 3.5)
ax.set_xlabel("재는 위치 x (mm, 로봇 좌표)", color=INK2)
ax.set_ylabel("GripperDA_v1 z (mm)", color=INK2)
ax.legend(loc="upper center", bbox_to_anchor=(0.55, 1.0), frameon=False, fontsize=9, labelcolor=INK)
fig.suptitle("바닥 5.79 일 때 재기 하한에 걸린 점 — main run 105 아래쪽 인도 첫 재기 (12-17 15:57)", x=0.012, ha="left", fontsize=12, color=INK)
fig.text(0.012, 0.905, f"30점 중 {len(clip)}점이 하한 {lim_old:.2f} 에서 멈춤 → 계획 지도에는 {lim_old:.2f} 로 들어감 (flat_plan.point_z). "
         f"최저 z {min(z for _, z in clip):.2f}~{max(z for _, z in clip):.2f}.", ha="left", fontsize=9, color=INK2)
fig.text(0.012, 0.012, "원본: ~/ws_cobot_pjt/paving_logs/paving.db events run_id 105 '[dsr01.paving_flat] 재기 x …' 줄 · 그림: logs/flatten/20261217_prec_match_flat/plot_figs.py",
         ha="left", fontsize=7.5, color=INK2)
fig.tight_layout(rect=(0, 0.03, 1, 0.92))
f1 = os.path.join(out, "fig1_floor_clip_run105.png")
fig.savefig(f1, facecolor=SURF)
plt.close(fig)

# ---- 그림 2: 전 σ vs 후 σ ----
rows = list(csv.DictReader(open(runs_csv, encoding="utf-8")))
G = []
for r in rows:
    b, a = float(r["before_sd"]), float(r["after_sd"])
    if r["source"] == "flat_branch":
        G.append(("flat", b, a, r["run"][:13].replace("_", " ")))
    elif r["start"].startswith("2026-12-17"):
        fl = float(r["floor_tcp"])
        G.append(("m579" if fl > 4 else "m262", b, a, f"run {r['run']} {'위' if r['area'] == 'upper' else '아래'}"))
STY = {"m579": (S1, "o", "main 바닥 5.79 (12-17 run 85~105, 8개 구역)"),
       "m262": (S2, "s", "main 바닥 2.62 (12-17 run 106~110, 9개 구역)"),
       "flat": (S3, "^", "flat 브랜치 2ce046e (12-16 저녁 6회 + 12-17 21:35)")}
fig, ax = plt.subplots(figsize=(8.6, 7.0), dpi=150)
fig.patch.set_facecolor(SURF)
chrome(ax)
top = 6.6
ax.plot([0, top], [0, top], color=INK2, linewidth=1.5, linestyle=(0, (6, 4)), zorder=1)
ax.text(2.68, 2.5, "전 = 후 (이 선보다 위 = 쓸고 나서 더 나빠짐)", color=INK2, fontsize=9, ha="left", va="center")
for k, (col, mk, lab) in STY.items():
    xs = [b for g, b, a, _ in G if g == k]
    ys = [a for g, b, a, _ in G if g == k]
    ax.scatter(xs, ys, s=70, color=col, marker=mk, edgecolor=SURF, linewidth=1.5, zorder=3, label=f"{lab}: 후 σ {min(ys):.2f}~{max(ys):.2f}")
# 선택 라벨: 0.2 mm 넘게 나빠진 main 구역 (대각선 왼쪽 빈 곳에), 브랜치 12-17
for g, b, a, name in G:
    if g != "flat" and a - b > 0.2:
        ax.annotate(f"{name}  {b:.2f}→{a:.2f}", (b, a), xytext=(-9, 0), textcoords="offset points", fontsize=8.5, color=INK, ha="right", va="center")
    elif name.startswith("20261217"):
        ax.annotate(f"브랜치 12-17 21:35  {b:.2f}→{a:.2f}", (b, a), xytext=(9, 0), textcoords="offset points", fontsize=8.5, color=INK, ha="left", va="center")
ax.set_xlim(0, top)
ax.set_ylim(0, 2.6)
ax.set_xlabel("평탄화 전 σ (mm, 30점)", color=INK2)
ax.set_ylabel("평탄화 후 σ (mm, 다시 잰 30점)", color=INK2)
fig.legend(loc="upper left", bbox_to_anchor=(0.005, 0.835), frameon=False, fontsize=8.5, labelcolor=INK)
fig.suptitle("평탄화 전후 σ — main 정밀 모드 vs flat 브랜치", x=0.012, ha="left", fontsize=12, color=INK)
fig.text(0.012, 0.925, "후 σ 범위는 겹침. 차이: main 은 전 σ 가 1 mm 안팎일 때 줄이지 못하거나 키운 구역이 있음, 브랜치는 7회 모두 줄임 (전 σ 3.1~6.1 로 더 거칠었음).\n"
         "한계: 같은 모래·같은 날 비교 아님 · main σ 는 하한 잘림으로 작게 나옴 (5.79 에서 많이, 2.62 에서 조금) · 쓸기 속도 main 30 (run 85 만 10) / 브랜치 10.",
         ha="left", fontsize=8.5, color=INK2, va="top")
fig.text(0.012, 0.012, "원본: main = paving.db 노드 로그 '평탄화 전 σ … → 후 σ …' · 브랜치 = logs/flatten/*_scr_flatten/events.log · 표: runs_main_vs_flat.csv",
         ha="left", fontsize=7.5, color=INK2)
fig.tight_layout(rect=(0, 0.03, 1, 0.755))
f2 = os.path.join(out, "fig2_sigma_before_after.png")
fig.savefig(f2, facecolor=SURF)
plt.close(fig)
print(f1)
print(f2)
print("그림 1 점:", [(x, z, r, zm) for x, z, r, zm in pts])
