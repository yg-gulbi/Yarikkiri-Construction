// 작업 이력 화면 (2026-12-14, chan). /api/runs, /api/runs/<번호> 를 읽어 그린다. 명령 경로 없음 (읽기 전용)
const $=id=>document.getElementById(id);
const esc=t=>String(t??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const AREA={upper:"위 인도",lower:"아래 인도",both:"두 인도"};
const dt=t=>t?t.replace("T"," ").slice(0,19):"-";
const dur=s=>s==null?"진행 중":`${Math.floor(s/60)}분 ${Math.round(s%60)}초`;
const plan=p=>p?`${AREA[p.area]||p.area} ${p.rows}x${p.cols} · 평탄화 ${p.passes}회 · 허용 ${p.tol} mm`:"-";
const resCls=r=>!r?"WARN":r=="완료"?"":"WARN";
let cur=null;

function loadRuns(){
 fetch("/api/runs").then(r=>r.json().then(j=>[r.ok,j])).then(([ok,rows])=>{
  if(!ok){$("err").textContent=rows.error;$("runs").innerHTML="";$("cnt").textContent="0";return;}
  $("err").textContent=""; $("cnt").textContent=rows.length;
  $("runs").innerHTML=rows.length?rows.map(r=>`<tr data-id="${r.id}" class="${r.id==cur?"sel":""}">
   <td>${r.id}</td><td>${dt(r.started_at)}</td><td>${dur(r.duration_s)}</td><td>${esc(plan(r.plan))}</td>
   <td class="${resCls(r.result)}">${esc(r.result||"진행 중")}</td><td>${r.ok??"-"}${r.skip?` (건너뜀 ${r.skip})`:""}</td>
   <td>${r.pass_n} / <span class="${r.fail_n?"ERROR":""}">${r.fail_n}</span></td><td class="${r.alarms?"WARN":""}">${r.alarms}</td></tr>`).join("")
   :`<tr><td colspan="8">기록된 시공이 없습니다</td></tr>`;
  document.querySelectorAll("#runs tr[data-id]").forEach(tr=>tr.onclick=()=>show(+tr.dataset.id));
  if(cur==null&&rows.length)show(rows[0].id);
 }).catch(e=>{$("err").textContent="웹 서버 연결 실패: "+e;});
}

function show(id){
 cur=id; document.querySelectorAll("#runs tr").forEach(tr=>tr.classList.toggle("sel",+tr.dataset.id==id));
 fetch(`/api/runs/${id}`).then(r=>r.json()).then(d=>{
  if(d.error){$("detail").innerHTML=`<h2>시공 #${id}</h2><p class="hint">${esc(d.error)}</p>`;return;}
  const r=d.run, s=d.samples||{}, f=v=>v==null?"-":(+v).toFixed(1);
  $("detail").innerHTML=`<h2>시공 #${r.id} · ${esc(r.result||"진행 중")}</h2>
   <div class="kv"><span>시작</span><b>${dt(r.started_at)}</b><span>끝</span><b>${dt(r.ended_at)}</b>
    <span>걸린 시간</span><b>${dur(r.duration_s)}</b><span>계획</span><b>${esc(plan(r.plan))}</b>
    <span>기준 보정</span><b>${r.calib?`바닥 Z ${r.calib.floor_z} mm · 블록 두께 ${r.calib.block_t} mm`:"-"}</b>
    <span>로봇 데이터</span><b>${s.n||0}개 · J3 ${f(s.j3_min)}~${f(s.j3_max)}° · |J6| 최대 ${f(s.j6_abs_max)}° · 힘 최대 ${f(s.force_max)} N</b></div>
   <p><a class="btn" href="/api/runs/${r.id}/blocks.csv" download>칸별 결과 CSV</a> <a class="btn" href="/api/runs/${r.id}/samples.csv" download>로봇 데이터 CSV</a></p>
   <h2>칸별 결과</h2><table><thead><tr><th>칸</th><th>설치</th><th>단차 dz (mm)</th><th>판정</th><th>시각</th></tr></thead><tbody>
   ${d.blocks.map(b=>`<tr><td>${b.install_no??"-"}</td><td>${esc(b.state)}</td><td>${b.dz_mm==null?"-":(+b.dz_mm).toFixed(2)}</td>
    <td class="${b.judge=="불합격"?"ERROR":b.judge=="합격"?"":"WARN"}">${esc(b.judge||"-")}</td><td>${dt(b.updated_at).slice(11)}</td></tr>`).join("")||`<tr><td colspan="5">없음</td></tr>`}</tbody></table>
   <h2 style="margin-top:12px">알람과 작업자 선택</h2><table><thead><tr><th>발생</th><th>단계</th><th>코드</th><th>내용</th><th>선택</th><th>해제</th></tr></thead><tbody>
   ${d.alarms.map(a=>`<tr><td>${dt(a.raised_at).slice(11)}</td><td>${esc(a.stage)}</td><td class="ERROR">${esc(a.code)}</td>
    <td style="text-align:left">${esc(a.message)}</td><td>${esc(a.action||"-")}</td><td>${dt(a.cleared_at).slice(11)}</td></tr>`).join("")||`<tr><td colspan="6">알람 없음</td></tr>`}</tbody></table>
   <h2 style="margin-top:12px">주요 이벤트 (${d.events.length})</h2>
   <div id="events" style="max-height:320px">${d.events.map(e=>`<div class="${e.level}">${dt(e.ts).slice(11)} ${esc(e.message)}</div>`).join("")}</div>`;
 }).catch(e=>{$("detail").innerHTML=`<h2>시공 #${id}</h2><p class="hint">불러오기 실패: ${esc(e)}</p>`;});
}

$("reload").onclick=e=>{e.preventDefault();loadRuns();if(cur!=null)show(cur);};
loadRuns();
