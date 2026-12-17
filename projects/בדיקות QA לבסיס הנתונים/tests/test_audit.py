"""Audit-log SQL and validation tests that do not connect to Redshift."""

import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pandas as pd

from validation_tools import connection


class AuditSqlTests(unittest.TestCase):
    def test_audit_table_statements_target_one_table_and_bind_values(self):
        create = connection.audit_create_sql()
        insert = connection.audit_insert_sql()
        select = connection.audit_select_sql()
        self.assertIn("validation_db.validation_audit_log", create)
        self.assertIn("validation_db.validation_audit_log", insert)
        self.assertIn(":actor", insert)
        self.assertIn("ORDER BY event_time_utc DESC", select)
        self.assertIn("LIMIT :row_limit", select)
        latest = connection.latest_load_events_sql()
        self.assertIn("'INSERT'", latest)
        self.assertIn("'UPDATE'", latest)

    def test_invalid_schema_and_invalid_event_are_rejected(self):
        with self.assertRaises(ValueError):
            connection.audit_create_sql("bad;schema")
        with self.assertRaises(ValueError):
            connection.record_audit_events([{"status": "SUCCESS"}], MagicMock())

    def test_event_batch_creates_table_and_writes_parameterized_rows(self):
        engine = MagicMock()
        tx = engine.begin.return_value.__enter__.return_value
        event = {
            "actor": "qa-user", "action": "INSERT", "status": "SUCCESS",
            "source_name": "mislaka", "table_name": "mislaka_q01_profile",
            "period_start": date(2026, 1, 1), "period_end": date(2026, 1, 31),
            "event_time_utc": datetime(
                2026, 1, 1, 12, 0, tzinfo=timezone(timedelta(hours=2))
            ),
            "details": "saved rows",
        }
        with patch.object(connection, "sql_text", side_effect=lambda sql: sql):
            connection.record_audit_events([event, event], engine)
        self.assertEqual(tx.execute.call_count, 2)
        insert_call = tx.execute.call_args_list[1]
        self.assertIn(":actor", insert_call.args[0])
        self.assertEqual(len(insert_call.args[1]), 2)
        self.assertEqual(insert_call.args[1][0]["actor"], "qa-user")
        self.assertEqual(insert_call.args[1][0]["period_start"], date(2026, 1, 1))
        self.assertEqual(
            insert_call.args[1][0]["event_time_utc"],
            datetime(2026, 1, 1, 10, 0),
        )

    def test_invalid_event_timestamp_is_rejected(self):
        event = {
            "actor": "qa-user", "action": "INSERT", "status": "SUCCESS",
            "event_time_utc": "not-a-timestamp",
        }
        with self.assertRaises(ValueError):
            connection.record_audit_events([event], MagicMock())

    def test_existing_result_tables_gain_new_nullable_columns(self):
        inspector = MagicMock()
        inspector.get_columns.return_value = [{"name": "old_metric"}]
        fake_sa = MagicMock()
        fake_sa.inspect.return_value = inspector
        fake_sa.text.side_effect = lambda sql: sql
        engine_connection = MagicMock()
        engine_connection.dialect.identifier_preparer.quote_schema.side_effect = lambda name: f'"{name}"'
        engine_connection.dialect.identifier_preparer.quote.side_effect = lambda name: f'"{name}"'
        frame = pd.DataFrame({"old_metric": [1], "new_metric": [2]})
        with patch.object(connection, "require_sqlalchemy", return_value=fake_sa):
            connection._add_missing_columns(frame, "mislaka_q01_profile", engine_connection, "validation_db")
        engine_connection.execute.assert_called_once_with(
            'ALTER TABLE "validation_db"."mislaka_q01_profile" '
            'ADD COLUMN "new_metric" BIGINT'
        )


if __name__ == "__main__":
    unittest.main()
