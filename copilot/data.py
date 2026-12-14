"""Synthetic B2B sales dataset (Jan 2023 - Dec 2024) written to data/sales.duckdb.

Planted stories the dashboard / agent should surface:
- steady growth (~2.5%/month) with a Q4 peak every year
- South region revenue falls ~25% from Jul 2024 (lost enterprise accounts)
- Software has the highest margin, Hardware the lowest
- higher discounts cut profit margin; rep R07 discounts the most
"""
from __future__ import annotations

import argparse
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "sales.duckdb"

REGIONS = ["North", "South", "East", "West", "Central"]
CATEGORIES = {  # category: (price range, cost ratio)
    "Software": ((300, 4000), 0.25),
    "Cloud Services": ((200, 3000), 0.45),
    "Hardware": ((150, 2500), 0.78),
    "Support Plans": ((100, 1500), 0.40),
    "Training": ((80, 900), 0.35),
}
SEGMENTS = {"Enterprise": 0.2, "SMB": 0.5, "Consumer": 0.3}
SEG_QTY = {"Enterprise": 12, "SMB": 4, "Consumer": 1.5}
CHANNELS = ["Direct", "Partner", "Online"]


def build(n_orders: int = 200_000, seed: int = 7, db_path: Path = DB_PATH) -> Path:
    rng = np.random.default_rng(seed)

    # products
    rows = []
    for cat, ((lo, hi), cost_ratio) in CATEGORIES.items():
        for i in range(1, 9):
            price = float(round(rng.uniform(lo, hi), -1))
            rows.append((f"P{len(rows)+1:03d}", f"{cat} {i:02d}", cat, price,
                         round(price * cost_ratio * rng.uniform(0.9, 1.1), 2)))
    products = pd.DataFrame(rows, columns=["product_id", "product_name", "category", "list_price", "unit_cost"])

    # reps: 3 per region
    reps = pd.DataFrame({
        "rep_id": [f"R{i:02d}" for i in range(1, 16)],
        "rep_name": [f"Sales Rep {i:02d}" for i in range(1, 16)],
        "region": [r for r in REGIONS for _ in range(3)],
    })

    # customers
    n_cust = 3000
    customers = pd.DataFrame({
        "customer_id": [f"C{i:04d}" for i in range(1, n_cust + 1)],
        "customer_name": [f"Customer {i:04d}" for i in range(1, n_cust + 1)],
        "segment": rng.choice(list(SEGMENTS), n_cust, p=list(SEGMENTS.values())),
        "region": rng.choice(REGIONS, n_cust, p=[0.24, 0.22, 0.2, 0.2, 0.14]),
    })

    # order dates: growth + Q4 seasonality
    months = pd.period_range("2023-01", "2024-12", freq="M")
    w = np.array([1.025 ** i * (1.35 if m.month in (10, 11, 12) else 1.0) for i, m in enumerate(months)])
    m_idx = rng.choice(len(months), n_orders, p=w / w.sum())
    start = months[m_idx].to_timestamp().values
    days = rng.integers(0, 28, n_orders).astype("timedelta64[D]")
    order_date = pd.to_datetime(start + days)

    cust = customers.sample(n_orders, replace=True, random_state=seed).reset_index(drop=True)
    # South loses enterprise customers from Jul 2024: drop most of those orders
    lost = (cust.region.values == "South") & (cust.segment.values == "Enterprise") & (order_date >= "2024-07-01")
    keep = ~(lost & (rng.random(n_orders) < 0.85))
    cust, order_date = cust[keep].reset_index(drop=True), order_date[keep]
    n = len(cust)

    prod = products.sample(n, replace=True, random_state=seed + 1).reset_index(drop=True)
    rep_ids = np.array([rng.choice(reps.rep_id[reps.region == r].values) for r in cust.region.values])
    qty = np.maximum(1, rng.poisson([SEG_QTY[s] for s in cust.segment.values]))
    disc = rng.choice([0, 5, 10, 15, 20], n, p=[0.35, 0.25, 0.2, 0.12, 0.08]).astype(float)
    disc[rep_ids == "R07"] = rng.choice([10, 15, 20, 25, 30], (rep_ids == "R07").sum())
    revenue = np.round(qty * prod.list_price.values * (1 - disc / 100), 2)
    cost = np.round(qty * prod.unit_cost.values, 2)

    orders = pd.DataFrame({
        "order_id": np.arange(1, n + 1),
        "order_date": order_date.date,
        "customer_id": cust.customer_id.values,
        "rep_id": rep_ids,
        "product_id": prod.product_id.values,
        "region": cust.region.values,
        "channel": rng.choice(CHANNELS, n, p=[0.45, 0.30, 0.25]),
        "quantity": qty,
        "unit_price": prod.list_price.values,
        "discount_pct": disc,
        "revenue": revenue,
        "cost": cost,
        "profit": np.round(revenue - cost, 2),
    }).sort_values("order_date").reset_index(drop=True)
    orders["order_id"] = np.arange(1, n + 1)

    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    con = duckdb.connect(str(db_path))
    for name, df in {"orders": orders, "products": products, "customers": customers, "reps": reps}.items():
        con.register("df", df)
        con.execute(f"CREATE TABLE {name} AS SELECT * FROM df")
        con.unregister("df")
    con.execute("ALTER TABLE orders ALTER order_date TYPE DATE")
    con.close()
    return db_path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--orders", type=int, default=200_000)
    a = ap.parse_args()
    p = build(a.orders)
    con = duckdb.connect(str(p), read_only=True)
    print(p, con.execute("SELECT COUNT(*), ROUND(SUM(revenue)), ROUND(100*SUM(profit)/SUM(revenue),1) FROM orders").fetchone())
