"""Edge-case tests for SQL lineage parsing (comments, aliases, INSERT INTO, unknown targets)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from sql_lineage.parser import build_lineage_graph, trace_impact


class TestLineageEdgeCases(unittest.TestCase):
    def test_ignores_commented_out_joins_and_handles_insert_into(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sql_dir = Path(tmp)
            (sql_dir / "job.sql").write_text(
                """
                -- FROM ghost_table
                /* JOIN another_ghost ON 1=1 */
                INSERT INTO gold.revenue
                SELECT s.day AS day, s.amt AS total_amt
                FROM silver.orders s;
                """,
                encoding="utf-8",
            )
            g = build_lineage_graph(sql_dir)
            self.assertNotIn("ghost_table", g["tables"])
            self.assertNotIn("another_ghost", g["tables"])
            impact = trace_impact(g, "silver.orders")
            self.assertEqual(impact["downstream_tables"], ["gold.revenue"])

    def test_unknown_target_returns_empty_impact(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            g = build_lineage_graph(Path(tmp))
            impact = trace_impact(g, "nonexistent")
            self.assertEqual(impact["upstream_tables"], [])
            self.assertEqual(impact["downstream_tables"], [])


if __name__ == "__main__":
    unittest.main()
