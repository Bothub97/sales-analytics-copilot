"""Fixed dashboard queries (KPIs and charts) plus an LLM-written insight summary."""
from __future__ import annotations

import re

import duckdb

from . import llm

QUERIES = {
    "kpis": """
        SELECT ROUND(SUM(revenue), 0) AS revenue, ROUND(SUM(profit), 0) AS profit,
               ROUND(100.0 * SUM(profit) / SUM(revenue), 1) AS margin_pct,
               COUNT(*) AS orders, ROUND(SUM(revenue) / COUNT(*), 0) AS avg_order_value
        FROM orders WHERE year(order_date) = {year}""",
    "kpis_prev": """
        SELECT ROUND(SUM(revenue), 0) AS revenue, ROUND(SUM(profit), 0) AS profit,
               ROUND(100.0 * SUM(profit) / SUM(revenue), 1) AS margin_pct,
               COUNT(*) AS orders, ROUND(SUM(revenue) / COUNT(*), 0) AS avg_order_value
        FROM orders WHERE year(order_date) = {year} - 1""",
    "monthly": """
        SELECT strftime(order_date, '%Y-%m') AS month, ROUND(SUM(revenue), 0) AS revenue,
               ROUND(SUM(profit), 0) AS profit
        FROM orders GROUP BY month ORDER BY month""",
    "region_half": """
        SELECT region,
               ROUND(SUM(revenue) FILTER (WHERE month(order_date) <= 6), 0) AS h1,
               ROUND(SUM(revenue) FILTER (WHERE month(order_date) > 6), 0) AS h2,
               ROUND(100.0 * (SUM(revenue) FILTER (WHERE month(order_date) > 6)
                     - SUM(revenue) FILTER (WHERE month(order_date) <= 6))
                     / SUM(revenue) FILTER (WHERE month(order_date) <= 6), 1) AS h2_vs_h1_pct
        FROM orders WHERE year(order_date) = {year} GROUP BY region ORDER BY h2_vs_h1_pct""",
    "category": """
        SELECT p.category, ROUND(SUM(o.revenue), 0) AS revenue,
               ROUND(100.0 * SUM(o.profit) / SUM(o.revenue), 1) AS margin_pct
        FROM orders o JOIN products p USING (product_id)
        WHERE year(o.order_date) = {year} GROUP BY 1 ORDER BY revenue DESC""",
    "reps": """
        SELECT r.rep_id, r.region, ROUND(SUM(o.revenue), 0) AS revenue,
               ROUND(AVG(o.discount_pct), 1) AS avg_discount,
               ROUND(100.0 * SUM(o.profit) / SUM(o.revenue), 1) AS margin_pct
        FROM orders o JOIN reps r USING (rep_id)
        WHERE year(o.order_date) = {year} GROUP BY 1, 2 ORDER BY revenue DESC""",
    "segment_channel": """
        SELECT c.segment, o.channel, ROUND(SUM(o.revenue), 0) AS revenue
        FROM orders o JOIN customers c USING (customer_id)
        WHERE year(o.order_date) = {year} GROUP BY 1, 2 ORDER BY 1, 2""",
}


def load(con: duckdb.DuckDBPyConnection, year: int = 2024) -> dict:
    out = {}
    for name, sql in QUERIES.items():
        df = con.execute(sql.format(year=int(year))).fetchdf()
        out[name] = df.to_dict(orient="records")
    return out


def key_facts(data: dict) -> list[str]:
    """Compute the headline facts in Python so every number is exact."""
    k, p = data["kpis"][0], data["kpis_prev"][0]
    facts = []
    if p and p.get("revenue"):
        g = 100.0 * (k["revenue"] - p["revenue"]) / p["revenue"]
        facts.append(f"Revenue is ${k['revenue'] / 1e6:.1f}M, {g:+.1f}% versus the previous year; "
                     f"profit margin is {k['margin_pct']:.1f}%.")
    worst = min(data["region_half"], key=lambda r: r["h2_vs_h1_pct"])
    best = max(data["region_half"], key=lambda r: r["h2_vs_h1_pct"])
    facts.append(f"{worst['region']} is the weakest region: second-half revenue changed {worst['h2_vs_h1_pct']:+.1f}% "
                 f"versus the first half, while {best['region']} grew {best['h2_vs_h1_pct']:+.1f}%.")
    cats = sorted(data["category"], key=lambda r: r["margin_pct"])
    facts.append(f"{cats[-1]['category']} has the highest margin at {cats[-1]['margin_pct']:.1f}% and "
                 f"{cats[0]['category']} the lowest at {cats[0]['margin_pct']:.1f}%.")
    reps = data["reps"]
    top = max(reps, key=lambda r: r["avg_discount"])
    others = [r["margin_pct"] for r in reps if r is not top]
    facts.append(f"Rep {top['rep_id']} gives the highest average discount ({top['avg_discount']:.1f}%) and has a "
                 f"margin of {top['margin_pct']:.1f}% versus about {sum(others) / len(others):.1f}% for other reps.")
    return facts


_NUM = re.compile(r"\d+(?:\.\d+)?")


def numbers_grounded(text: str, facts: list[str]) -> bool:
    """True if every number in the LLM text appears in the facts (guards against invented figures)."""
    allowed = set(_NUM.findall(" ".join(facts).replace(",", "")))
    return all(n in allowed for n in _NUM.findall(text.replace(",", "")) if n not in {"1", "2", "3"})


def insight_summary(data: dict, model: str = llm.MODEL) -> dict:
    """LLM rewrites the computed facts as 3 business insights; falls back to the facts if it invents numbers."""
    facts = key_facts(data)
    prompt = (
        "Rewrite these sales facts as exactly 3 short bullet points for a sales manager, each with one "
        "recommended action. Copy every number exactly as written; do not add or calculate any new numbers.\n\n- "
        + "\n- ".join(facts)
    )
    text = llm.chat([{"role": "user", "content": prompt}], model=model, timeout=240)
    if numbers_grounded(text, facts):
        return {"insights": text, "grounded": True, "facts": facts}
    return {"insights": "- " + "\n- ".join(facts), "grounded": False, "facts": facts}
