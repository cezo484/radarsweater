"""RadarSweater HTTP server: quality sweater UI + chat + JSON API, stdlib only."""
from __future__ import annotations

import html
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
<title>RadarSweater — personal bounty radar agent</title>
<style>
:root{--bg:#0d1512;--panel:#16211b;--panel2:#1c2a21;--text:#f3efe4;--muted:#a9b8ab;
--gold:#f4d35e;--red:#e4572e;--green:#2ea36b;--line:#2c4033;--chip:#223528}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;font-family:ui-sans-system,system-ui,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;
background:var(--bg);color:var(--text);line-height:1.55}
body.light{--bg:#f6f1e3;--panel:#fffdf4;--panel2:#f1e9d2;--text:#1d2a20;--muted:#5c6b5e;
--line:#ddd2b4;--chip:#eee3c4}
.sweater{height:14px;background:repeating-linear-gradient(90deg,#b3001b 0 26px,#f4d35e 26px 34px,#0b5d1e 34px 60px,#fff8e7 60px 66px)}
header{padding:34px 20px 10px;text-align:center}
h1{font-family:'Comic Sans MS','Chalkboard SE',cursive;font-size:clamp(2rem,6vw,3.4rem);margin:0;
text-shadow:3px 3px 0 #b3001b,-2px -2px 0 rgba(46,163,107,.7);letter-spacing:.5px}
.tagline{color:var(--muted);margin:6px auto 0;max-width:640px}
.lights{display:flex;gap:14px;justify-content:center;margin:16px 0 4px}
.lights i{width:11px;height:11px;border-radius:50%;animation:twinkle 1.6s infinite}
.lights i:nth-child(4n+1){background:#ff5252;box-shadow:0 0 12px #ff5252}
.lights i:nth-child(4n+2){background:#ffd740;box-shadow:0 0 12px #ffd740;animation-delay:.4s}
.lights i:nth-child(4n+3){background:#69f0ae;box-shadow:0 0 12px #69f0ae;animation-delay:.8s}
.lights i:nth-child(4n){background:#40c4ff;box-shadow:0 0 12px #40c4ff;animation-delay:1.2s}
@keyframes twinkle{50%{opacity:.25;transform:scale(.8)}}
main{max-width:1120px;margin:0 auto;padding:18px 16px 48px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:14px 0}
.stat{background:var(--panel);border:1px solid var(--line);border-top:4px dashed var(--gold);
border-radius:14px;padding:14px 16px;animation:rise .5s both}
.stat b{font-size:1.7rem;display:block}.stat span{color:var(--muted);font-size:.85rem}
@keyframes rise{from{opacity:0;transform:translateY(10px)}}
.grid{display:grid;grid-template-columns:1.5fr 1fr;gap:16px;align-items:start}
@media(max-width:860px){.grid{grid-template-columns:1fr}}
.card{background:var(--panel);border:1px solid var(--line);border-radius:16px;
padding:18px;margin-bottom:16px;box-shadow:0 8px 24px rgba(0,0,0,.18);animation:rise .5s both}
.card h2{margin:0 0 12px;font-size:1.15rem}
.toolbar{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px}
input,select,button{font:inherit;border-radius:10px;border:1px solid var(--line);
background:var(--panel2);color:var(--text);padding:9px 12px}
input[type=search]{flex:1;min-width:160px}
button{cursor:pointer;background:var(--green);color:#fff;border:none;font-weight:600;
transition:transform .12s,filter .12s}button:hover{filter:brightness(1.12);transform:translateY(-1px)}
button.ghost{background:var(--chip);color:var(--text)}
.prog{border:1px solid var(--line);border-left:6px solid var(--green);border-radius:12px;
padding:12px 14px;margin-bottom:10px;background:var(--panel2);transition:transform .15s,box-shadow .15s}
.prog:hover{transform:translateY(-2px);box-shadow:0 10px 20px rgba(0,0,0,.22)}
.prog.urgent{border-left-color:var(--red)}
.prog .row{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap}
.prog h3{margin:0;font-size:1.02rem}.reward{color:var(--gold);font-weight:700}
.meta{color:var(--muted);font-size:.88rem;margin-top:4px}
.badge{display:inline-block;background:var(--chip);border-radius:999px;padding:1px 9px;
font-size:.78rem;margin-right:6px}
.badge.hot{background:var(--red);color:#fff}
.scorebar{height:7px;background:var(--chip);border-radius:99px;margin-top:9px;overflow:hidden}
.scorebar i{display:block;height:100%;background:linear-gradient(90deg,var(--green),var(--gold));
border-radius:99px;transition:width .8s ease}
ul.clean{list-style:none;padding:0;margin:0}ul.clean li{padding:7px 0;border-bottom:1px dashed var(--line)}
ul.clean li:last-child{border-bottom:none}
#chatlog{display:flex;flex-direction:column;gap:10px;max-height:420px;overflow-y:auto;
padding:4px 2px;margin-bottom:12px}
.msg{max-width:88%;padding:10px 14px;border-radius:16px;white-space:pre-wrap;word-wrap:break-word;
animation:rise .3s both}
.msg.user{align-self:flex-end;background:var(--green);color:#fff;border-bottom-right-radius:4px}
.msg.bot{align-self:flex-start;background:var(--panel2);border:1px solid var(--line);border-bottom-left-radius:4px}
.msg .mode{display:block;margin-top:6px;font-size:.72rem;color:var(--muted)}
.typing{display:inline-flex;gap:5px;align-items:center;padding:12px 16px}
.typing i{width:8px;height:8px;border-radius:50%;background:var(--gold);animation:bounce 1.1s infinite}
.typing i:nth-child(2){animation-delay:.18s}.typing i:nth-child(3){animation-delay:.36s}
@keyframes bounce{0%,60%,100%{transform:translateY(0);opacity:.5}30%{transform:translateY(-6px);opacity:1}}
.caret::after{content:'▍';color:var(--gold);animation:blink .8s steps(2) infinite}
@keyframes blink{50%{opacity:0}}
.chips{display:flex;flex-wrap:wrap;gap:7px;margin-bottom:10px}
.chip{background:var(--chip);color:var(--text);border:1px solid var(--line);border-radius:999px;
padding:5px 12px;font-size:.85rem;font-weight:500}
.chatform{display:flex;gap:8px}.chatform input{flex:1}
.status-dot{display:inline-block;width:9px;height:9px;border-radius:50%;background:#888;margin-right:7px}
.status-dot.on{background:#2ea36b;box-shadow:0 0 8px #2ea36b}
code{background:var(--chip);padding:1px 7px;border-radius:6px;font-size:.85em}
footer{text-align:center;color:var(--muted);padding:10px 16px 34px;font-size:.9rem}
.topbar{display:flex;justify-content:flex-end;max-width:1120px;margin:0 auto;padding:12px 16px 0}
</style></head><body>
<div class="sweater"></div>
<div class="topbar"><button class="ghost" id="themeBtn" type="button">☀️ Light sweater</button></div>
<header>
<h1>🎄🧶 RadarSweater 🧶🎄</h1>
<p class="tagline">A personal bug-bounty radar agent living on a Fly.io Sprite — it ranks
fresh programs, screams about 72-hour deadlines, tracks reports waiting for a reply,
and remembers every daily brief in Pinecone through a zero-key Sprites connector.</p>
<div class="lights" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>
</header>
<main>
<section class="stats" id="stats" aria-label="Radar statistics"></section>
<div class="grid">
<div>
<section class="card"><h2>📋 Program radar</h2>
<div class="toolbar">
<input type="search" id="q" placeholder="Search programs…" aria-label="Search programs">
<select id="statusFilter" aria-label="Filter by status">
<option value="">All statuses</option><option>researching</option><option>watching</option>
<option>submitted</option><option>waiting</option><option>closed</option></select>
<select id="sortBy" aria-label="Sort programs">
<option value="score">Sort: score</option><option value="reward">Sort: reward</option>
<option value="deadline">Sort: deadline</option></select>
</div>
<div id="programs"><p class="meta">Loading the radar…</p></div>
</section>
<section class="card"><h2>➕ Add a program</h2>
<form id="addForm" class="toolbar">
<input name="name" placeholder="Program name" required>
<input name="reward_usd" type="number" min="0" placeholder="Reward USD">
<input name="deadline" type="date" aria-label="Deadline">
<select name="status"><option>watching</option><option>researching</option>
<option>submitted</option><option>waiting</option></select>
<button type="submit">Add to radar</button></form>
<p class="meta" id="addMsg"></p></section>
</div>
<div>
<section class="card"><h2>💬 Ask RadarSweater</h2>
<div class="chips" id="chips"></div>
<div id="chatlog" aria-live="polite"></div>
<form class="chatform" id="chatForm">
<input id="chatInput" placeholder="Ask about deadlines, rewards, waiting replies…"
autocomplete="off" aria-label="Chat message">
<button type="submit" id="sendBtn">Send</button></form>
<p class="meta" id="chatMode"></p></section>
<section class="card"><h2>⏰ Deadlines (72h)</h2><ul class="clean" id="deadlines"></ul></section>
<section class="card"><h2>🔔 Reminders</h2><ul class="clean" id="reminders"></ul>
<form id="remForm" class="chatform" style="margin-top:10px">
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
function daysLeft(d){if(!d)return null;return Math.round((new Date(d+'T00:00:00Z')-new Date(new Date().toISOString().slice(0,10)+'T00:00:00Z'))/864e5)}
async function load(){
  const [brief,programs,conn]=await Promise.all([
    fetch('/api/brief').then(r=>r.json()),
    fetch('/api/programs').then(r=>r.json()),
    fetch('/api/connector').then(r=>r.json())]);
  BRIEF=brief;PROGRAMS=programs;renderStats();renderPrograms();renderSide();renderConn(conn);
}
function renderStats(){
  const t=BRIEF.totals;
  $('#stats').innerHTML=[
    [t.open,'open programs'],[fmt$(t.nominal_reward_usd),'nominal rewards'],
    [BRIEF.waiting_replies.length,'waiting for replies'],
    [BRIEF.deadlines_72h.length,'deadlines ≤72h'],
    [BRIEF.date,'daily brief']].map(([v,l])=>`<div class="stat"><b>${esc(v)}</b><span>${esc(l)}</span></div>`).join('');
}
function renderPrograms(){
  const q=$('#q').value.toLowerCase(),st=$('#statusFilter').value,sort=$('#sortBy').value;
  let rows=PROGRAMS.filter(({program:p})=>(!st||p.status===st)&&
    (!q||(p.name+' '+p.channel+' '+p.notes).toLowerCase().includes(q)));
  rows.sort((a,b)=>sort==='reward'?b.program.reward_usd-a.program.reward_usd
    :sort==='deadline'?(a.program.deadline||'9999').localeCompare(b.program.deadline||'9999')
    :b.score-a.score);
  const max=Math.max(1,...rows.map(r=>r.score));
  $('#programs').innerHTML=rows.length?rows.map(({program:p,score})=>{
    const d=daysLeft(p.deadline),urgent=d!==null&&d>=0&&d<=3;
    return `<article class="prog${urgent?' urgent':''}"><div class="row">
      <h3>🎄 ${esc(p.name)}</h3><span class="reward">${fmt$(p.reward_usd)}</span></div>
      <div class="meta"><span class="badge">${esc(p.status)}</span>
      ${p.channel?`<span class="badge">${esc(p.channel)}</span>`:''}
      ${urgent?`<span class="badge hot">⏰ ${d} day(s) left</span>`:p.deadline?`<span class="badge">deadline ${esc(p.deadline)}</span>`:''}
      <span class="badge">score ${score}</span></div>
      ${p.notes?`<div class="meta">${esc(p.notes)}</div>`:''}
      <div class="scorebar"><i style="width:${Math.max(4,score/max*100)}%"></i></div></article>`;
  }).join(''):'<p class="meta">No programs match. The sweater is empty. 🧶</p>';
}
function renderSide(){
  $('#deadlines').innerHTML=BRIEF.deadlines_72h.length?BRIEF.deadlines_72h.map(d=>
    `<li>⏰ <b>${esc(d.name)}</b> — ${d.days_left} day(s) left (${esc(d.deadline)})</li>`).join('')
    :'<li>No deadlines inside 72 hours. 🎅</li>';
  $('#reminders').innerHTML=BRIEF.due_reminders.length?BRIEF.due_reminders.map(r=>
    `<li>🔔 ${esc(r.text)}</li>`).join(''):'<li>No due reminders. 🦌</li>';
}
function renderConn(conn){
  const pine=conn.pinecone||conn,llm=conn.llm||{};
  $('#pineState').textContent=pine.state;$('#pineDetail').textContent=pine.detail||'';
  $('#pineDot').className='status-dot'+(pine.state==='connected'?' on':'');
  $('#llmState').textContent=llm.state==='connected'?llm.provider+' connected':'local retrieval mode';
  $('#llmDetail').textContent=llm.detail||'';
  $('#llmDot').className='status-dot'+(llm.state==='connected'?' on':'');
  $('#chatMode').textContent=llm.state==='connected'
    ?'Answers come from the attached LLM connector, grounded in your radar data.'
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
$('#themeBtn').addEventListener('click',()=>{
  const light=document.body.classList.toggle('light');
  $('#themeBtn').textContent=light?'🌙 Dark sweater':'☀️ Light sweater';});

/* ---- chat with typing indicator + streaming reveal ---- */
const log=$('#chatlog');
function addMsg(text,who,mode){
  const div=document.createElement('div');div.className='msg '+who;div.textContent=text;
  if(mode){const m=document.createElement('span');m.className='mode';m.textContent=mode;div.appendChild(m);}
  log.appendChild(div);log.scrollTop=log.scrollHeight;return div;
}
function showTyping(){
  const div=document.createElement('div');div.className='msg bot typing';
  div.setAttribute('aria-label','RadarSweater is typing');
  div.innerHTML='<i></i><i></i><i></i>';log.appendChild(div);log.scrollTop=log.scrollHeight;return div;
}
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function streamInto(div,text,mode){
  div.classList.remove('typing');div.innerHTML='';
  const span=document.createElement('span');span.className='caret';div.appendChild(span);
  const words=text.split(/(\s+)/);let shown='';
  for(const w of words){shown+=w;span.textContent=shown;log.scrollTop=log.scrollHeight;
    await sleep(w.trim()?28:0);}
  span.classList.remove('caret');
  if(mode){const m=document.createElement('span');m.className='mode';m.textContent=mode;div.appendChild(m);}
  log.scrollTop=log.scrollHeight;
}
async function ask(message){
  addMsg(message,'user');
  $('#sendBtn').disabled=true;
  const typing=showTyping();const started=Date.now();
  let data;
  try{
    const r=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({message})});
    data=await r.json();
  }catch(err){data={answer:'The radar hiccuped reaching the Sprite. Try again in a moment.',mode:'error'};}
  await sleep(Math.max(0,750-(Date.now()-started))); /* let the dots breathe */
  await streamInto(typing,data.answer||'No answer came back.',
    data.mode==='local retrieval'?'local retrieval mode — composed from live radar data + memory'
      :data.mode?'answered by '+data.mode:'');
  $('#sendBtn').disabled=false;$('#chatInput').focus();
}
$('#chatForm').addEventListener('submit',e=>{e.preventDefault();
  const v=$('#chatInput').value.trim();if(!v)return;$('#chatInput').value='';ask(v);});
['What is my top priority?','Any deadlines soon?','Who is waiting for a reply?',
 'How much are my programs worth?','Any reminders due?'].forEach(q=>{
  const b=document.createElement('button');b.type='button';b.className='chip';b.textContent=q;
  b.addEventListener('click',()=>ask(q));$('#chips').appendChild(b);});
addMsg('Ho ho hello! I am RadarSweater. Ask me about your programs, deadlines, rewards or reminders.','bot');
load().catch(()=>{$('#programs').innerHTML='<p class="meta">Radar failed to load.</p>';});
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, content_type: str):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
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
