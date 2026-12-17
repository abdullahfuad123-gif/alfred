"""Demo mode. The demo questions in demo/demo_script.json are answered live once, graded, and the checked answers are
stored in demo/answers/ (tests/record_demo.py). During a demo:
  normal (auto)       every question goes live; a quick question falls back to its checked answer if there is no key, no internet,
                      or the live answer fails a number check
  presentation        a quick question gets its checked answer instantly; other questions go live
A checked answer is used only if it was recorded against the same database (data_version).
Questions are matched loosely (case, punctuation and small wording changes are ignored), or by number: "/demo 3"."""
import json, re, difflib, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1] / "demo"

_DV = None

def data_version():
    """Identifies the database a checked answer was recorded against (as-of date + data horizon + build stamp)."""
    global _DV
    if _DV is None:
        try:
            import duckdb
            from .config import DB_PATH
            c = duckdb.connect(str(DB_PATH), read_only=True)
            a, g = c.execute("select as_of_date, generated_at from meta").fetchone(); h = c.execute("select max(dep_date) from leg_date").fetchone()[0]
            c.close(); _DV = f"{a}|{h}|{str(g)[:19]}"
        except Exception: _DV = "unknown"
    return _DV

def script():
    """The quick questions (ids Q1...). Items from older demo folders (ids D01...) are ignored: their answers belong to old data."""
    try: return [d for d in json.load(open(ROOT / "demo_script.json", encoding="utf-8")) if not str(d.get("id", "")).startswith("D")]
    except Exception: return []

ALIAS = {"jan": "january", "feb": "february", "mar": "march", "apr": "april", "jun": "june", "jul": "july", "aug": "august", "sep": "september",
         "sept": "september", "oct": "october", "nov": "november", "dec": "december", "ly": "last year", "stly": "last year", "yoy": "last year",
         "nairobi": "nbo", "addis": "add", "cairo": "cai", "johannesburg": "jnb", "joburg": "jnb", "lusaka": "lunhre", "harare": "lunhre", "lun": "lunhre", "hre": "lunhre"}
MONTHS = {"january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"}
_STATIONS = None

def _stations():
    """Station / route codes in the database (so 'NBO' and 'ADD' count as key words)."""
    global _STATIONS
    if _STATIONS is None:
        _STATIONS = {"nbo", "add", "cai", "jnb", "cpt", "dur", "los", "acc", "abv", "dar", "ebb", "kgl", "mru", "sez", "lad", "lunhre", "lun", "hre", "tun", "alg", "cmn", "dkr", "cas", "bjl", "dxb", "kan", "khr"}
        try:
            import duckdb
            from .config import DB_PATH
            c = duckdb.connect(str(DB_PATH), read_only=True)
            for (r,) in c.execute("select distinct lower(route) from dim_leg").fetchall(): _STATIONS.add(str(r).replace("-", ""))
            c.close()
        except Exception: pass
    return _STATIONS

def _norm(t):
    out = []
    for w in re.sub(r"[^a-z0-9 ]+", " ", (t or "").lower().replace("lun-hre", "lunhre")).split():
        out.extend(ALIAS.get(w, w).split())
    return out

def _key(words):
    """Words that change what the answer is about: routes, flights, months, numbers, competitors."""
    st = _stations()
    return {w for w in words if w in st or w in MONTHS or re.fullmatch(r"(ek)?\d+", w) or w in ("ethiopian", "kenya", "flydubai", "qatar", "turkish", "egyptair", "saa", "rwandair")}

def match(question, threshold=0.82):
    """Return the demo item a question refers to, or None."""
    m = re.match(r"^\s*/demo\s+(\d+)\s*$", question or "", re.I)
    items = script()
    if m:
        k = int(m.group(1)); return items[k - 1] if 1 <= k <= len(items) else None
    qw = _norm(question); q = " ".join(qw); qk = _key(qw); best, score = None, 0.0
    for it in items:
        iw = _norm(it["question"])
        if _key(iw) != qk: continue                         # a different route, flight, month or number is a different question
        s = difflib.SequenceMatcher(None, q, " ".join(iw)).ratio()
        if s > score: best, score = it, s
    return best if score >= threshold else None

def recorded(item):
    """The stored, checked answer for a demo item: {'text':..., 'charts': [html paths], 'verdict':...} or None."""
    p = ROOT / "answers" / f"{item['id']}.json"
    if not p.exists(): return None
    d = json.load(open(p, encoding="utf-8"))
    if d.get("data_version") != data_version(): return None        # recorded against different data: never show it
    d["charts"] = [str(ROOT / "answers" / c) for c in d.get("chart_files", [])]
    return d

def menu():
    return "\n".join(f"  /demo {i + 1:<2}  {it['title']}: {it['question']}" for i, it in enumerate(script()))
