"""힘 값 튐 제거 필터 (2026-12-14, 사용자 제안: 이상치 제거 + 기준 범위 안 값만 힘으로 인정 → 1 N 판정).

최근 win 샘플 중앙값과 비교해 범위(band) 밖으로 혼자 튄 샘플은 중앙값으로 바꾼다 (Hampel 방식, 창은 원래 값으로 채움).
범위 밖이 창의 절반 넘게 이어지면 중앙값도 따라 올라가 바꾸지 않으므로 실제 닿음은 살아남는다.
  - 1~2샘플 튐: 제거. 계단처럼 올라가는 닿음: 약 2샘플(50 Hz, 1 mm/s 에서 0.04 mm) 늦게 통과. 천천히 오르는 값: 그대로.
  - band = max(k × 1.4826 × MAD(공중 값), floor_n). 공중 값을 주기 전에는 floor_n.
  - 값이 끊긴 뒤에는 reset() 으로 창을 비우고, 창에 min_fill 개가 찰 때까지 None (판정에 쓰지 않음).
근거: logs/flatten/20261214_v2_filter_study/해석.md (251점 중 닿기 전 +1 N 튐 35개, 길이 1~2샘플 34개)
"""
import statistics as st
from collections import deque


def robust_center(vals):
    """(중앙값, MAD×1.4826). 공중 기준을 평균·σ 대신 튐에 강한 값으로 잡는다."""
    m = st.median(vals)
    return m, 1.4826 * st.median(abs(v - m) for v in vals)


class SpikeFilter:
    def __init__(self, win=5, k=3.0, floor_n=0.3, min_fill=3):
        self.buf = deque(maxlen=win)
        self.k, self.floor_n, self.min_fill = k, floor_n, min_fill
        self.band = floor_n
        self.n_replaced = 0

    def set_scale(self, air_vals):
        if len(air_vals) >= 3:
            self.band = max(self.k * robust_center(air_vals)[1], self.floor_n)

    def reset(self):
        self.buf.clear()

    def __call__(self, x):
        self.buf.append(x)
        if len(self.buf) < self.min_fill:
            return None
        m = st.median(self.buf)
        if abs(x - m) > self.band:
            self.n_replaced += 1
            return m
        return x
