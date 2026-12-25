# SQL Lineage & Column Tracer

[![CI](https://github.com/ShaikTaha1/sql-lineage-column-tracer/actions/workflows/ci.yml/badge.svg)](https://github.com/ShaikTaha1/sql-lineage-column-tracer/actions)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)

Zero-dependency static SQL analyzer that parses multi-statement warehouse scripts (`CREATE TABLE/VIEW AS SELECT`, `INSERT INTO ... SELECT`, `WITH` CTEs, joins, aliases) to build **table-level and column-level lineage graphs**, compute **upstream/downstream blast radius**, and export **JSON + Mermaid diagrams**.

## Example Output Graph

```mermaid
flowchart LR
    raw_orders --> stg_orders
    stg_orders --> fact_orders
    dim_customer --> fact_orders
    fact_orders --> mart_daily_revenue
```

## Quick Start

```bash
# Parse sample warehouse SQL folder and print JSON lineage summary
python3 -m sql_lineage.cli scan --sql-dir sample_sql --out artifacts

# Trace upstream & downstream impact of a table or column
python3 -m sql_lineage.cli impact --sql-dir sample_sql --target stg_orders

# Run automated tests
python3 -m unittest discover -s tests -v
```
