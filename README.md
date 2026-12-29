# SQL Lineage & Column Tracer

[![CI](https://github.com/ShaikTaha1/sql-lineage-column-tracer/actions/workflows/ci.yml/badge.svg)](https://github.com/ShaikTaha1/sql-lineage-column-tracer/actions)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)

Zero-dependency static SQL analyzer that parses multi-statement warehouse scripts (`CREATE TABLE/VIEW AS SELECT`, `INSERT INTO ... SELECT`, `WITH` CTEs, joins, aliases) to build **table-level and column-level lineage graphs**, compute **upstream/downstream blast radius**, and export **JSON + Mermaid diagrams**.

## Example Output Graph

<p align="center">
  <img src="./assets/lineage-flow.svg" alt="Static SQL Lineage Flow" width="100%" />
</p>

```mermaid
flowchart LR
    raw_orders --> stg_orders
    stg_orders --> fact_orders
    dim_customer --> fact_orders
    fact_orders --> mart_daily_revenue
```

## Architecture Decision & Edge-Case Tests

- **ADR:** [`docs/ADR-001-static-lineage-tradeoffs.md`](docs/ADR-001-static-lineage-tradeoffs.md) — CTE resolution strategy, zero-dep trade-offs, and comparison to full AST parsers.
- **Edge-Case Tests:** [`tests/test_edge_cases.py`](tests/test_edge_cases.py) — commented-out joins ignored, `INSERT INTO`, and unknown targets (**4/4 tests passing**).
- **Governance:** [`SECURITY.md`](SECURITY.md) · [`CONTRIBUTING.md`](CONTRIBUTING.md)

## Quick Start

```bash
# Parse sample warehouse SQL folder and print JSON lineage summary
python3 -m sql_lineage.cli scan --sql-dir sample_sql --out artifacts

# Trace upstream & downstream impact of a table or column
python3 -m sql_lineage.cli impact --sql-dir sample_sql --target stg_orders

# Run automated tests
python3 -m unittest discover -s tests -v
```

## Upstream Cross-Check (`sqlglot`)

Run `python benchmarks/sqlglot_crosscheck.py` (requires optional `sqlglot`) to cross-verify physical source-table resolution against `sqlglot` AST parsing. Measured with `sqlglot 30.41.0`:

| Query | Match | `sql-lineage-column-tracer` | `sqlglot 30.41.0` |
|---|---|---|---|
| `cte_join` | `True` | `['raw.customers', 'raw.orders']` | `['raw.customers', 'raw.orders']` |
| `simple_select` | `True` | `['silver.orders']` | `['silver.orders']` |

Expanded parity check (4 query patterns including chained CTEs and 3-way joins) — all **4 / 4** match `sqlglot 30.41.0`:

| Query | Match | Resolved Source Tables |
|---|---|---|
| `cte_join` | `True` | `['raw.customers', 'raw.orders']` |
| `simple_select` | `True` | `['silver.orders']` |
| `chained_ctes` | `True` | `['raw.customers', 'raw.orders']` |
| `multi_join` | `True` | `['silver.customers', 'silver.orders', 'silver.products']` |
