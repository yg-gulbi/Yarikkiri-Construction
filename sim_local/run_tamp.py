"""가상 검증: 신유찬 다짐판 노드(tamp_flat)를 요청 대기 모드로, 가상 접촉으로 실행 (git 에 올리지 않음). 12-16
에뮬레이터는 힘 제어(set_desired_force)를 해도 힘이 안 잡혀서, 힘을 거는 동안 get_tool_force 에 그 힘을 더해 준다
(누르기가 hold_done 으로 끝나게). 바닥 재기는 fake_contact 의 바닥 반력 그대로."""
import sys, os, builtins
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fake_contact
fake_contact.install(placed=0)

_done = False
# 가상 다짐판 바닥 = 긁고 난 자갈 윗면 (판 바닥 z). 12-16 사용자 "뚫는데?": 처음엔 레고 바닥(TCP 5.7)으로 줘서
#   HMI 그림에서 판이 자갈 속으로 들어갔음 → 고속 날 높이(scraper fast_work_z = 바닥 + 6.4, TCP 기준)를 판 바닥 좌표로 (− 31.2).
#   자리마다 조금씩 다르게 → HMI 에 전·후 높이가 보이게
OFF = 31.2
XS = [392.6, 438.36, 484.12, 529.88, 575.64, 621.4]
try:
    from paving_scraper.flat_precise import PRECISE_PARAMS as _PP
    _TOP = float(_PP["prec_floor_z"]) + 6.4 - OFF
except Exception:
    _TOP = 5.79 + 6.4 - OFF
BED = {(a, i): _TOP + d for a in ("upper", "lower") for i, d in enumerate([0.6, -0.4, 0.5, 0.0, -0.6, 0.3])}


def _spot(x, y):
    a = "upper" if abs(y - 153.11) < 40 else "lower" if abs(y + 120.15) < 40 else None
    if a is None or not 354.6 < x < 659.4:
        return None
    i = min(range(len(XS)), key=lambda k: abs(XS[k] - x))
    return (a, i)
_real = builtins.__import__


def _hook(name, *a, **k):
    global _done
    m = _real(name, *a, **k)
    dr = sys.modules.get("DSR_ROBOT2")
    if not _done and fake_contact._patched and dr is not None and hasattr(dr, "set_desired_force"):
        _done = True
        on = {"f": None, "x": None}
        gtf, rf = dr.get_tool_force, dr.release_force
        posx = dr.get_current_posx

        def get_tool_force(ref=None):
            pos = posx(ref=dr.DR_BASE)[0]
            spot = _spot(pos[0], pos[1])
            if spot is None:
                f = list(gtf(ref))
            else:                                  # 인도 홈 안: 다짐판 바닥 모델 (판 바닥 = TCP − 31.2)
                f = [0.0, 0.0, fake_contact.K * max(0.0, BED[spot] + OFF - pos[2]), 0.0, 0.0, 0.0]
                on["x"] = spot
            if on["f"] is not None:
                f[2] += on["f"]
            return f

        def set_desired_force(fd, dir, *aa, **kk):
            # 12-16 사용자 "힘제어여서 rviz 에는 막아줄 물체가 없으니까": 에뮬레이터 힘 제어는 막는 물체가 없어 끝없이 내려감
            #   → 에뮬레이터에는 안 보내고 힘만 흉내 (로봇은 누르기 시작 높이에 그대로)
            on["f"] = float(fd[2])
            return 0

        am = dr.amovel

        def amovel(pos, *aa, **kk):
            # 접촉 측정 내려가기도 막는 물체가 없어 최저점까지 감 → 자갈 면(TCP) − 1.5 mm 아래로는 안 내려가게 (3 N 에서 닿음 판정)
            p = list(pos)
            spot = _spot(p[0], p[1])
            if spot is not None and p[2] < BED[spot] + OFF - 1.5:
                p[2] = BED[spot] + OFF - 1.5
                pos = dr.posx(*p)
            return am(pos, *aa, **kk)
        dr.amovel = amovel

        def release_force(*aa, **kk):
            on["f"] = None
            if on["x"] is not None:                # 한 번 누를 때마다 0.4 mm 내려앉음
                BED[on["x"]] -= 0.4
            try:
                return rf(*aa, **kk)
            except Exception as e:
                print(f"[fake] release_force 에뮬레이터: {e}", flush=True)
                return 0
        dr.get_tool_force, dr.set_desired_force, dr.release_force = get_tool_force, set_desired_force, release_force
        print("[fake] 다짐판: 힘 제어 흉내 켬", flush=True)
    return m


builtins.__import__ = _hook
sys.argv += ["--ros-args", "-p", "wait_request:=true"]
from paving_inspect.tamp_flat import main
main()
