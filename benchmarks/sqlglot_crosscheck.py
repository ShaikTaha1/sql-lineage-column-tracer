"""Cross-check sql-lineage-column-tracer upstream source tables against sqlglot AST parsing.

Requires the optional `sqlglot` package (`pip install sqlglot`).
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import sqlglot
from sqlglot import exp

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sql_lineage.parser import build_lineage_graph

QUERIES = {
    "cte_join": """
        CREATE TABLE analytics.order_summary AS
        WITH clean_orders AS (
            SELECT o.order_id, o.customer_id, o.amount
            FROM raw.orders o
            WHERE o.status = 'PAID'
        )
        SELECT co.order_id, c.region, co.amount AS revenue_usd
        FROM clean_orders co
        JOIN raw.customers c ON co.customer_id = c.customer_id
    """,
    "simple_select": """
        CREATE TABLE mart.daily_rev AS
        SELECT d.order_date, SUM(d.amount) AS total_revenue
        FROM silver.orders d
        GROUP BY d.order_date
    """,
    "chained_ctes": """
        CREATE TABLE gold.customer_ltv AS
        WITH s1 AS (
            SELECT o.customer_id, o.amount FROM raw.orders o
        ),
        s2 AS (
            SELECT s1.customer_id, SUM(s1.amount) AS spend FROM s1 GROUP BY s1.customer_id
        )
        SELECT s2.customer_id, c.segment, s2.spend
        FROM s2
        LEFT JOIN raw.customers c ON s2.customer_id = c.customer_id
    """,
    "multi_join": """
        CREATE TABLE gold.order_enriched AS
        SELECT o.order_id, c.region, p.category, o.amount
        FROM silver.orders o
        JOIN silver.customers c ON o.customer_id = c.customer_id
        JOIN silver.products p ON o.product_id = p.product_id
    """,
}


def sqlglot_sources(sql: str) -> set[str]:
    tree = sqlglot.parse_one(sql)
    ctes = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    tables = set()
    for tbl in tree.find_all(exp.Table):
        name = ".".join(p for p in (tbl.catalog, tbl.db, tbl.name) if p).lower()
        if name and name not in ctes:
            tables.add(name)
    if isinstance(tree, exp.Create) and isinstance(tree.this, exp.Table):
        target = ".".join(p for p in (tree.this.catalog, tree.this.db, tree.this.name) if p).lower()
        tables.discard(target)
    return tables


def main() -> None:
    print(f"sqlglot {sqlglot.__version__}")
    for label, sql in QUERIES.items():
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            (tmp / "q.sql").write_text(sql, encoding="utf-8")
            g = build_lineage_graph(tmp)
        ours = {e["source"].lower() for e in g["table_edges"]}
        ref = sqlglot_sources(sql)
        print(f"{label:15s} | match={ours == ref} | ours={sorted(ours)} | sqlglot={sorted(ref)}")


if __name__ == "__main__":
    main()
