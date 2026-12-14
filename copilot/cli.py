"""python -m copilot.cli "Which region had the highest revenue in 2024?" """
import sys

from .agent import SQLAgent

if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or "Which region had the highest revenue in 2024?"
    r = SQLAgent().ask(q)
    print("SQL:\n" + r.sql + "\n")
    print(r.rows.to_string(index=False) if r.ok else f"Failed: {r.errors}")
    print("\nAnswer:", r.answer, f"\n({r.attempts} attempt(s), {r.latency_s}s)")
