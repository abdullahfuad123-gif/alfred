"""Tiny dependency-free knowledge search (TF-IDF over markdown sections).
Same scoring as scikit-learn's TfidfVectorizer(ngram_range=(1,2), sublinear_tf=True, stop_words="english") + cosine,
written in plain Python so the USB build doesn't need scikit-learn/scipy (about 180 MB)."""
import math, re
from collections import Counter
from pathlib import Path
from .config import KNOWLEDGE_DIR

STOP = frozenset("""a about above across after afterwards again against all almost alone along already also although always am among amongst amoungst amount an and another any anyhow anyone anything anyway anywhere are around as at back be became because become becomes becoming been before beforehand behind being below beside besides between beyond bill both bottom but by call can cannot cant co con could couldnt cry de describe detail do done down due during each eg eight either eleven else elsewhere empty enough etc even ever every everyone everything everywhere except few fifteen fifty fill find fire first five for former formerly forty found four from front full further get give go had has hasnt have he hence her here hereafter hereby herein hereupon hers herself him himself his how however hundred i ie if in inc indeed interest into is it its itself keep last latter latterly least less ltd made many may me meanwhile might mill mine more moreover most mostly move much must my myself name namely neither never nevertheless next nine no nobody none noone nor not nothing now nowhere of off often on once one only onto or other others otherwise our ours ourselves out over own part per perhaps please put rather re same see seem seemed seeming seems serious several she should show side since sincere six sixty so some somehow someone something sometime sometimes somewhere still such system take ten than that the their them themselves then thence there thereafter thereby therefore therein thereupon these they thick thin third this those though three through throughout thru thus to together too top toward towards twelve twenty two un under until up upon us very via was we well were what whatever when whence whenever where whereafter whereas whereby wherein whereupon wherever whether which while whither who whoever whole whom whose why will with within without would yet you your yours yourself yourselves""".split())
_TOK = re.compile(r"(?u)\b[\w&]{2,}\b")

def _terms(text):
    words = [w for w in _TOK.findall(text.lower()) if w not in STOP]
    return words + [a + " " + b for a, b in zip(words, words[1:])]

def _vec(text, idf):
    tf = Counter(t for t in _terms(text) if t in idf)
    v = {t: (1.0 + math.log(c)) * idf[t] for t, c in tf.items()}
    n = math.sqrt(sum(x * x for x in v.values())) or 1.0
    return {t: x / n for t, x in v.items()}

SYN = {"rsk": "rpk revenue passenger kilometres", "bsf": "booked seat factor", "fsf": "flown seat factor flown sf", "vly": "vs last year ly stly",
       "stly": "same time last year ly", "vlw": "vs last week", "od": "o&d origin destination", "pos": "point of sale", "poo": "point of origin",
       "dtd": "days to departure days out", "rbd": "booking class bucket fare class", "ems": "emd ancillary", "lf": "load factor", "sf": "seat factor load factor"}
_cache = {}

def _split(path: Path):
    text = path.read_text(encoding="utf-8")
    parts, head, buf = [], path.stem, []
    for line in text.splitlines():
        if re.match(r"^#{1,3} ", line):
            if buf: parts.append((head, "\n".join(buf).strip()))
            head, buf = line.lstrip("# ").strip(), [line]
        else: buf.append(line)
    if buf: parts.append((head, "\n".join(buf).strip()))
    return [(path.name, h, t) for h, t in parts if len(t) > 60]

def _load():
    if "v" in _cache: return _cache["v"]
    chunks = []
    for p in sorted(KNOWLEDGE_DIR.glob("*.md")): chunks += _split(p)
    # glossary bullets are their own chunks so single terms are found precisely
    extra = []
    for f, h, t in chunks:
        if f == "glossary.md":
            for line in t.splitlines():
                if line.startswith("- **"): extra.append((f, line.split("**")[1], line))
    chunks += extra
    docs = [f"{h} {h} {t}" for _, h, t in chunks]
    df = Counter(t for d in docs for t in set(_terms(d))); n = len(docs)
    idf = {t: math.log((1 + n) / (1 + c)) + 1.0 for t, c in df.items()}
    mat = [_vec(d, idf) for d in docs]
    _cache["v"] = (chunks, idf, mat); return _cache["v"]

def expand(q: str) -> str:
    out = [q]
    for w in re.findall(r"[\w&]+", q.lower()):
        if w in SYN: out.append(SYN[w])
    return " ".join(out)

def search(query: str, k: int = 4):
    chunks, idf, mat = _load()
    q = _vec(expand(query), idf)
    sims = [sum(w * d.get(t, 0.0) for t, w in q.items()) for d in mat]
    order = sorted(range(len(sims)), key=lambda i: -sims[i])
    res, seen = [], set()
    for i in order:
        if sims[i] < 0.04 or len(res) >= k: break
        f, h, t = chunks[i]
        if (f, h) in seen: continue
        seen.add((f, h)); res.append({"source": f, "section": h, "score": round(float(sims[i]), 3), "text": t[:1800]})
    return res

def read_doc(name: str) -> str:
    p = KNOWLEDGE_DIR / name
    return p.read_text(encoding="utf-8") if p.exists() else ""

def index_listing() -> str:
    return "\n".join(f"- {p.name}" for p in sorted(KNOWLEDGE_DIR.glob("*.md")))
