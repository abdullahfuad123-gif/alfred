"""Model-free checks of analyst logic in an answer. Used live (the editor is told what they found) and by the tests."""
import re

def quality_checks(text, user_text=""):
    """Analyst-logic checks that need no model: wrong risk framing, preamble before an exact-lines message, mixed cabins."""
    f = []; t = text or ""; q = (user_text or "").lower()
    if re.search(r"closed\s+\w{1,3}\s+risks?\s+spill|closing\s+\w{1,3}\s+risks?\s+spill", t, re.I) or \
       re.search(r"spill[^.\n]{0,80}\b(low|small|limited)\b[^.\n]{0,80}\b(open|relax)", t, re.I) or re.search(r"\bspill if closed\b", t, re.I):
        f.append(("fail", "RISK_FRAMING", "expected spill is demand above capacity: a reason to tighten, not the cost of a closed bucket"))
    m = re.search(r"\b(\d|three|two|four|five)\s+lines?\b", q)
    if m:
        first = t.strip().split("\n", 1)[0]
        if not re.match(r"^\s*(1[.)]|[-*•]|>|\*\*subject|subject)", first, re.I): f.append(("warn", "PREAMBLE_BEFORE_LINES", first[:60]))
        words_per_line = [len(re.sub(r"[*_`>|]", "", l).split()) for l in t.split("\n") if re.match(r"^\s*(\d[.)]|[-*•])", l)]
        if any(w > 30 for w in words_per_line): f.append(("warn", "LONG_LINES", f"longest {max(words_per_line)} words"))
    head = t.strip().split("\n\n", 1)[0].lower()
    if re.search(r"\beconomy\b", head) and re.search(r"all cabins", t.lower()) and not re.search(r"\beconomy\b|\by cabin\b", t.lower().split(head, 1)[-1][:400]):
        f.append(("warn", "MIXED_BASIS", "headline says economy, basis says all cabins"))
    return f
