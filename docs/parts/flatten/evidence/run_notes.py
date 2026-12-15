"""해석이 없는 실행 폴더에 해석.md(와 샘플이 있으면 run_note.png)를 만든다 (2026-12-15).

AGENTS.md: 성공·실패·중단 모두 원본·해석·시각화를 함께 남겨야 로그 정리가 끝난다.
- 대상: logs/flatten/<실행 ID>/ 중 해석 파일(해석.md, interpretation.md, *report.md, result.md)이 없고
  docs/parts/flatten/ 문서에도 실행 ID가 없는 폴더. 날짜 범위는 --until (기본 20261213).
- 관측 사실은 run.json·events.log·samples.csv·summary.json 에서 그대로 옮긴다.
  원인은 오류 문구로 분류한 것이라 '추정'으로 적고, 근거 문서가 있으면 연결한다.
- 사람이 쓴 해석 파일은 건드리지 않는다. 이 스크립트가 만든 해석.md 는 다시 실행하면 새로 만든다.

python3 docs/parts/flatten/evidence/run_notes.py [--until 20261213] [--dry]   (저장소 루트에서)
실행 기록: logs/flatten/<시각>_evid_notes/
"""
import csv
import glob
import json
import os
import re
import statistics as st
import sys
from datetime import datetime

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))
LOGS = os.path.join(ROOT, 'logs', 'flatten')
DOCS = os.path.join(ROOT, 'docs', 'parts', 'flatten')
sys.path.insert(0, os.path.join(ROOT, 'ws_cobot1', 'src', 'paving_flatten'))
from paving_flatten.run_log import RunLog  # noqa: E402

for f in ('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',):
    if os.path.exists(f):
        font_manager.fontManager.addfont(f)
        plt.rcParams['font.family'] = font_manager.FontProperties(fname=f).get_name()
plt.rcParams.update({'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True,
                     'grid.color': '#e6e6e6', 'font.size': 9, 'figure.dpi': 130})
C1, C2, C3 = '#257de0', '#f47230', '#00b894'

NOTE_FILES = ('해석.md', 'interpretation.md', 'result.md')
GEN = 'run_notes.py'

# (분류 이름, 오류·마지막 문구 정규식, 원인 설명(추정), 근거 문서)
CAUSES = [
    ('dsr_msgs2 import 실패', r"dsr_msgs2", '빌드·실행 터미널에서 ws_dsr install 을 먼저 source 하지 않음 (추정)',
     '실행_환경.md "ws_dsr 를 먼저 source"'),
    ('컨트롤러 서비스 없음', r"서비스 없음|서비스를 찾지 못|서비스가 없다|service unavailable",
     'bringup 이 떠 있지 않거나 디스커버리(도메인·sodshare) 설정이 달라 서비스가 보이지 않음 (추정)', '실행_환경.md'),
    ('툴·TCP 불일치', r"툴/TCP 불일치|툴 무게 선택 실패",
     '펜던트에서 고른 툴 무게·TCP 이름이 노드가 요구하는 이름과 다름. 노드가 움직이기 전에 거부함 (관측)',
     'steps/03_TCP_툴무게.md'),
    ('힘 값 응답 없음', r"read_data_rt 응답 없음",
     '힘 값 서비스 응답이 0.3~2.7 s 늦게 와서 끊김으로 판정 (Wi-Fi, E18 과 같은 현상으로 추정)', 'evidence/E18_힘값_끊김_원인.md'),
    ('직선 이동 거부', r"직선 이동 거부",
     '집는 높이 z 7.5 직선 이동을 컨트롤러가 거부. 같은 시각대 IK 확인(20261213_112435·112703)과 집기 높이 보정으로 이어짐 (추정)',
     'logs 20261213_112703_ikin_check/interpretation.md'),
    ('이동 명령 무시', r"3번 모두 실행되지 않음|도착 확인 실패",
     '이동 명령을 보냈지만 로봇이 움직이지 않음. 직전 정지·모드 상태가 풀리지 않은 것으로 추정 (원인 기록 없음)', '-'),
    ('move_line 실패', r"move_line 실패", 'move_line 서비스가 실패 응답. 컨트롤러 쪽 이유는 로그에 없음 (원인 미확인)', '-'),
    ('힘 한계 정지', r"힘 한계 정지|N > 15\.0 N|force .* N\)",
     '설정한 힘 한계를 넘어 노드가 멈춤. 안전 정지는 정상 동작 (관측). 넘은 원인은 해당 단계 문서 참조', 'steps/09a_간단_평탄화.md'),
    ('시작 위치 검사 거부', r"당기는 끝 x", '시작 x 로 계산한 끝점이 인도 밖이라 움직이기 전에 거부 (검사 정상 동작, 관측)', '-'),
    ('코드 오류 (rclpy 로거)', r"Logger severity", 'rclpy 로거 수준을 다시 바꾸려다 예외. 코드 문제 (관측)', '-'),
]



def has_note(d):
    mine = os.path.join(d, '해석.md')
    if os.path.exists(mine) and f'자동 생성 ({GEN}' in open(mine, encoding='utf-8').read():
        return False   # 이 스크립트가 만든 것은 다시 만든다
    if any(os.path.exists(os.path.join(d, f)) for f in NOTE_FILES):
        return True
    return bool(glob.glob(os.path.join(d, '*report.md')))


def docs_text():
    out = []
    for p in glob.glob(os.path.join(DOCS, '**', '*.md'), recursive=True):
        out.append(open(p, encoding='utf-8').read())
    return '\n'.join(out)


def read_events(d):
    p = os.path.join(d, 'events.log')
    if not os.path.exists(p):
        return []
    ev = []
    for ln in open(p, encoding='utf-8'):
        m = re.match(r'(\S+)\s+(\w+)\s+(.*)', ln.rstrip('\n'))
        if m:
            ev.append((m.group(1), m.group(2), m.group(3)))
    return ev


def t_of(s):
    try:
        return datetime.fromisoformat(s)
    except (TypeError, ValueError):
        return None


def classify(result, ev):
    res = str(result)
    last_msgs = ' '.join(m for _, _, m in ev[-6:])
    text = res + ' ' + ' '.join(m for _, lv, m in ev if lv == 'ERROR')
    waiting = ev and '기다리는 중' in ev[-1][2] if ev else False
    if res == 'ok':
        return '정상 완료', '-', '-'
    if res == 'partial':
        return '일부 완료', '일부 그림 생성 실패 (events.log 의 ERROR 줄)', '-'
    for name, pat, why, ref in CAUSES:
        if re.search(pat, text):
            return name, why, ref
    if res in ('running', '미종료', 'None'):
        if waiting:
            return '컨트롤러 대기 중 종료', ('컨트롤러 서비스를 기다리다 끝 기록 없이 종료됨. 터미널 강제 종료(Ctrl+C 두 번·창 닫기)로 추정. '
                                       '바로 뒤에 같은 명령을 다시 실행한 경우가 많다'), '실행_환경.md'
        return '종료 기록 없음', '끝 기록(run end)이 없음. 프로세스가 강제 종료된 것으로 추정', '-'
    if res.startswith('user_stop'):
        if waiting or (ev and '기다리는 중' in last_msgs and '사용자 중단' in last_msgs and len(ev) <= 5):
            return '사용자 중단 (컨트롤러 대기 중)', '컨트롤러 연결을 기다리는 동안 사용자가 Ctrl+C. 로봇은 움직이지 않음 (관측)', '-'
        if res == 'user_stop_returned':
            return '사용자 중단 → 반납', '사용자가 Ctrl+C, 노드가 스크래퍼를 받침에 되돌림 (관측). 중단 이유는 로그에 없음', 'steps/09a_간단_평탄화.md "중단 시 반납"'
        return '사용자 중단', '사용자가 Ctrl+C (관측). 중단 이유는 로그에 없음', '-'
    if res == 'error':
        return '오류 (분류 안 됨)', 'events.log 의 ERROR 줄 참조', '-'
    return '기타', '-', '-'


def last_state(ev):
    """마지막으로 지난 단계와 위치 문구."""
    step = next((m for _, _, m in reversed(ev) if re.match(r'\d+\.', m)), None)
    pose = None
    for _, _, m in reversed(ev):
        mm = re.search(r'X (-?[\d.]+) Y (-?[\d.]+) Z (-?[\d.]+)', m) or re.search(r'현재 \[([^\]]+)\]', m)
        if mm:
            pose = mm.group(0)
            break
    return step, pose


def load_samples(d):
    p = os.path.join(d, 'samples.csv')
    if not os.path.exists(p):
        return None, []
    with open(p, encoding='utf-8') as f:
        r = csv.DictReader(f)
        rows = list(r)
        return r.fieldnames, rows


def fcol(rows, *keys):
    for k in keys:
        if rows and k in rows[0]:
            out = []
            for r in rows:
                try:
                    out.append(float(r[k]))
                except (TypeError, ValueError):
                    out.append(None)
            return k, out
    return None, None


def sample_stats(rows):
    tk, t = fcol(rows, 't_rel', 't')
    if not t or len(rows) < 2:
        return None
    tt = [x for x in t if x is not None]
    gaps = [b - a for a, b in zip(tt, tt[1:])]
    s = {'n': len(rows), 'dur': tt[-1] - tt[0], 'rate': (len(tt) - 1) / max(tt[-1] - tt[0], 1e-9),
         'gap_max': max(gaps) if gaps else 0, 'gaps_03': sum(g > 0.3 for g in gaps)}
    for name, keys in (('x', ('tcp_x',)), ('z', ('tcp_z',)), ('fx', ('ext_fx', 'ext_tcp_fx')),
                       ('fz', ('ext_fz', 'ext_tcp_fz')), ('R', ('R',)), ('dfz', ('dfz',))):
        _, v = fcol(rows, *keys)
        if v:
            v = [x for x in v if x is not None]
            if v:
                s[name] = (min(v), max(v), st.mean(v), st.pstdev(v))
    return s


def plot_samples(d, rows, title):
    _, t = fcol(rows, 't_rel', 't')
    panels = [('tcp_x (mm)', ('tcp_x',), C1), ('tcp_z (mm)', ('tcp_z',), C1),
              ('힘 (N)', ('ext_fx', 'ext_tcp_fx'), C2), (None, ('ext_fz', 'ext_tcp_fz'), C3), (None, ('R',), '#555')]
    fig, axs = plt.subplots(3, 1, figsize=(9, 6.2), sharex=True)
    for ax, (lab, keys, c) in zip(axs[:2], panels[:2]):
        k, v = fcol(rows, *keys)
        if v:
            ax.plot(t, v, color=c, lw=1)
        ax.set_ylabel(lab)
    for lab, keys, c in panels[2:]:
        k, v = fcol(rows, *keys)
        if v:
            axs[2].plot(t, v, color=c, lw=0.9, label=k)
    axs[2].set_ylabel('힘 (N)')
    axs[2].legend(frameon=False, fontsize=8, ncol=3)
    axs[2].set_xlabel('시간 (s, 실행 시작 기준)')
    tt = [x for x in t if x is not None]
    for a, b in zip(tt, tt[1:]):   # 0.3 s 넘는 기록 공백
        if b - a > 0.3:
            for ax in axs:
                ax.axvspan(a, b, color='#f2a600', alpha=0.25, lw=0)
    axs[0].set_title(title + '  (노란 띠: 0.3 s 넘는 기록 공백)')
    fig.tight_layout()
    fig.savefig(os.path.join(d, 'run_note.png'), bbox_inches='tight')
    plt.close(fig)


def children(run, info, all_runs):
    """scr_flatten 같은 상위 실행 기간에 시작한 하위 실행."""
    t0, t1 = t_of(info.get('start')), t_of(info.get('end'))
    if not t0:
        return []
    if t1 is None:   # 끝 기록이 없으면 다음 상위 실행 시작 전까지만 (그 뒤 실행은 다음 상위 실행의 것)
        nxt = [r for r in all_runs if r > run and r.endswith(('scr_flatten', 'scr_return'))]
        if nxt:
            try:
                t1 = t_of(json.load(open(os.path.join(LOGS, nxt[0], 'run.json'), encoding='utf-8')).get('start'))
            except (OSError, ValueError):
                pass
    out = []
    for r in all_runs:
        if r == run or r.endswith(('scr_flatten', 'scr_return', 'evid_fig')):
            continue
        try:
            ri = json.load(open(os.path.join(LOGS, r, 'run.json'), encoding='utf-8'))
        except (OSError, ValueError):
            continue
        rs = t_of(ri.get('start'))
        if rs and rs >= t0 and (t1 is None or rs <= t1):
            if t1 is None and (rs - t0).total_seconds() > 1800:
                continue
            out.append((r, ri.get('result')))
    return out


def tool_note(run, d, dry):
    """run.json 이 없는 도구 실행(pytest·그림·지연 측정·맵 게시 등): 결과 파일 목록과 끝부분."""
    files = sorted(f for f in os.listdir(d) if not f.startswith('.') and f != '해석.md')
    texts = [f for f in files if f.endswith(('.txt', '.log', '.md', '.csv')) and os.path.getsize(os.path.join(d, f)) < 2_000_000]
    L = [f'# 해석: {run}', '',
         f'> 자동 생성 ({GEN}, {datetime.now():%Y-%m-%d}). 로봇 노드가 아닌 도구 실행이라 run.json 이 없다. 결과 파일의 끝부분을 옮겼다.', '',
         '## 결과 파일', ''] + [f'- `{f}`' for f in files] + ['']
    for f in texts[:4]:
        tail = open(os.path.join(d, f), encoding='utf-8', errors='replace').read().splitlines()[-12:]
        L += [f'### {f} (끝 12줄)', '', '```'] + [t[:200] for t in tail] + ['```', '']
    imgs = [f for f in files if f.endswith(('.png', '.svg', '.gif'))]
    L += ['## 판정', '',
          '- 시각화: ' + (', '.join(f'`{i}`' for i in imgs) if imgs else '그림 없음 — 위 결과 파일 끝부분이 결과다.'),
          '- 의미·한계: 도구 실행이다. 평탄화 측정값이 아니다. 결과를 쓴 문서는 실행 ID 로 docs/parts/flatten 에서 찾는다.', '']
    if not dry:
        open(os.path.join(d, '해석.md'), 'w', encoding='utf-8').write('\n'.join(L))
    return {'run': run, 'result': '도구', 'cat': '도구 실행', 'samples': 0, 'png': bool(imgs)}


def drag_table(summ):
    L = ['## 줄별 결과 (summary.json)', '', '| 줄 | 깊이 mm | 이름 | 샘플 | R 평균 N | R σ | R 최대 | 기록 공백 |', '|---|---|---|---|---|---|---|---|']
    for s in summ.get('strokes', []):
        a = s.get('stats') or {}
        f = lambda k: '-' if a.get(k) is None else f'{a[k]:.2f}'  # noqa: E731
        L.append(f'| {s.get("stroke")} | {s.get("depth")} | {s.get("label", "-")} | {a.get("n", "-")} | {f("R_mean")} | {f("R_std")} | {f("R_max")} | {s.get("gaps", "-")} |')
    return L + ['']


def note(run, all_runs, doc_txt, dry=False):
    d = os.path.join(LOGS, run)
    if not os.path.exists(os.path.join(d, 'run.json')) and not os.path.exists(os.path.join(d, 'events.log')) or run.endswith(('_pytest_jointlog', '_pytest_tooltcp_jw', '_scen_fig', '_gap_wired', '_MAP_PUBLISH')):
        return tool_note(run, d, dry)
    info = json.load(open(os.path.join(d, 'run.json'), encoding='utf-8')) if os.path.exists(os.path.join(d, 'run.json')) else {}
    ev = read_events(d)
    res = info.get('result') or ('미종료' if not info.get('end') else '?')
    cat, why, ref = classify(res, ev)
    step, pose = last_state(ev)
    cols, rows = load_samples(d)
    s = sample_stats(rows) if rows else None
    cmd = info.get('command', '')
    args = cmd.split('--ros-args', 1)[1].strip() if '--ros-args' in cmd else cmd
    errs = [f'{lv} {m}' for _, lv, m in ev if lv in ('ERROR', 'WARN')]
    kids = children(run, info, all_runs) if run.endswith(('scr_flatten', 'scr_return')) else []
    git = info.get('git', {})

    L = [f'# 해석: {run}', '',
         f'> 자동 생성 ({GEN}, {datetime.now():%Y-%m-%d}). 관측 사실은 로그에서 옮긴 값이다. 원인 칸의 "(추정)"은 오류 문구로 분류한 것이며 확인하지 않았다.', '',
         '## 실행', '',
         '| 항목 | 값 |', '|---|---|',
         f'| 시험 ID | {info.get("test_id") or "-"} |',
         f'| 시작 → 끝 | {info.get("start", "-")} → {info.get("end") or "기록 없음"} |',
         f'| 결과 | `{res}` |',
         f'| 분류 | **{cat}** |',
         f'| 인자 | `{args[:300]}` |',
         f'| 코드 | {git.get("branch", "-")} `{str(git.get("commit", ""))[:7]}`{" (미커밋 변경 있음)" if git.get("status_short") else ""} |', '',
         '## 마지막 상태', '',
         '| 항목 | 값 |', '|---|---|',
         f'| 마지막 단계 | {step or "-"} |',
         f'| 마지막 위치 문구 | {pose or "-"} |',
         f'| 마지막 기록 | {ev[-1][2][:200] if ev else "events.log 없음"} |',
         f'| 샘플 | {len(rows) if rows else 0} 줄 |', '']
    if errs:
        L += ['## 오류·경고 (events.log)', ''] + [f'- `{e[:220]}`' for e in errs[:12]]
        if len(errs) > 12:
            L.append(f'- … 외 {len(errs) - 12} 줄')
        L.append('')
    if kids:
        L += ['## 이 실행이 부른 하위 실행', '', '| 하위 실행 | 결과 | 문서 언급 |', '|---|---|---|']
        L += [f'| `{k}` | {r} | {"있음" if k[:15] in doc_txt else "없음"} |' for k, r in kids]
        L.append('')
    summ_p = os.path.join(d, 'summary.json')
    summ = json.load(open(summ_p, encoding='utf-8')) if os.path.exists(summ_p) else {}
    if summ.get('strokes'):
        L += drag_table(summ)
    if run.endswith('_s04_surf') and summ.get('points'):
        try:
            from paving_flatten import surface_report
            if dry:
                a = surface_report.analyze(d)
            else:
                surface_report.report(d)   # surface_report.md·png (측정 노드가 끝날 때 만드는 것과 같은 표)
                a = surface_report.analyze(d)
            L += ['## 윗면 결과', '', f'- T(사다리꼴 평균) {a["T"]:.2f} mm, 점 {len(a["rows"])}개, 남는 양 {a["pos"]:.0f} / 모자란 양 {-a["neg"]:.0f} mm²',
                  '- 점별 표: `surface_report.md`, 그림: `surface_report.png`', '', '![surface_report](surface_report.png)', '']
        except Exception as e:  # noqa: BLE001
            L += ['## 윗면 결과', '', f'- surface_report 계산 실패: {type(e).__name__}: {e}', '']
    if s:
        L += ['## 샘플 요약', '', '| 값 | 최소 | 최대 | 평균 | σ |', '|---|---|---|---|---|']
        for k in ('x', 'z', 'fx', 'fz', 'R', 'dfz'):
            if k in s:
                a = s[k]
                L.append(f'| {k} | {a[0]:.2f} | {a[1]:.2f} | {a[2]:.2f} | {a[3]:.2f} |')
        L += ['', f'- 길이 {s["dur"]:.1f} s, 평균 {s["rate"]:.0f} Hz, 가장 긴 기록 공백 {s["gap_max"]:.2f} s, 0.3 s 넘는 공백 {s["gaps_03"]}번',
              '- 그림: `run_note.png` (위치 x·z, 힘)', '', '![run_note](run_note.png)', '']
    elif run.endswith('evid_fig'):
        made = [m for _, _, m in ev if '->' in m]
        L += ['## 만든 그림', ''] + [f'- {m}' for m in made] + ['', '- 이 실행의 시각화는 위 그림 자체다 (`docs/parts/flatten/evidence/img/`).', '']
    else:
        L += ['## 누락 범위', '',
              '- 샘플 기록 전에 끝나 시계열 그림이 없다. 위 "마지막 상태" 표가 이 실행의 시각화를 대신한다.', '']
    L += ['## 판정', '',
          '| 항목 | 내용 |', '|---|---|',
          f'| 원인 | {why} |',
          f'| 근거 | {ref} |',
          f'| 의미·한계 | {"정상 완료. 결과 수치는 하위 실행·단계 문서를 본다" if cat == "정상 완료" else "측정값으로 쓰지 않는다. 같은 시각대 다음 실행이 재시도다"} |', '']
    text = '\n'.join(L)
    if not dry:
        with open(os.path.join(d, '해석.md'), 'w', encoding='utf-8') as f:
            f.write(text)
        if s and rows:
            plot_samples(d, rows, f'{run} — {cat}')
    return {'run': run, 'result': res, 'cat': cat, 'samples': len(rows) if rows else 0, 'png': bool(s)}


def main():
    until = sys.argv[sys.argv.index('--until') + 1] if '--until' in sys.argv else '20261213'
    dry = '--dry' in sys.argv
    log = RunLog(LOGS, 'evid', 'notes', 'EVIDENCE', ' '.join(sys.argv), {'until': until, 'dry': dry}, repo=ROOT)
    doc_txt = docs_text()
    all_runs = sorted(r for r in os.listdir(LOGS) if re.match(r'\d{8}_', r) and os.path.isdir(os.path.join(LOGS, r)))
    targets = [r for r in all_runs if r[:8] <= until and not has_note(os.path.join(LOGS, r))
               and r[:15] not in doc_txt and not r.endswith('evid_notes')]
    log.event('INFO', f'대상 {len(targets)}개 (전체 {len(all_runs)}, ≤ {until})')
    out, result = [], 'ok'
    for r in targets:
        try:
            o = note(r, all_runs, doc_txt, dry)
            out.append(o)
            log.event('INFO', f'{r}: {o["cat"]} (샘플 {o["samples"]}, 그림 {o["png"]})')
        except Exception as e:  # noqa: BLE001
            result = 'partial'
            log.event('ERROR', f'{r}: {type(e).__name__}: {e}')
            print(r, 'ERROR', e)
    cats = {}
    for o in out:
        cats[o['cat']] = cats.get(o['cat'], 0) + 1
    log.finish(result, {'targets': len(targets), 'by_cat': cats, 'runs': out})
    print(json.dumps(cats, ensure_ascii=False, indent=1), len(targets))


if __name__ == '__main__':
    main()
