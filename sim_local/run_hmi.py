"""가상 검증: HMI 를 안전 감시(guard) 끄고 실행 (git 에 올리지 않음).
에뮬레이터 TCP·자세가 실물과 달라 J3 등에 걸려서, 사이클 흐름 확인용으로만 끈다. 실물에서는 절대 쓰지 않는다."""
import paving_hmi.guard as G
_init = G.Guard.__init__


def _off(self, *a, **k):
    _init(self, *a, **k)
    self.enabled = False      # 각도·각속도·힘·외력 감시 모두 끔 (가상 전용)


G.Guard.__init__ = _off
import paving_hmi.hmi_main as H
_win = H.MainWindow.__init__


def _win_off(self, *a, **k):
    _win(self, *a, **k)
    self.chk_guard.setChecked(False)   # 화면의 [감시] 체크도 꺼진 상태로 보이게


H.MainWindow.__init__ = _win_off
H.main()
