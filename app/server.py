"""Alfred web app: a ChatGPT-style chat page served from your own laptop.

    py -m app                 start and open the browser (http://127.0.0.1:8765)
    py -m app --port 8800     another port
    py -m app --no-browser    do not open the browser

No extra packages: Python's own web server, the plotly.js file that ships with the plotly package, and the Alfred engine.
The API key is kept in memory only (never written to disk). Synthetic data only.
"""
import json, os, sys, time, uuid, threading, pathlib, re, webbrowser, argparse, traceback, io, datetime as dt
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass

from engine.agent import Agent, make_client                       # noqa: E402
from engine.session import Session                                # noqa: E402
from engine.tools import dashboard_html                           # noqa: E402
from engine import demo                                           # noqa: E402

STATIC = ROOT / "app" / "static"
DEMO_DIR = ROOT / "demo" / "answers"
OUT = pathlib.Path(os.environ.get("ALFRED_APP_OUT") or (ROOT / "outputs")); CHATS = OUT / "chats"; DASH = OUT / "dashboards"; FEEDBACK = OUT / "feedback.jsonl"
CHATS.mkdir(parents=True, exist_ok=True); DASH.mkdir(parents=True, exist_ok=True)

TOOL_LABEL = {"run_sql": "Querying the data", "search_knowledge": "Checking the knowledge base", "get_result": "Re-reading earlier results",
              "make_chart": "Drawing the chart", "make_dashboard": "Building the dashboard", "export_file": "Exporting the file"}
PHASE_LABEL = {"review": "Checking every number and claim", "recheck": "Re-checking a figure"}
TOOL_KIND = {"run_sql": "query", "search_knowledge": "knowledge", "get_result": "query", "make_chart": "chart", "make_dashboard": "dashboard", "export_file": "chart"}

def step_detail(name, inp):
    """Plain-English line for what a step is doing (shown under the step in the progress card)."""
    if name == "run_sql": return (inp.get("purpose") or "").strip()[:140]
    if name == "search_knowledge": return ("Looking up: " + (inp.get("query") or "").strip())[:140]
    if name in ("make_chart", "make_dashboard"): return (inp.get("title") or "").strip()[:140]
    if name == "get_result": return "Re-reading an earlier table"
    return ""

def narration(text):
    """First short sentence of the model's working note (never an answer draft)."""
    t = " ".join((text or "").split())
    if not t or len(t) > 400 or "|" in t or "\n#" in text: return ""
    first = re.split(r"(?<=[.!?])\s", t)[0]
    return first[:140] if 12 <= len(first) <= 160 else ""

def price(u):
    pin = float(os.environ.get("ALFRED_PRICE_IN", 2)); pout = float(os.environ.get("ALFRED_PRICE_OUT", 10))      # Claude Sonnet 5.5 list price, USD per million tokens
    p = {"in": pin, "out": pout, "cache_read": 0.1 * pin, "cache_write": 1.25 * pin}
    return round(sum((u or {}).get(k, 0) * p[k] for k in p) / 1e6, 3)

def now(): return dt.datetime.now().isoformat(timespec="seconds")

def clean_text(t):
    """Lone UTF-16 surrogates (a broken paste) cannot be encoded as UTF-8: one in a title breaks every later /api/state."""
    return str(t or "").encode("utf-8", "replace").decode("utf-8")

def friendly_error(err):
    e = str(err or "")
    if "credit balance is too low" in e: return "Alfred has used up its allowance for now, so it can't answer new questions. Please tell the person who gave you this USB stick."
    if "authentication" in e.lower() or "invalid x-api-key" in e.lower() or "401" in e: return "Alfred can't connect to the model right now (access was refused). Please tell the person who gave you this USB stick."
    if "rate_limit" in e or "Error code: 429" in e: return "Too many requests to the model in a short time. Wait a minute and ask again."
    if "overloaded" in e.lower() or "529" in e: return "The model is busy right now. Wait a few seconds and ask again."
    if "Connection" in e or "timed out" in e.lower(): return "I couldn't reach the model. Check the internet connection (or the company proxy) and ask again."
    if "prompt is too long" in e.lower() or "context" in e.lower() and "length" in e.lower(): return "This chat has grown too long for me to follow. Start a **New chat** and ask again."
    return "Something went wrong on my side. Please ask again."

# --------------------------------------------------------------------------------------------- state
class Conversation:
    def __init__(self, cid=None, title="New chat", independent=False):
        self.id = cid or uuid.uuid4().hex[:10]; self.title = title; self.created = now(); self.updated = self.created
        self.messages = []; self.agent = None; self.independent = independent; self.lock = threading.Lock(); self.restored = False
        self.data = {}                                            # token -> DataFrame behind an answer (for downloads; lives while the app runs)

    def get_agent(self, fresh=False):
        if self.agent is None or fresh:
            client = None
            if os.environ.get("ALFRED_FAKE_LLM"):                      # testing the app without a key
                from tests.ui_fake import FakeAnthropic; client = FakeAnthropic()
            self.agent = Agent(session=Session(), client=client)
        return self.agent

    def summary(self): return {"id": self.id, "title": self.title, "updated": self.updated, "n": len(self.messages), "restored": self.restored}

    def save(self):
        try:
            p = CHATS / f"{self.id}.json"; tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps({"id": self.id, "title": self.title, "created": self.created, "updated": self.updated, "messages": self.messages}, ensure_ascii=False), encoding="utf-8", errors="replace")
            os.replace(tmp, p)                                     # a crash mid-write can no longer leave a half-written chat file
        except Exception: traceback.print_exc()

USAGE = OUT / "usage.json"

class State:
    """One answer mode for everyone ("auto"): live answers when a key is set; the demo questions keep a checked answer as a safety net
    (used when there is no key, no internet, no credit, or the live answer fails a check). "instant" (presenting) answers demo questions
    from the checked answers straight away. Older names still work: live/safe = auto, replay = instant."""
    def __init__(self):
        m = (os.environ.get("ALFRED_DEMO", "auto").lower() or "auto")
        self.mode = "instant" if m in ("replay", "instant") else "auto"
        self.usage = {"date": dt.date.today().isoformat(), "cost": 0.0, "answers": 0}
        try:
            u = json.loads(USAGE.read_text(encoding="utf-8"))
            if u.get("date") == self.usage["date"]: self.usage.update(u)
        except Exception: pass
        self.convs: dict[str, Conversation] = {}; self.jobs: dict[str, dict] = {}; self.lock = threading.Lock()
        self.as_of = "8 Dec 2026"
        try: self.as_of = Session().human_date()
        except Exception: pass
        for p in sorted(CHATS.glob("*.json")):                    # earlier chats: readable; asking more starts a fresh context
            try:
                d = json.loads(p.read_text(encoding="utf-8")); c = Conversation(d["id"], d.get("title", "Chat"))
                c.messages, c.created, c.updated, c.restored = d.get("messages", []), d.get("created", ""), d.get("updated", ""), True
                for m in c.messages:
                    if not str(m.get("source", "")).startswith("recorded"): m["results"] = []      # live data downloads end with the session that made them
                if c.messages: self.convs[c.id] = c
            except Exception: pass

    def has_key(self):
        from engine.agent import builtin_key
        return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ALFRED_FAKE_LLM") or builtin_key())

    def add_cost(self, cost):
        with self.lock:
            today = dt.date.today().isoformat()
            if self.usage.get("date") != today: self.usage = {"date": today, "cost": 0.0, "answers": 0}
            self.usage["cost"] = round(self.usage["cost"] + (cost or 0), 4); self.usage["answers"] += 1
            try: tmp = USAGE.with_suffix(".tmp"); tmp.write_text(json.dumps(self.usage), encoding="utf-8"); os.replace(tmp, USAGE)
            except Exception: pass

STATE = State()

# --------------------------------------------------------------------------------------------- answering
def flagged_demos():
    """Demo answers the review flagged for re-recording (demo/review_notes.json): {id: note}."""
    try: return json.loads((ROOT / "demo" / "review_notes.json").read_text(encoding="utf-8"))
    except Exception: return {}

_SQL_RUNNER = None
def demo_results(item, rec):
    """Re-run a checked demo answer's own queries on the local database (no API needed) so its data can be downloaded."""
    global _SQL_RUNNER
    out, rows = [], []
    try:
        if _SQL_RUNNER is None:
            from engine.sql_tool import SQLRunner; _SQL_RUNNER = SQLRunner()
        for k, sql in enumerate(rec.get("sql") or []):
            try:
                df, _ = _SQL_RUNNER.run(sql); DEMO_DATA[f"{item['id']}_{k}"] = df; rows.append(int(len(df)))
                if len(df): out.append({"id": f"q{k + 1}", "rows": int(len(df)), "cols": int(len(df.columns)), "csv": f"/api/demo-data/{item['id']}_{k}.csv", "xlsx": f"/api/demo-data/{item['id']}_{k}.xlsx"})
            except Exception: rows.append(None)
    except Exception: traceback.print_exc()
    return out, rows

DEMO_DATA = {}

def recorded_message(item, rec, source):
    results, rows = demo_results(item, rec)
    charts = [{"kind": "url", "url": f"/demo-files/{c}", "title": item["title"]} for c in rec.get("chart_files", []) if "_chart" in c]
    dashes = [{"url": f"/demo-files/{c}", "title": "Dashboard"} for c in rec.get("chart_files", []) if "_dashboard" in c]
    return {"role": "assistant", "text": rec["text"], "charts": charts, "dashboards": dashes, "clarification": None, "followups": rec.get("followups", []), "source": source,
            "details": {"queries": [{"sql": s, "rows": rows[k] if k < len(rows) else None} for k, s in enumerate(rec.get("sql") or [])],
                        "checks": {"numbers_verified": not rec.get("unverified"), "unverified": rec.get("unverified") or [], "grader": rec.get("verdict"), "scores": rec.get("scores")},
                        "secs": 0, "cost": 0, "steps": 0, "editor": None},
            "results": results[-3:]}

def live_message(conv, ag, r, secs):
    s = ag.s
    charts = []
    for cid in r.charts:
        try: charts.append({"kind": "plotly", "id": cid, "title": s.charts[cid].title, "fig": json.loads(s.charts[cid].fig.to_json())})
        except Exception: pass
    dashes = []
    for d in r.dashboards:                                        # saved as files, so they survive new questions and restarts
        if d not in s.dashboards: continue
        tok = uuid.uuid4().hex[:10]
        try: (DASH / f"{tok}.html").write_text(dashboard_html(s, d), encoding="utf-8"); dashes.append({"url": f"/dashboards/{tok}.html", "title": s.dashboards[d].get("title", "Dashboard")})
        except Exception: traceback.print_exc()
    queries = []
    for t in r.trace:
        if t["tool"] == "run_sql":
            prev = t.get("output_preview") or ""
            m1 = re.search(r'"result_id":\s*"(r\d+)"', prev); m2 = re.search(r'"(?:rows|row_count|n_rows)":\s*(\d+)', prev)
            rid, rows = (m1.group(1) if m1 else None), (int(m2.group(1)) if m2 else None)
            queries.append({"sql": t["input"].get("sql", ""), "result_id": rid, "rows": rows, "ms": t.get("ms"), "error": t.get("error")})
        elif t["tool"] == "search_knowledge":
            queries.append({"knowledge": t["input"].get("query", ""), "ms": t.get("ms")})
    results = []
    for rid in r.result_ids:
        df = s.results.get(rid)
        if df is not None:
            tok = uuid.uuid4().hex[:10]; conv.data[tok] = df
            results.append({"id": rid, "rows": int(len(df)), "cols": int(len(df.columns)), "csv": f"/api/conv/{conv.id}/data/{tok}.csv", "xlsx": f"/api/conv/{conv.id}/data/{tok}.xlsx"})
    rv = r.review or {}
    return {"role": "assistant", "text": r.text or "", "charts": charts, "dashboards": dashes, "clarification": r.clarification, "followups": r.followups, "source": "live",
            "details": {"queries": queries, "checks": {"numbers_verified": not r.unverified_numbers, "unverified": r.unverified_numbers},
                        "editor": {"applied": rv.get("applied"), "fixes": rv.get("fixes"), "trimmed": rv.get("trimmed"), "checks_found": rv.get("checks_found") or []} if rv else None,
                        "secs": round(secs, 1), "cost": price(r.usage), "steps": r.steps}, "results": results, "error": r.error}

def run_job(job, conv, text, mode, force_replay=False):
    def emit(ev):
        with STATE.lock: job["events"].append(ev)
    try:
        item = demo.match(text)
        rec = demo.recorded(item) if item else None
        if rec and (mode == "instant" or force_replay or not STATE.has_key()):
            steps = [("Reading your question", 0.5)]                         # replay the steps the recorded answer actually took
            if rec.get("sql"): steps.append((f"Querying the data ({len(rec['sql'])} {'query' if len(rec['sql']) == 1 else 'queries'})", 0.9))
            if any("_dashboard" in c for c in rec.get("chart_files", [])): steps.append(("Building the dashboard", 0.7))
            elif rec.get("chart_files"): steps.append(("Drawing the chart", 0.6))
            steps.append(("Checking every number and claim", 0.6))
            for label, pause in steps:
                emit({"type": "step", "label": label}); time.sleep(pause)
            msg = recorded_message(item, rec, "recorded")
        elif not STATE.has_key():
            msg = {"role": "assistant", "text": "Alfred isn't set up with its access key on this copy, so it can't answer. Please tell the person who gave you this USB stick.",
                   "charts": [], "dashboards": [], "clarification": None, "source": "system", "details": None, "results": []}
        else:
            ag = conv.get_agent(fresh=conv.independent)
            def on_event(e):
                if e["type"] == "tool_start":
                    emit({"type": "step", "status": "start", "kind": TOOL_KIND.get(e["name"], "think"), "label": TOOL_LABEL.get(e["name"], e["name"]), "detail": step_detail(e["name"], e.get("input") or {})})
                elif e["type"] == "tool_end":
                    emit({"type": "step", "status": "done", "kind": TOOL_KIND.get(e["name"], "think"), "label": TOOL_LABEL.get(e["name"], e["name"]),
                          "detail": step_detail(e["name"], e.get("input") or {}), "rows": e.get("rows"), "secs": e.get("secs"), "error": bool(e.get("error"))})
                elif e["type"] == "text":
                    line = narration(e.get("text", ""))
                    if line: emit({"type": "step", "status": "done", "kind": "think", "label": "Thinking", "detail": line})
                elif e["type"] == "phase":
                    emit({"type": "step", "status": "start", "kind": "check", "label": PHASE_LABEL.get(e["name"], e["name"]),
                          "detail": "Matching every figure against the query results" if e["name"] == "review" else "Re-running the query behind one figure"})
            ag.on_event = on_event
            emit({"type": "step", "label": "Reading your question"})
            job["agent"] = ag                                                  # so Stop can really stop it
            t0 = time.time(); r = ag.chat(text); secs = time.time() - t0
            cost = price(r.usage); STATE.add_cost(cost)
            if rec and (r.error or r.unverified_numbers):                     # never show a broken live answer when a checked one exists
                msg = recorded_message(item, rec, "recorded-fallback")
            elif r.error:
                msg = {"role": "assistant", "text": friendly_error(r.error), "charts": [], "dashboards": [], "clarification": None, "source": "error",
                       "details": {"error": r.error, "cost": cost, "secs": round(secs, 1)}, "results": []}
            else:
                msg = live_message(conv, ag, r, secs)
    except Exception as e:
        traceback.print_exc()
        msg = {"role": "assistant", "text": friendly_error(e), "charts": [], "dashboards": [], "clarification": None, "source": "error", "details": {"error": f"{type(e).__name__}: {e}"}, "results": []}
    msg["id"] = uuid.uuid4().hex[:10]; msg["time"] = now()
    if job.get("cancelled"): msg["stopped"] = True
    with conv.lock:
        if conv.id in STATE.convs and not job.get("cancelled"):
            conv.messages.append(msg); conv.updated = now(); conv.save()
    with STATE.lock: job["message"] = msg; job["done"] = True; job.pop("agent", None)

# --------------------------------------------------------------------------------------------- http
class H(BaseHTTPRequestHandler):
    server_version = "Alfred/7"
    def log_message(self, fmt, *a): pass

    def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        if isinstance(body, (dict, list)): body = json.dumps(body, ensure_ascii=False, default=str).encode("utf-8", "replace")
        elif isinstance(body, str): body = body.encode("utf-8", "replace")
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items(): self.send_header(k, v)
        try: self.end_headers(); self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError): pass      # the browser moved on; nothing to do

    def _json(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            d = json.loads(self.rfile.read(n) or b"{}")
            return {k: clean_text(v) if isinstance(v, str) else v for k, v in d.items()} if isinstance(d, dict) else {}
        except Exception: return {}

    def _file(self, p: pathlib.Path, ctype=None):
        if not p.exists() or not p.is_file(): return self._send(404, {"error": "not found"})
        ct = ctype or {".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
                       ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon", ".json": "application/json"}.get(p.suffix, "application/octet-stream")
        self._send(200, p.read_bytes(), ct)

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"): return self._file(STATIC / "index.html")
        if path.startswith("/static/"):
            p = (STATIC / path[len("/static/"):]).resolve()
            return self._file(p) if str(p).startswith(str(STATIC.resolve())) else self._send(403, {"error": "forbidden"})
        if path == "/plotly.min.js":
            import plotly
            return self._file(pathlib.Path(plotly.__file__).parent / "package_data" / "plotly.min.js", "application/javascript; charset=utf-8")
        if path.startswith("/demo-files/"):
            name = path.split("/")[-1]
            if not re.fullmatch(r"[A-Za-z0-9_.-]+", name): return self._send(403, {"error": "forbidden"})
            return self._file(DEMO_DIR / name)
        if path == "/api/state":
            return self._send(200, {"mode": STATE.mode, "usage": STATE.usage, "has_key": STATE.has_key(), "as_of": STATE.as_of, "demo": demo.script(),
                                    "recorded": sorted(p.stem for p in DEMO_DIR.glob("D*.json")), "flagged": flagged_demos(),
                                    "conversations": sorted((c.summary() for c in STATE.convs.values() if c.messages), key=lambda x: x["updated"], reverse=True)})
        m = re.fullmatch(r"/api/conversations/([a-f0-9]+)", path)
        if m:
            c = STATE.convs.get(m.group(1))
            return self._send(200, {**c.summary(), "messages": c.messages}) if c else self._send(404, {"error": "no such chat"})
        m = re.fullmatch(r"/api/job/([a-f0-9]+)", path)
        if m:
            j = STATE.jobs.get(m.group(1))
            if not j: return self._send(404, {"error": "no such job"})
            with STATE.lock: return self._send(200, {"events": list(j["events"]), "done": j["done"], "message": j.get("message"), "elapsed": round(time.time() - j["t0"], 1)})
        m = re.fullmatch(r"/dashboards/([a-f0-9]+)\.html", path)
        if m: return self._file(DASH / f"{m.group(1)}.html")
        m = re.fullmatch(r"/api/demo-data/(D\d+_\d+)\.(csv|xlsx)", path) or re.fullmatch(r"/api/conv/([a-f0-9]+)/data/([a-f0-9]+)\.(csv|xlsx)", path)
        if m:
            if path.startswith("/api/demo-data/"):
                key = m.group(1); df = DEMO_DATA.get(key)
                if df is None:                                          # after a restart: re-run that demo answer's queries
                    item = next((d for d in demo.script() if d["id"] == key.split("_")[0]), None); rec = demo.recorded(item) if item else None
                    if rec: demo_results(item, rec); df = DEMO_DATA.get(key)
                m = re.fullmatch(r"/api/demo-data/(D\d+)_(\d+)\.(csv|xlsx)", path)
            else: c = STATE.convs.get(m.group(1)); df = c.data.get(m.group(2)) if c else None
            if df is None: return self._send(404, "Data not available (it lives only while the app is running).", "text/plain; charset=utf-8")
            fn = f"alfred_data.{m.group(3)}"; df = df.copy()
            for col in df.columns:                                   # 7749.0 -> 7749 for whole-number columns
                try:
                    if df[col].dtype.kind == "f" and df[col].notna().any() and (df[col].dropna() % 1 == 0).all(): df[col] = df[col].astype("Int64")
                except Exception: pass
            if m.group(3) == "csv":
                return self._send(200, df.to_csv(index=False).encode("utf-8-sig"), "text/csv; charset=utf-8", {"Content-Disposition": f'attachment; filename="{fn}"'})
            buf = io.BytesIO(); df.to_excel(buf, index=False)
            return self._send(200, buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", {"Content-Disposition": f'attachment; filename="{fn}"'})
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path; b = self._json()
        if path == "/api/key":
            k = (b.get("key") or "").strip()
            if not k: os.environ.pop("ANTHROPIC_API_KEY", None); return self._send(200, {"has_key": False})
            if not k.startswith("sk-ant-"): return self._send(400, {"error": "That doesn't look like an Anthropic key (it should start with sk-ant-)."})
            os.environ["ANTHROPIC_API_KEY"] = k
            try:
                import anthropic
                anthropic.Anthropic(api_key=k).messages.create(model=os.environ.get("ALFRED_MODEL", "claude-sonnet-5-5"), max_tokens=1, messages=[{"role": "user", "content": "ok"}])
            except Exception as e:
                os.environ.pop("ANTHROPIC_API_KEY", None); return self._send(400, {"error": friendly_error(e)})
            for c in STATE.convs.values():                          # chats already open use the new key from now on
                if c.agent is not None:
                    try: c.agent.client = make_client(k)
                    except Exception: c.agent = None
            return self._send(200, {"has_key": True})
        if path == "/api/mode":
            m = b.get("mode")
            if m in ("replay", "instant"): STATE.mode = "instant"
            elif m in ("live", "safe", "auto"): STATE.mode = "auto"
            return self._send(200, {"mode": STATE.mode, "usage": STATE.usage})
        if path == "/api/conversations":
            c = Conversation(title=(b.get("title") or "New chat")[:60], independent=bool(b.get("independent")))
            STATE.convs[c.id] = c; return self._send(200, c.summary())
        if path == "/api/chat":
            text = (b.get("text") or "").strip(); c = STATE.convs.get(b.get("conv_id") or "")
            if not text: return self._send(400, {"error": "empty message"})
            if len(text) > 12000: return self._send(413, {"error": f"That message is {len(text):,} characters; the limit is 12,000. Please shorten it."})
            jid = uuid.uuid4().hex[:12]
            with STATE.lock:                                          # check and claim in one step
                if not c: c = Conversation(); STATE.convs[c.id] = c
                if any(not j["done"] and not j.get("cancelled") for j in STATE.jobs.values() if j["conv"] == c.id): return self._send(409, {"error": "Alfred is still answering in this chat."})
                for k in [k for k, j in STATE.jobs.items() if j["done"] and j["t0"] < time.time() - 3600]: STATE.jobs.pop(k, None)   # finished jobs: the answer is in the chat
                job = {"id": jid, "conv": c.id, "events": [], "done": False, "t0": time.time()}; STATE.jobs[jid] = job
            with c.lock:
                if c.title == "New chat": c.title = (text[:48] + ("…" if len(text) > 48 else ""))
                c.messages.append({"id": uuid.uuid4().hex[:10], "role": "user", "text": text, "time": now()}); c.updated = now()
            threading.Thread(target=run_job, args=(job, c, text, STATE.mode, bool(b.get("force_replay"))), daemon=True).start()
            return self._send(200, {"job_id": jid, "conv_id": c.id, "title": c.title})
        m = re.fullmatch(r"/api/job/([a-f0-9]+)/stop", path)
        if m:
            j = STATE.jobs.get(m.group(1))
            if j and not j["done"]:
                j["cancelled"] = True; c = STATE.convs.get(j["conv"])
                if j.get("agent") is not None: j["agent"].cancelled = True     # stops before its next model call
                if c: c.agent = None                                    # the stopped answer finishes in the background; the next question gets a fresh context
            return self._send(200, {"ok": bool(j)})
        if path == "/api/feedback":
            rec = {"time": now(), "conv": b.get("conv_id"), "msg": b.get("msg_id"), "rating": b.get("rating"), "note": (b.get("note") or "")[:2000]}
            c = STATE.convs.get(b.get("conv_id") or "")
            if c:
                for m in c.messages:
                    if m.get("id") == b.get("msg_id"):
                        m["feedback"] = {"rating": rec["rating"], "note": rec["note"]}; idx = c.messages.index(m)
                        rec["question"] = next((x["text"] for x in reversed(c.messages[:idx]) if x["role"] == "user"), ""); rec["answer"] = m.get("text", "")[:3000]
                c.save()
            with open(FEEDBACK, "a", encoding="utf-8") as fh: fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            return self._send(200, {"ok": True})
        if path == "/api/rename":
            c = STATE.convs.get(b.get("conv_id") or "")
            if c and b.get("title"): c.title = b["title"][:60]; c.save()
            return self._send(200, {"ok": bool(c)})
        return self._send(404, {"error": "not found"})

    def do_DELETE(self):
        m = re.fullmatch(r"/api/conversations/([a-f0-9]+)", urlparse(self.path).path)
        if m and m.group(1) in STATE.convs:
            STATE.convs.pop(m.group(1)); (CHATS / f"{m.group(1)}.json").unlink(missing_ok=True); return self._send(200, {"ok": True})
        return self._send(404, {"error": "not found"})

class Server(ThreadingHTTPServer):
    daemon_threads = True; request_queue_size = 64
    allow_reuse_address = os.name != "nt"          # Windows SO_REUSEADDR lets a second Alfred bind the SAME port silently
    def server_bind(self):
        if os.name == "nt":
            import socket; self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=8765); ap.add_argument("--no-browser", action="store_true"); a = ap.parse_args()
    for port in range(a.port, a.port + 10):
        try: srv = Server(("127.0.0.1", port), H); break
        except OSError: continue
    else: print("No free port found."); return
    url = f"http://127.0.0.1:{port}"
    print(f"\n  Alfred is running at {url}\n  {'Ready for any question.' if STATE.has_key() else 'WARNING: no access key found (alfred.key is missing), so Alfred cannot answer.'}\n  Keep this window open while you use Alfred. Close it to stop.\n")
    if not a.no_browser: threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try: srv.serve_forever()
    except KeyboardInterrupt: pass

if __name__ == "__main__": main()
