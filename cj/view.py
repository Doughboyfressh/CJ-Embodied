"""A standalone instrument replay. All positions come from public readings."""

import json


_SENSORS = ("ox", "oy", "gx", "gy", "held", "placed", "contact", "energy",
            "bump", "tone", "pressure", "hx", "hy", "left", "right", "vertical")


def _public(frame):
    # Do not embed unrelated fields from a journal, a profile or a simulator.
    record = {key: frame[key] for key in ("seq", "action", "reason", "evidence", "plan")}
    if (type(record["seq"]) is not int or type(record["action"]) is not str
            or type(record["reason"]) is not str
            or type(record["evidence"]) not in (tuple, list)
            or type(record["plan"]) not in (tuple, list)
            or any(type(n) is not int for n in record["evidence"])
            or any(type(a) is not str for a in record["plan"])):
        raise ValueError("Invalid public transition")
    for field in ("before", "after", "predicted"):
        readings = frame[field]
        values = {}
        for k in _SENSORS:
            value = readings.get(k)
            if field == "predicted" and value is None:
                continue
            if type(value) is not int:
                raise ValueError(f"Invalid {field} reading for {k}")
            values[k] = value
        record[field] = values
    return record


def render(frames: list[dict]) -> str:
    """Render a sequence of public transitions without reading or writing a life."""
    body = json.dumps([_public(frame) for frame in frames], separators=(",", ":"), allow_nan=False)
    # Escaping the opening angle bracket also blocks closing script tags inside JSON.
    return _HTML.replace("__FRAMES__", body.replace("<", r"\u003c").replace(">", r"\u003e")
                         .replace("&", r"\u0026"))


_HTML = r'''<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>CJ Universe · Sensor replay</title>
<style>
:root{color-scheme:dark;--fg:#eff5ff;--muted:#9cacc3;--line:#2a394d;--ink:#0d1622;--aqua:#6aebcb;--amber:#ffc374;
  --mono:ui-monospace,'SFMono-Regular',Consolas,'Liberation Mono',monospace}
*{box-sizing:border-box}
body{margin:0;background:radial-gradient(ellipse at 22% 4%,#14283a,transparent 62%),#080f18;
  min-height:100vh;color:var(--fg);font:15px/1.48 system-ui,sans-serif}
main{max-width:1200px;margin:auto;padding:26px 30px}
header,.row,.brand,.controls,.markers,.actions,.steps,.option{display:flex;align-items:center;gap:10px}
header,.row{justify-content:space-between}
header{margin-bottom:24px}
.brand{gap:13px}
.brand>svg{width:43px;flex:none}
h1,h2,p,figure{margin:0}
h1{font-size:21px;line-height:1.3;letter-spacing:-.6px}
h2{font-size:16px;font-weight:580;letter-spacing:-.2px}
p,small,.quiet{color:var(--muted)}
small{font-size:13px}
code,.counter,td,.eyebrow{font:13px var(--mono);font-variant-numeric:tabular-nums}
.eyebrow{font-size:11px;letter-spacing:1.4px;color:var(--muted);text-transform:uppercase}
.deck{display:grid;grid-template-columns:minmax(0,1.58fr) minmax(365px,1fr);gap:18px;align-items:start}
.stage,article{border:1px solid var(--line);background:linear-gradient(115deg,#132132,#101925 80%);border-radius:19px;overflow:hidden}
.stage{background:radial-gradient(ellipse at 50% 43%,#16303a,transparent 60%),var(--ink)}
.stage>.row{padding:17px 20px 0}
.column{display:grid;gap:16px;min-width:0}
article{padding:18px 20px;min-width:0}
button,select{color:var(--fg);border:1px solid var(--line);font:inherit;cursor:pointer;background:#1a293b;border-radius:9px}
select{padding:5px;font-size:13px}
button:hover,select:hover{background:#273e52}
button:disabled{opacity:.38;cursor:default}
button:focus-visible,select:focus-visible,input:focus-visible{outline:2px solid var(--amber);outline-offset:3px}
.option{border:1px solid var(--line);background:#0b1320;padding:3px;border-radius:10px;gap:0}
.option button{font-size:13px;padding:5px 14px;color:var(--muted);background:transparent;border:0;border-radius:6px}
.option [aria-pressed=true]{background:#294052;color:white}
.scene{display:block;width:100%;max-height:54vh;min-height:230px}
.axis{font:13px var(--mono);fill:#849ab0;text-anchor:middle}
.markers{justify-content:space-around;gap:4px;padding:0 8px 19px;color:var(--muted);font-size:13px}
.markers span{display:flex;align-items:center;gap:8px}
.markers i{width:9px;height:9px;display:inline-block;border-radius:3px;background:var(--fg)}
.markers .box{background:var(--amber)}
.markers .ring{background:none;border-radius:50%;border:2px solid var(--aqua);width:11px;height:11px}
.markers code{color:var(--fg)}
.controls{padding:16px 18px;border-top:1px solid var(--line);background:#121f2e;gap:14px}
.actions{gap:5px}
.actions button{display:grid;place-items:center;width:34px;height:34px;border:none;background:transparent}
.actions button:hover{background:#263b4f}
.actions svg{width:19px;fill:currentColor}
#play{width:40px;height:40px;border-radius:50%;background:var(--aqua);color:#113332}
#play:hover{background:#bbf9e8}
input[type=range]{flex:1;min-width:0;height:22px;margin:0;accent-color:var(--aqua);cursor:pointer}
.counter{white-space:nowrap}
.stats{display:grid;grid-template-columns:1.25fr 1fr 1fr;gap:12px;padding:3px 4px}
.stats>div{padding:3px 0 3px 21px;border-left:1px solid var(--line)}
.stats>div:first-child{border:none;padding-left:0}
.stats strong{display:block;font-size:19px;font-weight:520;margin-top:4px;letter-spacing:-.4px}
#outcome{color:var(--aqua)}
#motor{font-weight:550;font-size:24px;letter-spacing:-.7px;overflow-wrap:anywhere}
#reason{margin:8px 0 15px;overflow-wrap:anywhere;color:#c2cedd}
.steps{flex-wrap:wrap;gap:5px;max-height:90px;overflow:auto;margin-top:6px}
.steps code,.steps button{padding:4px 8px;border-radius:6px;background:#203248;font:12px var(--mono);overflow-wrap:anywhere}
.steps button{border-color:#305353;color:var(--aqua)}
.steps button:hover{background:#284851}
#sources{margin-top:13px}
.match{color:var(--aqua)}
.miss{color:var(--amber)}
#score{font-size:12px;border-radius:6px;background:#091727;padding:5px 9px}
table{width:100%;border-collapse:collapse;font-size:13px;margin-top:8px}
td,th{height:30px;border-bottom:1px solid #213043;text-align:right}
th{font-weight:450;color:var(--muted);font-size:12px}
td:first-child,th:first-child{text-align:left}
td:first-child{font:13px system-ui,sans-serif;color:#d3deef}
#more{padding:10px 0 0;color:var(--muted);background:none;border:none;font-size:13px}
#more:hover{color:var(--aqua)}
footer{padding-top:24px;color:#8497af;font-size:12px}
[hidden]{display:none!important}
@media(max-width:900px){
 main{padding:20px 16px;max-width:720px}.deck{grid-template-columns:1fr;gap:20px}
 .scene{min-height:0;max-height:none}.stats{padding:0 12px}.markers code{font-size:12px}
}
@media(max-width:480px){
 main{padding:16px 11px}header{margin:0 5px 16px}.brand{gap:9px}.brand>svg{width:34px}
 h1{font-size:18px}h2{font-size:15px}small{font-size:11px}header .eyebrow{letter-spacing:1px;font-size:10px}
 .stage>.row{padding:12px 14px 0}article{padding:15px}
 .option button{padding:4px 10px}.markers{padding-bottom:13px;font-size:12px}
 .markers span{gap:4px;flex-wrap:wrap;justify-content:center}.markers code{font-size:11px}
 .controls{gap:9px;padding:12px 8px}.actions{gap:0}.actions button{width:29px}#play{width:34px;height:34px}
 .counter{font-size:11px}.stats{gap:6px;padding:0 5px}.stats>div{padding-left:12px}
 .stats strong{font-size:16px}.eyebrow{font-size:10px;letter-spacing:1px}#score{font-size:11px}
}
</style>
<main>
<header>
  <div class="brand">
    <svg viewBox="0 0 42 42" aria-hidden="true">
      <circle cx="21" cy="21" r="14" stroke="#6aebcb" stroke-width="2" fill="none"/>
      <ellipse cx="21" cy="21" rx="21" ry="6" transform="rotate(-36 21 21)" stroke="#93b3cb" stroke-width="1.7" fill="none"/>
      <circle cx="21" cy="21" r="4" fill="#6aebcb"/><circle cx="35" cy="10" r="3" fill="#eff5ff"/>
    </svg>
    <div><h1>CJ Universe</h1><small>Phase 1 · Sensor replay</small></div>
  </div>
  <span class="eyebrow" id="total"></span>
</header>
<p id="empty" hidden>There are no recorded movements to replay.</p>
<div class="deck" id="deck">
<div class="column">
<section class="stage">
  <div class="row">
    <h2>Terra · Tabletop</h2>
    <div class="option" role="group" aria-label="Tabletop view">
      <button id="before">Before</button><button id="after">After</button>
    </div>
  </div>
  <figure>
    <svg class="scene" viewBox="0 0 680 475" role="img" aria-labelledby="description">
      <title id="description"></title>
      <defs>
        <linearGradient id="floor" x2=".8" y2="1">
          <stop stop-color="#335065"/><stop offset="1" stop-color="#192f42"/>
        </linearGradient>
        <linearGradient id="metal" x2="0" y2="1">
          <stop stop-color="#fff"/><stop offset=".65" stop-color="#cfdeec"/><stop offset="1" stop-color="#86a3bd"/>
        </linearGradient>
        <radialGradient id="halo">
          <stop stop-color="#42ffe0" stop-opacity=".48"/><stop offset="1" stop-color="#42ffe0" stop-opacity="0"/>
        </radialGradient>
        <path id="tile" d="M0 -18L32 0 0 18 -32 0Z" stroke="#a7dcf4" stroke-opacity=".16" stroke-width=".9"
              fill="#0b1721" fill-opacity=".42" stroke-linejoin="round"/>
        <path id="claw" d="M-9 -49L-25 -34Q-29 -30 -28 -25L-26 -8 -18 -9 -20 -27 -4 -42Z"/>
      </defs>
      <g stroke-linejoin="round">
        <path d="M34 254L340 83 646 254 646 267 340 438 34 267Z" fill="#101d2b" stroke="#3e586b"/>
        <path d="M34 254L340 425V438L34 267Z" fill="#203747"/>
        <path d="M34 254L340 83 646 254 340 425Z" fill="url(#floor)" stroke="#658399"/>
        <g id="cells"></g>
        <g id="axes" class="axis"></g>
        <g id="dock">
          <ellipse rx="57" ry="33" fill="url(#halo)"/>
          <path d="M0 -18L32 0 0 18 -32 0Z" fill="#5bedd1" fill-opacity=".16" stroke="#61d9c2" stroke-width="2"/>
          <ellipse rx="21" ry="11.5" fill="none" stroke="#99ffe1" stroke-width="2.6"/>
          <ellipse rx="8" ry="4" fill="#8affdf"/>
        </g>
        <g id="spot">
          <path d="M0 -18L32 0 0 18 -32 0Z" fill="#ebf6ff" fill-opacity=".08" stroke="#cde8ff" stroke-dasharray="4 3"/>
          <ellipse rx="20" ry="11" fill="#040f1d" opacity=".6"/>
        </g>
        <g id="parcel">
          <path d="M-18 -12L0 -2 18 -12 18 -31 -18 -31Z" fill="#e78030" stroke="#ffcb7b"/>
          <path d="M0 -2L18 -12V-31L0 -21Z" fill="#b3591b"/>
          <path d="M0 -41L18 -31 0 -21 -18 -31Z" fill="#ffc475" stroke="#ffdb9d"/>
          <path d="M-12 -34L6 -24V-5L11 -8V-27L-7 -37Z" fill="#fff0c7" opacity=".85"/>
          <path d="M-14 -24L-6 -20V-15L-14 -19Z" fill="#ffdea9"/>
        </g>
        <g id="arm">
          <g fill="url(#metal)" stroke="#57738e" stroke-width="1.6">
            <use href="#claw" id="leftJaw"/><use href="#claw" id="rightJaw"/>
            <path d="M-9 -66L0 -71 9 -66V-51L0 -45 -9 -51Z"/>
            <path d="M-15 -56Q0 -64 15 -56V-45Q0 -34 -15 -45Z" fill="#728ea6"/>
            <ellipse cy="-56" rx="15" ry="7"/>
          </g>
          <ellipse cy="-56" rx="8" ry="3.6" fill="#17334a"/>
          <ellipse cy="-56" rx="4.5" ry="2" fill="#6aebcb"/>
          <path d="M-13 -47Q0 -39 13 -47" fill="none" stroke="#a1ffe6" stroke-width="2.4"/>
        </g>
      </g>
    </svg>
    <figcaption class="markers">
      <span><i></i>Hand <code id="handPos"></code></span>
      <span><i class="box"></i>Parcel <code id="boxPos"></code></span>
      <span><i class="ring"></i>Dock <code id="dockPos"></code></span>
    </figcaption>
  </figure>
  <div class="controls">
    <div class="actions">
      <button id="prev" aria-label="Previous action"><svg viewBox="0 0 24 24"><path d="M6 5H4V19H6ZM20 5V19L8 12Z"/></svg></button>
      <button id="play" aria-label="Play"><svg viewBox="0 0 24 24"><path id="icon"/></svg></button>
      <button id="next" aria-label="Next action"><svg viewBox="0 0 24 24"><path d="M18 5H20V19H18ZM4 5V19L16 12Z"/></svg></button>
    </div>
    <input type="range" id="seek" aria-label="Action number" min="1" value="1">
    <span class="counter" id="counter"></span>
    <select id="speed" aria-label="Playback speed"><option value=".5">0.5×</option><option selected value="1">1×</option><option value="2">2×</option></select>
  </div>
</section>
<div class="stats" aria-live="polite">
  <div><div class="eyebrow">Parcel</div><strong id="outcome"></strong></div>
  <div><div class="eyebrow">Energy</div><strong id="energy"></strong></div>
  <div><div class="eyebrow">Pressure</div><strong id="pressure"></strong></div>
</div>
</div>
<div class="column">
<article>
  <div class="row"><h2 id="motor"></h2><span id="event" class="eyebrow"></span></div>
  <p id="reason"></p>
  <div id="plan"><span class="eyebrow">Planned actions</span><div id="sequence" class="steps"></div></div>
  <div id="sources"><span class="eyebrow">Evidence · Event IDs</span><div id="refs" class="steps"></div></div>
</article>
<article>
  <div class="row"><h2>Sensor check</h2><code id="score"></code></div>
  <table aria-label="Predictions compared with actual readings">
    <thead><tr><th>Channel</th><th>Before</th><th>Predicted</th><th>After</th></tr></thead>
    <tbody id="readings"></tbody>
  </table>
  <button id="more" aria-expanded="false">Show all channels</button>
</article>
</div>
</div>
<footer>Reconstructed from recorded readings. Select an evidence ID to revisit an available action.</footer>
</main>
<script type="application/json" id="frames">__FRAMES__</script>
<script>
(() => {
"use strict";
const $ = id => document.getElementById(id);
const frames = JSON.parse($("frames").textContent);
const count = frames.length;
const index = new Map(frames.map((f,i) => [f.seq,i]));
const names = {ox:"Parcel Δx",oy:"Parcel Δy",gx:"Dock Δx",gy:"Dock Δy",held:"Held",placed:"Placed",
  contact:"Contact",energy:"Energy",bump:"Bump",tone:"Tone",pressure:"Pressure",hx:"Hand x",hy:"Hand y",
  left:"Left eye x",right:"Right eye x",vertical:"Eye y"};
let current = 0, view = "after", expanded = false, timer = null;
const point = (x,y,z=0) => [340+(x-y)*34, 254+(x+y-8)*19-z];
const move = (id,xy) => $(id).setAttribute("transform","translate("+xy+")");
const action = motor => /^[a-d]$/.test(motor) ? "Motor "+motor.toUpperCase() : motor.charAt(0).toUpperCase()+motor.slice(1);
function tableTop() {
  for (let x=0;x<9;x++) for (let y=0;y<9;y++) {
    const tile = document.createElementNS("http://www.w3.org/2000/svg","use");
    tile.setAttribute("href","#tile");
    tile.setAttribute("transform","translate("+point(x,y)+")");
    $("cells").append(tile);
  }
  for (let n=0;n<9;n++) for (const a of ["x","y"]) {
    const label = document.createElementNS("http://www.w3.org/2000/svg","text");
    const [x,y] = a==="x" ? point(n,8.95) : point(8.95,n);
    label.setAttribute("x",x); label.setAttribute("y",y+14);
    label.textContent = n===4 ? a+" · 4" : n;
    $("axes").append(label);
  }
}
function scene(f) {
  const s = f[view], hand = [s.hx,s.hy], box = [s.hx+s.ox,s.hy+s.oy], dock = [s.hx+s.gx,s.hy+s.gy];
  move("dock",point(...dock)); move("spot",point(...hand));
  move("parcel",point(...box,s.held*13)); move("arm",point(...hand,s.held*13));
  $("leftJaw").setAttribute("transform",s.held ? "translate(5 -3)" : "translate(-3 -5)");
  $("rightJaw").setAttribute("transform",s.held ? "translate(-5 -3) scale(-1 1)" : "translate(3 -5) scale(-1 1)");
  for (const [id,pos] of [["handPos",hand],["boxPos",box],["dockPos",dock]]) $(id).textContent = pos.join(", ");
  $("description").textContent = "Hand at "+hand+", parcel at "+box+", dock at "+dock;
  $("outcome").textContent = s.placed ? "Delivered" : s.held ? "In hand" : s.contact ? "In reach" : "On table";
  for (const id of ["energy","pressure"]) $(id).textContent=s[id];
  for (const id of ["before","after"]) $(id).setAttribute("aria-pressed",id===view);
}
function readings(f) {
  const data = $("readings");
  data.replaceChildren();
  let attempts=0, matches=0;
  const keys = Object.keys(names).sort((a,b) => Number(b in f.predicted)-Number(a in f.predicted));
  for (const k of keys) {
    const row = data.insertRow(), prediction = f.predicted[k], value = f.after[k];
    const known = prediction !== undefined;
    row.hidden = !expanded && data.rows.length>8;
    for (const text of [names[k],f.before[k],known ? prediction : "—"]) row.insertCell().textContent=text;
    const cell=row.insertCell();
    cell.textContent=value;
    if (known) {
      attempts++;
      const same = prediction===value;
      matches+=Number(same);
      cell.className=same ? "match" : "miss";
      cell.textContent=(same ? "✓ " : "≠ ")+value;
    }
  }
  $("score").className = attempts ? (matches===attempts ? "match" : "miss") : "quiet";
  $("score").textContent = attempts ? matches+" / "+attempts+" matched" : "No forecast";
  $("more").textContent = expanded ? "Show fewer channels" : "Show all "+keys.length+" channels";
  $("more").setAttribute("aria-expanded",expanded);
}
function show(i) {
  current=Math.max(0,Math.min(count-1,i));
  const f=frames[current];
  scene(f); readings(f);
  $("motor").textContent=action(f.action);
  $("event").textContent="Event #"+f.seq;
  $("reason").textContent=f.reason;
  $("plan").hidden=!f.plan.length;
  $("sequence").replaceChildren(...f.plan.map(a => {
    const el=document.createElement("code"); el.textContent=action(a); return el;
  }));
  $("sources").hidden=!f.evidence.length;
  $("refs").replaceChildren(...f.evidence.map(seq => {
    const link=index.has(seq);
    const el=document.createElement(link ? "button" : "code");
    el.textContent="#"+seq;
    if (link) el.onclick=() => seek(index.get(seq));
    return el;
  }));
  $("prev").disabled=current===0;
  $("next").disabled=current===count-1;
  $("seek").value=current+1;
  $("counter").textContent=(current+1)+" / "+count;
  if (current===count-1) stop();
}
function stop() {
  clearInterval(timer); timer=null;
  $("play").setAttribute("aria-label","Play");
  $("icon").setAttribute("d","M6 3L21 12 6 21Z");
}
function seek(i) { stop(); show(i); }
function play() {
  if (timer!==null) return stop();
  if (current===count-1) show(0);
  $("play").setAttribute("aria-label","Pause");
  $("icon").setAttribute("d","M5 4H10V20H5ZM14 4H19V20H14Z");
  timer=setInterval(() => show(current+1),950/Number($("speed").value));
}
$("total").textContent = count+(count===1 ? " action" : " actions");
if (count) {
  tableTop();
  $("seek").max=count;
  for (const id of ["seek","play","speed"]) $(id).disabled=count===1;
  $("seek").oninput=e => seek(Number(e.target.value)-1);
  $("speed").onchange=() => { if (timer!==null) {stop(); play();} };
  $("prev").onclick=() => seek(current-1);
  $("next").onclick=() => seek(current+1);
  $("play").onclick=play;
  $("more").onclick=() => { expanded=!expanded; readings(frames[current]); };
  for (const id of ["before","after"]) $(id).onclick=() => {view=id; scene(frames[current]);};
  document.addEventListener("keydown",e => {
    if (e.altKey || e.metaKey || e.ctrlKey || e.target.matches("select,input")) return;
    const keys={ArrowRight:current+1,ArrowLeft:current-1,Home:0,End:count-1};
    if (Object.hasOwn(keys,e.key)) {e.preventDefault(); seek(keys[e.key]);}
    if (e.code==="Space" && !e.target.matches("button") && count>1) {e.preventDefault(); play();}
  });
  seek(0);
} else {
  $("deck").hidden=true; $("empty").hidden=false;
}
})();
</script>
</html>'''
