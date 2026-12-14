"""Schema description and few-shot examples given to the LLM."""

SCHEMA = """
DuckDB database with 4 tables (synthetic B2B sales, Jan 2023 - Dec 2024, amounts in USD):

orders(
  order_id BIGINT,
  order_date DATE,          -- month = strftime(order_date, '%Y-%m'); year = year(order_date)
  customer_id VARCHAR,      -- joins customers.customer_id
  rep_id VARCHAR,           -- sales rep, joins reps.rep_id
  product_id VARCHAR,       -- joins products.product_id
  region VARCHAR,           -- 'North', 'South', 'East', 'West', 'Central'
  channel VARCHAR,          -- 'Direct', 'Partner', 'Online'
  quantity INTEGER,
  unit_price DOUBLE,        -- list price per unit
  discount_pct DOUBLE,      -- 0-30
  revenue DOUBLE,           -- quantity * unit_price * (1 - discount_pct/100)
  cost DOUBLE,
  profit DOUBLE             -- revenue - cost
)
products(product_id VARCHAR, product_name VARCHAR, category VARCHAR, list_price DOUBLE, unit_cost DOUBLE)
  -- category: 'Software', 'Cloud Services', 'Hardware', 'Support Plans', 'Training'
customers(customer_id VARCHAR, customer_name VARCHAR, segment VARCHAR, region VARCHAR)
  -- segment: 'Enterprise', 'SMB', 'Consumer'
reps(rep_id VARCHAR, rep_name VARCHAR, region VARCHAR)

Conventions:
- sales / revenue means SUM(revenue); "how many orders" means COUNT(*)
- profit margin % = 100.0 * SUM(profit) / SUM(revenue)
- average order value = SUM(revenue) / COUNT(*)
- share % = 100.0 * group revenue / total revenue
- round money to 2 decimals and percentages to 2 decimals
- "X by Y", "for each Y", "per Y", "each Y" = a breakdown: return EVERY group, never add LIMIT
- only "which X has the highest/most ..." (a single answer) uses ORDER BY ... DESC LIMIT 1
- "top N" means ORDER BY ... DESC LIMIT N
- product category comes from products: JOIN products p ON o.product_id = p.product_id
- customer segment comes from customers: JOIN customers c ON o.customer_id = c.customer_id
- quarters: 'Q' || quarter(order_date)  (strftime has no quarter format)
- share of total: divide by a scalar subquery of the total with the same filters,
  e.g. 100.0 * SUM(o.revenue) / (SELECT SUM(revenue) FROM orders WHERE year(order_date) = 2024)
- compare two periods in ONE GROUP BY with FILTER, never self-joins:
  SUM(revenue) FILTER (WHERE year(order_date) = 2024) and SUM(revenue) FILTER (WHERE year(order_date) = 2023)
- growth % = 100.0 * (current - previous) / previous
""".strip()

FEW_SHOT = [
    (
        "What is the monthly revenue in 2024?",
        "SELECT strftime(order_date, '%Y-%m') AS month, ROUND(SUM(revenue), 2) AS revenue\n"
        "FROM orders\nWHERE year(order_date) = 2024\nGROUP BY month\nORDER BY month",
    ),
    (
        "Profit margin by customer segment",
        "SELECT c.segment, ROUND(100.0 * SUM(o.profit) / SUM(o.revenue), 2) AS margin_pct\n"
        "FROM orders o JOIN customers c ON o.customer_id = c.customer_id\n"
        "GROUP BY c.segment\nORDER BY margin_pct DESC",
    ),
    (
        "Revenue change of each channel from 2023 to 2024 in percent",
        "SELECT channel,\n"
        "  ROUND(100.0 * (SUM(revenue) FILTER (WHERE year(order_date) = 2024)\n"
        "    - SUM(revenue) FILTER (WHERE year(order_date) = 2023))\n"
        "    / SUM(revenue) FILTER (WHERE year(order_date) = 2023), 2) AS change_pct\n"
        "FROM orders\nGROUP BY channel\nORDER BY change_pct DESC",
    ),
]
