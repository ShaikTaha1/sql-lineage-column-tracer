"""CLI for static SQL lineage analysis."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .parser import build_lineage_graph, to_mermaid, trace_impact


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sql-lineage", description="Extract SQL table & column lineage.")
    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="Scan SQL directory and emit lineage.json + lineage.mmd.")
    scan.add_argument("--sql-dir", type=Path, required=True)
    scan.add_argument("--out", type=Path, default=Path("artifacts"))

    impact = sub.add_parser("impact", help="Trace upstream/downstream impact for a table or column.")
    impact.add_argument("--sql-dir", type=Path, required=True)
    impact.add_argument("--target", required=True)

    args = parser.parse_args(argv)
    graph = build_lineage_graph(args.sql_dir)
    if args.command == "scan":
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "lineage.json").write_text(json.dumps(graph, indent=2) + "\n", encoding="utf-8")
        (args.out / "lineage.mmd").write_text(to_mermaid(graph), encoding="utf-8")
        print(json.dumps({"tables": len(graph["tables"]), "table_edges": len(graph["table_edges"]), "column_edges": len(graph["column_edges"])}, indent=2))
        return 0

    print(json.dumps(trace_impact(graph, args.target), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
