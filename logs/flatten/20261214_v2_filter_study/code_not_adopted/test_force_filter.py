from paving_flatten.force_filter import SpikeFilter, robust_center


def run(seq, **kw):
    f = SpikeFilter(**kw)
    return [f(v) for v in seq]


def first_stop(out, thr=1.0, n=3):
    c = 0
    for i, v in enumerate(out):
        c = c + 1 if v is not None and v >= thr else 0
        if c >= n:
            return i
    return None


def test_spike_1_and_2_removed():
    for L in (1, 2):
        seq = [0.0] * 10 + [2.5] * L + [0.0] * 10
        out = run(seq)
        assert max(v for v in out if v is not None) < 1.0


def test_step_passes_with_2_sample_lag():
    seq = [0.0] * 10 + [2.0] * 10
    raw = first_stop(seq)
    assert first_stop(run(seq)) - raw == 2


def test_ramp_not_delayed():
    seq = [0.0] * 10 + [0.02 * i for i in range(200)]
    assert first_stop(run(seq)) == first_stop(seq)


def test_repeated_short_spikes_no_stop():   # 1~2샘플 튐이 3샘플 간격으로 반복 (튐이 창 절반을 넘으면 닿음으로 통과함)
    seq = [0.0] * 10 + [1.1, 0.2, 0.1, 0.0, 1.1, 1.2, 0.0, 0.1, 0.2] * 4
    assert first_stop(run(seq)) is None


def test_reset_needs_refill():
    f = SpikeFilter()
    for v in [0.0] * 5:
        f(v)
    f.reset()
    assert f(2.8) is None and f(-2.8) is None


def test_scale_from_air():
    f = SpikeFilter()
    f.set_scale([0.0, 0.02, -0.02, 0.01, -0.01, 5.0])
    assert f.band == 0.3   # 잡음이 작으면 floor
    f.set_scale([0.0, 0.3, -0.3, 0.25, -0.25, 0.2])
    assert abs(f.band - 3 * robust_center([0.0, 0.3, -0.3, 0.25, -0.25, 0.2])[1]) < 1e-9
