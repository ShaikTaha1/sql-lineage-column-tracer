import unittest
from pathlib import Path

from sql_lineage.parser import build_lineage_graph, to_mermaid, trace_impact

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_sql"


class TestSqlLineage(unittest.TestCase):
    def test_extracts_tables_ctes_excluded_and_column_lineage(self) -> None:
        graph = build_lineage_graph(SAMPLE_DIR)
        self.assertIn("raw.orders", graph["tables"])
        self.assertNotIn("enriched", graph["tables"])
        impact = trace_impact(graph, "stg_orders")
        self.assertEqual(impact["upstream_tables"], ["raw.orders"])
        self.assertEqual(impact["downstream_tables"], ["fact_orders", "mart_daily_revenue"])
        col_targets = {e["target_column"] for e in graph["column_edges"]}
        self.assertIn("mart_daily_revenue.daily_revenue", col_targets)
        self.assertIn("fact_orders.revenue_usd", col_targets)

    def test_mermaid_export(self) -> None:
        graph = build_lineage_graph(SAMPLE_DIR)
        mmd = to_mermaid(graph)
        self.assertTrue(mmd.startswith("flowchart LR"))
        self.assertIn("fact_orders", mmd)


if __name__ == "__main__":
    unittest.main()
