"""Offline tests for parallel loading and progress output."""

import threading
import time
import unittest
from datetime import date
from unittest.mock import MagicMock, patch

import pandas as pd

from validation_app import catalog, loading


class ParallelLoadingTests(unittest.TestCase):
    def test_daily_check_saves_each_exact_day_and_audits_it(self):
        requests = []
        saved = []

        class Reader:
            def GetDataFromBI(self, query):
                requests.append(query)
                return pd.DataFrame([{"value": 1}])

        dates = (date(2026, 11, 6), date(2026, 10, 6))
        with patch.object(
            loading, "inventory",
            return_value={
                (1, 1): [{"start": dates[0], "end": dates[0]}],
            },
        ), patch.object(
            loading.preflight, "check_queries",
            side_effect=lambda selections, *_: [
                {"selection": selection, "status": "PASS"}
                for selection in selections
            ],
        ), patch.object(
            loading.connection, "connect_reader", side_effect=Reader
        ), patch.object(
            loading.connection, "connect_writer", return_value=MagicMock()
        ), patch.object(
            loading.connection, "update_data",
            side_effect=lambda frame, table, run_id, start, end, writer: (
                saved.append((table, start, end)) or len(frame)
            ),
        ) as update, patch.object(
            loading.connection, "record_audit_events"
        ) as audit:
            results = loading.run_daily_check(
                [(1, 1)], dates, log=lambda _: None
            )

        daily_results = results["results"]
        self.assertEqual(len(daily_results), 2)
        self.assertEqual([item["status"] for item in daily_results], ["SUCCESS", "SUCCESS"])
        self.assertEqual(len(requests), 2)
        self.assertEqual(
            {query_date for query_date in ("2026-11-06", "2026-10-06")
             if any(f"DATE '{query_date}'" in query for query in requests)},
            {"2026-11-06", "2026-10-06"},
        )
        self.assertEqual(
            {entry[1:] for entry in saved},
            {(dates[0], dates[0]), (dates[1], dates[1])},
        )
        self.assertEqual(update.call_count, 2)
        events = audit.call_args.args[0]
        self.assertEqual(
            {(event["period_start"], event["period_end"]) for event in events},
            {(dates[0], dates[0]), (dates[1], dates[1])},
        )
        self.assertTrue(all(event["run_id"] == results["run_id"] for event in events))
        self.assertEqual(
            {
                (event["period_start"], event["action"])
                for event in events
            },
            {(dates[0], "UPDATE"), (dates[1], "INSERT")},
        )

    def test_daily_check_records_query_failures_for_the_workbook(self):
        class Reader:
            def GetDataFromBI(self, query):
                raise RuntimeError("source unavailable")

        with patch.object(loading, "inventory", return_value={}), patch.object(
            loading.preflight, "check_queries",
            return_value=[{"selection": (4, 2), "status": "PASS"}],
        ), patch.object(
            loading.connection, "connect_writer", return_value=MagicMock()
        ), patch.object(loading.connection, "record_audit_events"):
            results = loading.run_daily_check(
                [(4, 2)],
                (date(2026, 11, 6), date(2026, 10, 6)),
                reader=Reader(),
                log=lambda _: None,
            )
        self.assertEqual(
            [item["status"] for item in results["results"]], ["FAILED", "FAILED"]
        )
        self.assertTrue(all(
            item["error"] == "source unavailable" for item in results["results"]
        ))

    def test_daily_load_uses_at_most_three_workers(self):
        state_lock = threading.Lock()
        active = 0
        maximum_active = 0

        class Reader:
            def GetDataFromBI(self, query):
                nonlocal active, maximum_active
                with state_lock:
                    active += 1
                    maximum_active = max(maximum_active, active)
                time.sleep(0.04)
                with state_lock:
                    active -= 1
                return pd.DataFrame([{"value": 1}])

        selections = [(1, 1), (1, 2)]
        dates = (date(2026, 11, 6), date(2026, 10, 6))
        with patch.object(loading, "inventory", return_value={}), patch.object(
            loading.preflight, "check_queries",
            side_effect=lambda requested, *_: [
                {"selection": selection, "status": "PASS"}
                for selection in requested
            ],
        ), patch.object(
            loading.connection, "connect_reader", side_effect=Reader
        ), patch.object(
            loading.connection, "connect_writer", return_value=MagicMock()
        ), patch.object(
            loading.connection, "update_data", return_value=1
        ), patch.object(loading.connection, "record_audit_events"):
            result = loading.run_daily_check(selections, dates, log=lambda _: None)

        self.assertEqual(len(result["results"]), 4)
        self.assertGreater(maximum_active, 1)
        self.assertLessEqual(maximum_active, 3)

    def test_daily_check_can_skip_existing_snapshots_and_use_them_for_report(self):
        dates = (date(2026, 11, 6), date(2026, 10, 6))
        jobs = [
            {
                "selection": (1, 1), "start": sample_date,
                "end": sample_date, "status": "exists",
            }
            for sample_date in dates
        ]
        result = loading.run_daily_check(
            [(1, 1)], dates, jobs=jobs, selected_jobs=[], log=lambda _: None
        )

        self.assertEqual(
            [item["status"] for item in result["results"]],
            ["SKIPPED_EXISTING", "SKIPPED_EXISTING"],
        )
        self.assertFalse(result["loaded"])
        self.assertFalse(result["failed"])

    def test_audit_records_every_selected_source(self):
        selections = [(source, 1) for source in catalog.SOURCES]
        jobs = [
            {
                "selection": selection,
                "start": date(2026, 11, 1),
                "end": date(2026, 11, 30),
            }
            for selection in selections
        ]

        class Reader:
            def GetDataFromBI(self, query):
                return pd.DataFrame([{"value": 1}])

        with patch.object(
            loading.preflight,
            "check_queries",
            side_effect=lambda requested, *_: [
                {"selection": selection, "status": "PASS"}
                for selection in requested
            ],
        ), patch.object(
            loading.connection, "update_data", return_value=1
        ), patch.object(
            loading.connection, "record_audit_events"
        ) as audit:
            result = loading.run_jobs(
                jobs, "replace", reader=Reader(), writer=object()
            )

        self.assertEqual(len(result["loaded"]), 4)
        events = audit.call_args.args[0]
        self.assertEqual(
            {event["source_name"] for event in events},
            {source_name for source_name, _ in catalog.SOURCES.values()},
        )
        self.assertEqual(
            {event["table_name"] for event in events},
            {catalog.table_name(source, 1) for source in catalog.SOURCES},
        )

    def test_runs_up_to_three_jobs_in_parallel_and_reports_progress(self):
        state_lock = threading.Lock()
        active = 0
        maximum_active = 0
        messages = []
        saved = []

        class Reader:
            def GetDataFromBI(self, query):
                nonlocal active, maximum_active
                with state_lock:
                    active += 1
                    maximum_active = max(maximum_active, active)
                time.sleep(0.04)
                with state_lock:
                    active -= 1
                return pd.DataFrame([{"value": 1}])

        jobs = [
            {"selection": (1, topic), "start": date(2026, 11, 1),
             "end": date(2026, 11, 30)}
            for topic in range(1, 5)
        ]

        def save(frame, table, run_id, start, end, writer):
            saved.append(table)
            return len(frame)

        with patch.object(loading.connection, "connect_reader", side_effect=Reader), \
                patch.object(
                    loading.preflight, "check_queries",
                    side_effect=lambda selections, *_: [
                        {"selection": selection, "status": "PASS"}
                        for selection in selections
                    ],
                ), \
                patch.object(loading.connection, "update_data", side_effect=save), \
                patch.object(loading.connection, "record_audit_events"):
            result = loading.run_jobs(
                jobs, "replace", writer=object(), log=messages.append
            )

        self.assertEqual(len(result["loaded"]), 4)
        self.assertFalse(result["failed"])
        self.assertGreater(maximum_active, 1)
        self.assertLessEqual(maximum_active, 3)
        self.assertEqual(len(saved), 4)
        self.assertTrue(any("q01_profile" in message and "2026-11" in message
                            for message in messages))
        self.assertTrue(any("jobs/min" in message and "ETA" in message
                            for message in messages))
        self.assertTrue(any(message.startswith("[4/4]") for message in messages))

    def test_explicit_reader_is_not_shared_between_workers(self):
        reader = type("Reader", (), {
            "GetDataFromBI": lambda self, query: pd.DataFrame([{"value": 1}])
        })()
        job = {
            "selection": (1, 1), "start": date(2026, 11, 1),
            "end": date(2026, 11, 30),
        }
        with patch.object(loading.connection, "update_data", return_value=1), \
                patch.object(
                    loading.preflight, "check_queries",
                    return_value=[{"selection": (1, 1), "status": "PASS"}],
                ), \
                patch.object(loading.connection, "record_audit_events"):
            messages = []
            result = loading.run_jobs(
                [job], "replace", reader=reader, writer=object(),
                log=messages.append, max_workers=3,
            )
        self.assertEqual(len(result["loaded"]), 1)
        self.assertTrue(any("one worker" in message for message in messages))

    def test_rejects_invalid_worker_count(self):
        job = {
            "selection": (1, 1), "start": date(2026, 11, 1),
            "end": date(2026, 11, 30),
        }
        with self.assertRaises(ValueError):
            loading.run_jobs([job], "replace", writer=object(), max_workers=0)

    def test_preflight_failure_blocks_all_source_reads_and_writes(self):
        job = {
            "selection": (4, 2), "start": date(2026, 11, 1),
            "end": date(2026, 11, 30),
        }
        check = {
            "selection": (4, 2),
            "source_view": "dbo.va_get_pc_trip_station_detail",
            "query_name": "q02_categorical",
            "table_name": "pc_trip_station_q02_categorical",
            "status": "FAIL",
            "details": 'column "stop_status_rb_cd" does not exist',
        }
        with patch.object(
            loading.preflight, "check_queries", return_value=[check]
        ), patch.object(
            loading.preflight,
            "write_report",
            return_value="reports/preflight.txt",
        ), patch.object(
            loading.connection, "update_data"
        ) as save, patch.object(
            loading.connection, "connect_writer"
        ) as connect_writer, patch.object(
            loading.connection, "connect_reader"
        ) as connect_reader:
            with patch.object(
                loading.connection, "record_audit_events"
            ) as audit:
                messages = []
                result = loading.run_jobs(
                    [job], "replace", writer=object(), log=messages.append
                )
                events = audit.call_args.args[0]

        self.assertFalse(result["loaded"])
        self.assertIn("pc_trip_station_q02_categorical [2026-11]", next(iter(result["failed"])))
        self.assertIn("stop_status_rb_cd", next(iter(result["failed"].values())))
        self.assertIn("reports/preflight.txt", result["preflight_report"])
        self.assertTrue(any("Aborted before running" in item for item in messages))
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["source_name"], "pc_trip_station")
        self.assertEqual(events[0]["table_name"], "pc_trip_station_q02_categorical")
        self.assertEqual(events[0]["status"], "FAILED")
        save.assert_not_called()
        connect_writer.assert_not_called()
        connect_reader.assert_not_called()


if __name__ == "__main__":
    unittest.main()
