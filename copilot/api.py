"""FastAPI app: dashboard page + JSON endpoints + natural-language /ask."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import dashboard
from .agent import SQLAgent

app = FastAPI(title="Sales Analytics Copilot", version="1.0")
STATIC = Path(__file__).resolve().parent / "static"
_agent: SQLAgent | None = None


def agent() -> SQLAgent:
    global _agent
    if _agent is None:
        _agent = SQLAgent()
    return _agent


class Ask(BaseModel):
    question: str
    explain: bool = True


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/dashboard")
def get_dashboard(year: int = 2024):
    if year not in (2023, 2024):
        raise HTTPException(400, "year must be 2023 or 2024")
    return dashboard.load(agent().con, year)


@app.get("/api/insights")
def get_insights(year: int = 2024):
    return {"year": year, **dashboard.insight_summary(dashboard.load(agent().con, year))}


@app.post("/api/ask")
def ask(body: Ask):
    if not body.question.strip():
        raise HTTPException(400, "question is empty")
    r = agent().ask(body.question, explain=body.explain)
    return {
        "question": r.question, "sql": r.sql, "ok": r.ok, "answer": r.answer,
        "columns": list(r.rows.columns) if r.ok else [],
        "rows": r.rows.head(50).astype(object).where(r.rows.head(50).notna(), None).values.tolist() if r.ok else [],
        "attempts": r.attempts, "errors": r.errors, "latency_s": r.latency_s,
    }
