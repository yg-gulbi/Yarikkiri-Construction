"""담금질 계획 탐색 (2026-12-16): anneal.c 를 처음 쓸 때 gcc 로 컴파일해 부른다. plan_sweep.plan_robust 가 부름.

점수(J)와 바꾸는 방법은 robust 지역 탐색과 같고, 나빠진 변경도 exp(−늘어난 J / 온도) 확률로 받아들인다. 온도는 TEMP 처음 → 끝.
시간이 아니라 횟수로 끝나므로 같은 컴퓨터·지도·seed 면 같은 계획. 안 되는 경우(gcc 없음 등)는 예외를 내고, plan_robust 가 지역 탐색으로 넘어간다.
"""
import ctypes as ct
import hashlib
import os
import subprocess
import tempfile
import threading
import time

TEMP = (0.1, 0.002)
D, I = ct.c_double, ct.c_int
PD = ct.POINTER(D)


class Sweep(ct.Structure):
    _fields_ = [("x0", I), ("x1", I), ("h", I)]


class Conf(ct.Structure):
    _fields_ = ([(k, I) for k in ("n", "wall0", "ev0", "ev1", "m", "nh", "max_n", "xn", "xf")]
                + [(k, D) for k in ("T", "wall_top", "pile_h", "pile_slope", "lost_w", "time_w", "temp0", "temp1")]
                + [(k, PD) for k in ("cut", "cap", "eff")])


def _load():
    """컴파일한 라이브러리 (소스 내용이 같으면 ~/.cache 것을 다시 씀)."""
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "anneal.c")
    with open(src, "rb") as f:
        key = hashlib.sha256(f.read()).hexdigest()[:16]
    d = os.path.join(os.path.expanduser(os.environ.get("XDG_CACHE_HOME") or "~/.cache"), "paving_flatten")
    so = os.path.join(d, f"anneal_{key}_{os.uname().nodename}.so")   # -march=native 라 컴퓨터마다 따로
    if not os.path.isfile(so):
        os.makedirs(d, exist_ok=True)
        fd, tmp = tempfile.mkstemp(suffix=".so", dir=d)
        os.close(fd)
        try:
            subprocess.run(["gcc", "-O3", "-march=native", "-ffast-math", "-shared", "-fPIC", src, "-o", tmp, "-lm"],
                           check=True, capture_output=True, timeout=60)
            os.replace(tmp, so)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
    lib = ct.CDLL(so)
    lib.anneal.restype = D
    lib.anneal.argtypes = [PD, ct.POINTER(Conf), ct.c_long, ct.c_ulonglong, ct.POINTER(I), ct.POINTER(Sweep), ct.POINTER(I), ct.POINTER(ct.c_long)]
    return lib


def search(g0, conf, cuts, caps, effs, start, iters, seed, max_s):
    """conf: Conf 의 숫자 항목 dict. cuts·caps: [높이 후보][가정]. start: [(x0, x1, 높이 번호)].

    반환 (계획 [(x0, x1, 높이 번호)], J, 한 횟수). max_s 초가 지나면 그때까지 가장 좋은 계획. Ctrl+C 는 바로 멈추고 그대로 올린다.
    """
    lib = _load()
    flat = lambda v: (D * (len(v) * len(v[0])))(*[q for r in v for q in r])  # noqa: E731
    cut, cap, eff = flat(cuts), flat(caps), (D * len(effs))(*effs)
    c = Conf(n=len(g0), m=len(effs), nh=len(cuts), temp0=TEMP[0], temp1=TEMP[1],
             cut=ct.cast(cut, PD), cap=ct.cast(cap, PD), eff=ct.cast(eff, PD), **conf)
    p = (Sweep * c.max_n)(*[Sweep(*s) for s in start])
    g, n, stop, done, out = (D * len(g0))(*g0), I(len(start)), I(0), ct.c_long(0), []
    th = threading.Thread(daemon=True, target=lambda: out.append(
        lib.anneal(g, ct.byref(c), iters, seed, ct.byref(stop), p, ct.byref(n), ct.byref(done))))
    t0 = time.monotonic()
    th.start()
    try:
        while th.is_alive():
            th.join(0.1)
            if time.monotonic() - t0 > max_s:
                stop.value = 1
    finally:
        stop.value = 1
        th.join()
    if not out or out[0] < 0:
        raise RuntimeError("담금질 계산 실패")
    return [(p[i].x0, p[i].x1, p[i].h) for i in range(n.value)], out[0], done.value
