"""Number audit: every figure in the final answer should be traceable to a tool result of this turn (or the user's own message).
Deterministic, no LLM. Conservative: ignores dates, years, flight numbers, small integers, list markers."""
import re, bisect
import numpy as np, pandas as pd
from .session import Session

NUM = re.compile(r"(?<![\w.\-/])([-−+]?)\$?(\d[\d,]*(?:\.\d+)?)\s?(%|pp|pts|pt|k|K|m|M|bn)?(?![\w/])")
MONTHS = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"

def _evidence_from_text_cells(df: pd.DataFrame, c: str, out: list):
    """Text columns (e.g. alert details such as 'booked 136 vs LY 212') hold real figures too: the numbers, and the
    differences / % gaps between numbers in the same cell, count as evidence."""
    for cell in df[c].dropna().astype(str).head(400):
        nums = []
        for m in re.finditer(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?", cell):
            try: nums.append(float(m.group(0).replace(",", "")))
            except ValueError: pass
        out.extend(nums)
        if 2 <= len(nums) <= 8:
            v = np.array(nums, dtype=float)
            out.extend(np.abs(v[:, None] - v[None, :]).ravel().tolist())
            with np.errstate(all="ignore"):
                r = (v[:, None] / v[None, :]).ravel(); out.extend((r[np.isfinite(r)] - 1).tolist())

def _evidence_from_df(df: pd.DataFrame, out: list):
    for c in df.columns:
        if df[c].dtype == object or str(df[c].dtype) in ("string", "str"):
            _evidence_from_text_cells(df, c, out)
        if df[c].dtype == bool or str(df[c].dtype) in ("boolean",): continue          # flags are not quantities
        s = pd.to_numeric(df[c], errors="coerce").dropna()
        if s.empty: continue
        if s.dtype == bool: continue
        s = s.astype(float)
        vals = s.unique()[:20000].tolist()
        out.extend(vals)
        out.extend([s.sum(), s.mean(), s.min(), s.max()])
        # simple derived: absolute values and shares of column total (percent forms)
        tot = s.sum()
        if len(vals) <= 400 and tot:
            with np.errstate(all="ignore"): out.extend([v / tot for v in vals if np.isfinite(v)])
        # pairwise differences / ratios for small results (analyst-style "gap" numbers)
        if len(vals) <= 60:
            v = np.array(vals, dtype=float)
            with np.errstate(all="ignore"): d = (v[:, None] - v[None, :]).ravel(); out.extend(np.abs(d[np.isfinite(d)]).tolist())
            with np.errstate(all="ignore"):
                r = (v[:, None] / v[None, :]).ravel(); out.extend((r[np.isfinite(r)] - 1).tolist())

def _row_pairs(df: pd.DataFrame, out: list):
    """Differences and % gaps between numeric columns of the same row (e.g. booked vs booked_ly -> -219, -5.4%)."""
    num = df.select_dtypes(include="number")
    num = num[[c for c in num.columns if num[c].dtype != bool]]
    if num.empty or len(num) > 80 or num.shape[1] > 16 or num.shape[1] < 2: return
    a = num.to_numpy(dtype=float)
    with np.errstate(all="ignore"):
        d = a[:, :, None] - a[:, None, :]; r = a[:, :, None] / a[:, None, :] - 1
    out.extend(np.abs(d[np.isfinite(d)]).ravel().tolist()); out.extend(r[np.isfinite(r)].ravel().tolist())
    tot = np.nansum(a, axis=0)                                        # column totals and their gaps
    with np.errstate(all="ignore"):
        out.extend(np.abs(tot[:, None] - tot[None, :]).ravel().tolist()); rr = tot[:, None] / tot[None, :] - 1; out.extend(rr[np.isfinite(rr)].ravel().tolist())

def collect_evidence(session: Session, texts: list[str], result_ids: list[str]) -> np.ndarray:
    ev: list[float] = []
    for rid in result_ids:
        if rid in session.results: _evidence_from_df(session.results[rid], ev); _row_pairs(session.results[rid], ev)
    for t in texts:
        for m in NUM.finditer(t or ""):
            try: ev.append(float(m.group(2).replace(",", "")))
            except ValueError: pass
    arr = np.array(ev, dtype=float); arr = np.abs(arr[np.isfinite(arr)])          # magnitudes: the sign in prose is checked by wording, not here
    return np.unique(np.concatenate([arr, arr * 100, arr / 100, arr * 1000, arr / 1000, arr / 1e6, arr * 1e6])) if arr.size else arr

def _skip(text: str, m: re.Match) -> bool:
    raw = m.group(2).replace(",", ""); unit = m.group(3)
    s, e = m.span()
    before, after = text[max(0, s - 3):s], text[e:e + 12]
    if re.match(r"^\s?(" + MONTHS + r")\b", after, re.I) or re.search(r"\b" + MONTHS + r"\s*$", text[max(0, s - 5):s], re.I): return True   # dates
    if re.search(r"EK\s?\d{3,4}\s?/\s?$", text[max(0, s - 9):s]): return True                                    # second flight in a pair, EK723/724
    if re.search(r"EK\s?$", text[max(0, s - 3):s]) or before.endswith("-") and re.search(r"[A-Z]{2}\d*-$", text[max(0, s - 6):s]): return True     # flight numbers, EK717-1
    if re.fullmatch(r"20[2-3]\d", raw) and not unit: return True                                                                                    # years
    if re.match(r"^\s?:\d\d", after) or re.search(r"\d:$", before): return True                                                                      # times
    if re.match(r"^\d{1,2}$", raw) and not unit and "$" not in text[max(0, s - 1):s]: return True                                                    # small integers (counts, list numbers, days)
    if re.match(r"^\s?(days?|weeks?|wks?|months?|dep|departures?|flights?|legs?|routes?|stations?|snapshots?|cabins?|POS)\b", after, re.I) and float(raw) < 400: return True
    if text[max(0, s - 1):s] == "#" or (text[max(0, s - 2):s].strip() == "" and after.startswith(".")): return True
    return False

def audit(final_text: str, session: Session, result_ids: list[str], extra_texts: list[str]) -> list[str]:
    ev = collect_evidence(session, extra_texts, result_ids)
    if ev.size == 0: ev = np.array([])
    bad = []
    for m in NUM.finditer(final_text):
        if _skip(final_text, m): continue
        try: v = abs(float(m.group(2).replace(",", "")))
        except ValueError: continue
        unit = m.group(3) or ""
        mult = {"k": 1e3, "K": 1e3, "m": 1e6, "M": 1e6, "bn": 1e9}.get(unit, 1)
        v *= mult
        ip = m.group(2).split(".")[0].replace(",", ""); dec = len(m.group(2).split(".")[1]) if "." in m.group(2) else 0
        z = min(len(ip) - len(ip.rstrip("0")), 3) if (dec == 0 and len(ip) > 2) else 0          # "3,800" is probably rounded to hundreds
        if unit in ("k", "K", "m", "M", "bn"): tol = 0.5 * 10 ** (-dec) * mult + 0.002 * abs(v)
        elif unit in ("%", "pp", "pts", "pt"): tol = 0.5 * 10 ** (-dec) + 1e-9
        else: tol = max(0.5 * 10 ** z, 0.001 * abs(v))
        if ev.size:
            for cand in (v, v / 100 if unit in ("%", "pp", "pts", "pt") else v):
                t = tol / 100 if (unit in ("%", "pp", "pts", "pt") and cand != v) else tol
                if unit in ("%", "pp", "pts", "pt") and cand == v: t = tol
                i = np.searchsorted(ev, cand - t); 
                if i < ev.size and ev[i] <= cand + t: break
            else:
                bad.append(m.group(0).strip()); continue
            continue
        bad.append(m.group(0).strip())
    seen, out = set(), []
    for b in bad:
        if b not in seen: seen.add(b); out.append(b)
    return out
