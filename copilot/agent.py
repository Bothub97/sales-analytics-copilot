"""Text-to-SQL agent (reused from the UPI Analytics Agent): question -> SQL -> guard -> execute -> self-correct -> answer."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

import duckdb
import pandas as pd

from . import llm, sql_guard
from .data import DB_PATH
from .schema import FEW_SHOT, SCHEMA

SYSTEM = (
    "You are a senior data analyst. Write ONE DuckDB SQL query that answers the user's question "
    "using only the tables and columns below. Return only the SQL inside a ```sql block, no explanation.\n\n"
    + SCHEMA
)


@dataclass
class Result:
    question: str
    sql: str = ""
    rows: pd.DataFrame | None = None
    answer: str = ""
    attempts: int = 0
    errors: list[str] = field(default_factory=list)
    latency_s: float = 0.0

    @property
    def ok(self) -> bool:
        return self.rows is not None


class SQLAgent:
    def __init__(self, db_path: Path = DB_PATH, model: str = llm.MODEL, max_retries: int = 2):
        if not Path(db_path).exists():
            raise FileNotFoundError(f"{db_path} not found - run: python -m copilot.data")
        self.con = duckdb.connect(str(db_path), read_only=True)
        self.model = model
        self.max_retries = max_retries

    def _messages(self, question: str) -> list[dict]:
        msgs = [{"role": "system", "content": SYSTEM}]
        for q, s in FEW_SHOT:
            msgs += [{"role": "user", "content": q}, {"role": "assistant", "content": f"```sql\n{s}\n```"}]
        msgs.append({"role": "user", "content": question})
        return msgs

    def run_sql(self, sql: str) -> pd.DataFrame:
        return self.con.execute(sql_guard.check(sql)).fetchdf()

    def ask(self, question: str, explain: bool = True) -> Result:
        t0 = time.perf_counter()
        res = Result(question)
        msgs = self._messages(question)
        for attempt in range(1, self.max_retries + 2):
            res.attempts = attempt
            reply = llm.chat(msgs, model=self.model)
            res.sql = llm.extract_sql(reply)
            try:
                res.rows = self.run_sql(res.sql)
                break
            except (sql_guard.UnsafeSQL, duckdb.Error) as e:
                err = f"{type(e).__name__}: {e}".splitlines()[0][:400]
                res.errors.append(err)
                # self-correction: show the model its query and the database error
                msgs += [
                    {"role": "assistant", "content": f"```sql\n{res.sql}\n```"},
                    {"role": "user", "content": f"That query failed with: {err}\nFix it and return only the corrected SQL."},
                ]
        if res.ok and explain:
            preview = res.rows.head(20).to_string(index=False)
            res.answer = llm.chat(
                [{"role": "system", "content": "Answer the question in 1-3 plain sentences using only the result table. Do not invent numbers."},
                 {"role": "user", "content": f"Question: {question}\n\nResult:\n{preview}"}],
                model=self.model,
            )
        res.latency_s = round(time.perf_counter() - t0, 2)
        return res
