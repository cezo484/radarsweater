"""RadarSweater HTTP server: quality sweater UI + chat + JSON API, stdlib only."""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from agent import (Store, Program, build_brief, score_program,
                   PineconeConnector, LLMConnector, chat_answer)

STORE = Store()
CONNECTOR = PineconeConnector()
LLM = LLMConnector()
SEED = Path(__file__).resolve().parent.parent / "data" / "seed.json"


def ensure_seed():
    if not STORE.programs and SEED.exists():
        for raw in json.loads(SEED.read_text(encoding="utf-8")):
            STORE.upsert(Program(**raw))


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="RadarSweater — a personal bug-bounty radar agent on a Fly.io Sprite, with Pinecone memory and a Gemini chat brain, zero keys on the Sprite.">
<title>RadarSweater — personal bounty radar agent</title>
<style>
:root{
 --bg:#0a120e;--bg2:#101d15;--panel:rgba(24,38,29,.86);--panel2:#1b2c21;
 --text:#f5f1e3;--muted:#a7b8a9;--gold:#f4d35e;--red:#ff6b4a;--green:#35c47c;
 --blue:#4fc3f7;--line:rgba(244,211,94,.16);--chip:#22382a;
 --shadow:0 18px 44px rgba(0,0,0,.42);--radius:18px}
body.light{--bg:#f4eedd;--bg2:#efe4c8;--panel:rgba(255,253,244,.92);--panel2:#f7efda;
 --text:#1c2a20;--muted:#5d6d5f;--line:rgba(120,90,20,.22);--chip:#eee2c0;
 --shadow:0 18px 40px rgba(90,70,20,.18)}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;color:var(--text);line-height:1.6;
 font-family:ui-sans-system,system-ui,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;
 background:
  radial-gradient(900px 420px at 15% -5%,rgba(53,196,124,.20),transparent 60%),
  radial-gradient(820px 400px at 90% 0%,rgba(244,211,94,.16),transparent 60%),
  radial-gradient(700px 500px at 50% 110%,rgba(255,107,74,.12),transparent 60%),
  linear-gradient(180deg,var(--bg),var(--bg2));min-height:100vh}
::selection{background:var(--gold);color:#1c2a20}
:focus-visible{outline:3px solid var(--gold);outline-offset:2px;border-radius:8px}
.sweater{height:16px;background:
 repeating-linear-gradient(90deg,#b3001b 0 26px,#f4d35e 26px 34px,#0b5d1e 34px 60px,#fff8e7 60px 66px);
 box-shadow:0 2px 14px rgba(0,0,0,.35)}
.topbar{max-width:1180px;margin:0 auto;padding:14px 18px 0;display:flex;
 justify-content:space-between;align-items:center;gap:10px}
.brand{font-weight:800;letter-spacing:.4px}.brand span{color:var(--gold)}
header{padding:26px 20px 8px;text-align:center}
h1{font-family:'Comic Sans MS','Chalkboard SE','Segoe Print',cursive;
 font-size:clamp(2.3rem,6.5vw,4rem);margin:0;line-height:1.1;letter-spacing:.5px;
 text-shadow:3px 3px 0 #b3001b,-2px -2px 0 rgba(53,196,124,.75),0 10px 34px rgba(0,0,0,.4)}
.tagline{color:var(--muted);margin:12px auto 0;max-width:700px;font-size:1.02rem}
.tagline b{color:var(--text)}
.lights{display:flex;gap:15px;justify-content:center;margin:20px 0 6px;flex-wrap:wrap}
.lights i{width:12px;height:12px;border-radius:50%;animation:twinkle 1.7s infinite}
.lights i:nth-child(4n+1){background:#ff5252;box-shadow:0 0 14px #ff5252}
.lights i:nth-child(4n+2){background:#ffd740;box-shadow:0 0 14px #ffd740;animation-delay:.42s}
.lights i:nth-child(4n+3){background:#69f0ae;box-shadow:0 0 14px #69f0ae;animation-delay:.84s}
.lights i:nth-child(4n){background:#40c4ff;box-shadow:0 0 14px #40c4ff;animation-delay:1.26s}
@keyframes twinkle{50%{opacity:.22;transform:scale(.78)}}
main{max-width:1180px;margin:0 auto;padding:16px 16px 52px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(158px,1fr));gap:13px;margin:16px 0 18px}
.stat{background:var(--panel);backdrop-filter:blur(8px);border:1px solid var(--line);
 border-top:4px dashed var(--gold);border-radius:var(--radius);padding:16px 18px;
 box-shadow:var(--shadow);animation:rise .55s both;transition:transform .18s}
.stat:hover{transform:translateY(-3px)}
.stat:nth-child(2){animation-delay:.06s}.stat:nth-child(3){animation-delay:.12s}
.stat:nth-child(4){animation-delay:.18s}.stat:nth-child(5){animation-delay:.24s}
.stat b{font-size:1.85rem;display:block;line-height:1.15;font-variant-numeric:tabular-nums}
.stat span{color:var(--muted);font-size:.86rem}
.stat .ico{font-size:1.05rem;margin-right:6px}
@keyframes rise{from{opacity:0;transform:translateY(12px)}}
.grid{display:grid;grid-template-columns:1.55fr 1fr;gap:17px;align-items:start}
@media(max-width:900px){.grid{grid-template-columns:1fr}}
.card{background:var(--panel);backdrop-filter:blur(8px);border:1px solid var(--line);
 border-radius:var(--radius);padding:20px;margin-bottom:17px;box-shadow:var(--shadow);
 animation:rise .55s both}
.card h2{margin:0 0 14px;font-size:1.16rem;display:flex;align-items:center;gap:8px}
.card h2 .sub{margin-left:auto;font-size:.78rem;color:var(--muted);font-weight:500}
.sticky{position:sticky;top:14px}@media(max-width:900px){.sticky{position:static}}
.toolbar{display:flex;flex-wrap:wrap;gap:9px;margin-bottom:14px}
input,select,button{font:inherit;border-radius:11px;border:1px solid var(--line);
 background:var(--panel2);color:var(--text);padding:10px 13px}
input::placeholder{color:var(--muted)}
input[type=search]{flex:1;min-width:170px}
button{cursor:pointer;background:linear-gradient(180deg,#3ed186,#27a866);color:#fff;
 border:none;font-weight:700;transition:transform .13s,filter .13s,box-shadow .13s;
 box-shadow:0 6px 16px rgba(39,168,102,.35)}
button:hover:not(:disabled){filter:brightness(1.1);transform:translateY(-1px)}
button:active:not(:disabled){transform:translateY(0)}
button:disabled{opacity:.55;cursor:wait}
button.ghost{background:var(--chip);color:var(--text);box-shadow:none;font-weight:600}
.prog{position:relative;border:1px solid var(--line);border-left:6px solid var(--green);
 border-radius:14px;padding:14px 16px;margin-bottom:11px;background:var(--panel2);
 transition:transform .16s,box-shadow .16s;animation:rise .45s both}
.prog:hover{transform:translateY(-2px);box-shadow:0 14px 26px rgba(0,0,0,.28)}
.prog.urgent{border-left-color:var(--red)}
.prog.closed{opacity:.55}
.prog .row{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;align-items:baseline}
.prog h3{margin:0;font-size:1.05rem}
.rank{color:var(--gold);font-weight:800;margin-right:7px}
.reward{color:var(--gold);font-weight:800;font-size:1.08rem;font-variant-numeric:tabular-nums}
.meta{color:var(--muted);font-size:.89rem;margin-top:5px}
.badge{display:inline-block;background:var(--chip);border:1px solid var(--line);
 border-radius:999px;padding:1px 10px;font-size:.78rem;margin:0 6px 4px 0}
.badge.hot{background:var(--red);color:#fff;border-color:transparent;font-weight:700}
.badge.st-researching{color:var(--blue)}.badge.st-waiting,.badge.st-submitted{color:var(--gold)}
.scorebar{height:8px;background:var(--chip);border-radius:99px;margin-top:10px;overflow:hidden}
.scorebar i{display:block;height:100%;width:0;border-radius:99px;
 background:linear-gradient(90deg,var(--green),var(--gold),var(--red));
 transition:width 1s cubic-bezier(.22,1,.36,1)}
ul.clean{list-style:none;padding:0;margin:0}
ul.clean li{padding:8px 0;border-bottom:1px dashed var(--line)}
ul.clean li:last-child{border-bottom:none}
#chatlog{display:flex;flex-direction:column;gap:11px;height:400px;overflow-y:auto;
 padding:6px 3px;margin-bottom:12px;scrollbar-width:thin}
.msg{display:flex;gap:9px;max-width:94%;animation:rise .3s both}
.msg .ava{flex:0 0 30px;height:30px;border-radius:50%;display:grid;place-items:center;
 font-size:.95rem;background:var(--chip);border:1px solid var(--line)}
.msg .bubble{padding:10px 14px;border-radius:16px;white-space:pre-wrap;word-wrap:break-word}
.msg.user{align-self:flex-end;flex-direction:row-reverse}
.msg.user .bubble{background:linear-gradient(180deg,#3ed186,#27a866);color:#fff;
 border-bottom-right-radius:5px}
.msg.bot{align-self:flex-start}
.msg.bot .bubble{background:var(--panel2);border:1px solid var(--line);
 border-bottom-left-radius:5px}
.msg .mode{display:block;margin-top:7px;font-size:.72rem;color:var(--muted)}
.msg.user .mode{color:rgba(255,255,255,.8)}
.typing .bubble{display:inline-flex;gap:6px;align-items:center;padding:15px 17px}
.typing i{width:9px;height:9px;border-radius:50%;background:var(--gold);
 animation:bounce 1.1s infinite}
.typing i:nth-child(2){animation-delay:.18s}.typing i:nth-child(3){animation-delay:.36s}
@keyframes bounce{0%,60%,100%{transform:translateY(0);opacity:.45}
 30%{transform:translateY(-7px);opacity:1}}
.caret::after{content:'▍';color:var(--gold);animation:blink .8s steps(2) infinite}
@keyframes blink{50%{opacity:0}}
.chips{display:flex;flex-wrap:wrap;gap:7px;margin-bottom:11px}
.chip{background:var(--chip);color:var(--text);border:1px solid var(--line);
 border-radius:999px;padding:6px 13px;font-size:.85rem;font-weight:500;box-shadow:none}
.chip:hover{border-color:var(--gold)}
.chatform{display:flex;gap:9px}.chatform input{flex:1;min-width:0}
.status-dot{display:inline-block;width:10px;height:10px;border-radius:50%;
 background:#888;margin-right:8px;vertical-align:baseline}
.status-dot.on{background:var(--green);box-shadow:0 0 9px var(--green);
 animation:pulse 2s infinite}
@keyframes pulse{50%{box-shadow:0 0 3px var(--green)}}
code{background:var(--chip);padding:1px 7px;border-radius:6px;font-size:.85em}
.skel{height:74px;border-radius:14px;margin-bottom:11px;
 background:linear-gradient(100deg,var(--panel2) 40%,var(--chip) 50%,var(--panel2) 60%);
 background-size:200% 100%;animation:shimmer 1.3s infinite}
@keyframes shimmer{to{background-position:-200% 0}}
footer{text-align:center;color:var(--muted);padding:12px 16px 36px;font-size:.9rem}
@media(max-width:560px){.card{padding:16px}#chatlog{height:340px}
 .stat b{font-size:1.5rem}header{padding-top:16px}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style></head><body>
<div class="sweater"></div>
<div class="topbar"><div class="brand">🧶 Radar<span>Sweater</span></div>
<button class="ghost" id="themeBtn" type="button">☀️ Light sweater</button></div>
<header>
<h1>🎄 RadarSweater 🎄</h1>
<p class="tagline">A personal bug-bounty radar agent living on a <b>Fly.io Sprite</b> —
it ranks fresh programs, screams about 72-hour deadlines, tracks reports waiting for
a reply, remembers every daily brief in <b>Pinecone</b>, and chats back with a real
<b>Gemini</b> brain. Every key stays in the Sprites gateway: <b>zero keys on the Sprite</b>.</p>
<div class="lights" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>
</header>
<main>
<section class="stats" id="stats" aria-label="Radar statistics"></section>
<div class="grid">
<div>
<section class="card"><h2>📋 Program radar <span class="sub" id="progCount"></span></h2>
<div class="toolbar">
<input type="search" id="q" placeholder="Search programs, channels, notes…" aria-label="Search programs">
<select id="statusFilter" aria-label="Filter by status">
<option value="">All statuses</option><option>researching</option><option>watching</option>
<option>submitted</option><option>waiting</option><option>closed</option></select>
<select id="sortBy" aria-label="Sort programs">
<option value="score">Sort: score</option><option value="reward">Sort: reward</option>
<option value="deadline">Sort: deadline</option><option value="name">Sort: name</option></select>
</div>
<div id="programs"><div class="skel"></div><div class="skel"></div><div class="skel"></div></div>
</section>
<section class="card"><h2>➕ Add a program</h2>
<form id="addForm" class="toolbar">
<input name="name" placeholder="Program name" required style="flex:1;min-width:150px">
<input name="reward_usd" type="number" min="0" placeholder="Reward USD" style="width:130px">
<input name="deadline" type="date" aria-label="Deadline">
<select name="status"><option>watching</option><option>researching</option>
<option>submitted</option><option>waiting</option></select>
<button type="submit">Add to radar</button></form>
<p class="meta" id="addMsg" role="status"></p></section>
<section class="card"><h2>🕰️ Waiting for replies</h2><ul class="clean" id="waiting"></ul></section>
</div>
<div>
<section class="card sticky"><h2>💬 Ask RadarSweater
<span class="sub"><button class="ghost" id="clearChat" type="button" style="padding:4px 11px">Clear</button></span></h2>
<div class="chips" id="chips"></div>
<div id="chatlog" aria-live="polite"></div>
<form class="chatform" id="chatForm">
<input id="chatInput" placeholder="Ask about deadlines, rewards, waiting replies…"
autocomplete="off" aria-label="Chat message" maxlength="2000">
<button type="submit" id="sendBtn">Send</button></form>
<p class="meta" id="chatMode"></p></section>
<section class="card"><h2>⏰ Deadlines (72h)</h2><ul class="clean" id="deadlines"></ul></section>
<section class="card"><h2>🔔 Reminders</h2><ul class="clean" id="reminders"></ul>
<form id="remForm" class="chatform" style="margin-top:11px">
<input name="text" placeholder="New reminder…" required><button type="submit">Add</button></form>
</section>
<section class="card"><h2>🔌 Sprites connectors</h2>
<p><span class="status-dot" id="pineDot"></span>Pinecone memory: <b id="pineState">checking…</b><br>
<span class="meta" id="pineDetail"></span></p>
<p><span class="status-dot" id="llmDot"></span>Chat model: <b id="llmState">checking…</b><br>
<span class="meta" id="llmDetail"></span></p>
<p class="meta">API keys on this Sprite: <b>none</b> — the gateway holds them.</p>
<p class="meta">API: <code>GET /api/brief</code> <code>GET /api/programs</code>
<code>POST /api/chat</code> <code>GET /api/connector</code> <code>GET /health</code></p>
<button class="ghost" id="copyBrief" type="button">📋 Copy today's brief</button>
<span class="meta" id="copyMsg" role="status"></span>
</section>
</div></div>
</main>
<div class="sweater"></div>
<footer>Built for Fly.io Hack-mas 2026 🎁 Grand Prize quality, Ugliest Sweater looks.</footer>
<script>
const $=s=>document.querySelector(s);
let PROGRAMS=[],BRIEF=null;
const fmt$=v=>'$'+Number(v||0).toLocaleString('en-US',{maximumFractionDigits:0});
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const rich=s=>esc(s).replace(/\*\*(.+?)\*\*/g,'<b>$1</b>');
function daysLeft(d){if(!d)return null;
 return Math.round((new Date(d+'T00:00:00Z')-new Date(new Date().toISOString().slice(0,10)+'T00:00:00Z'))/864e5)}
async function load(){
  const [brief,programs,conn]=await Promise.all([
    fetch('/api/brief').then(r=>r.json()),
    fetch('/api/programs').then(r=>r.json()),
    fetch('/api/connector').then(r=>r.json())]);
  BRIEF=brief;PROGRAMS=programs;
  renderStats();renderPrograms();renderSide();renderConn(conn);
}
function countUp(el,target,format){
  const t0=performance.now(),dur=850;
  (function tick(t){const k=Math.min(1,(t-t0)/dur),e=1-Math.pow(1-k,3);
    el.textContent=format(target*e);if(k<1)requestAnimationFrame(tick);})(t0);
}
function renderStats(){
  const t=BRIEF.totals;
  const items=[['🎯',t.open,'open programs',v=>Math.round(v)],
    ['💰',t.nominal_reward_usd,'nominal rewards',v=>fmt$(v)],
    ['🕰️',BRIEF.waiting_replies.length,'waiting for replies',v=>Math.round(v)],
    ['⏰',BRIEF.deadlines_72h.length,'deadlines ≤ 72h',v=>Math.round(v)]];
  $('#stats').innerHTML=items.map(([ico,,label])=>
    `<div class="stat"><b><span class="ico">${ico}</span><span class="num">0</span></b><span>${label}</span></div>`).join('')
    +`<div class="stat"><b>📅 ${esc(BRIEF.date)}</b><span>daily brief</span></div>`;
  document.querySelectorAll('#stats .num').forEach((el,i)=>
    countUp(el,items[i][1],items[i][3]));
}
function renderPrograms(){
  const q=$('#q').value.toLowerCase(),st=$('#statusFilter').value,sort=$('#sortBy').value;
  let rows=PROGRAMS.filter(({program:p})=>(!st||p.status===st)&&
    (!q||(p.name+' '+p.channel+' '+p.notes).toLowerCase().includes(q)));
  rows.sort((a,b)=>sort==='reward'?b.program.reward_usd-a.program.reward_usd
    :sort==='deadline'?(a.program.deadline||'9999').localeCompare(b.program.deadline||'9999')
    :sort==='name'?a.program.name.localeCompare(b.program.name)
    :b.score-a.score);
  $('#progCount').textContent=rows.length+' of '+PROGRAMS.length+' shown';
  const max=Math.max(1,...rows.map(r=>r.score));
  $('#programs').innerHTML=rows.length?rows.map(({program:p,score},i)=>{
    const d=daysLeft(p.deadline),urgent=d!==null&&d>=0&&d<=3;
    return `<article class="prog${urgent?' urgent':''}${p.status==='closed'?' closed':''}"
      style="animation-delay:${Math.min(i*0.05,0.4)}s"><div class="row">
      <h3><span class="rank">#${i+1}</span>🎄 ${esc(p.name)}</h3>
      <span class="reward">${fmt$(p.reward_usd)}</span></div>
      <div class="meta"><span class="badge st-${esc(p.status)}">${esc(p.status)}</span>
      ${p.channel?`<span class="badge">${esc(p.channel)}</span>`:''}
      ${urgent?`<span class="badge hot">⏰ ${d} day(s) left</span>`
        :p.deadline?`<span class="badge">deadline ${esc(p.deadline)}${d!==null&&d>=0?' · '+d+'d':''}</span>`:''}
      <span class="badge">score ${score}</span></div>
      ${p.notes?`<div class="meta">${esc(p.notes)}</div>`:''}
      <div class="scorebar"><i data-w="${Math.max(4,score/max*100)}"></i></div></article>`;
  }).join(''):'<p class="meta">No programs match. The sweater is empty. 🧶</p>';
  requestAnimationFrame(()=>document.querySelectorAll('.scorebar i')
    .forEach(el=>el.style.width=el.dataset.w+'%'));
}
function renderSide(){
  $('#deadlines').innerHTML=BRIEF.deadlines_72h.length?BRIEF.deadlines_72h.map(d=>
    `<li>⏰ <b>${esc(d.name)}</b> — ${d.days_left} day(s) left (${esc(d.deadline)})</li>`).join('')
    :'<li>No deadlines inside 72 hours. 🎅</li>';
  $('#reminders').innerHTML=BRIEF.due_reminders.length?BRIEF.due_reminders.map(r=>
    `<li>🔔 ${esc(r.text)}</li>`).join(''):'<li>No due reminders. 🦌</li>';
  $('#waiting').innerHTML=BRIEF.waiting_replies.length?BRIEF.waiting_replies.map(n=>
    `<li>🕰️ <b>${esc(n)}</b> <span class="meta">— reply pending</span></li>`).join('')
    :'<li>Nobody is waiting on a reply. 🎁</li>';
}
function renderConn(conn){
  const pine=conn.pinecone||conn,llm=conn.llm||{};
  $('#pineState').textContent=pine.state;$('#pineDetail').textContent=pine.detail||'';
  $('#pineDot').className='status-dot'+(pine.state==='connected'?' on':'');
  const live=llm.state==='connected';
  $('#llmState').textContent=live
    ?(llm.provider+(llm.model?' · '+llm.model:'')+' connected'):'local retrieval mode';
  $('#llmDetail').textContent=live
    ?'Real model answers, grounded in your live radar data and Pinecone memory.'
    :(llm.detail||'');
  $('#llmDot').className='status-dot'+(live?' on':'');
  $('#chatMode').textContent=live
    ?'🟢 Live model chat — answers stream in, grounded in your radar data.'
    :'No LLM connector attached yet, so answers are composed from your live radar data and Pinecone memory (local retrieval mode). Attach Gemini/OpenAI/Anthropic/Cerebras/Ollama in the Fly dashboard and chat upgrades itself.';
}
['q','statusFilter','sortBy'].forEach(id=>$('#'+id).addEventListener('input',renderPrograms));
$('#addForm').addEventListener('submit',async e=>{e.preventDefault();
  const f=new FormData(e.target),body={name:f.get('name'),status:f.get('status')};
  if(f.get('reward_usd'))body.reward_usd=Number(f.get('reward_usd'));
  if(f.get('deadline'))body.deadline=f.get('deadline');
  const r=await fetch('/api/programs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  $('#addMsg').textContent=r.ok?'Added to the radar. 🎄':'Could not add that program.';
  if(r.ok){e.target.reset();load();}});
$('#remForm').addEventListener('submit',async e=>{e.preventDefault();
  const text=new FormData(e.target).get('text');
  await fetch('/api/reminders',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({text,due:new Date().toISOString().slice(0,10)})});
  e.target.reset();load();});
$('#copyBrief').addEventListener('click',async()=>{
  if(!BRIEF)return;
  const lines=[`RadarSweater brief ${BRIEF.date}`,
    `${BRIEF.totals.open} open programs · ${fmt$(BRIEF.totals.nominal_reward_usd)} nominal`,
    'Top: '+BRIEF.top.map(t=>t.program.name).join(', '),
    'Deadlines ≤72h: '+(BRIEF.deadlines_72h.map(d=>d.name).join(', ')||'none'),
    'Waiting: '+(BRIEF.waiting_replies.join(', ')||'none')];
  try{await navigator.clipboard.writeText(lines.join('\n'));
    $('#copyMsg').textContent='Copied. 🎁';}
  catch{ $('#copyMsg').textContent='Clipboard blocked by the browser.'; }});
const themeBtn=$('#themeBtn');
function setTheme(light){document.body.classList.toggle('light',light);
  themeBtn.textContent=light?'🌙 Dark sweater':'☀️ Light sweater';
  try{localStorage.setItem('radarsweater-theme',light?'light':'dark')}catch{}}
themeBtn.addEventListener('click',()=>setTheme(!document.body.classList.contains('light')));
try{setTheme(localStorage.getItem('radarsweater-theme')==='light')}catch{}

/* ---- chat: typing indicator + streaming reveal ---- */
const log=$('#chatlog');
function addMsg(text,who,mode){
  const div=document.createElement('div');div.className='msg '+who;
  div.innerHTML=`<div class="ava">${who==='user'?'🧑':'🧶'}</div><div class="bubble"></div>`;
  const bubble=div.querySelector('.bubble');bubble.innerHTML=rich(text);
  if(mode){const m=document.createElement('span');m.className='mode';
    m.textContent=mode;bubble.appendChild(m);}
  log.appendChild(div);log.scrollTop=log.scrollHeight;return div;
}
function showTyping(){
  const div=document.createElement('div');div.className='msg bot typing';
  div.setAttribute('aria-label','RadarSweater is typing');
  div.innerHTML='<div class="ava">🧶</div><div class="bubble"><i></i><i></i><i></i></div>';
  log.appendChild(div);log.scrollTop=log.scrollHeight;return div;
}
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function streamInto(div,text,mode){
  div.classList.remove('typing');
  const bubble=div.querySelector('.bubble');bubble.innerHTML='';
  const span=document.createElement('span');span.className='caret';bubble.appendChild(span);
  const words=text.split(/(\s+)/);let shown='';
  for(const w of words){shown+=w;span.innerHTML=rich(shown);
    log.scrollTop=log.scrollHeight;await sleep(w.trim()?24:0);}
  span.classList.remove('caret');
  if(mode){const m=document.createElement('span');m.className='mode';
    m.textContent=mode;bubble.appendChild(m);}
  log.scrollTop=log.scrollHeight;
}
let asking=false;
async function ask(message){
  if(asking)return;asking=true;
  addMsg(message,'user');
  $('#sendBtn').disabled=true;
  const typing=showTyping();const started=Date.now();
  let data;
  try{
    const r=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({message})});
    data=await r.json();
  }catch(err){data={answer:'The radar hiccuped reaching the Sprite. Try again in a moment.',mode:'error'};}
  await sleep(Math.max(0,700-(Date.now()-started))); /* let the dots breathe */
  await streamInto(typing,data.answer||'No answer came back.',
    data.mode==='local retrieval'?'local retrieval mode — composed from live radar data + memory'
      :data.mode&&data.mode.startsWith('llm:')?'answered by '+data.mode.slice(4)+' via Sprites gateway'
      :data.mode||'');
  $('#sendBtn').disabled=false;asking=false;$('#chatInput').focus();
  load().catch(()=>{}); /* refresh connector model name + stats */
}
$('#chatForm').addEventListener('submit',e=>{e.preventDefault();
  const v=$('#chatInput').value.trim();if(!v)return;$('#chatInput').value='';ask(v);});
$('#clearChat').addEventListener('click',()=>{log.innerHTML='';greet();});
['What is my top priority?','Any deadlines soon?','Who is waiting for a reply?',
 'How much are my programs worth?','Any reminders due?',
 'Give me today\'s brief in two sentences.'].forEach(q=>{
  const b=document.createElement('button');b.type='button';b.className='chip';b.textContent=q;
  b.addEventListener('click',()=>ask(q));$('#chips').appendChild(b);});
function greet(){addMsg('Ho ho hello! I am **RadarSweater**. Ask me about your programs, deadlines, rewards or reminders — or tap a suggestion above.','bot');}
greet();
load().catch(()=>{$('#programs').innerHTML='<p class="meta">Radar failed to load.</p>';});
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, content_type: str):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj) -> None:
        self._send(code, json.dumps(obj, indent=2).encode(), "application/json")

    def do_GET(self):
        path = urlparse(self.path).path
        ensure_seed()
        if path == "/":
            self._send(200, PAGE.encode(), "text/html; charset=utf-8")
        elif path == "/health":
            self._json(200, {"ok": True, "service": "radarsweater"})
        elif path == "/api/brief":
            brief = build_brief(STORE)
            brief["memory"] = CONNECTOR.remember_brief(brief)
            self._json(200, brief)
        elif path == "/api/programs":
            self._json(200, [{"program": p.__dict__, "score": score_program(p)}
                             for p in STORE.programs])
        elif path == "/api/connector":
            self._json(200, {"pinecone": CONNECTOR.discover(), "llm": LLM.discover()})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self._json(400, {"error": "invalid json"})
        ensure_seed()
        if path == "/api/chat":
            message = str(payload.get("message", ""))[:2000]
            self._json(200, chat_answer(STORE, CONNECTOR, LLM, message))
        elif path == "/api/programs":
            if not payload.get("name"):
                return self._json(400, {"error": "name required"})
            program = STORE.upsert(Program(**{k: payload[k] for k in
                ("name", "reward_usd", "deadline", "channel", "status", "notes")
                if k in payload}))
            self._json(201, {"program": program.__dict__, "score": score_program(program)})
        elif path == "/api/reminders":
            if not payload.get("text"):
                return self._json(400, {"error": "text required"})
            self._json(201, STORE.add_reminder(payload["text"], payload.get("due", "")))
        else:
            self._json(404, {"error": "not found"})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print(f"RadarSweater listening on :{port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
