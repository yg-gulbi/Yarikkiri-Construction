"""팀 Notion 문서 DB에 트러블슈팅 2건 생성 (이미지 업로드 포함). 토큰은 기록하지 않음.
python3 notion_publish.py publish | verify"""
import json, os, sys, time, uuid, urllib.request, urllib.error
sys.path.insert(0, '/home/yg-gulbi/.config/ai-agents/skills/notion_helper/scripts')
_c = os.getcwd(); os.chdir('/tmp'); import notion_tool as n; os.chdir(_c)
HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.abspath(os.path.join(HERE, '../../../docs/parts/flatten/troubleshooting/img'))
DB = 'aaba62bb32db82669dd48153989dbf5a'
H = {'Authorization': f'Bearer {n.NOTION_TOKEN}', 'Notion-Version': '2022-06-28'}
LOG = open(os.path.join(HERE, 'notion_publish.log'), 'a')
def L(s):
    LOG.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {s}\n"); LOG.flush(); print(s)
def api(method, path, body=None, raw=None, ctype='application/json'):
    h = dict(H); data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    if data is not None: h['Content-Type'] = ctype
    for a in range(5):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request('https://api.notion.com/v1' + path, data=data, headers=h, method=method), timeout=90))
        except urllib.error.HTTPError as e:
            msg = e.read().decode()[:500]
            if e.code in (429, 500, 502, 503, 504) and a < 4: L(f'RETRY {path} {e.code}'); time.sleep(2 + 3 * a); continue
            L(f'ERROR {method} {path} {e.code} {msg}'); raise
def upload(name):
    p = os.path.join(IMG, name)
    fu = api('POST', '/file_uploads', {'filename': name, 'content_type': 'image/png'})
    b = uuid.uuid4().hex
    body = (f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\nContent-Type: image/png\r\n\r\n').encode() + open(p, 'rb').read() + f'\r\n--{b}--\r\n'.encode()
    up = api('POST', f"/file_uploads/{fu['id']}/send", raw=body, ctype=f'multipart/form-data; boundary={b}')
    L(f"upload {name} {os.path.getsize(p)} B status={up.get('status')}"); return fu['id']
def rt(t, bold=False, code=False, link=None, color='default'):
    d = {'type': 'text', 'text': {'content': t}, 'annotations': {'bold': bold, 'code': code, 'color': color}}
    if link: d['text']['link'] = {'url': link}
    return d
def P(*r): return {'type': 'paragraph', 'paragraph': {'rich_text': list(r)}}
def H3(t): return {'type': 'heading_3', 'heading_3': {'rich_text': [rt(t)]}}
def B(*r): return {'type': 'bulleted_list_item', 'bulleted_list_item': {'rich_text': list(r)}}
def N(*r): return {'type': 'numbered_list_item', 'numbered_list_item': {'rich_text': list(r)}}
def CALL(emoji, color, *r): return {'type': 'callout', 'callout': {'icon': {'type': 'emoji', 'emoji': emoji}, 'color': color, 'rich_text': list(r)}}
def CODE(t, lang='python'): return {'type': 'code', 'code': {'language': lang, 'rich_text': [rt(t)]}}
def IMGB(fid, cap): return {'type': 'image', 'image': {'type': 'file_upload', 'file_upload': {'id': fid}, 'caption': [rt(cap)]}}
def T(rows):
    return {'type': 'table', 'table': {'table_width': len(rows[0]), 'has_column_header': True, 'has_row_header': False,
            'children': [{'type': 'table_row', 'table_row': {'cells': [[rt(c)] for c in r]}} for r in rows]}}
GH = 'https://github.com/yg-gulbi/c-1/blob/bdc5d382d6d4d9391b9d3ca016d550bc970cc6e4/docs/parts/flatten/'
GL = 'https://github.com/yg-gulbi/c-1/tree/d87b506fabe705271f7f518bcd4f77e2a254c8cd/logs/flatten/'
ENV = B(rt('환경: ', True), rt('Ubuntu 24.04, ROS 2 Jazzy, M0609 + RG2 실물. 로봇 드라이버는 서버 PC, 평탄화 측정 노드(surface_probe·drag_probe)는 노트북에서 Wi-Fi 너머로 실행'))

def page1(ids):
    return [
        CALL('💡', 'blue_background', rt('한 줄 요약: ', True), rt('높이 지도를 잴 때 로봇의 힘 값이 0.3~2.9초 늦게 도착해서(Wi-Fi), 날이 그 사이 더 내려가 안전정지하거나 측정이 중간에 끊겼다. '
            '→ 끊기면 하강을 멈추는 코드, 멈춤 기준 2 → 1 N·안전 한계 10 → 20 N 변경, 그리고 측정 코드를 서버 PC로 옮겨 센싱 속도를 맞춰 해결했다.')),
        CALL('✅', 'green_background', rt('상태: 해결', True), rt(' — 서버 PC 실행 뒤 측정 끊김 정지 0번 (사용자 확인). 서버 PC 실행 로그 수치는 이 문서에 아직 첨부하지 않았다.')),
        H3('🗺️ 0. 배경 — 높이 지도란'),
        P(rt('평탄화 로봇에는 카메라가 없다. 그래서 스크래퍼 날을 자갈에 천천히 내려 "위로 받는 힘"이 오르는 순간의 높이를 기록한다. 이걸 인도를 따라 27점에서 반복하면 높이 지도가 되고, 평균 높이에 맞춰 쓸 계획을 세운다.')),
        IMGB(ids['ts1_1_height_map_method.png'], '왼쪽: 한 점을 재는 방법. 오른쪽: 실제로 잰 27점 지도(실행 155043)와 같은 값을 색으로 펼친 띠(진할수록 높음). 빈 원은 바닥까지 내려가도 안 닿은 빈 곳.'),
        H3('🔍 1. 현상 및 환경'),
        ENV,
        B(rt('기능: ', True), rt('평탄화 높이 지도 (27점 눌러 재기)')),
        B(rt('발생일: ', True), rt('2026-12-12 ~ 12-13 / 발견: 실기 측정 중 지도가 빠지거나 측정이 멈춤')),
        T([['실행', '무슨 일이 있었나'],
           ['12-12 172924 (4점 시험)', 'x 610 점은 z 14.4~11.8 구간을 지나는 동안 힘 값이 끊겨 샘플이 없음 → 윗면 높이를 믿을 수 없음'],
           ['12-13 143720', '첫 점 x 650에서 2.9 s 동안 힘 값이 안 옴 → 그 사이 1.1 mm 더 내려감 → 끊긴 뒤 첫 값 ΔFz 10.2 N(로그상 force 10.4 N) → 안전정지, 지도 0점'],
           ['12-13 151752', '6점 잰 뒤 이동 명령 확인 응답이 2 s 안에 안 와서 move_line 실패로 중단'],
           ['12-13 161536', '22점째 기준값을 잡는 1 s 동안 힘 값 응답 0 → 중단']]),
        IMGB(ids['ts1_2_incident_143720.png'], '실행 143720 첫 점. 위: 날 높이, 아래: 위로 받는 힘 변화. 분홍 구간(2.9 s)은 힘 값이 한 번도 안 들어온 시간이다. 그동안 날은 1 mm/s로 계속 내려갔고, 다시 들어온 첫 값이 이미 10 N을 넘었다.'),
        H3('🧠 2. 근본 원인 분석'),
        P(rt('측정 코드는 "1 mm/s로 내려가라"를 한 번 보내고, 힘 값을 계속 물어보면서 멈출 때를 판단한다. 힘 값이 늦게 오면 판단도 늦어지고 날은 계속 내려간다. 그래서 "값이 왜 늦게 오나"를 확인했다.')),
        IMGB(ids['ts1_3_cause_wifi_latency.png'], '왼쪽: 연결 구조(전: 노트북이 Wi-Fi 너머로 질문 / 후: 서버 PC에서 직접). 오른쪽: 로봇이 멈춰 있는 상태에서 힘 값 읽기와 동작 확인을 11000번 물어본 응답 시간. 대부분 0.01~0.06 s인데 가끔 0.3~2.7 s가 걸린다.'),
        N(rt('응답이 사라지는 게 아니라 늦게 온다: ', True), rt('정지 상태 11000번 중 응답 없음 0, 중앙 14 ms, 0.3 s 넘게 늦은 응답 20번, 최대 2.66 s. 로봇이 정지해 있어도 생긴다 → 로봇 동작 문제가 아니다.')),
        N(rt('끊김 길이가 코드 대기 시간과 같다: ', True), rt('기존 측정 로그 36회의 0.1 s 넘는 끊김 1929번이 0.5~0.6 s, 1.0~1.1 s에 몰렸다. 코드가 읽기 0.5 s, 동작 확인 1.0 s만 기다리고 늦은 응답을 버린 뒤 다시 물어본 흔적이다.')),
        N(rt('연결이 Wi-Fi다: ', True), rt('노트북은 Wi-Fi로 서버 PC(로봇 드라이버)에 연결. ping 150번 손실 0이지만 평균 78 ms, 100 ms 초과 26%, Wi-Fi 절전 켜짐.')),
        P(rt('결론: ', True), rt('Wi-Fi 구간에서 응답이 가끔 초 단위로 늦어져, 하강 판단이 그만큼 늦었다. '), rt('(가설, 미확인: Wi-Fi 패킷 손실 → DDS 재전송이 다음 주기(약 3 s)까지 기다림. 최대가 약 3 s에서 끊기는 모양과 맞는다.)', color='gray')),
        H3('🛠️ 3. 해결 방법 (코드 / 설정 / 실행 위치)'),
        T([['#', '조치', '왜', '커밋'],
           ['1', '멈춤 기준 stop_n 2.0 → 1.0 N', '닿은 뒤 덜 눌러 들어가게. 공중 잡음(σ 중앙 0.067 N)의 약 15배라 공중에서 거짓 멈춤 없음. 기존 로그로 다시 계산하면 닿은 뒤 더 들어간 깊이 평균 0.85 → 0.46 mm (정답 높이 없이 계산한 참고값)', '4b523ff'],
           ['2', '끊김 정지: 내려가는 중 힘 값이 0.1 s 넘게 안 오면 즉시 정지 → 값이 오면 멈춤 판정 후 이어서 하강 (5 s 넘으면 그 점 포기)', '끊긴 동안 "모르고 내려가는" 거리를 막음', 'bd39325'],
           ['3', '안전 한계 10 N(측정)·15 N(쓸기) → 20 N', '끊긴 뒤 첫 값이 순간적으로 튀어 지도 전체가 중단되던 것을 막음. 측정 멈춤은 1 N에서 따로 함', '13cd400'],
           ['4', '기준값 잡을 때 끊기면 최대 5 s 기다림 / 툴·TCP 확인 3회 재시도', '일시적 지연으로 실행이 끝나지 않게', '52ae5bd · 9c34c1e'],
           ['5', 'USB 유선 랜으로 노트북 연결 시도', '→ 실패: 어댑터가 4분에 16번 끊김, 로봇 보호정지(빨간불)', '—'],
           ['6', '측정 코드를 서버 PC(로봇 드라이버와 같은 PC)에서 실행', 'Wi-Fi 구간 자체를 없애 센싱 속도를 맞춤 (근본 해결)', '—']]),
        P(rt('끊김 정지의 동작 (surface_probe.py 설명 그대로):', True)),
        CODE('# 내려가는 중 힘 값이 gap_s(0.1 s) 넘게 안 들어오면 즉시 정지하고,\n# 값이 다시 들어오면 멈춤 판정을 먼저 한 뒤 이어서 내려간다.\n# 끊김이 gap_abort_s(5 s) 넘게 이어지면 그 점을 포기하고 오류로 끝낸다.\n# 안전: 힘 크기가 force_max_n(20 N)을 넘으면 즉시 정지·위로.\nstop_n = 1.0   # ΔFz 가 이 값 이상이면 멈춤 (이전 2.0)', 'python'),
        H3('✅ 4. 검증 결과 및 재발 방지'),
        IMGB(ids['ts1_4_gap_heatmap.png'], '측정점(가로)마다 힘 값이 0.1 s 넘게 끊긴 횟수(색·숫자). 빗금은 중단돼서 못 잰 점(x 560·570은 계획상 측정 안 함). 조치 전 두 번은 초반에 중단, 조치 후(15:50)는 끊겨도 멈췄다 이어가서 27점을 끝까지 쟀다.'),
        T([['실행', '조건', '결과'],
           ['143720', '조치 전 · 노트북 Wi-Fi', '1점째 안전정지, 지도 0점'],
           ['151752', '조치 전 · 노트북 Wi-Fi', '6점 뒤 move_line 실패로 중단'],
           ['155043', '조치 1~4 · 노트북 Wi-Fi', '27점 완료. 끊김 정지 113번(최대 1.99 s), 끊긴 동안 내려간 거리 중앙 0.15 / 최대 0.94 mm, 최대 ΔFz 1.43 N(안전정지 없음)'],
           ['161536', '조치 1~4 · 노트북 Wi-Fi', '22점째 기준값 1 s 동안 응답 0으로 중단 → 코드만으로는 한계'],
           ['서버 PC 실행', '조치 1~6', '측정 끊김 정지 0번 (사용자 확인)']]),
        B(rt('정리: ', True), rt('코드 조치로 Wi-Fi에서도 지도를 끝까지 잴 수 있게 됐지만 끊김 자체는 남았다(최대 0.94 mm 더 내려감). 측정 코드를 서버 PC에서 돌려 끊김을 없앤 것이 근본 해결이다.')),
        B(rt('재발 방지: ', True), rt('① 힘을 계속 읽으며 멈추는 측정은 Wi-Fi 너머로 하지 않는다. ② 끊김이 코드 대기 시간(0.5 s, 1.0 s)과 같은 길이로 몰리면 "응답 지연"을 의심한다. ③ 하강 루프의 끊김 정지는 유선에서도 유지한다. ④ USB 랜 어댑터는 쓰기 전에 커널 로그로 1분 이상 끊김 0을 확인한다.')),
        B(rt('남은 확인: ', True), rt('서버 PC 실행 로그로 끊김 횟수를 수치로 첨부 · Wi-Fi 절전을 끈 상태의 비교(미실행)')),
        H3('📎 원본 자료'),
        B(rt('원인 분석 문서 E18', link=GH + 'evidence/E18_%ED%9E%98%EA%B0%92_%EB%81%8A%EA%B9%80_%EC%9B%90%EC%9D%B8.md'), rt(' · '), rt('응답 시간 측정 로그(gap_cause)', link=GL + '20261213_gap_cause')),
        B(rt('실행 로그: '), rt('143720', link=GL + '20261213_143720_s04_surf'), rt(' · '), rt('155043', link=GL + '20261213_155043_s04_surf'), rt(' · '), rt('161536', link=GL + '20261213_161536_s04_surf')),
        B(rt('그림 생성: 저장소 logs/flatten/20261214_ts_notion/fig.py (같은 폴더 numbers.json에 그림 속 수치)')),
    ]

def page2(ids):
    return [
        CALL('💡', 'blue_background', rt('한 줄 요약: ', True), rt('아무것도 닿지 않았는데 로봇 컨트롤러가 주는 힘 값(A)이 날 위치 x 약 565에서 +4~5 N 계단처럼 뛰었다. '
            '실험으로 "실제 힘이 아니라 관절3 각도 약 57.6°에서 컨트롤러 내부 계산이 바뀌는 것"까지 좁혔고, 그 자리(x 555~575)를 측정·분석에서 빼서 해결했다.')),
        CALL('🟡', 'yellow_background', rt('상태: 우회로 해결', True), rt(' — 지도·깊이 측정은 정상화. 컨트롤러 안에서 정확히 무엇이 바뀌는지는 두산 내부라 확인 불가.')),
        H3('🔍 1. 현상 및 환경'),
        ENV,
        B(rt('기능: ', True), rt('날을 자갈 속에서 당기며 받는 저항(Fx)으로 자갈 양을 읽기 (깊이 신호·높이 지도)')),
        B(rt('발생일: ', True), rt('2026-12-12 / 발견: 깊이 시험 중 저항이 특정 위치부터 갑자기 커짐')),
        IMGB(ids['ts2_1_step_air.png'], '왼쪽: 힘을 읽는 두 방법. 오른쪽: 자갈에 닿지 않는 높이(공중)에서 날을 당긴 기록. 파란 A만 x 약 567에서 갑자기 +4~5 N 뛰고 그 줄이 끝날 때까지 유지된다. 주황 B(관절 토크로 직접 계산)에는 계단이 없다. 회색 = 이후 측정에서 뺀 구간.'),
        B(rt('왜 문제인가: ', True), rt('저항이 뛰면 코드는 "여기 자갈이 많다"로 읽는다 → 높이 지도와 쓸기 계획이 틀어진다. 첫 좌우 쏠림(y_c) 해석도 이 계단 때문에 틀려서 정정했다.')),
        H3('🧠 2. 근본 원인 분석 — 하나씩 지워 가기'),
        N(rt('실제 힘인가? → 아니다. ', True), rt('자갈에 닿지 않는 공중에서 당겨도 같은 크기로 생긴다. 같은 순간 관절 토크로 직접 계산한 B에는 없다. 공중 sweep에서는 A의 Fz에도 약 +3 N 계단이 같이 생겼다.')),
        N(rt('관절 마찰인가? → 아니다. ', True), rt('계단 지점에서 관절 속도 부호가 바뀌지 않고, 관절 외력 토크 변화도 0.15 N·m 안이다. 특이점과도 멀다(손목 q5 91°, 팔꿈치 펴지지 않음).')),
        N(rt('위치(x)에 묶였나, 자세(관절 각도)에 묶였나? → 관절3 각도. ', True), rt('12-12~13 당기기 59줄에서 계단이 생긴 자리를 비교했다.')),
        IMGB(ids['ts2_2_step_q3.png'], '각 점 = 당기기 한 줄에서 계단이 생긴 자리. 세로축은 당긴 높이. 왼쪽(날 위치 x)은 높이마다 558~574 mm로 흩어지지만, 오른쪽(관절3 각도)은 높이와 상관없이 57.47~57.75°의 좁은 띠에 모인다. 회색 막대는 힘 값이 끊긴 동안 계단이 생긴 줄로, 끊기기 전~후 범위가 모두 이 각도를 지난다.'),
        T([['기준', '계단 위치 범위', '표준편차'],
           ['날 위치 x (끊김 없이 잡힌 48줄)', '558.3 ~ 573.9 mm', '3.26 mm'],
           ['관절3 각도 q3 (같은 48줄)', '57.47 ~ 57.75°', '0.062°'],
           ['힘 값 끊김 중에 생긴 11줄', '끊기기 전~후 각도 범위가 11줄 모두 57.6°를 포함', '—']]),
        P(rt('결론: ', True), rt('관절3이 약 57.6°를 지날 때 컨트롤러 내부 외력 추정이 다른 계산으로 바뀐다(전환). 높이 z가 바뀌면 같은 각도가 다른 x에 오기 때문에 x로 보면 흩어져 보였다. 무엇이 전환되는지는 두산 내부라 로그만으로 확인할 수 없다.')),
        H3('🛠️ 3. 해결 방법 (코드 / 설정)'),
        T([['조치', '내용', '이유'],
           ['신호는 A 유지', 'B는 기록만', 'A는 같은 깊이 3줄이 ±7% 안에서 반복. B는 계단은 없지만 공중 잡음이 A의 약 5배'],
           ['당기기 분석에서 계단 구간 제외', 'drag_analysis.BOUNDARY = (555, 575) mm', '계단 전후로 값 기준이 달라짐'],
           ['높이 지도 측정점에서 2점 제외', 'flat_xs: x 650~370, 10 mm 간격 중 560·570 빼고 27점', 'A의 Fz에도 계단이 있어 예방'],
           ['공중 기준선 빼기', '같은 경로를 공중에서 먼저 당긴 값을 뺌', '자세마다 다른 추정 오차 제거']]),
        IMGB(ids['ts2_3_points_excluded.png'], '높이 지도 측정점 배치. 빨간 X 두 점(x 560·570)은 계단 구간이라 재지 않는다.'),
        CODE('# paving_flatten/drag_analysis.py\nBOUNDARY = (555.0, 575.0)   # 신호 A 를 뺄 x 구간 (mm)\n\n# paving_flatten/params.py\n"flat_xs": [650, 640, 630, 620, 610, 600, 590, 580,      # 570·560 없음\n            550, 540, 530, 520, 510, 500, 490, 480, 470, 460,\n            450, 440, 430, 420, 410, 400, 390, 380, 370],', 'python'),
        P(rt('검토했지만 쓰지 않은 안: ', True), rt('제외 기준을 x 대신 관절3 각도(q3 ≥ 57.4°)로 / 당기는 경로를 q3 < 57.4° 쪽으로만 / B 신호로 교체. 지금 작업 높이(z 8~21)에서는 x 제외 구간이 계단을 모두 덮어서 가장 간단한 x 제외를 택했다.', color='gray')),
        H3('✅ 4. 검증 결과 및 재발 방지'),
        B(rt('제외 후 깊이 시험 (실행 174230, 깊이마다 3줄): ', True), rt('A 1 mm 0.51 N, 2 mm 0.71 N (±0.03~0.04), 기울기 0.20 N/mm. 같은 깊이 세 줄이 ±7% 안에서 반복 → 깊이 신호로 사용 결정.')),
        B(rt('남은 한계: ', True), rt('① 높이가 크게 바뀌면 계단 x가 최대 15 mm 움직여 x 제외 구간이 안 맞을 수 있다. ② 계단 크기가 줄마다 약 3~6 N로 달라, 계단 뒤 구간(x < 555)은 기준선 빼기 오차가 크다. ③ 롤러(3차)처럼 공구·자세가 바뀌면 다시 확인해야 한다.')),
        B(rt('재발 방지: ', True), rt('① 힘 값이 위치에 따라 이상하면 TCP 좌표가 아니라 관절 각도와 함께 본다(관절 각도를 항상 로그에 남김). ② 새 공구·경로는 먼저 공중에서 당겨 기준선을 확인한다. ③ 컨트롤러 추정값(A)과 직접 계산값(B)을 같이 기록해 서로 검증한다.')),
        H3('📎 원본 자료'),
        B(rt('분석 문서 E9', link=GH + 'evidence/E9_x565_%EA%B3%84%EB%8B%A8_AB%EC%8B%A0%ED%98%B8.md'), rt(' · '), rt('E12 공중 sweep', link=GH + 'evidence/E12_%EA%B3%B5%EC%A4%91_sweep.md'), rt(' · '), rt('E13 관절3 각도', link=GH + 'evidence/E13_Fx%EA%B3%84%EB%8B%A8_%EA%B4%80%EC%A0%883%EA%B0%81%EB%8F%84.md')),
        B(rt('실행 로그: '), rt('123715 (공중 당기기)', link=GL + '20261212_123715_s04_drag')),
        B(rt('그림 생성: 저장소 logs/flatten/20261214_ts_notion/fig.py (같은 폴더 numbers.json에 그림 속 수치)')),
    ]

PAGES = [('평탄화기능_높이지도_센싱지연_서버이전으로해결', page1, ['ts1_1_height_map_method.png', 'ts1_2_incident_143720.png', 'ts1_3_cause_wifi_latency.png', 'ts1_4_gap_heatmap.png']),
         ('평탄화기능_힘신호_Fx계단_관절3각도_규명', page2, ['ts2_1_step_air.png', 'ts2_2_step_q3.png', 'ts2_3_points_excluded.png'])]

def existing():
    r = api('POST', f'/databases/{DB}/query', {'filter': {'property': '이름', 'title': {'starts_with': '평탄화기능_'}}})
    return {''.join(t['plain_text'] for t in p['properties']['이름']['title']): p for p in r['results']}

def publish():
    ex = existing(); out = {}
    for title, fn, imgs in PAGES:
        if title in ex:
            L(f'SKIP exists {title} {ex[title]["url"]}'); out[title] = ex[title]['url']; continue
        ids = {i: upload(i) for i in imgs}
        blocks = fn(ids)
        pg = api('POST', '/pages', {'parent': {'database_id': DB}, 'icon': {'type': 'emoji', 'emoji': '🛠️'},
                 'properties': {'이름': {'title': [rt(title)]}, '타입': {'select': {'name': '트러블슈팅'}}}, 'children': blocks})
        L(f"created {title} {pg['url']} blocks={len(blocks)}"); out[title] = pg['url']
    json.dump(out, open(os.path.join(HERE, 'notion_pages.json'), 'w'), ensure_ascii=False, indent=1)
    return out

def verify():
    ex = existing(); ok = True
    for title, fn, imgs in PAGES:
        p = ex.get(title)
        if not p: L(f'VERIFY missing {title}'); ok = False; continue
        typ = p['properties']['타입']['select']['name']
        bl = api('GET', f"/blocks/{p['id']}/children?page_size=100")['results']
        nimg = sum(b['type'] == 'image' for b in bl)
        img_ok = all(b['image'].get('file', {}).get('url') for b in bl if b['type'] == 'image')
        L(f"VERIFY {title}: 타입={typ} blocks={len(bl)} images={nimg}/{len(imgs)} image_urls_ok={img_ok}")
        ok &= typ == '트러블슈팅' and nimg == len(imgs) and img_ok
    L(f'VERIFY result={ok}'); return ok

if __name__ == '__main__':
    L(f'start {sys.argv[1:]}')
    if sys.argv[1] == 'publish': print(publish()); verify()
    else: verify()
    L('end')
