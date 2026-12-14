"""Execution-accuracy evaluation: does the agent's SQL return the same result as the gold SQL?

Usage: python -m eval.run_eval [--model qwen3:1.7b] [--limit N]
Writes eval/results_<model>.md and eval/results_<model>.csv
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
from pathlib import Path

import pandas as pd

from copilot.agent import SQLAgent

HERE = Path(__file__).resolve().parent


def _normalise(df: pd.DataFrame) -> list[tuple]:
    """Order- and column-name-insensitive comparison; numbers rounded to 2 dp."""
    def cell(v):
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return None
        if isinstance(v, (int, float)):
            return round(float(v), 2)
        return str(v)
    rows = [tuple(sorted((cell(v) for v in r), key=lambda x: (x is None, str(x)))) for r in df.itertuples(index=False)]
    return sorted(rows, key=str)


def same_result(pred: pd.DataFrame, gold: pd.DataFrame) -> bool:
    if pred.shape[0] != gold.shape[0]:
        return False
    if _normalise(pred) == _normalise(gold):
        return True
    # allow extra columns in the prediction if every gold column is present
    if pred.shape[1] > gold.shape[1]:
        gold_cols = [_normalise(gold.iloc[:, [i]]) for i in range(gold.shape[1])]
        pred_cols = [_normalise(pred.iloc[:, [j]]) for j in range(pred.shape[1])]
        return all(g in pred_cols for g in gold_cols)
    return False


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=None)
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()

    agent = SQLAgent(model=a.model) if a.model else SQLAgent()
    items = [json.loads(l) for l in (HERE / "questions.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    if a.limit:
        items = items[: a.limit]

    records = []
    for it in items:
        gold = agent.run_sql(it["sql"])
        r = agent.ask(it["question"], explain=False)
        correct = bool(r.ok and same_result(r.rows, gold))
        records.append({
            "id": it["id"], "level": it["level"], "question": it["question"], "correct": correct,
            "executed": r.ok, "attempts": r.attempts, "self_corrected": r.ok and r.attempts > 1,
            "latency_s": r.latency_s, "sql": r.sql.replace("\n", " "),
        })
        print(f"[{it['id']:>2}] {'PASS' if correct else 'FAIL'} {it['level']:<6} {r.latency_s:>5}s  {it['question']}")

    df = pd.DataFrame(records)
    model = re.sub(r"[^\w.-]", "_", agent.model)
    df.to_csv(HERE / f"results_{model}.csv", index=False)

    by_level = df.groupby("level")["correct"].agg(["sum", "count"])
    lines = [
        f"# Evaluation results: `{agent.model}`\n",
        f"- Questions: {len(df)}",
        f"- **Execution accuracy: {100 * df.correct.mean():.0f}%** ({df.correct.sum()}/{len(df)})",
        f"- Valid SQL (ran without error): {100 * df.executed.mean():.0f}%",
        f"- Fixed by self-correction retry: {int(df.self_corrected.sum())}",
        f"- Median latency: {statistics.median(df.latency_s):.1f}s\n",
        "| Level | Correct |", "|---|---|",
        *[f"| {lvl} | {int(r['sum'])}/{int(r['count'])} |" for lvl, r in by_level.reindex(['easy', 'medium', 'hard']).dropna().iterrows()],
        "", "| # | Level | Question | Result |", "|---|---|---|---|",
        *[f"| {r.id} | {r.level} | {r.question} | {'PASS' if r.correct else 'FAIL'} |" for r in df.itertuples()],
    ]
    (HERE / f"results_{model}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n" + "\n".join(lines[1:6]))


if __name__ == "__main__":
    main()
