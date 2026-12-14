import duckdb
import pandas as pd
import pytest

from copilot import dashboard, sql_guard
from copilot.data import build
from eval.run_eval import same_result


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    p = build(n_orders=5_000, db_path=tmp_path_factory.mktemp("d") / "t.duckdb")
    c = duckdb.connect(str(p), read_only=True)
    yield c
    c.close()


@pytest.mark.parametrize("sql", ["DROP TABLE orders", "SELECT 1; DELETE FROM orders",
                                 "UPDATE orders SET revenue = 0", "SELECT * FROM read_csv('x.csv')"])
def test_guard_blocks_unsafe(sql):
    with pytest.raises(sql_guard.UnsafeSQL):
        sql_guard.check(sql)


def test_guard_adds_limit():
    assert sql_guard.check("SELECT * FROM orders").endswith("LIMIT 200")


def test_data_is_consistent(con):
    bad = con.execute("SELECT COUNT(*) FROM orders WHERE ABS(revenue - cost - profit) > 0.02").fetchone()[0]
    assert bad == 0
    assert con.execute("SELECT MIN(order_date) >= DATE '2023-01-01', MAX(order_date) <= DATE '2024-12-31' FROM orders").fetchone() == (True, True)


def test_dashboard_queries_run(con):
    d = dashboard.load(con, 2024)
    assert set(d) == set(dashboard.QUERIES)
    assert d["kpis"][0]["orders"] > 0 and len(d["region_half"]) == 5


def test_planted_story_south_drop():
    # full-size data: South must be the only region whose 2024 H2 revenue is below H1
    from copilot.data import DB_PATH
    if not DB_PATH.exists():
        pytest.skip("full dataset not built")
    c = duckdb.connect(str(DB_PATH), read_only=True)
    rows = {r["region"]: r["h2_vs_h1_pct"] for r in dashboard.load(c, 2024)["region_half"]}
    assert rows["South"] < 0 and all(v > 0 for k, v in rows.items() if k != "South")


def test_scorer_ignores_order_and_names():
    a = pd.DataFrame({"x": ["A", "B"], "y": [1.0, 2.0]})
    b = pd.DataFrame({"r": ["B", "A"], "rev": [2.004, 1.0]})
    assert same_result(a, b)


def test_key_facts_and_grounding(con):
    facts = dashboard.key_facts(dashboard.load(con, 2024))
    assert len(facts) == 4
    assert dashboard.numbers_grounded("Margin is " + facts[2].split("at ")[1], facts)
    assert not dashboard.numbers_grounded("Revenue grew 99.9% this year", facts)
