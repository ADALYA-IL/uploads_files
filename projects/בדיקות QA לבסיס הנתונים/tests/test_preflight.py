"""Tests for source-column checks and copyable diagnostics."""

import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from validation_app import preflight


SOURCE_VIEW = "dbo.va_get_pc_trip_station_detail"


class FakeResult:
    def __init__(self, columns):
        self.columns = columns

    def keys(self):
        return list(self.columns)

    def close(self):
        pass


class FakeEngine:
    def __init__(self, missing_columns=(), fail=False):
        self.missing_columns = set(missing_columns)
        self.fail = fail
        self.statements = []
        self.disposed = False

    @contextmanager
    def connect(self):
        yield self

    def execute(self, statement):
        sql = str(statement)
        self.statements.append(sql)
        if self.fail:
            raise RuntimeError("source unavailable")
        columns = preflight._expected_source_columns(SOURCE_VIEW)
        return FakeResult(columns - self.missing_columns)

    def dispose(self):
        self.disposed = True


class SourcePreflightTests(unittest.TestCase):
    def test_checks_columns_once_per_source_without_fetching_rows(self):
        engine = FakeEngine()
        checks = preflight.check_queries(
            [(4, 1), (4, 2)],
            "2026-01-01",
            "2026-01-31",
            engine=engine,
        )

        self.assertEqual([check["status"] for check in checks], ["PASS", "PASS"])
        self.assertTrue(all(check["source_view"] == SOURCE_VIEW for check in checks))
        self.assertEqual(len(engine.statements), 1)
        self.assertEqual(
            engine.statements[0],
            f"SELECT * FROM {SOURCE_VIEW} LIMIT 0",
        )
        self.assertFalse(engine.disposed)

    def test_missing_inventory_column_fails_each_query_for_that_source(self):
        engine = FakeEngine(missing_columns={"stop_name"})
        checks = preflight.check_queries(
            [(4, 1), (4, 2)],
            "2026-01-01",
            "2026-01-31",
            engine=engine,
        )

        self.assertEqual([check["status"] for check in checks], ["FAIL", "FAIL"])
        self.assertTrue(all("stop_name" in check["details"] for check in checks))

    def test_connection_failure_is_reported_for_every_selected_query(self):
        with patch.object(
            preflight.connection,
            "connect_source_engine",
            return_value=FakeEngine(fail=True),
        ):
            checks = preflight.check_queries(
                [(1, 1), (2, 1)], "2026-01-01", "2026-01-31"
            )

        self.assertEqual(
            [check["status"] for check in checks],
            ["FAIL", "FAIL"],
        )
        self.assertTrue(all("source unavailable" in check["details"] for check in checks))

    def test_report_contains_column_status_and_full_source_path(self):
        checks = [{
            "selection": (4, 2),
            "source": "pc_trip_station",
            "source_view": SOURCE_VIEW,
            "query_name": "q02_categorical",
            "table_name": "pc_trip_station_q02_categorical",
            "check_start": "2026-01-01",
            "check_end": "2026-01-31",
            "status": "FAIL",
            "details": "Source columns missing from the view: stop_name",
        }]
        with tempfile.TemporaryDirectory() as directory:
            path = preflight.write_report(
                checks, Path(directory) / "preflight.txt"
            )
            report = path.read_text(encoding="utf-8")

        self.assertIn("zero-row source schema check only", report)
        self.assertIn(SOURCE_VIEW, report)
        self.assertIn("q02_categorical", report)
        self.assertIn("stop_name", report)


if __name__ == "__main__":
    unittest.main()
