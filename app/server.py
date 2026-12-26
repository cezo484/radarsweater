"""Yola HTTP server: quality sweater UI + chat + JSON API, stdlib only."""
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
<meta name="description" content="Yola — a personal travel-planner agent on a Fly.io Sprite, with Pinecone trip memory and a Gemini chat brain, zero keys on the Sprite.">
<title>Yola — personal travel planner agent</title>
<link rel="manifest" href="/manifest.webmanifest">
<meta name="theme-color" content="#0e7c66">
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
/* ---- visual effects round: elegant motion, travel imagery ---- */
body,.card,.stat,.trip,.day,input,select,.chip,.badge,.interests label{
 transition:background-color .45s ease,border-color .45s ease,color .45s ease,
 box-shadow .25s ease,transform .25s ease}
.knit{background-size:220px 100%;animation:knitSlide 14s linear infinite}
@keyframes knitSlide{to{background-position:220px 0}}
.hero{position:relative}
.hero h1 em{background:linear-gradient(90deg,var(--accent),var(--gold),var(--accent2),var(--accent));
 background-size:220% 100%;-webkit-background-clip:text;background-clip:text;
 -webkit-text-fill-color:transparent;color:transparent;animation:gradFlow 7s ease infinite}
@keyframes gradFlow{50%{background-position:100% 0}}
.sky{position:relative;margin:22px auto 4px;max-width:1020px;border-radius:22px;
 overflow:hidden;box-shadow:0 22px 50px rgba(60,70,60,.22);aspect-ratio:1792/704;
 isolation:isolate;background:linear-gradient(180deg,#7fb6c9,#f3d9ae)}
.sky img.skybg{position:absolute;inset:-4% 0;width:100%;height:108%;object-fit:cover;
 object-position:center;will-change:transform;
 transform:translateY(var(--par,0px))}
.realplane{position:absolute;z-index:5;left:-46%;top:16%;width:44%;height:auto;
 pointer-events:none;
 animation:realFly 15s linear -6s infinite;will-change:left,transform}
@keyframes realFly{
 0%{left:-46%;transform:translateY(14px)}
 18%{transform:translateY(-6px)}
 38%{transform:translateY(8px)}
 58%{transform:translateY(-10px)}
 78%{transform:translateY(4px)}
 100%{left:102%;transform:translateY(-14px)}}
.sky::after{content:'';position:absolute;inset:0;z-index:3;pointer-events:none;
 background:linear-gradient(180deg,transparent 55%,rgba(20,35,30,.28));
 transition:opacity .6s ease}
body.dark .sky::after{background:linear-gradient(180deg,rgba(8,14,24,.45),rgba(8,14,24,.55))}
.stars{position:absolute;inset:0;z-index:2;opacity:0;transition:opacity .8s ease;pointer-events:none;
 background-image:radial-gradient(1.6px 1.6px at 12% 22%,#fff 50%,transparent 51%),
 radial-gradient(1.2px 1.2px at 28% 12%,#fff 50%,transparent 51%),
 radial-gradient(1.8px 1.8px at 44% 30%,#fff 50%,transparent 51%),
 radial-gradient(1.2px 1.2px at 61% 16%,#fff 50%,transparent 51%),
 radial-gradient(1.5px 1.5px at 76% 26%,#fff 50%,transparent 51%),
 radial-gradient(1.2px 1.2px at 88% 12%,#fff 50%,transparent 51%),
 radial-gradient(1.4px 1.4px at 35% 42%,#fff 50%,transparent 51%),
 radial-gradient(1.1px 1.1px at 68% 40%,#fff 50%,transparent 51%);
 animation:starTwinkle 2.6s ease-in-out infinite alternate}
body.dark .stars{opacity:.95}
@keyframes starTwinkle{from{filter:brightness(.75)}to{filter:brightness(1.25)}}
.moon{position:absolute;z-index:2;top:12%;right:7%;font-size:1.7rem;opacity:0;
 transform:translateY(8px);transition:opacity .7s ease,transform .7s ease;pointer-events:none}
body.dark .moon{opacity:1;transform:none}
.sun{position:absolute;z-index:2;bottom:16%;right:9%;width:44px;height:44px;border-radius:50%;
 background:radial-gradient(circle,#fff3cf,#f2b950 68%,rgba(242,185,80,0) 72%);
 animation:sunPulse 4.5s ease-in-out infinite;pointer-events:none;transition:opacity .6s ease}
body.dark .sun{opacity:0}
@keyframes sunPulse{50%{transform:scale(1.14);filter:brightness(1.12)}}
.cloud{position:absolute;z-index:2;width:130px;height:34px;border-radius:999px;
 background:rgba(255,255,255,.75);filter:blur(2px);pointer-events:none;
 animation:drift linear infinite;will-change:transform}
.cloud::before,.cloud::after{content:'';position:absolute;border-radius:50%;
 background:inherit}
.cloud::before{width:56px;height:56px;top:-28px;left:20px}
.cloud::after{width:40px;height:40px;top:-18px;right:18px}
body.dark .cloud{background:rgba(210,225,240,.35)}
@keyframes drift{from{transform:translateX(-190px)}to{transform:translateX(1150px)}}
.route{position:absolute;inset:0;z-index:4;width:100%;height:100%;pointer-events:none}
.route path{fill:none;stroke:rgba(255,255,255,.9);stroke-width:2.4;
 stroke-dasharray:7 9;stroke-linecap:round;animation:dashMove 1.6s linear infinite;
 filter:drop-shadow(0 1px 3px rgba(0,0,0,.35))}
@keyframes dashMove{to{stroke-dashoffset:-32}}
.pin{position:absolute;z-index:5;font-size:1.35rem;pointer-events:none;
 filter:drop-shadow(0 3px 4px rgba(0,0,0,.3));animation:pinDrop 2.8s ease-in-out infinite}
@keyframes pinDrop{0%,100%{transform:translateY(0)}50%{transform:translateY(-9px)}}
.sky .caption{position:absolute;z-index:6;left:16px;bottom:12px;color:#fff;
 font-size:.86rem;font-weight:600;letter-spacing:.02em;
 text-shadow:0 1px 8px rgba(0,0,0,.55)}
.reveal{opacity:0;transform:translateY(20px)}
.reveal.in{opacity:1;transform:none;transition:opacity .65s ease,transform .65s cubic-bezier(.22,1,.36,1),
 background-color .45s ease,border-color .45s ease,box-shadow .25s ease}
.card:hover,.stat:hover{transform:translateY(-4px);
 box-shadow:0 18px 42px rgba(50,60,50,.16)}
body.dark .card:hover,body.dark .stat:hover{box-shadow:0 18px 42px rgba(0,0,0,.5)}
.trip{position:relative;overflow:hidden}
.trip::before{content:'';position:absolute;inset:0 auto 0 0;width:0;
 background:linear-gradient(90deg,rgba(14,124,102,.14),transparent);
 transition:width .45s ease;pointer-events:none}
.trip:hover::before{width:100%}
.trip:hover{transform:translateY(-3px) scale(1.005)}
.trip .thumb{float:right;font-size:1.9rem;line-height:1;margin:2px 0 6px 12px;
 transition:transform .35s ease}
.trip:hover .thumb{transform:scale(1.18) rotate(-6deg)}
.day{transition:transform .25s ease,box-shadow .25s ease,background-color .45s ease}
.day:hover{transform:translateX(5px);box-shadow:var(--shadow)}
button{position:relative;overflow:hidden}
button::after{content:'';position:absolute;top:0;left:-80%;width:55%;height:100%;
 background:linear-gradient(105deg,transparent,rgba(255,255,255,.45),transparent);
 transform:skewX(-20deg);transition:left .55s ease;pointer-events:none}
button:hover:not(:disabled)::after{left:130%}
button:active:not(:disabled){transform:translateY(0) scale(.96)}
.chip:hover{transform:translateY(-2px)}
.badge:hover{transform:translateY(-1px)}
.interests label:hover{transform:translateY(-1px);border-color:var(--accent)}
.interests label:has(input:checked){background:var(--accent);color:#fff;border-color:var(--accent)}
input:focus,select:focus{outline:none;border-color:var(--accent);
 box-shadow:0 0 0 3px rgba(14,124,102,.22)}
.bbar .track i{position:relative;overflow:hidden}
.bbar .track i::after{content:'';position:absolute;inset:0;
 background:linear-gradient(100deg,transparent 30%,rgba(255,255,255,.55) 50%,transparent 70%);
 background-size:200% 100%;animation:barShine 2.2s ease infinite}
@keyframes barShine{from{background-position:180% 0}to{background-position:-80% 0}}
ul.clean li{transition:transform .2s ease,color .2s ease}
ul.clean li:hover{transform:translateX(5px);color:var(--accent)}
.stamp{display:inline-block;border:2px dashed var(--accent2);color:var(--accent2);
 border-radius:8px;padding:1px 9px;font-size:.74rem;font-weight:800;
 letter-spacing:.12em;text-transform:uppercase;transform:rotate(-4deg);
 transition:transform .3s ease}
.stamp:hover{transform:rotate(2deg) scale(1.07)}
.cities{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}
.city{border:1px solid var(--line);border-radius:14px;padding:15px 14px;cursor:pointer;
 background:linear-gradient(160deg,var(--panel2),var(--chip));
 transition:transform .28s ease,box-shadow .28s ease,border-color .28s ease;
 animation:rise .5s both;text-align:left;color:var(--text);font:inherit;width:100%}
.city:hover{transform:translateY(-5px) rotate(-.6deg);border-color:var(--accent);
 box-shadow:0 16px 34px rgba(50,60,50,.18)}
.city .photo{display:block;height:104px;border-radius:10px;margin:-4px -4px 8px;
 background-size:300% 200%;background-repeat:no-repeat;
 transition:transform .45s ease,filter .45s ease}
.city:hover .photo{transform:scale(1.045);filter:saturate(1.15) brightness(1.05)}
.planhero{position:relative;height:190px;border-radius:16px;overflow:hidden;
 margin-bottom:14px;background-size:300% 200%;background-repeat:no-repeat;
 box-shadow:var(--shadow);animation:rise .55s both}
.planhero.generic{background-size:cover;background-position:center 62%}
.planhero::after{content:'';position:absolute;inset:0;
 background:linear-gradient(180deg,transparent 42%,rgba(15,28,24,.62))}
.planhero .cap{position:absolute;z-index:2;left:16px;bottom:12px;color:#fff;
 font-family:Georgia,serif;font-size:1.45rem;font-weight:600;
 text-shadow:0 2px 10px rgba(0,0,0,.6)}
.planhero .cap small{display:block;font-family:inherit;font-size:.85rem;
 font-weight:500;opacity:.92}
@media(max-width:560px){.planhero{height:150px}}
.hotels{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:11px}
.hotel{border:1px solid var(--line);border-radius:14px;padding:13px 15px;
 background:var(--panel2);transition:transform .25s ease,box-shadow .25s ease}
.hotel:hover{transform:translateY(-4px);box-shadow:var(--shadow)}
.hotel .row{display:flex;justify-content:space-between;gap:8px;align-items:baseline}
.hotel .price small{color:var(--muted);font-weight:600;font-size:.75rem}
.tabs{display:flex;flex-wrap:wrap;gap:7px;margin:4px 0 16px}
.tab{background:var(--chip);color:var(--text);border:1px solid var(--line);
 border-radius:999px;padding:7px 15px;font-weight:600;font-size:.9rem}
.tab.on{background:var(--accent);color:#fff;border-color:var(--accent)}
.tabpane{animation:rise .4s both}
.weather{display:grid;grid-template-columns:repeat(auto-fit,minmax(104px,1fr));gap:10px}
.wday{border:1px solid var(--line);border-radius:14px;padding:12px;text-align:center;
 background:var(--panel2);transition:transform .25s ease}
.wday:hover{transform:translateY(-3px)}
.wday .wico{display:block;font-size:1.8rem;margin:4px 0}
.routemap{width:100%;height:auto;border:1px solid var(--line);border-radius:16px;
 background:linear-gradient(160deg,var(--panel2),var(--chip))}
.routemap path{fill:none;stroke:var(--accent2);stroke-width:1.1;
 stroke-dasharray:3 2.4;stroke-linecap:round;animation:dashMove 1.6s linear infinite}
.routemap circle{fill:var(--accent);stroke:#fff;stroke-width:.7}
.routemap text{font-size:4.6px;fill:var(--text);font-weight:700}
.myphotos{display:grid;grid-template-columns:repeat(auto-fill,minmax(110px,1fr));
 gap:9px;margin-top:10px}
.myphotos img{width:100%;height:92px;object-fit:cover;border-radius:11px;
 transition:transform .3s ease}
.myphotos img:hover{transform:scale(1.05)}
.slides{position:relative;overflow:hidden;border-radius:12px}
.slides .strip{display:flex;height:100%;animation:slideShow 5s ease-in-out infinite}
.slides .slide{flex:0 0 100%;height:100%;background-size:300% 200%;
 background-repeat:no-repeat}
.slides .slide.full{background-size:cover;background-position:center 62%}
@keyframes slideShow{0%,16%{transform:translateX(0)}20%,36%{transform:translateX(-100%)}
 40%,56%{transform:translateX(-200%)}60%,76%{transform:translateX(-300%)}
 80%,96%{transform:translateX(-400%)}100%{transform:translateX(0)}}
.slides.s3 .strip{animation-name:slideShow3;animation-duration:3s}
@keyframes slideShow3{0%,29%{transform:translateX(0)}33%,62%{transform:translateX(-100%)}
 66%,96%{transform:translateX(-200%)}100%{transform:translateX(0)}}
.hotel .slides{height:118px;margin:-3px -3px 10px}
.planhero .slides{position:absolute;inset:0;border-radius:0}
.dots{position:absolute;z-index:3;right:14px;bottom:14px;display:flex;gap:6px}
.dots i{width:8px;height:8px;border-radius:50%;background:rgba(255,255,255,.55);
 animation:dotPulse 5s ease-in-out infinite}
@keyframes dotPulse{0%,12%{background:#fff;transform:scale(1.25)}20%,100%{background:rgba(255,255,255,.55)}}
.city b{display:block;margin-top:6px;font-size:1.02rem}
.city .ct{color:var(--muted);font-size:.82rem}
.city .bl{color:var(--muted);font-size:.86rem;margin-top:5px;line-height:1.45}
.city .hint{margin-top:8px;font-size:.82rem;font-weight:700;color:var(--accent)}
@media(max-width:560px){.sky{aspect-ratio:1792/760;border-radius:16px}
 .realplane{width:62%;top:20%}.cloud{width:86px;height:24px}
 .sky .caption{font-size:.74rem;left:10px;bottom:8px}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}
 .reveal{opacity:1;transform:none}.realplane{left:50%;top:22%}}
</style></head><body>
<div class="knit"></div>
<div class="topbar"><div class="brand">🧶 Yo<span>la</span></div>
<div style="display:flex;gap:8px;align-items:center">
<select id="langSel" aria-label="Language" style="padding:8px 10px">
<option value="en">🌐 English</option><option value="tr">Türkçe</option>
<option value="es">Español</option><option value="fr">Français</option>
<option value="de">Deutsch</option><option value="it">Italiano</option>
<option value="pt">Português</option><option value="ru">Русский</option>
<option value="ar">العربية</option><option value="zh">中文</option>
<option value="ja">日本語</option><option value="ko">한국어</option>
<option value="hi">हिन्दी</option><option value="nl">Nederlands</option>
<option value="pl">Polski</option></select>
<button class="ghost" id="themeBtn" type="button">🌙 Dark</button></div></div>
<header class="hero">
<h1 data-i18n-html="hero">Plan the trip. <em>Wear the sweater.</em></h1>
<p class="tagline" data-i18n-html="tagline">A personal travel-planner agent living on a <b>Fly.io Sprite</b> —
tell it a city, a budget and how many days, and it sketches day-by-day plans,
splits your budget, remembers your trips in <b>Pinecone</b>, and chats back with a
real <b>Gemini</b> brain. Every key stays in the Sprites gateway:
<b>zero keys on the Sprite</b>.</p>
<div class="lights" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>
<div class="sky" id="sky" aria-hidden="true">
<img class="skybg" src="/assets/sky.webp" alt="" fetchpriority="high">
<img class="realplane" src="/assets/plane-cutout.webp?v=2" alt="">
<div class="stars"></div><div class="moon">🌙</div><div class="sun"></div>
<div class="cloud" style="top:16%;animation-duration:46s"></div>
<div class="cloud" style="top:34%;animation-duration:64s;animation-delay:-28s;transform:scale(.7)"></div>
<div class="cloud" style="top:8%;animation-duration:78s;animation-delay:-52s"></div>
<svg class="route" viewBox="0 0 1000 300" preserveAspectRatio="none">
<path d="M 40 250 C 260 90, 560 300, 960 80"/></svg>
<div class="pin" style="left:3.2%;bottom:9%">📍</div>
<div class="pin" style="right:2.6%;top:14%;animation-delay:1.1s">📍</div>
<div class="caption" data-i18n="caption">🧳 passport ready · 🎟️ ticket in hand · ☀️ wheels up</div>
</div>
</header>
<main>
<section class="stats" id="stats" aria-label="Trip statistics"></section>
<section class="card" aria-label="Featured cities">
<h2><span data-i18n="whereNext">🌍 Where to next?</span> <span class="sub"><span data-i18n="freshCities">fresh cities every visit</span>
<button class="ghost" id="shuffleCities" type="button" style="padding:4px 12px" data-i18n="shuffle">🔀 Shuffle</button></span></h2>
<div class="cities" id="cities"></div>
<p class="meta" data-i18n="tapCity">Tap a city and Yola sketches the plan right away.</p>
</section>
<div class="grid">
<div>
<section class="card"><h2 data-i18n="planTrip">✈️ Plan a trip</h2>
<form id="planForm">
<div class="toolbar">
<label class="f"><span data-i18n="city">City</span><input name="city" placeholder="Istanbul, Paris, Kyoto…" required></label>
<label class="f"><span data-i18n="days">Days</span><input name="days" type="number" min="1" max="30" value="3" required></label>
<label class="f"><span data-i18n="budget">Budget (USD)</span><input name="budget_usd" type="number" min="0" value="900" required></label>
<label class="f"><span data-i18n="travellers">Travellers</span><input name="travellers" type="number" min="1" max="20" value="1"></label>
<label class="f"><span data-i18n="startDate">Start date</span><input name="start_date" type="date"></label>
<label class="f"><span data-i18n="endDate">End date</span><input name="end_date" type="date"></label>
</div>
<div class="interests" id="interests" aria-label="Interests"></div>
<button type="submit" data-i18n="sketch">Sketch my plan</button>
<span class="meta" id="planMsg" role="status"></span>
</form>
<div id="planOut" style="margin-top:16px"></div>
</section>
<section class="card"><h2><span data-i18n="savedTrips">🧳 Saved trips</span> <span class="sub" id="tripCount"></span></h2>
<div class="toolbar">
<input type="search" id="q" placeholder="Search city, interest, notes…" data-i18n-ph="searchPh" aria-label="Search trips">
<select id="statusFilter" aria-label="Filter by status">
<option value="" data-i18n="allStatuses">All statuses</option><option value="planned" data-i18n="stPlanned">planned</option><option value="booked" data-i18n="stBooked">booked</option>
<option value="wishlist" data-i18n="stWishlist">wishlist</option><option value="done" data-i18n="stDone">done</option></select>
<select id="sortBy" aria-label="Sort trips">
<option value="date" data-i18n="sortDate">Sort: start date</option><option value="budget" data-i18n="sortBudget">Sort: budget</option>
<option value="days" data-i18n="sortDays">Sort: days</option><option value="city" data-i18n="sortCity">Sort: city</option></select>
</div>
<div id="trips"><div class="skel"></div><div class="skel"></div></div>
<p class="meta" data-i18n="tapTrip">Tap a trip to see its day-by-day plan again.</p>
</section>
<section class="card"><details><summary data-i18n="compare">⚖️ Compare two cities</summary>
<div class="toolbar" style="margin-top:12px">
<select id="cmpA" aria-label="First city"></select>
<select id="cmpB" aria-label="Second city"></select></div>
<p class="meta" id="cmpOut"></p></details></section>
</div>
<div>
<section class="card sticky"><h2><span data-i18n="askYola">💬 Ask Yola</span>
<span class="sub"><button class="ghost" id="clearChat" type="button" style="padding:4px 11px" data-i18n="clear">Clear</button></span></h2>
<div class="chips" id="chips"></div>
<div id="chatlog" aria-live="polite"></div>
<form class="chatform" id="chatForm">
<input id="chatInput" placeholder="Plan 3 days in Rome, budget $800…" data-i18n-ph="chatPh"
autocomplete="off" aria-label="Chat message" maxlength="2000">
<button type="button" class="ghost" id="voiceBtn" title="Voice input">🎤</button>
<button type="submit" id="sendBtn" data-i18n="send">Send</button></form>
<p class="meta" id="chatMode"></p></section>
<section class="card"><h2 data-i18n="connectors">🔌 Sprites connectors</h2>
<p><span class="status-dot" id="pineDot"></span><span data-i18n="pineMemory">Pinecone trip memory</span>: <b id="pineState">checking…</b><br>
<span class="meta" id="pineDetail"></span></p>
<p><span class="status-dot" id="llmDot"></span><span data-i18n="chatModel">Chat model</span>: <b id="llmState">checking…</b><br>
<span class="meta" id="llmDetail"></span></p>
<p class="meta">API keys on this Sprite: <b>none</b> — the gateway holds them.</p>
<p class="meta">API: <code>POST /api/plan</code> <code>GET /api/trips</code>
<code>POST /api/chat</code> <code>GET /api/connector</code> <code>GET /health</code></p>
</section>
</div></div>
</main>
<div class="knit"></div>
<footer><span data-i18n="footer">Built for Fly.io Hack-mas 2026 · Grand Prize quality, Ugliest Sweater warmth 🧶</span></footer>
<script>
const $=s=>document.querySelector(s);
let TRIPS=[],OVERVIEW=null;
const INTERESTS=['history','food','nature','museums','nightlife','shopping','family','photography'];
const fmt$=v=>'$'+Number(v||0).toLocaleString('en-US',{maximumFractionDigits:0});
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const rich=s=>esc(s).replace(/\*\*(.+?)\*\*/g,'<b>$1</b>');
const CITY_ICONS={istanbul:'🕌',kyoto:'⛩️',antalya:'🏖️',paris:'🗼',rome:'🏛️',
 london:'🎡',tokyo:'🗾',barcelona:'⛪',amsterdam:'🚲',dubai:'🏙️',cairo:'🐪',
 athens:'🏺',lisbon:'🚋',newyork:'🗽','new york':'🗽',bangkok:'🛕',seoul:'🏯'};
const cityIcon=c=>CITY_ICONS[String(c||'').toLowerCase().trim()]||'🧭';
const DAY_ICONS=['☀️','🌤️','⛅','🌦️','🌈','🌅'];
/* featured-city pool: [city, country, continent, icon, blurb, $/day, grid, col, row]
   photos are generated 3x2 grids embedded in app/city_images.py */
const CITY_POOL=[
['Istanbul','Türkiye','Europe','🕌','Two continents, one skyline, endless tea.',70,'a',0,0],
['Paris','France','Europe','🗼','Boulevards, museums and slow café mornings.',130,'a',1,0],
['Rome','Italy','Europe','🏛️','Ancient stones and the best pasta of your life.',110,'a',2,0],
['Barcelona','Spain','Europe','⛪','Gaudí colours, tapas and Mediterranean light.',100,'a',0,1],
['Amsterdam','Netherlands','Europe','🚲','Canals, bikes and cosy brown cafés.',120,'a',1,1],
['Lisbon','Portugal','Europe','🚋','Trams, tiles and custard tarts by the Tagus.',85,'a',2,1],
['Kyoto','Japan','Asia','⛩️','Temples, bamboo groves and quiet gardens.',105,'b',0,0],
['Dubai','UAE','Asia','🏙️','Skyscrapers, souks and desert evenings.',130,'b',1,0],
['Bangkok','Thailand','Asia','🛕','Temples, markets and street food heaven.',55,'b',2,0],
['Bali','Indonesia','Asia','🌴','Rice terraces, surf and temple sunsets.',50,'b',0,1],
['Cappadocia','Türkiye','Asia','🎈','Fairy chimneys and sunrise balloons.',80,'b',1,1],
['Singapore','Singapore','Asia','🦁','Garden city of hawker centres and sky trees.',120,'b',2,1],
['New York','USA','N. America','🗽','Five boroughs, endless neighbourhoods.',170,'c',0,0],
['Banff','Canada','N. America','🏞️','Turquoise lakes in the Canadian Rockies.',140,'c',1,0],
['Rio de Janeiro','Brazil','S. America','🏖️','Copacabana under Sugarloaf Mountain.',80,'c',2,0],
['Valparaiso','Chile','S. America','🎨','Hills of murals above the Pacific.',60,'c',0,1],
['Havana','Cuba','N. America','🚗','Classic cars and salsa in pastel streets.',60,'c',1,1],
['Cusco','Peru','S. America','🦙','Inca capital on the road to Machu Picchu.',55,'c',2,1],
['Marrakech','Morocco','Africa','🕌','Medina colours, spices and mint tea.',55,'d',0,0],
['Melbourne','Australia','Oceania','☕','Laneways, coffee and street art.',130,'d',1,0],
['Cape Town','South Africa','Africa','⛰️','Table Mountain over two oceans.',75,'d',2,0],
['Sydney','Australia','Oceania','🎭','Harbour sails and surf beaches.',140,'d',0,1],
['Cairo','Egypt','Africa','🐪','Pyramids at the edge of a megacity.',50,'d',1,1],
['Queenstown','New Zealand','Oceania','🏔️','Adventure capital on a mirror lake.',145,'d',2,1],
['London','United Kingdom','Europe','🎡','Thames bridges, markets and museum days.',150,'e',0,0],
['Athens','Greece','Europe','🏺','Acropolis views and lively Plaka streets.',90,'e',1,0],
['Prague','Czechia','Europe','🏰','Charles Bridge, towers and old-town lanes.',85,'e',2,0],
['Vienna','Austria','Europe','🎻','Palaces, coffee houses and classical music.',125,'e',0,1],
['Budapest','Hungary','Europe','♨️','Thermal baths and Danube nights.',80,'e',1,1],
['Reykjavik','Iceland','Europe','🌋','Colourful houses at the edge of wild Iceland.',160,'e',2,1],
['Tokyo','Japan','Asia','🗼','Neon crossings, shrines and ramen alleys.',135,'f',0,0],
['Seoul','South Korea','Asia','🏯','Palaces, markets and mountain views.',95,'f',1,0],
['Hanoi','Vietnam','Asia','🛵','Old Quarter lakes and street-food mornings.',45,'f',2,0],
['Kuala Lumpur','Malaysia','Asia','🌆','Twin Towers over hawker-stall streets.',60,'f',0,1],
['Jaipur','India','Asia','🕌','Pink palaces and bazaar colours.',45,'f',1,1],
['Tbilisi','Georgia','Asia','🍇','Old balconies, wine and fortress views.',55,'f',2,1],
['Mexico City','Mexico','N. America','🌮','Grand avenues, museums and tacos al pastor.',70,'g',0,0],
['San Francisco','USA','N. America','🌉','Fog, hills and the Golden Gate.',180,'g',1,0],
['Vancouver','Canada','N. America','🏔️','Harbour city between ocean and peaks.',145,'g',2,0],
['Buenos Aires','Argentina','S. America','💃','Tango, steak and colourful La Boca.',65,'g',0,1],
['Cartagena','Colombia','S. America','🌺','Flower balconies in a Caribbean old town.',65,'g',1,1],
['Toronto','Canada','N. America','🍁','CN Tower, islands and global food halls.',140,'g',2,1],
['Zanzibar','Tanzania','Africa','🏝️','Stone Town lanes and turquoise water.',70,'h',0,0],
['Nairobi','Kenya','Africa','🦒','City energy at the edge of safari country.',75,'h',1,0],
['Petra','Jordan','Asia','🏜️','Rose-red Treasury carved in stone.',95,'h',2,0],
['Auckland','New Zealand','Oceania','⛵','Harbour sails and volcanic cones.',135,'h',0,1],
['Perth','Australia','Oceania','☀️','Sunny river city near white-sand beaches.',130,'h',1,1],
['Muscat','Oman','Asia','🇴🇲','White buildings between mountains and sea.',105,'h',2,1]];
function pickCities(n=6){
  const pool=[...CITY_POOL];
  for(let i=pool.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));
    [pool[i],pool[j]]=[pool[j],pool[i]];}
  const picked=[],seen=new Set();
  for(const c of pool){if(picked.length>=n)break;
    if(!seen.has(c[2])){picked.push(c);seen.add(c[2]);}}
  for(const c of pool){if(picked.length>=n)break;
    if(!picked.includes(c))picked.push(c);}
  return picked;
}
const CITY_TR={Istanbul:['Türkiye','İki kıta, tek silüet.'],Antalya:['Türkiye','Eski şehir, şelaleler ve turkuaz deniz.'],Paris:['Fransa','Işık şehri, müzeler ve kafeler.'],Rome:['İtalya','Antik taşlar ve hayatının en iyi makarnası.'],Barcelona:['İspanya','Gaudí renkleri, tapas ve Akdeniz ışığı.'],Amsterdam:['Hollanda','Kanallar, bisikletler ve sıcak kafeler.'],Lisbon:['Portekiz','Tramvaylar, çiniler ve Tagus kıyısında tartlar.'],Kyoto:['Japonya','Tapınaklar, bambu koruları ve sakin bahçeler.'],Dubai:['BAE','Gökdelenler, çarşılar ve çöl akşamları.'],Bangkok:['Tayland','Tapınaklar, pazarlar ve sokak lezzetleri.'],Bali:['Endonezya','Pirinç terasları, sörf ve tapınak gün batımları.'],Cappadocia:['Türkiye','Peri bacaları ve gün doğumu balonları.'],Singapore:['Singapur','Hawker merkezleri ve süper ağaçların bahçe şehri.'],['New York']:['ABD','Beş bölge, sonsuz mahalleler.'],Banff:['Kanada','Kanada Kayalıkları\u2019nda turkuaz göller.'],['Rio de Janeiro']:['Brezilya','Sugarloaf Dağı altında Copacabana.'],Valparaiso:['Şili','Pasifik üstünde duvar resimli tepeler.'],Havana:['Küba','Pastel sokaklarda klasik arabalar ve salsa.'],Cusco:['Peru','Machu Picchu yolunda İnka başkenti.'],Marrakech:['Fas','Medine renkleri, baharatlar ve nane çayı.'],Melbourne:['Avustralya','Ara sokaklar, kahve ve sokak sanatı.'],['Cape Town']:['Güney Afrika','İki okyanus üstünde Masa Dağı.'],Sydney:['Avustralya','Liman yelkenleri ve sörf plajları.'],Cairo:['Mısır','Megakentin kıyısında piramitler.'],Queenstown:['Yeni Zelanda','Ayna gölde macera başkenti.'],London:['Birleşik Krallık','Thames köprüleri, pazarlar ve müze günleri.'],Athens:['Yunanistan','Akropolis manzarası ve canlı Plaka sokakları.'],Prague:['Çekya','Charles Köprüsü, kuleler ve eski şehir sokakları.'],Vienna:['Avusturya','Saraylar, kahvehaneler ve klasik müzik.'],Budapest:['Macaristan','Termal hamamlar ve Tuna geceleri.'],Reykjavik:['İzlanda','Vahşi İzlanda kıyısında renkli evler.'],Tokyo:['Japonya','Neon kavşaklar, tapınaklar ve ramen sokakları.'],Seoul:['Güney Kore','Saraylar, pazarlar ve dağ manzaraları.'],Hanoi:['Vietnam','Eski Mahalle gölleri ve sokak lezzetleri.'],['Kuala Lumpur']:['Malezya','Sokak lezzetleri üstünde İkiz Kuleler.'],Jaipur:['Hindistan','Pembe saraylar ve çarşı renkleri.'],Tbilisi:['Gürcistan','Eski balkonlar, şarap ve kale manzarası.'],['Mexico City']:['Meksika','Büyük caddeler, müzeler ve tacolar.'],['San Francisco']:['ABD','Sis, tepeler ve Golden Gate.'],Vancouver:['Kanada','Okyanus ile zirveler arasında liman şehri.'],['Buenos Aires']:['Arjantin','Tango, biftek ve renkli La Boca.'],Cartagena:['Kolombiya','Karayip eski şehrinde çiçekli balkonlar.'],Toronto:['Kanada','CN Kulesi, adalar ve dünya mutfakları.'],Zanzibar:['Tanzanya','Taş Şehir sokakları ve turkuaz deniz.'],Nairobi:['Kenya','Safari ülkesinin kıyısında şehir enerjisi.'],Petra:['Ürdün','Taşa oyulmuş gül kırmızısı Hazine.'],Auckland:['Yeni Zelanda','Liman yelkenleri ve volkanik tepeler.'],Perth:['Avustralya','Beyaz kumlu plajlara yakın güneşli nehir şehri.'],Muscat:['Umman','Dağlar ile deniz arasında beyaz binalar.']};
function renderCities(){
  $('#cities').innerHTML=pickCities().map(([city,country,,ico,blurb,perDay,grid,col,row],i)=>
   `<button type="button" class="city" data-city="${esc(city)}" data-perday="${perDay}"
     style="animation-delay:${i*0.07}s">
    <span class="photo" role="img" aria-label="${esc(city)} photo"
      style="background-image:url(/assets/cities-${grid}.webp);
      background-position:${col*50}% ${row*100}%"></span>
    <b>${ico} ${esc(city)}</b>
    <span class="ct">${esc(LANG==='tr'&&CITY_TR[city]?CITY_TR[city][0]:country)}</span>
    <span class="bl" style="display:block">${esc(LANG==='tr'&&CITY_TR[city]?CITY_TR[city][1]:blurb)}</span>
    <span class="hint" style="display:block">≈ ${fmt$(perDay)}${esc(T('perDay'))} · ${esc(T('planIt'))}</span>
   </button>`).join('');
  document.querySelectorAll('.city').forEach(el=>el.addEventListener('click',()=>{
    const form=$('#planForm'),days=Number(form.days.value||3);
    form.city.value=el.dataset.city;
    form.budget_usd.value=Number(el.dataset.perday)*days;
    form.scrollIntoView({behavior:'smooth',block:'center'});
    form.requestSubmit();
  }));
}
$('#shuffleCities').addEventListener('click',renderCities);
function renderInterests(){
  const checked=new Set([...document.querySelectorAll('#interests input:checked')].map(e=>e.value));
  $('#interests').innerHTML=INTERESTS.map(i=>
   `<label><input type="checkbox" name="interest" value="${i}"${checked.has(i)?' checked':''}>${esc(T('int'+i.charAt(0).toUpperCase()+i.slice(1))||i)}</label>`).join('');
}
try{renderInterests();}catch{}
const fetchJSON=(url,ms=9000)=>fetch(url,{signal:AbortSignal.timeout(ms)})
  .then(r=>{if(!r.ok)throw new Error(r.status);return r.json();});
async function load(){
  fetchJSON('/api/connector',20000).then(renderConn).catch(()=>{});
  const [overview,trips]=await Promise.all([
    fetchJSON('/api/overview'),fetchJSON('/api/trips')]);
  OVERVIEW=overview;TRIPS=Array.isArray(trips)?trips:[];
  renderStats();renderTrips();
}
function countUp(el,target,format){
  const t0=performance.now(),dur=800;
  (function tick(t){const k=Math.min(1,(t-t0)/dur),e=1-Math.pow(1-k,3);
    el.textContent=format(target*e);if(k<1)requestAnimationFrame(tick);})(t0);
}
function renderStats(){
  if(!OVERVIEW)return;
  const t=OVERVIEW.totals;
  const items=[['✈️',t.planned,T('plannedTrips'),v=>Math.round(v)],
    ['📅',t.days,T('travelDays'),v=>Math.round(v)],
    ['💰',t.budget_usd,T('plannedBudget'),v=>fmt$(v)],
    ['🌍',t.cities,T('citiesSaved'),v=>Math.round(v)]];
  $('#stats').innerHTML=items.map(([ico,,label])=>
    `<div class="stat"><b>${ico} <span class="num">0</span></b><span>${label}</span></div>`).join('')
    +(OVERVIEW.next_trip?`<div class="stat"><b>🧳 ${esc(OVERVIEW.next_trip.city)}</b><span>${esc(T('nextTrip'))}${OVERVIEW.next_trip.start_date?' · '+esc(OVERVIEW.next_trip.start_date):''}</span></div>`
      :`<div class="stat"><b>${esc(T('ready'))}</b><span>${esc(T('planFirst'))}</span></div>`);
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
  $('#tripCount').textContent=T('shown').replace('{a}',rows.length).replace('{b}',TRIPS.length);
  $('#trips').innerHTML=rows.length?rows.map((t,i)=>
   `<article class="trip" data-id="${esc(t.id)}" tabindex="0" style="animation-delay:${Math.min(i*0.05,0.4)}s">
    <div class="thumb" aria-hidden="true">${cityIcon(t.city)}</div>
    <div class="row"><h3>📍 ${esc(t.city)} <span class="stamp">${esc(T('st'+t.status.charAt(0).toUpperCase()+t.status.slice(1))||t.status)}</span></h3><span class="price">${fmt$(t.budget_usd)}</span></div>
    <div class="meta"><span class="badge">${esc(T('st'+t.status.charAt(0).toUpperCase()+t.status.slice(1))||t.status)}</span>
    <span class="badge">${t.days} ${esc(T('daysWord'))}</span>
    <span class="badge">${fmt$(t.budget_usd/Math.max(1,t.days))}${esc(T('perDay'))}</span>
    ${t.start_date?`<span class="badge">${esc(t.start_date)}${t.end_date?' → '+esc(t.end_date):''}</span>`:''}
    ${t.interests.map(x=>`<span class="badge">${esc(T('int'+x.charAt(0).toUpperCase()+x.slice(1))||x)}</span>`).join('')}</div>
    ${t.notes?`<div class="meta">${esc(t.notes)}</div>`:''}</article>`).join('')
   :'<p class="meta">'+esc(T('noTrips'))+'</p>';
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
function slideCell(grid,col,row){
  return `<div class="slide" style="background-image:url(/assets/cities-${grid}.webp);background-position:${col*50}% ${row*100}%"></div>`;
}
function cityGallery(city){
  const key=String(city||'').toLowerCase().trim();
  const hit=CITY_POOL.find(c=>c[0].toLowerCase()===key);
  const main=hit?slideCell(hit[6],hit[7],hit[8])
    :'<div class="slide full" style="background-image:url(/assets/plane.webp)"></div>';
  /* main city photo + 4 city-life scenes = 5-photo gallery */
  return main+slideCell('life',0,0)+slideCell('life',1,0)
    +slideCell('life',2,0)+slideCell('life',0,1);
}
function hotelSlides(i){
  const cells=[[i%3,0],[(i+1)%3,1],[(i+2)%3,0]];
  return `<div class="slides s3" role="img" aria-label="Hotel photos">
    <div class="strip" style="animation-delay:${i*1.7}s">
    ${cells.map(([c,r])=>slideCell('hotel',c,r)).join('')}</div></div>`;
}
const RATES={USD:1,EUR:0.92,GBP:0.79,TRY:34.5,JPY:155,CHF:0.88,AUD:1.52,CAD:1.36};
function countdown(t){
  if(!t.start_date)return'';
  const diff=Math.ceil((Date.parse(t.start_date)-Date.now())/86400000);
  if(diff>1)return T('daysLeft').replace('{n}',diff);
  if(diff===1)return T('tomorrow');
  if(diff===0)return T('todayDay');
  return T('tripDone');
}
function favs(){try{return JSON.parse(localStorage.getItem('yola-favs')||'[]')}catch{return[]}}
function renderPlan(p){
  const t=p.trip,pr=p.practical||{};
  const isFav=favs().includes(t.id);
  const share='#plan='+encodeURIComponent(JSON.stringify(
    {city:t.city,days:t.days,budget_usd:t.budget_usd,travellers:t.travellers,
     start_date:t.start_date,end_date:t.end_date,interests:t.interests}));
  const tabs=[[['overview',T('overview')],['stay',T('stay')],['map',T('map')],
    ['food',T('foodTab')],['practical',T('practical')],['tools',T('tools')]]];
  $('#planOut').innerHTML=
   `<div class="planhero" role="img" aria-label="${esc(t.city)} photo gallery">
     <div class="slides"><div class="strip">${cityGallery(t.city)}</div></div>
     <div class="dots"><i></i><i style="animation-delay:1s"></i><i style="animation-delay:2s"></i><i style="animation-delay:3s"></i><i style="animation-delay:4s"></i></div>
     <div class="cap">📍 ${esc(t.city)}${p.country?' · '+esc(p.country):''}
     <small>${t.days} ${esc(T('daysWord'))} · ${fmt$(t.budget_usd)}${t.start_date?' · '+esc(t.start_date)+(t.end_date?' → '+esc(t.end_date):''):''}</small></div></div>
    <div class="toolbar">
      <button type="button" class="ghost" id="favBtn">${isFav?T('favOn'):T('fav')}</button>
      <button type="button" class="ghost" id="shareBtn">${T('share')}</button>
      <span class="meta">${countdown(t)}</span>
      <span class="meta" id="shareMsg" role="status"></span>
    </div>
    <div class="tabs" role="tablist">${tabs.map(([id,label],i)=>
      `<button type="button" role="tab" class="tab${i===0?' on':''}" data-tab="${id}">${label}</button>`).join('')}</div>
    <div class="tabpane" data-pane="overview">
      ${p.tip?`<p class="meta">💡 ${esc(p.tip)}</p>`:''}
      <p class="meta">${fmt$(p.per_day_usd)}${esc(T('perDay'))}${t.travellers>1?' · '+fmt$(p.per_person_per_day_usd)+esc(T('perPersonDay')):''}
      · ${esc(T('dailySpend'))} ≈ ${fmt$(p.per_day_usd*0.62)} ${esc(T('afterStay'))}</p>
      ${p.days_plan.map((d,i)=>`<div class="day" style="animation:rise .45s ${Math.min(i*0.07,0.5)}s both"><h3><span class="num">${T('day')} ${d.day}</span> ${DAY_ICONS[i%DAY_ICONS.length]} · ${esc(d.title)}</h3>
        <p><b>${T('morning')}</b> ${esc(d.morning)}</p><p><b>${T('afternoon')}</b> ${esc(d.afternoon)}</p>
        <p><b>${T('evening')}</b> ${esc(d.evening)}</p></div>`).join('')}
      <h3 style="margin:14px 0 6px">${T('budgetBreak')}</h3>
      ${p.budget.map(b=>`<div class="bbar"><span>${b.icon} ${esc(b.label)}</span>
        <span class="track"><i data-w="${b.share*100}"></i></span>
        <span class="amt">${fmt$(b.amount_usd)}</span></div>`).join('')}
      <p class="meta">${esc(p.note)}</p>
      <h3 style="margin:14px 0 6px">${T('packing')} <span class="meta">${T('weatherAware')}</span></h3>
      <ul class="clean">${p.packing.map(x=>`<li>☐ ${esc(x)}</li>`).join('')}</ul>
    </div>
    <div class="tabpane" data-pane="stay" hidden>
      <h3 style="margin:4px 0 8px">${T('flights')}</h3>
      <div class="hotels">${(p.flights||[]).map((f,i)=>
       `<div class="hotel">${hotelSlides(i+1)}
        <div class="row"><b>${f.icon} ${esc(f.name)}</b>
        <span class="price">${fmt$(f.price_usd)}<small>${esc(T('perPerson'))}</small></span></div>
        <div class="meta">🕐 ${esc(T('departs'))} ${esc(f.depart)} · ${f.duration_h}h · ${f.stops?esc(T('stop1')):esc(T('direct'))}
        ${f.fits_budget?'· <span class="stamp">'+esc(T('fits'))+'</span>':'· '+esc(T('aboveTransport'))}</div>
        <div class="meta">≈ ${fmt$(f.total_usd)} ${esc(T('totalFor'))} ${t.travellers} ${esc(T('travellersWord'))}</div>
       </div>`).join('')}</div>
      <p class="meta">${esc(T('estNote'))}</p>
      <h3 style="margin:16px 0 8px">${T('hotels')}</h3>
      <div class="hotels">${(p.hotels||[]).map((h,i)=>
       `<div class="hotel">${hotelSlides(i)}
        <div class="row"><b>${h.icon} ${esc(h.name)}</b>
        <span class="price">${fmt$(h.nightly_usd)}<small>${esc(T('night'))}</small></span></div>
        <div class="meta">📍 ${esc(h.area)} · ⭐ ${h.score.toFixed(1)} ${esc(T('guestScore'))}
        ${h.fits_budget?'· <span class="stamp">'+esc(T('fits'))+'</span>':'· '+esc(T('aboveLodging'))}</div>
        <div class="meta">${esc(h.blurb)}</div>
        <div class="meta">≈ ${fmt$(h.total_usd)} · ${t.days} ${esc(T('nightsWord'))}${h.rooms>1?', '+h.rooms+' '+esc(T('roomsWord')):''}</div>
       </div>`).join('')}</div>
      <p class="meta">${esc(T('estNote'))}</p>
    </div>
    <div class="tabpane" data-pane="map" hidden>
      <h3 style="margin:4px 0 8px">${T('route')}</h3>
      <svg class="routemap" viewBox="0 0 100 62" role="img" aria-label="Route map">
        <path d="M ${(p.route||[]).map(r=>r.x+' '+r.y).join(' L ')}"/>
        ${(p.route||[]).map(r=>`<g><circle cx="${r.x}" cy="${r.y}" r="2.6"/><text x="${r.x}" y="${r.y-4}" text-anchor="middle">📍${r.day}</text></g>`).join('')}
      </svg>
      <p class="meta">${(p.route||[]).map(r=>`${esc(T('day'))} ${r.day}: ${esc(r.label)}`).join(' · ')}</p>
      <h3 style="margin:14px 0 8px">${T('weather')}</h3>
      <div class="weather">${(p.weather||[]).map(w=>
       `<div class="wday"><b>${esc(T('day'))} ${w.day}</b><span class="wico">${w.icon}</span>
        ${w.high_c}° / ${w.low_c}°C<div class="meta">${esc(w.label)}</div></div>`).join('')}</div>
      <p class="meta">${esc(T('weatherNote'))}</p>
    </div>
    <div class="tabpane" data-pane="food" hidden>
      <h3 style="margin:4px 0 8px">${T('foodTry')}</h3>
      <div class="hotels">${(pr.food||[]).map((f,i)=>
       `<div class="hotel">${hotelSlides(i+2)}<b>🍴 ${esc(f)}</b>
        <div class="meta">${esc(T('favLocal').replace('{city}',t.city))}</div></div>`).join('')}</div>
      <h3 style="margin:16px 0 8px">${T('sightsGal')}</h3>
      <div class="slides" style="height:210px"><div class="strip">${cityGallery(t.city)}</div></div>
      <ul class="clean" style="margin-top:10px">${(pr.sights||[]).map(s=>`<li>📍 ${esc(s)}</li>`).join('')}</ul>
    </div>
    <div class="tabpane" data-pane="practical" hidden>
      <h3 style="margin:4px 0 6px">${T('visa')}</h3><p class="meta">${esc(pr.visa||'')}</p>
      <h3 style="margin:14px 0 6px">${T('getting')}</h3>
      <ul class="clean">${(pr.transport||[]).map(x=>`<li>${esc(x)}</li>`).join('')}</ul>
      <h3 style="margin:14px 0 6px">${T('emergency')}</h3>
      <ul class="clean">${(pr.emergency||[]).map(x=>`<li>${esc(x)}</li>`).join('')}</ul>
      <p class="meta">${esc(T('generalNote'))}</p>
    </div>
    <div class="tabpane" data-pane="tools" hidden>
      <h3 style="margin:4px 0 8px">${T('converter')}</h3>
      <div class="toolbar"><input type="number" id="convAmt" value="${Math.round(t.budget_usd)}" min="0" style="max-width:140px">
      <select id="convCur">${Object.keys(RATES).filter(c=>c!=='USD').map(c=>`<option>${c}</option>`).join('')}</select>
      <b id="convOut"></b></div>
      <p class="meta">${esc(T('rateNote'))}</p>
      <h3 style="margin:16px 0 8px">${T('split')}</h3>
      <div class="toolbar"><label class="f">${T('people')}<input type="number" id="splitN" value="${t.travellers}" min="1" max="30"></label>
      <label class="f">${T('total')}<input type="number" id="splitTotal" value="${Math.round(t.budget_usd)}" min="0"></label>
      <b id="splitOut"></b></div>
      <h3 style="margin:16px 0 8px">${T('alert')}</h3>
      <div class="toolbar"><input type="number" id="alertAmt" placeholder="${T('alertPh')}" min="0" style="max-width:180px">
      <button type="button" class="ghost" id="alertBtn">${T('setAlert')}</button>
      <span class="meta" id="alertMsg"></span></div>
      <p class="meta">${esc(T('alertNote'))}</p>
      <h3 style="margin:16px 0 8px">${T('journal')}</h3>
      <textarea id="journal" rows="4" placeholder="${T('journalPh')}"
        style="width:100%;font:inherit;border-radius:11px;border:1px solid var(--line);background:var(--panel2);color:var(--text);padding:10px 13px"></textarea>
      <p class="meta">${esc(T('journalNote'))}</p>
      <h3 style="margin:16px 0 8px">${T('yourPhotos')}</h3>
      <input type="file" id="photoUp" accept="image/*" multiple>
      <div class="myphotos" id="myPhotos"></div>
      <p class="meta">${esc(T('photosNote'))}</p>
    </div>`;
  requestAnimationFrame(()=>document.querySelectorAll('.bbar .track i')
    .forEach(el=>el.style.width=el.dataset.w+'%'));
  document.querySelectorAll('.tab').forEach(btn=>btn.addEventListener('click',()=>{
    document.querySelectorAll('.tab').forEach(b=>b.classList.toggle('on',b===btn));
    document.querySelectorAll('.tabpane').forEach(pn=>pn.hidden=pn.dataset.pane!==btn.dataset.tab);
  }));
  $('#favBtn').addEventListener('click',()=>{
    let f=favs();const on=f.includes(t.id);
    f=on?f.filter(x=>x!==t.id):[...f,t.id];
    try{localStorage.setItem('yola-favs',JSON.stringify(f))}catch{}
    $('#favBtn').textContent=on?T('fav'):T('favOn');renderTrips();});
  $('#shareBtn').addEventListener('click',async()=>{
    const url=location.origin+location.pathname+share;
    history.replaceState(null,'',share);
    try{await navigator.clipboard.writeText(url);
      $('#shareMsg').textContent=T('copied');}
    catch{$('#shareMsg').textContent=url;}});
  const conv=()=>{const cur=$('#convCur').value;
    $('#convOut').textContent='≈ '+(Number($('#convAmt').value||0)*RATES[cur])
      .toLocaleString('en-US',{maximumFractionDigits:0})+' '+cur;};
  $('#convAmt').addEventListener('input',conv);
  $('#convCur').addEventListener('change',conv);conv();
  const split=()=>{$('#splitOut').textContent='≈ '+fmt$(
    Number($('#splitTotal').value||0)/Math.max(1,Number($('#splitN').value||1)))+' '+T('perPerson');};
  $('#splitN').addEventListener('input',split);
  $('#splitTotal').addEventListener('input',split);split();
  $('#alertBtn').addEventListener('click',()=>{
    const v=Number($('#alertAmt').value||0);if(!v)return;
    try{localStorage.setItem('yola-alert-'+t.city.toLowerCase(),String(v))}catch{}
    $('#alertMsg').textContent=t.budget_usd<=v
      ?T('alertUnder')
      :T('alertSet').replace('{city}',t.city).replace('{amt}',fmt$(v));});
  const jKey='yola-journal-'+t.id,journal=$('#journal');
  try{journal.value=localStorage.getItem(jKey)||''}catch{}
  journal.addEventListener('input',()=>{
    try{localStorage.setItem(jKey,journal.value)}catch{}});
  $('#photoUp').addEventListener('change',e=>{
    [...e.target.files].slice(0,12).forEach(file=>{
      const img=document.createElement('img');
      img.src=URL.createObjectURL(file);img.alt=file.name;
      $('#myPhotos').appendChild(img);});});
}
/* start/end dates and days stay in sync */
(()=>{const form=$('#planForm'),start=form.start_date,end=form.end_date,days=form.days;
  const DAY=86400000,iso=d=>d.toISOString().slice(0,10);
  function fromRange(){if(!start.value||!end.value)return;
    if(end.value<start.value){end.value=start.value;
      $('#planMsg').textContent=T('endMoved');}
    days.value=Math.min(30,Math.round((Date.parse(end.value)-Date.parse(start.value))/DAY)+1);}
  function fromDays(){if(!start.value)return;
    end.min=start.value;
    end.value=iso(new Date(Date.parse(start.value)+(Number(days.value||1)-1)*DAY));}
  start.addEventListener('change',()=>{end.min=start.value;
    if(end.value)fromRange();else fromDays();});
  end.addEventListener('change',fromRange);
  days.addEventListener('change',fromDays);})();
$('#planForm').addEventListener('submit',async e=>{e.preventDefault();
  const f=new FormData(e.target);
  const trip={city:f.get('city'),days:Number(f.get('days')),
    budget_usd:Number(f.get('budget_usd')),travellers:Number(f.get('travellers')||1),
    interests:f.getAll('interest')};
  if(f.get('start_date'))trip.start_date=f.get('start_date');
  if(f.get('end_date'))trip.end_date=f.get('end_date');
  if(trip.start_date&&trip.end_date&&trip.end_date<trip.start_date){
    $('#planMsg').textContent=T('endBefore');return;}
  $('#planMsg').textContent=T('sketching');
  const r=await fetch('/api/plan',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({trip,save:true})});
  if(r.ok){renderPlan(await r.json());$('#planMsg').textContent=T('savedMsg');load();}
  else $('#planMsg').textContent=T('planFail');});
['q','statusFilter','sortBy'].forEach(id=>$('#'+id).addEventListener('input',renderTrips));
function renderConn(conn){
  const pine=conn.pinecone||{},llm=conn.llm||{};
  $('#pineState').textContent=pine.state||'unknown';$('#pineDetail').textContent=pine.detail||'';
  $('#pineDot').className='status-dot'+(pine.state==='connected'?' on':'');
  const live=llm.state==='connected';
  $('#llmState').textContent=live?(llm.provider+(llm.model?' · '+llm.model:'')+' connected'):'local retrieval mode';
  $('#llmDetail').textContent=live?T('connLive'):(llm.detail||'');
  $('#llmDot').className='status-dot'+(live?' on':'');
  $('#chatMode').textContent=live
    ?T('chatLive'):T('chatLocal');
}
const themeBtn=$('#themeBtn');
function setTheme(dark){document.body.classList.toggle('dark',dark);
  try{themeBtn.textContent=dark?T('light'):T('dark');}catch{themeBtn.textContent=dark?'☀️ Light':'🌙 Dark';}
  try{localStorage.setItem('yola-theme',dark?'dark':'light')}catch{}}
themeBtn.addEventListener('click',()=>setTheme(!document.body.classList.contains('dark')));
try{setTheme(localStorage.getItem('yola-theme')==='dark')}catch{}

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
  div.setAttribute('aria-label','Yola is typing');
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
  }catch(err){data={answer:T('chatErr'),mode:'error'};}
  await sleep(Math.max(0,700-(Date.now()-started)));
  await streamInto(typing,data.answer||T('noAnswer'),
    data.mode==='local retrieval'?'local retrieval mode — composed from your saved trips + memory'
      :data.mode&&data.mode.startsWith('llm:')?'answered by '+data.mode.slice(4)+' via Sprites gateway'
      :data.mode||'');
  $('#sendBtn').disabled=false;asking=false;$('#chatInput').focus();
  load().catch(()=>{});
}
$('#chatForm').addEventListener('submit',e=>{e.preventDefault();
  const v=$('#chatInput').value.trim();if(!v)return;$('#chatInput').value='';ask(v);});
$('#clearChat').addEventListener('click',()=>{log.innerHTML='';greet();});
const CHIPS={
en:['Plan 3 days in Istanbul, budget $900','What should I pack?','How should I split a $600 budget?','Show my saved trips','Cheap eats in Kyoto?','A slow weekend in Antalya'],
tr:['İstanbul\u2019da 3 gün planla, bütçe 900 dolar','Ne paketlemeliyim?','600 dolar bütçeyi nasıl böleyim?','Kayıtlı gezilerimi göster','Kyoto\u2019da ucuz yemek?','Antalya\u2019da sakin bir hafta sonu'],
es:['Planifica 3 días en Estambul, presupuesto $900','¿Qué debo empacar?','Muestra mis viajes guardados','Comida barata en Kioto?'],
fr:['Planifie 3 jours à Istanbul, budget 900 $','Que dois-je emporter ?','Montre mes voyages enregistrés','Manger pas cher à Kyoto ?'],
de:['Plane 3 Tage in Istanbul, Budget 900 $','Was soll ich einpacken?','Zeig meine gespeicherten Reisen','Günstig essen in Kyoto?'],
it:['Pianifica 3 giorni a Istanbul, budget $900','Cosa devo mettere in valigia?','Mostra i miei viaggi salvati','Mangiare economico a Kyoto?'],
pt:['Planeia 3 dias em Istambul, orçamento $900','O que devo levar?','Mostra as minhas viagens guardadas','Comida barata em Quioto?'],
ru:['Спланируй 3 дня в Стамбуле, бюджет $900','Что взять с собой?','Покажи мои сохранённые поездки','Дешёвая еда в Киото?'],
ar:['خطط 3 أيام في إسطنبول، الميزانية 900 دولار','ماذا أحزم؟','اعرض رحلاتي المحفوظة','طعام رخيص في كيوتو؟'],
zh:['规划伊斯坦布尔3天，预算900美元','我该带什么？','显示我保存的旅行','京都便宜美食？'],
ja:['イスタンブール3日間、予算900ドルで計画して','何を持っていくべき？','保存した旅行を見せて','京都の安い食事は？'],
ko:['이스탄불 3일 계획, 예산 900달러','무엇을 챙겨야 하나요?','저장한 여행 보여줘','교토 저렴한 음식?'],
hi:['इस्तांबुल में 3 दिन की योजना, बजट $900','क्या पैक करूँ?','मेरी सहेजी यात्राएँ दिखाओ','क्योटो में सस्ता खाना?'],
nl:['Plan 3 dagen in Istanbul, budget $900','Wat moet ik inpakken?','Toon mijn opgeslagen reizen','Goedkoop eten in Kyoto?'],
pl:['Zaplanuj 3 dni w Stambule, budżet $900','Co spakować?','Pokaż moje zapisane podróże','Tanie jedzenie w Kioto?']};
function renderChips(){
  const box=$('#chips');if(!box)return;box.innerHTML='';
  (CHIPS[LANG]||CHIPS.en).forEach(q=>{
    const b=document.createElement('button');b.type='button';b.className='chip';b.textContent=q;
    b.addEventListener('click',()=>ask(q));box.appendChild(b);});
}
try{renderChips();}catch{}
/* ---- i18n: 15 languages, persisted, RTL-aware ---- */
const I18N={
en:{hero:'Plan the trip. <em>Wear the sweater.</em>',whereNext:'🌍 Where to next?',freshCities:'fresh cities every visit',shuffle:'🔀 Shuffle',tapCity:'Tap a city and Yola sketches the plan right away.',planTrip:'✈️ Plan a trip',city:'City',days:'Days',budget:'Budget (USD)',travellers:'Travellers',startDate:'Start date',endDate:'End date',sketch:'Sketch my plan',savedTrips:'🧳 Saved trips',searchPh:'Search city, interest, notes…',allStatuses:'All statuses',tapTrip:'Tap a trip to see its day-by-day plan again.',askYola:'💬 Ask Yola',clear:'Clear',chatPh:'Plan 3 days in Rome, budget $800…',send:'Send',connectors:'🔌 Sprites connectors',pineMemory:'Pinecone trip memory',chatModel:'Chat model',footer:'Built for Fly.io Hack-mas 2026 · Grand Prize quality, Ugliest Sweater warmth 🧶',planIt:'plan it →'},
tr:{hero:'Seyahati planla. <em>Kazağı giy.</em>',whereNext:'🌍 Sırada nereye?',freshCities:'her ziyarette yeni şehirler',shuffle:'🔀 Karıştır',tapCity:'Bir şehre dokun, Yola planı hemen çıkarsın.',planTrip:'✈️ Seyahat planla',city:'Şehir',days:'Gün',budget:'Bütçe (USD)',travellers:'Yolcu',startDate:'Başlangıç tarihi',endDate:'Bitiş tarihi',sketch:'Planımı çıkar',savedTrips:'🧳 Kayıtlı geziler',searchPh:'Şehir, ilgi, not ara…',allStatuses:'Tüm durumlar',tapTrip:'Gün gün planı tekrar görmek için geziye dokun.',askYola:'💬 Yola\u2019ya sor',clear:'Temizle',chatPh:'Roma\u2019da 3 gün planla, bütçe 800$…',send:'Gönder',connectors:'🔌 Sprites bağlayıcıları',pineMemory:'Pinecone gezi hafızası',chatModel:'Sohbet modeli',footer:'Fly.io Hack-mas 2026 için yapıldı · Büyük Ödül kalitesi, En Çirkin Kazak sıcaklığı 🧶',planIt:'planla →'},
es:{hero:'Planea el viaje. <em>Ponte el suéter.</em>',whereNext:'🌍 ¿A dónde ahora?',freshCities:'ciudades nuevas en cada visita',shuffle:'🔀 Mezclar',tapCity:'Toca una ciudad y Yola esboza el plan al instante.',planTrip:'✈️ Planear un viaje',city:'Ciudad',days:'Días',budget:'Presupuesto (USD)',travellers:'Viajeros',startDate:'Fecha de inicio',endDate:'Fecha de fin',sketch:'Esbozar mi plan',savedTrips:'🧳 Viajes guardados',searchPh:'Buscar ciudad, interés, notas…',allStatuses:'Todos los estados',tapTrip:'Toca un viaje para ver su plan día a día.',askYola:'💬 Pregunta a Yola',clear:'Borrar',chatPh:'Planea 3 días en Roma, presupuesto 800$…',send:'Enviar',connectors:'🔌 Conectores Sprites',pineMemory:'Memoria de viajes Pinecone',chatModel:'Modelo de chat',footer:'Hecho para Fly.io Hack-mas 2026 🧶',planIt:'planear →'},
fr:{hero:'Planifiez le voyage. <em>Portez le pull.</em>',whereNext:'🌍 Où aller ensuite ?',freshCities:'de nouvelles villes à chaque visite',shuffle:'🔀 Mélanger',tapCity:'Touchez une ville, Yola esquisse le plan aussitôt.',planTrip:'✈️ Planifier un voyage',city:'Ville',days:'Jours',budget:'Budget (USD)',travellers:'Voyageurs',startDate:'Date de début',endDate:'Date de fin',sketch:'Esquisser mon plan',savedTrips:'🧳 Voyages enregistrés',searchPh:'Rechercher ville, intérêt, notes…',allStatuses:'Tous les statuts',tapTrip:'Touchez un voyage pour revoir son plan jour par jour.',askYola:'💬 Demander à Yola',clear:'Effacer',chatPh:'3 jours à Rome, budget 800$…',send:'Envoyer',connectors:'🔌 Connecteurs Sprites',pineMemory:'Mémoire de voyage Pinecone',chatModel:'Modèle de chat',footer:'Créé pour Fly.io Hack-mas 2026 🧶',planIt:'planifier →'},
de:{hero:'Plane die Reise. <em>Trag den Pullover.</em>',whereNext:'🌍 Wohin als Nächstes?',freshCities:'neue Städte bei jedem Besuch',shuffle:'🔀 Mischen',tapCity:'Tippe auf eine Stadt, Yola skizziert sofort den Plan.',planTrip:'✈️ Reise planen',city:'Stadt',days:'Tage',budget:'Budget (USD)',travellers:'Reisende',startDate:'Startdatum',endDate:'Enddatum',sketch:'Meinen Plan skizzieren',savedTrips:'🧳 Gespeicherte Reisen',searchPh:'Stadt, Interesse, Notizen suchen…',allStatuses:'Alle Status',tapTrip:'Tippe auf eine Reise, um den Tagesplan zu sehen.',askYola:'💬 Yola fragen',clear:'Leeren',chatPh:'3 Tage Rom, Budget 800$…',send:'Senden',connectors:'🔌 Sprites-Konnektoren',pineMemory:'Pinecone-Reisegedächtnis',chatModel:'Chat-Modell',footer:'Gebaut für Fly.io Hack-mas 2026 🧶',planIt:'planen →'},
it:{hero:'Pianifica il viaggio. <em>Indossa il maglione.</em>',whereNext:'🌍 Dove andiamo?',freshCities:'città nuove a ogni visita',shuffle:'🔀 Mescola',tapCity:'Tocca una città e Yola abbozza subito il piano.',planTrip:'✈️ Pianifica un viaggio',city:'Città',days:'Giorni',budget:'Budget (USD)',travellers:'Viaggiatori',startDate:'Data di inizio',endDate:'Data di fine',sketch:'Abbozza il mio piano',savedTrips:'🧳 Viaggi salvati',searchPh:'Cerca città, interessi, note…',allStatuses:'Tutti gli stati',tapTrip:'Tocca un viaggio per rivedere il piano giorno per giorno.',askYola:'💬 Chiedi a Yola',clear:'Cancella',chatPh:'3 giorni a Roma, budget 800$…',send:'Invia',connectors:'🔌 Connettori Sprites',pineMemory:'Memoria viaggi Pinecone',chatModel:'Modello chat',footer:'Creato per Fly.io Hack-mas 2026 🧶',planIt:'pianifica →'},
pt:{hero:'Planeje a viagem. <em>Vista o suéter.</em>',whereNext:'🌍 Para onde agora?',freshCities:'cidades novas a cada visita',shuffle:'🔀 Embaralhar',tapCity:'Toque numa cidade e a Yola esboça o plano já.',planTrip:'✈️ Planear viagem',city:'Cidade',days:'Dias',budget:'Orçamento (USD)',travellers:'Viajantes',startDate:'Data de início',endDate:'Data de fim',sketch:'Esboçar meu plano',savedTrips:'🧳 Viagens guardadas',searchPh:'Pesquisar cidade, interesse, notas…',allStatuses:'Todos os estados',tapTrip:'Toque numa viagem para rever o plano dia a dia.',askYola:'💬 Perguntar à Yola',clear:'Limpar',chatPh:'3 dias em Roma, orçamento 800$…',send:'Enviar',connectors:'🔌 Conectores Sprites',pineMemory:'Memória de viagens Pinecone',chatModel:'Modelo de chat',footer:'Feito para o Fly.io Hack-mas 2026 🧶',planIt:'planear →'},
ru:{hero:'Планируй поездку. <em>Надень свитер.</em>',whereNext:'🌍 Куда дальше?',freshCities:'новые города при каждом визите',shuffle:'🔀 Перемешать',tapCity:'Нажмите на город — Yola сразу составит план.',planTrip:'✈️ Спланировать поездку',city:'Город',days:'Дни',budget:'Бюджет (USD)',travellers:'Путешественники',startDate:'Дата начала',endDate:'Дата окончания',sketch:'Составить план',savedTrips:'🧳 Сохранённые поездки',searchPh:'Поиск города, интересов, заметок…',allStatuses:'Все статусы',tapTrip:'Нажмите на поездку, чтобы увидеть план по дням.',askYola:'💬 Спросить Yola',clear:'Очистить',chatPh:'3 дня в Риме, бюджет 800$…',send:'Отправить',connectors:'🔌 Коннекторы Sprites',pineMemory:'Память поездок Pinecone',chatModel:'Модель чата',footer:'Сделано для Fly.io Hack-mas 2026 🧶',planIt:'планировать →'},
ar:{hero:'خطط للرحلة. <em>البس السترة.</em>',whereNext:'🌍 إلى أين بعد ذلك؟',freshCities:'مدن جديدة في كل زيارة',shuffle:'🔀 خلط',tapCity:'اضغط على مدينة وستضع Yola الخطة فورًا.',planTrip:'✈️ خطط لرحلة',city:'المدينة',days:'الأيام',budget:'الميزانية (دولار)',travellers:'المسافرون',startDate:'تاريخ البدء',endDate:'تاريخ الانتهاء',sketch:'ضع خطتي',savedTrips:'🧳 الرحلات المحفوظة',searchPh:'ابحث عن مدينة أو اهتمام أو ملاحظة…',allStatuses:'كل الحالات',tapTrip:'اضغط على رحلة لرؤية خطتها يومًا بيوم.',askYola:'💬 اسأل Yola',clear:'مسح',chatPh:'3 أيام في روما، الميزانية 800$…',send:'إرسال',connectors:'🔌 موصلات Sprites',pineMemory:'ذاكرة رحلات Pinecone',chatModel:'نموذج المحادثة',footer:'صُنع من أجل Fly.io Hack-mas 2026 🧶',planIt:'خطط →'},
zh:{hero:'规划旅程。<em>穿上毛衣。</em>',whereNext:'🌍 下一站去哪？',freshCities:'每次访问都有新城市',shuffle:'🔀 换一批',tapCity:'点一座城市，Yola 立刻为你草拟计划。',planTrip:'✈️ 规划旅行',city:'城市',days:'天数',budget:'预算 (USD)',travellers:'旅客',startDate:'开始日期',endDate:'结束日期',sketch:'生成我的计划',savedTrips:'🧳 已保存的旅行',searchPh:'搜索城市、兴趣、备注…',allStatuses:'全部状态',tapTrip:'点旅行可再次查看逐日计划。',askYola:'💬 问 Yola',clear:'清空',chatPh:'在罗马待3天，预算800美元…',send:'发送',connectors:'🔌 Sprites 连接器',pineMemory:'Pinecone 旅行记忆',chatModel:'聊天模型',footer:'为 Fly.io Hack-mas 2026 打造 🧶',planIt:'规划 →'},
ja:{hero:'旅を計画しよう。<em>セーターを着て。</em>',whereNext:'🌍 次はどこへ？',freshCities:'訪れるたびに新しい街',shuffle:'🔀 シャッフル',tapCity:'街をタップするとYolaがすぐ計画します。',planTrip:'✈️ 旅行を計画',city:'都市',days:'日数',budget:'予算 (USD)',travellers:'旅行者',startDate:'開始日',endDate:'終了日',sketch:'計画を作る',savedTrips:'🧳 保存した旅行',searchPh:'都市・興味・メモを検索…',allStatuses:'すべての状態',tapTrip:'旅行をタップして日別プランを再表示。',askYola:'💬 Yolaに聞く',clear:'クリア',chatPh:'ローマで3日、予算800ドル…',send:'送信',connectors:'🔌 Spritesコネクタ',pineMemory:'Pinecone旅行メモリ',chatModel:'チャットモデル',footer:'Fly.io Hack-mas 2026のために作成 🧶',planIt:'計画する →'},
ko:{hero:'여행을 계획하세요. <em>스웨터를 입고.</em>',whereNext:'🌍 다음은 어디로?',freshCities:'방문할 때마다 새로운 도시',shuffle:'🔀 섞기',tapCity:'도시를 누르면 Yola가 바로 계획을 세웁니다.',planTrip:'✈️ 여행 계획',city:'도시',days:'일수',budget:'예산 (USD)',travellers:'여행자',startDate:'시작일',endDate:'종료일',sketch:'내 계획 만들기',savedTrips:'🧳 저장된 여행',searchPh:'도시, 관심사, 메모 검색…',allStatuses:'모든 상태',tapTrip:'여행을 눌러 날짜별 계획을 다시 보세요.',askYola:'💬 Yola에게 묻기',clear:'지우기',chatPh:'로마 3일, 예산 800달러…',send:'보내기',connectors:'🔌 Sprites 커넥터',pineMemory:'Pinecone 여행 메모리',chatModel:'채팅 모델',footer:'Fly.io Hack-mas 2026을 위해 제작 🧶',planIt:'계획하기 →'},
hi:{hero:'यात्रा की योजना बनाओ। <em>स्वेटर पहनो।</em>',whereNext:'🌍 आगे कहाँ?',freshCities:'हर बार नए शहर',shuffle:'🔀 फेरबदल',tapCity:'किसी शहर पर टैप करो, Yola तुरंत योजना बनाएगी।',planTrip:'✈️ यात्रा की योजना',city:'शहर',days:'दिन',budget:'बजट (USD)',travellers:'यात्री',startDate:'शुरुआत की तारीख',endDate:'समाप्ति तारीख',sketch:'मेरी योजना बनाओ',savedTrips:'🧳 सहेजी गई यात्राएँ',searchPh:'शहर, रुचि, नोट खोजें…',allStatuses:'सभी स्थितियाँ',tapTrip:'दिन-वार योजना देखने के लिए यात्रा पर टैप करें।',askYola:'💬 Yola से पूछें',clear:'साफ़ करें',chatPh:'रोम में 3 दिन, बजट 800$…',send:'भेजें',connectors:'🔌 Sprites कनेक्टर',pineMemory:'Pinecone यात्रा स्मृति',chatModel:'चैट मॉडल',footer:'Fly.io Hack-mas 2026 के लिए बनाया गया 🧶',planIt:'योजना बनाएँ →'},
nl:{hero:'Plan de reis. <em>Draag de trui.</em>',whereNext:'🌍 Waarheen nu?',freshCities:'nieuwe steden bij elk bezoek',shuffle:'🔀 Schudden',tapCity:'Tik op een stad en Yola schetst meteen het plan.',planTrip:'✈️ Reis plannen',city:'Stad',days:'Dagen',budget:'Budget (USD)',travellers:'Reizigers',startDate:'Startdatum',endDate:'Einddatum',sketch:'Schets mijn plan',savedTrips:'🧳 Bewaarde reizen',searchPh:'Zoek stad, interesse, notities…',allStatuses:'Alle statussen',tapTrip:'Tik op een reis om het dagplan opnieuw te zien.',askYola:'💬 Vraag Yola',clear:'Wissen',chatPh:'3 dagen Rome, budget 800$…',send:'Versturen',connectors:'🔌 Sprites-connectoren',pineMemory:'Pinecone-reisgeheugen',chatModel:'Chatmodel',footer:'Gemaakt voor Fly.io Hack-mas 2026 🧶',planIt:'plannen →'},
pl:{hero:'Zaplanuj podróż. <em>Załóż sweter.</em>',whereNext:'🌍 Dokąd dalej?',freshCities:'nowe miasta przy każdej wizycie',shuffle:'🔀 Losuj',tapCity:'Dotknij miasta, a Yola od razu naszkicuje plan.',planTrip:'✈️ Zaplanuj podróż',city:'Miasto',days:'Dni',budget:'Budżet (USD)',travellers:'Podróżnicy',startDate:'Data rozpoczęcia',endDate:'Data zakończenia',sketch:'Naszkicuj mój plan',savedTrips:'🧳 Zapisane podróże',searchPh:'Szukaj miasta, zainteresowań, notatek…',allStatuses:'Wszystkie statusy',tapTrip:'Dotknij podróży, aby zobaczyć plan dzień po dniu.',askYola:'💬 Zapytaj Yolę',clear:'Wyczyść',chatPh:'3 dni w Rzymie, budżet 800$…',send:'Wyślij',connectors:'🔌 Łączniki Sprites',pineMemory:'Pamięć podróży Pinecone',chatModel:'Model czatu',footer:'Zbudowano na Fly.io Hack-mas 2026 🧶',planIt:'planuj →'}};
/* extended UI strings: every label in every language */
const X={
en:{tagline:'A personal travel-planner agent on a <b>Fly.io Sprite</b> — city, budget and days in; day-by-day plans, budget split, Pinecone memory and a real <b>Gemini</b> chat out. <b>Zero keys on the Sprite.</b>',overview:'📋 Overview',stay:'✈️ Flights & hotels',map:'🗺️ Map & weather',foodTab:'🍽️ Food & sights',practical:'🧭 Practical',tools:'🧰 Tools',fav:'🤍 Add to favourites',favOn:'❤️ Favourite',share:'🔗 Copy share link',copied:'Link copied ✓',budgetBreak:'Budget breakdown',packing:'🎒 Packing checklist',weatherAware:'(weather-aware)',flights:'🛫 Flight options',hotels:'🏨 Stays that fit your budget',estNote:'Example options sized to your budget — estimates, not live prices. Check current rates before booking.',route:'🗺️ Day-by-day route',weather:'🌦️ Weather outlook',weatherNote:'Seasonal estimate — not a live forecast.',foodTry:'🍽️ Local food to try',sightsGal:'📸 Sights gallery',visa:'🛂 Visa',getting:'🚇 Getting around',emergency:'🆘 Emergency & useful',generalNote:'General guidance only — confirm official rules.',converter:'💱 Currency converter',split:'👥 Group expense split',people:'People',total:'Total (USD)',perPerson:'per person',alert:'🔔 Price alert',alertPh:'Alert me under $…',setAlert:'Set alert',journal:'📓 Travel journal',journalPh:'Notes for this trip…',yourPhotos:'🖼️ Your photos',compare:'⚖️ Compare two cities',plannedTrips:'planned trips',travelDays:'travel days',plannedBudget:'planned budget',citiesSaved:'cities saved',nextTrip:'next trip',day:'Day',morning:'🌅 Morning',afternoon:'☀️ Afternoon',evening:'🌙 Evening',perDay:'/day',night:'/night',fits:'fits budget',greet:'Hello traveller! I am **Yola**. Tell me a city, your budget and how many days — or tap a suggestion above.'},
tr:{tagline:'<b>Fly.io Sprite</b> üzerinde kişisel seyahat planlayıcı — şehir, bütçe ve gün gir; gün gün plan, bütçe dağılımı, Pinecone hafızası ve gerçek <b>Gemini</b> sohbeti al. <b>Sprite\u2019ta sıfır anahtar.</b>',overview:'📋 Genel bakış',stay:'✈️ Uçuş & oteller',map:'🗺️ Harita & hava',foodTab:'🍽️ Yemek & gezilecekler',practical:'🧭 Pratik bilgiler',tools:'🧰 Araçlar',fav:'🤍 Favorilere ekle',favOn:'❤️ Favori',share:'🔗 Paylaşım linkini kopyala',copied:'Link kopyalandı ✓',budgetBreak:'Bütçe dağılımı',packing:'🎒 Bavul listesi',weatherAware:'(hava durumuna göre)',flights:'🛫 Uçak bileti seçenekleri',hotels:'🏨 Bütçene uygun oteller',estNote:'Bütçene göre örnek seçenekler — tahmini, canlı fiyat değil. Rezervasyondan önce güncel fiyatı kontrol et.',route:'🗺️ Gün gün rota',weather:'🌦️ Hava durumu görünümü',weatherNote:'Mevsimsel tahmin — canlı tahmin değil.',foodTry:'🍽️ Tadılacak yerel yemekler',sightsGal:'📸 Gezilecek yerler galerisi',visa:'🛂 Vize',getting:'🚇 Ulaşım rehberi',emergency:'🆘 Acil & faydalı',generalNote:'Yalnızca genel bilgi — resmi kuralları doğrula.',converter:'💱 Para birimi çevirici',split:'👥 Grup masraf bölüşme',people:'Kişi',total:'Toplam (USD)',perPerson:'kişi başı',alert:'🔔 Fiyat alarmı',alertPh:'Şunun altında haber ver $…',setAlert:'Alarm kur',journal:'📓 Seyahat günlüğü',journalPh:'Bu gezi için notlar…',yourPhotos:'🖼️ Fotoğrafların',compare:'⚖️ İki şehri karşılaştır',plannedTrips:'planlanan gezi',travelDays:'seyahat günü',plannedBudget:'planlanan bütçe',citiesSaved:'kayıtlı şehir',nextTrip:'sıradaki gezi',day:'Gün',morning:'🌅 Sabah',afternoon:'☀️ Öğleden sonra',evening:'🌙 Akşam',perDay:'/gün',night:'/gece',fits:'bütçeye uygun',greet:'Merhaba gezgin! Ben **Yola**. Bir şehir, bütçen ve kaç gün söyle — ya da yukarıdan bir öneriye dokun.'},
es:{tagline:'Agente personal de viajes en un <b>Sprite de Fly.io</b>: ciudad, presupuesto y días; planes día a día, reparto de presupuesto, memoria Pinecone y chat <b>Gemini</b> real. <b>Cero claves en el Sprite.</b>',overview:'📋 Resumen',stay:'✈️ Vuelos y hoteles',map:'🗺️ Mapa y clima',foodTab:'🍽️ Comida y lugares',practical:'🧭 Práctico',tools:'🧰 Herramientas',fav:'🤍 Añadir a favoritos',favOn:'❤️ Favorito',share:'🔗 Copiar enlace',copied:'Enlace copiado ✓',budgetBreak:'Reparto del presupuesto',packing:'🎒 Lista de equipaje',weatherAware:'(según el clima)',flights:'🛫 Opciones de vuelo',hotels:'🏨 Alojamientos según tu presupuesto',estNote:'Opciones de ejemplo según tu presupuesto: estimaciones, no precios en vivo.',route:'🗺️ Ruta día a día',weather:'🌦️ Pronóstico del clima',weatherNote:'Estimación estacional, no pronóstico en vivo.',foodTry:'🍽️ Comida local para probar',sightsGal:'📸 Galería de lugares',visa:'🛂 Visa',getting:'🚇 Cómo moverse',emergency:'🆘 Emergencias y útil',generalNote:'Solo orientación general: confirma las normas oficiales.',converter:'💱 Conversor de moneda',split:'👥 Dividir gastos en grupo',people:'Personas',total:'Total (USD)',perPerson:'por persona',alert:'🔔 Alerta de precio',alertPh:'Avísame bajo $…',setAlert:'Crear alerta',journal:'📓 Diario de viaje',journalPh:'Notas de este viaje…',yourPhotos:'🖼️ Tus fotos',compare:'⚖️ Comparar dos ciudades',plannedTrips:'viajes planeados',travelDays:'días de viaje',plannedBudget:'presupuesto planeado',citiesSaved:'ciudades guardadas',nextTrip:'próximo viaje',day:'Día',morning:'🌅 Mañana',afternoon:'☀️ Tarde',evening:'🌙 Noche',perDay:'/día',night:'/noche',fits:'encaja en el presupuesto',greet:'¡Hola viajero! Soy **Yola**. Dime una ciudad, tu presupuesto y cuántos días.'},
fr:{tagline:'Agent de voyage personnel sur un <b>Sprite Fly.io</b> : ville, budget et jours ; plans jour par jour, répartition du budget, mémoire Pinecone et vrai chat <b>Gemini</b>. <b>Zéro clé sur le Sprite.</b>',overview:'📋 Aperçu',stay:'✈️ Vols et hôtels',map:'🗺️ Carte et météo',foodTab:'🍽️ Cuisine et lieux',practical:'🧭 Pratique',tools:'🧰 Outils',fav:'🤍 Ajouter aux favoris',favOn:'❤️ Favori',share:'🔗 Copier le lien',copied:'Lien copié ✓',budgetBreak:'Répartition du budget',packing:'🎒 Liste de bagages',weatherAware:'(selon la météo)',flights:'🛫 Options de vol',hotels:'🏨 Hébergements selon votre budget',estNote:'Exemples selon votre budget : estimations, pas des prix en direct.',route:'🗺️ Itinéraire jour par jour',weather:'🌦️ Météo prévue',weatherNote:'Estimation saisonnière, pas une prévision en direct.',foodTry:'🍽️ Plats locaux à goûter',sightsGal:'📸 Galerie des lieux',visa:'🛂 Visa',getting:'🚇 Se déplacer',emergency:'🆘 Urgences et utile',generalNote:'Conseils généraux : confirmez les règles officielles.',converter:'💱 Convertisseur de devises',split:'👥 Partage des frais',people:'Personnes',total:'Total (USD)',perPerson:'par personne',alert:'🔔 Alerte prix',alertPh:'M\u2019alerter sous $…',setAlert:'Créer l\u2019alerte',journal:'📓 Journal de voyage',journalPh:'Notes pour ce voyage…',yourPhotos:'🖼️ Vos photos',compare:'⚖️ Comparer deux villes',plannedTrips:'voyages planifiés',travelDays:'jours de voyage',plannedBudget:'budget planifié',citiesSaved:'villes enregistrées',nextTrip:'prochain voyage',day:'Jour',morning:'🌅 Matin',afternoon:'☀️ Après-midi',evening:'🌙 Soir',perDay:'/jour',night:'/nuit',fits:'dans le budget',greet:'Bonjour voyageur ! Je suis **Yola**. Dites-moi une ville, votre budget et combien de jours.'},
de:{tagline:'Persönlicher Reise-Agent auf einem <b>Fly.io Sprite</b>: Stadt, Budget und Tage hinein; Tagespläne, Budgetaufteilung, Pinecone-Gedächtnis und echter <b>Gemini</b>-Chat heraus. <b>Null Schlüssel auf dem Sprite.</b>',overview:'📋 Überblick',stay:'✈️ Flüge & Hotels',map:'🗺️ Karte & Wetter',foodTab:'🍽️ Essen & Sehenswürdigkeiten',practical:'🧭 Praktisches',tools:'🧰 Werkzeuge',fav:'🤍 Zu Favoriten',favOn:'❤️ Favorit',share:'🔗 Link kopieren',copied:'Link kopiert ✓',budgetBreak:'Budgetaufteilung',packing:'🎒 Packliste',weatherAware:'(wetterabhängig)',flights:'🛫 Flugoptionen',hotels:'🏨 Unterkünfte für dein Budget',estNote:'Beispiele nach deinem Budget: Schätzungen, keine Live-Preise.',route:'🗺️ Route Tag für Tag',weather:'🌦️ Wetteraussicht',weatherNote:'Saisonale Schätzung, keine Live-Prognose.',foodTry:'🍽️ Lokales Essen probieren',sightsGal:'📸 Galerie der Orte',visa:'🛂 Visum',getting:'🚇 Fortbewegung',emergency:'🆘 Notfall & Nützliches',generalNote:'Nur allgemeine Hinweise: offizielle Regeln prüfen.',converter:'💱 Währungsrechner',split:'👥 Gruppenkosten teilen',people:'Personen',total:'Gesamt (USD)',perPerson:'pro Person',alert:'🔔 Preisalarm',alertPh:'Unter $ benachrichtigen…',setAlert:'Alarm setzen',journal:'📓 Reisetagebuch',journalPh:'Notizen zu dieser Reise…',yourPhotos:'🖼️ Deine Fotos',compare:'⚖️ Zwei Städte vergleichen',plannedTrips:'geplante Reisen',travelDays:'Reisetage',plannedBudget:'geplantes Budget',citiesSaved:'gespeicherte Städte',nextTrip:'nächste Reise',day:'Tag',morning:'🌅 Morgen',afternoon:'☀️ Nachmittag',evening:'🌙 Abend',perDay:'/Tag',night:'/Nacht',fits:'passt ins Budget',greet:'Hallo Reisender! Ich bin **Yola**. Nenne mir eine Stadt, dein Budget und wie viele Tage.'},
it:{tagline:'Agente di viaggio personale su uno <b>Sprite Fly.io</b>: città, budget e giorni; piani giorno per giorno, ripartizione del budget, memoria Pinecone e chat <b>Gemini</b> vera. <b>Zero chiavi sullo Sprite.</b>',overview:'📋 Panoramica',stay:'✈️ Voli e hotel',map:'🗺️ Mappa e meteo',foodTab:'🍽️ Cibo e luoghi',practical:'🧭 Pratico',tools:'🧰 Strumenti',fav:'🤍 Aggiungi ai preferiti',favOn:'❤️ Preferito',share:'🔗 Copia link',copied:'Link copiato ✓',budgetBreak:'Ripartizione del budget',packing:'🎒 Lista bagagli',weatherAware:'(in base al meteo)',flights:'🛫 Opzioni di volo',hotels:'🏨 Alloggi per il tuo budget',estNote:'Esempi in base al budget: stime, non prezzi live.',route:'🗺️ Itinerario giorno per giorno',weather:'🌦️ Meteo previsto',weatherNote:'Stima stagionale, non previsione live.',foodTry:'🍽️ Cibo locale da provare',sightsGal:'📸 Galleria dei luoghi',visa:'🛂 Visto',getting:'🚇 Muoversi',emergency:'🆘 Emergenze e utile',generalNote:'Solo indicazioni generali: conferma le regole ufficiali.',converter:'💱 Convertitore valuta',split:'👥 Divisione spese di gruppo',people:'Persone',total:'Totale (USD)',perPerson:'a persona',alert:'🔔 Avviso prezzo',alertPh:'Avvisami sotto $…',setAlert:'Imposta avviso',journal:'📓 Diario di viaggio',journalPh:'Note per questo viaggio…',yourPhotos:'🖼️ Le tue foto',compare:'⚖️ Confronta due città',plannedTrips:'viaggi pianificati',travelDays:'giorni di viaggio',plannedBudget:'budget pianificato',citiesSaved:'città salvate',nextTrip:'prossimo viaggio',day:'Giorno',morning:'🌅 Mattina',afternoon:'☀️ Pomeriggio',evening:'🌙 Sera',perDay:'/giorno',night:'/notte',fits:'nel budget',greet:'Ciao viaggiatore! Sono **Yola**. Dimmi una città, il budget e quanti giorni.'},
pt:{tagline:'Agente pessoal de viagens num <b>Sprite Fly.io</b>: cidade, orçamento e dias; planos dia a dia, divisão do orçamento, memória Pinecone e chat <b>Gemini</b> real. <b>Zero chaves no Sprite.</b>',overview:'📋 Visão geral',stay:'✈️ Voos e hotéis',map:'🗺️ Mapa e clima',foodTab:'🍽️ Comida e lugares',practical:'🧭 Prático',tools:'🧰 Ferramentas',fav:'🤍 Adicionar aos favoritos',favOn:'❤️ Favorito',share:'🔗 Copiar link',copied:'Link copiado ✓',budgetBreak:'Divisão do orçamento',packing:'🎒 Lista de bagagem',weatherAware:'(conforme o clima)',flights:'🛫 Opções de voo',hotels:'🏨 Estadia para o seu orçamento',estNote:'Exemplos conforme o orçamento: estimativas, não preços ao vivo.',route:'🗺️ Rota dia a dia',weather:'🌦️ Previsão do tempo',weatherNote:'Estimativa sazonal, não previsão ao vivo.',foodTry:'🍽️ Comida local para provar',sightsGal:'📸 Galeria de lugares',visa:'🛂 Visto',getting:'🚇 Como se deslocar',emergency:'🆘 Emergência e útil',generalNote:'Apenas orientação geral: confirme as regras oficiais.',converter:'💱 Conversor de moeda',split:'👥 Dividir despesas em grupo',people:'Pessoas',total:'Total (USD)',perPerson:'por pessoa',alert:'🔔 Alerta de preço',alertPh:'Avise-me abaixo de $…',setAlert:'Criar alerta',journal:'📓 Diário de viagem',journalPh:'Notas desta viagem…',yourPhotos:'🖼️ As suas fotos',compare:'⚖️ Comparar duas cidades',plannedTrips:'viagens planeadas',travelDays:'dias de viagem',plannedBudget:'orçamento planeado',citiesSaved:'cidades guardadas',nextTrip:'próxima viagem',day:'Dia',morning:'🌅 Manhã',afternoon:'☀️ Tarde',evening:'🌙 Noite',perDay:'/dia',night:'/noite',fits:'cabe no orçamento',greet:'Olá viajante! Sou a **Yola**. Diz-me uma cidade, o orçamento e quantos dias.'},
ru:{tagline:'Личный турагент на <b>Fly.io Sprite</b>: город, бюджет и дни — планы по дням, разбивка бюджета, память Pinecone и настоящий чат <b>Gemini</b>. <b>Ноль ключей на Sprite.</b>',overview:'📋 Обзор',stay:'✈️ Рейсы и отели',map:'🗺️ Карта и погода',foodTab:'🍽️ Еда и места',practical:'🧭 Практично',tools:'🧰 Инструменты',fav:'🤍 В избранное',favOn:'❤️ Избранное',share:'🔗 Копировать ссылку',copied:'Ссылка скопирована ✓',budgetBreak:'Разбивка бюджета',packing:'🎒 Список вещей',weatherAware:'(с учётом погоды)',flights:'🛫 Варианты рейсов',hotels:'🏨 Жильё под ваш бюджет',estNote:'Примеры под ваш бюджет: оценки, не живые цены.',route:'🗺️ Маршрут по дням',weather:'🌦️ Прогноз погоды',weatherNote:'Сезонная оценка, не живой прогноз.',foodTry:'🍽️ Местная еда',sightsGal:'📸 Галерея мест',visa:'🛂 Виза',getting:'🚇 Транспорт',emergency:'🆘 Экстренно и полезно',generalNote:'Только общие советы: проверяйте официальные правила.',converter:'💱 Конвертер валют',split:'👥 Делить расходы группой',people:'Люди',total:'Итого (USD)',perPerson:'на человека',alert:'🔔 Ценовой алерт',alertPh:'Сообщить ниже $…',setAlert:'Установить',journal:'📓 Дневник путешествия',journalPh:'Заметки к поездке…',yourPhotos:'🖼️ Ваши фото',compare:'⚖️ Сравнить два города',plannedTrips:'запланированных поездок',travelDays:'дней путешествий',plannedBudget:'запланированный бюджет',citiesSaved:'сохранённых городов',nextTrip:'следующая поездка',day:'День',morning:'🌅 Утро',afternoon:'☀️ День',evening:'🌙 Вечер',perDay:'/день',night:'/ночь',fits:'в бюджете',greet:'Привет, путешественник! Я **Yola**. Назови город, бюджет и сколько дней.'},
ar:{tagline:'وكيل سفر شخصي على <b>Fly.io Sprite</b>: المدينة والميزانية والأيام؛ خطط يومية وتقسيم الميزانية وذاكرة Pinecone ومحادثة <b>Gemini</b> حقيقية. <b>لا مفاتيح على Sprite.</b>',overview:'📋 نظرة عامة',stay:'✈️ الرحلات والفنادق',map:'🗺️ الخريطة والطقس',foodTab:'🍽️ الطعام والأماكن',practical:'🧭 عملي',tools:'🧰 أدوات',fav:'🤍 أضف إلى المفضلة',favOn:'❤️ مفضلة',share:'🔗 نسخ رابط المشاركة',copied:'تم نسخ الرابط ✓',budgetBreak:'تقسيم الميزانية',packing:'🎒 قائمة الأمتعة',weatherAware:'(حسب الطقس)',flights:'🛫 خيارات الطيران',hotels:'🏨 إقامة تناسب ميزانيتك',estNote:'أمثلة حسب ميزانيتك: تقديرات، ليست أسعارًا مباشرة.',route:'🗺️ المسار يومًا بيوم',weather:'🌦️ توقعات الطقس',weatherNote:'تقدير موسمي، ليس توقعًا مباشرًا.',foodTry:'🍽️ طعام محلي لتجربته',sightsGal:'📸 معرض الأماكن',visa:'🛂 التأشيرة',getting:'🚇 التنقل',emergency:'🆘 الطوارئ والمفيد',generalNote:'إرشادات عامة فقط: تأكد من القواعد الرسمية.',converter:'💱 محول العملات',split:'👥 تقسيم مصاريف المجموعة',people:'الأشخاص',total:'المجموع (دولار)',perPerson:'للشخص',alert:'🔔 تنبيه السعر',alertPh:'نبهني تحت $…',setAlert:'تعيين التنبيه',journal:'📓 يوميات السفر',journalPh:'ملاحظات لهذه الرحلة…',yourPhotos:'🖼️ صورك',compare:'⚖️ قارن مدينتين',plannedTrips:'رحلات مخططة',travelDays:'أيام سفر',plannedBudget:'ميزانية مخططة',citiesSaved:'مدن محفوظة',nextTrip:'الرحلة التالية',day:'اليوم',morning:'🌅 الصباح',afternoon:'☀️ بعد الظهر',evening:'🌙 المساء',perDay:'/يوم',night:'/ليلة',fits:'يناسب الميزانية',greet:'مرحبًا أيها المسافر! أنا **Yola**. أخبرني بمدينة وميزانيتك وعدد الأيام.'},
zh:{tagline:'运行在 <b>Fly.io Sprite</b> 上的个人旅行助手：输入城市、预算和天数，得到逐日计划、预算分配、Pinecone 记忆和真实的 <b>Gemini</b> 聊天。<b>Sprite 上零密钥。</b>',overview:'📋 概览',stay:'✈️ 航班与酒店',map:'🗺️ 地图与天气',foodTab:'🍽️ 美食与景点',practical:'🧭 实用信息',tools:'🧰 工具',fav:'🤍 加入收藏',favOn:'❤️ 已收藏',share:'🔗 复制分享链接',copied:'链接已复制 ✓',budgetBreak:'预算分配',packing:'🎒 行李清单',weatherAware:'（按天气）',flights:'🛫 航班选项',hotels:'🏨 适合预算的住宿',estNote:'按预算给出的示例：为估算，非实时价格。',route:'🗺️ 逐日路线',weather:'🌦️ 天气展望',weatherNote:'季节性估算，非实时预报。',foodTry:'🍽️ 本地美食',sightsGal:'📸 景点画廊',visa:'🛂 签证',getting:'🚇 交通指南',emergency:'🆘 紧急与实用',generalNote:'仅为一般建议：请确认官方规则。',converter:'💱 货币换算',split:'👥 团体分摊',people:'人数',total:'总计 (USD)',perPerson:'每人',alert:'🔔 价格提醒',alertPh:'低于 $ 时提醒我…',setAlert:'设置提醒',journal:'📓 旅行日记',journalPh:'这次旅行的笔记…',yourPhotos:'🖼️ 你的照片',compare:'⚖️ 比较两座城市',plannedTrips:'已计划旅行',travelDays:'旅行天数',plannedBudget:'计划预算',citiesSaved:'已保存城市',nextTrip:'下一次旅行',day:'第',morning:'🌅 上午',afternoon:'☀️ 下午',evening:'🌙 晚上',perDay:'/天',night:'/晚',fits:'符合预算',greet:'你好，旅行者！我是 **Yola**。告诉我城市、预算和天数。'},
ja:{tagline:'<b>Fly.io Sprite</b> 上のパーソナル旅行エージェント：都市・予算・日数を入れると、日別プラン、予算配分、Pineconeメモリ、本物の<b>Gemini</b>チャットが返ります。<b>Spriteにキーはゼロ。</b>',overview:'📋 概要',stay:'✈️ フライトとホテル',map:'🗺️ 地図と天気',foodTab:'🍽️ 食事と名所',practical:'🧭 実用情報',tools:'🧰 ツール',fav:'🤍 お気に入りに追加',favOn:'❤️ お気に入り',share:'🔗 リンクをコピー',copied:'リンクをコピーしました ✓',budgetBreak:'予算配分',packing:'🎒 持ち物リスト',weatherAware:'（天気に合わせて）',flights:'🛫 フライト候補',hotels:'🏨 予算に合う宿',estNote:'予算に合わせた例：推定で、リアルタイム価格ではありません。',route:'🗺️ 日別ルート',weather:'🌦️ 天気の見通し',weatherNote:'季節的な推定で、ライブ予報ではありません。',foodTry:'🍽️ 地元グルメ',sightsGal:'📸 名所ギャラリー',visa:'🛂 ビザ',getting:'🚇 移動ガイド',emergency:'🆘 緊急・お役立ち',generalNote:'一般的な案内のみ：公式ルールを確認してください。',converter:'💱 通貨換算',split:'👥 グループ割り勘',people:'人数',total:'合計 (USD)',perPerson:'1人あたり',alert:'🔔 価格アラート',alertPh:'$以下で知らせる…',setAlert:'アラート設定',journal:'📓 旅行日記',journalPh:'この旅のメモ…',yourPhotos:'🖼️ あなたの写真',compare:'⚖️ 2都市を比較',plannedTrips:'計画した旅行',travelDays:'旅行日数',plannedBudget:'計画予算',citiesSaved:'保存した都市',nextTrip:'次の旅行',day:'日目',morning:'🌅 朝',afternoon:'☀️ 午後',evening:'🌙 夜',perDay:'/日',night:'/泊',fits:'予算内',greet:'こんにちは、旅人さん！**Yola**です。都市と予算と日数を教えてください。'},
ko:{tagline:'<b>Fly.io Sprite</b> 위의 개인 여행 에이전트: 도시, 예산, 일수를 넣으면 날짜별 계획, 예산 배분, Pinecone 메모리, 실제 <b>Gemini</b> 채팅이 나옵니다. <b>Sprite에 키 없음.</b>',overview:'📋 개요',stay:'✈️ 항공권과 호텔',map:'🗺️ 지도와 날씨',foodTab:'🍽️ 음식과 명소',practical:'🧭 실용 정보',tools:'🧰 도구',fav:'🤍 즐겨찾기에 추가',favOn:'❤️ 즐겨찾기',share:'🔗 공유 링크 복사',copied:'링크 복사됨 ✓',budgetBreak:'예산 배분',packing:'🎒 짐 목록',weatherAware:'(날씨 맞춤)',flights:'🛫 항공권 옵션',hotels:'🏨 예산에 맞는 숙소',estNote:'예산에 맞춘 예시: 추정이며 실시간 가격이 아닙니다.',route:'🗺️ 날짜별 경로',weather:'🌦️ 날씨 전망',weatherNote:'계절 추정이며 실시간 예보가 아닙니다.',foodTry:'🍽️ 현지 음식',sightsGal:'📸 명소 갤러리',visa:'🛂 비자',getting:'🚇 이동 안내',emergency:'🆘 긴급 및 유용 정보',generalNote:'일반 안내일 뿐입니다: 공식 규칙을 확인하세요.',converter:'💱 환율 계산기',split:'👥 그룹 비용 나누기',people:'인원',total:'합계 (USD)',perPerson:'1인당',alert:'🔔 가격 알림',alertPh:'$ 이하로 알리기…',setAlert:'알림 설정',journal:'📓 여행 일기',journalPh:'이번 여행 메모…',yourPhotos:'🖼️ 내 사진',compare:'⚖️ 두 도시 비교',plannedTrips:'계획한 여행',travelDays:'여행 일수',plannedBudget:'계획 예산',citiesSaved:'저장된 도시',nextTrip:'다음 여행',day:'일차',morning:'🌅 아침',afternoon:'☀️ 오후',evening:'🌙 저녁',perDay:'/일',night:'/박',fits:'예산에 맞음',greet:'안녕하세요, 여행자님! 저는 **Yola**입니다. 도시와 예산, 일수를 알려주세요.'},
hi:{tagline:'<b>Fly.io Sprite</b> पर व्यक्तिगत यात्रा एजेंट: शहर, बजट और दिन डालो; दिन-वार योजना, बजट विभाजन, Pinecone स्मृति और असली <b>Gemini</b> चैट पाओ। <b>Sprite पर शून्य कुंजियाँ।</b>',overview:'📋 अवलोकन',stay:'✈️ उड़ानें और होटल',map:'🗺️ नक्शा और मौसम',foodTab:'🍽️ खाना और स्थान',practical:'🧭 व्यावहारिक',tools:'🧰 उपकरण',fav:'🤍 पसंदीदा में जोड़ें',favOn:'❤️ पसंदीदा',share:'🔗 लिंक कॉपी करें',copied:'लिंक कॉपी हुआ ✓',budgetBreak:'बजट विभाजन',packing:'🎒 सामान सूची',weatherAware:'(मौसम के अनुसार)',flights:'🛫 उड़ान विकल्प',hotels:'🏨 बजट के अनुसार ठहराव',estNote:'बजट के अनुसार उदाहरण: अनुमान, लाइव कीमतें नहीं।',route:'🗺️ दिन-वार मार्ग',weather:'🌦️ मौसम पूर्वानुमान',weatherNote:'मौसमी अनुमान, लाइव पूर्वानुमान नहीं।',foodTry:'🍽️ स्थानीय खाना',sightsGal:'📸 स्थान गैलरी',visa:'🛂 वीज़ा',getting:'🚇 आवागमन',emergency:'🆘 आपातकाल और उपयोगी',generalNote:'केवल सामान्य मार्गदर्शन: आधिकारिक नियम 확인 करें।',converter:'💱 मुद्रा परिवर्तक',split:'👥 समूह खर्च बाँटना',people:'लोग',total:'कुल (USD)',perPerson:'प्रति व्यक्ति',alert:'🔔 मूल्य अलर्ट',alertPh:'$ से नीचे बताओ…',setAlert:'अलर्ट लगाओ',journal:'📓 यात्रा डायरी',journalPh:'इस यात्रा के नोट्स…',yourPhotos:'🖼️ आपकी तस्वीरें',compare:'⚖️ दो शहरों की तुलना',plannedTrips:'नियोजित यात्राएँ',travelDays:'यात्रा दिन',plannedBudget:'नियोजित बजट',citiesSaved:'सहेजे शहर',nextTrip:'अगली यात्रा',day:'दिन',morning:'🌅 सुबह',afternoon:'☀️ दोपहर',evening:'🌙 शाम',perDay:'/दिन',night:'/रात',fits:'बजट में',greet:'नमस्ते यात्री! मैं **Yola** हूँ। शहर, बजट और कितने दिन बताओ।'},
nl:{tagline:'Persoonlijke reisagent op een <b>Fly.io Sprite</b>: stad, budget en dagen erin; dagplannen, budgetverdeling, Pinecone-geheugen en echte <b>Gemini</b>-chat eruit. <b>Nul sleutels op de Sprite.</b>',overview:'📋 Overzicht',stay:'✈️ Vluchten & hotels',map:'🗺️ Kaart & weer',foodTab:'🍽️ Eten & bezienswaardigheden',practical:'🧭 Praktisch',tools:'🧰 Hulpmiddelen',fav:'🤍 Aan favorieten',favOn:'❤️ Favoriet',share:'🔗 Link kopiëren',copied:'Link gekopieerd ✓',budgetBreak:'Budgetverdeling',packing:'🎒 Paklijst',weatherAware:'(weersafhankelijk)',flights:'🛫 Vluchtopties',hotels:'🏨 Verblijf voor je budget',estNote:'Voorbeelden naar je budget: schattingen, geen live prijzen.',route:'🗺️ Route per dag',weather:'🌦️ Weersvooruitzicht',weatherNote:'Seizoensschatting, geen live voorspelling.',foodTry:'🍽️ Lokaal eten',sightsGal:'📸 Galerij',visa:'🛂 Visum',getting:'🚇 Vervoer',emergency:'🆘 Nood & nuttig',generalNote:'Alleen algemene info: controleer officiële regels.',converter:'💱 Valutarekenmachine',split:'👥 Groepskosten delen',people:'Personen',total:'Totaal (USD)',perPerson:'per persoon',alert:'🔔 Prijsalarm',alertPh:'Meld onder $…',setAlert:'Alarm instellen',journal:'📓 Reisdagboek',journalPh:'Notities voor deze reis…',yourPhotos:'🖼️ Jouw foto\u2019s',compare:'⚖️ Vergelijk twee steden',plannedTrips:'geplande reizen',travelDays:'reisdagen',plannedBudget:'gepland budget',citiesSaved:'bewaarde steden',nextTrip:'volgende reis',day:'Dag',morning:'🌅 Ochtend',afternoon:'☀️ Middag',evening:'🌙 Avond',perDay:'/dag',night:'/nacht',fits:'past in budget',greet:'Hallo reiziger! Ik ben **Yola**. Vertel me een stad, je budget en hoeveel dagen.'},
pl:{tagline:'Osobisty agent podróży na <b>Fly.io Sprite</b>: miasto, budżet i dni; plany dzień po dniu, podział budżetu, pamięć Pinecone i prawdziwy czat <b>Gemini</b>. <b>Zero kluczy na Sprite.</b>',overview:'📋 Przegląd',stay:'✈️ Loty i hotele',map:'🗺️ Mapa i pogoda',foodTab:'🍽️ Jedzenie i miejsca',practical:'🧭 Praktyczne',tools:'🧰 Narzędzia',fav:'🤍 Dodaj do ulubionych',favOn:'❤️ Ulubione',share:'🔗 Kopiuj link',copied:'Link skopiowany ✓',budgetBreak:'Podział budżetu',packing:'🎒 Lista pakowania',weatherAware:'(według pogody)',flights:'🛫 Opcje lotów',hotels:'🏨 Noclegi na twój budżet',estNote:'Przykłady według budżetu: szacunki, nie ceny na żywo.',route:'🗺️ Trasa dzień po dniu',weather:'🌦️ Prognoza pogody',weatherNote:'Szacunek sezonowy, nie prognoza na żywo.',foodTry:'🍽️ Lokalne jedzenie',sightsGal:'📸 Galeria miejsc',visa:'🛂 Wiza',getting:'🚇 Transport',emergency:'🆘 Alarmowe i przydatne',generalNote:'Tylko ogólne wskazówki: sprawdź oficjalne zasady.',converter:'💱 Przelicznik walut',split:'👥 Podział kosztów grupy',people:'Osoby',total:'Razem (USD)',perPerson:'na osobę',alert:'🔔 Alert cenowy',alertPh:'Powiadom poniżej $…',setAlert:'Ustaw alert',journal:'📓 Dziennik podróży',journalPh:'Notatki z tej podróży…',yourPhotos:'🖼️ Twoje zdjęcia',compare:'⚖️ Porównaj dwa miasta',plannedTrips:'zaplanowanych podróży',travelDays:'dni podróży',plannedBudget:'zaplanowany budżet',citiesSaved:'zapisanych miast',nextTrip:'następna podróż',day:'Dzień',morning:'🌅 Rano',afternoon:'☀️ Popołudnie',evening:'🌙 Wieczór',perDay:'/dzień',night:'/noc',fits:'mieści się w budżecie',greet:'Cześć podróżniku! Jestem **Yola**. Podaj miasto, budżet i liczbę dni.'}};
for(const l in X)Object.assign(I18N[l],X[l]);
const Y={
en:{shown:'{a} of {b} shown',noTrips:'No trips match yet. Sketch one above. ✈️',loadFail:'Trips could not load. Check your connection and refresh.',loadingTrips:'Loading your trips…',sortDate:'Sort: start date',sortBudget:'Sort: budget',sortDays:'Sort: days',sortCity:'Sort: city',stPlanned:'planned',stBooked:'booked',stWishlist:'wishlist',stDone:'done',savedMsg:'Saved to your trips. 🧳',daysWord:'day(s)',intHistory:'history',intFood:'food',intNature:'nature',intMuseums:'museums',intNightlife:'nightlife',intShopping:'shopping',intFamily:'family',intPhotography:'photography'},
tr:{shown:'{b} geziden {a} tanesi gösteriliyor',noTrips:'Henüz eşleşen gezi yok. Yukarıdan bir plan çıkar. ✈️',loadFail:'Geziler yüklenemedi. Bağlantını kontrol edip sayfayı yenile.',loadingTrips:'Gezilerin yükleniyor…',sortDate:'Sırala: başlangıç tarihi',sortBudget:'Sırala: bütçe',sortDays:'Sırala: gün',sortCity:'Sırala: şehir',stPlanned:'planlandı',stBooked:'rezervasyon yapıldı',stWishlist:'istek listesi',stDone:'tamamlandı',savedMsg:'Gezilerine kaydedildi. 🧳',daysWord:'gün',intHistory:'tarih',intFood:'yemek',intNature:'doğa',intMuseums:'müzeler',intNightlife:'gece hayatı',intShopping:'alışveriş',intFamily:'aile',intPhotography:'fotoğrafçılık'},
es:{shown:'{a} de {b} mostrados',noTrips:'Aún no hay viajes que coincidan. Esboza uno arriba. ✈️',loadFail:'No se pudieron cargar los viajes. Revisa tu conexión y actualiza.',loadingTrips:'Cargando tus viajes…',sortDate:'Ordenar: fecha de inicio',sortBudget:'Ordenar: presupuesto',sortDays:'Ordenar: días',sortCity:'Ordenar: ciudad',stPlanned:'planeado',stBooked:'reservado',stWishlist:'lista de deseos',stDone:'hecho',savedMsg:'Guardado en tus viajes. 🧳',daysWord:'día(s)',intHistory:'historia',intFood:'comida',intNature:'naturaleza',intMuseums:'museos',intNightlife:'vida nocturna',intShopping:'compras',intFamily:'familia',intPhotography:'fotografía'},
fr:{shown:'{a} sur {b} affichés',noTrips:'Aucun voyage correspondant. Esquissez-en un ci-dessus. ✈️',loadFail:'Impossible de charger les voyages. Vérifiez votre connexion et actualisez.',loadingTrips:'Chargement de vos voyages…',sortDate:'Trier : date de début',sortBudget:'Trier : budget',sortDays:'Trier : jours',sortCity:'Trier : ville',stPlanned:'planifié',stBooked:'réservé',stWishlist:'liste de souhaits',stDone:'terminé',savedMsg:'Enregistré dans vos voyages. 🧳',daysWord:'jour(s)',intHistory:'histoire',intFood:'cuisine',intNature:'nature',intMuseums:'musées',intNightlife:'vie nocturne',intShopping:'shopping',intFamily:'famille',intPhotography:'photographie'},
de:{shown:'{a} von {b} angezeigt',noTrips:'Noch keine passenden Reisen. Skizziere oben eine. ✈️',loadFail:'Reisen konnten nicht geladen werden. Verbindung prüfen und neu laden.',loadingTrips:'Deine Reisen werden geladen…',sortDate:'Sortieren: Startdatum',sortBudget:'Sortieren: Budget',sortDays:'Sortieren: Tage',sortCity:'Sortieren: Stadt',stPlanned:'geplant',stBooked:'gebucht',stWishlist:'Wunschliste',stDone:'erledigt',savedMsg:'In deinen Reisen gespeichert. 🧳',daysWord:'Tag(e)',intHistory:'Geschichte',intFood:'Essen',intNature:'Natur',intMuseums:'Museen',intNightlife:'Nachtleben',intShopping:'Shopping',intFamily:'Familie',intPhotography:'Fotografie'},
it:{shown:'{a} di {b} mostrati',noTrips:'Nessun viaggio corrispondente. Abbozzane uno sopra. ✈️',loadFail:'Impossibile caricare i viaggi. Controlla la connessione e aggiorna.',loadingTrips:'Caricamento dei tuoi viaggi…',sortDate:'Ordina: data di inizio',sortBudget:'Ordina: budget',sortDays:'Ordina: giorni',sortCity:'Ordina: città',stPlanned:'pianificato',stBooked:'prenotato',stWishlist:'lista dei desideri',stDone:'fatto',savedMsg:'Salvato nei tuoi viaggi. 🧳',daysWord:'giorno/i',intHistory:'storia',intFood:'cibo',intNature:'natura',intMuseums:'musei',intNightlife:'vita notturna',intShopping:'shopping',intFamily:'famiglia',intPhotography:'fotografia'},
pt:{shown:'{a} de {b} mostrados',noTrips:'Ainda não há viagens correspondentes. Esboça uma acima. ✈️',loadFail:'Não foi possível carregar as viagens. Verifica a ligação e atualiza.',loadingTrips:'A carregar as tuas viagens…',sortDate:'Ordenar: data de início',sortBudget:'Ordenar: orçamento',sortDays:'Ordenar: dias',sortCity:'Ordenar: cidade',stPlanned:'planeado',stBooked:'reservado',stWishlist:'lista de desejos',stDone:'feito',savedMsg:'Guardado nas tuas viagens. 🧳',daysWord:'dia(s)',intHistory:'história',intFood:'comida',intNature:'natureza',intMuseums:'museus',intNightlife:'vida noturna',intShopping:'compras',intFamily:'família',intPhotography:'fotografia'},
ru:{shown:'показано {a} из {b}',noTrips:'Подходящих поездок пока нет. Составь план выше. ✈️',loadFail:'Не удалось загрузить поездки. Проверь соединение и обнови страницу.',loadingTrips:'Загружаем твои поездки…',sortDate:'Сортировка: дата начала',sortBudget:'Сортировка: бюджет',sortDays:'Сортировка: дни',sortCity:'Сортировка: город',stPlanned:'запланировано',stBooked:'забронировано',stWishlist:'список желаний',stDone:'готово',savedMsg:'Сохранено в твоих поездках. 🧳',daysWord:'дн.',intHistory:'история',intFood:'еда',intNature:'природа',intMuseums:'музеи',intNightlife:'ночная жизнь',intShopping:'шопинг',intFamily:'семья',intPhotography:'фотография'},
ar:{shown:'يُعرض {a} من {b}',noTrips:'لا رحلات مطابقة بعد. ضع خطة أعلاه. ✈️',loadFail:'تعذر تحميل الرحلات. تحقق من الاتصال وحدّث الصفحة.',loadingTrips:'جارٍ تحميل رحلاتك…',sortDate:'الترتيب: تاريخ البدء',sortBudget:'الترتيب: الميزانية',sortDays:'الترتيب: الأيام',sortCity:'الترتيب: المدينة',stPlanned:'مخططة',stBooked:'محجوزة',stWishlist:'قائمة الأمنيات',stDone:'تمت',savedMsg:'حُفظت في رحلاتك. 🧳',daysWord:'يوم',intHistory:'التاريخ',intFood:'الطعام',intNature:'الطبيعة',intMuseums:'المتاحف',intNightlife:'الحياة الليلية',intShopping:'التسوق',intFamily:'العائلة',intPhotography:'التصوير'},
zh:{shown:'显示 {b} 中的 {a}',noTrips:'还没有匹配的旅行。在上方生成一个吧。✈️',loadFail:'旅行加载失败。请检查网络并刷新。',loadingTrips:'正在加载你的旅行…',sortDate:'排序：开始日期',sortBudget:'排序：预算',sortDays:'排序：天数',sortCity:'排序：城市',stPlanned:'已计划',stBooked:'已预订',stWishlist:'心愿单',stDone:'已完成',savedMsg:'已保存到你的旅行。🧳',daysWord:'天',intHistory:'历史',intFood:'美食',intNature:'自然',intMuseums:'博物馆',intNightlife:'夜生活',intShopping:'购物',intFamily:'家庭',intPhotography:'摄影'},
ja:{shown:'{b}件中{a}件を表示',noTrips:'一致する旅行はまだありません。上で計画を作りましょう。✈️',loadFail:'旅行を読み込めませんでした。接続を確認して再読み込みしてください。',loadingTrips:'旅行を読み込んでいます…',sortDate:'並び替え：開始日',sortBudget:'並び替え：予算',sortDays:'並び替え：日数',sortCity:'並び替え：都市',stPlanned:'計画済み',stBooked:'予約済み',stWishlist:'ウィッシュリスト',stDone:'完了',savedMsg:'旅行に保存しました。🧳',daysWord:'日',intHistory:'歴史',intFood:'食事',intNature:'自然',intMuseums:'博物館',intNightlife:'ナイトライフ',intShopping:'ショッピング',intFamily:'家族',intPhotography:'写真'},
ko:{shown:'{b}개 중 {a}개 표시',noTrips:'아직 맞는 여행이 없습니다. 위에서 계획을 세워보세요. ✈️',loadFail:'여행을 불러오지 못했습니다. 연결을 확인하고 새로고침하세요.',loadingTrips:'여행을 불러오는 중…',sortDate:'정렬: 시작일',sortBudget:'정렬: 예산',sortDays:'정렬: 일수',sortCity:'정렬: 도시',stPlanned:'계획됨',stBooked:'예약됨',stWishlist:'위시리스트',stDone:'완료',savedMsg:'내 여행에 저장되었습니다. 🧳',daysWord:'일',intHistory:'역사',intFood:'음식',intNature:'자연',intMuseums:'박물관',intNightlife:'밤문화',intShopping:'쇼핑',intFamily:'가족',intPhotography:'사진'},
hi:{shown:'{b} में से {a} दिखाए गए',noTrips:'अभी कोई मेल खाती यात्रा नहीं। ऊपर योजना बनाओ। ✈️',loadFail:'यात्राएँ लोड नहीं हो सकीं। कनेक्शन जाँचकर रीफ़्रेश करो।',loadingTrips:'तुम्हारी यात्राएँ लोड हो रही हैं…',sortDate:'क्रम: शुरुआत की तारीख',sortBudget:'क्रम: बजट',sortDays:'क्रम: दिन',sortCity:'क्रम: शहर',stPlanned:'नियोजित',stBooked:'बुक किया गया',stWishlist:'इच्छा सूची',stDone:'हो गया',savedMsg:'तुम्हारी यात्राओं में सहेजा गया। 🧳',daysWord:'दिन',intHistory:'इतिहास',intFood:'खाना',intNature:'प्रकृति',intMuseums:'संग्रहालय',intNightlife:'रात की ज़िंदगी',intShopping:'खरीदारी',intFamily:'परिवार',intPhotography:'फ़ोटोग्राफ़ी'},
nl:{shown:'{a} van {b} getoond',noTrips:'Nog geen passende reizen. Schets er hierboven een. ✈️',loadFail:'Reizen konden niet worden geladen. Controleer je verbinding en ververs.',loadingTrips:'Je reizen worden geladen…',sortDate:'Sorteren: startdatum',sortBudget:'Sorteren: budget',sortDays:'Sorteren: dagen',sortCity:'Sorteren: stad',stPlanned:'gepland',stBooked:'geboekt',stWishlist:'verlanglijst',stDone:'klaar',savedMsg:'Opgeslagen in je reizen. 🧳',daysWord:'dag(en)',intHistory:'geschiedenis',intFood:'eten',intNature:'natuur',intMuseums:'musea',intNightlife:'nachtleven',intShopping:'winkelen',intFamily:'familie',intPhotography:'fotografie'},
pl:{shown:'pokazano {a} z {b}',noTrips:'Brak pasujących podróży. Naszkicuj jedną powyżej. ✈️',loadFail:'Nie udało się wczytać podróży. Sprawdź połączenie i odśwież.',loadingTrips:'Wczytywanie twoich podróży…',sortDate:'Sortuj: data rozpoczęcia',sortBudget:'Sortuj: budżet',sortDays:'Sortuj: dni',sortCity:'Sortuj: miasto',stPlanned:'zaplanowana',stBooked:'zarezerwowana',stWishlist:'lista życzeń',stDone:'zakończona',savedMsg:'Zapisano w twoich podróżach. 🧳',daysWord:'dzień/dni',intHistory:'historia',intFood:'jedzenie',intNature:'przyroda',intMuseums:'muzea',intNightlife:'życie nocne',intShopping:'zakupy',intFamily:'rodzina',intPhotography:'fotografia'}};
for(const l in Y)Object.assign(I18N[l],Y[l]);

const Z={
en:{sketching:'Sketching…',planFail:'Could not sketch that plan.',endMoved:'⚠️ End date moved to the start date.',endBefore:'⚠️ End date cannot be before the start date.',tomorrow:'⏳ <b>Tomorrow!</b>',todayDay:'🎉 <b>Today is the day!</b>',daysLeft:'⏳ <b>{n} days</b> to go!',tripDone:'🧳 Trip in progress / done',alertUnder:'🎉 This plan is already under your alert price!',alertSet:'Alert set for {city} under {amt}.',connLive:'Real model answers, grounded in your saved trips and Pinecone memory.',chatLive:'🟢 Live model chat — ask for a plan, budget tweaks or local tips.',chatLocal:'No LLM connector attached yet, so answers are composed from your saved trips and Pinecone memory (local retrieval mode).',chatErr:'The trip desk hiccuped reaching the Sprite. Try again in a moment.',noAnswer:'No answer came back.',ready:'🧶 Ready',planFirst:'plan your first trip',cmpSame:'Same rough daily budget.',cmpEasier:'{city} is easier on the wallet by ≈ {amt}/day.',rateNote:'Approximate rates for planning — check live rates before exchanging.',alertNote:'Saved on this device; Yola checks it against plans you sketch here (no live fare tracking).',journalNote:'Saved automatically on this device.',photosNote:'Photos stay in your browser session — nothing is uploaded.',perPersonDay:'/person/day',dailySpend:'daily spend estimate',afterStay:'after stay & flights',departs:'departs',stop1:'1 stop',direct:'direct',aboveTransport:'above transport share',aboveLodging:'above lodging share',totalFor:'total for',travellersWord:'traveller(s)',nightsWord:'night(s)',roomsWord:'rooms',guestScore:'typical guest score',favLocal:'A {city} favourite — ask locals where they eat it.',dark:'🌙 Dark',light:'☀️ Light'},
tr:{sketching:'Plan çıkarılıyor…',planFail:'Plan çıkarılamadı.',endMoved:'⚠️ Bitiş tarihi başlangıç tarihine alındı.',endBefore:'⚠️ Bitiş tarihi başlangıçtan önce olamaz.',tomorrow:'⏳ <b>Yarın!</b>',todayDay:'🎉 <b>Bugün o gün!</b>',daysLeft:'⏳ <b>{n} gün</b> kaldı!',tripDone:'🧳 Gezi sürüyor / tamamlandı',alertUnder:'🎉 Bu plan zaten alarm fiyatının altında!',alertSet:'{city} için {amt} altı alarm kuruldu.',connLive:'Gerçek model cevapları, kayıtlı gezilerin ve Pinecone hafızana dayanıyor.',chatLive:'🟢 Canlı model sohbeti — plan, bütçe ayarı veya yerel ipucu sor.',chatLocal:'Henüz LLM bağlayıcısı yok, cevaplar kayıtlı gezilerin ve Pinecone hafızandan oluşuyor (yerel mod).',chatErr:'Sprite\u2019a ulaşırken bir aksaklık oldu. Birazdan tekrar dene.',noAnswer:'Cevap gelmedi.',ready:'🧶 Hazır',planFirst:'ilk gezini planla',cmpSame:'Günlük bütçe yaklaşık aynı.',cmpEasier:'{city} günde ≈ {amt} daha hesaplı.',rateNote:'Planlama için yaklaşık kurlar — bozdurmadan önce canlı kuru kontrol et.',alertNote:'Bu cihazda saklanır; Yola burada çıkardığın planlarla karşılaştırır (canlı fiyat takibi yok).',journalNote:'Bu cihazda otomatik saklanır.',photosNote:'Fotoğraflar tarayıcı oturumunda kalır — hiçbir şey yüklenmez.',perPersonDay:'/kişi/gün',dailySpend:'günlük harcama tahmini',afterStay:'konaklama ve uçuş sonrası',departs:'kalkış',stop1:'1 aktarma',direct:'direkt',aboveTransport:'ulaşım payının üstünde',aboveLodging:'konaklama payının üstünde',totalFor:'toplam',travellersWord:'yolcu',nightsWord:'gece',roomsWord:'oda',guestScore:'tipik misafir puanı',favLocal:'{city} favorisi — yerlilere nerede yediklerini sor.',dark:'🌙 Karanlık',light:'☀️ Aydınlık'}};
for(const l in Z)Object.assign(I18N[l],Z[l]);
const Z2={
es:{sketching:'Esbozando…',planFail:'No se pudo esbozar ese plan.',endMoved:'⚠️ Fecha de fin movida al inicio.',endBefore:'⚠️ La fecha de fin no puede ser anterior al inicio.',tomorrow:'⏳ <b>¡Mañana!</b>',todayDay:'🎉 <b>¡Hoy es el día!</b>',daysLeft:'⏳ <b>¡Faltan {n} días!</b>',tripDone:'🧳 Viaje en curso / terminado',alertUnder:'🎉 ¡Este plan ya está bajo tu precio de alerta!',alertSet:'Alerta para {city} bajo {amt}.',connLive:'Respuestas de modelo real, basadas en tus viajes y memoria Pinecone.',chatLive:'🟢 Chat con modelo en vivo — pide un plan o consejos.',chatLocal:'Sin conector LLM; respuestas desde tus viajes y Pinecone (modo local).',chatErr:'Hubo un problema al llegar al Sprite. Inténtalo de nuevo.',noAnswer:'No llegó respuesta.',ready:'🧶 Listo',planFirst:'planifica tu primer viaje',cmpSame:'Presupuesto diario parecido.',cmpEasier:'{city} es más económico por ≈ {amt}/día.',dark:'🌙 Oscuro',light:'☀️ Claro',perPersonDay:'/persona/día',departs:'sale',stop1:'1 escala',direct:'directo'},
fr:{sketching:'Esquisse…',planFail:'Impossible d\u2019esquisser ce plan.',endMoved:'⚠️ Date de fin ramenée au début.',endBefore:'⚠️ La fin ne peut pas précéder le début.',tomorrow:'⏳ <b>Demain !</b>',todayDay:'🎉 <b>C\u2019est aujourd\u2019hui !</b>',daysLeft:'⏳ <b>Plus que {n} jours !</b>',tripDone:'🧳 Voyage en cours / terminé',alertUnder:'🎉 Ce plan est déjà sous votre prix d\u2019alerte !',alertSet:'Alerte pour {city} sous {amt}.',connLive:'Réponses du modèle réel, basées sur vos voyages et Pinecone.',chatLive:'🟢 Chat modèle en direct — demandez un plan ou des conseils.',chatLocal:'Aucun connecteur LLM ; réponses depuis vos voyages et Pinecone (mode local).',chatErr:'Problème pour joindre le Sprite. Réessayez.',noAnswer:'Aucune réponse.',ready:'🧶 Prêt',planFirst:'planifiez votre premier voyage',cmpSame:'Budget quotidien similaire.',cmpEasier:'{city} est plus doux pour le portefeuille de ≈ {amt}/jour.',dark:'🌙 Sombre',light:'☀️ Clair',perPersonDay:'/personne/jour',departs:'départ',stop1:'1 escale',direct:'direct'},
de:{sketching:'Skizziere…',planFail:'Plan konnte nicht skizziert werden.',endMoved:'⚠️ Enddatum auf Startdatum gesetzt.',endBefore:'⚠️ Ende kann nicht vor dem Start liegen.',tomorrow:'⏳ <b>Morgen!</b>',todayDay:'🎉 <b>Heute ist der Tag!</b>',daysLeft:'⏳ <b>Noch {n} Tage!</b>',tripDone:'🧳 Reise läuft / erledigt',alertUnder:'🎉 Dieser Plan liegt schon unter deinem Alarmpreis!',alertSet:'Alarm für {city} unter {amt} gesetzt.',connLive:'Echte Modellantworten, gestützt auf deine Reisen und Pinecone.',chatLive:'🟢 Live-Modell-Chat — frag nach Plan oder Tipps.',chatLocal:'Kein LLM-Connector; Antworten aus deinen Reisen und Pinecone (lokaler Modus).',chatErr:'Sprite nicht erreichbar. Versuch es gleich noch einmal.',noAnswer:'Keine Antwort erhalten.',ready:'🧶 Bereit',planFirst:'plane deine erste Reise',cmpSame:'Ähnliches Tagesbudget.',cmpEasier:'{city} ist um ≈ {amt}/Tag günstiger.',dark:'🌙 Dunkel',light:'☀️ Hell',perPersonDay:'/Person/Tag',departs:'Abflug',stop1:'1 Stopp',direct:'direkt'},
it:{sketching:'Abbozzo…',planFail:'Impossibile abbozzare il piano.',endMoved:'⚠️ Data di fine spostata all\u2019inizio.',endBefore:'⚠️ La fine non può precedere l\u2019inizio.',tomorrow:'⏳ <b>Domani!</b>',todayDay:'🎉 <b>Oggi è il giorno!</b>',daysLeft:'⏳ <b>Mancano {n} giorni!</b>',tripDone:'🧳 Viaggio in corso / finito',alertUnder:'🎉 Questo piano è già sotto il prezzo di avviso!',alertSet:'Avviso per {city} sotto {amt}.',connLive:'Risposte del modello reale, basate sui tuoi viaggi e Pinecone.',chatLive:'🟢 Chat con modello live — chiedi un piano o consigli.',chatLocal:'Nessun connettore LLM; risposte dai tuoi viaggi e Pinecone (modo locale).',chatErr:'Problema a raggiungere lo Sprite. Riprova.',noAnswer:'Nessuna risposta.',ready:'🧶 Pronto',planFirst:'pianifica il primo viaggio',cmpSame:'Budget giornaliero simile.',cmpEasier:'{city} è più leggero di ≈ {amt}/giorno.',dark:'🌙 Scuro',light:'☀️ Chiaro',perPersonDay:'/persona/giorno',departs:'partenza',stop1:'1 scalo',direct:'diretto'},
pt:{sketching:'A esboçar…',planFail:'Não foi possível esboçar o plano.',endMoved:'⚠️ Data de fim movida para o início.',endBefore:'⚠️ O fim não pode ser antes do início.',tomorrow:'⏳ <b>Amanhã!</b>',todayDay:'🎉 <b>Hoje é o dia!</b>',daysLeft:'⏳ <b>Faltam {n} dias!</b>',tripDone:'🧳 Viagem a decorrer / terminada',alertUnder:'🎉 Este plano já está abaixo do preço de alerta!',alertSet:'Alerta para {city} abaixo de {amt}.',connLive:'Respostas do modelo real, com base nas tuas viagens e Pinecone.',chatLive:'🟢 Chat com modelo ao vivo — pede um plano ou dicas.',chatLocal:'Sem conector LLM; respostas das tuas viagens e Pinecone (modo local).',chatErr:'Problema a chegar ao Sprite. Tenta outra vez.',noAnswer:'Sem resposta.',ready:'🧶 Pronto',planFirst:'planeia a primeira viagem',cmpSame:'Orçamento diário semelhante.',cmpEasier:'{city} é mais leve por ≈ {amt}/dia.',dark:'🌙 Escuro',light:'☀️ Claro',perPersonDay:'/pessoa/dia',departs:'partida',stop1:'1 escala',direct:'direto'},
ru:{sketching:'Составляем план…',planFail:'Не удалось составить план.',endMoved:'⚠️ Дата окончания перенесена на начало.',endBefore:'⚠️ Конец не может быть раньше начала.',tomorrow:'⏳ <b>Завтра!</b>',todayDay:'🎉 <b>Сегодня тот самый день!</b>',daysLeft:'⏳ <b>Осталось {n} дн.!</b>',tripDone:'🧳 Поездка идёт / завершена',alertUnder:'🎉 Этот план уже ниже цены оповещения!',alertSet:'Оповещение для {city} ниже {amt}.',connLive:'Ответы настоящей модели на основе твоих поездок и Pinecone.',chatLive:'🟢 Живой чат с моделью — попроси план или советы.',chatLocal:'Нет LLM-коннектора; ответы из твоих поездок и Pinecone (локальный режим).',chatErr:'Не удалось связаться со Sprite. Попробуй ещё раз.',noAnswer:'Ответ не пришёл.',ready:'🧶 Готово',planFirst:'спланируй первую поездку',cmpSame:'Похожий дневной бюджет.',cmpEasier:'{city} легче для кошелька на ≈ {amt}/день.',dark:'🌙 Тёмная',light:'☀️ Светлая',perPersonDay:'/чел./день',departs:'вылет',stop1:'1 пересадка',direct:'прямой'},
ar:{sketching:'جارٍ وضع الخطة…',planFail:'تعذر وضع الخطة.',endMoved:'⚠️ نُقل تاريخ الانتهاء إلى البداية.',endBefore:'⚠️ لا يمكن أن يسبق الانتهاء البداية.',tomorrow:'⏳ <b>غدًا!</b>',todayDay:'🎉 <b>اليوم هو اليوم!</b>',daysLeft:'⏳ <b>تبقّى {n} يوم!</b>',tripDone:'🧳 الرحلة جارية / انتهت',alertUnder:'🎉 هذه الخطة تحت سعر التنبيه بالفعل!',alertSet:'ضُبط تنبيه {city} تحت {amt}.',connLive:'إجابات نموذج حقيقي بناءً على رحلاتك وذاكرة Pinecone.',chatLive:'🟢 محادثة نموذج مباشرة — اطلب خطة أو نصائح.',chatLocal:'لا موصّل LLM؛ الإجابات من رحلاتك وPinecone (وضع محلي).',chatErr:'تعذر الوصول إلى Sprite. حاول مجددًا.',noAnswer:'لم يصل رد.',ready:'🧶 جاهز',planFirst:'خطط لرحلتك الأولى',cmpSame:'ميزانية يومية متقاربة.',cmpEasier:'{city} أخف على المحفظة بنحو {amt}/يوم.',dark:'🌙 داكن',light:'☀️ فاتح',perPersonDay:'/شخص/يوم',departs:'المغادرة',stop1:'توقف واحد',direct:'مباشر'},
zh:{sketching:'正在生成计划…',planFail:'无法生成该计划。',endMoved:'⚠️ 结束日期已移到开始日期。',endBefore:'⚠️ 结束日期不能早于开始日期。',tomorrow:'⏳ <b>明天出发！</b>',todayDay:'🎉 <b>就是今天！</b>',daysLeft:'⏳ <b>还有 {n} 天！</b>',tripDone:'🧳 旅行进行中 / 已完成',alertUnder:'🎉 该计划已低于提醒价格！',alertSet:'已为 {city} 设置低于 {amt} 的提醒。',connLive:'真实模型回答，基于你的旅行和 Pinecone 记忆。',chatLive:'🟢 实时模型聊天 — 可问计划或贴士。',chatLocal:'尚未连接 LLM；回答来自你的旅行和 Pinecone（本地模式）。',chatErr:'连接 Sprite 出问题，请稍后再试。',noAnswer:'没有收到回答。',ready:'🧶 就绪',planFirst:'规划你的第一次旅行',cmpSame:'每日预算相近。',cmpEasier:'{city} 每天便宜约 {amt}。',dark:'🌙 深色',light:'☀️ 浅色',perPersonDay:'/人/天',departs:'出发',stop1:'1 次经停',direct:'直飞'},
ja:{sketching:'計画を作成中…',planFail:'計画を作成できませんでした。',endMoved:'⚠️ 終了日を開始日に移しました。',endBefore:'⚠️ 終了日は開始日より前にできません。',tomorrow:'⏳ <b>明日です！</b>',todayDay:'🎉 <b>今日が出発日！</b>',daysLeft:'⏳ <b>あと {n} 日！</b>',tripDone:'🧳 旅行中 / 完了',alertUnder:'🎉 この計画はすでにアラート価格以下です！',alertSet:'{city} の {amt} 未満アラートを設定しました。',connLive:'実際のモデルの回答。旅行とPineconeメモリに基づきます。',chatLive:'🟢 ライブモデルチャット — 計画やコツを聞いてください。',chatLocal:'LLM未接続のため、旅行とPineconeから回答します（ローカル）。',chatErr:'Spriteに接続できませんでした。再試行してください。',noAnswer:'回答がありませんでした。',ready:'🧶 準備完了',planFirst:'最初の旅行を計画しよう',cmpSame:'1日予算はほぼ同じです。',cmpEasier:'{city} の方が1日あたり約 {amt} 安いです。',dark:'🌙 ダーク',light:'☀️ ライト',perPersonDay:'/人/日',departs:'出発',stop1:'乗継1回',direct:'直行'},
ko:{sketching:'계획 세우는 중…',planFail:'계획을 세우지 못했습니다.',endMoved:'⚠️ 종료일을 시작일로 옮겼습니다.',endBefore:'⚠️ 종료일은 시작일보다 빠를 수 없습니다.',tomorrow:'⏳ <b>내일입니다!</b>',todayDay:'🎉 <b>오늘이 그날!</b>',daysLeft:'⏳ <b>{n}일 남았습니다!</b>',tripDone:'🧳 여행 중 / 완료',alertUnder:'🎉 이 계획은 이미 알림 가격 아래입니다!',alertSet:'{city} {amt} 미만 알림 설정됨.',connLive:'실제 모델 답변, 내 여행과 Pinecone 메모리에 기반합니다.',chatLive:'🟢 라이브 모델 채팅 — 계획이나 팁을 물어보세요.',chatLocal:'LLM 커넥터가 없어 여행과 Pinecone으로 답합니다(로컬 모드).',chatErr:'Sprite 연결에 문제가 생겼습니다. 다시 시도하세요.',noAnswer:'답변이 오지 않았습니다.',ready:'🧶 준비됨',planFirst:'첫 여행을 계획하세요',cmpSame:'하루 예산이 비슷합니다.',cmpEasier:'{city}가 하루 약 {amt} 저렴합니다.',dark:'🌙 다크',light:'☀️ 라이트',perPersonDay:'/인/일',departs:'출발',stop1:'1회 경유',direct:'직항'},
hi:{sketching:'योजना बन रही है…',planFail:'योजना नहीं बन सकी।',endMoved:'⚠️ समाप्ति तारीख शुरुआत पर ले जाई गई।',endBefore:'⚠️ समाप्ति शुरुआत से पहले नहीं हो सकती।',tomorrow:'⏳ <b>कल!</b>',todayDay:'🎉 <b>आज ही वह दिन है!</b>',daysLeft:'⏳ <b>{n} दिन बाकी!</b>',tripDone:'🧳 यात्रा चल रही / पूरी',alertUnder:'🎉 यह योजना अलर्ट कीमत से नीचे है!',alertSet:'{city} के लिए {amt} से नीचे अलर्ट लगा।',connLive:'असली मॉडल के जवाब, तुम्हारी यात्राओं और Pinecone पर आधारित।',chatLive:'🟢 लाइव मॉडल चैट — योजना या टिप्स पूछो।',chatLocal:'LLM कनेक्टर नहीं; जवाब यात्राओं और Pinecone से (लोकल मोड)।',chatErr:'Sprite तक पहुँचने में दिक्कत। फिर कोशिश करो।',noAnswer:'जवाब नहीं आया।',ready:'🧶 तैयार',planFirst:'पहली यात्रा की योजना बनाओ',cmpSame:'रोज़ का बजट लगभग समान।',cmpEasier:'{city} रोज़ ≈ {amt} सस्ता है।',dark:'🌙 डार्क',light:'☀️ लाइट',perPersonDay:'/व्यक्ति/दिन',departs:'रवाना',stop1:'1 स्टॉप',direct:'सीधी'},
nl:{sketching:'Schetsen…',planFail:'Kon dat plan niet schetsen.',endMoved:'⚠️ Einddatum naar startdatum verplaatst.',endBefore:'⚠️ Einde kan niet vóór de start liggen.',tomorrow:'⏳ <b>Morgen!</b>',todayDay:'🎉 <b>Vandaag is de dag!</b>',daysLeft:'⏳ <b>Nog {n} dagen!</b>',tripDone:'🧳 Reis bezig / klaar',alertUnder:'🎉 Dit plan zit al onder je alertprijs!',alertSet:'Alert voor {city} onder {amt} ingesteld.',connLive:'Antwoorden van het echte model, gebaseerd op je reizen en Pinecone.',chatLive:'🟢 Live modelchat — vraag een plan of tips.',chatLocal:'Geen LLM-connector; antwoorden uit je reizen en Pinecone (lokaal).',chatErr:'Sprite niet bereikbaar. Probeer opnieuw.',noAnswer:'Geen antwoord ontvangen.',ready:'🧶 Klaar',planFirst:'plan je eerste reis',cmpSame:'Vergelijkbaar dagbudget.',cmpEasier:'{city} is ≈ {amt}/dag vriendelijker voor je portemonnee.',dark:'🌙 Donker',light:'☀️ Licht',perPersonDay:'/persoon/dag',departs:'vertrek',stop1:'1 stop',direct:'direct'},
pl:{sketching:'Szkicowanie…',planFail:'Nie udało się naszkicować planu.',endMoved:'⚠️ Data zakończenia przeniesiona na początek.',endBefore:'⚠️ Koniec nie może być przed początkiem.',tomorrow:'⏳ <b>Jutro!</b>',todayDay:'🎉 <b>To dziś!</b>',daysLeft:'⏳ <b>Zostało {n} dni!</b>',tripDone:'🧳 Podróż trwa / zakończona',alertUnder:'🎉 Ten plan jest już poniżej ceny alertu!',alertSet:'Alert dla {city} poniżej {amt}.',connLive:'Odpowiedzi prawdziwego modelu, oparte na podróżach i Pinecone.',chatLive:'🟢 Czat z modelem na żywo — poproś o plan lub wskazówki.',chatLocal:'Brak konektora LLM; odpowiedzi z podróży i Pinecone (tryb lokalny).',chatErr:'Problem z połączeniem ze Sprite. Spróbuj ponownie.',noAnswer:'Brak odpowiedzi.',ready:'🧶 Gotowe',planFirst:'zaplanuj pierwszą podróż',cmpSame:'Podobny budżet dzienny.',cmpEasier:'{city} jest tańsze o ≈ {amt}/dzień.',dark:'🌙 Ciemny',light:'☀️ Jasny',perPersonDay:'/os./dzień',departs:'wylot',stop1:'1 przesiadka',direct:'bezpośredni'}};
for(const l in Z2)Object.assign(I18N[l],Z2[l]);

const CAP={en:'🧳 passport ready · 🎟️ ticket in hand · ☀️ wheels up',tr:'🧳 pasaport hazır · 🎟️ bilet elde · ☀️ kalkış vakti',es:'🧳 pasaporte listo · 🎟️ billete en mano · ☀️ a despegar',fr:'🧳 passeport prêt · 🎟️ billet en main · ☀️ décollage',de:'🧳 Pass bereit · 🎟️ Ticket in der Hand · ☀️ Abflug',it:'🧳 passaporto pronto · 🎟️ biglietto in mano · ☀️ si decolla',pt:'🧳 passaporte pronto · 🎟️ bilhete na mão · ☀️ descolagem',ru:'🧳 паспорт готов · 🎟️ билет в руке · ☀️ взлетаем',ar:'🧳 الجواز جاهز · 🎟️ التذكرة في اليد · ☀️ وقت الإقلاع',zh:'🧳 护照备好 · 🎟️ 票在手 · ☀️ 起飞',ja:'🧳 パスポート準備OK · 🎟️ チケット手に · ☀️ 離陸',ko:'🧳 여권 준비 · 🎟️ 티켓 손에 · ☀️ 이륙',hi:'🧳 पासपोर्ट तैयार · 🎟️ टिकट हाथ में · ☀️ उड़ान का समय',nl:'🧳 paspoort klaar · 🎟️ ticket in de hand · ☀️ opstijgen',pl:'🧳 paszport gotowy · 🎟️ bilet w ręku · ☀️ startujemy'};
for(const l in CAP)if(I18N[l])I18N[l].caption=CAP[l];
const T=k=>(I18N[LANG]&&I18N[LANG][k])||I18N.en[k]||k;
let LANG='en';
function applyLang(lang){
  LANG=I18N[lang]?lang:'en';const d=I18N[LANG];
  document.documentElement.lang=LANG;
  document.documentElement.dir=(LANG==='ar')?'rtl':'ltr';
  document.querySelectorAll('[data-i18n]').forEach(el=>{
    if(d[el.dataset.i18n])el.textContent=d[el.dataset.i18n];});
  document.querySelectorAll('[data-i18n-html]').forEach(el=>{
    if(d[el.dataset.i18nHtml])el.innerHTML=d[el.dataset.i18nHtml];});
  document.querySelectorAll('[data-i18n-ph]').forEach(el=>{
    if(d[el.dataset.i18nPh])el.placeholder=d[el.dataset.i18nPh];});
  try{localStorage.setItem('yola-lang',LANG)}catch{}
  renderCities();renderStats();renderTrips();renderInterests();
  try{renderChips();}catch{}
  try{setTheme(document.body.classList.contains('dark'));}catch{}
  const cmp=document.querySelector('details summary');
  if(cmp)cmp.textContent=T('compare');
}
$('#langSel').addEventListener('change',e=>applyLang(e.target.value));
try{const qlang=new URLSearchParams(location.search).get('lang');
  const saved=qlang||localStorage.getItem('yola-lang');
  if(saved&&I18N[saved]){$('#langSel').value=saved;applyLang(saved);}}catch{}
renderCities();renderChips();

/* compare two cities */
(()=>{const opts=CITY_POOL.map(c=>`<option>${esc(c[0])}</option>`).join('');
  $('#cmpA').innerHTML=opts;$('#cmpB').innerHTML=opts;
  $('#cmpA').selectedIndex=0;$('#cmpB').selectedIndex=6;
  const show=()=>{const a=CITY_POOL[$('#cmpA').selectedIndex],
      b=CITY_POOL[$('#cmpB').selectedIndex];
    $('#cmpOut').innerHTML=
     `<b>${esc(a[0])}</b> (${esc(a[1])}) ≈ ${fmt$(a[5])}${esc(T('perDay'))} · ${esc(a[4])}<br>`+
     `<b>${esc(b[0])}</b> (${esc(b[1])}) ≈ ${fmt$(b[5])}${esc(T('perDay'))} · ${esc(b[4])}<br>`+
     (a[5]===b[5]?esc(T('cmpSame'))
      :esc(T('cmpEasier').replace('{city}',a[5]<b[5]?a[0]:b[0]).replace('{amt}',fmt$(Math.abs(a[5]-b[5])))));};
  $('#cmpA').addEventListener('change',show);
  $('#cmpB').addEventListener('change',show);show();})();
/* voice input when the browser supports it */
(()=>{const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
  const btn=$('#voiceBtn');
  if(!SR){btn.title='Voice input is not supported in this browser';
    btn.addEventListener('click',()=>{$('#chatMode').textContent=
      '🎤 Voice input is not supported in this browser — typing works as usual.';});
    return;}
  btn.addEventListener('click',()=>{const rec=new SR();
    rec.lang=document.documentElement.lang||'en';
    rec.onresult=e=>{$('#chatInput').value=e.results[0][0].transcript;
      $('#chatForm').requestSubmit();};
    rec.onerror=()=>{$('#chatMode').textContent='🎤 Could not hear that — try again.';};
    rec.start();btn.textContent='🔴';
    rec.onend=()=>btn.textContent='🎤';});})();
/* shared plan link */
(()=>{if(!location.hash.startsWith('#plan='))return;
  try{const t=JSON.parse(decodeURIComponent(location.hash.slice(6)));
    const form=$('#planForm');
    if(t.city)form.city.value=t.city;
    if(t.days)form.days.value=t.days;
    if(t.budget_usd)form.budget_usd.value=t.budget_usd;
    if(t.travellers)form.travellers.value=t.travellers;
    if(t.start_date)form.start_date.value=t.start_date;
    if(t.end_date)form.end_date.value=t.end_date;
    setTimeout(()=>form.requestSubmit(),350);}catch{}})();
function greet(){addMsg(T('greet'),'bot');}
greet();
/* scroll reveal + hero parallax (reduced-motion safe) */
const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
if(!reduced&&'IntersectionObserver' in window){
  const io=new IntersectionObserver(es=>es.forEach(e=>{
    if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target);}}),
    {threshold:.12});
  document.querySelectorAll('.card,.stat,.hero h1,.tagline').forEach(el=>{
    el.classList.add('reveal');io.observe(el);});
  setTimeout(()=>document.querySelectorAll('.reveal:not(.in)').forEach(el=>{
    const r=el.getBoundingClientRect();
    if(r.top<innerHeight&&r.bottom>0)el.classList.add('in');}),900);
  const sky=$('#sky');let ticking=false;
  addEventListener('scroll',()=>{if(ticking)return;ticking=true;
    requestAnimationFrame(()=>{const r=sky.getBoundingClientRect();
      if(r.bottom>0&&r.top<innerHeight)
        sky.style.setProperty('--par',Math.round(-r.top*0.08)+'px');
      ticking=false;});},{passive:true});
}
load().catch(()=>{TRIPS=[];$('#tripCount').textContent='';
  $('#trips').innerHTML='<p class="meta">'+esc(T('loadFail'))+'</p>';});
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def _send(self, code: int, body: bytes, content_type: str):
        cache = ("public, max-age=604800, immutable"
                 if content_type == "image/webp" else "no-cache")
        if ("gzip" in (self.headers.get("Accept-Encoding") or "")
                and content_type.startswith(("text/", "application/json",
                                             "application/manifest"))):
            import gzip as _gz
            body = _gz.compress(body, 6)
            encoding = "gzip"
        else:
            encoding = None
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        if encoding:
            self.send_header("Content-Encoding", encoding)
            self.send_header("Vary", "Accept-Encoding")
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
        elif path == "/assets/plane.webp":
            from plane_image import PLANE_WEBP
            self._send(200, PLANE_WEBP, "image/webp")
        elif path == "/assets/sky.webp":
            from plane_image import SKY_WEBP
            self._send(200, SKY_WEBP, "image/webp")
        elif path == "/assets/plane-cutout.webp":
            from plane_image import PLANE_CUTOUT_WEBP
            self._send(200, PLANE_CUTOUT_WEBP, "image/webp")
        elif path.startswith("/assets/cities-") and path.endswith(".webp"):
            from city_images import CITY_GRIDS
            grid = CITY_GRIDS.get(path[len("/assets/cities-"):-len(".webp")])
            if grid:
                self._send(200, grid, "image/webp")
            else:
                self._json(404, {"error": "not found"})
        elif path == "/manifest.webmanifest":
            self._send(200, json.dumps({
                "name": "Yola — travel planner", "short_name": "Yola",
                "start_url": "/", "display": "standalone",
                "background_color": "#f7f5f0", "theme_color": "#0e7c66",
                "icons": [{"src": "/assets/plane.webp", "sizes": "1792x704",
                           "type": "image/webp"}]}).encode(),
                "application/manifest+json")
        elif path == "/health":
            self._json(200, {"ok": True, "service": "yola"})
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
    print(f"Yola listening on :{port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
