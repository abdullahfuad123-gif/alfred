from dataclasses import dataclass, field
from typing import Any
import pandas as pd
from .sql_tool import SQLRunner
from .charts import ColorBook
from .config import OUTPUT_DIR

@dataclass
class Chart:
    id: str; fig: Any; spec: dict; title: str; result_id: str

class Session:
    """Everything one analyst conversation needs: DB connection, stored results, charts, history."""
    def __init__(self, runner: SQLRunner | None = None, theme: str = "light"):
        self.sql = runner or SQLRunner()
        self.as_of = str(self.sql.as_of)
        self.theme = theme
        self.results: dict[str, pd.DataFrame] = {}
        self.result_sql: dict[str, str] = {}
        self.charts: dict[str, Chart] = {}
        self.colors = ColorBook()
        self.messages: list[dict] = []
        self.files: list[str] = []
        self.dashboards: dict[str, dict] = {}
        self.out = OUTPUT_DIR; self.out.mkdir(parents=True, exist_ok=True)
        self._n = {"r": 0, "c": 0, "d": 0}

    def new_id(self, kind: str) -> str:
        self._n[kind] += 1; return f"{kind}{self._n[kind]}"

    def human_date(self) -> str:
        import datetime as dt
        return dt.date.fromisoformat(self.as_of).strftime("%d %b %Y").lstrip("0")
