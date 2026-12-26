"""SweaterTrip HTTP server: quality sweater UI + chat + JSON API, stdlib only."""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from agent import (Store, Trip, plan_trip, build_overview, trip_summary,
                   INTERESTS, PineconeConnector, LLMConnector, chat_answer)

STORE = Store()
CONNECTOR = PineconeConnector()
LLM = LLMConnector()
SEED = Path(__file__).resolve().parent.parent / "data" / "seed.json"


def ensure_seed():
    if not STORE.trips and SEED.exists():
        for raw in json.loads(SEED.read_text(encoding="utf-8")):
            STORE.upsert(Trip(**{k: v for k, v in raw.items()
                                 if k in Trip.__dataclass_fields__}))


PAGE_HEAD = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="SweaterTrip — a personal travel-planner agent on a Fly.io Sprite, with Pinecone trip memory and a Gemini chat brain, zero keys on the Sprite.">
<title>SweaterTrip — personal travel planner agent</title>
"""
PAGE = r"""
<style>
/* Elegant, simple travel design; sweater identity as a light touch. */
:root{--bg:#f7f5f0;--bg2:#efe9dd;--panel:#ffffff;--panel2:#faf8f3;
 --text:#22312b;--muted:#6b7a71;--accent:#0e7c66;--accent2:#c8553d;
 --gold:#d9a441;--line:#e5ded0;--chip:#f1ebdd;
 --shadow:0 10px 30px rgba(50,60,50,.08);--radius:16px}
body.dark{--bg:#101613;--bg2:#161e1a;--panel:#1b2420;--panel2:#212c27;
 --text:#eef2ec;--muted:#9db0a4;--line:#2c3a33;--chip:#26332c;
 --shadow:0 10px 30px rgba(0,0,0,.35)}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;color:var(--text);line-height:1.6;
 font-family:ui-sans-system,system-ui,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;
 background:linear-gradient(180deg,var(--bg),var(--bg2));min-height:100vh}
::selection{background:var(--gold);color:#22312b}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px;border-radius:8px}
.knit{height:8px;background:repeating-linear-gradient(90deg,#b3001b 0 22px,#d9a441 22px 29px,#0e7c66 29px 51px,#fff8e7 51px 56px)}
.topbar{max-width:1120px;margin:0 auto;padding:18px 18px 0;display:flex;
 justify-content:space-between;align-items:center;gap:10px}
.brand{font-weight:800;font-size:1.15rem;letter-spacing:.2px}
.brand span{color:var(--accent)}
.hero{max-width:1120px;margin:0 auto;padding:44px 18px 8px;text-align:center}
.hero h1{font-family:Georgia,'Times New Roman',serif;font-weight:600;
 font-size:clamp(2rem,5.5vw,3.4rem);margin:0;line-height:1.15}
.hero h1 em{color:var(--accent);font-style:italic}
.tagline{color:var(--muted);margin:14px auto 0;max-width:680px;font-size:1.03rem}
.lights{display:flex;gap:14px;justify-content:center;margin:18px 0 4px}
.lights i{width:9px;height:9px;border-radius:50%;animation:twinkle 1.9s infinite}
.lights i:nth-child(4n+1){background:#e4572e}.lights i:nth-child(4n+2){background:#d9a441;animation-delay:.45s}
.lights i:nth-child(4n+3){background:#0e7c66;animation-delay:.9s}.lights i:nth-child(4n){background:#4f86c6;animation-delay:1.35s}
@keyframes twinkle{50%{opacity:.25;transform:scale(.8)}}
main{max-width:1120px;margin:0 auto;padding:18px 16px 52px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:13px;margin:16px 0 18px}
.stat{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);
 padding:16px 18px;box-shadow:var(--shadow);animation:rise .5s both}
.stat b{font-size:1.7rem;display:block;line-height:1.15;font-variant-numeric:tabular-nums}
.stat span{color:var(--muted);font-size:.86rem}
@keyframes rise{from{opacity:0;transform:translateY(10px)}}
.grid{display:grid;grid-template-columns:1.55fr 1fr;gap:17px;align-items:start}
@media(max-width:900px){.grid{grid-template-columns:1fr}}
.card{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);
 padding:20px;margin-bottom:17px;box-shadow:var(--shadow);animation:rise .5s both}
.card h2{margin:0 0 14px;font-size:1.12rem;display:flex;align-items:center;gap:8px}
.card h2 .sub{margin-left:auto;font-size:.78rem;color:var(--muted);font-weight:500}
.sticky{position:sticky;top:14px}@media(max-width:900px){.sticky{position:static}}
.toolbar{display:flex;flex-wrap:wrap;gap:9px;margin-bottom:14px}
input,select,button{font:inherit;border-radius:11px;border:1px solid var(--line);
 background:var(--panel2);color:var(--text);padding:10px 13px}
input::placeholder{color:var(--muted)}input[type=search]{flex:1;min-width:160px}
button{cursor:pointer;background:var(--accent);color:#fff;border:none;font-weight:700;
 transition:filter .13s,transform .13s}
button:hover:not(:disabled){filter:brightness(1.1);transform:translateY(-1px)}
button:disabled{opacity:.55;cursor:wait}
button.ghost{background:var(--chip);color:var(--text);font-weight:600}
label.f{display:flex;flex-direction:column;gap:4px;font-size:.82rem;color:var(--muted);flex:1;min-width:120px}
.interests{display:flex;flex-wrap:wrap;gap:7px;margin:4px 0 12px}
.interests label{background:var(--chip);border:1px solid var(--line);border-radius:999px;
 padding:5px 12px;font-size:.85rem;cursor:pointer}
.interests input{accent-color:var(--accent);margin-right:5px;padding:0}
.trip{border:1px solid var(--line);border-left:5px solid var(--accent);
 border-radius:14px;padding:14px 16px;margin-bottom:11px;background:var(--panel2);
 transition:transform .16s,box-shadow .16s;animation:rise .45s both;cursor:pointer}
.trip:hover{transform:translateY(-2px);box-shadow:var(--shadow)}
.trip .row{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;align-items:baseline}
.trip h3{margin:0;font-size:1.08rem}
.price{color:var(--accent);font-weight:800;font-size:1.08rem}
.meta{color:var(--muted);font-size:.89rem;margin-top:5px}
.badge{display:inline-block;background:var(--chip);border:1px solid var(--line);
 border-radius:999px;padding:1px 10px;font-size:.78rem;margin:0 6px 4px 0}
.day{border:1px solid var(--line);border-radius:14px;padding:14px 16px;margin-bottom:11px;background:var(--panel2)}
.day h3{margin:0 0 6px;font-size:1rem}.day .num{color:var(--accent2);font-weight:800}
.day p{margin:3px 0}.day b{color:var(--muted);font-weight:600;font-size:.85rem}
.bbar{display:grid;grid-template-columns:150px 1fr 90px;gap:10px;align-items:center;margin:7px 0;font-size:.92rem}
.bbar .track{height:9px;background:var(--chip);border-radius:99px;overflow:hidden}
.bbar .track i{display:block;height:100%;width:0;border-radius:99px;
 background:linear-gradient(90deg,var(--accent),var(--gold));transition:width .9s cubic-bezier(.22,1,.36,1)}
.bbar .amt{text-align:right;font-weight:700;font-variant-numeric:tabular-nums}
ul.clean{list-style:none;padding:0;margin:0}
ul.clean li{padding:7px 0;border-bottom:1px dashed var(--line)}
ul.clean li:last-child{border-bottom:none}
#chatlog{display:flex;flex-direction:column;gap:11px;height:390px;overflow-y:auto;
 padding:6px 3px;margin-bottom:12px;scrollbar-width:thin}
.msg{display:flex;gap:9px;max-width:94%;animation:rise .3s both}
.msg .ava{flex:0 0 30px;height:30px;border-radius:50%;display:grid;place-items:center;
 font-size:.95rem;background:var(--chip);border:1px solid var(--line)}
.msg .bubble{padding:10px 14px;border-radius:16px;white-space:pre-wrap;word-wrap:break-word}
.msg.user{align-self:flex-end;flex-direction:row-reverse}
.msg.user .bubble{background:var(--accent);color:#fff;border-bottom-right-radius:5px}
.msg.bot{align-self:flex-start}
.msg.bot .bubble{background:var(--panel2);border:1px solid var(--line);border-bottom-left-radius:5px}
.msg .mode{display:block;margin-top:7px;font-size:.72rem;color:var(--muted)}
.typing .bubble{display:inline-flex;gap:6px;align-items:center;padding:15px 17px}
.typing i{width:9px;height:9px;border-radius:50%;background:var(--accent);animation:bounce 1.1s infinite}
.typing i:nth-child(2){animation-delay:.18s}.typing i:nth-child(3){animation-delay:.36s}
@keyframes bounce{0%,60%,100%{transform:translateY(0);opacity:.45}30%{transform:translateY(-7px);opacity:1}}
.caret::after{content:'▍';color:var(--accent);animation:blink .8s steps(2) infinite}
@keyframes blink{50%{opacity:0}}
.chips{display:flex;flex-wrap:wrap;gap:7px;margin-bottom:11px}
.chip{background:var(--chip);color:var(--text);border:1px solid var(--line);
 border-radius:999px;padding:6px 13px;font-size:.85rem;font-weight:500}
.chip:hover{border-color:var(--accent)}
.chatform{display:flex;gap:9px}.chatform input{flex:1;min-width:0}
.status-dot{display:inline-block;width:10px;height:10px;border-radius:50%;background:#999;margin-right:8px}
.status-dot.on{background:var(--accent);box-shadow:0 0 9px var(--accent)}
code{background:var(--chip);padding:1px 7px;border-radius:6px;font-size:.85em}
.skel{height:70px;border-radius:14px;margin-bottom:11px;
 background:linear-gradient(100deg,var(--panel2) 40%,var(--chip) 50%,var(--panel2) 60%);
 background-size:200% 100%;animation:shimmer 1.3s infinite}
@keyframes shimmer{to{background-position:-200% 0}}
footer{text-align:center;color:var(--muted);padding:12px 16px 36px;font-size:.9rem}
@media(max-width:560px){.card{padding:16px}#chatlog{height:330px}.bbar{grid-template-columns:110px 1fr 76px}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style></head><body>
<div class="knit"></div>
<div class="topbar"><div class="brand">🧶 Sweater<span>Trip</span></div>
<button class="ghost" id="themeBtn" type="button">🌙 Dark</button></div>
<header class="hero">
<h1>Plan the trip. <em>Wear the sweater.</em></h1>
<p class="tagline">A personal travel-planner agent living on a <b>Fly.io Sprite</b> —
tell it a city, a budget and how many days, and it sketches day-by-day plans,
splits your budget, remembers your trips in <b>Pinecone</b>, and chats back with a
real <b>Gemini</b> brain. Every key stays in the Sprites gateway:
<b>zero keys on the Sprite</b>.</p>
<div class="lights" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>
</header>
<main>
<section class="stats" id="stats" aria-label="Trip statistics"></section>
<div class="grid">
<div>
<section class="card"><h2>✈️ Plan a trip</h2>
<form id="planForm">
<div class="toolbar">
<label class="f">City<input name="city" placeholder="Istanbul, Paris, Kyoto…" required></label>
<label class="f">Days<input name="days" type="number" min="1" max="30" value="3" required></label>
<label class="f">Budget (USD)<input name="budget_usd" type="number" min="0" value="900" required></label>
<label class="f">Travellers<input name="travellers" type="number" min="1" max="20" value="1"></label>
<label class="f">Start date<input name="start_date" type="date"></label>
</div>
<div class="interests" id="interests" aria-label="Interests"></div>
<button type="submit">Sketch my plan</button>
<span class="meta" id="planMsg" role="status"></span>
</form>
<div id="planOut" style="margin-top:16px"></div>
</section>
<section class="card"><h2>🧳 Saved trips <span class="sub" id="tripCount"></span></h2>
<div class="toolbar">
<input type="search" id="q" placeholder="Search city, interest, notes…" aria-label="Search trips">
<select id="statusFilter" aria-label="Filter by status">
<option value="">All statuses</option><option>planned</option><option>booked</option>
<option>wishlist</option><option>done</option></select>
<select id="sortBy" aria-label="Sort trips">
<option value="date">Sort: start date</option><option value="budget">Sort: budget</option>
<option value="days">Sort: days</option><option value="city">Sort: city</option></select>
</div>
<div id="trips"><div class="skel"></div><div class="skel"></div></div>
<p class="meta">Tap a trip to see its day-by-day plan again.</p>
</section>
</div>
<div>
<section class="card sticky"><h2>💬 Ask SweaterTrip
<span class="sub"><button class="ghost" id="clearChat" type="button" style="padding:4px 11px">Clear</button></span></h2>
<div class="chips" id="chips"></div>
<div id="chatlog" aria-live="polite"></div>
<form class="chatform" id="chatForm">
<input id="chatInput" placeholder="Plan 3 days in Rome, budget $800…"
autocomplete="off" aria-label="Chat message" maxlength="2000">
<button type="submit" id="sendBtn">Send</button></form>
<p class="meta" id="chatMode"></p></section>
<section class="card"><h2>🔌 Sprites connectors</h2>
<p><span class="status-dot" id="pineDot"></span>Pinecone trip memory: <b id="pineState">checking…</b><br>
<span class="meta" id="pineDetail"></span></p>
<p><span class="status-dot" id="llmDot"></span>Chat model: <b id="llmState">checking…</b><br>
<span class="meta" id="llmDetail"></span></p>
<p class="meta">API keys on this Sprite: <b>none</b> — the gateway holds them.</p>
<p class="meta">API: <code>POST /api/plan</code> <code>GET /api/trips</code>
<code>POST /api/chat</code> <code>GET /api/connector</code> <code>GET /health</code></p>
</section>
</div></div>
</main>
<div class="knit"></div>
<footer>Built for Fly.io Hack-mas 2026 · Grand Prize quality, Ugliest Sweater warmth 🧶</footer>
<script>
const $=s=>document.querySelector(s);
let TRIPS=[],OVERVIEW=null;
const INTERESTS=['history','food','nature','museums','nightlife','shopping','family','photography'];
const fmt$=v=>'$'+Number(v||0).toLocaleString('en-US',{maximumFractionDigits:0});
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const rich=s=>esc(s).replace(/\*\*(.+?)\*\*/g,'<b>$1</b>');
$('#interests').innerHTML=INTERESTS.map(i=>
 `<label><input type="checkbox" name="interest" value="${i}">${i}</label>`).join('');
async function load(){
  const [overview,trips,conn]=await Promise.all([
    fetch('/api/overview').then(r=>r.json()),
    fetch('/api/trips').then(r=>r.json()),
    fetch('/api/connector').then(r=>r.json())]);
  OVERVIEW=overview;TRIPS=trips;
  renderStats();renderTrips();renderConn(conn);
}
function countUp(el,target,format){
  const t0=performance.now(),dur=800;
  (function tick(t){const k=Math.min(1,(t-t0)/dur),e=1-Math.pow(1-k,3);
    el.textContent=format(target*e);if(k<1)requestAnimationFrame(tick);})(t0);
}
function renderStats(){
  const t=OVERVIEW.totals;
  const items=[['✈️',t.planned,'planned trips',v=>Math.round(v)],
    ['📅',t.days,'travel days',v=>Math.round(v)],
    ['💰',t.budget_usd,'planned budget',v=>fmt$(v)],
    ['🌍',t.cities,'cities saved',v=>Math.round(v)]];
  $('#stats').innerHTML=items.map(([ico,,label])=>
    `<div class="stat"><b>${ico} <span class="num">0</span></b><span>${label}</span></div>`).join('')
    +(OVERVIEW.next_trip?`<div class="stat"><b>🧳 ${esc(OVERVIEW.next_trip.city)}</b><span>next trip${OVERVIEW.next_trip.start_date?' · '+esc(OVERVIEW.next_trip.start_date):''}</span></div>`
      :`<div class="stat"><b>🧶 Ready</b><span>plan your first trip</span></div>`);
  document.querySelectorAll('#stats .num').forEach((el,i)=>countUp(el,items[i][1],items[i][3]));
}
function renderTrips(){
  const q=$('#q').value.toLowerCase(),st=$('#statusFilter').value,sort=$('#sortBy').value;
  let rows=TRIPS.filter(t=>(!st||t.status===st)&&
    (!q||(t.city+' '+t.interests.join(' ')+' '+t.notes).toLowerCase().includes(q)));
  rows.sort((a,b)=>sort==='budget'?b.budget_usd-a.budget_usd
    :sort==='days'?b.days-a.days
    :sort==='city'?a.city.localeCompare(b.city)
    :(a.start_date||'9999').localeCompare(b.start_date||'9999'));
  $('#tripCount').textContent=rows.length+' of '+TRIPS.length+' shown';
  $('#trips').innerHTML=rows.length?rows.map((t,i)=>
   `<article class="trip" data-id="${esc(t.id)}" tabindex="0" style="animation-delay:${Math.min(i*0.05,0.4)}s">
    <div class="row"><h3>📍 ${esc(t.city)}</h3><span class="price">${fmt$(t.budget_usd)}</span></div>
    <div class="meta"><span class="badge">${esc(t.status)}</span>
    <span class="badge">${t.days} day(s)</span>
    <span class="badge">${fmt$(t.budget_usd/Math.max(1,t.days))}/day</span>
    ${t.start_date?`<span class="badge">from ${esc(t.start_date)}</span>`:''}
    ${t.interests.map(x=>`<span class="badge">${esc(x)}</span>`).join('')}</div>
    ${t.notes?`<div class="meta">${esc(t.notes)}</div>`:''}</article>`).join('')
   :'<p class="meta">No trips match yet. Sketch one above. ✈️</p>';
  document.querySelectorAll('.trip').forEach(el=>{
    const open=()=>showPlan(TRIPS.find(t=>t.id===el.dataset.id));
    el.addEventListener('click',open);
    el.addEventListener('keydown',e=>{if(e.key==='Enter')open();});});
}
async function showPlan(trip){
  if(!trip)return;
  const r=await fetch('/api/plan',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({trip,save:false})});
  renderPlan(await r.json());
  $('#planOut').scrollIntoView({behavior:'smooth',block:'start'});
}
function renderPlan(p){
  const t=p.trip;
  $('#planOut').innerHTML=
   `<h3 style="margin:4px 0">📍 ${esc(t.city)}${p.country?' · '+esc(p.country):''} — ${t.days} day(s), ${fmt$(t.budget_usd)}
    <span class="meta">(${fmt$(p.per_day_usd)}/day${t.travellers>1?', '+fmt$(p.per_person_per_day_usd)+'/person/day':''})</span></h3>
    ${p.tip?`<p class="meta">💡 ${esc(p.tip)}</p>`:''}
    ${p.days_plan.map(d=>`<div class="day"><h3><span class="num">Day ${d.day}</span> · ${esc(d.title)}</h3>
      <p><b>Morning</b> ${esc(d.morning)}</p><p><b>Afternoon</b> ${esc(d.afternoon)}</p>
      <p><b>Evening</b> ${esc(d.evening)}</p></div>`).join('')}
    <h3 style="margin:14px 0 6px">Budget breakdown</h3>
    ${p.budget.map(b=>`<div class="bbar"><span>${b.icon} ${esc(b.label)}</span>
      <span class="track"><i data-w="${b.share*100}"></i></span>
      <span class="amt">${fmt$(b.amount_usd)}</span></div>`).join('')}
    <p class="meta">${esc(p.note)}</p>
    <h3 style="margin:14px 0 6px">Packing checklist</h3>
    <ul class="clean">${p.packing.map(x=>`<li>☐ ${esc(x)}</li>`).join('')}</ul>`;
  requestAnimationFrame(()=>document.querySelectorAll('.bbar .track i')
    .forEach(el=>el.style.width=el.dataset.w+'%'));
}
$('#planForm').addEventListener('submit',async e=>{e.preventDefault();
  const f=new FormData(e.target);
  const trip={city:f.get('city'),days:Number(f.get('days')),
    budget_usd:Number(f.get('budget_usd')),travellers:Number(f.get('travellers')||1),
    interests:f.getAll('interest')};
  if(f.get('start_date'))trip.start_date=f.get('start_date');
  $('#planMsg').textContent='Sketching…';
  const r=await fetch('/api/plan',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({trip,save:true})});
  if(r.ok){renderPlan(await r.json());$('#planMsg').textContent='Saved to your trips. 🧳';load();}
  else $('#planMsg').textContent='Could not sketch that plan.';});
['q','statusFilter','sortBy'].forEach(id=>$('#'+id).addEventListener('input',renderTrips));
function renderConn(conn){
  const pine=conn.pinecone||{},llm=conn.llm||{};
  $('#pineState').textContent=pine.state||'unknown';$('#pineDetail').textContent=pine.detail||'';
  $('#pineDot').className='status-dot'+(pine.state==='connected'?' on':'');
  const live=llm.state==='connected';
  $('#llmState').textContent=live?(llm.provider+(llm.model?' · '+llm.model:'')+' connected'):'local retrieval mode';
  $('#llmDetail').textContent=live?'Real model answers, grounded in your saved trips and Pinecone memory.':(llm.detail||'');
  $('#llmDot').className='status-dot'+(live?' on':'');
  $('#chatMode').textContent=live
    ?'🟢 Live model chat — ask for a plan, budget tweaks or local tips.'
    :'No LLM connector attached yet, so answers are composed from your saved trips and Pinecone memory (local retrieval mode).';
}
const themeBtn=$('#themeBtn');
function setTheme(dark){document.body.classList.toggle('dark',dark);
  themeBtn.textContent=dark?'☀️ Light':'🌙 Dark';
  try{localStorage.setItem('sweatertrip-theme',dark?'dark':'light')}catch{}}
themeBtn.addEventListener('click',()=>setTheme(!document.body.classList.contains('dark')));
try{setTheme(localStorage.getItem('sweatertrip-theme')==='dark')}catch{}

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
  div.setAttribute('aria-label','SweaterTrip is typing');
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
    log.scrollTop=log.scrollHeight;await sleep(w.trim()?22:0);}
  span.classList.remove('caret');
  if(mode){const m=document.createElement('span');m.className='mode';
    m.textContent=mode;bubble.appendChild(m);}
  log.scrollTop=log.scrollHeight;
}
let asking=false;
async function ask(message){
  if(asking)return;asking=true;
  addMsg(message,'user');$('#sendBtn').disabled=true;
  const typing=showTyping();const started=Date.now();
  let data;
  try{
    const r=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({message})});
    data=await r.json();
  }catch(err){data={answer:'The trip desk hiccuped reaching the Sprite. Try again in a moment.',mode:'error'};}
  await sleep(Math.max(0,700-(Date.now()-started)));
  await streamInto(typing,data.answer||'No answer came back.',
    data.mode==='local retrieval'?'local retrieval mode — composed from your saved trips + memory'
      :data.mode&&data.mode.startsWith('llm:')?'answered by '+data.mode.slice(4)+' via Sprites gateway'
      :data.mode||'');
  $('#sendBtn').disabled=false;asking=false;$('#chatInput').focus();
  load().catch(()=>{});
}
$('#chatForm').addEventListener('submit',e=>{e.preventDefault();
  const v=$('#chatInput').value.trim();if(!v)return;$('#chatInput').value='';ask(v);});
$('#clearChat').addEventListener('click',()=>{log.innerHTML='';greet();});
['Plan 3 days in Istanbul, budget $900','What should I pack?',
 'How should I split a $600 budget?','Show my saved trips',
 'Cheap eats in Kyoto?','A slow weekend in Antalya'].forEach(q=>{
  const b=document.createElement('button');b.type='button';b.className='chip';b.textContent=q;
  b.addEventListener('click',()=>ask(q));$('#chips').appendChild(b);});
function greet(){addMsg('Hello traveller! I am **SweaterTrip**. Tell me a city, your budget and how many days — or tap a suggestion above.','bot');}
greet();
load().catch(()=>{$('#trips').innerHTML='<p class="meta">Trips failed to load.</p>';});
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
            self._send(200, (PAGE_HEAD + PAGE).encode(), "text/html; charset=utf-8")
        elif path == "/health":
            self._json(200, {"ok": True, "service": "sweatertrip"})
        elif path == "/api/overview":
            self._json(200, build_overview(STORE))
        elif path == "/api/trips":
            self._json(200, [t.__dict__ for t in STORE.trips])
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
        elif path == "/api/plan":
            raw = payload.get("trip") or payload
            if not raw.get("city"):
                return self._json(400, {"error": "city required"})
            trip = Trip(**{k: raw[k] for k in Trip.__dataclass_fields__ if k in raw})
            plan = plan_trip(trip)
            if payload.get("save", True):
                STORE.upsert(trip)
                plan["memory"] = CONNECTOR.remember_trip(trip)
            self._json(201, plan)
        elif path == "/api/trips":
            if not payload.get("city"):
                return self._json(400, {"error": "city required"})
            trip = STORE.upsert(Trip(**{k: payload[k]
                                        for k in Trip.__dataclass_fields__ if k in payload}))
            self._json(201, {"trip": trip.__dict__, "summary": trip_summary(trip),
                             "memory": CONNECTOR.remember_trip(trip)})
        elif path == "/api/preferences":
            STORE.preferences.update({str(k): v for k, v in payload.items()})
            STORE.save()
            self._json(200, {"preferences": STORE.preferences})
        else:
            self._json(404, {"error": "not found"})

    def do_DELETE(self):
        path = urlparse(self.path).path
        if path.startswith("/api/trips/"):
            trip_id = path.rsplit("/", 1)[-1]
            self._json(200 if STORE.delete(trip_id) else 404,
                       {"deleted": trip_id})
        else:
            self._json(404, {"error": "not found"})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print(f"SweaterTrip listening on :{port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
