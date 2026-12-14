// C-1 관제 웹 (읽기 전용)
// 백엔드(backend/app/main.py)의 /api/snapshot, /events(SSE), /api/results 를 받아 화면을 그린다.
// 명령을 보내는 경로는 없다. 주소 끝에 ?poll=1 이면 SSE 대신 0.5초마다 다시 받아온다.
// 변경 (2026-12-13, chan): 칸 번호 3 2 1 / 6 5 4 / 9 8 7 (HMI 와 같음), 힘 "정지" → "위험",
//   단차 검사 노드 결과(insp_meas)를 칸 맵에 덮어 표시, 검사 노드 질문(ask)을 알람 칸에 표시, repress = "두드려 넣기"
const SC={IDLE:["#d5d8dc","#17202a"],READY:["#2e86c1","#fff"],CALIB:["#8e44ad","#fff"],RUNNING:["#28b463","#fff"],
PAUSED:["#d4ac0d","#fff"],ALARM:["#e67e22","#fff"],STOPPED:["#7f8c8d","#fff"],ESTOP:["#c0392b","#fff"],DONE:["#1e8449","#fff"]};
const ST={IDLE:"대기",READY:"준비 완료",CALIB:"기준 측정 중",RUNNING:"자동 운전 중",PAUSED:"일시정지",ALARM:"알람",STOPPED:"정지",ESTOP:"비상정지",DONE:"완료"};
const STAGES=["적재대 확인","바닥 평탄화","블록 설치","단차 검사"];
const STG=[["#eaecee","#5d6d7e"],["#28b463","#fff"],["#abebc6","#1e8449"],["#e67e22","#fff"]];
const CELLC=["#eaecee","#f9e79f","#58d68d","#ec7063","#aab7b8"], CELLT=["대기","작업 중","완료","실패","건너뜀"];
const JC={1:"#58d68d",2:"#ec7063",3:"#d2b4de",4:"#f5cba7",5:"#566573"};
const AREAS={upper:"위쪽 인도",lower:"아래쪽 인도",both:"양쪽 인도"};
const ACT={retry:"재시도",skip:"건너뛰기",stop:"정지",remeasure:"보충 후 재측정",repress:"두드려 넣기",replace:"재설치",accept:"그대로 통과",redo:"재측정",use:"그대로 사용",partial:"있는 만큼 진행",refill:"보충 후 재개"};
const $=id=>document.getElementById(id), esc=t=>String(t??"").replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"})[c]);
let live=false,lastMsg=0,lastRes="";
// 칸 번호 = 설치 순서 (protocol.install_order 와 같게): 먼 줄부터, 줄마다 오른쪽→왼쪽 (3 2 1 / 6 5 4 / 9 8 7)
function order(rows,cols,na){const o=[];for(let a=0;a<na;a++)for(let r=0;r<rows;r++)for(let c=cols-1;c>=0;c--)o.push(a*rows*cols+r*cols+c);return o;}
function led(id,on){$(id).style.background=on?"#28b463":"#c0392b";}
function render(d){
 lastMsg=Date.now(); $("upd").textContent=d.time; led("l_task",d.task_ok); led("l_robot",d.robot_ok);
 const s=d.status;
 if(!s||!d.task_ok){$("state").textContent="작업 노드 연결 없음";$("state").style.background="#7f8c8d";}
 if(!s)return;
 const [bg,fg]=SC[s.state]||["#7f8c8d","#fff"]; $("state").textContent=ST[s.state]||s.state; $("state").style.background=d.task_ok?bg:"#7f8c8d"; $("state").style.color=d.task_ok?fg:"#fff";
 $("action").textContent=s.action||"-"; $("hint").textContent=d.hint||"";
 $("stages").innerHTML=STAGES.map((n,i)=>{const[b,f]=STG[s.stage_st[i]];return `<div style="background:${b};color:${f}">${"①②③④"[i]} ${n} <span class="pct">${(d.stage_pct||[])[i]??0}%</span><i class="sbar" style="width:${(d.stage_pct||[])[i]??0}%"></i></div>`}).join("")   // 공정별 진행도 (2026-12-14)
  +`<div style="background:${s.state=="DONE"?"#1e8449":"#eaecee"};color:${s.state=="DONE"?"#fff":"#5d6d7e"}">완료</div>`;
 const p=s.plan, n=p?s.place.cells.length:0, done=s.ok+s.skip;
 $("bar").style.width=(n?100*done/n:0)+"%";
 $("prog").textContent=p?`${done} / ${n} 칸 · 완료 ${s.ok} · 실패 시도 ${s.fail} · 건너뜀 ${s.skip}`+(s.resume?` · 이어서: ${STAGES[s.resume.stage]}${s.resume.cell?" "+s.resume.cell+"번 칸":""}`:""):"시공 계획 없음";
 // 칸 맵 (단차 검사 노드 결과가 있고 크기가 같으면 첫 인도에 그 값을 덮어 보여 줌)
 const im=d.insp_meas, IST={idle:"요청 대기",measuring:"측정 중",deciding:"작업자 선택 대기",done:"검사 끝"};
 $("inspinfo").textContent=im?`[단차 검사 노드 · ${IST[im.state]||im.state}${d.insp_ok?"":" · 연결 끊김"}] ${im.msg||""}`:(d.insp_ok?"단차 검사 노드 대기 중":"");
 if(!p&&im){render_map({rows:im.rows,cols:im.cols,area:"upper",pattern:"grid"},null,im);}
 else if(p)render_map(p,s,im&&im.rows==p.rows&&im.cols==p.cols?im:null);
 else{$("map").innerHTML='<p class="hint">시공 계획 없음</p>';$("legend").innerHTML="";}
 stock(d,s);
}
// 칸 맵: p = 계획(없으면 검사 노드 격자), s = 작업 상태(없을 수 있음), im = 단차 검사 노드 결과(크기가 같을 때만)
function render_map(p,s,im){
  const areas=p.area=="both"?["upper","lower"]:[p.area||"upper"], rc=p.rows*p.cols, no={};
  order(p.rows,p.cols,areas.length).forEach((idx,k)=>no[idx]=k+1);
  const J=i=>im&&i<rc?im.judge[i]:s?s.inspect.judge[i]:0, DZ=i=>im&&i<rc?im.dz[i]:s?s.inspect.dz[i]:null;
  const insp=!s||im&&im.seq>0||s.stage>=3||s.state=="DONE"||s.inspect.judge.some(j=>j>0);
  let h="";
  areas.forEach((a,ai)=>{h+=`<div class="area">${AREAS[a]}</div>`;
   for(let r=0;r<p.rows;r++){h+=`<div class="grid ${p.pattern=="running"&&r%2?"shift":""}" style="--cols:${p.cols};grid-template-columns:repeat(${p.cols},1fr);margin-bottom:5px">`;
    for(let c=0;c<p.cols;c++){const i=ai*rc+r*p.cols+c, st=s?s.place.cells[i]:0, j=J(i), dz=DZ(i);
     let col=CELLC[st], txt=`${no[i]}<br><small>${CELLT[st]}</small>`;
     if(insp&&j>0){col=JC[j]; txt=`${no[i]}<br><small>${j==5?"미설치":j==4?"측정 실패":(dz==null?"-":(dz>0?"+":"")+dz.toFixed(2))+(j==3?" 통과":"")}</small>`;}
     const cur=s&&i==s.place.current||(im&&i<rc?i==im.current:s&&i==s.inspect.current);
     h+=`<div class="cell ${cur?"cur":""}" style="background:${col};${j==5&&insp?"color:#fff":""}">${txt}</div>`;}
    h+="</div>";}});
  $("map").innerHTML=h+`<div class="robot">▼ 로봇 쪽</div>`;
  $("legend").innerHTML=(insp?[["#58d68d","합격"],["#ec7063","불합격"],["#d2b4de","통과(작업자)"],["#f5cba7","측정 실패"],["#566573","미설치"]]
   :CELLC.map((c,i)=>[c,CELLT[i]])).map(([c,t])=>`<span style="background:${c};${c=="#566573"?"color:#fff":""}">${t}</span>`).join("");
}
// 적재 기둥 · 알람 · 로봇 · 이벤트 · 결과 (작업 상태 s 가 있을 때)
function stock(d,s){
 // 적재 기둥
 const m=d.stock_meas, k=m?{counts:m.counts,heights:m.heights,failed:m.failed,current:m.current,next:null,
   need:s.plan?s.stock.need:m.need}:Object.assign({},s.stock); let ph="";
 // 12-13: 설치 중에는 '필요' = 아직 놓을 칸(대기 0 + 실패 3). 처음 개수와 비교해 설치 중 '부족'이 잘못 뜨던 문제
 const pc=(s.place&&s.place.cells)||[]; if(pc.some(c=>c!=0)) k.need=pc.filter(c=>c==0||c==3||(c==1&&s.place.phase=="집기")).length;  // 집기 전 작업 중 칸도 필요
 k.counts.forEach((c,i)=>{const f=(k.failed||[])[i];
  ph+=`<div class="pillar ${i==k.current?"cur":""}"><b>기둥 ${i+1}${i===k.next?" ◀ 다음":""}</b><div class="stack">${"<span></span>".repeat(c||0)}</div>
  <div style="color:${f?"#c0392b":c==null?"#7f8c8d":"#17202a"}">${f?"측정 실패":c==null?"측정 전":c+"개 · "+k.heights[i].toFixed(1)+" mm"}</div></div>`;});
 $("pillars").innerHTML=ph;
 const have=k.counts.reduce((a,c)=>a+(c||0),0), meas=k.counts.some(c=>c!=null);
 $("stockinfo").textContent=(m?"[재고 측정] ":"")+(meas?(k.need?`적재 ${have}개 / 필요 ${k.need}개${have<k.need?" ⚠ 부족":""}`:`적재 ${have}개`):`필요 ${k.need}개 (측정 전)`)
  +(m&&m.state=="measuring"?" · 측정 중…":"")+(m&&m.failed.some(x=>x)?" (측정 실패 기둥은 세지 않음)":"");
 // 알람
 const ia=d.insp_meas&&d.insp_ok&&d.insp_meas.ask?{...d.insp_meas.ask,msg:"[단차 검사] "+d.insp_meas.ask.msg,unit:d.insp_meas.ask.unit||""}:null;
 const a=s.alarm||ia||(s.config_error?{code:"CONFIG_INVALID",msg:s.config_error+" → 파일을 고친 뒤 작업 노드를 다시 실행",actions:[]}:null);
 if(a){const e=d.alarm_e[a.code]; let t=`[${e?e+" ":""}${a.code}]`+(a.cell?` ${a.cell}번 칸`:"");
  if(a.value!=null&&a.limit!=null)t+=a.unit=="개"?` · 보유 ${a.value}개 / 필요 ${a.limit}개`:a.unit=="mm"?` · ${a.value>0?"+":""}${a.value} mm (허용 ±${a.limit} mm)`:` · ${a.value} ${a.unit} (한계 ${a.limit} ${a.unit})`;
  $("alarm").className="bad"; $("alarm").innerHTML=`<b>${esc(t)}</b><br>${esc(a.msg)}<br><small>선택지 (HMI 에서 처리): ${(a.actions||[]).map(x=>ACT[x]||x).join(" · ")}</small>`;}
 else{$("alarm").className="ok";$("alarm").textContent="알람 없음";}
 $("robot").innerHTML=`상태 <b>${esc(s.robot_state)}</b><br>그리퍼 <b>${s.gripper_closed?"닫힘":"열림"}</b> · 속도 <b>${s.speed_pct??"-"} %</b><br>`+
  `힘 <b class="${s.force>=d.force_danger?"ERROR":s.force>=d.force_warn?"WARN":""}">${s.force.toFixed(1)} N</b> (경고 ${d.force_warn} / 위험 ${d.force_danger} N) · 툴 높이 ${s.height.toFixed(1)} mm`+   // 힘 표시선 고정 (2026-12-14)
  (s.calib?`<br>바닥 Z ${s.calib.floor_z.toFixed(2)} mm · 블록 두께 ${s.calib.block_t.toFixed(2)} mm`:"<br>기준 미측정");
 $("events").innerHTML=d.events.slice().reverse().map(e=>`<div class="${e.level}">${e.t} ${e.by_user?"[사용자] ":""}${esc(e.text)}</div>`).join("");
 // 결과 (끝났을 때와 처음 한 번만 다시 받음)
 const rk=d.result_time||"live"; if(rk!=lastRes||!d.result_time&&s.state!="IDLE"&&Math.random()<0.1){lastRes=rk;loadResults();}
}
function loadResults(){fetch("/api/results?format=json").then(r=>r.json()).then(r=>{
 $("restime").textContent=r.time?`마지막 완료 작업: ${r.time}`:"아직 끝난 작업 없음 (지금 진행 중인 값)";
 $("res").innerHTML=r.rows.map(x=>`<tr><td>${x.cell}</td><td>${x.area}</td><td>${x.row}</td><td>${x.col}</td><td>${x.install}</td>
 <td>${x.dz_mm==null?"-":x.dz_mm.toFixed(2)}</td><td style="${x.by_user?"font-weight:700;color:#7d3c98":""}">${x.judge}${x.by_user?" ★":""}</td></tr>`).join("");}).catch(()=>{});}
function connect(){const es=new EventSource("/events");
 es.onopen=()=>{live=true};es.onmessage=e=>render(JSON.parse(e.data));es.onerror=()=>{live=false};}
function poll(){fetch("/api/snapshot").then(r=>r.json()).then(d=>{live=true;render(d);}).catch(()=>{live=false;}).finally(()=>setTimeout(poll,500));}
setInterval(()=>led("l_web",live&&Date.now()-lastMsg<2000),500);
// 기본은 SSE(서버가 밀어줌, 끊기면 자동 재연결). 주소 끝에 ?poll=1 이면 0.5초마다 다시 받아오기
if(location.search.includes("poll"))poll();else{fetch("/api/snapshot").then(r=>r.json()).then(render).catch(()=>{});connect();}
