"""main 정밀 모드(paving.db) 와 flat 브랜치(scr_flatten/events.log) 실행별 전후 σ 를 한 표로 뽑음.

사용: python3 -I extract_runs.py <paving.db> <logs/flatten 폴더> <출력 csv>
main: 노드 로그 "<구역> 평탄화 전 σ a → 후 σ b mm (n점)" (flat_precise.run_area, 다시 재서 계산).
      바닥 = "재기 시작 높이로 천천히 내림 → … Z s" 의 s − 20 (prec_probe_dz 20).
      floor 점 = "멈춘 이유 floor" 재기 점 수.  쓸기 속도 = "쓸기 k/N → … (v mm/s".
      깎는 단계 = 쓸기 날 z − 계획 목표 높이 (ROBUST_CUTS 중 쓴 값).
flat 브랜치: events.log "평탄화 전 σ a 범위 … → 후 σ b …" (다시 재서 계산, 날끝 기준).
"""
import csv
import glob
import os
import re
import sqlite3
import sys

db, flat_dir, out = sys.argv[1:4]
c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
AREA = {"위쪽 인도": "upper", "아래쪽 인도": "lower"}
rows = []
for (rid, started) in c.execute("select id, started_at from runs order by id"):
    ev = [m for (m,) in c.execute("select message from events where run_id=? and kind='node' order by id", (rid,))]
    cur = None
    per = {}
    for m in ev:
        if "[dsr01.paving_flat]" not in m:
            continue
        a = re.search(r"(위쪽 인도|아래쪽 인도) 재기 시작 높이로 천천히 내림 → .* Z ([-\d.]+)", m)
        if a:
            cur = AREA[a.group(1)]
            per.setdefault(cur, dict(floor=round(float(a.group(2)) - 20.0, 2), n_floor=0, vel=set(), cuts=[], target=None))
            continue
        if cur is None:
            continue
        r = per[cur]
        if re.search(r"재기 x [\d.]+: 닿은 z 없음 \(멈춘 이유 floor", m):
            r["n_floor"] += 1
        t = re.search(r"계획 robust anneal: 쓸기 (\d+)번, 목표 높이 ([-\d.]+)", m)
        if t:
            r["n_sweep"], r["target"] = int(t.group(1)), float(t.group(2))
        s = re.search(r"^\[dsr01\.paving_flat\]\s+쓸기 \d+: x [\d.]+ → [\d.]+, 날 z ([-\d.]+)", m)
        if s and r["target"] is not None:
            r["cuts"].append(round(float(s.group(1)) - r["target"], 2))
        v = re.search(r"쓸기 \d+/\d+ → .*\(([\d.]+) mm/s", m)
        if v:
            r["vel"].add(float(v.group(1)))
        b = re.search(r"(위쪽 인도|아래쪽 인도) 평탄화 전 σ ([\d.]+) → 후 σ ([\d.]+) mm", m)
        if b:
            q = per[AREA[b.group(1)]]
            q["before"], q["after"] = float(b.group(2)), float(b.group(3))
    for area, r in per.items():
        if "after" not in r:
            continue
        rows.append(dict(source="main", run=rid, start=started[:16], area=area, floor_tcp=r["floor"], n_floor_stop=r["n_floor"],
                         drag_vel="/".join(f"{x:g}" for x in sorted(r["vel"])), n_sweep=r.get("n_sweep"),
                         cuts_used=" ".join(f"{x:g}" for x in sorted(set(r["cuts"]))), before_sd=r["before"], after_sd=r["after"]))
for d in sorted(glob.glob(os.path.join(flat_dir, "2026121[67]_*_scr_flatten"))):
    log = open(os.path.join(d, "events.log"), encoding="utf-8").read()
    b = re.findall(r"평탄화 전 σ ([\d.]+) 범위 [\d.]+ 평균 [\d.]+ → 후 σ ([\d.]+)", log)
    if not b:
        continue
    n = re.findall(r"쓸기 (\d+)번, 날 z \[([^\]]*)\]", log)
    tgt = re.findall(r"윗면 T\(사다리꼴 평균\)", log)
    name = os.path.basename(d)
    rows.append(dict(source="flat_branch", run=name, start=f"{name[:4]}-{name[4:6]}-{name[6:8]}T{name[9:11]}:{name[11:13]}", area="lower",
                     floor_tcp=1.50, n_floor_stop=None, drag_vel="10", n_sweep=int(n[-1][0]) if n else None, cuts_used="",
                     before_sd=float(b[-1][0]), after_sd=float(b[-1][1])))
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
print(f"{len(rows)}행 → {out}")
for r in rows:
    print(r)
