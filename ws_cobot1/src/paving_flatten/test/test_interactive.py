"""interactive:=false (통합 실행) 이면 scraper_pick 이 Enter 를 기다리지 않는지: 모든 input() 이 interactive 검사 바로 아래에 있어야 한다."""
from pathlib import Path

from paving_flatten.params import PARAMS

SRC = Path(__file__).resolve().parents[1] / 'paving_flatten' / 'scraper_pick.py'


def test_default_no_enter():   # 사용자 2026-12-16: 엔터 없이
    assert PARAMS['interactive'] is False


def test_every_input_is_guarded():
    lines = SRC.read_text(encoding='utf-8').splitlines()
    calls = [i for i, ln in enumerate(lines) if 'input(' in ln and not ln.lstrip().startswith('#')]
    assert len(calls) == 3
    for i in calls:
        above = '\n'.join(lines[max(0, i - 4):i])
        assert 'p["interactive"]' in above, f'scraper_pick.py:{i + 1} input() 이 interactive 검사 없이 호출됨'
