"""Mocked CLI tests: numeric menus, load and delete flows; no database access."""

import io
import unittest
from contextlib import redirect_stdout
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd

import main as entry_point
from validation_app import catalog, loading, menu

ROOT = Path(__file__).resolve().parent.parent


TODAY = date(2026, 12, 6)
STORED = {
    (1, 1): [{"start": date(2026, 10, 1), "end": date(2026, 10, 31), "rows": 5, "runs": 1, "loaded_at": "t"}],
    (1, 2): [],
}


def report_inventory(source_ids, periods):
    return {
        (source, topic): [
            {
                "start": start, "end": end, "rows": 10, "runs": 1,
                "loaded_at": "t", "empty_snapshot": False,
            }
            for start, end in periods
        ]
        for source in source_ids
        for topic in catalog.TOPICS
    }


def run_menu(inputs, stored=None, inventory_sequence=None):
    output = io.StringIO()
    inventory_patch = patch.object(
        loading, "inventory",
        side_effect=inventory_sequence if inventory_sequence is not None else None,
        return_value=STORED if stored is None else stored,
    )
    with patch("builtins.input", side_effect=inputs), redirect_stdout(output), \
            patch("validation_app.periods.today", return_value=TODAY), \
            inventory_patch:
        menu.main_menu()
    return output.getvalue()


class ParsingTests(unittest.TestCase):
    def test_parse_choices(self):
        self.assertEqual(menu.parse_choices("3", 7), [3])
        self.assertEqual(menu.parse_choices("1, 3,2-4", 7), [1, 2, 3, 4])
        self.assertEqual(menu.parse_choices("all", 3), [1, 2, 3])
        for bad in ("", "x", "5-2", "0", "8", "1,,9"):
            with self.assertRaises(ValueError):
                menu.parse_choices(bad, 7)


class SelectionTests(unittest.TestCase):
    def select(self, values, available=None, stored=None):
        with patch("builtins.input", side_effect=values), redirect_stdout(io.StringIO()):
            return menu.ask_table_selection(available, stored)

    def test_worlds_and_topics(self):
        self.assertEqual(self.select(["", ""]), catalog.TABLES)
        self.assertEqual(self.select(["all", ""]), catalog.TABLES)
        self.assertEqual(self.select(["1", "1"]), [(1, 1)])
        self.assertEqual(self.select(["2", "8"]), [(2, t) for t in catalog.TOPICS])
        self.assertEqual(self.select(["1,3", "1,4-5"]),
                         [(1, 1), (1, 4), (1, 5), (3, 1), (3, 4), (3, 5)])
        self.assertEqual(self.select(["5", "6"]), [(s, 6) for s in catalog.SOURCES])
        self.assertEqual(self.select(["0"]), [])
        self.assertEqual(self.select(["1", "0"]), [])

    def test_world_and_topic_prompts_are_english(self):
        output = io.StringIO()
        with patch("builtins.input", side_effect=["1", "1"]), redirect_stdout(output):
            menu.ask_table_selection()
        text = output.getvalue()
        self.assertIn("Mislaka & Validation Records", text)
        self.assertIn("Missing Values & Profile", text)
        self.assertNotRegex(text, "[א-ת]")
        self.assertEqual(
            [menu.TOPIC_LABELS[number] for number in range(1, 8)],
            [
                "Missing Values & Profile",
                "Categorical Distribution",
                "Numeric Metrics",
                "Business Anomalies",
                "Coverage & Continuity",
                "Transitions & Assignments",
                "Compare Sources",
            ],
        )
        with patch("builtins.input", side_effect=["1"]), redirect_stdout(output):
            menu.ask_report_topics()
        self.assertIn("names match sheets 01-07", output.getvalue())

    def test_topic_seven_is_labeled_as_source_comparison(self):
        output = io.StringIO()
        with patch("builtins.input", side_effect=["1", "7"]), redirect_stdout(output):
            selection = menu.ask_table_selection()
        text = output.getvalue()
        self.assertEqual(selection, [(1, 7)])
        self.assertIn("q07_duplicates", text)
        self.assertIn("Compare Sources", text)
        self.assertNotIn("Duplicates", text)

    def test_exact_tables(self):
        self.assertEqual(self.select(["6", "1,28"]), [(1, 1), (4, 7)])
        self.assertEqual(self.select(["6", "8-9"]), [(2, 1), (2, 2)])
        with self.assertRaises(ValueError):
            self.select(["6,1"])

    def test_report_topic_selection_supports_partial_and_all_queries(self):
        with patch("builtins.input", side_effect=["1-3"]), redirect_stdout(io.StringIO()):
            self.assertEqual(menu.ask_report_topics(), [1, 2, 3])
        with patch("builtins.input", side_effect=[""]), redirect_stdout(io.StringIO()):
            self.assertEqual(menu.ask_report_topics(), list(catalog.TOPICS))

    def test_monthly_report_q06_summary_is_default_with_skip_and_full_options(self):
        with patch("builtins.input", side_effect=[""]), redirect_stdout(io.StringIO()):
            self.assertEqual(menu.ask_report_q06_mode([1, 6]), "summary")
        with patch("builtins.input", side_effect=["2"]), redirect_stdout(io.StringIO()):
            self.assertEqual(menu.ask_report_q06_mode([6]), "skip")
        with patch("builtins.input", side_effect=["3"]), redirect_stdout(io.StringIO()):
            self.assertEqual(menu.ask_report_q06_mode([6]), "full")
        with patch("builtins.input", side_effect=["0"]), redirect_stdout(io.StringIO()):
            self.assertIsNone(menu.ask_report_q06_mode([6]))
        self.assertEqual(menu.ask_report_q06_mode([1, 2]), "full")

    def test_available_filter_and_status_text(self):
        self.assertEqual(self.select(["", ""], available=[(1, 1), (2, 2)]), [(1, 1), (2, 2)])
        with self.assertRaises(ValueError):
            self.select(["4", ""], available=[(1, 1)])
        with self.assertRaises(ValueError):
            self.select(["6", "5"], available=[(1, 1)])
        output = io.StringIO()
        with patch("builtins.input", side_effect=["1", "1"]), redirect_stdout(output):
            menu.ask_table_selection(stored=STORED)
        self.assertIn("2/7 tables exist", output.getvalue())


class PeriodMenuTests(unittest.TestCase):
    def periods(self, values, single=False):
        with patch("builtins.input", side_effect=values), redirect_stdout(io.StringIO()), \
                patch("validation_app.periods.today", return_value=TODAY):
            return menu.ask_periods(single)

    def test_presets(self):
        self.assertEqual(self.periods([""]), [(date(2026, 11, 1), date(2026, 11, 30))])
        self.assertEqual(self.periods(["2", "2026-02"]), [(date(2026, 2, 1), date(2026, 2, 28))])
        self.assertEqual(self.periods(["3", "2026-01", "2026-03"]),
                         [(date(2026, 1, 1), date(2026, 1, 31)),
                          (date(2026, 2, 1), date(2026, 2, 28)),
                          (date(2026, 3, 1), date(2026, 3, 31))])
        self.assertEqual(self.periods(["0"]), [])

    def test_ranges_split_or_single(self):
        months = self.periods(["3", "2026-01", "2026-03"])
        self.assertEqual(len(months), 3)
        self.assertEqual(months[2], (date(2026, 3, 1), date(2026, 3, 31)))
        self.assertEqual(self.periods(["3", "2026-01", "2026-03"], single=True),
                         [(date(2026, 1, 1), date(2026, 3, 31))])
        self.assertEqual(self.periods(["4", "3"]), [
            (date(2026, 9, 1), date(2026, 9, 30)),
            (date(2026, 10, 1), date(2026, 10, 31)),
            (date(2026, 11, 1), date(2026, 11, 30)),
        ])
        self.assertEqual(len(self.periods(["5", "2026-06"])), 6)
        with self.assertRaises(ValueError):
            self.periods(["2", "2026-03-05"])
        with self.assertRaises(ValueError):
            self.periods(["3", "2026-05", "2026-04"])

    def test_select_individual_nonconsecutive_months(self):
        periods = self.periods(["6", "2026-11, 2026-03,2026-07"])
        self.assertEqual(periods, [
            (date(2026, 3, 1), date(2026, 3, 31)),
            (date(2026, 7, 1), date(2026, 7, 31)),
            (date(2026, 11, 1), date(2026, 11, 30)),
        ])
        with self.assertRaises(ValueError):
            self.periods(["6", "2026-03,2026-03"])


class MainMenuTests(unittest.TestCase):
    def test_exit_and_invalid_choices(self):
        text = run_menu(["x", "11", "0"])
        self.assertIn("Input error", text)
        self.assertIn("Goodbye", text)

    def test_daily_test_action_runs_and_exports_warning_report(self):
        load_result = {
            "run_id": "daily-run",
            "results": [{
                "source": 1, "topic": 1, "date": date(2026, 11, 6),
                "status": "SUCCESS", "frame": None, "error": "",
            }],
            "audit_error": None,
        }
        report = {"daily_test_only": True}
        with patch.object(
            loading, "run_daily_check", return_value=load_result
        ) as run_daily, patch.object(
            menu.reporting, "build_daily_report", return_value=report
        ) as build_report, patch.object(
            menu.reporting, "export_reports",
            return_value=[Path("reports/daily.xlsx")],
        ) as export, patch.object(
            menu.connection, "connect_writer", return_value=MagicMock()
        ) as connect_writer, patch.object(
            menu.connection, "record_audit_events"
        ) as audit:
            text = run_menu(["10", "1", "1", "2", "1", "0"], stored={})
        run_daily.assert_called_once_with(
            [(1, 1)],
            (date(2026, 11, 6), date(2026, 10, 6)),
            jobs=[
                {
                    "selection": (1, 1), "table": "mislaka_q01_profile",
                    "start": date(2026, 11, 6), "end": date(2026, 11, 6),
                    "status": "new", "stored": None, "table_exists": False,
                },
                {
                    "selection": (1, 1), "table": "mislaka_q01_profile",
                    "start": date(2026, 10, 6), "end": date(2026, 10, 6),
                    "status": "new", "stored": None, "table_exists": False,
                },
            ],
            selected_jobs=[
                {
                    "selection": (1, 1), "table": "mislaka_q01_profile",
                    "start": date(2026, 11, 6), "end": date(2026, 11, 6),
                    "status": "new", "stored": None, "table_exists": False,
                },
                {
                    "selection": (1, 1), "table": "mislaka_q01_profile",
                    "start": date(2026, 10, 6), "end": date(2026, 10, 6),
                    "status": "new", "stored": None, "table_exists": False,
                },
            ],
        )
        build_report.assert_called_once()
        self.assertEqual(
            build_report.call_args.args,
            (load_result, (date(2026, 11, 6), date(2026, 10, 6)), [(1, 1)]),
        )
        self.assertEqual(
            build_report.call_args.kwargs["engine"], connect_writer.return_value
        )
        self.assertTrue(callable(build_report.call_args.kwargs["progress"]))
        self.assertEqual(export.call_args.args[0], report)
        self.assertEqual(export.call_args.kwargs["output_mode"], "combined")
        self.assertTrue(callable(export.call_args.kwargs["progress"]))
        self.assertEqual(audit.call_args.args[0][0]["run_id"], "daily-run")
        daily_event = audit.call_args.args[0][0]
        self.assertIsInstance(daily_event["event_time_utc"], datetime)
        self.assertIn("daily.xlsx", daily_event["details"])
        self.assertEqual(daily_event["artifact_path"], "reports\\daily.xlsx")
        self.assertIn("DO NOT USE FOR OPERATIONS", text)
        self.assertIn("up to 3 parallel workers", text)
        self.assertIn("does not replace a full monthly snapshot", text)
        self.assertIn("Replace existing days AND insert new days", text)
        self.assertIn("reports\\daily.xlsx", text)

    def test_report_output_mode_choices(self):
        with patch("builtins.input", side_effect=["2"]), redirect_stdout(io.StringIO()):
            self.assertEqual(menu.ask_report_output_mode(4), "combined")
        with patch("builtins.input", side_effect=["3"]), redirect_stdout(io.StringIO()):
            self.assertEqual(menu.ask_report_output_mode(4), "per_source")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(menu.ask_report_output_mode(1), "both")

    def test_query_inventory_menu_action_exports_workbook(self):
        with patch.object(
            menu.query_inventory, "export_query_inventory",
            return_value=Path("reports/inventory.xlsx"),
        ) as export:
            text = run_menu(["8", "0"])
        export.assert_called_once_with()
        self.assertIn("reports\\inventory.xlsx", text)

    def test_preflight_menu_action_writes_diagnostics(self):
        checks = [{
            "selection": (4, 2),
            "source": "pc_trip_station",
            "source_view": "dbo.va_get_pc_trip_station_detail",
            "query_name": "q02_categorical",
            "table_name": "pc_trip_station_q02_categorical",
            "status": "FAIL",
            "details": 'column "stop_status_rb_cd" does not exist',
        }]
        with patch.object(
            menu, "ask_table_selection", return_value=[(4, 2)]
        ), patch.object(
            menu.preflight, "check_queries", return_value=checks
        ) as check_queries, patch.object(
            menu.preflight, "write_report", return_value=Path("reports/preflight.txt")
        ) as write_report:
            text = run_menu(["9", "0"])

        check_queries.assert_called_once()
        self.assertEqual(check_queries.call_args.args[0], [(4, 2)])
        write_report.assert_called_once_with(checks)
        self.assertIn("source-view columns only", text)
        self.assertIn("stop_status_rb_cd", text)
        self.assertIn("reports\\preflight.txt", text)

    def test_insert_skips_existing_periods(self):
        result = {"run_id": "r", "loaded": {}, "skipped": [], "failed": {}}
        with patch.object(loading, "run_jobs", return_value=result) as run:
            text = run_menu(["2", "1", "1-2", "3", "2026-10", "2026-11", "1", "", "0"])
        jobs = run.call_args.args[0]
        self.assertEqual(run.call_args.args[1], "replace")
        self.assertEqual([(j["table"], j["start"].month) for j in jobs],
                         [("mislaka_q01_profile", 11), ("mislaka_q02_categorical", 10),
                          ("mislaka_q02_categorical", 11)])
        self.assertIn("1 table-month snapshot(s) already exist", text)

    def test_insert_nothing_new_and_cancel(self):
        with patch.object(loading, "run_jobs") as run:
            text = run_menu(["2", "1", "1", "2", "2026-10", "0"])
            run_menu(["2", "1", "2", "", "0", "0"])
        run.assert_not_called()
        self.assertIn("Nothing new", text)

    def test_update_existing_only_or_with_missing(self):
        result = {"run_id": "r", "loaded": {}, "skipped": [], "failed": {}}
        with patch.object(loading, "run_jobs", return_value=result) as run:
            run_menu(["3", "1", "1-2", "2", "2026-10", "2", "1", "", "0"])
            self.assertEqual([j["table"] for j in run.call_args.args[0]], ["mislaka_q01_profile"])
            run_menu(["3", "1", "1-2", "2", "2026-10", "", "1", "", "0"])
            self.assertEqual(len(run.call_args.args[0]), 2)

    def test_overlap_is_skipped_until_explicit_confirmation(self):
        stored = {
            (1, 1): [
                {"start": date(2026, 10, 10), "end": date(2026, 10, 15),
                 "rows": 5, "runs": 1, "loaded_at": "t"}
            ]
        }
        result = {"run_id": "r", "loaded": {}, "skipped": [], "failed": {}}
        with patch.object(loading, "run_jobs", return_value=result) as run:
            text = run_menu(
                ["3", "1", "1", "2", "2026-10", "0", "0"],
                stored=stored,
            )
        run.assert_not_called()
        self.assertIn("skipped by default", text)

        with patch.object(loading, "run_jobs", return_value=result) as run:
            run_menu(
                ["3", "1", "1", "2", "2026-10", "1", "1", "", "0"],
                stored=stored,
            )
        self.assertEqual(run.call_args.args[0][0]["status"], "overlap")

    def test_delete_periods_requires_double_confirmation(self):
        with patch.object(loading, "delete_periods") as delete:
            run_menu(["4", "1", "1", "1", "", "0", "0"])
            run_menu(["4", "1", "1", "1", "", "1", "1", "delete", "0"])
            delete.assert_not_called()
            run_menu(["4", "1", "1", "1", "", "all", "1", "DELETE", "0"])
        delete.assert_called_once_with(
            [((1, 1), date(2026, 10, 1), date(2026, 10, 31))],
            actor="avishayaknin",
        )

    def test_drop_tables_requires_double_confirmation(self):
        with patch.object(loading, "delete_tables") as drop:
            run_menu(["4", "2", "", "", "", "1", "no", "0"])
            drop.assert_not_called()
            run_menu(["4", "2", "", "", "", "1", "DROP", "0"])
        drop.assert_called_once_with([(1, 1), (1, 2)], actor="avishayaknin")

    def test_status_shows_grid_and_fills_missing(self):
        result = {"run_id": "r", "loaded": {}, "skipped": [], "failed": {}}
        with patch.object(loading, "run_jobs", return_value=result) as run:
            text = run_menu(["1", "1", "1", "2", "3", "2026-10", "2026-11", "1", "", "0"])
        self.assertIn("mislaka_q01_profile", text)
        self.assertIn("Missing table-months: 1", text)
        self.assertEqual(run.call_args.args[0][0]["start"], date(2026, 11, 1))

    def test_report_flow_builds_and_exports(self):
        engine = MagicMock()
        stored = report_inventory(
            [1], [(date(2026, 11, 1), date(2026, 11, 30)),
                  (date(2026, 10, 1), date(2026, 10, 31)),
                  (date(2026, 9, 1), date(2026, 9, 30)),
                  (date(2025, 11, 1), date(2025, 11, 30))]
        )
        with patch.object(menu.connection, "connect_writer", return_value=engine), \
                patch.object(
                    menu, "summarize_q06_snapshot", return_value=pd.DataFrame()
                ) as summarize, \
                patch.object(
                    menu, "summarize_q07_snapshot", return_value=pd.DataFrame()
                ) as summarize_duplicates, \
                patch.object(
                    menu, "read_table",
                    side_effect=AssertionError(
                        "Full q06/q07 rows should not be fetched."
                    ),
                ), \
                patch.object(menu.reporting, "build_report", return_value="report") as build, \
                patch.object(menu.reporting, "merge_comparison_reports", return_value={
                    "selected_period": (date(2026, 11, 1), date(2026, 11, 30))
                }) as merge, \
                patch.object(menu.reporting, "export_reports", return_value=["mislaka.xlsx"]) as export, \
                patch.object(menu.Path, "is_file", return_value=True), \
                patch.object(menu.connection, "record_audit_events") as audit:
            text = run_menu(
                ["5", "1", "8", "", "2", "2026-11", "", "", "", "0"],
                stored=stored,
            )
        self.assertIn("mislaka.xlsx", text)
        self.assertNotIn("REPORT NOT SAVED", text)
        self.assertIn(
            "Expected output: 1 workbook(s) — one for the selected world.",
            text,
        )
        args = build.call_args_list[0].args
        self.assertEqual(args[1], (date(2026, 11, 1), date(2026, 11, 30)))
        self.assertEqual(args[2], (date(2026, 10, 1), date(2026, 10, 31)))
        self.assertEqual(args[3], [(1, topic) for topic in catalog.TOPICS])
        self.assertEqual(build.call_args_list[0].kwargs["cross_world_sources"], [])
        self.assertEqual(args[4], menu.reporting.DEFAULT_THRESHOLDS)
        self.assertEqual(build.call_count, 3)
        merge.assert_called_once()
        self.assertEqual(
            [call.args[2] for call in build.call_args_list],
            [
                (date(2026, 10, 1), date(2026, 10, 31)),
                (date(2026, 9, 1), date(2026, 9, 30)),
                (date(2025, 11, 1), date(2025, 11, 30)),
            ],
        )
        self.assertEqual(
            merge.call_args.args[1],
            [
                {"period": (date(2026, 10, 1), date(2026, 10, 31)),
                 "label": "Previous month (10-2026)"},
                {"period": (date(2026, 9, 1), date(2026, 9, 30)),
                 "label": "Two months prior (09-2026)"},
                {"period": (date(2025, 11, 1), date(2025, 11, 30)),
                 "label": "Same month last year (11-2025)"},
            ],
        )
        self.assertEqual(export.call_args.args[0]["selected_period"],
                         (date(2026, 11, 1), date(2026, 11, 30)))
        self.assertTrue(callable(export.call_args.kwargs["progress"]))
        self.assertIn("Starting report", text)
        self.assertIn("q06 will be summarized in the database", text)
        self.assertIn("q07 will use validated duplicate totals", text)
        self.assertIn("with up to 3 workers", text)
        self.assertEqual(summarize.call_count, 4)
        self.assertEqual(summarize_duplicates.call_count, 4)
        self.assertEqual(build.call_args_list[0].kwargs["skipped_topics"], set())
        self.assertTrue(build.call_args_list[0].kwargs["q06_summary"])
        self.assertTrue(build.call_args_list[0].kwargs["q07_summary"])
        self.assertIn("Report creation complete", text)
        self.assertEqual(len(audit.call_args.args[0]), 1)
        self.assertEqual(audit.call_args.args[0][0]["action"], "REPORT")
        self.assertEqual(audit.call_args.args[0][0]["actor"], "avishayaknin")
        self.assertIn("cross_world=False", audit.call_args.args[0][0]["details"])
        self.assertIn("report_generated_at=", audit.call_args.args[0][0]["details"])
        self.assertIn("excel_file=mislaka.xlsx", audit.call_args.args[0][0]["details"])
        self.assertEqual(
            audit.call_args.args[0][0]["event_time_utc"].tzinfo, timezone.utc
        )
        engine.dispose.assert_called_once()

    def test_report_flow_warns_when_exported_file_is_missing(self):
        engine = MagicMock()
        stored = report_inventory(
            [1], [(date(2026, 11, 1), date(2026, 11, 30)),
                  (date(2026, 10, 1), date(2026, 10, 31)),
                  (date(2026, 9, 1), date(2026, 9, 30)),
                  (date(2025, 11, 1), date(2025, 11, 30))]
        )
        with patch.object(menu.connection, "connect_writer", return_value=engine), \
                patch.object(menu, "summarize_q06_snapshot", return_value=pd.DataFrame()), \
                patch.object(menu, "summarize_q07_snapshot", return_value=pd.DataFrame()), \
                patch.object(menu.reporting, "build_report", return_value="report"), \
                patch.object(menu.reporting, "merge_comparison_reports", return_value={
                    "selected_period": (date(2026, 11, 1), date(2026, 11, 30))
                }), \
                patch.object(menu.reporting, "export_reports", return_value=["missing.xlsx"]), \
                patch.object(menu.Path, "is_file", return_value=False), \
                patch.object(menu.connection, "record_audit_events") as audit:
            text = run_menu(
                ["5", "1", "8", "", "2", "2026-11", "", "", "", "0"],
                stored=stored,
            )
        self.assertIn("REPORT NOT SAVED", text)
        self.assertIn("missing.xlsx", text)
        self.assertEqual(audit.call_args.args[0][0]["status"], "FAILED")
        engine.dispose.assert_called_once()

    def test_audit_menu_shows_latest_records(self):
        events = pd.DataFrame([{"action": "LOAD", "actor": "qa-user"}])
        engine = MagicMock()
        with patch.object(menu.connection, "connect_writer", return_value=engine), \
                patch.object(menu.connection, "read_audit_events", return_value=events):
            text = run_menu(["7", "0"])
        self.assertIn("Latest audit events", text)
        self.assertIn("username", text)
        self.assertIn("task", text)
        self.assertIn("qa-user", text)
        engine.dispose.assert_called_once()

    def test_report_comparison_months_can_be_selected_manually(self):
        target = (date(2026, 11, 1), date(2026, 11, 30))
        with patch("builtins.input", side_effect=["2", "2026-10,2025-03"]), \
                redirect_stdout(io.StringIO()):
            mode, comparisons = menu.ask_report_comparisons(target)
        self.assertEqual(mode, "manual")
        self.assertEqual(
            comparisons,
            [
                {"period": (date(2026, 10, 1), date(2026, 10, 31)), "label": "10-2026"},
                {"period": (date(2025, 3, 1), date(2025, 3, 31)), "label": "03-2025"},
            ],
        )
        with patch("builtins.input", side_effect=["2", "2026-11,2025-03"]), \
                redirect_stdout(io.StringIO()), self.assertRaises(ValueError):
            menu.ask_report_comparisons(target)

    def test_multi_month_and_quarter_period_comparisons(self):
        with patch("builtins.input", side_effect=["3", "3", "2026-03"]), \
                redirect_stdout(io.StringIO()):
            target = menu.ask_report_target_month()
        self.assertEqual(
            target, (date(2026, 1, 1), date(2026, 3, 31))
        )
        with patch("builtins.input", side_effect=["1"]), \
                redirect_stdout(io.StringIO()):
            mode, comparisons = menu.ask_report_comparisons(target)
        self.assertEqual(mode, "automatic")
        self.assertEqual(
            comparisons,
            [
                {"period": (date(2025, 10, 1), date(2025, 12, 31)),
                 "label": "Previous period (10-2025–12-2025)"},
                {"period": (date(2025, 1, 1), date(2025, 3, 31)),
                 "label": "Same period last year (01-2025–03-2025)"},
            ],
        )
        with patch("builtins.input", side_effect=["2", "2025-04"]), \
                redirect_stdout(io.StringIO()):
            mode, comparisons = menu.ask_report_comparisons(target)
        self.assertEqual(mode, "manual")
        self.assertEqual(
            comparisons[0]["period"],
            (date(2025, 4, 1), date(2025, 6, 30)),
        )
        with patch("builtins.input", side_effect=["3", "6", "2026-06"]), \
                redirect_stdout(io.StringIO()):
            half_year = menu.ask_report_target_month()
        self.assertEqual(
            half_year, (date(2026, 1, 1), date(2026, 6, 30))
        )

    def test_calendar_quarter_target_and_adjacent_period_comparisons(self):
        with patch("builtins.input", side_effect=["4", "2026", "2"]), \
                redirect_stdout(io.StringIO()):
            target_quarter = menu.ask_report_target_month()
        self.assertEqual(
            target_quarter, (date(2026, 4, 1), date(2026, 6, 30))
        )

        with patch.object(
            menu, "last_full_month",
            return_value=(date(2027, 1, 1), date(2027, 1, 31)),
        ), patch("builtins.input", side_effect=["4"]), \
                redirect_stdout(io.StringIO()):
            mode, comparisons = menu.ask_report_comparisons((
                date(2026, 11, 1), date(2026, 11, 30)
            ))
        self.assertEqual(mode, "adjacent")
        self.assertEqual(
            comparisons,
            [{"period": (date(2026, 12, 1), date(2026, 12, 31)),
              "label": "Next month (12-2026)"}],
        )
        with patch.object(
            menu, "last_full_month",
            return_value=(date(2026, 11, 1), date(2026, 11, 30)),
        ), patch("builtins.input", side_effect=["4"]), \
                redirect_stdout(io.StringIO()), self.assertRaises(ValueError):
            menu.ask_report_comparisons((
                date(2026, 11, 1), date(2026, 11, 30)
            ))

        quarter = (date(2026, 4, 1), date(2026, 6, 30))
        with patch("builtins.input", side_effect=["5"]), \
                redirect_stdout(io.StringIO()):
            mode, comparisons = menu.ask_report_comparisons(quarter)
        self.assertEqual(mode, "adjacent")
        self.assertEqual(
            [item["period"] for item in comparisons],
            [
                (date(2026, 1, 1), date(2026, 3, 31)),
                (date(2026, 7, 1), date(2026, 9, 30)),
            ],
        )

    def test_report_can_run_missing_checks_or_choose_partial(self):
        periods = [
            (date(2026, 11, 1), date(2026, 11, 30)),
            (date(2026, 10, 1), date(2026, 10, 31)),
            (date(2026, 9, 1), date(2026, 9, 30)),
            (date(2025, 11, 1), date(2025, 11, 30)),
        ]
        incomplete = report_inventory([1], periods)
        incomplete.pop((1, 3))
        complete = report_inventory([1], periods)
        engine = MagicMock()

        with patch.object(menu.connection, "connect_writer", return_value=engine), \
                patch.object(menu.reporting, "build_report", return_value="partial") as build, \
                patch.object(menu.reporting, "merge_comparison_reports", return_value={
                    "selected_period": (date(2026, 11, 1), date(2026, 11, 30))
                }), \
                patch.object(menu.reporting, "export_reports", return_value=["partial.xlsx"]), \
                patch.object(menu.Path, "is_file", return_value=True), \
                patch.object(loading, "run_jobs") as run:
            text = run_menu(
                ["5", "1", "1-3", "2", "2026-11", "", "", "2", "", "0"],
                stored=incomplete,
            )
        run.assert_not_called()
        self.assertIn("partial.xlsx", text)
        self.assertEqual(len(build.call_args_list[0].args[3]), 3)
        self.assertEqual(len(build.call_args_list[0].kwargs["available_snapshots"]), 8)
        self.assertEqual(
            [selection[1] for selection in build.call_args_list[0].args[3]],
            [1, 2, 3],
        )

        with patch.object(menu.connection, "connect_writer", return_value=engine), \
                patch.object(menu.reporting, "build_report", return_value="complete") as build, \
                patch.object(menu.reporting, "merge_comparison_reports", return_value={
                    "selected_period": (date(2026, 11, 1), date(2026, 11, 30))
                }), \
                patch.object(menu.reporting, "export_reports", return_value=["complete.xlsx"]), \
                patch.object(menu.Path, "is_file", return_value=True), \
                patch.object(loading, "run_jobs", return_value={
                    "run_id": "r", "loaded": {}, "skipped": [], "failed": {}
                }) as run:
            run_menu(
                ["5", "1", "1-3", "2", "2026-11", "", "", "1", "", "0"],
                inventory_sequence=[incomplete, complete],
            )
        self.assertEqual(len(run.call_args.args[0]), 4)
        self.assertEqual({job["selection"] for job in run.call_args.args[0]}, {(1, 3)})
        self.assertEqual(len(build.call_args_list[0].args[3]), 3)

    def test_existing_report_months_can_be_refreshed_selectively(self):
        periods = [
            (date(2026, 11, 1), date(2026, 11, 30)),
            (date(2026, 10, 1), date(2026, 10, 31)),
            (date(2026, 9, 1), date(2026, 9, 30)),
            (date(2025, 11, 1), date(2025, 11, 30)),
        ]
        stored = report_inventory([1], periods)
        engine = MagicMock()
        with patch.object(menu.connection, "connect_writer", return_value=engine), \
                patch.object(menu.reporting, "build_report", return_value="report"), \
                patch.object(menu.reporting, "merge_comparison_reports", return_value={
                    "selected_period": (date(2026, 11, 1), date(2026, 11, 30))
                }), \
                patch.object(menu.reporting, "export_reports", return_value=["report.xlsx"]), \
                patch.object(menu.Path, "is_file", return_value=True), \
                patch.object(menu.connection, "record_audit_events"), \
                patch.object(loading, "run_jobs", return_value={
                    "run_id": "refresh", "loaded": {}, "skipped": [], "failed": {}
                }) as run:
            text = run_menu(
                ["5", "1", "1-3", "2", "2026-11", "", "2", "1,3", "", "0"],
                inventory_sequence=[stored, stored],
            )
        self.assertIn("Reload selected months", text)
        self.assertIn("report.xlsx", text)
        refreshed_periods = {
            (job["start"], job["end"]) for job in run.call_args.args[0]
        }
        self.assertEqual(refreshed_periods, {periods[0], periods[2]})
        self.assertTrue(all(job["status"] == "exists" for job in run.call_args.args[0]))

    def test_preview_prints_sql_without_database(self):
        with patch.object(menu.connection, "connect_writer", side_effect=AssertionError), \
                patch.object(menu.connection, "connect_reader", side_effect=AssertionError):
            text = run_menu(["6", "1", "1", "2", "2026-03", "0", "0"])
        self.assertIn("DATE '2026-03-01' AS date_from", text)
        self.assertIn("DROP TABLE IF EXISTS validation_db.mislaka_q01_profile", text)

    def test_missing_dependency_message_is_shown_not_raised(self):
        output = io.StringIO()
        with patch("builtins.input", side_effect=["4", "0"]), redirect_stdout(output), \
                patch.object(loading, "inventory", side_effect=RuntimeError("pip install -r requirements.txt")):
            menu.main_menu()
        self.assertIn("pip install", output.getvalue())


class LoadServiceTests(unittest.TestCase):
    def setUp(self):
        self.writer = MagicMock()
        self.reader = MagicMock()
        preflight_patch = patch.object(
            loading.preflight,
            "check_queries",
            side_effect=lambda selections, *_: [
                {"selection": selection, "status": "PASS"}
                for selection in selections
            ],
        )
        preflight_patch.start()
        self.addCleanup(preflight_patch.stop)

    def load(self, frames, mode="replace", save=None):
        self.reader.GetDataFromBI.side_effect = frames
        name = "update_data" if mode == "replace" else "add_data"
        save = save or MagicMock(return_value=2)
        with patch.object(loading.connection, name, save):
            with patch.object(loading.connection, "record_audit_events"), \
                    patch.object(loading.connection, "create_table"):
                result = loading.load_tables([(1, 1), (1, 2)], date(2026, 3, 1), date(2026, 3, 31),
                                             mode, self.reader, self.writer, log=lambda *_: None)
        return result, save

    def test_empty_result_is_skipped_and_nonempty_saved(self):
        frame = pd.DataFrame([{"a": 1}, {"a": 2}])
        result, save = self.load([pd.DataFrame(), frame])
        self.assertEqual(result["skipped"], ["mislaka_q01_profile [2026-03]"])
        self.assertEqual(result["loaded"], {"mislaka_q02_categorical [2026-03]": 2})
        save.assert_called_once()
        self.assertEqual(save.call_args.args[1], "mislaka_q02_categorical")
        self.writer.dispose.assert_not_called()

    def test_load_audit_records_operator_source_table_period_and_run(self):
        self.reader.GetDataFromBI.return_value = pd.DataFrame([{"a": 1}])
        audit = MagicMock()
        with patch.object(loading.connection, "update_data", return_value=1), \
                patch.object(loading.connection, "record_audit_events", audit):
            result = loading.load_tables(
                [(1, 1)], date(2026, 3, 1), date(2026, 3, 31),
                "replace", self.reader, self.writer, log=lambda *_: None,
                actor="qa-operator",
            )
        event = audit.call_args.args[0][0]
        self.assertEqual(event["actor"], "qa-operator")
        self.assertEqual(event["source_name"], "mislaka")
        self.assertEqual(event["table_name"], "mislaka_q01_profile")
        self.assertEqual(event["period_start"], date(2026, 3, 1))
        self.assertEqual(event["run_id"], result["run_id"])
        self.assertEqual(event["action"], "UPDATE")
        self.assertIsInstance(event["event_time_utc"], datetime)
        self.assertEqual(event["event_time_utc"].tzinfo, timezone.utc)

    def test_new_period_load_is_audited_as_insert(self):
        self.reader.GetDataFromBI.return_value = pd.DataFrame([{"a": 1}])
        audit = MagicMock()
        job = {
            "selection": (1, 1), "start": date(2026, 3, 1),
            "end": date(2026, 3, 31), "status": "new",
        }
        with patch.object(loading.connection, "update_data", return_value=1), \
                patch.object(loading.connection, "record_audit_events", audit):
            loading.run_jobs(
                [job], "replace", self.reader, self.writer,
                log=lambda *_: None, actor="qa-operator",
            )
        event = audit.call_args.args[0][0]
        self.assertEqual(event["actor"], "qa-operator")
        self.assertEqual(event["action"], "INSERT")
        self.assertEqual(event["table_name"], "mislaka_q01_profile")
        self.assertIsInstance(event["event_time_utc"], datetime)
        self.assertEqual(event["event_time_utc"].tzinfo, timezone.utc)

    def test_one_failure_does_not_stop_others_and_append_mode(self):
        frame = pd.DataFrame([{"a": 1}])
        save = MagicMock(side_effect=[RuntimeError("db"), 1])
        result, _ = self.load([frame, frame], "append", save)
        self.assertEqual(list(result["failed"]), ["mislaka_q01_profile [2026-03]"])
        self.assertEqual(result["loaded"], {"mislaka_q02_categorical [2026-03]": 1})

    def test_invalid_arguments(self):
        for args in (([], date(2026, 1, 1), date(2026, 1, 2), "replace"),
                     ([(1, 1)], date(2026, 1, 5), date(2026, 1, 31), "replace"),
                     ([(1, 1)], date(2026, 2, 1), date(2026, 1, 2), "replace"),
                     ([(1, 1)], date(2026, 1, 1), date(2026, 1, 2), "drop")):
            with self.assertRaises(ValueError):
                loading.load_tables(*args, reader=self.reader, writer=self.writer)

    def test_delete_tables_uses_confirmed_drop(self):
        engine = MagicMock()
        with patch.object(loading.connection, "delete_table") as drop, \
                patch.object(loading.connection, "record_audit_event"):
            loading.delete_tables([(1, 1)], engine, log=lambda *_: None)
        drop.assert_called_once_with("mislaka_q01_profile", engine, confirm=True)

    def test_existing_tables_filters_to_catalog(self):
        with patch.object(loading.connection, "list_tables", return_value=["mislaka_q03_numeric", "other"]):
            self.assertEqual(loading.existing_tables(MagicMock()), [(1, 3)])

    def test_inventory_and_plan_statuses(self):
        frame = pd.DataFrame([{"period_start": "2026-10-01", "period_end": "2026-10-31",
                               "row_count": 3, "run_count": 1, "last_loaded_at": "t"}])
        with patch.object(loading.connection, "list_tables", return_value=["mislaka_q01_profile"]), \
                patch.object(loading.connection, "list_periods", return_value=frame), \
                patch.object(loading.connection, "read_latest_load_events", return_value=pd.DataFrame()):
            stored = loading.inventory(MagicMock())
        self.assertEqual(list(stored), [(1, 1)])
        periods = [(date(2026, 10, 1), date(2026, 10, 31)),
                   (date(2026, 11, 1), date(2026, 11, 30))]
        jobs = loading.plan_jobs([(1, 1), (1, 2)], periods, stored)
        self.assertEqual([j["status"] for j in jobs],
                         ["exists", "new", "new", "new"])
        self.assertFalse(jobs[2]["table_exists"])
        with self.assertRaises(ValueError):
            loading.plan_jobs([(1, 1)], [(date(2026, 10, 5), date(2026, 10, 6))], stored)

    def test_inventory_accepts_audited_empty_snapshot(self):
        empty_events = pd.DataFrame([{
            "table_name": "mislaka_q04_anomalies_duplicates",
            "period_start": date(2026, 10, 1),
            "period_end": date(2026, 10, 31),
            "status": "EMPTY",
            "event_time_utc": "t",
            "details": "No duplicates",
        }])
        with patch.object(loading.connection, "list_tables", return_value=["mislaka_q04_anomalies_duplicates"]), \
                patch.object(loading.connection, "list_periods", return_value=pd.DataFrame()), \
                patch.object(loading.connection, "read_latest_load_events", return_value=empty_events):
            stored = loading.inventory(MagicMock())
        self.assertTrue(stored[(1, 4)][0]["empty_snapshot"])
        self.assertEqual(stored[(1, 4)][0]["rows"], 0)

    def test_delete_periods_uses_confirmed_delete(self):
        engine = MagicMock()
        with patch.object(loading.connection, "delete_period", return_value=4) as delete, \
                patch.object(loading.connection, "record_audit_event"):
            total = loading.delete_periods([((1, 1), date(2026, 1, 1), date(2026, 1, 31))], engine, log=lambda *_: None)
        self.assertEqual(total, 4)
        delete.assert_called_once_with("mislaka_q01_profile", date(2026, 1, 1), date(2026, 1, 31), engine, confirm=True)


class ProjectStructureTests(unittest.TestCase):
    def test_entry_point_has_main_guard(self):
        self.assertTrue(callable(entry_point.main))

    def test_no_notebooks_or_widgets(self):
        self.assertEqual(list(ROOT.rglob("*.ipynb")), [])
        self.assertFalse((ROOT / "notebooks").exists())
        for path in list((ROOT / "validation_app").rglob("*.py")) + [ROOT / "main.py"]:
            text = path.read_text(encoding="utf-8")
            for forbidden in ("ipywidgets", "IPython", "nbformat", "jupyter"):
                self.assertNotIn(forbidden, text, path)


if __name__ == "__main__":
    unittest.main()