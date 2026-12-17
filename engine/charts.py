"""Chart builder: one declarative spec -> a styled, interactive Plotly figure.
Design rules (from the dataviz method): one y-axis per plot (no dual axes - use `panels`), fixed categorical hue order,
color follows the entity not its rank, thin marks, recessive grid, legend for >=2 series plus direct end-labels for <=4,
sequential = one hue light->dark, diverging = blue<->red with gray midpoint, titles that state the finding."""
import re, math, datetime as dt
import numpy as np, pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

THEMES = {
 "light": dict(surface="#fcfcfb", text="#0b0b0b", text2="#52514e", muted="#8d8c86", grid="#e7e6e2", mid="#f0efec",
               cat=["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"],
               seq=["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"], good="#0ca30c", bad="#d03b3b", ly="#8d8c86"),
 "dark":  dict(surface="#1a1a19", text="#f0efec", text2="#c3c2b7", muted="#8f8e86", grid="#33332f", mid="#383835",
               cat=["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#0ca30c", "#9085e9", "#e66767"],
               seq=["#0d366b", "#184f95", "#256abf", "#3987e5", "#6da7ec", "#9ec5f4", "#cde2fb"], good="#0ca30c", bad="#d03b3b", ly="#8f8e86"),
}
FONT = "Inter, -apple-system, Segoe UI, Helvetica, Arial, sans-serif"
LY_RE = re.compile(r"^(ly|last year|stly|prior year|py)\b", re.I)
TY_RE = re.compile(r"^(ty|this year|current|booked|now)\b", re.I)
PCT_RE = re.compile(r"(pct|percent|share|var|sf\b|bsf|load|rate|growth|gap|vs_ly|pace)", re.I)
USD_RE = re.compile(r"(usd|revenue|rev\b|fare|bid|price|cost)", re.I)
DIV_RE = re.compile(r"(var|pace|delta|diff|gap|change|growth|vs_)", re.I)
DASH = {"ly": "dash"}

class ChartError(Exception): pass

class ColorBook:
    """Entity -> color slot, stable across a session; no two entities in the SAME chart share a slot."""
    def __init__(self): self.map = {}; self.current = {}
    def begin(self): self.current = {}
    def get(self, name, theme):
        n = str(name)
        if LY_RE.match(n): return theme["ly"]
        if n == "Other": return theme["muted"]
        if TY_RE.match(n): self.current[n] = 0; return theme["cat"][0]
        if n in self.current: return theme["cat"][self.current[n]]
        taken = set(self.current.values()) | {0}
        pref = self.map.get(n)
        if pref is None or pref in taken:
            free = [i for i in range(1, 7) if i not in taken] + ([7] if 7 not in taken else [])
            slot = free[0] if free else 7
            if pref is None: self.map[n] = slot
        else: slot = pref
        self.current[n] = slot
        return theme["cat"][slot]

def _fmt_for(col, series, override=None):
    if override: return override
    s = pd.to_numeric(series, errors="coerce").dropna()
    if s.empty: return "num"
    mx = s.abs().max()
    if PCT_RE.search(col) and mx <= 3: return "pct"
    if USD_RE.search(col): return "usd"
    if (s % 1 == 0).all(): return "int"
    return "num1"

def _tick(fmt):
    return {"pct": ".0%", "usd": "$,.0f", "int": ",.0f", "num1": ",.1f", "num2": ",.2f", "num": ",.2f"}.get(fmt, ",.2f")
def _hover(fmt):
    return {"pct": "%{y:.1%}", "usd": "$%{y:,.0f}", "int": "%{y:,.0f}", "num1": "%{y:,.1f}", "num2": "%{y:,.2f}", "num": "%{y:,.2f}"}.get(fmt, "%{y}")
def _txt(v, fmt):
    if v is None or (isinstance(v, float) and math.isnan(v)): return ""
    return {"pct": f"{v:.1%}", "usd": f"${v:,.0f}", "int": f"{v:,.0f}", "num1": f"{v:,.1f}"}.get(fmt, f"{v:,.2f}")

def _cols(df, names):
    for n in names:
        if n is not None and n not in df.columns:
            raise ChartError(f"Column '{n}' not in result. Available columns: {list(df.columns)}")

def _as_list(v): return [] if v is None else (v if isinstance(v, (list, tuple)) else [v])

def _is_date(s):
    return pd.api.types.is_datetime64_any_dtype(s) or (s.dtype == object and len(s.dropna()) > 0 and all(isinstance(x, (dt.date, dt.datetime, pd.Timestamp)) for x in s.dropna().head(5)))

def _bar_x(x, ct):
    if ct in ("bar", "hbar", "grouped_bar", "stacked_bar") and _is_date(x):
        d = pd.to_datetime(x); return d.dt.strftime("%b %Y" if (d.dt.day == 1).all() else "%d %b")
    return x

def _ordered(d, x):
    """Order rows along the x-axis. Numbers and real dates are sorted. Text labels keep the order the query returned
    (analysts ORDER BY in SQL), unless every label is a full date string, which is sorted as a date. Sorting text
    alphabetically would put 'w/c 04 Jan' before 'w/c 07 Dec'."""
    s = d[x]
    if pd.api.types.is_numeric_dtype(s) or pd.api.types.is_datetime64_any_dtype(s): return d.sort_values(x, kind="stable")
    try:
        parsed = pd.to_datetime(s.astype(str), errors="coerce", format="mixed")
        if parsed.notna().all() and s.astype(str).str.contains(r"\d{4}").all(): return d.assign(_k=parsed.values).sort_values("_k", kind="stable").drop(columns="_k")
    except Exception: pass
    if hasattr(s, "dt"): return d
    import datetime as _dt
    if len(s) and all(isinstance(v, (_dt.date, _dt.datetime)) for v in s): return d.sort_values(x, kind="stable")
    return d

def _series(df, spec):
    """Return list of (name, x, y, fmt) from long (color col) or wide (y list) data."""
    x, ys, color = spec.get("x"), _as_list(spec.get("y")), spec.get("color")
    _cols(df, [x] + ys + [color])
    out = []
    if color:
        if len(ys) != 1: raise ChartError("With 'color', give exactly one 'y' column.")
        y = ys[0]; fmt = _fmt_for(y, df[y], spec.get("y_format"))
        order = list(dict.fromkeys(df[color].tolist()))
        for g in order:
            d = _ordered(df[df[color] == g], x) if not spec.get("keep_order") else df[df[color] == g]
            out.append((str(g), _bar_x(d[x], spec.get('chart_type')), d[y], fmt))
    else:
        if not ys: raise ChartError("Provide 'y'.")
        d = df if spec.get("keep_order") else (_ordered(df, x) if x and not _is_cat_sort(spec) else df)
        for y in ys:
            out.append((spec.get("labels", {}).get(y, y), _bar_x(d[x], spec.get('chart_type')), d[y], _fmt_for(y, d[y], spec.get("y_format"))))
    return out

def _is_cat_sort(spec): return spec.get("sort") in ("asc", "desc")

def _apply_layout(fig, spec, theme, as_of, ntraces, height=None, legend=None):
    t = theme
    title = spec.get("title") or ""
    sub = spec.get("subtitle") or ""
    fig.update_layout(
        template=None, paper_bgcolor=t["surface"], plot_bgcolor=t["surface"], font=dict(family=FONT, size=13, color=t["text2"]),
        title=dict(text=(f"<b>{title}</b>" + (f"<br><span style='font-size:12px;color:{t['muted']}'>{sub}</span>" if sub else "")), x=0.0, xanchor="left", font=dict(size=17, color=t["text"])),
        margin=dict(l=56, r=28, t=96 if sub else 78, b=84), height=height or spec.get("height") or 460,
        hovermode="x unified" if spec.get("chart_type") in ("line", "area", "booking_curve", "panels") else "closest",
        hoverlabel=dict(bgcolor=t["surface"], font=dict(color=t["text"], size=12), bordercolor=t["grid"]),
        showlegend=(ntraces >= 2) if legend is None else legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0, font=dict(color=t["text2"], size=12), bgcolor="rgba(0,0,0,0)"),
        bargap=0.28,
    )
    foot = wrap_note(f"Synthetic data · snapshot {as_of}" + (f" · {spec['footnote']}" if spec.get("footnote") else ""))
    fig.add_annotation(text=foot, xref="paper", yref="paper", x=0, y=-0.22 if spec.get("chart_type") not in ("pie", "donut", "gauge") else -0.08, xanchor="left", align="left", showarrow=False, font=dict(size=10.5, color=t["muted"]))
    return fig

def wrap_note(text, width=110):
    """Break a long footnote into lines so it is never cut off at the chart's right edge."""
    words, lines, cur = str(text).split(" "), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width: lines.append(cur); cur = w
        else: cur = f"{cur} {w}".strip()
    if cur: lines.append(cur)
    return "<br>".join(lines)

def _axes(fig, spec, theme, fmt=None, rows=None):
    t = theme
    kw_x = dict(showgrid=False, zeroline=False, linecolor=t["grid"], tickfont=dict(color=t["text2"]), title=dict(text=spec.get("x_title") or "", font=dict(color=t["text2"], size=12)))
    kw_y = dict(showgrid=True, gridcolor=t["grid"], gridwidth=1, zeroline=True, zerolinecolor=t["grid"], linecolor="rgba(0,0,0,0)", tickfont=dict(color=t["text2"]),
                tickformat=_tick(fmt) if fmt else None, title=dict(text=spec.get("y_title") or "", font=dict(color=t["text2"], size=12)))
    if rows: fig.update_xaxes(**kw_x, row=rows[0], col=rows[1]); fig.update_yaxes(**kw_y, row=rows[0], col=rows[1])
    else: fig.update_xaxes(**kw_x); fig.update_yaxes(**kw_y)

def _end_labels(fig, traces, theme, fmt, max_series=4, height=460):
    if len(traces) > max_series: return
    last = []
    for name, x, y, color in traces:
        yy = [v for v in y if v is not None and not (isinstance(v, float) and math.isnan(v))]
        if len(yy): last.append([name, list(x)[-1], float(yy[-1])])
    if not last: return
    allv = [float(v) for _, _, y, _ in traces for v in y if v is not None and not (isinstance(v, float) and math.isnan(v))]
    rng = (max(allv) - min(allv)) or 1.0; plot_px = max(height - 150, 200)
    last.sort(key=lambda r: r[2]); shifts = [0] * len(last)
    for i in range(1, len(last)):                                   # push apart labels closer than 15px
        gap = (last[i][2] - last[i - 1][2]) / rng * plot_px
        if gap < 15:
            d = (15 - gap) / 2; shifts[i] += d; shifts[i - 1] -= d
    for (name, x, y), sh in zip(last, shifts):
        fig.add_annotation(x=x, y=y, text=f" {name}", showarrow=False, xanchor="left", yshift=sh, font=dict(size=11, color=theme["text2"]))
    fig.update_layout(margin=dict(r=96))

def _ref_line(fig, spec, theme):
    rl = spec.get("ref_line")
    if rl is None: return
    if not isinstance(rl, dict): rl = {"y": rl}
    fig.add_hline(y=rl["y"], line=dict(color=theme["muted"], width=1.5, dash="dot"), annotation_text=rl.get("label", ""), annotation_font=dict(size=11, color=theme["text2"]), annotation_position="top left")

def _annotate(fig, spec, theme):
    for a in spec.get("annotations", []) or []:
        fig.add_annotation(x=a.get("x"), y=a.get("y"), text=a.get("text", ""), showarrow=True, arrowhead=0, ax=0, ay=-34, font=dict(size=11, color=theme["text"]),
                           bgcolor=theme["surface"], bordercolor=theme["grid"], arrowcolor=theme["muted"])

# ------------------------------------------------------------------ builders
def build_xy(df, spec, theme, colors):
    ct = spec["chart_type"]; sers = _series(df, spec)
    fmt = sers[0][3]; fig = go.Figure(); traces = []
    horizontal = ct == "hbar"
    sort = spec.get("sort"); top_n = spec.get("top_n")
    if ct in ("bar", "hbar", "grouped_bar", "stacked_bar") and (sort or top_n):
        base = sers[0]; tot = pd.DataFrame({"x": base[1].values, "y": base[2].values})
        if len(sers) > 1: tot["y"] = sum(pd.to_numeric(s[2], errors="coerce").fillna(0).values if len(s[2]) == len(tot) else 0 for s in sers)
        asc = sort == "asc"; keep = tot.sort_values("y", ascending=asc).head(top_n or len(tot))["x"].tolist() if (sort or top_n) else tot["x"].tolist()
        sers = [(n, x[x.isin(keep)], y[x.isin(keep)], f) for n, x, y, f in sers]
        # order by the sort
        order = {k: i for i, k in enumerate(keep)}
        sers = [(n, x.iloc[np.argsort([order[v] for v in x])], y.iloc[np.argsort([order[v] for v in x])], f) for n, x, y, f in sers]
    hl = set(_as_list(spec.get("highlight")))
    for name, x, y, f in sers:
        c = theme['cat'][0] if (len(sers) == 1 and not LY_RE.match(name)) else colors.get(name, theme); is_ly = bool(LY_RE.match(name))
        xs, ys = list(x), list(y)
        if ct in ("line", "booking_curve"):
            fig.add_trace(go.Scatter(x=xs, y=ys, name=name, mode="lines+markers" if len(xs) <= 24 else "lines", line=dict(color=c, width=2, dash="dash" if is_ly else "solid"),
                                     marker=dict(size=7, color=c, line=dict(color=theme["surface"], width=2)), hovertemplate=f"{name}: {_hover(f)}<extra></extra>"))
        elif ct == "area":
            fig.add_trace(go.Scatter(x=xs, y=ys, name=name, mode="lines", stackgroup="one" if len(sers) > 1 else None, line=dict(color=c, width=2),
                                     fillcolor=_alpha(c, 0.28), hovertemplate=f"{name}: {_hover(f)}<extra></extra>"))
        else:
            single = len(sers) == 1
            colr = c
            if single and hl: colr = [theme["cat"][0] if v in hl else _alpha(theme["cat"][0], 0.35) for v in xs]
            txt = [_txt(v, f) for v in ys] if (single and len(xs) <= 14) else None
            if horizontal:
                fig.add_trace(go.Bar(y=xs, x=ys, name=name, orientation="h", marker=dict(color=colr, line=dict(color=theme["surface"], width=2 if ct == "stacked_bar" else 0)), text=txt, textposition="outside", cliponaxis=False,
                                     textfont=dict(color=theme["text2"], size=11), hovertemplate=f"%{{y}}: {_hover(f).replace('%{y','%{x')}<extra></extra>"))
            else:
                fig.add_trace(go.Bar(x=xs, y=ys, name=name, marker=dict(color=colr, line=dict(color=theme["surface"], width=2 if ct == "stacked_bar" else 0)), text=txt, textposition="outside", cliponaxis=False,
                                     textfont=dict(color=theme["text2"], size=11), hovertemplate=f"{name}: {_hover(f)}<extra></extra>"))
        traces.append((name, xs, ys, c))
    if ct == "stacked_bar": fig.update_layout(barmode="stack")
    elif ct == "grouped_bar": fig.update_layout(barmode="group", bargroupgap=0.08)
    elif ct == "bar" and len(sers) > 1: fig.update_layout(barmode="group", bargroupgap=0.08)
    _apply_layout(fig, spec, theme, spec["_as_of"], len(sers)); _axes(fig, spec, theme, fmt)
    if horizontal:
        fig.update_yaxes(autorange="reversed", showgrid=False); fig.update_xaxes(showgrid=True, gridcolor=theme["grid"], tickformat=_tick(fmt)); fig.update_layout(margin=dict(l=110))
    if ct == "booking_curve": fig.update_xaxes(autorange="reversed", title_text=spec.get("x_title") or "Days before departure")
    if ct in ("line", "booking_curve", "area") and spec.get("end_labels", True) and len(sers) <= 4 and len(sers) >= 2: _end_labels(fig, traces, theme, fmt, height=spec.get('height') or 460)
    _ref_line(fig, spec, theme); _annotate(fig, spec, theme)
    return fig

def _alpha(hexc, a):
    h = hexc.lstrip("#"); r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16); return f"rgba({r},{g},{b},{a})"

def build_scatter(df, spec, theme, colors):
    x, y, size, color, label = spec.get("x"), _as_list(spec.get("y"))[0] if spec.get("y") else None, spec.get("size"), spec.get("color"), spec.get("label")
    _cols(df, [x, y, size, color, label]); fx, fy = _fmt_for(x, df[x]), _fmt_for(y, df[y]); fig = go.Figure()
    groups = list(dict.fromkeys(df[color].tolist())) if color else [None]
    if color and len(groups) > 3: groups = groups[:3] + ["Other"]; df = df.assign(**{color: df[color].where(df[color].isin(groups[:3]), "Other")})
    for g in groups:
        d = df if g is None else df[df[color] == g]
        cc = theme["cat"][0] if g is None else colors.get(g, theme)
        sz = 11 if not size else (d[size] / d[size].max() * 38 + 8)
        fig.add_trace(go.Scatter(x=d[x], y=d[y], mode="markers+text" if label and len(d) <= 30 else "markers", name=str(g) if g is not None else y, text=d[label] if label else None, textposition="top center",
                                 textfont=dict(size=10, color=theme["text2"]), marker=dict(size=sz, color=_alpha(cc, 0.8), line=dict(color=theme["surface"], width=2)),
                                 hovertemplate=(("%{text}<br>" if label else "") + f"{x}: %{{x:,.3g}}<br>{y}: %{{y:,.3g}}<extra></extra>")))
    if spec.get("trendline") and len(df) > 2:
        m, b = np.polyfit(df[x].astype(float), df[y].astype(float), 1); xs = np.linspace(df[x].min(), df[x].max(), 20)
        fig.add_trace(go.Scatter(x=xs, y=m * xs + b, mode="lines", name="Trend", line=dict(color=theme["muted"], width=1.5, dash="dot"), hoverinfo="skip"))
    _apply_layout(fig, spec, theme, spec["_as_of"], len(groups)); _axes(fig, spec, theme, fy)
    fig.update_xaxes(tickformat=_tick(fx), showgrid=True, gridcolor=theme["grid"]); return fig

def build_heatmap(df, spec, theme, colors, calendar=False):
    if calendar:
        dcol, z = spec["x"], spec["z"] if spec.get("z") else _as_list(spec["y"])[0]; _cols(df, [dcol, z])
        d = df[[dcol, z]].copy(); d[dcol] = pd.to_datetime(d[dcol]); d["wk"] = d[dcol].dt.to_period("W-SUN").dt.start_time; d["dow"] = d[dcol].dt.dayofweek
        piv = d.pivot_table(index="dow", columns="wk", values=z, aggfunc="sum").reindex(range(7))
        xs, ys, zz = [str(c.date()) for c in piv.columns], ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], piv.values
        xlab = ""
    else:
        x, y, z = spec["x"], spec["y"] if isinstance(spec["y"], str) else _as_list(spec["y"])[0], spec["z"]; _cols(df, [x, y, z])
        piv = df.pivot_table(index=y, columns=x, values=z, aggfunc="sum" if spec.get("agg", "sum") == "sum" else "mean")
        if spec.get("y_order"): piv = piv.reindex([v for v in spec["y_order"] if v in piv.index])
        xs, ys, zz = [str(c)[:10] for c in piv.columns], [str(i) for i in piv.index], piv.values; xlab = spec.get("x_title") or ""
    zname = spec.get("z") or "value"; fmt = _fmt_for(zname, pd.Series(np.ravel(zz)), spec.get("z_format") or spec.get("y_format"))
    div = spec.get("diverging", bool(DIV_RE.search(zname)) and np.nanmin(zz) < 0 < np.nanmax(zz))
    if div:
        m = np.nanmax(np.abs(zz)); cs = [[0, theme["cat"][7] if False else "#c8473f"], [0.5, theme["mid"]], [1, theme["cat"][0]]]; kw = dict(zmin=-m, zmax=m)
        cs = [[0, "#b3392f"], [0.25, "#ec9a8f"], [0.5, theme["mid"]], [0.75, "#8fb9ee"], [1, "#256abf"]]
    else:
        cs = [[i / (len(theme["seq"]) - 1), c] for i, c in enumerate(theme["seq"])]; kw = {}
    show_text = zz.size <= 320
    text = np.vectorize(lambda v: "" if (v is None or (isinstance(v, float) and math.isnan(v))) else _txt(v, fmt))(zz) if show_text else None
    fig = go.Figure(go.Heatmap(z=zz, x=xs, y=ys, colorscale=cs, xgap=2, ygap=2, text=text, texttemplate="%{text}" if show_text else None, textfont=dict(size=10),
                               colorbar=dict(thickness=10, tickformat=_tick(fmt), outlinewidth=0, tickfont=dict(color=theme["text2"], size=11)), hovertemplate="%{y} · %{x}<br>%{z:,.3g}<extra></extra>", **kw))
    _apply_layout(fig, spec, theme, spec["_as_of"], 1, legend=False, height=spec.get("height") or max(420, 90 + 28 * len(ys)))
    _axes(fig, spec, theme); fig.update_yaxes(autorange="reversed", showgrid=False, zeroline=False); fig.update_xaxes(title_text=xlab, side="bottom", tickangle=-45 if len(xs) > 12 else 0); fig.update_layout(margin=dict(b=100))
    return fig

def build_pie(df, spec, theme, colors, donut=False):
    x, y = spec["x"], _as_list(spec["y"])[0]; _cols(df, [x, y]); d = df[[x, y]].groupby(x, sort=False)[y].sum().sort_values(ascending=False)
    if len(d) > 6: d = pd.concat([d.head(5), pd.Series({"Other": d.iloc[5:].sum()})])
    fig = go.Figure(go.Pie(labels=d.index.astype(str), values=d.values, hole=0.55 if donut else 0, sort=False, direction="clockwise",
                           marker=dict(colors=[colors.get(n, theme) for n in d.index.astype(str)], line=dict(color=theme["surface"], width=2)),
                           textinfo="label+percent", textposition="outside", textfont=dict(size=12, color=theme["text2"]), hovertemplate="%{label}: %{value:,.0f} (%{percent})<extra></extra>"))
    _apply_layout(fig, spec, theme, spec["_as_of"], 1, legend=False, height=spec.get("height") or 440); return fig

def build_treemap(df, spec, theme, colors):
    path, val = _as_list(spec.get("path") or spec["x"]), _as_list(spec["y"])[0]; _cols(df, path + [val]); d = df[df[val] > 0]
    fig = go.Figure(go.Treemap(labels=None, ids=None, parents=None))
    import plotly.express as px
    fig = px.treemap(d, path=path, values=val, color_discrete_sequence=theme["cat"])
    fig.update_traces(marker=dict(line=dict(color=theme["surface"], width=2)), textfont=dict(size=13), hovertemplate="%{label}<br>%{value:,.0f}<extra></extra>", root_color=theme["surface"])
    _apply_layout(fig, spec, theme, spec["_as_of"], 1, legend=False, height=spec.get("height") or 480); return fig

def build_waterfall(df, spec, theme, colors):
    x, y = spec["x"], _as_list(spec["y"])[0]; _cols(df, [x, y]); d = df if spec.get("keep_order", True) else df.sort_values(y)
    fmt = _fmt_for(y, d[y], spec.get("y_format")); measure = spec.get("measure_col"); meas = d[measure].tolist() if measure else ["relative"] * len(d)
    xs, ys = d[x].astype(str).tolist(), d[y].tolist()
    if spec.get("total_label"): xs.append(spec["total_label"]); ys.append(0); meas.append("total")
    tot = sum(v for v, m in zip(ys, meas) if m == "relative")
    fig = go.Figure(go.Waterfall(x=xs, y=ys, measure=meas, connector=dict(line=dict(color=theme["grid"], width=1)),
                                 increasing=dict(marker=dict(color=theme["cat"][0])), decreasing=dict(marker=dict(color="#c8473f")), totals=dict(marker=dict(color=theme["muted"])),
                                 text=[(_txt(v, fmt) if m == "relative" else _txt(tot, fmt)) for v, m in zip(ys, meas)], textposition="outside", textfont=dict(size=11, color=theme["text2"]), cliponaxis=False))
    _apply_layout(fig, spec, theme, spec["_as_of"], 1, legend=False); _axes(fig, spec, theme, fmt); return fig

def build_funnel(df, spec, theme, colors):
    x, y = spec["x"], _as_list(spec["y"])[0]; _cols(df, [x, y]); n = len(df)
    ramp = [theme["seq"][min(len(theme["seq"]) - 1, 1 + int(i * (4 / max(n - 1, 1))))] for i in range(n)] if theme is THEMES["light"] else [theme["seq"][min(len(theme["seq"]) - 1, 2 + int(i * 3 / max(n - 1, 1)))] for i in range(n)]
    ramp = [THEMES["light"]["seq"][1 + int(i * 3 / max(n - 1, 1))] if False else c for i, c in enumerate(ramp)]
    fig = go.Figure(go.Funnel(y=df[x].astype(str), x=df[y], textinfo="value+percent initial", texttemplate="%{value:,.0f}<br>%{percentInitial:.0%}", textfont=dict(size=12), marker=dict(color=ramp, line=dict(color=theme["surface"], width=2)), connector=dict(line=dict(color=theme["grid"]), fillcolor=theme["mid"])))
    _apply_layout(fig, spec, theme, spec["_as_of"], 1, legend=False); fig.update_layout(margin=dict(l=140)); return fig

def build_box(df, spec, theme, colors):
    x, y = spec.get("x"), _as_list(spec["y"])[0]; _cols(df, [x, y]); fig = go.Figure(); fmt = _fmt_for(y, df[y], spec.get("y_format"))
    cats = list(dict.fromkeys(df[x].tolist())) if x else [None]
    for c in cats:
        d = df if c is None else df[df[x] == c]
        fig.add_trace(go.Box(y=d[y], name=str(c) if c is not None else y, marker=dict(color=theme["cat"][0], size=4), line=dict(color=theme["cat"][0], width=1.5), fillcolor=_alpha(theme["cat"][0], 0.2), boxmean=True))
    _apply_layout(fig, spec, theme, spec["_as_of"], 1, legend=False); _axes(fig, spec, theme, fmt); return fig

def build_hist(df, spec, theme, colors):
    x = spec["x"]; _cols(df, [x]); fmt = _fmt_for(x, df[x]); fig = go.Figure(go.Histogram(x=df[x], marker=dict(color=theme["cat"][0], line=dict(color=theme["surface"], width=1)), nbinsx=spec.get("bins", 25)))
    _apply_layout(fig, spec, theme, spec["_as_of"], 1, legend=False); _axes(fig, spec, theme); fig.update_xaxes(tickformat=_tick(fmt)); return fig

def build_gauge(df, spec, theme, colors):
    v = spec.get("value");
    if v is None: _cols(df, [_as_list(spec["y"])[0]]); v = float(df[_as_list(spec["y"])[0]].iloc[0])
    tgt, lo, hi = spec.get("target"), spec.get("min", 0), spec.get("max", 1 if (isinstance(v, (int, float)) and v <= 1.5) else None)
    pct = isinstance(v, (int, float)) and v <= 1.5 and (hi or 1) <= 1.5
    hi = hi or max(v * 1.3, (tgt or 0) * 1.2)
    fig = go.Figure(go.Indicator(mode="gauge+number" + ("+delta" if tgt is not None else ""), value=v, number=dict(valueformat=".1%" if pct else ",.1f", font=dict(color=theme["text"], size=44)),
                                 delta=dict(reference=tgt, valueformat=".1%" if pct else ",.1f", increasing=dict(color=theme["cat"][0]), decreasing=dict(color="#c8473f")) if tgt is not None else None,
                                 gauge=dict(axis=dict(range=[lo, hi], tickformat=".0%" if pct else None, tickfont=dict(color=theme["text2"])), bar=dict(color=theme["cat"][0], thickness=0.35), bgcolor=theme["mid"], borderwidth=0,
                                            threshold=dict(line=dict(color=theme["text"], width=3), thickness=0.8, value=tgt) if tgt is not None else None)))
    _apply_layout(fig, spec, theme, spec["_as_of"], 1, legend=False, height=spec.get("height") or 330); return fig

HUB = (25.2532, 55.3657)
_WORLD = None
def _world():
    global _WORLD
    if _WORLD is None:
        import json, pathlib
        _WORLD = json.loads((pathlib.Path(__file__).parent / "data" / "world_lines.json").read_text())
    return _WORLD

def build_map(df, spec, theme, colors):
    """Offline map: country outlines drawn as lines on a lon/lat plane (no internet / tile server needed)."""
    lat, lon, size, label = spec.get("lat", "lat"), spec.get("lon", "lon"), _as_list(spec.get("y"))[0] if spec.get("y") else spec.get("size"), spec.get("label")
    _cols(df, [lat, lon, size, label]); d = df.dropna(subset=[lat, lon]); fig = go.Figure(); smax = d[size].max() if size else 1
    xs, ys = [], []
    for pl in _world():
        seg = [pl[0]]
        for a, b in zip(pl, pl[1:]):
            if abs(b[0] - a[0]) > 90: xs += [p[0] for p in seg] + [None]; ys += [p[1] for p in seg] + [None]; seg = [b]
            else: seg.append(b)
        xs += [p[0] for p in seg] + [None]; ys += [p[1] for p in seg] + [None]
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=theme["muted"], width=0.6), opacity=0.55, hoverinfo="skip", showlegend=False))
    lons = list(d[lon]) + [HUB[1]]; lats = list(d[lat]) + [HUB[0]]
    x0, x1 = min(lons) - 12, max(lons) + 12; y0, y1 = min(lats) - 10, max(lats) + 10
    if spec.get("flows", True):
        for _, r in d.iterrows():
            t = np.linspace(0, 1, 24); mx, my = (HUB[1] + r[lon]) / 2, (HUB[0] + r[lat]) / 2 + 0.18 * abs(r[lon] - HUB[1]) ** 0.9 / 3
            px = (1 - t) ** 2 * HUB[1] + 2 * (1 - t) * t * mx + t ** 2 * r[lon]; py = (1 - t) ** 2 * HUB[0] + 2 * (1 - t) * t * my + t ** 2 * r[lat]
            w = 0.8 + 5 * (r[size] / smax) if size else 1.2
            fig.add_trace(go.Scatter(x=px, y=py, mode="lines", line=dict(width=w, color=_alpha(theme["cat"][0], 0.4)), hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scatter(x=d[lon], y=d[lat], text=d[label] if label else None, mode="markers+text" if len(d) <= 25 else "markers", textposition="top center", textfont=dict(size=10, color=theme["text2"]),
                             marker=dict(size=(d[size] / smax * 26 + 7) if size else 9, color=theme["cat"][0], line=dict(color=theme["surface"], width=2)), customdata=d[size] if size else None,
                             hovertemplate="%{text}<br>%{customdata:,.0f}<extra></extra>", showlegend=False))
    fig.add_trace(go.Scatter(x=[HUB[1]], y=[HUB[0]], text=["DXB"], mode="markers+text", textposition="bottom center", textfont=dict(size=11, color=theme["text"]),
                             marker=dict(size=12, color=theme["cat"][1], line=dict(color=theme["surface"], width=2)), showlegend=False, hoverinfo="skip"))
    _apply_layout(fig, spec, theme, spec["_as_of"], 1, legend=False, height=spec.get("height") or 520)
    fig.update_xaxes(range=[x0, x1], visible=False); fig.update_yaxes(range=[y0, y1], visible=False, scaleanchor="x", scaleratio=1)
    fig.update_layout(margin=dict(l=10, r=10, t=90, b=50)); return fig

def build_sankey(df, spec, theme, colors):
    s, t, v = spec["source"], spec["target"], spec.get("value") or _as_list(spec["y"])[0]; _cols(df, [s, t, v])
    nodes = list(dict.fromkeys(df[s].astype(str).tolist() + df[t].astype(str).tolist())); idx = {n: i for i, n in enumerate(nodes)}
    fig = go.Figure(go.Sankey(node=dict(label=nodes, pad=14, thickness=14, color=[colors.get(n, theme) for n in nodes], line=dict(color=theme["surface"], width=1)),
                              link=dict(source=[idx[a] for a in df[s].astype(str)], target=[idx[a] for a in df[t].astype(str)], value=df[v].tolist(), color=_alpha(theme["muted"], 0.3))))
    _apply_layout(fig, spec, theme, spec["_as_of"], 1, legend=False); return fig

def build_small_multiples(df, spec, theme, colors):
    facet, x = spec["facet"], spec["x"]; ys = _as_list(spec["y"]); _cols(df, [facet, x] + ys + [spec.get("color")])
    cats = list(dict.fromkeys(df[facet].tolist()))[: spec.get("max_facets", 12)]; ncol = spec.get("cols", 3 if len(cats) > 4 else min(len(cats), 4)); nrow = math.ceil(len(cats) / ncol)
    fig = make_subplots(rows=nrow, cols=ncol, subplot_titles=[str(c) for c in cats], shared_yaxes=spec.get("shared_y", True), horizontal_spacing=0.05, vertical_spacing=min(0.14, 0.5 / max(nrow, 1)))
    fmt = _fmt_for(ys[0], df[ys[0]], spec.get("y_format")); seen = set(); kind = spec.get("panel_type", "line")
    for i, c in enumerate(cats):
        r, k = i // ncol + 1, i % ncol + 1; d = _ordered(df[df[facet] == c], x); series = [(g, dd) for g, dd in d.groupby(spec["color"], sort=False)] if spec.get("color") else [(y, d) for y in ys]
        for g, dd in series:
            name = str(g); col = colors.get(name, theme); ycol = ys[0] if spec.get("color") else name
            if kind == "bar": tr = go.Bar(x=dd[x], y=dd[ycol], name=name, marker=dict(color=col), showlegend=name not in seen, legendgroup=name)
            else: tr = go.Scatter(x=dd[x], y=dd[ycol], name=name, mode="lines", line=dict(color=col, width=2, dash="dash" if LY_RE.match(name) else "solid"), showlegend=name not in seen, legendgroup=name)
            fig.add_trace(tr, row=r, col=k); seen.add(name)
        _axes(fig, spec, theme, fmt, rows=(r, k))
    fig.update_annotations(font=dict(size=12, color=theme["text2"]))
    _apply_layout(fig, spec, theme, spec["_as_of"], len(seen), height=spec.get("height") or (200 + 210 * nrow)); fig.update_layout(hovermode="x unified"); return fig

def build_panels(df, spec, theme, colors):
    """Stacked panels sharing one x-axis: the honest replacement for a dual-axis chart."""
    x = spec["x"]; panels = spec["panels"]; _cols(df, [x]); d = _ordered(df, x)
    fig = make_subplots(rows=len(panels), cols=1, shared_xaxes=True, vertical_spacing=0.09, subplot_titles=[p.get("title", "") for p in panels]); seen = set()
    for i, p in enumerate(panels, 1):
        ys = _as_list(p["y"]); _cols(d, ys); fmt = _fmt_for(ys[0], d[ys[0]], p.get("y_format"))
        for y in ys:
            name = p.get("labels", {}).get(y, y); col = theme['cat'][0] if (len(ys) == 1 and not LY_RE.match(name) and i == 1) else (theme['cat'][min(i, 7)] if len(ys) == 1 else colors.get(name, theme)); typ = p.get("type", "line")
            tr = go.Bar(x=d[x], y=d[y], name=name, marker=dict(color=col), showlegend=len(ys) > 1 and name not in seen) if typ == "bar" else \
                 go.Scatter(x=d[x], y=d[y], name=name, mode="lines+markers" if len(d) <= 24 else "lines", line=dict(color=col, width=2, dash="dash" if LY_RE.match(name) else "solid"), marker=dict(size=6, line=dict(color=theme["surface"], width=1.5)), showlegend=len(ys) > 1 and name not in seen)
            fig.add_trace(tr, row=i, col=1); seen.add(name)
        fig.update_yaxes(tickformat=_tick(fmt), showgrid=True, gridcolor=theme["grid"], zeroline=False, tickfont=dict(color=theme["text2"]), row=i, col=1)
    fig.update_xaxes(showgrid=False, linecolor=theme["grid"], tickfont=dict(color=theme["text2"]))
    fig.update_annotations(font=dict(size=12, color=theme["text2"]), xanchor="left", x=0)
    _apply_layout(fig, spec, theme, spec["_as_of"], len(seen), height=spec.get("height") or (150 + 230 * len(panels))); fig.update_layout(hovermode="x unified"); return fig

SUPPORTED = ["line", "area", "bar", "hbar", "grouped_bar", "stacked_bar", "booking_curve", "scatter", "bubble", "heatmap", "calendar_heatmap", "pie", "donut", "treemap", "waterfall", "funnel", "box", "histogram", "gauge", "map", "sankey", "small_multiples", "panels"]

def build_figure(df: pd.DataFrame, spec: dict, as_of: str, colors: ColorBook, theme_name="light") -> go.Figure:
    ct = spec.get("chart_type")
    if ct == "dual_axis": ct = "panels"; spec = {**spec, "chart_type": "panels", "panels": [{"y": spec["y"] if isinstance(spec["y"], str) else spec["y"][0]}, {"y": spec["y2"]}]}
    if ct not in SUPPORTED: raise ChartError(f"Unknown chart_type '{ct}'. Supported: {SUPPORTED}")
    theme = THEMES.get(theme_name, THEMES["light"]); spec = {**spec, "chart_type": ct, "_as_of": as_of}; colors.begin()
    if ct in ("line", "area", "bar", "hbar", "grouped_bar", "stacked_bar", "booking_curve"): return build_xy(df, spec, theme, colors)
    if ct in ("scatter", "bubble"): return build_scatter(df, spec, theme, colors)
    if ct == "heatmap": return build_heatmap(df, spec, theme, colors)
    if ct == "calendar_heatmap": return build_heatmap(df, spec, theme, colors, calendar=True)
    if ct == "pie": return build_pie(df, spec, theme, colors)
    if ct == "donut": return build_pie(df, spec, theme, colors, donut=True)
    return {"treemap": build_treemap, "waterfall": build_waterfall, "funnel": build_funnel, "box": build_box, "histogram": build_hist, "gauge": build_gauge,
            "map": build_map, "sankey": build_sankey, "small_multiples": build_small_multiples, "panels": build_panels}[ct](df, spec, theme, colors)
