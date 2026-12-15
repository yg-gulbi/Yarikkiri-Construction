"""팀 Notion 문서 DB에 v2 힘 판정 데이터 조사 1건 생성(프로젝트 문서) (이미지 업로드 포함). 토큰은 기록하지 않음.
python3 notion_publish.py publish | verify"""
import json, os, sys, time, uuid, urllib.request, urllib.error
sys.path.insert(0, '/home/yg-gulbi/.config/ai-agents/skills/notion_helper/scripts')
_c = os.getcwd(); os.chdir('/tmp'); import notion_tool as n; os.chdir(_c)
HERE = os.path.dirname(os.path.abspath(__file__))
IMG = HERE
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
    p = os.path.join(IMG, name); name = os.path.basename(name)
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
TITLE = '평탄화 2차 · 힘 판정 데이터 조사 (251점 선별·신호 특성)'
IMGS = ['fz_curve_20261213_155043_p10.png', 'overview_grades.png', 'sheets/20261213_161536.png', 'step2_signal.png', 'air_shape.png']

def blocks(ids):
    return [
        CALL('💡', 'blue_background', rt('한 줄 요약: ', True), rt('2차(v2) 높이 측정의 "1 N 닿음 판정"을 다듬기 전에, 이 PC에 있는 실측 251점을 전부 다시 봤다. '
            '판정을 흔드는 것은 짧게 튀는 값이 아니라 ① Wi-Fi 끊김 ② 닿는 모양이 점마다 다름(급함/완만) ③ 일부 점의 출발 직후 흔들림이었다. '
            '튐 제거 필터와 공중 기준 곡선 빼기는 데이터로 확인한 결과 효과가 거의 없어 채택하지 않았다.')),
        CALL('🟡', 'yellow_background', rt('상태: 조사 완료 · 결정 대기', True), rt(' — 3단계(판정 규칙 후보 비교) 전에 "어디를 모래 윗면으로 볼지"를 정해야 한다. 코드는 아직 바꾸지 않았다. 서버 PC 로그는 포함하지 않았다.')),
        H3('🗺️ 0. 배경 — 2차 높이 측정은 어떻게 하나'),
        B(rt('카메라 없이, 스크래퍼 날을 점마다 수직으로 1 mm/s로 내리며 위로 받는 힘(Fz)을 50번/초 읽는다. 인도를 따라 x 650→370, 27점.')),
        B(rt('공중 기준: ', True), rt('출발 뒤 0.5~2.5 mm 구간(아직 공중)의 Fz 평균을 그 점의 기준으로 잡는다.')),
        B(rt('멈춤: ', True), rt('기준 대비 ΔFz ≥ 1 N이 3샘플 연속이면 멈추고, 멈춘 뒤 기록을 거슬러 올라가 "닿은 높이"를 추정한다.')),
        B(rt('주의: ', True), rt('모래 윗면의 "진짜 높이"를 자·카메라로 따로 잰 적은 없다. 아래 모든 비교는 같은 힘 기록 안에서 한 것이다.')),
        IMGB(ids['fz_curve_20261213_155043_p10.png'], '한 점(실행 155043, x 540)의 하강 기록. 가로 = 날 높이(왼쪽 위→오른쪽 아래), 세로 = ΔFz. 파란 띠 = 공중 기준 구간, 회색 세로선 = 힘 값 끊김(Wi-Fi). 오른쪽 확대: 힘은 멈추기 직전 약 0.3 mm(8.3→7.97 mm)에서만 급하게 오른다. 출발 직후(−1.4 N에서 올라오는 중)에 기준 구간이 걸려, 이후 값이 +0.3~0.5 N 떠 있다.'),
        H3('🔍 1. 데이터와 선별 — 251점 중 깨끗한 점은 16점'),
        T([['항목', '값'],
           ['대상', '12-12 17:29 ~ 12-13 16:27 surf 측정 28회 중 25회, 257점, 162,715샘플 (3회는 샘플 없음)'],
           ['A 깨끗', '16점 — 아래 조건에 해당 없음'],
           ['B 주의', '98점 — 정지 1~3 mm 위 끊김 70, 정지 기준 2 N 시절 36, 출발 흔들림 > 2.5 mm 19, 기준 치우침 ≥ 0.3 N 15, 공중 σ > 0.2 N 4 (중복)'],
           ['C 제외', '137점 — 정지 1 mm 위 안 끊김 90, 1 N이 아닌 이유로 정지(바닥·힘 한계) 45, 계산 불가 2']]),
        IMGB(ids['overview_grades.png'], '읽는 법: 가로줄 = 측정 실행 1회(위→아래 시간순), 세로칸 = 날을 내린 x 위치(왼쪽 650 → 오른쪽 370), 칸 하나 = 그 실행에서 잰 점 하나. 초록 A 깨끗 / 주황 B 주의 / 빨강 C 제외. 색은 "기록을 믿을 수 있는지"이며 모래 높이가 아니다.'),
        B(rt('빨강이 전체에 고르게 퍼짐 → ', True), rt('특정 위치 문제가 아니라 Wi-Fi 끊김이 언제 왔느냐의 문제.')),
        B(rt('끊김 바로 뒤 정지 34점: ', True), rt('정지 1 mm 안 끊김 90점 중 34점은 값이 돌아온 지 0.1 s 안에 멈췄다. 값이 안 보이던 동안 이미 닿아 힘이 오른 것 → 정지 높이 신뢰 불가.')),
        B(rt('초록은 오후, 특히 유선 전환 뒤 161536에 가장 많음(6점) → ', True), rt('연결이 안정되면 깨끗한 데이터가 나온다. 서버 PC 실행 결정과 맞는 근거.')),
        B(rt('같은 x를 여러 번 쟀지만 깨끗한 쌍이 드물어, "같은 점 반복 측정 차이"로 규칙을 비교하기는 어렵다.')),
        H3('📈 2. 신호 특성 — 닿는 모양이 두 갈래'),
        IMGB(ids['sheets/20261213_161536.png'], '실행 161536의 22점 전부. 작은 그래프 하나 = 점 하나(제목 색 = 등급). 점3·6·7·8·17은 멈추기 직전까지 평평하다가 급하게 오르고, 점13·14·15·20·22는 2~4 mm에 걸쳐 천천히 오른다.'),
        T([['닿는 모양 (A·B 중 1 N 정지 113점)', '점 수', '특징'],
           ['급함', '24', '정지 1 mm 위까지 평평, 마지막 0.5~1 mm에서 급상승 → 닿은 높이 ≈ 정지 높이'],
           ['완만', '89', '2~4 mm에 걸쳐 오름 → 1 N 기준을 몇 N으로 하느냐에 따라 기록 높이가 1~3 mm 달라질 수 있음']]),
        P(rt('x 위치와 뚜렷한 관계가 없어, 점마다 표면 상태(느슨한 알갱이 유무) 차이로 추정한다(미확정).', color='gray')),
        IMGB(ids['step2_signal.png'], 'A: 출발 뒤 거리별 ΔFz(251점) — 대부분 1 mm 안에 안정(중앙 0.94 mm), 10%는 3.6 mm까지 흔들려 기준 구간(주황)에 걸린다. B: 멈추기 전 6 mm의 ΔFz(1 N 정지 139점) — 중앙값은 3.5 mm 위부터 천천히 올라 마지막 0.7 mm에 급상승(급함·완만 두 무리가 섞인 모양). C: 끊김 뒤 다시 출발할 때 수준 변화 780번 — 대부분 작고(중앙 +0.02 N), 0.2 N 넘는 것 125번.'),
        H3('🧪 3. 검토했지만 채택하지 않은 안'),
        P(rt('① 튐 제거 필터 (최근 5샘플 중앙값과 비교해 혼자 튄 값을 바꿈)', True)),
        B(rt('닿기 전 +1 N 넘게 튄 값은 251점 중 20점에서 35번, 길이 1샘플 18·2샘플 16·3샘플 1. 지금 "3샘플 연속" 규칙이 이미 대부분 막는다.')),
        T([['기존 기록 254점에 다시 적용', '일찍 멈춤(닿기 1 mm 위)', '더 늦게 멈춤 > 0.1 mm', '지금은 멈추는데 안 멈춤'],
           ['지금 규칙', '0', '—', '—'],
           ['필터 + 중앙값 기준', '1 (2.2 mm 일찍)', '9 (최대 0.64 mm)', '3'],
           ['필터 + 평균 기준', '0', '3 (0.12·0.17·0.36 mm)', '0']]),
        B(rt('결론: ', True), rt('개선은 측정되지 않고, 닿기 초반이 튀는 점에서 0.1~0.36 mm 늦게 멈추는 비용만 있었다. 중앙값 기준은 1 N 근처에 평평하게 머무는 신호에서 0.02~0.03 N 차이로 통과 시점을 바꿔 더 나빴다.')),
        P(rt('② 순수 공중 하강 곡선을 기준으로 빼기', True)),
        IMGB(ids['air_shape.png'], '왼쪽: 1 N에 안 닿고 바닥까지 간 42점 — z 11 위는 평평, 10 아래는 +0.4 N까지 올라 순수 공중이 아니라 약한 닿음. 오른쪽: 같은 x를 여러 실행에서 잰 공중 구간 기울기 — 실행마다 ±0.05~0.1 N/mm 흩어지고 x에 따른 일정한 모양이 없다.'),
        B(rt('깨끗한 114점의 공중 구간(정지 4 mm 위까지)은 z 13~20 mm에서 ΔFz −0.05~+0.02 N로 이미 평평 → 빼서 줄일 수 있는 양 약 0.05 N.')),
        B(rt('당기기(drag)에서 공중 기준이 효과가 있었던 것은 x가 100 mm 넘게 움직여 자세·관절3 계단(+4~5 N)이 들어갔기 때문이다. 수직 누르기는 x 고정, z만 10~14 mm라 지울 것이 거의 없다.')),
        H3('✅ 4. 결론과 다음 결정'),
        T([['순위', '1 N 판정을 흔드는 요인', '대응'],
           ['1', 'Wi-Fi 끊김 (C 137점의 주원인)', '측정 노드를 서버 PC에서 실행 (적용됨, 끊김 0 사용자 확인)'],
           ['2', '닿는 모양이 급함/완만 두 갈래', '"어디를 윗면으로 볼지" 정의 후 판정 규칙 비교 (결정 대기)'],
           ['3', '약 10% 점에서 기준 구간이 출발 흔들림 위', '기준 구간 시작 0.5 → 1~1.5 mm (점당 +0.5~1 s) 후보'],
           ['—', '짧은 튐', '지금 3샘플 연속 규칙으로 충분, 필터 미채택']]),
        B(rt('결정할 것 — 윗면 정의: ', True), rt('가) 처음 닿기 시작한 곳(느슨한 알갱이 위, 거슬러 0.2~0.3 N 오른 곳; 지금보다 1~3 mm 높게 기록) / 나) 단단한 층(1 N 근처 정지 높이, 지금 방식에 가까움).')),
        B(rt('다음 단계: ', True), rt('A·B 113점으로 판정 규칙 후보(기준 구간, 정지 힘 0.8/1.0/1.2 N, 연속 3/5샘플)를 급함·완만 무리별로 비교 → 서버 PC에서 쓸기 없이 27점 두 번 측정해 반복 차이 확인.')),
        H3('📎 원본 자료'),
        B(rt('분석 폴더(로컬, 원격 미반영): logs/flatten/20261214_v2_force_study/ — 해석.md, run.log, step1_dataset.py, step1b_screen.py, step2_signal.py, air_shape.py, screen.csv(점별 등급·이유), sheets/(실행 25회 전체 곡선)')),
        B(rt('필터 재생 시험: logs/flatten/20261214_v2_filter_study/ — replay.py, replay_meanref.py, 해석.md')),
        B(rt('원본 측정 로그: logs/flatten/2026121[23]_*_s04_surf/ (samples.csv, summary.json)')),
    ]

def existing():
    r = api('POST', f'/databases/{DB}/query', {'filter': {'property': '이름', 'title': {'equals': TITLE}}})
    return r['results']

def publish():
    ex = existing()
    if ex: L(f"SKIP exists {ex[0]['url']}"); return ex[0]['url']
    ids = {i: upload(i) for i in IMGS}
    b = blocks(ids)
    pg = api('POST', '/pages', {'parent': {'database_id': DB}, 'icon': {'type': 'emoji', 'emoji': '📊'},
             'properties': {'이름': {'title': [rt(TITLE)]}, '타입': {'select': {'name': '프로젝트 문서'}}}, 'children': b})
    L(f"created {TITLE} {pg['url']} blocks={len(b)}")
    json.dump({TITLE: pg['url']}, open(os.path.join(HERE, 'notion_pages.json'), 'w'), ensure_ascii=False, indent=1)
    return pg['url']

def verify():
    ex = existing()
    if not ex: L('VERIFY missing'); return False
    p = ex[0]; typ = p['properties']['타입']['select']['name']
    bl = api('GET', f"/blocks/{p['id']}/children?page_size=100")['results']
    nimg = sum(b['type'] == 'image' for b in bl); ok_url = all(b['image'].get('file', {}).get('url') for b in bl if b['type'] == 'image')
    ok = typ == '프로젝트 문서' and nimg == len(IMGS) and ok_url
    L(f'VERIFY 타입={typ} blocks={len(bl)} images={nimg}/{len(IMGS)} urls_ok={ok_url} result={ok}'); return ok

if __name__ == '__main__':
    L(f'start {sys.argv[1:]}')
    if sys.argv[1] == 'publish': print(publish()); verify()
    else: verify()
    L('end')
