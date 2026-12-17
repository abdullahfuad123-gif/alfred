"""Alfred's conversation loop: Claude + tools + number audit."""
import json, os, time
import re
from dataclasses import dataclass, field
from . import tools as T
from .audit import audit as _audit
from . import review as RV
from .quality import quality_checks
from .config import REVIEW, REVIEW_MODEL

def audit(*a, **k):
    """The audit must never break an answer: if it fails internally, skip it."""
    try: return _audit(*a, **k)
    except Exception: return []
from .config import MODEL, MAX_TOKENS, MAX_STEPS, AUDIT
from .prompts import build_system
from .session import Session

@dataclass
class TurnResult:
    text: str = ""
    charts: list = field(default_factory=list)
    dashboards: list = field(default_factory=list)
    files: list = field(default_factory=list)
    clarification: dict | None = None
    trace: list = field(default_factory=list)
    unverified_numbers: list = field(default_factory=list)
    steps: int = 0
    usage: dict = field(default_factory=dict)
    error: str | None = None
    review: dict | None = None
    result_ids: list = field(default_factory=list)       # query results used this turn (for downloads)
    followups: list = field(default_factory=list)        # 2-3 suggested next questions (shown as small clickable chips)

_NEXT = re.compile(r"(?im)^\s*(?:\*\*)?NEXT(?:\*\*)?\s*:\s*(.+?)\s*$")

def builtin_key():
    """USB edition: the key ships in alfred.key next to the app (lightly encoded so it isn't plain text on screen)."""
    import base64, pathlib
    p = pathlib.Path(__file__).resolve().parents[1] / "alfred.key"
    try:
        raw = p.read_text(encoding="utf-8").strip()
        return base64.b64decode(raw[::-1]).decode("utf-8") if raw else None
    except Exception: return None

def split_next(text):
    """Take the 'NEXT: q1 | q2 | q3' line out of an answer. Returns (answer without it, [questions])."""
    if not text: return text, []
    found = []
    def grab(m):
        found.extend(q.strip(" -*•") for q in m.group(1).split("|") if len(q.strip(" -*•")) > 3); return ""
    out = _NEXT.sub(grab, text).rstrip()
    return out, [q[:120] for q in found][:3]

def _blocks_to_dicts(content):
    out = []
    for b in content:
        t = getattr(b, "type", None) if not isinstance(b, dict) else b.get("type")
        g = (lambda k: getattr(b, k)) if not isinstance(b, dict) else (lambda k: b[k])
        if t == "text": out.append({"type": "text", "text": g("text")})
        elif t == "tool_use": out.append({"type": "tool_use", "id": g("id"), "name": g("name"), "input": g("input")})
    return out

def make_client(key=None):
    import anthropic
    key = key or os.environ.get("ANTHROPIC_API_KEY") or builtin_key()
    if not key: raise RuntimeError("Set ANTHROPIC_API_KEY (your own key) before starting Alfred.")
    # SDK default is a 600 s read timeout x 3 tries; with the 4 tries in Agent._call a dead connection could spin for 2 hours.
    return anthropic.Anthropic(api_key=key, timeout=anthropic.Timeout(240.0, connect=10.0), max_retries=2)

MAX_HISTORY_CHARS = int(os.environ.get("ALFRED_MAX_HISTORY_CHARS", "250000"))   # ~75k tokens of history: room for the turn inside a 200k window
TURN_DEADLINE_S = int(os.environ.get("ALFRED_TURN_DEADLINE", "420"))

class Agent:
    def __init__(self, session: Session | None = None, client=None, model: str = MODEL, on_event=None, review: bool | None = None):
        self.s = session or Session()
        self.client = client or make_client()
        self.model = model
        self.on_event = on_event or (lambda e: None)
        self.review = REVIEW if review is None else review
        self.system = [{"type": "text", "text": build_system(self.s.human_date()), "cache_control": {"type": "ephemeral"}}]
        self.tools = [dict(t) for t in T.TOOLS]
        self.tools[-1]["cache_control"] = {"type": "ephemeral"}
        self.answers, self.conv_knowledge = [], []
        self.asked_route = False                              # Alfred asked which route and no route has been named since
        self.cancelled = False                                # set by the web app's Stop button
        self.max_hist = MAX_HISTORY_CHARS

    # ---- history must always be a sequence the API accepts, whatever happened in an earlier turn
    def _repair(self):
        msgs, out = self.s.messages, []
        for i, m in enumerate(msgs):
            c = m["content"]
            if m["role"] == "assistant":
                c = [b for b in c if not (b.get("type") == "text" and not b.get("text", "").strip())] if isinstance(c, list) else c
                if not c: c = [{"type": "text", "text": "(no answer)"}]
                m["content"] = c
                ids = [b["id"] for b in c if isinstance(c, list) and b.get("type") == "tool_use"]
                nxt = msgs[i + 1] if i + 1 < len(msgs) else None
                have = {b.get("tool_use_id") for b in nxt["content"]} if nxt and nxt["role"] == "user" and isinstance(nxt["content"], list) else set()
                missing = [{"type": "tool_result", "tool_use_id": x, "content": "Not run (the reply was cut off).", "is_error": True} for x in ids if x not in have]
                out.append(m)
                if missing:
                    if nxt is not None and nxt["role"] == "user" and isinstance(nxt["content"], list): nxt["content"][:0] = missing
                    elif nxt is not None and nxt["role"] == "user": nxt["content"] = missing + [{"type": "text", "text": nxt["content"]}]
                    else: out.append({"role": "user", "content": missing})
            else: out.append(m)
        self.s.messages[:] = out

    # ---- keep the history inside the context window: drop the oldest whole turns
    def _fit(self):
        msgs = self.s.messages
        def size(): return len(json.dumps(msgs, default=str))
        while size() > self.max_hist:
            starts = [i for i, m in enumerate(msgs) if i > 0 and m["role"] == "user" and (isinstance(m["content"], str) or not any(b.get("type") == "tool_result" for b in m["content"]))]
            if not starts: break
            del msgs[:starts[0]]

    # ---- history hygiene: old tool results are shortened (full data stays in session.results; get_result re-reads it)
    def _compact(self):
        for m in self.s.messages[:-1]:
            if m["role"] == "user" and isinstance(m["content"], list):
                for b in m["content"]:
                    if b.get("type") == "tool_result" and isinstance(b.get("content"), str) and len(b["content"]) > 1500:
                        b["content"] = b["content"][:900] + " ...[older result shortened; use get_result for the data]"

    def _call(self):
        last = None
        for attempt in range(3):                      # the SDK already retries each call twice; this only rides out longer 529 bursts
            try:
                return self.client.messages.create(model=self.model, max_tokens=MAX_TOKENS, system=self.system, tools=self.tools, messages=self._with_cache())
            except Exception as e:
                last = e; status = getattr(e, "status_code", None)
                if status == 400 and "prompt is too long" in str(e) and len(self.s.messages) > 2:
                    self._fit_hard(); continue
                if status in (429, 529) or type(e).__name__ in ("OverloadedError", "RateLimitError"):
                    time.sleep(5 * (attempt + 1)); continue
                raise
        raise last

    def _fit_hard(self):
        self.max_hist = max(60000, len(json.dumps(self.s.messages, default=str)) // 2); self._fit()

    def _with_cache(self):
        """Mark the end of the history as a cache breakpoint: later steps of the turn re-read it at 10% of the input price."""
        msgs = [dict(m) for m in self.s.messages]
        last = msgs[-1]; c = last["content"]
        c = [{"type": "text", "text": c}] if isinstance(c, str) else [dict(b) for b in c]
        c[-1]["cache_control"] = {"type": "ephemeral"}; last["content"] = c
        return msgs

    def _review(self, user_text, draft, result_ids, knowledge_texts, res, tokens):
        """Editor pass; returns the text to show. Keeps the draft if the revision fails any guard."""
        info = {"applied": False, "fixes": "", "words_before": RV.prose_words(draft), "words_after": RV.prose_words(draft)}
        try:
            facts = RV.reference_facts(self.s.as_of)
            earlier = [r for r in reversed(list(self.s.results)) if r not in result_ids]
            ev = RV.build_evidence(self.s, result_ids, knowledge_texts + self.conv_knowledge, earlier_ids=earlier, earlier_answers=self.answers[-3:][::-1])
            found = quality_checks(draft, user_text)
            hint = ("AUTOMATIC CHECKS FOUND (fix these):\n" + "\n".join(f"- {code}: {d}" for _, code, d in found) + "\n\n") if found else ""
            msg = (f"REFERENCE FACTS\n{facts}\n\nANALYST MESSAGE\n{user_text}\n\nQUERY RESULTS (this turn first, then earlier turns) AND EARLIER ANSWERS\n{ev}\n\n"
                   f"{hint}DRAFT ANSWER ({RV.prose_words(draft)} prose words)\n{draft}")
            info["checks_found"] = [c for _, c, _ in found]
            r = self.client.messages.create(model=REVIEW_MODEL, max_tokens=8000, system=[{"type": "text", "text": RV.EDITOR, "cache_control": {"type": "ephemeral"}}],
                                            messages=[{"role": "user", "content": msg}])
            u = getattr(r, "usage", None)
            if u:
                tokens["in"] += getattr(u, "input_tokens", 0) or 0; tokens["out"] += getattr(u, "output_tokens", 0) or 0
                tokens["cache_read"] += getattr(u, "cache_read_input_tokens", 0) or 0; tokens["cache_write"] += getattr(u, "cache_creation_input_tokens", 0) or 0
            raw = "".join(getattr(b, "text", "") or "" for b in r.content)
            new, fixes = RV.parse(raw)
            info["fixes"] = fixes; info["shape"] = RV.parse_shape(raw)
            if not new:
                info["rejected"] = "no answer block"; res.review = info
                b = RV.trim_target(info["shape"], user_text)
                if b and RV.prose_words(draft) > RV.HARD_CEILING:        # the editor failed: still enforce the length ceiling on the draft
                    t = self._trim(draft, b, tokens)
                    if t and 0.6 * b <= RV.prose_words(t) < RV.prose_words(draft) and not (AUDIT and set(audit(t, self.s, self._all_ids(result_ids), knowledge_texts + self.conv_knowledge)) - set(audit(draft, self.s, self._all_ids(result_ids), knowledge_texts + self.conv_knowledge))):
                        info["trimmed"] = f"{RV.prose_words(draft)}->{RV.prose_words(t)}"; return self._set_history(t)
                return draft
            wb, wa = RV.prose_words(draft), RV.prose_words(new)
            if len(new.strip()) < 15 or (len(draft) > 300 and len(new) < 0.25 * len(draft)): info["rejected"] = "too short"; res.review = info; return draft
            if wa > wb + 25: info["rejected"] = "longer than draft"; res.review = info; return draft     # small growth allowed: corrections can add words
            target = RV.trim_target(info["shape"], user_text)
            if new and target and RV.prose_words(new) > RV.HARD_CEILING:      # still over the ceiling: one focused trim pass
                trimmed = self._trim(new, target, tokens)
                if trimmed and 0.6 * target <= RV.prose_words(trimmed) < RV.prose_words(new):     # shorter, but not gutted
                    info["trimmed"] = f"{RV.prose_words(new)}->{RV.prose_words(trimmed)}"; new = trimmed
            wa = RV.prose_words(new)
            ids = self._all_ids(result_ids); kn = knowledge_texts + self.conv_knowledge
            if AUDIT:
                before = set(audit(draft, self.s, ids, kn)); after = set(audit(new, self.s, ids, kn))
                if after - before: info["rejected"] = "added unverified numbers: " + ", ".join(sorted(after - before)[:5]); res.review = info; return draft
                res.unverified_numbers = sorted(after)
            info.update(applied=True, words_after=wa); res.review = info
            return self._set_history(new)
        except Exception as e:
            info["rejected"] = f"error {type(e).__name__}"; res.review = info; return draft

    def _set_history(self, new):
        for m in reversed(self.s.messages):                      # keep history consistent with what the analyst saw
            if m["role"] == "assistant":
                tb = [b for b in m["content"] if b.get("type") == "text"]
                if tb:
                    tb[0]["text"] = new
                    for extra in tb[1:]: extra["text"] = ""
                    m["content"] = [b for b in m["content"] if not (b.get("type") == "text" and b.get("text") == "")]
                break
        return new

    def _all_ids(self, result_ids):
        return list(result_ids) + [r for r in self.s.results if r not in result_ids]

    def _trim(self, text, budget, tokens):
        try:
            r = self.client.messages.create(model=REVIEW_MODEL, max_tokens=6000, system=[{"type": "text", "text": RV.TRIM.replace("{budget}", str(budget))}],
                                            messages=[{"role": "user", "content": f"ANSWER ({RV.prose_words(text)} prose words, budget {budget})\n{text}"}])
            u = getattr(r, "usage", None)
            if u: tokens["in"] += getattr(u, "input_tokens", 0) or 0; tokens["out"] += getattr(u, "output_tokens", 0) or 0
            new, _ = RV.parse("".join(getattr(b, "text", "") or "" for b in r.content))
            return new
        except Exception:
            return None

    def chat(self, user_text: str) -> TurnResult:
        s, res = self.s, TurnResult(); self.cancelled = False; t_start = time.time()
        self._repair(); self._compact(); self._fit()
        sent = user_text
        if RV.names_route(user_text): self.asked_route = False
        elif self.asked_route:       # ask once: a reply that still names no route gets the network view
            sent = user_text + "\n\n[context: you already asked which route and the analyst has not named one. Do not ask again: answer for the whole Africa network, say so in the basis line, and offer to narrow to a route.]"
            self.asked_route = False                              # the note is used once; it must not stick to later, unrelated questions
        if s.messages and s.messages[-1]["role"] == "user" and isinstance(s.messages[-1]["content"], list):
            s.messages[-1]["content"].append({"type": "text", "text": sent})      # follows a clarification tool_result
        else: s.messages.append({"role": "user", "content": sent})
        charts0, dash0, files0 = set(s.charts), set(s.dashboards), len(s.files)
        result_ids, knowledge_texts, audited, tokens = [], [user_text, self.system[0]["text"]], False, {"in": 0, "out": 0, "cache_read": 0, "cache_write": 0}
        cut_once = False
        try:
            for step in range(MAX_STEPS):
                res.steps = step + 1
                if self.cancelled: res.text = res.text or "Stopped."; break
                if time.time() - t_start > TURN_DEADLINE_S:
                    res.text = "This is taking too long, so I stopped. Try a narrower question (one route, one period)."; break
                resp = self._call()
                u = getattr(resp, "usage", None)
                if u:
                    tokens["in"] += getattr(u, "input_tokens", 0) or 0; tokens["out"] += getattr(u, "output_tokens", 0) or 0; tokens["cache_read"] += getattr(u, "cache_read_input_tokens", 0) or 0; tokens["cache_write"] += getattr(u, "cache_creation_input_tokens", 0) or 0
                blocks = _blocks_to_dicts(resp.content)
                if resp.stop_reason == "max_tokens":                     # cut off: never keep a half-written tool call
                    blocks = [b for b in blocks if b["type"] == "text" and b["text"].strip()]
                    s.messages.append({"role": "assistant", "content": blocks or [{"type": "text", "text": "(cut off)"}]})
                    if not cut_once:                                     # one retry, asking for a shorter reply
                        cut_once = True
                        s.messages.append({"role": "user", "content": "[Your last reply hit the length limit and was cut off. Give the answer again, shorter: at most one table of 15 rows. If you were calling a tool, call it again with a smaller input.]"})
                        continue
                    res.text = "".join(b["text"] for b in blocks).strip() + "\n\n*(This answer was cut off at the length limit. Ask for one route or a shorter period.)*"
                    break
                if not blocks:                                           # empty end_turn / refusal: never store an empty message
                    blocks = [{"type": "text", "text": "I couldn't produce an answer to that. Please rephrase or narrow the question." if resp.stop_reason != "refusal" else "I can't help with that one."}]
                s.messages.append({"role": "assistant", "content": blocks})
                uses = [b for b in blocks if b["type"] == "tool_use"]
                text = "".join(b["text"] for b in blocks if b["type"] == "text").strip()
                if text: self.on_event({"type": "text", "text": text})
                if resp.stop_reason == "tool_use" and uses:
                    results, clar = [], None
                    for b in uses:
                        if b["name"] == "ask_clarification":
                            clar = {"question": b["input"].get("question", ""), "options": b["input"].get("options", [])}
                            results.append({"type": "tool_result", "tool_use_id": b["id"], "content": "Question shown to the analyst. Wait for their reply."}); continue
                        self.on_event({"type": "tool_start", "name": b["name"], "input": b["input"]}); t0 = time.time()
                        out, err = T.execute(s, b["name"], b["input"])
                        if b["name"] == "run_sql" and not err: result_ids.append(json.loads(out)["result_id"])
                        if b["name"] == "get_result" and not err and b["input"].get("result_id") in s.results and b["input"]["result_id"] not in result_ids: result_ids.append(b["input"]["result_id"])
                        if b["name"] == "search_knowledge" and not err: knowledge_texts.append(out)
                        res.trace.append({"tool": b["name"], "input": b["input"], "error": err, "ms": int((time.time() - t0) * 1000), "output_chars": len(out), "output_preview": out[:3000]})
                        rows = None
                        if b["name"] == "run_sql" and not err:
                            try: rows = json.loads(out).get("rows")
                            except Exception: rows = None
                        self.on_event({"type": "tool_end", "name": b["name"], "input": b["input"], "error": err, "output": out[:300], "rows": rows, "secs": round(time.time() - t0, 1)})
                        results.append({"type": "tool_result", "tool_use_id": b["id"], "content": out, **({"is_error": True} if err else {})})
                    s.messages.append({"role": "user", "content": results})
                    if clar:
                        prior = " ".join(m["content"] for m in s.messages if m["role"] == "user" and isinstance(m["content"], str))
                        if "route" in clar["question"].lower() and not RV.names_route(prior): self.asked_route = True      # only a route question, never a direction one
                        text, _ = split_next(text)
                        res.clarification = clar; res.text = (text + "\n\n" if text else "") + clar["question"]; break
                    continue
                # final answer candidate
                final, fups = split_next(text)
                if fups: res.followups = fups
                if AUDIT and not audited and final:
                    bad = audit(final, s, self._all_ids(result_ids), knowledge_texts + self.conv_knowledge)
                    if bad:
                        audited = True; self.on_event({"type": "phase", "name": "recheck"})
                        s.messages.append({"role": "user", "content": "[automatic number check] These figures in your answer do not match any query result from this conversation: " + ", ".join(bad[:10]) +
                                           ". If you calculated them yourself, recompute them with run_sql (derive in SQL) or remove them. If they are correct and came from a result, keep them. Then give the final answer again, complete, without mentioning this check."})
                        res.unverified_numbers = bad; continue
                res.unverified_numbers = audit(final, s, self._all_ids(result_ids), knowledge_texts + self.conv_knowledge) if (AUDIT and final and audited) else []
                if self.review and final and (result_ids or RV.prose_words(final) > 170):      # no data used (general answer, greeting, decline): edit only if long
                    self.on_event({"type": "phase", "name": "review"})
                    final = self._review(user_text, final, result_ids, knowledge_texts, res, tokens)
                res.text = final
                break
            else:
                res.text = (res.text or "I ran out of steps before finishing. Ask me to continue or narrow the question.")
        except Exception as e:
            res.error = f"{type(e).__name__}: {str(e)[:300]}"; res.text = res.text or f"Sorry - something went wrong talking to the model ({res.error})."
        res.charts = [c for c in s.charts if c not in charts0]; res.dashboards = [d for d in s.dashboards if d not in dash0]; res.files = s.files[files0:]
        res.usage = tokens; res.result_ids = list(result_ids)
        if res.text and not res.clarification and not res.error: self.answers.append(res.text)
        self.conv_knowledge.extend(knowledge_texts[2:])
        return res
