"""Static SQL parser extracting table/CTE/column lineage and Mermaid graphs."""

from __future__ import annotations

import re
from collections import deque
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

_COMMENT_RE = re.compile(r"--[^\n]*|/\*.*?\*/", re.DOTALL)
_TARGET_RE = re.compile(
    r"\b(?:CREATE\s+(?:OR\s+REPLACE\s+)?(?:TEMP(?:ORARY)?\s+)?(?:TABLE|VIEW)\s+(?:IF\s+NOT\s+EXISTS\s+)?|INSERT\s+(?:INTO|OVERWRITE\s+TABLE)\s+)([`\"\w.]+)",
    re.IGNORECASE,
)
_CTE_RE = re.compile(r"(?:\bWITH|,)\s*([`\"\w]+)\s+AS\s*\(", re.IGNORECASE)
_FROM_JOIN_RE = re.compile(
    r"\b(?:FROM|JOIN)\s+([`\"\w.]+)(?:\s+(?:AS\s+)?([a-zA-Z_]\w*))?",
    re.IGNORECASE,
)
_SELECT_BLOCK_RE = re.compile(r"\bSELECT\s+(.*?)\s+\bFROM\b", re.IGNORECASE | re.DOTALL)
_SQL_KEYWORDS = frozenset({"WHERE", "GROUP", "ORDER", "HAVING", "LIMIT", "JOIN", "INNER", "LEFT", "RIGHT", "FULL", "CROSS", "ON", "UNION", "SET", "VALUES", "SELECT"})
_COL_REF_RE = re.compile(r"\b([a-zA-Z_]\w*)\.([a-zA-Z_]\w*)\b")


def _clean_ident(raw: str) -> str:
    return raw.strip().strip('`"').lower()


def strip_comments(sql: str) -> str:
    return _COMMENT_RE.sub(" ", sql)


def split_statements(sql: str) -> list[str]:
    return [stmt.strip() for stmt in strip_comments(sql).split(";") if stmt.strip()]


def _split_select_items(select_clause: str) -> list[str]:
    items: list[str] = []
    depth = 0
    current: list[str] = []
    for ch in select_clause:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch == "," and depth == 0:
            items.append("".join(current).strip())
            current = []
            continue
        current.append(ch)
    if current:
        items.append("".join(current).strip())
    return [i for i in items if i]


@dataclass(frozen=True)
class StatementLineage:
    source_file: str
    target: str
    sources: tuple[str, ...]
    column_edges: tuple[dict[str, Any], ...]


_CTE_BLOCK_RE = re.compile(
    r"(?:\bWITH|,)\s*([`\"\w]+)\s+AS\s*\(([^)]*)\)",
    re.IGNORECASE | re.DOTALL,
)


def parse_statement(stmt: str, source_file: str) -> StatementLineage | None:
    target_match = _TARGET_RE.search(stmt)
    if not target_match:
        return None
    target = _clean_ident(target_match.group(1))
    ctes = {_clean_ident(m.group(1)) for m in _CTE_RE.finditer(stmt)}
    cte_sources: dict[str, list[str]] = {}
    for m in _CTE_BLOCK_RE.finditer(stmt):
        cte_name = _clean_ident(m.group(1))
        cte_body = m.group(2)
        srcs = [_clean_ident(fm.group(1)) for fm in _FROM_JOIN_RE.finditer(cte_body) if not fm.group(1).startswith("(")]
        cte_sources[cte_name] = [s for s in srcs if s not in ctes]

    alias_map: dict[str, str] = {}
    real_sources: list[str] = []
    for m in _FROM_JOIN_RE.finditer(stmt):
        table = _clean_ident(m.group(1))
        if table.startswith("("):
            continue
        alias_raw = m.group(2)
        if alias_raw and alias_raw.upper() not in _SQL_KEYWORDS:
            alias_map[alias_raw.lower()] = table
        if table not in ctes and table != target and table not in real_sources:
            real_sources.append(table)

    column_edges: list[dict[str, Any]] = []
    select_matches = list(_SELECT_BLOCK_RE.finditer(stmt))
    if select_matches:
        final_select = select_matches[-1].group(1)
        for item in _split_select_items(final_select):
            if item.strip() == "*":
                continue
            as_match = re.search(r"\bAS\s+([`\"\w]+)\s*$", item, re.IGNORECASE)
            if as_match:
                out_col = _clean_ident(as_match.group(1))
                expr = item[: as_match.start()]
            else:
                tail = item.strip().split()[-1]
                out_col = _clean_ident(tail.split(".")[-1])
                expr = item

            inputs: list[str] = []
            for qualifier, col in _COL_REF_RE.findall(expr):
                resolved = alias_map.get(qualifier.lower(), qualifier.lower())
                if resolved in ctes:
                    for underlying in cte_sources.get(resolved, []):
                        ref = f"{underlying}.{col.lower()}"
                        if ref not in inputs:
                            inputs.append(ref)
                else:
                    ref = f"{resolved}.{col.lower()}"
                    if ref not in inputs:
                        inputs.append(ref)
            if not inputs and len(real_sources) == 1:
                bare_col = _clean_ident(expr.strip().split(".")[-1])
                if re.fullmatch(r"[a-z_]\w*", bare_col):
                    inputs.append(f"{real_sources[0]}.{bare_col}")

            if out_col and inputs:
                column_edges.append({"target_column": f"{target}.{out_col}", "source_columns": inputs})

    return StatementLineage(
        source_file=source_file,
        target=target,
        sources=tuple(real_sources),
        column_edges=tuple(column_edges),
    )


def build_lineage_graph(sql_dir: Path) -> dict[str, Any]:
    statements: list[StatementLineage] = []
    downstream: dict[str, set[str]] = {}
    upstream: dict[str, set[str]] = {}
    column_lineage: list[dict[str, Any]] = []

    for sql_file in sorted(sql_dir.rglob("*.sql")):
        text = sql_file.read_text(encoding="utf-8")
        for stmt in split_statements(text):
            parsed = parse_statement(stmt, sql_file.name)
            if parsed is None:
                continue
            statements.append(parsed)
            upstream.setdefault(parsed.target, set()).update(parsed.sources)
            for src in parsed.sources:
                downstream.setdefault(src, set()).add(parsed.target)
            column_lineage.extend(parsed.column_edges)

    edges = sorted({(src, tgt) for src, targets in downstream.items() for tgt in targets})
    return {
        "tables": sorted(set(upstream.keys()) | set(downstream.keys())),
        "table_edges": [{"source": s, "target": t} for s, t in edges],
        "upstream_map": {k: sorted(v) for k, v in sorted(upstream.items())},
        "downstream_map": {k: sorted(v) for k, v in sorted(downstream.items())},
        "column_edges": column_lineage,
        "statements": [asdict(s) for s in statements],
    }


def trace_impact(graph: dict[str, Any], target: str) -> dict[str, Any]:
    key = _clean_ident(target)

    def _bfs(adj: dict[str, list[str]]) -> list[str]:
        seen = {key}
        order: list[str] = []
        queue = deque([key])
        while queue:
            node = queue.popleft()
            for nxt in adj.get(node, []):
                if nxt not in seen:
                    seen.add(nxt)
                    order.append(nxt)
                    queue.append(nxt)
        return order

    col_matches = [
        edge
        for edge in graph["column_edges"]
        if edge["target_column"] == key or key in edge["source_columns"]
    ]
    return {
        "target": key,
        "upstream_tables": _bfs(graph["upstream_map"]),
        "downstream_tables": _bfs(graph["downstream_map"]),
        "matching_column_edges": col_matches,
    }


def to_mermaid(graph: dict[str, Any]) -> str:
    lines = ["flowchart LR"]
    for edge in graph["table_edges"]:
        s = edge["source"].replace(".", "_")
        t = edge["target"].replace(".", "_")
        lines.append(f'    {s}["{edge["source"]}"] --> {t}["{edge["target"]}"]')
    return "\n".join(lines) + "\n"
