"""정밀 평탄화 로봇 동작: 높이 재기 → 계획 → 쓸기 → 다시 재기 (인도 하나).

원본은 feat/part1-flatten-v2-scraper-integration 의 surface_probe.py(재기)·drag_probe.py(쓸기)다.
원본은 dsr_controller2 서비스를 하위 프로세스에서 직접 불렀는데, 여기서는 scraper_node 와 같은 DSR_ROBOT2 함수로 다시 짰다.
판정 방식과 기본값(1 mm/s 하강, 1 N 연속 3번 멈춤 + 1~4 mm 위보다 0.4 N(rising), 30 N 힘 한계, 10 mm/s 쓸기)은
12-17 에 flat 브랜치(feat/part1-flatten-v2-scraper-integration-anneal 2ce046e, 사용자가 실기에서 잘 된다고 한 판)와 같게 맞췄다.
  근거·시험: docs/parts/flatten/정밀모드_flat맞춤_2026-12-17.md

좌표는 팀 고정 TCP GripperDA_v1 그대로다 (TCP 를 바꾸지 않음). flat 브랜치는 같은 TCP 로 받은 자세를 V5 날끝으로 환산해 썼다:
  날끝 z = GripperDA_v1 z + 4.70 (tool_frame: 275.3 − 280 을 공구 축으로, 긁는 자세 B 179.02°).
  바닥(스터드 윗면) z 는 인도마다 prec_floor_z 로 주고, 높이는 flat 브랜치와 같은 차이(재기 시작 +20, 쓸기 진입 +15)로 만든다.

재기 (점마다, surface_probe 와 같음)
  1. 재기 시작 높이(z_top)에서 정지 기준 힘을 잡는다.
  2. probe_vel 로 바닥 하한(floor_z + floor_margin)까지 amovel 로 내려가며 힘과 z 를 계속 읽는다.
  3. 출발 air_skip 뒤 air_mm 구간의 평균을 움직이는 중 기준으로 삼고, 그 아래에서 닿음(rising)이 n_stop 번 연속이면 멈춘다.
     닿음 = ΔFz ≥ stop_n 이고, ΔFz < 2·stop_n 이면 바로 위 1~4 mm 중앙값보다도 rise_n 이상 커야 함 (공중에서 천천히 변한 힘 제외).
  4. 멈춘 곳에서 위로 거슬러 닿은 높이를 찾는다 (find_contact_back). 하한까지 내려갔으면 빈 곳(floor).
  5. |ΔF| 가 force_max_n 을 넘으면 즉시 정지하고 오류.
쓸기 (줄마다, drag_probe 와 같음)
  쓸기 진입 높이(z_entry)에서 출발 x 로 → 정지 기준 → 날 높이로 vel_z 하강 → vel_drag 로 끝 x 까지 → z_entry + lift 로 들기.
  움직이는 동안 |ΔF| > force_max_n 이면 즉시 정지·오류.
"""
import statistics
import time

from paving_scraper import flat_plan as fp

# 정밀 모드 로봇 설정 (scraper_node PARAMS 에 prec_ 로 들어감, -p 로 바꿈)
PRECISE_PARAMS = {
    # 스크래퍼·좌표 기준 (12-15 사용자 실측, 새 스크래퍼, TCP GripperDA_v1 = 그리퍼 손가락 끝).
    #   TCP 를 바꾸지 않는다: 강사님 "da_v1 → F1_V5_TCP → da_v1 왕복은 오류를 부를 수 있다" (컨트롤러 전체 설정이고 수동/자동 전환이 필요).
    #   그래서 좌표를 전부 GripperDA_v1 로 다시 찍음. 여기 z 는 '날끝'이 아니라 '손가락 끝' z 이고, 바닥 z 도 날이 바닥에 닿았을 때의 손가락 z.
    #   (예전 feat 값: 받침 572.2 / -220 / 7.5, 바닥 6.2, y -119.5 / 151.79 는 F1_V5_TCP·V5 스크래퍼 기준이라 버림)
    "prec_pick_x": 573.87, "prec_pick_y": -222.85, "prec_pick_z": 3.92,   # 받침에서 집는 자리 (12-15 실측 1번)
    "prec_pick_a": 171.80, "prec_pick_b": 179.02, "prec_pick_c": 82.32,  # 집는 자세 = 긁는 자세. feat 값 그대로 (12-15 A·B·C 미확인 → 실측값으로 바꿀 것)
    "prec_approach_dz": 70.0,    # 집기 접근 높이 = pick_z + 이 값 (feat approach_dz 70)
    "prec_travel_z": 130.0,      # 수평 이동 높이 (feat 130. 손가락 끝 기준이 되며 플랜지가 예전보다 낮아짐 → 먼 쪽 특이점 쪽으로는 여유가 늘어남)
    "prec_slow_dz": 15.0,        # 재기 시작 높이 위 이만큼부터 down_vel 로 내려감 (feat start_slow_dz 30 → 12-16 최종안 15)
    "prec_tcp": "GripperDA_v1",  # 평탄화도 팀 공용 TCP. 바꾸지 않고, 시작할 때 이것인지 확인만 (다르면 움직이지 않고 실패)
    "prec_start_y": -118.15,     # 아래쪽 인도 긁는 y. 12-15 실측 2번 -120.15 → 12-16 사용자 "+2mm만큼 이동"
    "upper_prec_start_y": 153.11,  # 위쪽 인도 y (12-15 실측 3번)
    "prec_floor_z": 1.50,        # 아래쪽 인도 바닥(스터드 윗면) z = flat 브랜치 날끝 6.2 − 4.70 (12-17, 2.62 → 1.50).
                                 #   재기 시작 21.5 / 쓸기 진입 16.5 / 벽 윗면 16.5 / 재기 하한 2.5 / 쓸기 하한 3.5 = 브랜치 26.2 / 21.2 / 21.2 / 7.2 / 8.2 − 4.70.
                                 #   확인: 12-17 main 아래쪽 모래 평균 8.1~8.3 vs 같은 날 브랜치 13.32 → 차이 약 5.0 ± 0.5 (2.62 면 3.58 이어야 함).
                                 #   2.62(12-17)는 집기 z 차이 1.12 를 날 높이에 그대로 더한 값인데 V5 패드 홈 위·아래 여유가 0.6 이라 맞지 않고,
                                 #   브랜치는 12-16~17 22점에서 TCP 2.34~2.42 까지 내려가도 아무것도 닿지 않음 (2.62 가 바닥이면 닿았어야 함).
                                 #   그 전 11.79 − 6 = 5.79 는 재기 하한 6.79 에 낮은 점이 잘림 (run 86~105 중 잰 6개 실행에서 실행마다 6~23점). 실기 확인: AT-PF-01
    "upper_prec_floor_z": 1.50,  # 위쪽 인도 (아래쪽과 같은 바닥판)
    "prec_probe_dz": 20.0,       # 재기 시작 높이 = 바닥 + 이 값 (원본 flat_probe_z 26.2 = 6.2 + 20)
    "prec_near_mm": 10.0,        # 둘째 점부터 앞 점 높이 + 이만큼에서 천천히 재기 시작 (0 = 매번 prec_probe_dz 부터). 12-16 파트1 최종안 6 (그 전: 바닥 + 15) → 12-17 사용자 "10mm로"
    "prec_near_vel": 20.0,       #   거기까지 내려가는 mm/s (힘 감시하며). 이미 닿아 있으면 원래 높이로 올라가 처음부터 다시 잼
    "prec_near_n": 0.5,          #   공중이어야 할 구간에서 힘이 이만큼 늘면 이미 닿은 것으로 봄
    "prec_entry_dz": 15.0,       # 쓸기 진입 높이 = 바닥 + 이 값 (원본 start_z 21.2 = 6.2 + 15). 계획 날 높이 상한은 이보다 1 mm 아래
    "prec_floor_margin": 1.0,    # 재기 하한 = 바닥 + 이 값 (원본 surface_probe floor_margin 1.0). 쓸기 하한은 flat_plan floor_margin 2.0
    "prec_probe_vel": 1.0,       # 재기 하강 mm/s (원본 1.0. 올리면 빨라지지만 모래를 더 누름)
    "prec_air_mm": 2.0,          # 움직이는 중 기준 구간 길이
    "prec_air_skip_mm": 0.5,     # 출발 직후 가속 구간은 기준에서 뺌
    "prec_stop_n": 1.0,          # 기준 대비 이만큼 힘이 늘면 닿음 (원본 1.0)
    "prec_rise_n": 0.4,          # 그리고 (2·stop_n 미만이면) 바로 위 1~4 mm 중앙값보다 이만큼 커야 닿음 (flat 브랜치 rise_n, 12-16 d16a849)
    "prec_n_stop": 3,            # 연속 샘플 수
    "prec_force_max_n": 30.0,    # 재기·쓸기 중 힘 한계 (원본 30)
    "prec_point_vel": 100.0,     # 점 사이 공중 이동 mm/s (원본 40 → 12-16 사용자 "100으로")
    "prec_up_vel": 60.0,         # 점 끝나고 재기 시작 높이로 올라가는 mm/s (원본 20 → 12-16 사용자 "60으로")
    "prec_drag_vel": 30.0,       # 쓸기 mm/s. 12-18 사용자 결정 10 → 30: 실기(07:31, 끝 654/361)에서 30 mm/s 결과가 좋음 (계획 계산은 속도를 안 씀, 모델은 10 mm/s 실측 기반).
                                 # 이전: flat 브랜치 vel_drag 10 (12-17 밤 30 → 10: 계획 모델의 δ·η·더미 가정이 10 mm/s 쓸기 전후 실측(12-14)에
                                 #   맞춘 값. 12-17 사용자 "30으로 해보자" 로 run 88~110 이 30 으로 돌았고 (DB 기준 10:42 부터, 커밋 fb5bfb9 는 15:46)
                                 #   후 σ 0.72~1.86 — 바닥 차이도 같이 있어 속도만의 영향은 미확인.
                                 #   10 으로 돌리려면 -p prec_drag_vel:=10.0)
    "prec_z_vel": 2.0,           # 쓸기 전 날 높이까지 내려가는 mm/s (원본 vel_z 2)
    "prec_air_vel": 15.0,        # 쓸기 사이 들기·내리기 mm/s (원본 vel_air_z 15)
    "prec_shift_vel": 300.0,     # 쓸기 사이 공중 수평 이동 mm/s (50 → 12-16 최종안 120 → 12-17 사용자 "전부 300")
    "prec_lift_mm": 10.0,        # 쓸기 끝에서 진입 높이 위로 드는 높이 (원본 lift_mm 10)
    "prec_tare_s": 0.5,          # 정지 기준 힘을 모으는 시간
    "prec_remeasure": True,      # 쓸고 나서 다시 재서 전후 σ 를 남김 (False 면 시간 절반 가까이 줄음)
    "prec_planner": "robust",    # robust (원본 기본) | ot | greedy
    "prec_search": "anneal",     # robust 탐색 방법: anneal = 담금질 (12-17 파트1 final), local = 그 전 방식. 담금질을 못 쓰면 자동으로 local
    "prec_anneal_iters": 1200000,  # 담금질 횟수
    "prec_anneal_max_s": 60.0,   # 담금질 최대 시간 s. 넘으면 그때까지 가장 좋은 계획
    "prec_robust_iters": 3000,   # local 탐색 횟수 (1500 → 3000, 12-16 최종안, 쓸기 수가 늘어서)
}


class ForceLimit(RuntimeError):
    pass


def rising(zs, fzs, ref, stop_n, rise):
    """마지막 샘플이 닿음인가 (flat 브랜치 surface_probe.rising 그대로, 12-16 d16a849):
    공중 기준보다 stop_n 이상 크고, 바로 위 1~4 mm 중앙값보다도 rise 이상 커야 함.
    기준보다 2·stop_n 이상 크면 천천히 늘었어도 닿음. (12-16 184257 x 570: 공중에서 힘이 천천히 2 N 변해 모래 위에서 멈춤)"""
    d = fzs[-1] - ref
    if d < stop_n or d >= 2 * stop_n:
        return d >= stop_n
    above = [f for z, f in zip(zs, fzs) if zs[-1] + 1.0 <= z <= zs[-1] + 4.0]
    return len(above) < 3 or fzs[-1] - statistics.median(above) >= rise


class Precise:
    """인도 하나 정밀 평탄화. dr: DSR_ROBOT2 함수 묶음, line(pos, vel, what): 기다리는 직선 이동,
    gate(): 일시정지·취소 확인 (취소면 예외), status(**kw): 상태 발행, stop(): 움직임 정지 (QSTOP), log: 로거.
    poll(): 계획 계산 중 약 0.1 초마다 부름, True 면 계산을 그만함 (취소)."""

    def __init__(self, p, dr, line, gate, status, stop, log, poll=None):
        self.p, self.dr, self.line, self.gate, self.status, self.stop, self.log = p, dr, line, gate, status, stop, log
        self.poll = poll

    # ----- 읽기 -----
    def force(self):
        f = self.dr["get_tool_force"](self.dr["DR_BASE"])
        return list(f) if isinstance(f, (list, tuple)) and len(f) >= 3 else None

    def z_now(self):
        return float(self.dr["get_current_posx"](self.dr["DR_BASE"])[0][2])

    def tare(self):
        vals, t0 = [], time.monotonic()
        while time.monotonic() - t0 < self.p["prec_tare_s"] or len(vals) < 5:
            f = self.force()
            if f is not None:
                vals.append(f)
            if time.monotonic() - t0 > self.p["prec_tare_s"] + 5.0:
                break
        if not vals:
            raise RuntimeError("힘 값을 읽지 못했습니다 (get_tool_force 응답 없음)")
        return [sum(v[i] for v in vals) / len(vals) for i in range(6 if len(vals[0]) >= 6 else 3)]

    def _amovel(self, pos, vel):
        d = self.dr
        d["amovel"](d["posx"](list(pos)), vel=vel, acc=max(vel * 2, 10.0), ref=d["DR_BASE"], mod=d["DR_MV_MOD_ABS"])

    def _moving(self):
        return self.dr["check_motion"]() != 0

    def watch_move(self, pos, vel, base, what):
        """amovel 로 가며 힘 감시. |ΔF| > 한계면 정지하고 ForceLimit."""
        fmax = self.p["prec_force_max_n"]
        self.log.info(f"{what} → X {pos[0]:.1f} Y {pos[1]:.1f} Z {pos[2]:.2f} ({vel:g} mm/s, 힘 감시 {fmax:g} N)")
        self._amovel(pos, vel)
        time.sleep(0.05)
        t_end = time.monotonic() + abs(max(abs(a - b) for a, b in zip(pos[:3], self._pos()[:3]))) / max(vel, 0.1) + 10.0
        while self._moving():
            f = self.force()
            if f is not None:
                mag = sum((a - b) ** 2 for a, b in zip(f[:3], base[:3])) ** 0.5
                if mag > fmax:
                    self.stop()
                    raise ForceLimit(f"{what}: 힘 {mag:.1f} N > {fmax:g} N — 정지")
            if time.monotonic() > t_end:
                self.stop()
                raise RuntimeError(f"{what}: 시간 초과로 정지")

    def _pos(self):
        return list(self.dr["get_current_posx"](self.dr["DR_BASE"])[0])

    # ----- 재기 -----
    def probe_point(self, x, y, z_top, z_low, ori, z0=None):
        """한 점 재기 → {x, z_contact, stop_reason, z_min}. 힘 한계면 ForceLimit.
        z0: 천천히 재기 시작하는 높이 (None = z_top). 거기서 이미 닿아 있으면 None 을 돌려줌 → measure 가 z_top 부터 다시."""
        p = self.p
        self.line([x, y, z_top, *ori], p["prec_point_vel"], f"재기 x {x:.0f}: 시작 높이로")
        base = self.tare()
        fz0 = base[2]
        z0 = z_top if z0 is None else min(z_top, z0)
        near = z0 < z_top - 0.01
        if near and not self._near(x, y, z0, ori, base):
            return self._again(x, y, z_top, ori, "빠른 하강 중 힘 증가")
        self._amovel([x, y, z_low, *ori], p["prec_probe_vel"])
        air_hi, air_lo = z0 - p["prec_air_skip_mm"], z0 - p["prec_air_mm"] - p["prec_air_skip_mm"]
        zs, fzs, why, over = [], [], "floor", 0
        t_end = time.monotonic() + (z0 - z_low) / max(p["prec_probe_vel"], 0.1) + 15.0
        t_chk = time.monotonic()
        try:
            while True:
                f = self.force()
                z = self.z_now()
                now = time.monotonic()
                if f is not None:
                    zs.append(z)
                    fzs.append(f[2])
                    mag = sum((a - b) ** 2 for a, b in zip(f[:3], base[:3])) ** 0.5
                    if near and z > air_lo:     # 공중이어야 할 구간: 처음 0.5 mm 평균보다 최근 0.3 mm 평균이 크면 이미 닿은 것
                        head = [v for zz, v in zip(zs, fzs) if air_hi - 0.5 < zz <= air_hi]
                        tail = [v for zz, v in zip(zs, fzs) if zz <= air_hi - 0.5 and zz < z + 0.3]
                        if mag > p["prec_force_max_n"] / 2 or (len(head) >= 3 and len(tail) >= 3
                                                               and sum(tail) / len(tail) - sum(head) / len(head) >= p["prec_near_n"]):
                            self.stop()
                            why = "near"
                            break
                    if mag > p["prec_force_max_n"]:
                        self.stop()
                        why = f"force {mag:.1f}"
                        break
                    air = [v for zz, v in zip(zs, fzs) if air_lo < zz <= air_hi]
                    if len(air) >= 3 and z <= air_lo:
                        ref = sum(air) / len(air)
                        over = over + 1 if rising(zs, fzs, ref, p["prec_stop_n"], p["prec_rise_n"]) else 0
                        if over >= int(p["prec_n_stop"]):
                            self.stop()
                            why = "stop_n"
                            break
                if z <= z_low + 0.3 or now - t_chk > 0.5:
                    t_chk = now
                    if not self._moving():
                        break
                if now > t_end:
                    self.stop()
                    why = "timeout"
                    break
        finally:
            time.sleep(0.3)
        if why == "near":
            return self._again(x, y, z_top, ori, "시작부터 닿아 있음")
        air = [v for zz, v in zip(zs, fzs) if air_lo < zz <= air_hi] or [fz0]
        ref = sum(air) / len(air)
        below = [i for i, zz in enumerate(zs) if zz <= air_lo]
        zc = fp.find_contact_back([zs[i] for i in below], [fzs[i] - ref for i in below], why)
        pt = {"x": x, "z_contact": None if zc is None else round(zc, 3), "stop_reason": why,
              "z_min": round(min(zs), 3) if zs else None, "n": len(zs)}
        self.log.info(f"재기 x {x:.0f}: 닿은 z {'없음' if zc is None else f'{zc:.2f}'} (멈춘 이유 {why}, 최저 z "
                      f"{pt['z_min']}, 샘플 {len(zs)}개)")
        self.line([x, y, z_top, *ori], p["prec_up_vel"], f"재기 x {x:.0f}: 위로")
        if why.startswith("force"):
            raise ForceLimit(f"재기 x {x:.0f}: 힘 한계 ({why} N) — 정지")
        return pt

    def _near(self, x, y, z0, ori, base):
        """재기 시작 높이(앞 점 + 6 mm)까지 빠르게. 힘이 한계의 절반을 넘으면 정지하고 False."""
        self._amovel([x, y, z0, *ori], self.p["prec_near_vel"])
        time.sleep(0.05)
        t_end = time.monotonic() + 15.0
        while self._moving():
            f = self.force()
            if f is not None and sum((a - b) ** 2 for a, b in zip(f[:3], base[:3])) ** 0.5 > self.p["prec_force_max_n"] / 2:
                self.stop()
                return False
            if time.monotonic() > t_end:
                self.stop()
                raise RuntimeError(f"재기 x {x:.0f}: 시작 높이로 내려가다 시간 초과")
        return True

    def _again(self, x, y, z_top, ori, why):
        self.log.info(f"재기 x {x:.0f}: {why} → 원래 높이에서 다시 잼")
        self.line([x, y, z_top, *ori], self.p["prec_up_vel"], f"재기 x {x:.0f}: 위로")
        return None

    def measure(self, xs, y, floor_z, ori, phase, area_ko):
        """xs 를 차례로 재기. 반환 점 목록."""
        p = self.p
        z_top, z_low = floor_z + p["prec_probe_dz"], floor_z + p["prec_floor_margin"]
        prev, pts = None, []            # prev = 앞 점 높이 (빈 곳이면 하한, 못 쟀으면 None → 원래 높이부터)
        for k, x in enumerate(xs):
            self.gate()
            self.status(phase=phase, step=k, steps=len(xs), msg=f"{area_ko} 높이 재기 {k + 1}/{len(xs)} (x {x:.0f})")
            z0 = None if prev is None or p["prec_near_mm"] <= 0 else prev + p["prec_near_mm"]
            pt = self.probe_point(x, y, z_top, z_low, ori, z0)
            if pt is None:
                self.gate()
                pt = self.probe_point(x, y, z_top, z_low, ori)
            pts.append(pt)
            prev = pt["z_contact"] if pt["z_contact"] is not None else z_low if pt["stop_reason"] == "floor" else None
        self.status(step=len(xs))
        return pts

    # ----- 쓸기 -----
    def sweep(self, sweeps, y, floor_z, ori, area_ko, on_stroke):
        """계획 쓸기 목록 실행. 지금 위치는 진입 높이 근처라고 본다. on_stroke(k, dur) 는 쓸기 시작·끝 알림."""
        p = self.p
        z_in = floor_z + p["prec_entry_dz"]
        z_up = z_in + p["prec_lift_mm"]
        for k, s in enumerate(sweeps, 1):
            self.gate()
            x0, x1, z = float(s["x0"]), float(s["x1"]), float(s["z"])
            if not (floor_z + 1.0 <= z < z_in):
                raise RuntimeError(f"쓸기 {k}: 날 z {z:.2f} 가 범위({floor_z + 1.0:.1f} ~ {z_in:.1f}) 밖")
            self.status(phase="sweep", msg=f"{area_ko} 쓸기 {k}/{len(sweeps)} (x {x0:.0f} → {x1:.0f}, 날 z {z:.2f})")
            c = self._pos()
            if abs(c[0] - x0) > 0.5 or abs(c[1] - y) > 0.5:     # 다른 x: 들어서 옮긴 뒤 진입 높이로
                if c[2] < z_up - 0.5:
                    self.line([c[0], c[1], z_up, *c[3:]], p["prec_air_vel"], f"쓸기 {k}: 들기")
                self.line([x0, y, z_up, *ori], p["prec_shift_vel"], f"쓸기 {k}: 출발 x 위로")
            self.line([x0, y, z_in, *ori], p["prec_air_vel"], f"쓸기 {k}: 진입 높이로")
            base = self.tare()
            self.watch_move([x0, y, z, *ori], p["prec_z_vel"], base, f"쓸기 {k}: 날 높이로 내림")
            on_stroke(k, abs(x1 - x0) / max(p["prec_drag_vel"], 0.1))
            self.watch_move([x1, y, z, *ori], p["prec_drag_vel"], base, f"쓸기 {k}/{len(sweeps)}")
            on_stroke(k, None)
            self.line([x1, y, z_up, *ori], p["prec_air_vel"], f"쓸기 {k}: 들기")

    # ----- 인도 하나 전체 -----
    def run_area(self, y, floor_z, ori, area_ko, on_stroke):
        """재기 → 계획 → 쓸기 → (다시 재기). 반환 결과 dict. 지금 위치는 이 인도 위 공중이라고 본다."""
        p = self.p
        c = fp.flat_config(floor_z, start_dz=p["prec_entry_dz"], flat_planner=p["prec_planner"],
                           flat_robust_iters=int(p["prec_robust_iters"]), flat_robust_search=p["prec_search"],
                           flat_anneal_iters=int(p["prec_anneal_iters"]), flat_anneal_max_s=float(p["prec_anneal_max_s"]), flat_poll=self.poll)
        xs = fp.probe_xs(c)
        res = {"area": area_ko, "floor_z": floor_z, "xs": xs}
        before_pts = self.measure(xs, y, floor_z, ori, "measure", area_ko)
        before = fp.summarize(before_pts, floor_z)
        res["before_points"], res["before"] = before_pts, _brief(before)
        if before["n"] < 3:
            raise RuntimeError(f"{area_ko}: 잴 수 있는 점이 {before['n']}개라 계획을 못 세움")
        self.status(phase="plan", msg=f"{area_ko} 쓸기 계획 계산 중 (σ {before['sd']:.2f} mm, {before['n']}점)", before_sd=round(before["sd"], 2))
        pl = fp.make_plan(before_pts, c)
        self.gate()     # 계산 중에 온 일시정지·취소
        rb = pl["info"].get("robust", {})
        if rb.get("search_error"):
            self.log.warning(f"{area_ko} 담금질을 못 써서 {rb['search']} 로 계획함: {rb['search_error']}")
        sw = pl["sweeps"]
        res["plan"] = {"planner": pl["info"]["planner"], "T": round(pl["T_plan"], 3),
                       "sweeps": [{k: s[k] for k in ("x0", "x1", "z", "label")} for s in sw],
                       "predict_sd": pl["predict"]["sd"], "predict_ens": pl["predict"]["ens"], "robust": rb}
        self.log.info(f"{area_ko} 계획 {pl['info']['planner']} {rb.get('search', '')}: 쓸기 {len(sw)}번, 목표 높이 {pl['T_plan']:.2f}, "
                      f"예상 σ {before['sd']:.2f} → {pl['predict']['sd']:.2f} (12가지 가정 평균 {pl['predict']['ens']['sd_mean']}, "
                      f"가장 나쁜 {pl['predict']['ens']['sd_worst']})")
        for k, s in enumerate(sw, 1):
            self.log.info(f"  쓸기 {k}: x {s['x0']:.0f} → {s['x1']:.0f}, 날 z {s['z']:.2f}")
        self.status(phase="sweep", passes=len(sw), pass_done=0, predict_sd=pl["predict"]["sd"])
        self.sweep(sw, y, floor_z, ori, area_ko, on_stroke)
        if p["prec_remeasure"]:
            after_pts = self.measure(xs, y, floor_z, ori, "remeasure", area_ko)
            after = fp.summarize(after_pts, floor_z)
            res["after_points"], res["after"] = after_pts, _brief(after)
            if after["n"]:
                self.log.info(f"{area_ko} 평탄화 전 σ {before['sd']:.2f} → 후 σ {after['sd']:.2f} mm ({after['n']}점)")
        return res


def _brief(s):
    if not s.get("n"):
        return {"n": 0}
    return {"n": s["n"], "mean": round(s["mean"], 3), "sd": round(s["sd"], 3), "range": round(s["max"] - s["min"], 3)}
