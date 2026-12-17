/* Alfred chat page. Talks to the local server (app/server.py). No external libraries except the bundled plotly.js. */
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
const S = { state: null, conv: null, busy: false, theme: "light", themePref: "system" };
const REDUCED = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

/* ------------------------------------------------------------------ icons (inline SVG, no emoji) */
const svg = (p, w = 15) => `<svg viewBox="0 0 24 24" width="${w}" height="${w}" aria-hidden="true">${p}</svg>`;
const ST = 'fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"';
const I = {
  copy: svg(`<rect x="8" y="8" width="12" height="12" rx="2.5" ${ST}/><path d="M16 8V6.5A2.5 2.5 0 0 0 13.5 4h-7A2.5 2.5 0 0 0 4 6.5v7A2.5 2.5 0 0 0 6.5 16H8" ${ST}/>`),
  up: svg(`<path d="M7 11v9H4.5A1.5 1.5 0 0 1 3 18.5v-6A1.5 1.5 0 0 1 4.5 11H7Zm0 0 4-7.5a2 2 0 0 1 3.7 1.3L13.8 9H19a2 2 0 0 1 2 2.3l-1.2 7A2 2 0 0 1 17.8 20H7" ${ST}/>`, 16),
  down: svg(`<g transform="rotate(180 12 12)"><path d="M7 11v9H4.5A1.5 1.5 0 0 1 3 18.5v-6A1.5 1.5 0 0 1 4.5 11H7Zm0 0 4-7.5a2 2 0 0 1 3.7 1.3L13.8 9H19a2 2 0 0 1 2 2.3l-1.2 7A2 2 0 0 1 17.8 20H7" ${ST}/></g>`, 16),
  xls: svg(`<path d="M14 3.5H7A2.5 2.5 0 0 0 4.5 6v12A2.5 2.5 0 0 0 7 20.5h10a2.5 2.5 0 0 0 2.5-2.5V9L14 3.5Z" ${ST}/><path d="M14 3.5V9h5.5M9 12.5l5 5m0-5-5 5" ${ST}/>`),
  info: svg(`<path d="M4 6h16M4 12h10M4 18h7" ${ST}/><circle cx="18" cy="16.5" r="3" ${ST}/><path d="m20.2 18.7 1.6 1.6" ${ST}/>`),
  check: svg(`<path d="m5 12.5 4.2 4.2L19 7" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>`, 12),
  shield: svg(`<path d="M12 3.2 5 6v5.4c0 4.3 3 7.9 7 9.4 4-1.5 7-5.1 7-9.4V6l-7-2.8Z" ${ST}/><path d="m8.8 12 2.2 2.2 4.3-4.4" ${ST}/>`, 14),
  warn: svg(`<path d="M12 4 2.8 19.5h18.4L12 4Z" ${ST}/><path d="M12 10v4.2M12 17v.2" ${ST}/>`, 14),
  open: svg(`<path d="M14 4h6v6M20 4l-9 9M18 14v4.5A1.5 1.5 0 0 1 16.5 20h-11A1.5 1.5 0 0 1 4 18.5v-11A1.5 1.5 0 0 1 5.5 6H10" ${ST}/>`, 13),
  img: svg(`<path d="M12 4v11m0 0-4-4m4 4 4-4M5 19h14" ${ST}/>`, 13),
  grow: svg(`<path d="M4 9V4h5M20 15v5h-5M4 4l6 6M20 20l-6-6" ${ST}/>`, 13),
  chev: svg(`<path d="m9 6 6 6-6 6" ${ST}/>`, 13),
  spark: svg(`<path d="M12 3.5 13.9 9l5.6 1.9-5.6 1.9L12 18.4l-1.9-5.6L4.5 10.9 10.1 9 12 3.5Z" ${ST}/>`, 13),
  retry: svg(`<path d="M4.5 12a7.5 7.5 0 1 0 2.2-5.3M4.5 4.5v4h4" ${ST}/>`, 15),
  arrow: svg(`<path d="M5 12h13m-5-5 5 5-5 5" ${ST}/>`, 15),
  trash: svg(`<path d="M5 7h14M10 7V5h4v2M7 7l1 12h8l1-12" ${ST}/>`, 14),
  chat: svg(`<path d="M5 6.5A2.5 2.5 0 0 1 7.5 4h9A2.5 2.5 0 0 1 19 6.5v7a2.5 2.5 0 0 1-2.5 2.5H11l-4 3.5V16h0a2 2 0 0 1-2-2V6.5Z" ${ST}/>`, 14),
};
/* small icons for each kind of work step */
const KIND_IC = {
  think: svg(`<path d="M9.5 18h5M10 21h4M12 3a6 6 0 0 0-3.6 10.8c.7.5 1.1 1.3 1.1 2.2h5c0-.9.4-1.7 1.1-2.2A6 6 0 0 0 12 3Z" ${ST}/>`, 13),
  query: svg(`<ellipse cx="12" cy="6" rx="7" ry="2.8" ${ST}/><path d="M5 6v6c0 1.5 3.1 2.8 7 2.8s7-1.3 7-2.8V6M5 12v6c0 1.5 3.1 2.8 7 2.8s7-1.3 7-2.8v-6" ${ST}/>`, 13),
  knowledge: svg(`<path d="M4 5.5A1.5 1.5 0 0 1 5.5 4H10a2 2 0 0 1 2 2v14a2 2 0 0 0-2-2H4V5.5ZM20 5.5A1.5 1.5 0 0 0 18.5 4H14a2 2 0 0 0-2 2v14a2 2 0 0 1 2-2h6V5.5Z" ${ST}/>`, 13),
  chart: svg(`<path d="M5 19V11m5 8V6m5 13v-9m5 9V4" ${ST}/>`, 13),
  dashboard: svg(`<rect x="4" y="4" width="7" height="7" rx="1.6" ${ST}/><rect x="13" y="4" width="7" height="4" rx="1.6" ${ST}/><rect x="13" y="10" width="7" height="10" rx="1.6" ${ST}/><rect x="4" y="13" width="7" height="7" rx="1.6" ${ST}/>`, 13),
  check: svg(`<path d="M12 3.2 5 6v5.4c0 4.3 3 7.9 7 9.4 4-1.5 7-5.1 7-9.4V6l-7-2.8Z" ${ST}/><path d="m8.8 12 2.2 2.2 4.3-4.4" ${ST}/>`, 13),
  file: svg(`<path d="M14 3.5H7A2.5 2.5 0 0 0 4.5 6v12A2.5 2.5 0 0 0 7 20.5h10a2.5 2.5 0 0 0 2.5-2.5V9L14 3.5Z" ${ST}/><path d="M14 3.5V9h5.5" ${ST}/>`, 13),
  done: svg(`<path d="m5 12.5 4.2 4.2L19 7" ${ST}/>`, 13),
};

/* ------------------------------------------------------------------ utilities */
const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
async function api(path, opts = {}) {
  const r = await fetch(path, { headers: { "Content-Type": "application/json" }, ...opts, body: opts.body ? JSON.stringify(opts.body) : undefined });
  let data = null; try { data = await r.json(); } catch (e) { /* non-JSON */ }
  if (!r.ok) { const err = new Error((data && data.error) || `HTTP ${r.status}`); err.status = r.status; throw err; }
  return data;
}
function toast(msg) { const t = $("#toast"); t.textContent = msg; t.classList.add("show"); clearTimeout(toast._t); toast._t = setTimeout(() => t.classList.remove("show"), 2400); }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function store(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }
const fmtSecs = (s) => (s == null || isNaN(s) ? "" : s < 10 ? `${(+s).toFixed(1)}s` : s < 60 ? `${Math.round(s)}s` : `${Math.floor(s / 60)}m ${String(Math.round(s % 60)).padStart(2, "0")}s`);
const fmtRows = (n) => (n == null ? "" : `${Number(n).toLocaleString("en-GB")} ${n === 1 ? "row" : "rows"}`);
const plural = (n, one, many) => `${n} ${n === 1 ? one : many || one + "s"}`;

/* ------------------------------------------------------------------ markdown (small, safe: escapes first) */
function inline(t) {
  t = esc(t);
  t = t.replace(/`([^`]+)`/g, "<code>$1</code>");
  t = t.replace(/\*\*([^*]+?)\*\*/g, "<strong>$1</strong>");
  t = t.replace(/(^|[\s(])\*([^*\n]+?)\*(?=[\s).,;:!?]|$)/g, "$1<em>$2</em>");
  t = t.replace(/(^|[\s(])_([^_\n]+?)_(?=[\s).,;:!?]|$)/g, "$1<em>$2</em>");
  t = t.replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
  return t;
}
const isNum = (s) => /^[\s*]*[-+−]?[$£€]?[\d.,]+(\s?(%|pp|x|k|m|pax|s))?[\s*]*$/i.test(s) || /^[\s*]*[-+−]\s?\d/.test(s) || /^[\s*]*(n\/a|–|—|-)[\s*]*$/i.test(s);
function cellClass(raw) {
  const s = raw.replace(/\*/g, "").trim(); if (!isNum(s)) return "";
  const neg = /^[-−]\s?\d/.test(s), pos = /^\+/.test(s);
  return "n" + (neg ? " neg" : pos ? " pos" : "");
}
function md(src) {
  const lines = String(src || "").replace(/\r/g, "").split("\n"); const out = []; let i = 0;
  const splitRow = (l) => l.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
  while (i < lines.length) {
    let l = lines[i];
    if (/^```/.test(l)) { const buf = []; i++; while (i < lines.length && !/^```/.test(lines[i])) buf.push(lines[i++]); i++; out.push(`<pre><code>${esc(buf.join("\n"))}</code></pre>`); continue; }
    if (/^\s*\|.*\|\s*$/.test(l) && i + 1 < lines.length && /^\s*\|?\s*:?-{2,}/.test(lines[i + 1])) {
      const head = splitRow(l); i += 2; const rows = [];
      while (i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i])) rows.push(splitRow(lines[i++]));
      const numCol = head.map((_, c) => rows.length && rows.filter((r) => r[c] !== undefined && r[c] !== "").every((r) => isNum(r[c].replace(/\*/g, ""))));
      const tall = (rows.length > 12 ? " tall" : "") + (head.length > 6 ? " dense" : "");
      out.push(`<div class="tbl-wrap${tall}"><table><thead><tr>` + head.map((h, c) => `<th class="${numCol[c] ? "n" : ""}">${inline(h)}</th>`).join("") + "</tr></thead><tbody>" +
        rows.map((r) => "<tr>" + head.map((_, c) => `<td class="${numCol[c] ? cellClass(r[c] || "") : c === 0 ? "first" : ""}">${inline(r[c] || "")}</td>`).join("") + "</tr>").join("") + "</tbody></table></div>");
      continue;
    }
    let m;
    if ((m = l.match(/^(#{1,4})\s+(.*)$/))) { out.push(`<h${m[1].length}>${inline(m[2])}</h${m[1].length}>`); i++; continue; }
    if (/^\s*>/.test(l)) { const buf = []; while (i < lines.length && /^\s*>/.test(lines[i])) buf.push(lines[i++].replace(/^\s*>\s?/, "")); out.push(`<blockquote>${md(buf.join("\n"))}</blockquote>`); continue; }
    if (/^\s*[-*•]\s+/.test(l)) { const buf = []; while (i < lines.length && /^\s*[-*•]\s+/.test(lines[i])) buf.push(lines[i++].replace(/^\s*[-*•]\s+/, "")); out.push("<ul>" + buf.map((b) => `<li>${inline(b)}</li>`).join("") + "</ul>"); continue; }
    if (/^\s*\d+[.)]\s+/.test(l)) { const start = parseInt(l, 10) || 1; const buf = []; while (i < lines.length && /^\s*\d+[.)]\s+/.test(lines[i])) buf.push(lines[i++].replace(/^\s*\d+[.)]\s+/, "")); out.push(`<ol start="${start}">` + buf.map((b) => `<li>${inline(b)}</li>`).join("") + "</ol>"); continue; }
    if (/^\s*(---|\*\*\*)\s*$/.test(l)) { out.push("<hr>"); i++; continue; }
    if (!l.trim()) { i++; continue; }
    const buf = [l]; i++;
    while (i < lines.length && lines[i].trim() && !/^(```|#{1,4}\s|\s*>|\s*[-*•]\s+|\s*\d+[.)]\s+|\s*\|)/.test(lines[i])) buf.push(lines[i++]);
    const para = buf.join("\n"), isBasis = /^\*\s*basis/i.test(para.trim()) || /^\*[^*]/.test(para.trim()) && /\*\s*$/.test(para.trim());
    out.push(isBasis ? `<p class="basis">${inline(para.trim().replace(/^\*|\*$/g, "")).replace(/\n/g, "<br>")}</p>` : `<p>${inline(para).replace(/\n/g, "<br>")}</p>`);
  }
  return out.join("");
}

/* ------------------------------------------------------------------ theme */
function resolveTheme(pref) { return pref === "light" || pref === "dark" ? pref : (window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"); }
function applyTheme(pref) {
  S.themePref = pref; const t = resolveTheme(pref); S.theme = t;
  document.documentElement.setAttribute("data-theme", t); store("alfred-theme", pref);
  $$("#themeSeg [data-theme-opt]").forEach((b) => { const on = b.dataset.themeOpt === pref; b.classList.toggle("on", on); b.setAttribute("aria-checked", String(on)); });
  if (window.Plotly) { $$(".plot").forEach((p) => styleChart(p)); styleFrames(); }
}
function chartLayoutForTheme() {
  const dark = S.theme === "dark", fg = dark ? "#C9C9CE" : "#3A3A3F", grid = dark ? "rgba(255,255,255,.07)" : "rgba(0,0,0,.06)";
  return { "paper_bgcolor": "rgba(0,0,0,0)", "plot_bgcolor": "rgba(0,0,0,0)", "font.color": fg, "font.family": "Inter, -apple-system, 'Segoe UI', sans-serif", "xaxis.gridcolor": grid, "yaxis.gridcolor": grid, "legend.font.color": fg, "title.font.color": fg };
}
function themedLayout(gd) {
  const base = chartLayoutForTheme(), fg = base["font.color"], grid = base["xaxis.gridcolor"], dark = S.theme === "dark";
  const muted = dark ? "#8E8E94" : "#7A7A80", u = Object.assign({}, base);
  Object.keys(gd.layout || {}).filter((k) => /^[xy]axis\d*$/.test(k)).forEach((ax) => {
    u[`${ax}.tickfont.color`] = fg; u[`${ax}.title.font.color`] = fg; u[`${ax}.gridcolor`] = grid; u[`${ax}.linecolor`] = grid; u[`${ax}.zerolinecolor`] = grid;
  });
  (gd.layout.annotations || []).forEach((a, i) => { u[`annotations[${i}].font.color`] = String(a.text || "").startsWith("Synthetic data") ? muted : fg; });
  return u;
}
function styleChart(el, P) { try { if (el && el.data) (P || Plotly).relayout(el, themedLayout(el)); } catch (e) { /* ignore */ } }
function styleFrame(f) {
  try {
    const w = f.contentWindow, d = f.contentDocument; if (!w || !d || !w.Plotly) return;
    const dark = S.theme === "dark";
    if (!d.getElementById("alfred-frame-style")) { const st = d.createElement("style"); st.id = "alfred-frame-style"; st.textContent = ".modebar-container{display:none!important} body{font-family:Inter,-apple-system,'Segoe UI',sans-serif}"; d.head.appendChild(st); }
    d.documentElement.style.background = d.body.style.background = dark ? "#18181B" : "";
    d.body.style.color = dark ? "#EDEDEF" : "";
    d.querySelectorAll(".kpi, .card, .tile").forEach((k) => { k.style.background = dark ? "#222226" : ""; k.style.color = dark ? "#EDEDEF" : ""; k.style.borderColor = dark ? "#2E2E33" : ""; });
    d.querySelectorAll("h1, h2, h3, .v, .l, .sub, .foot, .n, .d").forEach((k) => { k.style.color = dark ? "#EDEDEF" : ""; });
    d.querySelectorAll(".js-plotly-plot").forEach((p) => styleChart(p, w.Plotly));
  } catch (e) { /* not ready */ }
}
function styleFrames() { $$("iframe").forEach(styleFrame); }

/* ------------------------------------------------------------------ quick questions and sidebar */
function askQuick(q) { closeQQ(); if (S.busy) return toast("Alfred is still answering"); freshChat(); send(q); }
function renderDemoList() {
  const pop = $("#qqPop"); if (!pop) return;
  const sug = S.sugg || [], demo = (S.state && S.state.demo) || [];
  pop.innerHTML = (sug.length ? `<div class="qq-head">Suggested next</div>` + sug.map((q) =>
      `<button class="qq-item sug-item" role="menuitem" data-q="${esc(q)}" title="${esc(q)}"><span class="qq-num">${I.arrow}</span><span class="qq-tx wrap">${esc(q)}</span></button>`).join("") + `<div class="qq-sep"></div>` : "") +
    `<div class="qq-head">Quick questions</div>` + demo.map((d, i) =>
    `<button class="qq-item" role="menuitem" data-q="${esc(d.question)}" title="${esc(d.question)}"><span class="qq-num">${i + 1}</span><span class="qq-tx">${esc(d.title)}</span></button>`).join("");
  $$(".qq-item", pop).forEach((b) => (b.onclick = b.classList.contains("sug-item")
    ? () => { closeQQ(); if (S.busy) return toast("Alfred is still answering"); send(b.dataset.q); }
    : () => askQuick(b.dataset.q)));
  const badge = $("#sugBadge"); if (badge) { badge.hidden = !sug.length || !S.suggNew; badge.textContent = sug.length; }
}
function setSugg(list, fresh) { S.sugg = list || []; S.suggNew = !!(fresh && S.sugg.length); renderDemoList(); if (S.suggNew) { const b = $("#qqBtn"); b.classList.remove("nudge"); void b.offsetWidth; b.classList.add("nudge"); } }
function openQQ() { S.suggNew = false; const bd = $("#sugBadge"); if (bd) bd.hidden = true; $("#qqPop").hidden = false; $("#qqBtn").setAttribute("aria-expanded", "true"); $("#qqBtn").classList.add("on"); const f = $(".qq-item", $("#qqPop")); if (f) f.focus({ preventScroll: true }); }
function closeQQ() { $("#qqPop").hidden = true; $("#qqBtn").setAttribute("aria-expanded", "false"); $("#qqBtn").classList.remove("on"); }
function renderChatList() {
  const box = $("#chatList"); box.innerHTML = "";
  const list = S.state.conversations || [];
  if (!list.length) { box.innerHTML = '<div class="empty-note">Your chats will appear here.</div>'; return; }
  list.forEach((c) => {
    const b = document.createElement("div"); b.className = "side-item" + (S.conv && S.conv.id === c.id ? " active" : ""); b.tabIndex = 0; b.setAttribute("role", "button");
    b.innerHTML = `<span class="lbl">${esc(c.title)}</span><button class="del" title="Delete chat" aria-label="Delete chat">${I.trash}</button>`;
    b.onclick = (e) => { if (e.target.closest(".del")) return; closeSidebar(); openConv(c.id); };
    b.onkeydown = (e) => { if (e.key === "Enter") openConv(c.id); };
    $(".del", b).onclick = async (e) => { e.stopPropagation(); if (S.busy && S.conv && S.conv.id === c.id) return toast("Wait for the answer (or press Stop) before deleting this chat"); if (!confirm("Delete this chat?")) return; await api(`/api/conversations/${c.id}`, { method: "DELETE" }); if (S.conv && S.conv.id === c.id) newChat(); refreshState(); };
    box.appendChild(b);
  });
}
async function refreshState() {
  S.state = await api("/api/state");
  $("#asOfBadge").textContent = `Synthetic data · as of ${S.state.as_of}`; $("#aboutAsOf").textContent = S.state.as_of;
  renderDemoList(); renderChatList();
}
function openSidebar() { $("#app").classList.add("side-open"); }
function closeSidebar() { $("#app").classList.remove("side-open"); }

/* ------------------------------------------------------------------ home */
function greeting() { const h = new Date().getHours(); return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening"; }
function renderEmpty() {
  document.body.classList.add("is-empty");
  const qs = (S.state && S.state.demo) || [];
  $("#thread").innerHTML = `<div class="hero">
    <div class="hero-mark"><img class="hero-logo" src="/static/alfred.svg" alt=""></div>
    <h1>${greeting()}. <span>What would you like to know?</span></h1>
    <p class="lede">Ask about any Africa route in plain English. Alfred looks it up, shows you the numbers, and checks every one.</p>
    ${qs.length ? `<div class="hero-qq"><div class="hero-qq-head"><span>Try a quick question</span><span class="muted">or type your own below</span></div>
    <div class="cards">${qs.map((d, i) => `<button class="card-q" data-q="${esc(d.question)}" title="${esc(d.question)}"><span class="card-n">${String(i + 1).padStart(2, "0")}</span><span class="card-t">${esc(d.title)}</span><span class="card-s">${esc(d.question)}</span>${I.arrow.replace("<svg", '<svg class="go"')}</button>`).join("")}</div></div>` : ""}
    <div class="hero-foot"><span><b>21</b> Africa routes</span><i></i><span>Flown 2025 to bookings for Dec 2027</span><i></i><span>Read-only</span></div></div>`;
  $$(".card-q").forEach((b) => (b.onclick = () => askQuick(b.dataset.q)));
}
function scrollDown(force) { const sc = $("#scroll"); if (force || sc.scrollHeight - sc.scrollTop - sc.clientHeight < 400) sc.scrollTop = sc.scrollHeight; }
/* when an answer arrives: keep its question in view (long answers read from the top), short ones just scroll down */
function scrollToAnswer(el) {
  const sc = $("#scroll"), q = el.previousElementSibling && el.previousElementSibling.classList.contains("user") ? el.previousElementSibling : el;
  const top = sc.scrollTop + q.getBoundingClientRect().top - sc.getBoundingClientRect().top - 16;
  if (sc.scrollHeight - top > sc.clientHeight) sc.scrollTo({ top, behavior: REDUCED ? "auto" : "smooth" }); else scrollDown(true);
}

/* ------------------------------------------------------------------ thread */
function addUser(text) {
  const el = document.createElement("div"); el.className = "msg user"; el.innerHTML = `<div class="bubble" dir="auto">${esc(text)}</div>`;
  $("#thread").appendChild(el); return el;
}

/* ---------- live timeline of what Alfred is doing ----------
   Each step event: {type:"step", label, detail?, kind?: think|query|knowledge|chart|dashboard|check|done, status?: start|done, rows?, secs?}
   Older servers send only {type:"step", label}: each new label then means the previous step finished. */
function inferKind(label) {
  const l = String(label || "").toLowerCase();
  if (/check|verif|grad|review/.test(l)) return "check";
  if (/dashboard/.test(l)) return "dashboard";
  if (/chart|graph|plot|draw/.test(l)) return "chart";
  if (/knowledge|glossary|guide|how .* works/.test(l)) return "knowledge";
  if (/quer|sql|data|look|re-read|result/.test(l)) return "query";
  if (/export|file|excel/.test(l)) return "file";
  return "think";
}
function newTimeline() { return { steps: [], n: 0, t0: performance.now(), base: 0, done: false }; }
function tlElapsed(tl) { return tl.base + (performance.now() - tl.t0) / 1000; }
function ingest(tl, events) {
  const now = tlElapsed(tl);
  for (; tl.n < events.length; tl.n++) {
    const e = events[tl.n]; if (!e || e.type !== "step") continue;
    const kind = e.kind || inferKind(e.label || e.detail);
    const label = e.label || (kind === "check" ? "Checking every number" : e.detail) || "Thinking";
    const open = tl.steps.filter((s) => !s.done);
    if (kind === "done") { open.forEach((s) => close(s, now)); continue; }
    if (e.status === "done") {
      let s = [...open].reverse().find((x) => x.label === label);
      if (!s && !e.label) s = [...open].reverse().find((x) => x.kind === kind) || open[open.length - 1];
      if (s) { close(s, now, e); continue; }
      open.forEach((x) => close(x, now));                                                        // a finished step on its own (e.g. a narration line)
      tl.steps.push({ label, detail: e.detail || "", kind, t: now, done: true, rows: e.rows ?? null, secs: e.secs ?? null, err: !!e.error });
      continue;
    }
    const last = tl.steps[tl.steps.length - 1];
    if (last && !last.done && last.label === label && !e.detail && !e.status) continue;       // a repeated legacy label: same step
    if (last && !last.done && last.label === label && e.detail && !last.detail) { last.detail = e.detail; continue; }
    open.forEach((s) => close(s, now));                                                            // Alfred works one step at a time
    tl.steps.push({ label, detail: e.detail || "", kind, t: now, done: false, rows: e.rows ?? null, secs: null });
  }
  function close(s, t, e) { s.done = true; if (e) { if (e.error) s.err = true; if (e.rows != null) s.rows = e.rows; if (e.secs != null) s.secs = e.secs; if (e.detail && !s.detail) s.detail = e.detail; } if (s.secs == null) s.secs = Math.max(0.1, t - s.t); }
}
function stepHtml(s, i) {
  const meta = [s.rows != null ? `<span class="tl-rows">${esc(fmtRows(s.rows))}</span>` : "", s.done && s.secs != null ? `<span class="tl-secs">${esc(fmtSecs(s.secs))}</span>` : ""].join("");
  return `<li class="tl-step k-${esc(s.kind)} ${s.done ? "is-done" : "is-run"}${s.err ? " is-err" : ""}" data-i="${i}">
    <span class="tl-node">${KIND_IC[s.kind] || KIND_IC.think}</span>
    <div class="tl-main"><div class="tl-label">${esc(s.label)}</div>${s.detail ? `<div class="tl-detail">${esc(s.detail)}</div>` : ""}${s.kind === "check" && !s.done ? '<div class="tl-bar"><i></i></div>' : ""}</div>
    <div class="tl-meta">${s.err ? '<span class="tl-errtx">error</span>' : ""}${meta}<span class="tl-ok">${s.err ? I.warn.replace('width="14" height="14"', 'width="12" height="12"') : I.check}</span></div></li>`;
}
function renderSteps(list, steps, animateFrom) {
  /* add new rows, update changed ones; never rebuild the whole list (keeps animations calm) */
  steps.forEach((s, i) => {
    const key = `${s.done}|${s.rows}|${s.secs}|${s.detail}|${s.err}`; let li = list.children[i];
    if (li && li._k === key) return;
    const tmp = document.createElement("ol"); tmp.innerHTML = stepHtml(s, i); const nu = tmp.firstElementChild; nu._k = key;
    if (li) { nu.classList.add("no-enter"); list.replaceChild(nu, li); } else { if (i < animateFrom) nu.classList.add("no-enter"); list.appendChild(nu); }
  });
}
function addProgress() {
  const el = document.createElement("div"); el.className = "msg assistant working";
  el.innerHTML = `<img class="avatar" src="/static/alfred.svg" alt=""><div class="body"><div class="meta-row"><span class="who">Alfred</span></div>
    <div class="progress collapsed" role="status" aria-live="polite">
      <button type="button" class="tl-head" aria-expanded="false" title="Show the steps"><span class="tl-pulse" aria-hidden="true"></span><span class="tl-title">Working on it</span><span class="tl-now">Reading your question</span><span class="tl-clock">0.0s</span><span class="tl-caret" aria-hidden="true">${I.chev}</span></button>
      <ol class="tl"></ol></div></div>`;
  $("#thread").appendChild(el);
  const pr = $(".progress", el), hd = $(".tl-head", el);
  hd.onclick = () => { const open = pr.classList.toggle("collapsed") === false; hd.setAttribute("aria-expanded", String(open)); S.stepsOpen = open; };
  if (S.stepsOpen) { pr.classList.remove("collapsed"); hd.setAttribute("aria-expanded", "true"); }
  el._tl = newTimeline();
  el._tl.steps.push({ label: "Reading your question", detail: "", kind: "think", t: 0, done: false, rows: null, secs: null });     // placeholder until the first event
  renderSteps($(".tl", el), el._tl.steps, 0);
  const clock = $(".tl-clock", el);
  el._tick = setInterval(() => { if (!el.isConnected || el._tl.done) return clearInterval(el._tick); clock.textContent = fmtSecs(tlElapsed(el._tl)); }, 100);
  return el;
}
function updateProgress(el, job) {
  const tl = el._tl || (el._tl = newTimeline());
  if (job.elapsed != null && job.elapsed > tlElapsed(tl)) { tl.base = job.elapsed; tl.t0 = performance.now(); }      // the server's clock wins
  const evs = job.events || [];
  if (tl.n === 0 && tl.steps.length === 1 && evs.length && evs[0].type === "step") { tl.steps = []; }               // our placeholder gives way to the real first step
  const list = $(".tl", el), ghost = $(".tl-ghost", list); if (ghost) ghost.remove();
  const before = list.children.length;
  ingest(tl, evs);
  renderSteps(list, tl.steps, before);
  const cur = tl.steps.filter((s) => !s.done).pop();
  if (!cur && !job.done) {                                                                         // between steps the model is thinking: say so
    const g = ghost || Object.assign(document.createElement("ol"), { innerHTML: stepHtml({ label: "Thinking", kind: "think", done: false }, -1) }).firstElementChild;
    g.classList.add("tl-ghost"); list.appendChild(g);
  }
  const checking = cur && cur.kind === "check";
  $(".progress", el).classList.toggle("is-checking", !!checking);
  $(".tl-title", el).textContent = checking ? "Checking every number" : "Working on it";
  const now = $(".tl-now", el); if (now) now.textContent = checking ? "" : (cur ? cur.label : (job.done ? "" : "Thinking"));
}
function finishTimeline(el, job, m) {
  const tl = el && el._tl; if (!tl) return null;
  ingest(tl, (job && job.events) || []);
  const now = tlElapsed(tl); tl.steps.forEach((s) => { if (!s.done) { s.done = true; if (s.secs == null) s.secs = Math.max(0.1, now - s.t); } });
  tl.done = true; clearInterval(el._tick);
  const secs = (m && m.details && m.details.secs) || (job && job.elapsed) || now;
  return { steps: tl.steps.map(({ label, detail, kind, rows, secs, err }) => ({ label, detail, kind, rows, secs, err })), secs };
}
/* one-line summary of the work, expandable to the full timeline */
function workSummary(m) {
  const d = m.details || {}, steps = (m._tl && m._tl.steps) || m.steps || [];
  const secs = (m._tl && m._tl.secs) || d.secs;
  const nq = steps.length ? steps.filter((s) => s.kind === "query").length : (d.queries || []).filter((q) => !q.knowledge).length;
  const bits = [];
  if (steps.length) bits.push(plural(steps.length, "step"));
  if (nq) bits.push(plural(nq, "query", "queries"));
  if (secs) bits.push(fmtSecs(+secs));
  const ck = d.checks; let tone = "";
  if (ck && !d.error) {
    if (ck.numbers_verified) { bits.push("every number checked"); tone = "ok"; }
    else { const n = (ck.unverified || []).length; bits.push(`${plural(n, "figure")} to double-check`); tone = "warn"; }
  }
  if (!bits.length) return "";
  const ic = tone === "warn" ? I.warn : tone === "ok" ? I.shield : KIND_IC.done;
  return `<div class="work ${tone}">
    <button class="work-sum" ${steps.length ? 'aria-expanded="false"' : "disabled"}><span class="work-ic">${ic}</span><span class="work-tx">${bits.map(esc).join('<i></i>')}</span>${steps.length ? `<span class="work-chev">${I.chev}</span>` : ""}</button>
    ${steps.length ? `<ol class="tl tl-static" hidden>${steps.map((s, i) => stepHtml({ ...s, done: true }, i)).join("")}</ol>` : ""}</div>`;
}

function renderAssistant(m, container, animate) {
  const el = container || document.createElement("div"); el.className = "msg assistant"; el.dataset.id = m.id || "";
  if (container && container._tick) clearInterval(container._tick);
  const isErr = m.source === "error", stopped = m.source === "system" && m.stopped;
  const tag = m.source === "recorded" ? '<span class="tag rec" title="A checked answer recorded earlier">Checked answer</span>'
    : m.source === "recorded-fallback" ? '<span class="tag fb" title="The live answer could not be completed or failed a number check, so the checked answer is shown">Checked answer</span>' : "";
  if (isErr || stopped) { renderProblem(el, m, stopped); return el; }
  el.innerHTML = `<img class="avatar" src="/static/alfred.svg" alt=""><div class="body">
      <div class="meta-row"><span class="who">Alfred</span>${tag}</div>
      ${m.source !== "system" && !(m.clarification && m.clarification.options && m.clarification.options.length) ? workSummary(m) : ""}
      <div class="md${animate ? " reveal" : ""}" dir="auto">${md(m.text || "_I couldn't produce an answer to that. Please ask again._")}</div><div class="visuals"></div><div class="clar"></div><div class="next"></div>
      <div class="actions"></div><div class="fb-box" hidden></div><div class="details" hidden></div></div>`;
  const ws = $(".work-sum", el);
  if (ws && !ws.disabled) ws.onclick = () => { const l = $(".tl-static", el); l.hidden = !l.hidden; ws.setAttribute("aria-expanded", String(!l.hidden)); ws.classList.toggle("on", !l.hidden); };
  // charts
  const vis = $(".visuals", el);
  const charts = (m.dashboards && m.dashboards.length) ? [] : (m.charts || []);     // a dashboard already holds its charts
  charts.forEach((c, k) => {
    const card = document.createElement("div"); card.className = "chart-card";
    card.innerHTML = `<div class="chart-tools acts"></div>`;
    const acts = $(".acts", card);
    if (c.kind === "plotly") {
      const pad = document.createElement("div"); pad.className = "plot-pad"; const div = document.createElement("div"); div.className = "plot";
      pad.appendChild(div); card.appendChild(pad); vis.appendChild(card);
      const fig = c.fig || {}; const layout = Object.assign({}, fig.layout || {}, { autosize: true }); delete layout.width; delete layout.height;
      const draw = () => Plotly.newPlot(div, fig.data || [], layout, { responsive: true, displaylogo: false, displayModeBar: false }).then(() => styleChart(div));
      if (window.Plotly) draw(); else window.addEventListener("load", draw, { once: true });
      const png = document.createElement("button"); png.className = "mini-btn"; png.innerHTML = `${I.img} PNG`; png.title = "Download the chart as a picture";
      png.onclick = () => Plotly.downloadImage(div, { format: "png", width: 1200, height: 650, filename: `alfred_chart_${k + 1}` });
      const big = document.createElement("button"); big.className = "mini-btn"; big.innerHTML = `${I.grow} Enlarge`; big.title = "Make the chart taller";
      big.onclick = () => { div.classList.toggle("big"); big.innerHTML = `${I.grow} ${div.classList.contains("big") ? "Smaller" : "Enlarge"}`; Plotly.Plots.resize(div); };
      acts.append(big, png);
    } else {
      const f = document.createElement("iframe"); f.className = "frame"; f.src = c.url; f.title = c.title || "Chart"; f.addEventListener("load", () => setTimeout(() => styleFrame(f), 50)); card.appendChild(f); vis.appendChild(card);
      acts.innerHTML = `<a class="mini-btn" href="${esc(c.url)}" target="_blank" rel="noopener">${I.open} Open</a>`;
    }
  });
  (m.dashboards || []).forEach((d) => {
    const card = document.createElement("div"); card.className = "chart-card dash";
    card.innerHTML = `<div class="chart-tools acts"><a class="mini-btn" href="${esc(d.url)}" target="_blank" rel="noopener">${I.open} Open full screen</a></div>
      <div class="dash-wrap"><iframe src="${esc(d.url)}" loading="lazy" title="Dashboard"></iframe></div>`;
    vis.appendChild(card); fitDashboard($(".dash-wrap", card));
  });
  // clarification options
  if (m.clarification && m.clarification.options && m.clarification.options.length) {
    $(".clar", el).innerHTML = `<div class="chips">${m.clarification.options.map((o) => `<button class="chip" data-o="${esc(o)}">${esc(o)}</button>`).join("")}</div>`;
    $$(".chip", el).forEach((b) => (b.onclick = () => { if (!S.busy) { b.classList.add("on"); send(b.dataset.o); } }));
  }
  // suggested next questions: one small chip, opens 2-3 options, one click asks
  setSugg(m.clarification ? [] : (m.followups || []), animate);
  if (false) {
    const nx = $(".next", el);
    nx.innerHTML = `<button class="next-btn" aria-expanded="false">${I.spark} Next questions <span class="caret">${I.chev}</span></button><div class="next-list" hidden>${m.followups.map((q) => `<button class="next-q">${esc(q)}${I.arrow}</button>`).join("")}</div>`;
    const b = $(".next-btn", nx), list = $(".next-list", nx);
    b.onclick = () => { list.hidden = !list.hidden; b.setAttribute("aria-expanded", String(!list.hidden)); b.classList.toggle("on", !list.hidden); };
    $$(".next-q", nx).forEach((q) => (q.onclick = () => { if (S.busy) return toast("Alfred is still answering"); list.hidden = true; b.classList.remove("on"); send(q.textContent); }));
  }
  // actions: tools on the left, feedback on the right
  const acts = $(".actions", el);
  if (m.source !== "system") {
    const tools = document.createElement("div"); tools.className = "tools";
    tools.append(btn(`${I.copy}<span class="sr">Copy</span>`, "Copy the answer text", () => copyText(m.text)));
    const hasWork = m.details && ((m.details.queries && m.details.queries.length) || m.source === "recorded" || m.source === "recorded-fallback" || m.details.error);
    if (hasWork) {
      const how = btn(`${I.info}<span>How I got this</span>`, "Show the checks and the queries behind this answer", () => { const d = $(".details", el); d.hidden = !d.hidden; how.classList.toggle("on", !d.hidden); });
      tools.append(how);
      $(".details", el).innerHTML = detailsHtml(m);
    }
    (m.results || []).slice(0, 4).forEach((r, i) => {
      const a = document.createElement("a"); a.className = "act"; a.href = r.xlsx; a.title = `Download the data behind this answer (${r.rows} rows) as Excel`;
      a.innerHTML = `${I.xls}<span>Excel${(m.results.length > 1) ? " " + (i + 1) : ""}</span><span class="act-sub">${esc(fmtRows(r.rows))}</span>`; tools.append(a);
    });
    const fb = document.createElement("div"); fb.className = "fb"; fb.setAttribute("role", "group"); fb.setAttribute("aria-label", "Rate this answer");
    fb.innerHTML = `<span class="fb-q">Helpful?</span><button class="fb-btn up" aria-pressed="false" title="Good answer">${I.up}<span>Yes</span></button><button class="fb-btn down" aria-pressed="false" title="Something's wrong: tell me what">${I.down}<span>No</span></button>`;
    acts.append(tools, fb);
    const up = $(".fb-btn.up", fb), down = $(".fb-btn.down", fb);
    up.onclick = () => rate(m, "up", el); down.onclick = () => rate(m, "down", el);
    if (m.feedback) markRated(el, m.feedback.rating, !!m.feedback.note);
  }
  if (animate) $$(".md.reveal > *", el).forEach((c, i) => { c.style.animationDelay = Math.min(i * 60, 720) + "ms"; });
  return el;
}
/* errors and stops: a calm card with a way forward */
function renderProblem(el, m, stopped) {
  const q = m._q || prevQuestion(el);
  el.className = "msg assistant";
  el.innerHTML = `<img class="avatar" src="/static/alfred.svg" alt=""><div class="body"><div class="meta-row"><span class="who">Alfred</span></div>
    <div class="problem ${stopped ? "stopped" : ""}">
      <div class="problem-ic">${stopped ? svg('<rect x="7" y="7" width="10" height="10" rx="2" fill="currentColor"/>', 14) : I.warn}</div>
      <div class="problem-main"><div class="problem-title">${stopped ? "Stopped" : "I couldn't finish that answer"}</div>
      <div class="problem-text md">${stopped ? "<p>No problem. The next question starts with a fresh context.</p>" : md(m.text || "Something went wrong on my side.")}</div>
      <div class="problem-actions">${q ? `<button class="btn primary retry">${I.retry}${stopped ? "Ask again" : "Try again"}</button>` : ""}${!stopped && m.details && m.details.error ? '<button class="btn ghost tech">Technical details</button>' : ""}</div>
      ${!stopped && m.details && m.details.error ? `<pre class="problem-tech" hidden>${esc(m.details.error)}</pre>` : ""}</div></div></div>`;
  const r = $(".retry", el);
  if (r) r.onclick = () => {
    if (S.busy) return toast("Alfred is still answering");
    const u = el.previousElementSibling; if (u && u.classList.contains("user")) u.remove(); el.remove(); send(q);
  };
  const t = $(".tech", el); if (t) t.onclick = () => { const p = $(".problem-tech", el); p.hidden = !p.hidden; };
}
function prevQuestion(el) { let p = el && el.previousElementSibling; while (p && !p.classList.contains("user")) p = p.previousElementSibling; return p ? $(".bubble", p).textContent : ""; }

/* dashboards are laid out for a wide screen: draw them at 1280 px and scale to the chat width */
const DASH_W = 1280, DASH_H = 1500;
function fitDashboard(wrap) {
  const f = $("iframe", wrap); let h = DASH_H;
  const fit = () => { const s = Math.min(1, wrap.clientWidth / DASH_W); f.style.width = DASH_W + "px"; f.style.height = h + "px"; f.style.transform = `scale(${s})`; wrap.style.height = Math.round(h * s) + "px"; };
  const measure = () => {
    try { const d = f.contentDocument; f.style.height = "300px"; const v = Math.max(d.body.scrollHeight, d.documentElement.scrollHeight); if (v > 300) h = v + 16; } catch (e) { /* keep default */ }
    fit();
  };
  f.addEventListener("load", () => { measure(); styleFrame(f); setTimeout(() => { measure(); styleFrame(f); }, 1200); });
  fit(); if (window.ResizeObserver) new ResizeObserver(fit).observe(wrap); else window.addEventListener("resize", fit);
}
function btn(label, title, fn) { const b = document.createElement("button"); b.className = "act"; b.innerHTML = label; b.title = title; b.setAttribute("aria-label", title); b.onclick = fn; return b; }
function copyText(t) {
  const done = () => toast("Copied to clipboard");
  if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(t).then(done, () => fallbackCopy(t, done));
  fallbackCopy(t, done);
}
function fallbackCopy(t, done) { const ta = document.createElement("textarea"); ta.value = t; ta.style.position = "fixed"; ta.style.opacity = "0"; document.body.appendChild(ta); ta.select(); try { document.execCommand("copy"); done(); } catch (e) { toast("Copy failed"); } ta.remove(); }
function detailsHtml(m) {
  const d = m.details || {}; const parts = [];
  const stats = [];
  if (m.source === "recorded" || m.source === "recorded-fallback") stats.push("Recorded earlier and checked by the grader" + (d.checks && d.checks.grader ? ` (${d.checks.grader})` : ""));
  if (d.secs) stats.push(fmtSecs(d.secs)); if (d.steps) stats.push(`${d.steps} model steps`);
  if (stats.length) parts.push(`<div class="d-stats">${stats.map((s) => `<span>${esc(s)}</span>`).join("")}</div>`);
  if (d.error) parts.push(`<h4>Error</h4><div class="muted">${esc(d.error)}</div>`);
  if (d.checks) {
    parts.push("<h4>Checks</h4><ul>" + (d.checks.numbers_verified ? "<li>Every figure in the answer was matched to a database query result.</li>" : `<li>Could not match: ${esc((d.checks.unverified || []).join(", "))}. Treat these with care.</li>`) +
      (d.editor && d.editor.checks_found && d.editor.checks_found.length ? `<li>Automatic logic checks flagged ${esc(d.editor.checks_found.join(", ").toLowerCase().replace(/_/g, " "))}; the review pass was told to fix it.</li>` : "") +
      (d.editor && d.editor.applied ? `<li>A second review pass checked the wording against the data${d.editor.fixes && d.editor.fixes !== "none" ? " and fixed:" : " (no changes needed)."}</li>` : "") + "</ul>");
    if (d.editor && d.editor.fixes && d.editor.fixes !== "none") parts.push("<ul>" + d.editor.fixes.split("\n").filter((x) => x.trim()).map((x) => `<li>${esc(x.replace(/^[-•]\s*/, ""))}</li>`).join("") + "</ul>");
  }
  const qs = d.queries || [];
  if (qs.length) {
    parts.push(`<h4>What I looked up (${qs.length})</h4>`);
    qs.forEach((q, i) => {
      if (q.knowledge) { parts.push(`<details class="q"><summary><span class="q-k">${KIND_IC.knowledge}</span>Knowledge search: ${esc(q.knowledge)}</summary></details>`); return; }
      const lbl = `${q.detail ? q.detail : `Query ${i + 1}`}`, meta = [q.rows != null ? fmtRows(q.rows) : "", q.ms ? `${q.ms} ms` : "", q.error ? "error" : ""].filter(Boolean).join(" · ");
      parts.push(`<details class="q"><summary><span class="q-k">${KIND_IC.query}</span><span class="q-l">${esc(lbl)}</span><span class="q-m">${esc(meta)}</span></summary><pre>${esc(q.sql)}</pre></details>`);
    });
  }
  return parts.join("") || '<div class="muted">No details for this answer.</div>';
}

/* ------------------------------------------------------------------ feedback (inline, prominent but quiet) */
const FB_TAGS = ["Wrong number", "Missed the point", "Too long", "Not how we work", "Should have asked"];
function markRated(el, rating, noted) {
  const up = $(".fb-btn.up", el), down = $(".fb-btn.down", el), q = $(".fb-q", el); if (!up) return;
  up.classList.toggle("on", rating === "up"); down.classList.toggle("on", rating === "down");
  up.setAttribute("aria-pressed", String(rating === "up")); down.setAttribute("aria-pressed", String(rating === "down"));
  $(".fb", el).classList.toggle("rated", !!rating);
  q.textContent = rating === "up" ? "Thanks" : rating === "down" ? (noted ? "Thanks, noted" : "Thanks for flagging") : "Helpful?";
}
async function rate(m, rating, el) {
  if (!S.conv) return;
  const box = $(".fb-box", el);
  try {
    await api("/api/feedback", { method: "POST", body: { conv_id: S.conv.id, msg_id: m.id, rating } });
    m.feedback = { rating }; markRated(el, rating, false);
  } catch (e) { return toast("Couldn't save that. Is the Alfred window still open?"); }
  openNoteBox(m, rating, el, box);
}
function openNoteBox(m, rating, el, box) {
  const down = rating === "down";
  box.innerHTML = down ? `<div class="fb-card down">
    <div class="fb-card-head"><b>What should Alfred have done better?</b><span class="muted small">Pick any that apply, or write a line. It goes straight to the team.</span></div>
    <div class="chips">${FB_TAGS.map((t) => `<button class="chip" data-tag="${esc(t)}">${esc(t)}</button>`).join("")}</div>
    <textarea rows="2" placeholder="What should it have said?" aria-label="Your note"></textarea>
    <div class="fb-card-actions"><button class="btn ghost skip">Skip</button><button class="btn primary save">Send note</button></div></div>`
    : `<div class="fb-card up compact"><textarea rows="1" placeholder="Glad it helped. Anything to add? (optional)" aria-label="Your note"></textarea>
    <button class="btn ghost skip" title="Close">Close</button><button class="btn primary save">Send</button></div>`;
  box.hidden = false;
  $$(".chip", box).forEach((c) => (c.onclick = () => c.classList.toggle("on")));
  const ta = $("textarea", box); setTimeout(() => { ta.focus({ preventScroll: true }); const sc = $("#scroll"), r = box.getBoundingClientRect(), sr = sc.getBoundingClientRect(); if (r.bottom > sr.bottom - 8) sc.scrollBy({ top: r.bottom - sr.bottom + 24, behavior: REDUCED ? "auto" : "smooth" }); }, 40);
  ta.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey || (!down && !e.shiftKey))) { e.preventDefault(); $(".save", box).click(); } if (e.key === "Escape") { e.stopPropagation(); box.hidden = true; } });
  $(".skip", box).onclick = () => { box.hidden = true; };
  $(".save", box).onclick = async () => {
    const tags = $$(".chip.on", box).map((c) => c.dataset.tag); const note = [tags.join(", "), ta.value.trim()].filter(Boolean).join(": ");
    if (!note) { box.hidden = true; return; }
    try { await api("/api/feedback", { method: "POST", body: { conv_id: S.conv.id, msg_id: m.id, rating, note } }); }
    catch (e) { return toast("Couldn't save that. Is the Alfred window still open?"); }
    m.feedback = { rating, note }; markRated(el, rating, true);
    box.innerHTML = `<div class="fb-done">${I.check} Thank you. Your note was saved for the Alfred team.</div>`;
    setTimeout(() => { box.hidden = true; }, 2600);
  };
}

/* ------------------------------------------------------------------ conversations */
function setTitle(t) { $("#chatTitle").textContent = t || "New chat"; document.title = (t && t !== "New chat" ? t + " · " : "") + "Alfred"; }
function freshChat() { setSugg([]); if (S.conv) { S.conv = null; setTitle("New chat"); $("#thread").innerHTML = ""; } document.body.classList.remove("is-empty"); }
function newChat() { if (S.busy) return toast("Alfred is still answering"); setSugg([]); S.conv = null; setTitle("New chat"); renderEmpty(); renderChatList(); $("#input").focus(); }
async function openConv(id) {
  if (S.busy) return toast("Alfred is still answering");
  let c; try { c = await api(`/api/conversations/${id}`); } catch (e) { return toast("That chat couldn't be opened"); }
  S.conv = c; setTitle(c.title); const th = $("#thread"); th.innerHTML = ""; document.body.classList.remove("is-empty");
  if (c.restored) th.insertAdjacentHTML("beforeend", '<div class="restored-note">From an earlier session. You can read it; a new question starts a fresh context.</div>');
  let lastQ = "";
  c.messages.forEach((m) => { if (m.role === "user") { lastQ = m.text; th.appendChild(addUser(m.text)); } else { m._q = lastQ; th.appendChild(renderAssistant(m)); } });
  renderChatList(); scrollDown(true);
}

async function send(text, opts = {}) {
  text = (text || "").trim(); if (!text) return null;
  if (S.busy) { toast("Alfred is still answering"); return null; }
  S.busy = true; setBusy(true);                                   // claim before the first await: a double click must not send twice
  if (!S.conv) {
    try { const c = await api("/api/conversations", { method: "POST", body: { title: opts.title || "New chat", independent: !!opts.independent } }); S.conv = { id: c.id, title: c.title, messages: [] }; $("#thread").innerHTML = ""; }
    catch (e) {
      S.busy = false; setBusy(false); document.body.classList.remove("is-empty");
      if (!$("#thread .msg")) $("#thread").innerHTML = "";
      addUser(text); const el = document.createElement("div"); $("#thread").appendChild(el);
      renderProblem(el, { text: "I can't reach the Alfred app on this laptop. Check that the black **Alfred** window is still open, then try again.", _q: text }, false); scrollDown(true);
      return null;
    }
  }
  document.body.classList.remove("is-empty"); $("#input").value = ""; autosize();
  addUser(text); const prog = addProgress(); scrollDown(true);
  let job, st;
  try {
    job = await api("/api/chat", { method: "POST", body: { conv_id: S.conv.id, text, force_replay: !!opts.forceReplay } }); S.job = job.job_id;
    if (job.conv_id && job.conv_id !== S.conv.id) S.conv.id = job.conv_id;       // the chat was deleted or the app restarted: follow the server
    if (job.title && S.conv.title !== job.title) { S.conv.title = job.title; setTitle(job.title); }
    refreshState();
    for (;;) {
      await sleep(400);
      if (S.stopRequested) {
        await api(`/api/job/${job.job_id}/stop`, { method: "POST", body: {} }).catch(() => {});
        finishTimeline(prog, st, null); $("#toast").classList.remove("show");
        renderAssistant({ role: "assistant", text: "", source: "system", stopped: true, _q: text }, prog);
        return null;
      }
      try { st = await api(`/api/job/${job.job_id}`); S.pollFails = 0; }
      catch (e) { S.pollFails = (S.pollFails || 0) + 1; if (S.pollFails < 20 && !e.status) continue; throw e; }       // ride out a hiccup (sleep, busy laptop) instead of losing the answer
      updateProgress(prog, st); scrollDown();
      if (st.done) break;
    }
    const m = st.message || {}; m._q = text;
    const tl = finishTimeline(prog, st, m); if (tl && !(m.steps && m.steps.length)) m._tl = tl;
    renderAssistant(m, prog, true); scrollToAnswer(prog);
    return m;
  } catch (e) {
    const t = e.status === 409 ? "Alfred is still answering this question in another tab or window. Wait for it to finish there."
      : e.status === 413 || e.status === 400 ? e.message
      : "I can't reach the Alfred app on this laptop. Check that the black **Alfred** window is still open, then try again.";
    finishTimeline(prog, st, null);
    renderAssistant({ role: "assistant", text: t, source: "error", _q: text }, prog); scrollDown(true);
    return null;
  } finally { S.busy = false; S.stopRequested = false; S.job = null; setBusy(false); refreshState().catch(() => {}); }
}

/* ------------------------------------------------------------------ modals */
function openModal(id) { $(id).hidden = false; const f = $(id + " .segmented .on") || $(id + " [data-close]"); if (f) setTimeout(() => f.focus(), 30); }
function closeModals() { $$(".modal").forEach((m) => (m.hidden = true)); }

/* ------------------------------------------------------------------ composer */
const SEND_SVG = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M12 19V5M5.5 11.5 12 5l6.5 6.5" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const STOP_SVG = '<svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true"><rect x="6" y="6" width="12" height="12" rx="2.5" fill="currentColor"/></svg>';
function setBusy(on) {
  const b = $("#sendBtn"); b.classList.toggle("stop", on); b.innerHTML = on ? STOP_SVG : SEND_SVG;
  b.title = on ? "Stop" : "Send (Enter)"; b.setAttribute("aria-label", b.title); b.disabled = on ? false : !$("#input").value.trim();
  document.body.classList.toggle("is-busy", on);
}
function autosize() { const t = $("#input"); t.style.height = "auto"; t.style.height = Math.min(t.scrollHeight, 200) + "px"; }

/* ------------------------------------------------------------------ init */
async function init() {
  applyTheme(store("alfred-theme") || "system");
  if (window.matchMedia) matchMedia("(prefers-color-scheme: dark)").addEventListener?.("change", () => { if (S.themePref === "system") applyTheme("system"); });
  try { await refreshState(); } catch (e) {
    $("#thread").innerHTML = `<div class="hero offline"><div class="hero-mark"><img class="hero-logo" src="/static/alfred.svg" alt=""></div><h1>Alfred isn't running</h1><p class="lede">Start it with <b>start_alfred.bat</b> and keep its black window open, then reload this page.</p><div class="problem-actions" style="justify-content:center"><button class="btn primary" onclick="location.reload()">${I.retry}Reload</button></div></div>`;
    return;
  }
  renderEmpty();
  const small = (s) => s.replace('width="16" height="16"', 'width="13" height="13"');
  $$(".fb-ic.up").forEach((e) => (e.innerHTML = small(I.up))); $$(".fb-ic.down").forEach((e) => (e.innerHTML = small(I.down)));
  const inp = $("#input");
  inp.addEventListener("input", () => { autosize(); if (!S.busy) $("#sendBtn").disabled = !inp.value.trim(); $(".box").classList.toggle("has-text", !!inp.value.trim()); });
  inp.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); if (!S.busy) send(inp.value); } });
  $("#form").addEventListener("submit", (e) => { e.preventDefault(); if (S.busy) { S.stopRequested = true; toast("Stopping…"); return; } send(inp.value); });
  $("#sendBtn").disabled = true;
  $("#newChat").onclick = newChat;
  $("#qqBtn").onclick = (e) => { e.stopPropagation(); $("#qqPop").hidden ? openQQ() : closeQQ(); };
  $("#qqPop").addEventListener("keydown", (e) => {
    const items = $$(".qq-item", $("#qqPop")), i = items.indexOf(document.activeElement);
    if (e.key === "ArrowDown") { e.preventDefault(); items[(i + 1) % items.length].focus(); }
    if (e.key === "ArrowUp") { e.preventDefault(); items[(i - 1 + items.length) % items.length].focus(); }
  });
  document.addEventListener("click", (e) => { if (!$("#qqPop").hidden && !e.target.closest(".qq-wrap")) closeQQ(); });
  $("#themeBtn").onclick = () => applyTheme(S.theme === "dark" ? "light" : "dark");
  $$("#themeSeg [data-theme-opt]").forEach((b) => (b.onclick = () => applyTheme(b.dataset.themeOpt)));
  $("#settingsBtn").onclick = () => openModal("#settingsModal");
  $("#aboutBtn").onclick = () => { openModal("#settingsModal"); };
  $("#openSidebar").onclick = openSidebar; $("#closeSidebar").onclick = closeSidebar; $("#scrim").onclick = closeSidebar;
  $$("[data-close]").forEach((b) => (b.onclick = closeModals));
  $$(".modal").forEach((m) => m.addEventListener("click", (e) => { if (e.target === m) closeModals(); }));
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { if (!$("#qqPop").hidden) { closeQQ(); $("#qqBtn").focus(); } closeModals(); closeSidebar(); }
    if ((e.ctrlKey || e.metaKey) && (e.key === "k" || e.key === "K")) { e.preventDefault(); newChat(); }
  });
  inp.focus();
}
document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", init) : init();
