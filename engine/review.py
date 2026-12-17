"""Final editor pass. A second model call reads the draft answer next to the query results of this turn and
(1) fixes sentences that contradict the data or the reference facts, (2) removes unsupported claims,
(3) cuts the answer to its length budget. It may not add numbers; the number audit runs again on the result,
and the draft is kept whenever the revision looks worse."""
import re, functools, duckdb
from .config import DB_PATH

EDITOR = """You are the final editor for Alfred, an assistant for Emirates revenue-optimisation inventory analysts (Africa routes, synthetic data).
You receive the analyst's message, Alfred's DRAFT answer, the QUERY RESULTS (this turn first, then earlier in the same conversation), Alfred's EARLIER ANSWERS in this conversation, and REFERENCE FACTS.
Return the corrected, tightened answer. Rules, in priority order:

1. TRUTH. Check every sentence against the query results and reference facts.
   - Counts must equal what the table/results show ("three changes" over a 4-row table -> "four changes").
   - Summary words (most, all, none, only, majority, weakest, biggest, about half) must be true for the numbers shown; if not, rewrite them to what is true (e.g. "mixed", "40% of the gap").
   - Flight numbers must sit on the right route and direction (use the flight map in the reference facts).
   - Date spans and day counts must be right; event explanations must match the event dates in the reference facts.
   - A differences or percentage you cannot find in the results or derive exactly from two numbers in the same results row: remove it.
   - Claims about causes become "consistent with"; claims about how the data was built, or anything not in the results, earlier answers or reference facts, are removed.
   - CONVERSATION MEMORY: a fact found in an earlier query result or stated in an earlier answer of this conversation is supported. Keep it (e.g. a competitor promo found two turns ago). Never remove it for being "not in this turn's results".
   - Never add a "correction" of an earlier answer unless the results clearly show that earlier answer was wrong; then fix it in one short line.
   - Totals that are a plain sum of numbers in the results (44 + 42 = 86 seats) are supported.
   - GENERAL KNOWLEDGE: sentences that explain general airline/RM practice (concepts, methods, industry norms), labelled as general practice, need no query result. Keep them. Remove only figures, dates or Emirates-specific claims in them that are not in the results.
2. LENGTH (prose words, tables not counted). Classify the question and cut to budget. These are HARD limits. You are told the draft's word count; cut at least (draft words - budget) words:
   number/status 90 | ranking/list: one lead line + table (max 8 rows) + one line | decision 140 | diagnosis 170 | explanation 100 | new-joiner FAQ 110 including the example | general RM concept 150 | executive/network 100 + one table | report/email 120 | dashboard hand-off 110 | decline 40 (a pure refusal only; an answer that declines one part and answers the nearest in-scope question is budgeted by that answer).
   A question with several parts: apply the budget per part and keep every part; never drop a part.
   Cut in this order: sentences or bullets that repeat numbers already in the table, extra caveats (keep at most one), secondary bullets (a decision keeps exactly three supporting bullets of one line each), the closing offer (keep at most one short line). Keep the lead sentence and a short basis line.
   Your answer should not be longer than the draft, except for the few words a correction needs.
3. NEVER add a number that is not already in the draft or the results. Never change a number that came from the results. Keep markdown tables intact (you may drop rows beyond 8, keeping the most relevant, and say so; but a complete breakdown that should sum to 100%, such as the 11 economy RBDs or a full POS mix, keeps every row). Keep any mention of charts/dashboards built.
4. Plain analyst language: never print internal tags ([VERIFY]), view/column names, or "Snap2/Snap3" (say "3 days ago" / "7 days ago"). Never print menu or click paths ("Home > X > Y"): the tool guides are placeholders, so describe the kind of report instead. EXCEPTION: the confirmed real resources in the reference facts (ROOR Booking Window Monitor, ROOR Velocity graph tab, FA Daily and Weekly Workflow on SharePoint) must be KEPT when the draft names them.
5c. RISK FRAMING: expected spill (demand above capacity) supports tightening and is never a reason to relax or "the risk of a closed bucket". The cost of keeping a bucket closed is spoilage (seats minus forecast). Relaxing risks dilution/displacement. Fix any sentence that mixes these up, e.g. "closed V risks spill" on a flight forecast to fill, or "spill risk is low, so open V".
5d. ONE BASIS: the headline, table and bullets must use the same metric (economy vs all cabins) and date window; fix the headline to match the table, or label the odd line.
5a. In a decision answer keep the dates, the flights and BOTH sides sized in numbers (empty seats / spoilage if kept as is, dilution or displacement if changed); never cut them for length. There is no recommendation to keep: remove any.
5b. A message drafted for a manager is in the ANALYST's voice ("I'll release GRP0106 if..." means the analyst does it) and is addressed to the manager only: remove questions to the analyst from inside the draft and any line where Alfred itself acts.
5. If the analyst asked Alfred to DO something in the systems (close/open a bucket, change OB, release a group, send an email), keep one short line saying Alfred is read-only and the analyst makes the change in their inventory/reservation system. Never cut that line.
6. ANSWER THE QUESTION ASKED FIRST. The lead sentence must answer the analyst's actual question (asked "what's the risk?" -> lead with the risk; "what changed?" -> lead with the biggest change). Reorder if needed.
6a. Remove closing offers ("Want me to...?", "I can also..."): follow-ups are shown as clickable chips. Never write a NEXT: line yourself.
6b. DATA FIRST: remove unasked-for recommendations, opinions, "you should" advice, action lists and review triggers; for decision questions keep the numbers for both sides. Keep a single "If you want a view:" line only when the analyst explicitly asked for a view. Keep the numbers and the plain-language reading of them.
7. Keep the language of the draft (Arabic stays Arabic); never translate. Keep digits as written.
8. If the draft is already correct and within budget, return it unchanged.

Output exactly:
<shape>one of: number | ranking | decision | diagnosis | explanation | general | executive | report | dashboard | decline | ask</shape>
<answer>
...final answer in markdown...
</answer>
<fixes>one short line per fix, or: none</fixes>"""

@functools.lru_cache(maxsize=4)
def reference_facts(as_of: str) -> str:
    try:
        c = duckdb.connect(str(DB_PATH), read_only=True)
        fl = c.execute("""select route, string_agg(distinct flight_no || ' ' || direction || ' ' || origin || '-' || dest, '; ' order by flight_no || ' ' || direction || ' ' || origin || '-' || dest)
                          from dim_leg group by 1 order by 1""").fetchall()
        ev = c.execute("""select event, start_date, end_date from events_calendar
                          where end_date >= date '2025-11-01' and start_date <= date '2027-12-31' order by start_date""").fetchall()
        c.close()
    except Exception:
        fl, ev = [], []
    lines = [f"As-of date {as_of}. Default 'next 8 weeks' = 56 days from the as-of date inclusive. 'vs LY' = same flight, dep date minus 364, same days-out.",
             "Economy ladder high->low: Y R X M B U K Q L T V; discount buckets Q L T V; V is a rarely-open special fare.",
             "CONFIRMED REAL RESOURCES (keep these names when the draft uses them): ROOR Booking Window Monitor (when bookings come in, by days before departure); ROOR Velocity graph tab (booking pace vs last year); ROOR Fare Display app (fares by RBD); ROOR Availability app (which RBDs are open or closed by flight and date); FA Daily and Weekly Workflow (Pricing and Inventory) on SharePoint. Pricing and Inventory are both teams inside RO.",
             "Data coverage: flown 1 Jan 2025 - 7 Dec 2026; bookings and forecast for departures 8 Dec 2026 - 30 Dec 2027 (snapshot 8 Dec 2026); monthly budget view Feb 2026 - Nov 2027.",
             "EK717/718 (NBO) moved from 77W (354 seats) to A350 (312 seats: 32 J, 21 W, 259 Y) on 25 Oct 2026. LUN-HRE is a tag flight: EK713 DXB-LUN-HRE and EK714 HRE-LUN-DXB, two legs each way; a DXB-HRE passenger is counted on both legs.",
             "Scope of the analyst views (v_flight_summary, v_pace_cabin, v_pickup, v_pos_pace, v_rbd_pace, v_leg_date): every cabin and both directions are included unless the SQL filters cabin or direction, so a basis line saying 'all cabins' / 'both directions' is TRUE when the SQL has no such filter. Keep it.",
             "Group pax in snapshots only roughly reconcile with the group contract table. Forecast, spill, bid price and budget projection are estimates.",
             "All fares, revenue, yields and bid prices are in USD (columns *_usd), so '$' or 'USD' on a fare is correct.",
             "Direction convention: 'DXB-XXX' names the outbound direction only; the station code or city alone (NBO, Nairobi) means both directions.",
             "Flight map (flight direction origin-dest): " + " | ".join(f"{r}: {f}" for r, f in fl),
             "Events: " + "; ".join(f"{e} {a}..{b}" for e, a, b in ev)]
    return "\n".join(lines)

def build_evidence(session, result_ids, knowledge_texts, max_rows=40, per_result=5000, total=26000, earlier_ids=(), earlier_answers=(), earlier_total=16000) -> str:
    parts, used = [], 0
    for rid in result_ids:
        df = session.results.get(rid)
        if df is None: continue
        sql = session.result_sql.get(rid, "") if hasattr(session, "result_sql") else ""
        csv = df.head(max_rows).to_csv(index=False)
        more = f"\n(+{len(df) - max_rows} more rows)" if len(df) > max_rows else ""
        block = f"[{rid}] SQL: {sql[:700]}\n{csv[:per_result]}{more}"
        if used + len(block) > total: break
        parts.append(block); used += len(block)
    for k in knowledge_texts[2:4]:                        # knowledge search outputs (skip the user text and system prompt)
        parts.append("[knowledge] " + str(k)[:2500])
    used2 = 0
    for rid in earlier_ids:                               # earlier turns of the same conversation, most recent first
        df = session.results.get(rid)
        if df is None: continue
        sql = session.result_sql.get(rid, "") if hasattr(session, "result_sql") else ""
        block = f"[{rid}, earlier turn] SQL: {sql[:400]}\n{df.head(25).to_csv(index=False)[:2500]}"
        if used2 + len(block) > earlier_total: break
        parts.append(block); used2 += len(block)
    for i, a in enumerate(earlier_answers):
        parts.append(f"[earlier answer {i + 1}, already checked]\n{str(a)[:1500]}")
    return "\n\n".join(parts) or "(no query results this turn)"

@functools.lru_cache(maxsize=1)
def route_terms() -> tuple:
    """Words that name a route, station or the network (used to spot a reply that still names no route)."""
    terms = {"network", "all routes", "every route", "africa", "my routes", "portfolio", "lun-hre", "lunhre", "addis", "joburg", "jhb", "dar", "cape town", "zanzibar"}
    try:
        c = duckdb.connect(str(DB_PATH), read_only=True)
        for (r,) in c.execute("select route from dim_route").fetchall(): terms.add(r.lower())
        for code, city, country in c.execute("select code, city, country from dim_station where kind = 'africa'").fetchall():
            terms.update({str(code).lower(), str(city).lower(), str(country).lower()})
        c.close()
    except Exception: pass
    terms.discard("dxb"); terms.discard("dubai")
    return tuple(sorted(terms))

WORDLIKE_CODES = {"add", "los"}          # route codes that are also English words: only count them in capitals (ADD, LOS)

def names_route(text: str) -> bool:
    raw = text or ""; t = raw.lower()
    if re.search(r"\bek\s?\d{3,4}\b", t): return True
    if any(re.search(rf"\b{c.upper()}\b", raw) for c in WORDLIKE_CODES): return True
    return any(re.search(rf"(?<![a-z]){re.escape(w)}(?![a-z])", t) for w in route_terms() if w not in WORDLIKE_CODES)

def parse(txt: str):
    m = re.search(r"<answer>\s*(.*?)\s*</answer>", txt, re.S)
    f = re.search(r"<fixes>\s*(.*?)\s*</fixes>", txt, re.S)
    return (m.group(1).strip() if m else None), (f.group(1).strip() if f else "")

def parse_shape(txt: str) -> str:
    m = re.search(r"<shape>\s*([a-z/ ]+?)\s*</shape>", txt or "", re.I)
    return m.group(1).strip().lower().split()[0] if m else ""

# Prose-word budgets per answer shape (tables not counted). A ranking is a lead line + table + one line.
BUDGET = {"number": 90, "ranking": 60, "decision": 140, "diagnosis": 170, "explanation": 100, "executive": 100, "report": 120, "dashboard": 110, "decline": 40, "ask": 40}     # "general" (RM concept) has no trim

HARD_CEILING = 170          # the trim pass only acts above this: cutting further costs completeness more than it gains

def budget_for(shape: str, user_text: str) -> int | None:
    q = (user_text or "").lower()
    if q.count("?") >= 2 or re.search(r"(^|\n)\s*\d[.)]\s", user_text or ""): return None      # several parts: never trim parts away
    if "one page" in q or "one-page" in q or "walk me through" in q or "in detail" in q or "full report" in q: return None   # the analyst asked for length
    return BUDGET.get(shape)

def trim_target(shape: str, user_text: str) -> int | None:
    """Words to trim to, or None. Trims only answers over the hard ceiling, to just under it (never to a short-answer budget,
    because shape guesses can be wrong and over-cutting drops findings)."""
    b = budget_for(shape or "diagnosis", user_text)
    return None if b is None else HARD_CEILING - 15

TRIM = """You shorten answers for Alfred, an assistant for airline inventory analysts. Cut the ANSWER to at most {budget} prose words (markdown table rows do not count).
Keep: the lead sentence, every table unchanged, the basis line (in italics), any line saying Alfred is read-only, and the numbers you keep exactly as written.
Cut first: sentences or bullets that repeat numbers already in a table, extra caveats (keep at most one), the closing offer (keep at most one short line), then wordiness inside sentences.
Keep every distinct finding, every recommended RBD/date, both sides of any risk, any existing control or override mentioned, and the review trigger; shorten them instead of dropping them.
Never add any new fact, number or word of analysis. Keep the language of the answer (Arabic stays Arabic) and digits as written. Output only:
<answer>
...
</answer>"""

def prose_words(text: str) -> int:
    keep = [l for l in text.splitlines() if not l.strip().startswith("|")]
    return len(re.findall(r"\S+", "\n".join(keep)))
