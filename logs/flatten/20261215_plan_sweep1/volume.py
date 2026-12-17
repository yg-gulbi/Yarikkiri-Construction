"""평소 모래 양과 이번 지도 비교: 윗면 재기(스크래퍼 V5 TCP 275.3) 로그마다 평균 높이"""
import glob,os,sys
sys.path.insert(0,'../../ws_cobot1/src/paving_flatten')
from paving_flatten.surface_report import analyze,trap_mean
for d in sorted(glob.glob('2026121[45]_*_s04_surf'.replace('2026121[45]','202612*'))):
    if d<'20261213': continue
    try:
        r=[q for q in analyze(d)['rows'] if q.get('z')]; xs=[q['x'] for q in r]; zs=[q['z'] for q in r]
        if len(xs)>=5 and max(xs)-min(xs)>200: print(d,len(xs),f'x {min(xs):.0f}~{max(xs):.0f} T {trap_mean(*zip(*sorted(zip(xs,zs)))):.2f} 최저 {min(zs):.2f} 최고 {max(zs):.2f}')
    except Exception as e: print(d,'x',e)
