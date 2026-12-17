"""Safe, read-only SQL runner over the Alfred DuckDB database."""
import os, re, threading, datetime as dt, decimal
import duckdb, pandas as pd, numpy as np
from .config import DB_PATH, SQL_TIMEOUT_S, SQL_MAX_ROWS, PREVIEW_ROWS, PREVIEW_CHARS

FORBIDDEN = re.compile(r"\b(read_csv|read_csv_auto|read_parquet|read_json|read_json_auto|read_text|read_blob|glob|attach|detach|copy|pragma|install|load|export|import|create|drop|alter|insert|update|delete|call|set|checkpoint|vacuum|truncate|replace)\b", re.I)

class SQLError(Exception): pass

def _strip_literals(sql: str) -> str:
    return re.sub(r"'(?:[^']|'')*'", "''", sql)

def validate(sql: str) -> str:
    s = sql.strip().rstrip(";").strip()
    if not s: raise SQLError("Empty query.")
    body = _strip_literals(re.sub(r"--[^\n]*|/\*.*?\*/", " ", s, flags=re.S))
    if ";" in body: raise SQLError("Only one statement per call.")
    if not re.match(r"^\s*(select|with)\b", body, re.I): raise SQLError("Only SELECT / WITH queries are allowed.")
    m = FORBIDDEN.search(body)
    if m: raise SQLError(f"Keyword not allowed: {m.group(0)}. Alfred is read-only.")
    return s

def _clean(v):
    if v is None or (isinstance(v, float) and np.isnan(v)): return None
    if isinstance(v, (pd.Timestamp, dt.datetime, dt.date)): return str(v)[:10]
    if isinstance(v, decimal.Decimal): v = float(v)
    if isinstance(v, (np.integer,)): return int(v)
    if isinstance(v, (np.floating, float)):
        f = float(v); return round(f, 4) if abs(f) < 100 else round(f, 1)
    return v

def hint_for(err: str) -> str:
    e = err.lower()
    if "ambiguous reference" in e: return "Qualify the column with a table alias (e.g. d.route, o.origin)."
    if "does not have a column" in e or "not found in from clause" in e or "referenced column" in e: return "Check the column name in the data dictionary; many tables share leg_id/dep_date. Use the analyst views (v_flight_summary, v_pickup, v_pos_pace ...) where possible."
    if "table with name" in e: return "Table/view not found. Available: see the data dictionary (dim_*, v_*, bkg_*, snap_*, forecast, flown_cabin ...)."
    if "conversion error" in e or "cast" in e: return "Cast types explicitly (e.g. dep_date::DATE, SUM(x)*1.0)."
    return ""

class SQLRunner:
    def __init__(self, db_path=DB_PATH):
        # cap DuckDB's memory (default is 80% of RAM) so one bad query cannot freeze the laptop
        self.con = duckdb.connect(str(db_path), read_only=True)
        try: self.con.execute(f"SET memory_limit = '{os.environ.get('ALFRED_DB_MEMORY', '2GB')}'")   # instance-wide; a config= arg would clash with other connects
        except Exception: pass
        self.as_of = self.con.execute("select as_of_date from meta").fetchall()[0][0]

    def run(self, sql: str):
        s = validate(sql)
        cur = self.con.cursor()
        timer = threading.Timer(SQL_TIMEOUT_S, cur.interrupt); timer.start()
        try:
            df = cur.sql(s).limit(SQL_MAX_ROWS + 1).df()          # limit inside DuckDB: never materialise millions of rows in pandas
        except duckdb.InterruptException:
            raise SQLError(f"Query timed out after {SQL_TIMEOUT_S}s. Filter dates/routes earlier or aggregate before joining.")
        except Exception as e:
            msg = str(e).split("\n")[0][:300]
            h = hint_for(str(e)); raise SQLError(msg + (f"  HINT: {h}" if h else ""))
        finally:
            timer.cancel(); cur.close()
        truncated = len(df) > SQL_MAX_ROWS
        if truncated: df = df.head(SQL_MAX_ROWS)
        return df, truncated

def summarize(df: pd.DataFrame, rid: str, truncated=False, preview=PREVIEW_ROWS) -> dict:
    cols = list(df.columns)
    rows = [{c: _clean(v) for c, v in r.items()} for r in df.head(preview).to_dict("records")]
    out = {"result_id": rid, "rows": int(len(df)), "columns": cols, "preview": rows}
    if truncated: out["warning"] = f"Result truncated to {SQL_MAX_ROWS} rows."
    num = df.select_dtypes("number")
    if len(df) > preview and not num.empty:
        out["numeric_summary"] = {c: {"min": _clean(num[c].min()), "max": _clean(num[c].max()), "sum": _clean(num[c].sum())} for c in num.columns[:8]}
    txt = str(out)
    while len(txt) > PREVIEW_CHARS and len(out["preview"]) > 5:
        out["preview"] = out["preview"][: max(5, len(out["preview"]) // 2)]; out["note"] = "preview shortened; full data stored under result_id"; txt = str(out)
    return out
