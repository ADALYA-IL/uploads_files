"""The 28 saved-table readers: explicit SELECTs with bound exact-period dates."""

import ast
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from validation_app import catalog, report_queries

PATH = Path(report_queries.__file__)
PERIOD = (date(2026, 11, 1), date(2026, 11, 30))


class ReportQueryTests(unittest.TestCase):
    def test_exactly_28_explicit_bound_select_functions(self):
        tree = ast.parse(PATH.read_text(encoding="utf-8"))
        functions = {
            node.name: node
            for node in tree.body
            if isinstance(node, ast.FunctionDef)
            and node.name.startswith("read_")
            and node.name != "read_table"
        }
        expected = {f"read_{catalog.table_name(*item)}" for item in catalog.TABLES}
        self.assertEqual(len(functions), 28)
        self.assertEqual(set(functions), expected)
        for name, function in functions.items():
            self.assertEqual(
                [a.arg for a in function.args.args], ["engine", "start_date", "end_date"]
            )
            strings = [
                n.value
                for n in ast.walk(function)
                if isinstance(n, ast.Constant) and isinstance(n.value, str)
            ]
            sql = next(
                value for value in strings
                if f"dwh_ds.validation_db.{name.removeprefix('read_')}" in value
            )
            if "_q06_assignments" in name:
                self.assertIn("SELECT r.year, r.month, r.detected_date", sql)
                self.assertNotIn("ORDER BY r.", sql)
                self.assertNotIn("r._validation_run_id", sql)
            else:
                self.assertIn("SELECT r.*", sql)
            self.assertIn(":period_start", sql)
            self.assertIn(":period_end", sql)
            self.assertIn('MAX("_validation_loaded_at_utc") DESC', sql)
            self.assertNotRegex(sql.upper(), r"\b(INSERT|UPDATE|DELETE|DROP|CREATE)\b")

    def test_every_reader_binds_its_own_table_and_dates(self):
        calls = []

        def fake_read_sql(sql, engine, params):
            calls.append((sql, engine, params))
            return pd.DataFrame()

        with patch.object(report_queries, "sql_text", side_effect=lambda sql: sql), \
                patch.object(report_queries.pd, "read_sql", side_effect=fake_read_sql):
            for reader in report_queries.READERS.values():
                reader(object(), *PERIOD)
        self.assertEqual(len(calls), 28)
        tables = {sql.split("FROM dwh_ds.validation_db.")[1].split()[0] for sql, _, _ in calls}
        self.assertEqual(tables, {catalog.table_name(*item) for item in catalog.TABLES})
        expected = {"period_start": PERIOD[0], "period_end": PERIOD[1]}
        self.assertTrue(all(params == expected for _, _, params in calls))

    def test_read_table_accepts_a_saved_one_day_period(self):
        sample_day = date(2026, 11, 6)
        calls = []

        with patch.object(report_queries, "sql_text", side_effect=lambda sql: sql), \
                patch.object(
                    report_queries.pd, "read_sql",
                    side_effect=lambda sql, engine, params: (
                        calls.append(params) or pd.DataFrame()
                    ),
                ):
            report_queries.read_table(
                object(), 1, 1, (sample_day, sample_day)
            )

        self.assertEqual(calls, [{
            "period_start": sample_day, "period_end": sample_day,
        }])

    def test_q06_summary_aggregates_in_database_and_binds_period(self):
        calls = []
        expected = pd.DataFrame([{
            "relationship": "route -> cluster",
            "finding_type": "MULTIPLE_SAME_DAY",
            "transition_events": 3,
            "entity_months": 2,
        }])

        with patch.object(report_queries, "sql_text", side_effect=lambda sql: sql), \
                patch.object(
                    report_queries.pd, "read_sql",
                    side_effect=lambda sql, engine, params: (
                        calls.append((sql, engine, params)) or expected
                    ),
                ):
            result = report_queries.summarize_q06_snapshot(
                object(), 1, *PERIOD
            )

        sql, _, params = calls[0]
        self.assertIs(result, expected)
        self.assertIn("COUNT(*) AS transition_events", sql)
        self.assertIn("COUNT(DISTINCT r.source_key) AS entity_months", sql)
        self.assertIn("MAX(r.mappings_on_day) AS peak_daily_mappings", sql)
        self.assertIn("GROUP BY r.relationship, r.finding_type", sql)
        self.assertIn("dwh_ds.validation_db.mislaka_q06_assignments", sql)
        self.assertNotIn("SELECT r.*", sql)
        self.assertEqual(params, {
            "period_start": PERIOD[0], "period_end": PERIOD[1],
        })

    def test_q07_summary_checks_detail_totals_before_returning_metrics(self):
        source_result = pd.DataFrame([{
            "summary_rows": 1,
            "year": 2026,
            "month": 11,
            "business_keys": 10,
            "eligible_records": 14,
            "duplicated_keys": 2,
            "excess_records": 3,
            "max_copies_per_key": 3,
            "pct_excess_records": 21.43,
            "detail_key_count": 2,
            "detail_excess_records": 3,
            "detail_max_copies": 3,
            "invalid_detail_rows": 0,
        }])
        calls = []

        with patch.object(report_queries, "sql_text", side_effect=lambda sql: sql), \
                patch.object(
                    report_queries.pd, "read_sql",
                    side_effect=lambda sql, engine, params: (
                        calls.append((sql, params)) or source_result
                    ),
                ):
            result = report_queries.summarize_q07_snapshot(
                object(), 1, *PERIOD
            )

        sql, params = calls[0]
        self.assertIn("q07_rows AS (", sql)
        self.assertIn("FROM q07_rows", sql)
        self.assertNotIn("snapshot AS (", sql)
        self.assertIn("COUNT(CASE WHEN row_type = 'DUPLICATE_KEY'", sql)
        self.assertIn("detail_excess_records", sql)
        self.assertNotIn("SELECT r.*", sql)
        self.assertEqual(params, {
            "period_start": PERIOD[0], "period_end": PERIOD[1],
        })
        self.assertEqual(len(result), 1)
        self.assertEqual(result.iloc[0]["duplicated_keys"], 2)
        self.assertEqual(result.iloc[0]["key_detail_status"], "summary_only")

        invalid_result = source_result.copy()
        invalid_result.loc[0, "detail_key_count"] = 1
        with patch.object(report_queries, "sql_text", side_effect=lambda sql: sql), \
                patch.object(report_queries.pd, "read_sql", return_value=invalid_result):
            with self.assertRaisesRegex(ValueError, "detail key count"):
                report_queries.summarize_q07_snapshot(
                    object(), 1, *PERIOD
                )

    def test_reader_rejects_reversed_period_and_read_table_unknown(self):
        with self.assertRaises(ValueError):
            report_queries.read_mislaka_q01_profile(object(), PERIOD[1], PERIOD[0])
        with self.assertRaises(ValueError):
            report_queries.read_table(object(), 9, 9, PERIOD)

    def test_readers_do_not_mutate_the_returned_frame_inputs(self):
        frame = pd.DataFrame([{"total_records": 1}])
        before = frame.copy()
        with patch.object(report_queries, "sql_text", side_effect=lambda sql: sql), \
                patch.object(report_queries.pd, "read_sql", return_value=frame):
            result = report_queries.read_table(object(), 1, 1, PERIOD)
        pd.testing.assert_frame_equal(result, before)


if __name__ == "__main__":
    unittest.main()