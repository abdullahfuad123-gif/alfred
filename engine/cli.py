"""Command-line chat for testing Alfred:  python -m engine.cli            (interactive)
                                         python -m engine.cli "How is ADD pacing?"   (one question)"""
import sys, json, os, webbrowser, pathlib
for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding="utf-8", errors="replace")     # Windows consoles default to a legacy code page
    except Exception: pass
from .agent import Agent
from . import demo
from .tools import dashboard_html
from .export import fig_to_html

def _open(path):
    try: webbrowser.open(pathlib.Path(path).resolve().as_uri())      # show the chart in the browser
    except Exception: pass

def show(agent, r):
    print("\nAlfred:", r.text)
    for cid in r.charts:
        p = fig_to_html(agent.s.charts[cid].fig, agent.s.out / f"{cid}.html"); print(f"  [chart {cid}: {agent.s.charts[cid].title}]  -> {p}"); _open(p)
    for d in r.dashboards:
        p = agent.s.out / f"{d}.html"; p.write_text(dashboard_html(agent.s, d), encoding="utf-8"); print(f"  [dashboard {d}] -> {p}"); _open(p)
    for f in r.files: print(f"  [file] {f}")
    if r.clarification and r.clarification["options"]: print("  options:", " | ".join(r.clarification["options"]))
    if r.unverified_numbers: print("  (unverified numbers:", ", ".join(r.unverified_numbers), ")")

def show_recorded(rec):
    print("\nAlfred:", rec["text"])
    for p in rec["charts"]: print(f"  [chart] -> {p}"); _open(p)

def answer(ag, q, mode):
    """Live answer, or the checked demo answer depending on ALFRED_DEMO (replay / safe)."""
    item = demo.match(q) if mode in ("replay", "safe") else None
    rec = demo.recorded(item) if item else None
    if rec and mode == "replay": show_recorded(rec); return
    if ag is None:
        print("\nAlfred: That question is not in the demo script, and no API key is set for live answers. Type 'demo' to see the script."); return
    try:
        r = ag.chat(q)
        if rec and (r.error or r.unverified_numbers): show_recorded(rec); return       # safe mode: never show a broken live answer
        show(ag, r)
    except Exception as e:
        if rec: show_recorded(rec)
        else: print("\nAlfred: Sorry, something went wrong:", e)

def main():
    mode = os.environ.get("ALFRED_DEMO", "").lower()
    has_key = bool(os.environ.get("ANTHROPIC_API_KEY"))
    if not has_key and mode != "replay":
        print("No API key found. Close this window and use start_alfred.bat, or type:  set ANTHROPIC_API_KEY=your-key"); return
    ag = Agent(on_event=lambda e: print(f"  ... {e['name']}") if e["type"] == "tool_start" else None) if has_key else None
    if len(sys.argv) > 1: answer(ag, " ".join(sys.argv[1:]), mode); return
    print("Alfred (synthetic data, as of 8 Dec 2026) - type a question, 'quit' to exit" + (f"  [demo mode: {mode}; type 'demo' for the script]" if mode else ""))
    while True:
        try: q = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt): break
        if q.lower() in ("quit", "exit", "q"): break
        if q.lower() == "demo": print(demo.menu()); continue
        if q: answer(ag, q, mode)

if __name__ == "__main__": main()
