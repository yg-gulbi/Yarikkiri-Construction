"""12-18 08:19 위쪽 인도 정밀 (끝 656/359, 쓸기 30 mm/s) 쓸기 전·후 닿은 z. 원본: c1_logs_precise/20261218_081921_precise.json"""
import json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["font.family"] = "Noto Sans CJK JP"
here = os.path.dirname(os.path.abspath(__file__))
d = json.load(open(os.path.join(here, "c1_logs_precise", "20261218_081921_precise.json")))
a = d["areas"]["upper"]; T = a["plan"]["T"]; fz = a["floor_z"]
xs = a["xs"]
bz = {p["x"]: p["z_contact"] for p in a["before_points"]}; az = {p["x"]: p["z_contact"] for p in a["after_points"]}
B, A, INK, INK2 = "#257de0", "#f47230", "#191919", "#666666"
fig, ax = plt.subplots(figsize=(10, 4.8), dpi=150)
for z, col, name, mk in ((bz, B, "쓸기 전", "o"), (az, A, "쓸기 후", "s")):
    px = [x for x in xs if z[x] is not None]
    ax.plot(px, [z[x] for x in px], color=col, lw=2, marker=mk, ms=5, label=f"{name}")
    ex = [x for x in xs if z[x] is None]
    if ex:
        ax.plot(ex, [fz + 1.0] * len(ex), ls="none", marker=mk, ms=8, mfc="white", mec=col, mew=1.6, label=f"{name}: 빈 곳 (바닥+1)")
ax.axhline(T, color=INK2, lw=1.2, ls="--", label=f"목표 T {T:.2f}")
ax.axhspan(T - 1.5, T + 1.5, color="#e8e8e8", zorder=0, label="목표 ±1.5")
for x, lab in ((656.0, "먼 쪽 끝 656"), (359.0, "가까운 쪽 끝 359")):
    ax.axvline(x, color=INK2, lw=0.8, ls=":")
    ax.annotate(f"{lab}\n후 {az[x]:.2f} (T{az[x]-T:+.2f})", (x, az[x]), xytext=(x + (-12 if x > 500 else 8), 15.2), fontsize=8.5, color=INK,
                arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
ax.set_xlim(664, 351)   # 로봇 x 큰 쪽(먼 쪽)이 왼쪽: 재는 순서와 같게
ax.set_ylim(fz, 18.5)
ax.set_xlabel("x (mm, 로봇 베이스) — 재는 순서: 656 → 359"); ax.set_ylabel("닿은 z (mm, GripperDA_v1 TCP)")
b, af = a["before"], a["after"]
ax.set_title(f"위쪽 인도 정밀 평탄화 12-18 08:19 · σ {b['sd']:.2f} → {af['sd']:.2f} mm (예상 {a['plan']['predict_sd']}) · 쓸기 {len(a['plan']['sweeps'])}번 30 mm/s", fontsize=11)
for s in ("top", "right"): ax.spines[s].set_visible(False)
ax.grid(axis="y", color="#eeeeee"); ax.legend(loc="upper center", ncol=5, frameon=False, fontsize=8.5, bbox_to_anchor=(0.5, -0.16))
fig.tight_layout(); fig.savefig(os.path.join(here, "fig_upper_0819_before_after.png"))
print("ok", T, b, af)
