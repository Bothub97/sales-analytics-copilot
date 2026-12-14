# Evaluation results: `qwen3:1.7b`

- Questions: 20
- **Execution accuracy: 60%** (12/20)
- Valid SQL (ran without error): 90%
- Fixed by self-correction retry: 1
- Median latency: 6.3s

| Level | Correct |
|---|---|
| easy | 5/7 |
| medium | 4/8 |
| hard | 3/5 |

| # | Level | Question | Result |
|---|---|---|---|
| 1 | easy | How many orders are there in total? | PASS |
| 2 | easy | What is the total revenue? | FAIL |
| 3 | easy | What is the total profit in 2024? | PASS |
| 4 | easy | Total revenue by region | PASS |
| 5 | easy | How many orders came through each channel? | PASS |
| 6 | easy | Which region had the highest revenue in 2024? | PASS |
| 7 | easy | What is the average discount percentage across all orders? | FAIL |
| 8 | medium | Revenue by product category | PASS |
| 9 | medium | Profit margin percentage by product category | PASS |
| 10 | medium | Top 5 products by profit in 2024 | FAIL |
| 11 | medium | Revenue by customer segment in 2023 | FAIL |
| 12 | medium | Which sales rep gives the highest average discount? | PASS |
| 13 | medium | Monthly revenue of the South region in 2024 | PASS |
| 14 | medium | Average order value by channel | FAIL |
| 15 | medium | Quarterly revenue in 2024 | FAIL |
| 16 | hard | Revenue growth percentage of each region from 2023 to 2024 | PASS |
| 17 | hard | What share of 2024 revenue came from each product category? | FAIL |
| 18 | hard | Top 3 customers by revenue in the Enterprise segment | PASS |
| 19 | hard | For each sales rep, what is the profit margin in 2024? Show rep name and margin. | PASS |
| 20 | hard | Which region had the biggest revenue drop from the first half to the second half of 2024? | FAIL |
