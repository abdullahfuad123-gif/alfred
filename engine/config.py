import os
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("ALFRED_DB", ROOT / "data" / "alfred.duckdb"))
KNOWLEDGE_DIR = Path(os.environ.get("ALFRED_KNOWLEDGE", ROOT / "knowledge"))
OUTPUT_DIR = Path(os.environ.get("ALFRED_OUTPUT", ROOT / "outputs"))
MODEL = os.environ.get("ALFRED_MODEL", "claude-sonnet-5-5")          # change to any model your key can use
MAX_TOKENS = int(os.environ.get("ALFRED_MAX_TOKENS", "8000"))     # answers with tables are token-heavy; only what is written is billed
MAX_STEPS = int(os.environ.get("ALFRED_MAX_STEPS", "14"))            # tool-use iterations per user turn
SQL_TIMEOUT_S = int(os.environ.get("ALFRED_SQL_TIMEOUT", "40"))
SQL_MAX_ROWS = 200_000                                               # rows kept per result (in memory)
PREVIEW_ROWS = 30                                                    # rows shown to the model per result
PREVIEW_CHARS = 7000
AUDIT = os.environ.get("ALFRED_AUDIT", "1") == "1"                  # number-audit self-check
REVIEW = os.environ.get("ALFRED_REVIEW", "1") == "1"                # final editor pass: fix contradictions, enforce length
REVIEW_MODEL = os.environ.get("ALFRED_REVIEW_MODEL", MODEL)
