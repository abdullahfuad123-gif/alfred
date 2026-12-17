"""Tool schemas given to Claude + their Python implementations."""
import json, re, html, math
import pandas as pd, numpy as np
from . import knowledge
from .sql_tool import SQLError, summarize
from .charts import build_figure, ChartError, SUPPORTED, THEMES
from .export import fig_to_png, fig_to_html, df_to_file
from .session import Session, Chart
from .config import PREVIEW_ROWS

CHART_DOC = ("Build a styled interactive chart from a stored result (result_id from run_sql). "
 "chart_type: " + ", ".join(SUPPORTED) + ". Data shape: long format (one row per x per series, use 'color' to name the series column) or wide (list several columns in 'y'). "
 "Name series columns 'This year' / 'Last year' so TY is blue-solid and LY is gray-dashed. Percent columns must be fractions (0.12 = 12%). "
 "Sort categorical x (weekdays, RBD order) in SQL. heatmap needs x, y, z. calendar_heatmap needs x (date) and z. treemap needs path (list of columns) and y. waterfall needs x, y (+ optional total_label). "
 "map needs lat, lon, y (size), label. sankey needs source, target, value. small_multiples needs facet, x, y/color. panels (replaces dual-axis): x + panels=[{y, title, y_format}]. gauge: value or y + target. "
 "Title must state the finding, e.g. 'ADD is 14-17% behind last year in February'. Never invent data: only plot what run_sql returned.")

TOOLS = [
 {"name": "run_sql", "description": "Run ONE read-only DuckDB SELECT/WITH query on the Alfred database and store the result. Returns result_id, row count, columns and a preview. ALL numbers in your answer must come from this tool (derive ratios/differences in SQL). Prefer the analyst views (v_flight_summary, v_pickup, v_pos_pace, v_pos_pickup, v_rbd_pace, v_od_pace, v_budget_proj, v_alerts, v_leg_date, v_pace_cabin).",
  "input_schema": {"type": "object", "properties": {"sql": {"type": "string"}, "purpose": {"type": "string", "description": "Plain English, shown live to the analyst while you work, max 10 words, no SQL or column names. E.g. 'NBO bookings vs last year, next 8 weeks' or 'No-shows per departure on NBO flights, last week'"}}, "required": ["sql", "purpose"]}},
 {"name": "search_knowledge", "description": "Search Alfred's knowledge base (glossary, analyst playbooks, tool guides [MOCK], market notes, report templates, definitions). Use for definitions, how-to, 'where do I find', methodology, seasonality/events, report formats. Returns the best passages with their source.",
  "input_schema": {"type": "object", "properties": {"query": {"type": "string"}, "k": {"type": "integer", "default": 4}}, "required": ["query"]}},
 {"name": "get_result", "description": "Re-read rows of a stored result (e.g. from an earlier turn) with paging.",
  "input_schema": {"type": "object", "properties": {"result_id": {"type": "string"}, "offset": {"type": "integer", "default": 0}, "limit": {"type": "integer", "default": 30}}, "required": ["result_id"]}},
 {"name": "make_chart", "description": CHART_DOC,
  "input_schema": {"type": "object", "properties": {
     "result_id": {"type": "string"}, "chart_type": {"type": "string", "enum": SUPPORTED + ["dual_axis"]},
     "title": {"type": "string"}, "subtitle": {"type": "string"},
     "x": {"type": "string"}, "y": {"anyOf": [{"type": "string"}, {"type": "array", "items": {"type": "string"}}]}, "y2": {"type": "string"}, "z": {"type": "string"}, "color": {"type": "string"}, "size": {"type": "string"}, "label": {"type": "string"},
     "facet": {"type": "string"}, "path": {"type": "array", "items": {"type": "string"}}, "source": {"type": "string"}, "target": {"type": "string"}, "value": {"type": "string"},
     "lat": {"type": "string"}, "lon": {"type": "string"}, "panels": {"type": "array", "items": {"type": "object"}}, "cols": {"type": "integer"},
     "x_title": {"type": "string"}, "y_title": {"type": "string"}, "y_format": {"type": "string", "enum": ["pct", "usd", "int", "num1", "num2"]}, "z_format": {"type": "string"},
     "sort": {"type": "string", "enum": ["asc", "desc"]}, "top_n": {"type": "integer"}, "highlight": {"type": "array", "items": {"type": "string"}}, "diverging": {"type": "boolean"},
     "ref_line": {"anyOf": [{"type": "number"}, {"type": "object"}]}, "annotations": {"type": "array", "items": {"type": "object"}}, "total_label": {"type": "string"},
     "value_num": {"type": "number"}, "target_num": {"type": "number"}, "height": {"type": "integer"}, "footnote": {"type": "string"}, "theme": {"type": "string", "enum": ["light", "dark"]}, "keep_order": {"type": "boolean"}},
   "required": ["result_id", "chart_type", "title"]}},
 {"name": "make_dashboard", "description": "Assemble a dashboard: KPI tiles (values are read from stored results so they are always data-backed) + previously created charts. Use for 'dashboard', 'scorecard', 'overview' requests. Create the charts first with make_chart.",
  "input_schema": {"type": "object", "properties": {"title": {"type": "string"}, "subtitle": {"type": "string"},
     "tiles": {"type": "array", "items": {"type": "object", "properties": {"label": {"type": "string"}, "result_id": {"type": "string"}, "column": {"type": "string"}, "row": {"type": "integer", "default": 0}, "fmt": {"type": "string", "enum": ["pct", "usd", "int", "num1", "num2"]},
        "delta_column": {"type": "string"}, "delta_fmt": {"type": "string", "enum": ["pct", "usd", "int", "num1", "num2", "pp"]}, "note": {"type": "string"}, "good_when": {"type": "string", "enum": ["up", "down"], "default": "up"}}, "required": ["label", "result_id", "column"]}},
     "chart_ids": {"type": "array", "items": {"type": "string"}}, "columns": {"type": "integer", "default": 2}}, "required": ["title", "chart_ids"]}},
 {"name": "export_file", "description": "Export an artifact for the analyst: chart as PNG (for email) or HTML, a dashboard as HTML, or a result table as CSV/XLSX. Returns the file path.",
  "input_schema": {"type": "object", "properties": {"kind": {"type": "string", "enum": ["chart_png", "chart_html", "dashboard_html", "table_csv", "table_xlsx"]}, "id": {"type": "string", "description": "chart_id, dashboard_id or result_id"}}, "required": ["kind", "id"]}},
 {"name": "ask_clarification", "description": "Ask the analyst ONE short question when a required detail (route/flight, period, which of two interpretations) is missing and a wrong guess would give a misleading answer. Offer 3-5 quick-pick options. Ends your turn; do not call other tools in the same step. Do NOT use it for details you can default (period, cabin, direction): state the default instead.",
  "input_schema": {"type": "object", "properties": {"question": {"type": "string"}, "options": {"type": "array", "items": {"type": "string"}}}, "required": ["question"]}},
]

class ToolError(Exception): pass

def _fmt(v, fmt):
    if v is None or (isinstance(v, float) and math.isnan(v)): return "–"
    v = float(v)
    return {"pct": f"{v:.1%}", "usd": f"${v:,.0f}", "int": f"{v:,.0f}", "num1": f"{v:,.1f}", "num2": f"{v:,.2f}", "pp": f"{v*100:+.1f} pp"}.get(fmt, f"{v:,.2f}")

def tool_run_sql(s: Session, a: dict):
    df, trunc = s.sql.run(a["sql"]); rid = s.new_id("r"); s.results[rid] = df; s.result_sql[rid] = a["sql"]
    return summarize(df, rid, trunc)

def tool_search_knowledge(s: Session, a: dict):
    res = knowledge.search(a["query"], int(a.get("k", 4)))
    return {"results": res} if res else {"results": [], "note": "No passage found. A standard airline/RM concept: answer from general industry knowledge, labelled as general practice, with no invented figures. An Emirates-internal tool, term or policy: say your knowledge base does not cover it."}

def tool_get_result(s: Session, a: dict):
    rid = a["result_id"]
    if rid not in s.results: raise ToolError(f"Unknown result_id {rid}. Known: {list(s.results)}")
    df = s.results[rid]; o, l = int(a.get("offset", 0)), min(int(a.get("limit", 30)), 100)
    from .sql_tool import _clean
    return {"result_id": rid, "rows": len(df), "offset": o, "data": [{c: _clean(v) for c, v in r.items()} for r in df.iloc[o:o + l].to_dict("records")]}

def tool_make_chart(s: Session, a: dict):
    rid = a["result_id"]
    if rid not in s.results: raise ToolError(f"Unknown result_id {rid}. Known: {list(s.results)}")
    spec = {k: v for k, v in a.items() if k not in ("result_id", "theme", "value_num", "target_num")}
    if "value_num" in a: spec["value"] = a["value_num"]
    if "target_num" in a: spec["target"] = a["target_num"]
    if spec.get("chart_type") == "sankey":
        spec["source"], spec["target"] = a.get("source"), a.get("target")
    df = s.results[rid]
    if df.empty: raise ToolError("The result is empty - nothing to chart. Check the filters or say there is no data.")
    try:
        fig = build_figure(df, spec, s.human_date(), s.colors, a.get("theme", s.theme))
    except ChartError as e: raise ToolError(str(e))
    except KeyError as e: raise ToolError(f"Missing field {e} for chart_type {spec.get('chart_type')}. Columns: {list(df.columns)}")
    cid = s.new_id("c"); s.charts[cid] = Chart(cid, fig, spec, a["title"], rid)
    return {"chart_id": cid, "status": "rendered and shown to the analyst", "chart_type": a["chart_type"], "title": a["title"], "points": int(len(df)), "note": "Do not describe pixel details; summarise the finding with numbers from the data."}

DASH_CSS = """:root{--s:#fcfcfb;--t:#0b0b0b;--t2:#52514e;--m:#8d8c86;--g:#e7e6e2;--c:#f4f3ef;--ok:#0c7a0c;--bad:#c03030}
@media(prefers-color-scheme:dark){:root{--s:#1a1a19;--t:#f0efec;--t2:#c3c2b7;--m:#8f8e86;--g:#33332f;--c:#232321;--ok:#3fb83f;--bad:#e66767}}
body{margin:0;background:var(--s);color:var(--t);font-family:Inter,-apple-system,Segoe UI,Helvetica,Arial,sans-serif}
.wrap{max-width:1240px;margin:0 auto;padding:24px 20px 40px}h1{font-size:22px;margin:0 0 4px}p.sub{margin:0 0 18px;color:var(--m);font-size:13px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin-bottom:18px}.kpi{background:var(--c);border-radius:10px;padding:14px 16px}
.kpi .l{font-size:12px;color:var(--t2)}.kpi .v{font-size:28px;font-weight:650;margin:4px 0}.kpi .d{font-size:12.5px}.kpi .n{font-size:11px;color:var(--m);margin-top:2px}.up{color:var(--ok)}.down{color:var(--bad)}
.grid{display:grid;gap:14px}.card{background:var(--s);border:1px solid var(--g);border-radius:10px;padding:6px}.foot{margin-top:16px;font-size:11px;color:var(--m)}"""

def tool_make_dashboard(s: Session, a: dict):
    tiles = []
    for t in a.get("tiles", []):
        rid = t["result_id"]
        if rid not in s.results: raise ToolError(f"Unknown result_id {rid}")
        df = s.results[rid]; col = t["column"]
        if col not in df.columns: raise ToolError(f"Column {col} not in {rid}. Columns: {list(df.columns)}")
        row = int(t.get("row", 0)); v = df[col].iloc[row]; d = df[t["delta_column"]].iloc[row] if t.get("delta_column") else None
        fmt = t.get("fmt") or ("pct" if (0 <= abs(float(v)) <= 3 and re.search(r"(pct|share|var|sf|rate|pace)", col, re.I)) else "int")
        tiles.append({"label": t["label"], "value": _fmt(v, fmt), "raw": float(v) if v is not None else None, "delta": _fmt(d, t.get("delta_fmt") or ("pp" if fmt == "pct" else fmt)) if d is not None else None,
                      "dir": ("up" if float(d) > 0 else "down") if d is not None and float(d) != 0 else "", "good_when": t.get("good_when", "up"), "note": t.get("note", "")})
    charts = []
    for cid in a["chart_ids"]:
        if cid not in s.charts: raise ToolError(f"Unknown chart_id {cid}. Known: {list(s.charts)}")
        charts.append(s.charts[cid])
    did = s.new_id("d"); s.dashboards[did] = {"title": a["title"], "subtitle": a.get("subtitle", ""), "tiles": tiles, "charts": [c.id for c in charts], "columns": int(a.get("columns", 2))}
    return {"dashboard_id": did, "status": "dashboard created and shown to the analyst", "tiles": [{"label": t["label"], "value": t["value"], "delta": t["delta"]} for t in tiles], "charts": [c.id for c in charts]}

def dashboard_html(s: Session, did: str) -> str:
    d = s.dashboards[did]; parts = []
    for i, cid in enumerate(d["charts"]):
        fig = s.charts[cid].fig
        parts.append(f"<div class='card'>{fig.to_html(include_plotlyjs=True if i == 0 else False, full_html=False, config={'displaylogo': False, 'responsive': True})}</div>")
    kp = "".join(f"<div class='kpi'><div class='l'>{html.escape(t['label'])}</div><div class='v'>{t['value']}</div>" +
                 (f"<div class='d {'up' if (t['dir']=='up')==(t['good_when']=='up') else 'down'}'>{'▲' if t['dir']=='up' else '▼'} {t['delta']}</div>" if t['delta'] and t['dir'] else (f"<div class='d'>{t['delta']}</div>" if t['delta'] else "")) +
                 (f"<div class='n'>{html.escape(t['note'])}</div>" if t['note'] else "") + "</div>" for t in d["tiles"])
    return (f"<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>{html.escape(d['title'])}</title><style>{DASH_CSS}</style></head><body><div class='wrap'>"
            f"<h1>{html.escape(d['title'])}</h1><p class='sub'>{html.escape(d['subtitle'])}</p><div class='kpis'>{kp}</div><div class='grid' style='grid-template-columns:repeat({d['columns']},minmax(0,1fr))'>{''.join(parts)}</div>"
            f"<div class='foot'>Synthetic data · snapshot {s.human_date()} · generated by Alfred</div></div></body></html>")

def tool_export_file(s: Session, a: dict):
    kind, i = a["kind"], a["id"]; out = s.out
    if kind.startswith("chart"):
        if i not in s.charts: raise ToolError(f"Unknown chart_id {i}. Known: {list(s.charts)}")
        fig = s.charts[i].fig
        p = fig_to_png(fig, out / f"{i}.png") if kind == "chart_png" else fig_to_html(fig, out / f"{i}.html")
    elif kind == "dashboard_html":
        if i not in s.dashboards: raise ToolError(f"Unknown dashboard_id {i}. Known: {list(s.dashboards)}")
        p = str(out / f"{i}.html"); open(p, "w", encoding="utf-8").write(dashboard_html(s, i))
    else:
        if i not in s.results: raise ToolError(f"Unknown result_id {i}. Known: {list(s.results)}")
        ext = "xlsx" if kind == "table_xlsx" else "csv"; p = df_to_file(s.results[i], out / f"{i}.{ext}", ext)
    s.files.append(p); return {"file": p, "status": "saved and offered to the analyst"}

IMPL = {"run_sql": tool_run_sql, "search_knowledge": tool_search_knowledge, "get_result": tool_get_result, "make_chart": tool_make_chart, "make_dashboard": tool_make_dashboard, "export_file": tool_export_file}

def execute(s: Session, name: str, args: dict) -> tuple[str, bool]:
    """Run a tool; return (json_text, is_error)."""
    try:
        if name not in IMPL: raise ToolError(f"Unknown tool {name}")
        return json.dumps(IMPL[name](s, args), default=str), False
    except (SQLError, ToolError, ChartError) as e:
        return f"ERROR: {e}", True
    except Exception as e:
        return f"ERROR ({type(e).__name__}): {str(e)[:300]}", True
