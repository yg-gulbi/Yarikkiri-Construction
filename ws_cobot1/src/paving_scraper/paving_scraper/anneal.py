"""담금질 계획 탐색: anneal.c 를 처음 쓸 때 gcc 로 컴파일해 부른다. flat_plan.plan_robust 가 부름.

출처: 파트1 feat/part1-flatten-v2-scraper-integration-final cea3825 (12-17 옮김). anneal.c 는 그대로, 여기는 poll(계산 중 [정지] 확인)만 더함.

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


def load_lib():
    """컴파일한 라이브러리 (소스 내용이 같으면 ~/.cache 것을 다시 씀)."""
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "anneal.c")
    with open(src, "rb") as f:
        key = hashlib.sha256(f.read()).hexdigest()[:16]
    d = os.path.join(os.path.expanduser(os.environ.get("XDG_CACHE_HOME") or "~/.cache"), "paving_scraper")
    so = os.path.join(d, f"anneal_{key}_{os.uname().nodename}.so")   # -march=native 라 컴퓨터마다 따로
    if not os.path.isfile(so):
        os.makedirs(d, exist_ok=True)
        fd, tmp = tempfile.mkstemp(suffix=".so", dir=d)
        os.close(fd)
        try:
            subprocess.run(["gcc", "-O3", "-march=native", "-ffp-contract=off", "-shared", "-fPIC", src, "-o", tmp, "-lm"],
                           check=True, capture_output=True, timeout=60)
            os.replace(tmp, so)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
    lib = ct.CDLL(so)
    lib.anneal.restype = D
    lib.anneal.argtypes = [PD, ct.POINTER(Conf), ct.c_long, ct.c_ulonglong, ct.POINTER(I), ct.POINTER(Sweep), ct.POINTER(I), ct.POINTER(ct.c_long)]
    lib.apply_batch.restype = None
    return lib


def make_conf(n, conf, cuts, caps, effs):
    """C 에 넘길 설정. conf: Conf 의 숫자 항목 dict. cuts·caps: [높이 후보][가정]."""
    flat = lambda v: (D * (len(v) * len(v[0])))(*[q for r in v for q in r])  # noqa: E731
    return Conf(n=n, m=len(effs), nh=len(cuts), temp0=TEMP[0], temp1=TEMP[1], cut=ct.cast(flat(cuts), PD), cap=ct.cast(flat(caps), PD),
                eff=ct.cast((D * len(effs))(*effs), PD), **conf)   # cast 가 원래 배열을 붙들고 있어 사라지지 않음


def search(g0, conf, cuts, caps, effs, start, iters, seed, max_s, poll=None):
    """conf·cuts·caps·effs: make_conf 참고. start: [(x0, x1, 높이 번호)].

    반환 (계획 [(x0, x1, 높이 번호)], J, 한 횟수). max_s 초가 지나면 그때까지 가장 좋은 계획. Ctrl+C 는 바로 멈추고 그대로 올린다.
    poll(): 약 0.1 초마다 부름 (상태 전송·명령 받기). True 를 돌려주면 그만 찾음.
    """
    lib = load_lib()
    c = make_conf(len(g0), conf, cuts, caps, effs)
    p = (Sweep * c.max_n)(*[Sweep(*s) for s in start])
    g, n, stop, done, out = (D * len(g0))(*g0), I(len(start)), I(0), ct.c_long(0), []
    th = threading.Thread(daemon=True, target=lambda: out.append(
        lib.anneal(g, ct.byref(c), iters, seed, ct.byref(stop), p, ct.byref(n), ct.byref(done))))
    t0 = time.monotonic()
    th.start()
    try:
        while th.is_alive():
            th.join(0.1)
            if (poll is not None and poll()) or time.monotonic() - t0 > max_s:
                stop.value = 1
    finally:
        stop.value = 1
        th.join()
    if not out or out[0] < 0:
        raise RuntimeError("담금질 계산 실패")
    return [(p[i].x0, p[i].x1, p[i].h) for i in range(n.value)], out[0], done.value
