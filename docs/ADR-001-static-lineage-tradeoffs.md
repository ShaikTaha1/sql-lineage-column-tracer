# ADR-001: Static Regex/CTE SQL Lineage Resolution

- **Status:** Accepted
- **Owner:** Taha Shaik
- **Scope:** `sql-lineage-column-tracer`

## Context

Data engineers frequently need fast CI impact analysis before renaming a staging column or deprecating a warehouse table, without spinning up a live Snowflake/Databricks catalog or heavyweight JVM parser.

## Decision

Parse DDL/DML statements statically via comment stripping, semicolon splitting, CTE extraction (`WITH name AS (...)`), alias mapping, and BFS impact traversal. When a `SELECT` expression references a CTE alias, resolve it back to the CTE's real underlying source table(s) so column-level lineage connects end-to-end across CTE boundaries.

## Trade-Offs & Limitations

- Zero external dependencies and sub-millisecond execution on typical project folders.
- Regex parsing does not replace a full dialect AST (e.g., `sqlglot` / `sqlfluff`) for deeply nested subqueries, lateral flattens, or `SELECT *` expansion without catalog schemas.
