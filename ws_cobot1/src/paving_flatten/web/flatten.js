'use strict';
const S = { status: null, map: null, plan: null, truth: null, samples: [], strokeId: null, live: null };
const $ = (id) => document.getElementById(id);

function log(msg) {
  const el = $('log');
  el.textContent += new Date().toLocaleTimeString() + ' ' + msg + '\n';
  el.scrollTop = el.scrollHeight;
}

async function send(cmd) {
  const r = await fetch('/api/cmd', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cmd) });
  if (!r.ok) log('명령 실패 ' + r.status);
}

document.querySelectorAll('button[data-cmd]').forEach((b) => b.onclick = () => send({ cmd: b.dataset.cmd }));
$('stop').onclick = () => send({ cmd: 'stop' });

// ---------- 지도 ----------
function color(d, tol) {            // 목표보다 높으면 빨강, 낮으면 파랑, 허용값 안이면 옅게
  const t = Math.max(-1, Math.min(1, d / (2 * tol)));
  const a = Math.abs(t);
  return t > 0 ? `rgba(198,40,40,${0.15 + 0.75 * a})` : `rgba(21,101,192,${0.15 + 0.75 * a})`;
}

function drawMap() {
  const c = $('map'), g = c.getContext('2d');
  g.clearRect(0, 0, c.width, c.height);
  const st = S.status;
  if (!st) return;
  const A = st.area, pad = 30;
  const sx = (c.width - 2 * pad) / (A.x_max - A.x_min), sy = (c.height - 2 * pad) / (A.y_max - A.y_min);
  const X = (x) => pad + (x - A.x_min) * sx, Y = (y) => c.height - pad - (y - A.y_min) * sy;
  const tol = st.tol, rows = A.rows, yMid = (A.y_min + A.y_max) / 2;
  const edges = [...Array(rows + 1).keys()].map((i) => A.x_min + (A.x_max - A.x_min) * i / rows);
  // 모의 정답 높이 (얇은 격자)
  if (S.truth && S.truth.grid && S.map) {
    const gr = S.truth.grid;
    gr.h.forEach((col, i) => col.forEach((h, j) => {
      g.fillStyle = color(h - S.map.target, tol);
      g.globalAlpha = 0.35;
      g.fillRect(X(gr.x0 + i * gr.dx), Y(gr.y0 + (j + 1) * gr.dy), gr.dx * sx + 1, gr.dy * sy + 1);
    }));
    g.globalAlpha = 1;
  }
  // 추정 칸
  if (S.map) {
    S.map.rows.forEach((r) => {
      [[r.h_left, yMid, A.y_max], [r.h_right, A.y_min, yMid]].forEach(([h, y0, y1]) => {
        if (h == null) return;
        g.fillStyle = color(h - S.map.target, tol);
        g.fillRect(X(edges[r.row]) + 2, Y(y1) + 2, (edges[r.row + 1] - edges[r.row]) * sx - 4, (y1 - y0) * sy - 4);
        g.fillStyle = '#000';
        g.font = '12px sans-serif';
        g.fillText(`${(h - S.map.target >= 0 ? '+' : '')}${(h - S.map.target).toFixed(1)}`, X(edges[r.row]) + 8, Y((y0 + y1) / 2) + 4);
        if (r.status !== 'ok') g.fillText('↓', X(edges[r.row + 1]) - 14, Y((y0 + y1) / 2) + 4);
      });
    });
  }
  g.strokeStyle = '#333';
  g.strokeRect(X(A.x_min), Y(A.y_max), (A.x_max - A.x_min) * sx, (A.y_max - A.y_min) * sy);
  g.setLineDash([4, 4]);
  edges.slice(1, -1).forEach((x) => { g.beginPath(); g.moveTo(X(x), Y(A.y_min)); g.lineTo(X(x), Y(A.y_max)); g.stroke(); });
  g.beginPath(); g.moveTo(X(A.x_min), Y(yMid)); g.lineTo(X(A.x_max), Y(yMid)); g.stroke();
  g.setLineDash([]);
  g.fillStyle = '#555';
  g.font = '11px sans-serif';
  g.fillText(`X ${A.x_min}`, X(A.x_min), c.height - 8);
  g.fillText(`${A.x_max}`, X(A.x_max) - 30, c.height - 8);
  g.fillText('로봇 쪽 ←', X(A.x_min), 14);
  // 계획 화살표
  if (S.plan) S.plan.moves.forEach((m, i) => {
    const y = m.type === 'lateral' ? yMid + (m.to === 'right' ? 10 : -10) : yMid;
    g.strokeStyle = m.type === 'lateral' ? '#6a1b9a' : '#2e7d32';
    g.lineWidth = 3;
    g.beginPath(); g.moveTo(X(m.x_from), Y(y)); g.lineTo(X(m.x_to), Y(y)); g.stroke();
    const dir = Math.sign(m.x_to - m.x_from);
    g.beginPath(); g.moveTo(X(m.x_to), Y(y)); g.lineTo(X(m.x_to) - dir * 10, Y(y) - 6); g.lineTo(X(m.x_to) - dir * 10, Y(y) + 6); g.closePath();
    g.fillStyle = g.strokeStyle; g.fill();
    g.fillStyle = '#000'; g.fillText(String(i + 1), X((m.x_from + m.x_to) / 2), Y(y) - 6);
    g.lineWidth = 1;
  });
  // 판 위치
  if (S.live) {
    const w = st.plate_width;
    g.fillStyle = 'rgba(0,0,0,.7)';
    g.fillRect(X(S.live.x) - 2, Y(yMid + w / 2), 4, w * sy);
  }
}

function fillTable() {
  const t = $('cells');
  if (!S.map) { t.innerHTML = ''; return; }
  const truth = S.map.truth && S.map.truth.cells;
  let h = '<tr><th>줄</th><th>왼 추정</th><th>오른 추정</th><th>닿은 높이</th>' + (truth ? '<th>왼 정답</th><th>오른 정답</th>' : '') + '</tr>';
  const f = (v) => v == null ? '-' : (v - S.map.target).toFixed(1);
  S.map.rows.forEach((r) => {
    h += `<tr><td>${r.row}</td><td>${f(r.h_left)}</td><td>${f(r.h_right)}</td><td>${r.z_onset == null ? r.status : (r.z_onset - (S.status.floor || 0)).toFixed(1)}</td>`;
    if (truth) h += `<td>${f(truth[2 * r.row].h)}</td><td>${f(truth[2 * r.row + 1].h)}</td>`;
    h += '</tr>';
  });
  t.innerHTML = h;
  $('mapinfo').textContent = `목표 높이 ${S.map.target.toFixed(2)} (바닥 + ${(S.map.target - (S.status.floor || 0)).toFixed(1)} mm) · 평탄도 ±${S.map.flatness.toFixed(2)} mm · 허용 ±${S.status.tol} · 모래 부족 ${S.map.short ? '예' : '아니오'} · 표 값은 목표 대비 mm`;
}

// ---------- 그래프 ----------
function drawChart() {
  const c = $('chart'), g = c.getContext('2d');
  g.clearRect(0, 0, c.width, c.height);
  const s = S.samples;
  if (!s.length) return;
  const pad = 34, xs = s.map((p) => p.x);
  const x0 = Math.min(...xs), x1 = Math.max(...xs) + 1e-6;
  const rMax = Math.max(1, ...s.map((p) => p.fx));
  const X = (x) => pad + (x - x0) / (x1 - x0) * (c.width - 2 * pad);
  const YR = (v) => c.height - pad - v / rMax * (c.height - 2 * pad) * 0.9;
  const w = (S.status && S.status.plate_width) || 75;
  const YC = (v) => c.height / 2 - v / w * (c.height - 2 * pad);
  g.strokeStyle = '#ccc'; g.beginPath(); g.moveTo(pad, c.height / 2); g.lineTo(c.width - pad, c.height / 2); g.stroke();
  g.strokeStyle = '#000'; g.beginPath();
  s.forEach((p, i) => (i ? g.lineTo(X(p.x), YR(p.fx)) : g.moveTo(X(p.x), YR(p.fx))));
  g.stroke();
  g.fillStyle = '#ef6c00';
  s.forEach((p) => { if (p.y_c != null) g.fillRect(X(p.x) - 1, YC(p.y_c) - 1, 3, 3); });
  g.fillStyle = '#555'; g.font = '11px sans-serif';
  g.fillText(`R 최대 ${rMax.toFixed(2)} N`, pad, 14);
  g.fillText(`x ${x0.toFixed(0)}`, pad, c.height - 8);
  g.fillText(`${x1.toFixed(0)}`, c.width - pad - 24, c.height - 8);
  g.fillText('y_c +왼쪽', c.width - pad - 50, c.height / 2 - 4);
}

function showPlan() {
  const p = S.plan;
  if (!p) { $('planinfo').textContent = '계획 없음'; return; }
  $('planinfo').innerHTML = `목표 ${p.target.toFixed(2)} · 동작 ${p.moves.length}개` +
    (p.blocked_rows && p.blocked_rows.length ? ` · <b>당기기로 못 옮기는 줄 ${p.blocked_rows.join(',')}</b> (allow_push 확인)` : '') + '<br>' +
    p.moves.map((m, i) => `${i + 1}. ${m.type === 'lateral' ? '옆으로(' + m.to + ', yaw ' + m.yaw + '°)' : '줄 ' + m.row + ' → ' + m.to_row} x ${m.x_from.toFixed(0)}→${m.x_to.toFixed(0)} z ${m.z.toFixed(1)} 약 ${m.amount_mm.toFixed(1)} mm`).join('<br>');
}

function render() { drawMap(); fillTable(); drawChart(); showPlan(); }

function onMsg(topic, d) {
  if (topic === 'status') {
    S.status = d;
    $('state').textContent = d.state + (d.busy ? ' (동작 중)' : '');
    $('state').style.background = d.busy ? '#fff59d' : '#e0e0e0';
    $('meta').textContent = `${d.backend} · 바닥 ${d.floor == null ? '미측정' : d.floor.toFixed(2)} · ${d.msg || ''}`;
    $('reset').disabled = d.backend !== 'sim';
    document.querySelectorAll('button[data-cmd]').forEach((b) => { if (b.id !== 'reset' || d.backend === 'sim') b.disabled = d.busy; });
  } else if (topic === 'sample') {
    if (d.stroke !== S.strokeId) { S.strokeId = d.stroke; S.samples = []; }
    S.samples.push(d); S.live = d;
    if (S.samples.length % 3) return;
  } else if (topic === 'stroke') {
    S.live = null;
    $('strokeinfo').textContent = `당기기 ${d.stroke} (${d.tag}) z ${d.z.toFixed(2)} 샘플 ${d.n} 끊김 ${d.gaps} · 칸 저항 ` +
      d.bins.map((b) => b.fx == null ? '-' : b.fx.toFixed(2)).join(' / ');
  } else if (topic === 'map') { S.map = d; }
  else if (topic === 'plan') { S.plan = d; }
  else if (topic === 'truth') { S.truth = d; }
  else if (topic === 'event') { log(`${d.level || d.kind || ''} ${d.msg || JSON.stringify(d)}`); }
  render();
}

fetch('/api/snapshot').then((r) => r.json()).then((snap) => {
  Object.entries(snap).forEach(([k, v]) => onMsg(k, v));
  const es = new EventSource('/events');
  es.onmessage = (e) => { const m = JSON.parse(e.data); onMsg(m.topic, m.data); };
  es.onerror = () => { $('state').textContent = '연결 끊김'; };
});
