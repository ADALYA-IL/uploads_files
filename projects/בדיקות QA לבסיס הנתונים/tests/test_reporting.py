"""Offline tests for period comparison and Excel export; no database access."""

import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch

import openpyxl
import pandas as pd

from validation_app import catalog, reporting
from validation_app.periods import (
    daily_test_days,
    parse_period,
    previous_month,
    previous_year,
    validate_month_period,
)

SELECTED = (date(2026, 11, 1), date(2026, 11, 30))
REFERENCE = (date(2026, 10, 1), date(2026, 10, 31))


def quality(value):
    return {"value": value, "kind": "quality", "unit": "%"}


def activity(value):
    return {"value": value, "kind": "activity", "unit": "value"}


def synthetic_reader(engine, source, topic, period):
    current = period[0].month == 11
    if topic == 1:
        return pd.DataFrame([{"total_records": 1000,
                              "missing_route_id": 80 if current else 10,
                              "distinct_route_id": 20 if current else 18}])
    if topic == 2:
        return pd.DataFrame([
            {"field_name": "status", "field_value": "OK",
             "records": 800 if current else 900, "pct_records": 80 if current else 90},
            {"field_name": "status", "field_value": "FAILED",
             "records": 200 if current else 100, "pct_records": 20 if current else 10},
        ])
    if topic == 3:
        return pd.DataFrame([{"field_name": "distance", "record_count": 1000,
                              "avg_value": 12 if current else 10}])
    if topic == 4:
        return pd.DataFrame([{
            "total_records": 1000,
            "pct_missing_route": 8 if current else 2,
            "duplicate_business_keys": 900,
            "duplicate_eligible_records": 950,
            "duplicate_keys": 4 if current else 2,
            "duplicate_excess_records": 3 if current else 1,
            "duplicate_max_copies_per_key": 3 if current else 2,
            "pct_duplicate_excess_records": 0.3 if current else 0.1,
        }])
    if topic == 5:
        return pd.DataFrame([{"records": 1000, "active_days": 30, "active_lines": 20}])
    if topic == 6:
        return pd.DataFrame([{"entity_type": "route", "entity_id": "1",
                              "overlapping_days": 2 if current else 0}])
    return pd.DataFrame([{"route_id": "1", "duplicate_records": 4 if current else 0,
                          "excess_records": 3 if current else 0}])


class PeriodTests(unittest.TestCase):
    def test_parse_and_comparison_modes(self):
        self.assertEqual(parse_period("2024-02"), (date(2024, 2, 1), date(2024, 2, 29)))
        self.assertEqual(parse_period("2024-02-10"), (date(2024, 2, 10),) * 2)
        self.assertEqual(previous_month((date(2024, 3, 1), date(2024, 3, 31))),
                         (date(2024, 2, 1), date(2024, 2, 29)))
        self.assertEqual(previous_month((date(2026, 1, 1), date(2026, 1, 31))),
                         (date(2025, 12, 1), date(2025, 12, 31)))
        self.assertEqual(previous_year((date(2024, 2, 1), date(2024, 2, 29))),
                         (date(2023, 2, 1), date(2023, 2, 28)))
        self.assertEqual(previous_year((date(2023, 2, 1), date(2023, 2, 28))),
                         (date(2022, 2, 1), date(2022, 2, 28)))
        self.assertEqual(previous_year((date(2025, 2, 1), date(2025, 2, 28))),
                         (date(2024, 2, 1), date(2024, 2, 29)))
        self.assertEqual(previous_month((date(2026, 11, 1), date(2026, 11, 30))),
                         (date(2026, 10, 1), date(2026, 10, 31)))
        self.assertEqual(previous_month((date(2026, 3, 1), date(2026, 3, 15))),
                         (date(2026, 2, 1), date(2026, 2, 15)))
        self.assertEqual(previous_month((date(2026, 1, 1), date(2026, 3, 31))),
                         (date(2025, 12, 1), date(2026, 2, 28)))
        self.assertEqual(previous_year((date(2026, 1, 1), date(2026, 3, 31))),
                         (date(2025, 1, 1), date(2025, 3, 31)))
        with self.assertRaises(ValueError):
            validate_month_period(date(2026, 3, 5), date(2026, 3, 31))

    def test_invalid_periods(self):
        for invalid in ("2026-1", "2026-02-30", "2026-13", "", "26-01"):
            with self.assertRaises(ValueError):
                parse_period(invalid)

    def test_daily_test_days_use_the_same_day_and_clamp_to_month_end(self):
        self.assertEqual(
            daily_test_days(date(2026, 12, 6)),
            (date(2026, 11, 6), date(2026, 10, 6)),
        )
        self.assertEqual(
            daily_test_days(date(2026, 3, 31)),
            (date(2026, 2, 28), date(2026, 1, 31)),
        )


class MetricTests(unittest.TestCase):
    def test_six_result_shapes_keep_english_names(self):
        frames = {
            1: pd.DataFrame([{"total_records": 100, "missing_route_id": 8, "distinct_route_id": 20}]),
            2: pd.DataFrame([{"field_name": "status", "field_value": "OK", "records": 80, "pct_records": 80}]),
            3: pd.DataFrame([{"field_name": "distance", "record_count": 100, "avg_value": 7.5}]),
            4: pd.DataFrame([{
                "total_records": 100, "missing_route": 8, "pct_missing_route": 8,
                "duplicate_business_keys": 80, "duplicate_keys": 4,
                "duplicate_excess_records": 5, "pct_duplicate_excess_records": 5,
            }]),
            5: pd.DataFrame([{"records": 100, "active_days": 20, "active_lines": 12}]),
            6: pd.DataFrame([{"entity_type": "route", "assignment_type": "cluster",
                              "entity_id": "1", "overlapping_days": 2, "distinct_assignments": 2}]),
        }
        obs = {t: reporting.metric_observations(f, t, 30) for t, f in frames.items()}
        self.assertEqual(obs[1][("all", "missing_route_id")]["value"], 8)
        self.assertIn(("field_name=status | field_value=OK", "pct_records"), obs[2])
        self.assertIn(("field_name=distance", "avg_value"), obs[3])
        self.assertEqual(obs[4][("all", "pct_missing_route")]["kind"], "quality")
        self.assertAlmostEqual(obs[5][("all", "active_days")]["value"], 66.666666, places=5)
        self.assertEqual(next(v for k, v in obs[6].items() if k[1] == "overlapping_days")["kind"], "quality")
        self.assertEqual(obs[4][("all", "duplicate_excess_records")]["kind"], "quality")
        self.assertEqual(obs[4][("all", "duplicate_business_keys")]["kind"], "activity")

    def test_category_risk_is_specific_and_known_failure_values_are_named(self):
        frame = pd.DataFrame([
            {"field_name": "schedule_status", "field_value": "אי ביצוע",
             "records": 20, "pct_records": 10},
            {"field_name": "schedule_status", "field_value": "בוצע",
             "records": 180, "pct_records": 90},
            {"field_name": "trip_status", "field_value": "rb",
             "records": 100, "pct_records": 100},
            {"field_name": "valid_trip", "field_value": "0",
             "records": 5, "pct_records": 5},
        ])
        observations = reporting.metric_observations(frame, 2, 30)
        failed = observations[
            ("field_name=schedule_status | field_value=אי ביצוע", "pct_records")
        ]
        completed = observations[
            ("field_name=schedule_status | field_value=בוצע", "pct_records")
        ]
        coded_status = observations[
            ("field_name=trip_status | field_value=rb", "pct_records")
        ]
        invalid_trip = observations[
            ("field_name=valid_trip | field_value=0", "pct_records")
        ]
        self.assertEqual(failed["kind"], "quality")
        self.assertEqual(failed["category_records"], 20)
        self.assertEqual(failed["field_total_records"], 200)
        self.assertEqual(completed["kind"], "distribution")
        self.assertEqual(coded_status["kind"], "distribution")
        self.assertEqual(invalid_trip["kind"], "quality")

        severe = reporting.classify(
            {"value": 10, "kind": "quality", "unit": "%"},
            {"value": 1, "kind": "quality", "unit": "%"},
            reporting.DEFAULT_THRESHOLDS,
        )
        self.assertEqual(severe[0], "חמור")
        why, action = reporting.explain_finding(
            "pct_records",
            "field_name=schedule_status | field_value=אי ביצוע",
            {
                "value": 10, "kind": "quality", "unit": "%",
                "category_records": 20, "field_total_records": 200,
            },
            {
                "value": 1, "kind": "quality", "unit": "%",
                "category_records": 2, "field_total_records": 200,
            },
            severe[0], severe[3], severe[4],
        )
        self.assertIn("schedule_status = אי ביצוע", why)
        self.assertIn("2/200 רשומות → 20/200 רשומות", why)
        self.assertIn("schedule_status = אי ביצוע", action)

        contextual = reporting.classify(
            {"value": 80, "kind": "distribution", "unit": "%"},
            {"value": 10, "kind": "distribution", "unit": "%"},
            reporting.DEFAULT_THRESHOLDS,
        )
        self.assertEqual(contextual[0], "הקשר תפעולי")

    def test_empty_frame_has_no_observations(self):
        self.assertEqual(reporting.metric_observations(pd.DataFrame(), 1, 30), {})

    def test_profile_months_align_by_offset_and_tripid_aliases(self):
        frame = pd.DataFrame([
            {"YEAR": 2026, "MONTH": 11, "total_records": 100,
             "distinct_trip_id": 25, "missing_trip_id": 5},
            {"YEAR": 2026, "MONTH": 12, "total_records": 120,
             "distinct_trip_id": 30, "missing_trip_id": 6},
        ])
        obs = reporting.metric_observations(
            frame, 1, 61, date(2026, 11, 1)
        )
        self.assertEqual(obs[("month_index=0", "distinct_trip_id")]["value"], 25)
        self.assertEqual(obs[("month_index=1", "distinct_trip_id")]["value"], 30)
        self.assertEqual(obs[("month_index=0", "missing_trip_id")]["value"], 5)

    def test_assignment_findings_compare_monthly_counts_not_event_dates(self):
        selected = (date(2026, 11, 1), date(2026, 11, 30))
        reference = (date(2026, 10, 1), date(2026, 10, 31))

        def reader(engine, source, topic, period):
            event_date = "2026-11-12" if period == selected else "2026-10-12"
            previous_date = "2026-11-11" if period == selected else "2026-10-11"
            count = 5 if period == selected else 3
            return pd.DataFrame([{
                "year": period[0].year, "month": period[0].month,
                "detected_date": event_date, "relationship": "route -> cluster",
                "source_key": "R1", "finding_type": "CHANGED_PRIMARY_MAPPING",
                "previous_date": previous_date, "from_value": "A", "to_value": "B",
                "from_description": "A", "to_description": "B",
                "records_for_target": count, "mappings_on_day": 1,
            }])

        report = reporting.build_report(
            None, selected, reference, [(1, 6)], reader=reader,
            cross_world_sources=[],
        )
        finding = next(
            row for row in report["rows"] if row["metric"] == "records_for_target"
        )
        self.assertEqual(finding["selected_value"], 5)
        self.assertEqual(finding["reference_value"], 3)
        self.assertNotEqual(finding["חומרה"], "לא נבדק")

    def test_unchanged_assignment_rows_are_pruned_during_report_build(self):
        selected = (date(2026, 11, 1), date(2026, 11, 30))
        reference = (date(2026, 10, 1), date(2026, 10, 31))
        frame = pd.DataFrame([{
            "year": 2026, "month": 11, "detected_date": "2026-11-12",
            "relationship": "route -> cluster", "source_key": "R1",
            "finding_type": "CHANGED_PRIMARY_MAPPING",
            "previous_date": "2026-11-11", "from_value": "A", "to_value": "B",
            "from_description": "A", "to_description": "B",
            "records_for_target": 5, "mappings_on_day": 1,
        }])

        progress = []
        report = reporting.build_report(
            None, selected, reference, [(1, 6)],
            reader=lambda *_: frame, cross_world_sources=[],
            progress=progress.append,
        )

        self.assertEqual(report["rows"], [])
        self.assertTrue(all(
            row["סטטוס"] == "זמין" for row in report["audit"]
        ))
        self.assertTrue(any("reading saved snapshots" in message for message in progress))
        self.assertTrue(any("comparison complete" in message for message in progress))
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(reporting, "REPORTS_DIR", Path(folder)):
            path = reporting.export_reports(
                report, output_mode="combined"
            )[0]
            workbook = openpyxl.load_workbook(path, data_only=True)
            sheet = workbook[reporting.TEMPLATE_SHEETS[6]]
            headers = [cell.value for cell in sheet[4]]
            no_changes = next(sheet.iter_rows(min_row=5))
            self.assertEqual(no_changes[headers.index("סטטוס")].value, "תקין")
            self.assertIn(
                "לא נמצאו שינויים",
                no_changes[headers.index("מה נמצא?")].value,
            )
            workbook.close()

    def test_q06_summary_report_compares_database_aggregates(self):
        selected = (date(2026, 11, 1), date(2026, 11, 30))
        reference = (date(2026, 10, 1), date(2026, 10, 31))

        def reader(engine, source, topic, period):
            current = period == selected
            return pd.DataFrame([{
                "relationship": "route -> cluster",
                "finding_type": "MULTIPLE_SAME_DAY",
                "previous_date": "2026-10-10" if not current else "2026-11-10",
                "detected_date": "2026-10-20" if not current else "2026-11-20",
                "peak_daily_mappings": 1 if not current else 2,
                "transition_events": 2 if not current else 4,
                "entity_months": 1 if not current else 3,
            }])

        report = reporting.build_report(
            None, selected, reference, [(1, 6)],
            reader=reader,
            cross_world_sources=[],
            q06_summary=True,
        )

        self.assertEqual(report["summary_topics"], [6])
        self.assertEqual(
            {row["metric"] for row in report["rows"]},
            {"transition_events", "entity_months", "peak_daily_mappings"},
        )
        self.assertTrue(all(
            "relationship=route -> cluster" in row["key"]
            for row in report["rows"]
        ))
        self.assertEqual(
            reporting._assignment_details(report["rows"][0])["מזהה ישות / מקט"],
            "קבוצה מסוכמת",
        )

        with tempfile.TemporaryDirectory() as folder, \
                patch.object(reporting, "REPORTS_DIR", Path(folder)):
            path = reporting.export_reports(report, output_mode="combined")[0]
            workbook = openpyxl.load_workbook(path, data_only=True)
            sheet = workbook[reporting.TEMPLATE_SHEETS[6]]
            headers = [cell.value for cell in sheet[4]]
            self.assertTrue(any(
                row[headers.index("סטטוס")].value == "סיכום מקובץ"
                for row in sheet.iter_rows(min_row=5)
            ))
            workbook.close()

    def test_skipped_q06_does_not_read_snapshots_and_is_explained_in_workbook(self):
        selected = (date(2026, 11, 1), date(2026, 11, 30))
        reference = (date(2026, 10, 1), date(2026, 10, 31))
        progress = []

        def unexpected_reader(*_):
            self.fail("Skipped q06 snapshots must not be read.")

        report = reporting.build_report(
            None, selected, reference, [(1, 6)],
            reader=unexpected_reader,
            cross_world_sources=[],
            skipped_topics={6},
            progress=progress.append,
        )

        self.assertEqual(report["rows"], [])
        self.assertEqual(report["skipped_topics"], [6])
        self.assertTrue(all(
            row["סטטוס"] == "דולג בדוח לחיסכון בזמן"
            for row in report["audit"]
        ))
        self.assertTrue(any("skipping q06 snapshot processing" in message
                            for message in progress))

        with tempfile.TemporaryDirectory() as folder, \
                patch.object(reporting, "REPORTS_DIR", Path(folder)):
            path = reporting.export_reports(report, output_mode="combined")[0]
            workbook = openpyxl.load_workbook(path, data_only=True)
            sheet = workbook[reporting.TEMPLATE_SHEETS[6]]
            headers = [cell.value for cell in sheet[4]]
            skipped_row = next(sheet.iter_rows(min_row=5))
            self.assertEqual(
                skipped_row[headers.index("סטטוס")].value,
                "דולג לחיסכון בזמן",
            )
            self.assertIn(
                "דולגה כדי לקצר",
                skipped_row[headers.index("מה נמצא?")].value,
            )
            workbook.close()

    def test_large_report_caps_details_and_marks_the_summary(self):
        selected = (date(2026, 11, 1), date(2026, 11, 30))
        reference = (date(2026, 10, 1), date(2026, 10, 31))

        def reader(engine, source, topic, period):
            current = period == selected
            return pd.DataFrame([{
                "year": period[0].year, "month": period[0].month,
                "detected_date": period[0].isoformat(),
                "relationship": "route -> cluster",
                "source_key": f"R{index}",
                "finding_type": "CHANGED_PRIMARY_MAPPING",
                "previous_date": period[0].isoformat(),
                "from_value": "A", "to_value": "B",
                "from_description": "A", "to_description": "B",
                "records_for_target": 1000 - index * 100 if current else 10,
                "mappings_on_day": 1,
            } for index in range(3)])

        report = reporting.build_report(
            None, selected, reference, [(4, 6)], reader=reader,
            cross_world_sources=[],
        )
        self.assertEqual(len(report["rows"]), 3)

        with tempfile.TemporaryDirectory() as folder, \
                patch.object(reporting, "REPORTS_DIR", Path(folder)), \
                patch.object(reporting, "SUMMARY_ROW_CAP", 2), \
                patch.object(reporting, "ASSIGNMENT_DETAIL_ROW_CAP", 2):
            path = reporting.export_reports(
                report, output_mode="combined"
            )[0]
            workbook = openpyxl.load_workbook(path, data_only=True)
            summary = workbook[reporting.TEMPLATE_SHEETS[0]]
            summary_headers = [cell.value for cell in summary[4]]
            summary_rows = list(summary.iter_rows(min_row=5, values_only=True))
            summary_finding_col = summary_headers.index("מה קרה?")
            summary_notice = next(
                row for row in summary_rows
                if row[summary_headers.index("מצב שינוי")] == "סיכום מקוצר"
            )
            self.assertIn(
                "סיכום מקוצר",
                summary_notice[summary_headers.index("מצב שינוי")],
            )
            self.assertIn("2 מתוך 3", summary_notice[summary_finding_col])

            details = workbook[reporting.TEMPLATE_SHEETS[6]]
            detail_headers = [cell.value for cell in details[4]]
            detail_rows = list(details.iter_rows(min_row=5, values_only=True))
            detail_notice = next(
                row for row in detail_rows
                if row[detail_headers.index("סטטוס")] == "פירוט מוגבל"
            )
            self.assertIn("2 מתוך 3", detail_notice[detail_headers.index("מה נמצא?")])
            workbook.close()

    def test_coverage_entity_details_are_capped_with_their_full_count_reported(self):
        rows = [{
            "table": "vm_stations_q05_coverage",
            "metric": "active_lines",
            "key": "all",
            "חומרה": "תקין",
            "difference": 0,
            "סוג": "activity",
        }]
        rows.extend({
            "table": "vm_stations_q05_coverage",
            "metric": "coverage_entity_present",
            "key": f"entity_type=stop | entity_id=S{index}",
            "חומרה": "חמור" if index == 4 else "חשד",
            "difference": 1,
            "סוג": "activity",
        } for index in range(5))

        with patch.object(reporting, "COVERAGE_DETAIL_ROW_CAP", 2):
            limited = reporting._topic_report_rows(rows, 5)

        self.assertEqual(len(limited), 3)
        self.assertIn("active_lines", {row["metric"] for row in limited})
        self.assertEqual(reporting._coverage_detail_row_count(rows), 5)
        self.assertEqual(reporting._coverage_detail_row_count(limited), 2)

    def test_threshold_missing_zero_improvement_and_activity(self):
        thresholds = reporting.validate_thresholds()
        self.assertEqual(reporting.classify(None, quality(1), thresholds)[0], "לא ידוע")
        self.assertEqual(reporting.classify(quality(1), None, thresholds)[0], "לא ידוע")
        self.assertEqual(reporting.classify(quality(8), quality(2), thresholds)[0], "חמור")
        zero = reporting.classify(quality(2), quality(0), thresholds)
        self.assertEqual(zero[0], "חשד")
        self.assertIsNone(zero[2])
        self.assertEqual(reporting.classify(quality(0.1), quality(3), thresholds)[0], "שיפור")
        self.assertEqual(reporting.classify(quality(0.5), quality(0.5), thresholds)[0], "תקין")
        self.assertEqual(reporting.classify(activity(50), activity(10), thresholds)[0], "חמור")

    def test_custom_thresholds_change_the_result(self):
        strict = reporting.validate_thresholds({"rate_warning": 0.1, "rate_severe": 0.5})
        self.assertEqual(reporting.classify(quality(0.6), quality(0.6), strict)[0], "חמור")
        for bad in ({"rate_warning": 10, "rate_severe": 5}, {"nope": 1}, {"rate_warning": -1},
                    {"rate_warning": float("nan")}):
            with self.assertRaises(ValueError):
                reporting.validate_thresholds(bad)


class ReportTests(unittest.TestCase):
    def test_coverage_report_shows_exact_added_and_removed_entity_ids(self):
        def reader(engine, source, topic, period):
            ids = {"STOP-1", "STOP-2"} if period[0].month == 11 else {"STOP-2", "STOP-3"}
            rows = [{
                "year": period[0].year, "month": period[0].month,
                "active_days": 20, "active_stops": len(ids),
                "entity_type": None, "entity_id": None,
            }]
            rows.extend({
                "year": period[0].year, "month": period[0].month,
                "active_days": None, "active_stops": None,
                "entity_type": "active_stops", "entity_id": entity_id,
            } for entity_id in sorted(ids))
            return pd.DataFrame(rows)

        report = reporting.build_report(
            None, SELECTED, REFERENCE, [(1, 5)], reader=reader,
            cross_world_sources=[],
        )
        membership_rows = [
            row for row in report["rows"]
            if row["metric"] == "coverage_entity_present"
        ]
        changes = reporting._topic_report_rows(membership_rows, 5)
        details = reporting._finding_rows(changes)
        self.assertEqual(len(changes), 2)
        self.assertEqual(
            {row["מצב ישות מול השוואה"] for row in details},
            {"נוסף בתקופה הנבחרת", "נעלם בתקופה הנבחרת"},
        )
        self.assertEqual(
            {reporting._display_key(row) for row in changes},
            {"active_stops = STOP-1", "active_stops = STOP-3"},
        )

    def test_duplicate_report_shows_business_keys_and_period_presence(self):
        def reader(engine, source, topic, period):
            selected = period[0].month == 11
            keys = (
                [("TRIP-1", 2), ("STABLE", 3)]
                if selected else [("TRIP-2", 2), ("STABLE", 3)]
            )
            rows = [{
                "year": period[0].year, "month": period[0].month,
                "business_keys": 10, "eligible_records": 14,
                "duplicated_keys": 2, "excess_records": 3,
                "max_copies_per_key": 3, "pct_excess_records": 21.4,
                "row_type": "SUMMARY", "trip_key": None,
                "stop_sequence": None, "open_door_datetime": None,
                "copies": None,
            }]
            rows.extend({
                "year": period[0].year, "month": period[0].month,
                "business_keys": None, "eligible_records": None,
                "duplicated_keys": None, "excess_records": None,
                "max_copies_per_key": None, "pct_excess_records": None,
                "row_type": "DUPLICATE_KEY", "trip_key": trip_key,
                "stop_sequence": "1", "open_door_datetime": "08:00",
                "copies": copies,
            } for trip_key, copies in keys)
            return pd.DataFrame(rows)

        report = reporting.build_report(
            None, SELECTED, REFERENCE, [(3, 7)], reader=reader,
            cross_world_sources=[],
        )
        details = [
            row for row in report["rows"]
            if row["metric"] == "duplicate_key_copies"
        ]
        rendered = reporting._finding_rows(details)
        self.assertEqual(len(details), 3)
        self.assertEqual(
            {row["מפתח עסקי כפול / מצב"] for row in rendered},
            {
                "מפתח כפול חדש בתקופה הנבחרת",
                "המפתח אינו כפול בתקופה הנבחרת",
                "מפתח כפול בשתי התקופות",
            },
        )
        self.assertTrue(any(
            "TRIP-1" in reporting._display_key(row) for row in details
        ))

    def test_q07_summary_omits_detail_keys_and_marks_full_details_as_saved(self):
        def reader(engine, source, topic, period):
            current = period == SELECTED
            return pd.DataFrame([{
                "year": period[0].year,
                "month": period[0].month,
                "business_keys": 10,
                "eligible_records": 14 if current else 12,
                "duplicated_keys": 2 if current else 1,
                "excess_records": 3 if current else 1,
                "max_copies_per_key": 3 if current else 2,
                "pct_excess_records": 21.43 if current else 8.33,
                "row_type": "SUMMARY",
                "key_detail_status": "summary_only",
            }])

        report = reporting.build_report(
            None, SELECTED, REFERENCE, [(1, 7)],
            reader=reader,
            cross_world_sources=[],
            q07_summary=True,
        )
        duplicate_rows = [
            row for row in report["rows"]
            if row["table"].endswith("_q07_duplicates")
        ]
        self.assertTrue(report["q07_summary"])
        self.assertNotIn(
            "duplicate_key_copies",
            {row["metric"] for row in duplicate_rows},
        )
        details = reporting._finding_rows(duplicate_rows)
        duplicate_count = next(
            row for row in details if row["שם המדד המקורי"] == "duplicated_keys"
        )
        self.assertIn(
            "נשארו בטבלת התוצאות",
            duplicate_count["מפתח עסקי כפול / מצב"],
        )
        profile_rows, _ = reporting._profile_sheet_rows(
            report, report["rows"], {1, 7}
        )
        self.assertTrue(any(
            row.get("סטטוס") == "פירוט מצומצם" for row in profile_rows
        ))

    def test_executive_summary_includes_all_changes_without_severity_filtering(self):
        rows = [{
            "table": "mislaka_q01_profile",
            "metric": f"metric_{index}",
            "key": "all",
            "חומרה": "תקין" if index % 2 else "חשד",
            "difference": 1,
            "selected_value": 2,
            "reference_value": 1,
            "חודש נבחר": "11-2026",
            "comparison_values": [{
                "label": "10-2026", "value": 1,
                "difference": 1, "change_pct": 100,
            }],
            "למה": "threshold explanation",
            "פעולה": "automatic action",
        } for index in range(8)]
        summary = reporting._summary_rows(
            {"selected_period": SELECTED}, rows, [1]
        )
        self.assertEqual(len(summary), 8)
        self.assertEqual({row["מצב שינוי"] for row in summary}, {"שינוי"})
        self.assertTrue(all(
            "threshold" not in row["מה לבדוק עכשיו?"] for row in summary
        ))

    def test_numeric_distribution_statistics_are_all_reported(self):
        def reader(engine, source, topic, period):
            current = period[0].month == 11
            return pd.DataFrame([{
                "field_name": "distance_km",
                "record_count": 100,
                "min_value": 10.3 if current else 10.0,
                "median_value": 51.5 if current else 50.0,
                "p80_value": 77.25 if current else 75.0,
                "avg_value": 51.5 if current else 50.0,
                "max_value": 103.0 if current else 100.0,
            }])

        report = reporting.build_report(
            None, SELECTED, REFERENCE, [(1, 3)], reader=reader,
            cross_world_sources=[],
        )
        numeric_changes = [
            row for row in report["rows"]
            if row["metric"] in {
                "min_value", "median_value", "p80_value", "avg_value", "max_value"
            }
        ]
        summary = reporting._summary_rows(report, report["rows"], [1])
        self.assertEqual(
            {row["metric"] for row in numeric_changes},
            {"min_value", "median_value", "p80_value", "avg_value", "max_value"},
        )
        self.assertTrue(all(
            round(row["change_pct"], 1) == 3.0
            for row in numeric_changes
        ))
        self.assertEqual(
            {row["מה קרה?"].split(" / ")[-1] for row in summary
             if row["מה קרה?"].endswith(("_value", "_value / min_value"))},
            {"min_value", "median_value", "p80_value", "avg_value", "max_value"},
        )

    def test_assignment_report_distinguishes_parallel_from_observed_change(self):
        parallel = reporting._assignment_details({
            "metric": "records_for_target",
            "table": "vm_stations_q06_assignments",
            "key": (
                "finding_type=MULTIPLE_SAME_DAY | relationship=stop -> code "
                "| source_key=Station A | to_value=2"
            ),
            "selected_evidence": {
                "mappings_on_day": ["2"], "detected_date": ["2026-11-05"],
            },
        })
        transition = reporting._assignment_details({
            "metric": "records_for_target",
            "table": "vm_stations_q06_assignments",
            "key": (
                "finding_type=CHANGED_PRIMARY_MAPPING | relationship=stop -> code "
                "| source_key=Station A | from_value=1 | to_value=2"
            ),
            "selected_evidence": {
                "mappings_on_day": ["1"], "previous_date": ["2026-11-04"],
                "detected_date": ["2026-11-05"],
            },
        })
        self.assertIn("במקביל", parallel["אימות זמניות"])
        self.assertIn("אין בשאילתה תאריכי תוקף", transition["אימות זמניות"])

    def test_missing_excel_template_uses_a_verified_builtin_layout(self):
        report = reporting.build_report(
            None, SELECTED, REFERENCE, [(1, 1)], reader=synthetic_reader,
            cross_world_sources=[],
        )
        with patch.object(
            reporting, "_template_path",
            side_effect=FileNotFoundError("template missing"),
        ), tempfile.TemporaryDirectory() as folder, patch.object(
            reporting, "REPORTS_DIR", Path(folder)
        ):
            path = reporting.export_report(report)
            self.assertTrue(path.is_file())
            self.assertGreater(path.stat().st_size, 0)
            workbook = openpyxl.load_workbook(path, read_only=True)
            self.assertEqual(workbook.sheetnames, list(reporting.TEMPLATE_SHEETS))
            workbook.close()

    def test_daily_report_reads_back_successful_saved_snapshots(self):
        dates = (date(2026, 11, 6), date(2026, 10, 6))
        results = {
            "results": [{
                "source": 1, "topic": 1, "date": sample_date,
                "status": "SUCCESS" if index == 0 else "SKIPPED_EXISTING",
                "frame": None, "error": "",
            } for index, sample_date in enumerate(dates)]
        }
        calls = []

        def reader(engine, source, topic, period):
            calls.append((source, topic, period))
            return pd.DataFrame([{
                "YEAR": period[0].year, "MONTH": period[0].month,
                "total_records": 100, "missing_route_id": 5,
                "distinct_trip_id": 12,
            }])

        report = reporting.build_daily_report(
            results, dates, [(1, 1)], engine=object(), reader=reader
        )

        self.assertEqual(len(calls), 2)
        self.assertEqual(
            {call[2] for call in calls},
            {(dates[0], dates[0]), (dates[1], dates[1])},
        )
        self.assertTrue(report["daily_test_only"])
        self.assertTrue(all(row["חומרה"] != "לא נבדק" for row in report["rows"]))

    def test_daily_cross_source_counts_are_written_to_sheet_seven(self):
        dates = (date(2026, 11, 6), date(2026, 10, 6))
        selections = [(source, 1) for source in reporting.SOURCES]
        results = [{
            "source": source, "topic": topic, "date": sample_date,
            "status": "SUCCESS", "frame": None, "error": "",
        } for source, topic in selections for sample_date in dates]

        def reader(engine, source, topic, period):
            return pd.DataFrame([{
                "YEAR": period[0].year, "MONTH": period[0].month,
                "total_records": 100,
                "distinct_trip_id": source * 100 + period[0].day,
                "distinct_route_id": 10,
                "distinct_agency_id": 2,
                "distinct_stop_code": 20,
                "distinct_office_line_id": 5,
                "distinct_cluster_id": 3,
                "distinct_city_code": 4,
                "distinct_license_plate": 6,
                "distinct_shape_id": 7,
            }])

        report = reporting.build_daily_report(
            results, dates, selections, engine=object(), reader=reader
        )
        self.assertEqual(len(report["cross_world_rows"]), 108)
        comparison = next(
            row for row in report["cross_world_rows"]
            if row["period"] == "selected"
            and row["metric"] == "distinct_trip_id"
        )
        self.assertEqual(comparison["month"], "2026-11-06")
        self.assertEqual(comparison["source_a_value"], 106)
        self.assertEqual(comparison["source_b_value"], 206)

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "daily-cross-source.xlsx"
            reporting.export_report(report, path)
            workbook = openpyxl.load_workbook(path, data_only=True)
            sheet = workbook["07 השוואה בין מקורות"]
            self.assertEqual(sheet["A4"].value, "השוואה")
            self.assertEqual(sheet["B4"].value, "מדד")
            self.assertEqual(
                sheet.cell(4, 3).value, reporting.CROSS_WORLD_SOURCE_HEADERS[1]
            )
            self.assertEqual(
                sheet.cell(4, 5).value, reporting.CROSS_WORLD_SOURCE_HEADERS[2]
            )
            self.assertEqual(
                sheet.cell(5, 3).value, "התקופה הנבחרת\n2026-11-06"
            )
            row = next(
                row for row in sheet.iter_rows(min_row=6, values_only=True)
                if row[1] == "נסיעות ייחודיות"
                and row[0] == "התקופה הנבחרת"
            )
            self.assertEqual(row[2], 106)
            self.assertEqual(row[4], 206)
            self.assertEqual(row[6], 306)
            self.assertEqual(row[8], 406)
            city_row = next(
                row for row in sheet.iter_rows(min_row=6, values_only=True)
                if row[1] == "ערים" and row[0] == "התקופה הנבחרת"
            )
            self.assertEqual(city_row[8], "לא זמין")
            workbook.close()

    def test_daily_test_uses_the_standard_comparison_workbook_format(self):
        with tempfile.TemporaryDirectory() as directory:
            dates = (date(2026, 11, 6), date(2026, 10, 6))
            results = []
            for sample_date, total, missing in (
                (dates[0], 100, 8), (dates[1], 90, 2),
            ):
                results.append({
                    "source": 1, "topic": 1, "date": sample_date,
                    "status": "SUCCESS",
                    "frame": pd.DataFrame([{
                        "YEAR": sample_date.year, "MONTH": sample_date.month,
                        "total_records": total, "missing_route_id": missing,
                        "distinct_trip_id": 12,
                    }]),
                    "error": "",
                })
            report = reporting.build_daily_report(results, dates, [(1, 1)])
            self.assertTrue(report["daily_test_only"])
            self.assertEqual(report["selected_period"], (dates[0], dates[0]))
            self.assertIn("אין להשתמש תפעולית", reporting._report_subtitle(report))
            report["synthetic_demo"] = True
            with patch.object(reporting, "REPORTS_DIR", Path(directory)):
                paths = reporting.export_reports(report, output_mode="combined")
            self.assertEqual(len(paths), 1)
            self.assertTrue(paths[0].name.startswith(
                "DEMO_SYNTHETIC_Quality_Report_Combined_2026-11-06"
            ))
            workbook = openpyxl.load_workbook(paths[0], read_only=True)
            self.assertEqual(workbook.sheetnames, list(reporting.TEMPLATE_SHEETS))
            workbook.close()

    def test_multi_month_report_aggregates_counts_and_weights_rates(self):
        selected = (date(2026, 10, 1), date(2026, 11, 30))
        reference = (date(2026, 8, 1), date(2026, 9, 30))
        report = reporting.build_report(
            None, selected, reference, [(1, 1), (1, 3), (1, 4)],
            reader=synthetic_reader, cross_world_sources=[],
        )
        aggregated = reporting.aggregate_period_report(report)
        total_records = next(
            row for row in aggregated["rows"] if row["metric"] == "total_records"
        )
        missing_rate = next(
            row for row in aggregated["rows"] if row["metric"] == "missing_route_id"
        )
        numeric_average = next(
            row for row in aggregated["rows"] if row["metric"] == "avg_value"
        )
        self.assertEqual(total_records["selected_value"], 2000)
        self.assertEqual(total_records["reference_value"], 2000)
        self.assertEqual(missing_rate["selected_value"], 4.5)
        self.assertEqual(missing_rate["reference_value"], 1.0)
        self.assertEqual(numeric_average["selected_value"], 11.0)
        self.assertEqual(numeric_average["reference_value"], 10.0)
        self.assertEqual(len(aggregated["rows"]), len({
            (row["table"], row["metric"], row["key"])
            for row in report["rows"]
        }))

    def test_cross_world_comparison_is_count_only_and_uses_source_date_basis(self):
        counts = {1: 100, 2: 80, 3: 120, 4: 90}

        def reader(engine, source, topic, period):
            return pd.DataFrame([{
                "YEAR": period[0].year, "MONTH": period[0].month,
                "distinct_trip_id": counts[source],
                "distinct_route_id": 20, "distinct_agency_id": 5,
                "distinct_stop_code": 400 + source,
                "distinct_office_line_id": 30 + source,
                "distinct_cluster_id": 6,
                "distinct_city_code": 8 if source != 4 else None,
                "distinct_license_plate": 40,
                "distinct_shape_id": 12,
            }])

        rows, audit = reporting.cross_world_comparisons(
            None, SELECTED, REFERENCE, reader
        )
        comparison = next(
            row for row in rows
            if row["period"] == "selected"
            and row["month"] == "2026-11"
            and row["metric"] == "distinct_trip_id"
            and row["source_a"] == "mislaka"
            and row["source_b"] == "rishui_bitzua"
        )
        self.assertEqual(comparison["source_a_value"], 100)
        self.assertEqual(comparison["source_b_value"], 80)
        self.assertEqual(comparison["difference_b_minus_a"], -20)
        self.assertEqual(comparison["source_a_date_basis"], "transaction_date")
        self.assertEqual(comparison["source_b_date_basis"], "trip_start_date")
        self.assertIn("אין זו התאמת מזהים פרטנית", comparison["interpretation"])
        station_comparison = next(
            row for row in rows
            if row["period"] == "selected"
            and row["metric"] == "distinct_stop_code"
            and row["source_a"] == "mislaka"
            and row["source_b"] == "rishui_bitzua"
        )
        self.assertEqual(station_comparison["source_a_value"], 401)
        self.assertEqual(station_comparison["source_b_value"], 402)
        line_comparison = next(
            row for row in rows
            if row["period"] == "selected"
            and row["metric"] == "distinct_office_line_id"
            and row["source_a"] == "mislaka"
            and row["source_b"] == "rishui_bitzua"
        )
        self.assertEqual(line_comparison["source_a_value"], 31)
        self.assertEqual(line_comparison["source_b_value"], 32)

        city_comparison = next(
            row for row in rows
            if row["period"] == "selected"
            and row["metric"] == "distinct_city_code"
            and row["source_a"] == "mislaka"
            and row["source_b"] == "rishui_bitzua"
        )
        self.assertEqual(city_comparison["source_a_value"], 8)
        self.assertEqual(city_comparison["source_b_value"], 8)
        self.assertEqual(city_comparison["status"], "זמין")
        passenger_city_comparison = next(
            row for row in rows
            if row["period"] == "selected"
            and row["metric"] == "distinct_city_code"
            and row["source_a"] == "mislaka"
            and row["source_b"] == "pc_trip_station"
        )
        self.assertEqual(passenger_city_comparison["status"], "לא זמין במקור")
        self.assertIsNone(passenger_city_comparison["source_b_value"])
        self.assertIn("city_code", passenger_city_comparison["next_action"])
        cluster_comparison = next(
            row for row in rows
            if row["period"] == "selected"
            and row["metric"] == "distinct_cluster_id"
            and row["source_a"] == "mislaka"
            and row["source_b"] == "rishui_bitzua"
        )
        self.assertEqual(cluster_comparison["source_a_value"], 6)
        self.assertEqual(cluster_comparison["metric_label"], "אשכולות")
        self.assertEqual(len(rows), 2 * 6 * 9)
        self.assertEqual(len(audit), 8)

    def test_cross_world_reuses_q01_frames_already_read_for_report(self):
        calls = []

        def reader(engine, source, topic, period):
            calls.append((source, topic, period))
            return synthetic_reader(engine, source, topic, period)

        report = reporting.build_report(
            None, SELECTED, REFERENCE, [(1, 1), (2, 1)],
            reader=reader, cross_world_sources=[1, 2],
        )

        self.assertEqual(len(calls), 4)
        self.assertEqual(len(set(calls)), 4)
        self.assertTrue(report["cross_world_rows"])

    def test_cross_world_missing_snapshot_is_not_zero(self):
        def reader(engine, source, topic, period):
            if source == 2:
                raise RuntimeError("missing")
            return pd.DataFrame([{
                "YEAR": period[0].year, "MONTH": period[0].month,
                "distinct_trip_id": 10, "distinct_route_id": 2,
                "distinct_agency_id": 1,
            }])

        rows, _ = reporting.cross_world_comparisons(
            None, SELECTED, REFERENCE, reader
        )
        comparison = next(
            row for row in rows
            if row["period"] == "selected"
            and row["metric"] == "distinct_trip_id"
            and row["source_a"] == "mislaka"
            and row["source_b"] == "rishui_bitzua"
        )
        self.assertEqual(comparison["source_b_value"], None)
        self.assertEqual(comparison["status"], "לא נבדק")

    def test_cross_world_zero_month_is_distinct_from_missing_snapshot(self):
        def reader(engine, source, topic, period):
            if source == 1:
                return pd.DataFrame([{
                    "YEAR": 2026, "MONTH": 10, "distinct_trip_id": 4,
                    "distinct_route_id": 2, "distinct_agency_id": 1,
                }])
            return pd.DataFrame([
                {"YEAR": 2026, "MONTH": month, "distinct_trip_id": 20,
                 "distinct_route_id": 3, "distinct_agency_id": 2}
                for month in (10, 11)
            ])

        two_month_period = (date(2026, 10, 1), date(2026, 11, 30))
        rows, _ = reporting.cross_world_comparisons(
            None, two_month_period, two_month_period, reader, sources=[1, 2]
        )
        november = next(
            row for row in rows
            if row["month"] == "2026-11" and row["metric"] == "distinct_trip_id"
        )
        self.assertEqual(november["source_a_value"], 0)
        self.assertEqual(november["source_b_value"], 20)
        self.assertEqual(november["status"], "זמין")

    def test_audited_empty_duplicate_result_is_not_reported_as_missing(self):
        empty_period = (2, 7, SELECTED[0], SELECTED[1])

        def reader(engine, source, topic, period):
            return pd.DataFrame([{
                "duplicated_keys": 3, "excess_records": 2,
            }])

        report = reporting.build_report(
            None, SELECTED, REFERENCE, [(2, 7)], reader=reader,
            cross_world_sources=[], empty_snapshots={empty_period},
        )
        duplicate_row = next(row for row in report["rows"] if row["metric"] == "excess_records")
        self.assertEqual(duplicate_row["selected_value"], 0)
        self.assertEqual(duplicate_row["reference_value"], 2)
        self.assertEqual(duplicate_row["חומרה"], "שיפור")
        statuses = {row["סטטוס"] for row in report["audit"]}
        self.assertIn("תוצאה ריקה - ההרצה הושלמה", statuses)

    def test_focused_all_and_missing_reports(self):
        focused = reporting.build_report(None, SELECTED, REFERENCE, [(1, 4)], reader=synthetic_reader)
        self.assertEqual({r["table"] for r in focused["rows"]}, {"mislaka_q04_anomalies_duplicates"})
        full = reporting.build_report(None, SELECTED, REFERENCE, catalog.TABLES, reader=synthetic_reader)
        self.assertEqual(len(full["audit"]), 64)
        self.assertTrue(any(r["חומרה"] == "חמור" for r in full["rows"]))
        self.assertTrue(any(r["חומרה"] == "הקשר תפעולי" for r in full["rows"]))
        self.assertTrue(full["cross_world_rows"])
        self.assertEqual(len(full["cross_world_rows"]), 2 * 6 * 9)

        missing = reporting.build_report(None, SELECTED, REFERENCE, [(1, 1)],
                                         reader=lambda *args: pd.DataFrame())
        self.assertTrue(all(r["חומרה"] == "לא נבדק" for r in missing["rows"]))
        self.assertEqual({a["סטטוס"] for a in missing["audit"]}, {"לא נבדק - אין צילום שמור"})

    def test_read_failure_is_unknown_not_green(self):
        def failing(*args):
            raise RuntimeError("boom")

        report = reporting.build_report(None, SELECTED, REFERENCE, [(2, 3)], reader=failing)
        self.assertEqual({r["חומרה"] for r in report["rows"]}, {"לא נבדק"})
        self.assertEqual({a["סטטוס"] for a in report["audit"]}, {"לא נבדק - קריאה נכשלה"})

    def test_missing_month_is_not_checked_without_hiding_other_months(self):
        selected = (date(2026, 1, 1), date(2026, 2, 28))
        reference = (date(2025, 11, 1), date(2025, 12, 31))
        available = {
            (1, 4, date(2026, 1, 1), date(2026, 1, 31)),
            (1, 4, date(2025, 11, 1), date(2025, 11, 30)),
            (1, 4, date(2025, 12, 1), date(2025, 12, 31)),
        }

        def reader(engine, source, topic, period):
            return pd.DataFrame([{"total_records": 100, "pct_missing_route": 2}])

        report = reporting.build_report(
            None, selected, reference, [(1, 4)], reader=reader,
            cross_world_sources=[], available_snapshots=available,
        )
        february = next(row for row in report["rows"] if row["חודש נבחר"] == "02-2026")
        january = next(row for row in report["rows"] if row["חודש נבחר"] == "01-2026")
        self.assertEqual(february["חומרה"], "לא נבדק")
        self.assertEqual(january["חומרה"], "חשד")
        february_audit = [
            row for row in report["audit"]
            if row["חודש"] == "2026-02" and row["table"] == "mislaka_q04_anomalies_duplicates"
        ]
        self.assertEqual([row["סטטוס"] for row in february_audit], ["לא נבדק - חסר צילום"])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "monthly-report.xlsx"
            reporting.export_report(report, path)
            workbook = openpyxl.load_workbook(path, data_only=True)
            anomaly_sheet = workbook["04 חריגות עסקיות"]
            detail_headers = [cell.value for cell in anomaly_sheet[4]]
            severity_index = detail_headers.index("סטטוס")
            self.assertIn("לא נבדק", {
                row[severity_index].value for row in anomaly_sheet.iter_rows(min_row=5)
            })
            workbook.close()

    def test_merge_adds_previous_month_and_year_values(self):
        primary = reporting.build_report(
            None, SELECTED, REFERENCE, [(1, 4)], reader=synthetic_reader,
            cross_world_sources=[],
        )
        previous_month_report = reporting.build_report(
            None, SELECTED, (date(2026, 10, 1), date(2026, 10, 31)),
            [(1, 4)], reader=synthetic_reader, cross_world_sources=[],
        )
        previous_year_report = reporting.build_report(
            None, SELECTED, (date(2025, 11, 1), date(2025, 11, 30)),
            [(1, 4)], reader=synthetic_reader, cross_world_sources=[],
        )
        previous_two_month_report = reporting.build_report(
            None, SELECTED, (date(2026, 9, 1), date(2026, 9, 30)),
            [(1, 4)], reader=synthetic_reader, cross_world_sources=[],
        )
        merged = reporting.merge_baseline_reports(
            primary, previous_month_report, previous_year_report,
            previous_two_month=previous_two_month_report,
        )
        row = next(item for item in merged["rows"] if item["metric"] == "pct_missing_route")
        self.assertEqual(row["previous_month_period"], "2026-10-01 — 2026-10-31")
        self.assertEqual(row["previous_year_period"], "2025-11-01 — 2025-11-30")
        self.assertEqual(row["previous_month_value"], 2)
        self.assertEqual(row["previous_two_month_period"], "2026-09-01 — 2026-09-30")
        self.assertEqual(row["previous_two_month_value"], 2)
        self.assertEqual(row["previous_year_value"], 8)

    def test_export_reports_creates_one_workbook_per_source_and_summary(self):
        primary = reporting.build_report(
            None, SELECTED, REFERENCE, catalog.TABLES, reader=synthetic_reader
        )
        previous_month = reporting.build_report(
            None, SELECTED, REFERENCE, catalog.TABLES, reader=synthetic_reader
        )
        previous_year = reporting.build_report(
            None, SELECTED, (date(2025, 11, 1), date(2025, 11, 30)),
            catalog.TABLES, reader=synthetic_reader,
        )
        report = reporting.merge_baseline_reports(primary, previous_month, previous_year)
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(reporting, "REPORTS_DIR", Path(folder)):
            paths = reporting.export_reports(report)
            self.assertEqual(len(paths), 5)
            for path in paths[:4]:
                workbook = openpyxl.load_workbook(path)
                self.assertEqual(len(workbook.sheetnames), 8)
                self.assertEqual(workbook.sheetnames, list(reporting.TEMPLATE_SHEETS))
                self.assertTrue(all(sheet.sheet_view.rightToLeft for sheet in workbook.worksheets))
                headers = [cell.value for cell in workbook["01 חסרים ופרופיל"][4]]
                self.assertEqual(
                    headers[:len(reporting._detail_headers(report))],
                    list(reporting._detail_headers(report)),
                )
                self.assertTrue(all(
                    sheet.freeze_panes is None
                    for index, sheet in enumerate(workbook.worksheets)
                ))
                self.assertEqual(workbook["01 חסרים ופרופיל"]["A1"].fill.fgColor.rgb[-6:], "142C46")
                profile = workbook["01 חסרים ופרופיל"]
                duplicate_headers = [cell.value for cell in profile[4]]
                duplicate_metrics = {
                    row[duplicate_headers.index("שם המדד המקורי")].value
                    for row in profile.iter_rows(min_row=5)
                }
                self.assertIn("excess_records", duplicate_metrics)
                workbook.close()
            summary = openpyxl.load_workbook(paths[-1])
            self.assertEqual(summary.sheetnames, list(reporting.TEMPLATE_SHEETS))
            self.assertEqual(
                [cell.value for cell in summary["00 סיכום מנהלים"][4]],
                list(reporting.SUMMARY_HEADERS),
            )
            summary.close()

    def test_export_reports_can_write_combined_or_separate_only(self):
        primary = reporting.build_report(
            None, SELECTED, REFERENCE, catalog.TABLES, reader=synthetic_reader
        )
        previous_month = reporting.build_report(
            None, SELECTED, REFERENCE, catalog.TABLES, reader=synthetic_reader
        )
        previous_year = reporting.build_report(
            None, SELECTED, (date(2025, 11, 1), date(2025, 11, 30)),
            catalog.TABLES, reader=synthetic_reader,
        )
        report = reporting.merge_baseline_reports(primary, previous_month, previous_year)
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(reporting, "REPORTS_DIR", Path(folder)):
            combined = reporting.export_reports(report, output_mode="combined")
            self.assertEqual(len(combined), 1)
            self.assertIn("Combined", combined[0].name)

            separate = reporting.export_reports(report, output_mode="per_source")
            self.assertEqual(len(separate), 4)
            self.assertTrue(all("Combined" not in path.name for path in separate))

    def test_single_source_export_creates_only_one_workbook(self):
        report = reporting.build_report(
            None, SELECTED, REFERENCE, [(1, 1)], reader=synthetic_reader,
            cross_world_sources=[],
        )
        report["generated_at"] = datetime(
            2026, 12, 13, 9, 23, 21, tzinfo=timezone.utc
        )
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(reporting, "REPORTS_DIR", Path(folder)):
            progress = []
            paths = reporting.export_reports(report, progress=progress.append)
            self.assertEqual(len(paths), 1)
            self.assertNotIn("Combined", paths[0].name)
            self.assertTrue(any("Built worksheet 8/8" in item for item in progress))
            self.assertTrue(any("Verified Excel file" in item for item in progress))
            workbook = openpyxl.load_workbook(paths[0])
            self.assertEqual(workbook.sheetnames, list(reporting.TEMPLATE_SHEETS))
            self.assertTrue(all(
                "תאריך הכנת הדוח: 2026-12-13T09:23:21+00:00" in sheet["A2"].value
                for sheet in workbook.worksheets
            ))
            workbook.close()

    def test_assignment_report_names_entity_transition_and_dates(self):
        def transition_reader(engine, source, topic, period):
            current = period[0].month == 11
            return pd.DataFrame([{
                "year": period[0].year,
                "month": period[0].month,
                "detected_date": "2026-11-15" if current else "2026-10-15",
                "relationship": "office_line_id -> cluster_id",
                "source_key": "10641",
                "finding_type": "CHANGED_PRIMARY_MAPPING",
                "previous_date": "2026-11-10" if current else "2026-10-10",
                "from_value": "23",
                "from_description": "23 - Cluster Alpha",
                "to_value": "24",
                "to_description": "24 - Cluster Beta",
                "records_for_target": 200 if current else 100,
                "mappings_on_day": 1,
            }])

        report = reporting.build_report(
            None, SELECTED, REFERENCE, [(1, 6)],
            reader=transition_reader, cross_world_sources=[],
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "assignment-report.xlsx"
            reporting.export_report(report, path)
            workbook = openpyxl.load_workbook(path, data_only=True)
            sheet = workbook.worksheets[6]
            headers = [cell.value for cell in sheet[4]]
            transition = next(
                row for row in sheet.iter_rows(min_row=5, values_only=True)
                if row[headers.index("שם המדד המקורי")] == "records_for_target"
            )
            self.assertEqual(transition[headers.index("מזהה ישות / מקט")], "10641")
            self.assertIn("23", transition[headers.index("שיוך קודם / A")])
            self.assertIn("24", transition[headers.index("שיוך חדש / B")])
            self.assertEqual(
                transition[headers.index("עמודות מקור ב־DB")],
                "office_line_id & cluster_id",
            )
            self.assertEqual(transition[headers.index("סוג בדיקה")], "שינויי שיוך")
            self.assertLess(
                headers.index("מזהה ישות / מקט"),
                headers.index("שם המדד המקורי"),
            )
            self.assertEqual(
                transition[headers.index("מועד / טווח")],
                "2026-11-10 → 2026-11-15",
            )
            self.assertEqual(transition[headers.index("מתי?")], "11-2026")
            self.assertEqual(
                transition[headers.index("10-2026 – ערך")], 100
            )
            workbook.close()

    def test_categorical_finding_is_readable_by_source_column_and_value(self):
        report = reporting.build_report(
            None, SELECTED, REFERENCE, [(1, 2)],
            reader=synthetic_reader, cross_world_sources=[],
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "categorical-report.xlsx"
            reporting.export_report(report, path)
            workbook = openpyxl.load_workbook(path, data_only=True)
            sheet = workbook.worksheets[2]
            headers = [cell.value for cell in sheet[4]]
            finding = next(
                row for row in sheet.iter_rows(min_row=5, values_only=True)
                if row[headers.index("שם המדד המקורי")] == "pct_records"
                and row[headers.index("איפה / מזהה?")] == "status = FAILED"
            )
            self.assertEqual(finding[headers.index("עמודות מקור ב־DB")], "status")
            self.assertEqual(finding[headers.index("סוג בדיקה")], "התפלגות קטגורית")
            self.assertEqual(finding[headers.index("ערך נוכחי")], 20)
            self.assertEqual(finding[headers.index("10-2026 – ערך")], 10)
            self.assertIn("status = FAILED", finding[headers.index("סיבת הממצא")])
            self.assertIn("10.00%", finding[headers.index("סיבת הממצא")])
            workbook.close()

    def test_unselected_query_sheets_are_clearly_marked(self):
        report = reporting.build_report(
            None, SELECTED, REFERENCE, [(1, 1), (1, 3)],
            reader=synthetic_reader, cross_world_sources=[],
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "partial-report.xlsx"
            reporting.export_report(report, path)
            workbook = openpyxl.load_workbook(path, data_only=True)
            omitted_sheet = workbook["01 חסרים ופרופיל"]
            headers = [cell.value for cell in omitted_sheet[4]]
            duplicate_state_col = headers.index(
                reporting.DUPLICATE_KEY_STATUS_HEADER
            )
            duplicate_not_selected = next(
                row for row in omitted_sheet.iter_rows(min_row=5)
                if row[duplicate_state_col].value == "q07 not selected"
            )
            self.assertEqual(
                duplicate_not_selected[headers.index("סטטוס")].value,
                "לא נכלל",
            )
            workbook.close()

    def test_all_exports_use_a_consistent_readable_layout(self):
        primary = reporting.build_report(
            None, SELECTED, REFERENCE, catalog.TABLES, reader=synthetic_reader
        )
        previous_month_report = reporting.build_report(
            None, SELECTED, REFERENCE, catalog.TABLES, reader=synthetic_reader
        )
        previous_year_report = reporting.build_report(
            None, SELECTED, (date(2025, 11, 1), date(2025, 11, 30)),
            catalog.TABLES, reader=synthetic_reader,
        )
        report = reporting.merge_baseline_reports(
            primary, previous_month_report, previous_year_report
        )
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(reporting, "REPORTS_DIR", Path(folder)):
            paths = reporting.export_reports(report)
            template_keys = [1, 2, 3, 4, None]
            for output_path, source in zip(paths, template_keys):
                template = openpyxl.load_workbook(
                    reporting._template_path(source), data_only=False
                )
                output = openpyxl.load_workbook(output_path, data_only=False)
                self.assertEqual(output.sheetnames, template.sheetnames)
                for name in template.sheetnames:
                    expected, actual = template[name], output[name]
                    sheet_index = reporting.TEMPLATE_SHEETS.index(name)
                    topic = 7 if sheet_index == 7 else sheet_index
                    expected_headers = (
                        list(reporting.SUMMARY_HEADERS)
                        if sheet_index == 0
                        else list(reporting._detail_headers(report, topic))
                    )
                    if sheet_index == 1:
                        expected_headers.append(
                            reporting.DUPLICATE_KEY_STATUS_HEADER
                        )
                    if sheet_index == 7:
                        self.assertEqual(actual["A4"].value, "השוואה")
                        self.assertEqual(actual["B4"].value, "מדד")
                        self.assertEqual(actual["C4"].value,
                                         reporting.CROSS_WORLD_SOURCE_HEADERS[1])
                        self.assertIn("A4:A5", {
                            str(item) for item in actual.merged_cells.ranges
                        })
                        self.assertTrue(any(
                            item.min_col == 3 and item.min_row == 4
                            and item.max_row == 4
                            for item in actual.merged_cells.ranges
                        ))
                        self.assertTrue(any(
                            isinstance(actual.cell(5, column).value, str)
                            and "2026-11" in actual.cell(5, column).value
                            for column in range(3, actual.max_column + 1)
                        ))
                        continue
                    self.assertEqual(
                        [actual.cell(4, column).value
                         for column in range(1, len(expected_headers) + 1)],
                        expected_headers,
                    )
                    self.assertEqual(
                        actual.freeze_panes, None
                    )
                    self.assertTrue(actual.sheet_view.rightToLeft)
                    self.assertFalse(actual.sheet_view.showGridLines)
                    self.assertEqual(actual.merged_cells.ranges, expected.merged_cells.ranges)
                    for column, header in enumerate(expected_headers, 1):
                        cell = actual.cell(4, column)
                        self.assertEqual(cell.fill.fgColor.rgb[-6:], "142C46")
                        self.assertEqual(cell.font.color.rgb[-6:], "FFFFFF")
                        self.assertTrue(cell.font.bold)
                        self.assertTrue(cell.alignment.wrap_text)
                        self.assertEqual(
                            actual.column_dimensions[cell.column_letter].width,
                            reporting._report_column_width(
                                header, sheet_index == 0
                            ),
                        )
                    if sheet_index not in {0, 7}:
                        self.assertLess(
                            expected_headers.index("מקור מידע"),
                            expected_headers.index("סטטוס"),
                        )
                        self.assertLess(
                            expected_headers.index("שם המדד המקורי"),
                            expected_headers.index("עמודות מקור ב־DB"),
                        )
                        comparison_labels = [
                            item["label"] for item in report["comparison_periods"]
                        ]
                        value_indices = [
                            expected_headers.index(f"{label} – ערך")
                            for label in comparison_labels
                        ]
                        difference_indices = [
                            expected_headers.index(f"פער מול {label}")
                            for label in comparison_labels
                        ]
                        change_indices = [
                            expected_headers.index(f"שינוי מול {label} (%)")
                            for label in comparison_labels
                        ]
                        self.assertLess(max(value_indices), min(difference_indices))
                        self.assertLess(max(difference_indices), min(change_indices))
                        self.assertLess(
                            max(change_indices),
                            expected_headers.index("סיבת הממצא"),
                        )
                    for cell in ("A1", "A2"):
                        self.assertEqual(
                            actual[cell].fill.fgColor.rgb,
                            expected[cell].fill.fgColor.rgb,
                        )
                self.assertEqual(template.worksheets[0]["A5"].value, "חמור")
                template.close()
                output.close()

    def test_excel_is_concise_safe_and_reloadable(self):
        report = reporting.build_report(None, SELECTED, REFERENCE, catalog.TABLES, reader=synthetic_reader)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.xlsx"
            reporting.export_report(report, path)
            with self.assertRaises(FileExistsError):
                reporting.export_report(report, path)
            workbook = openpyxl.load_workbook(path)
            self.assertEqual(workbook.sheetnames, list(reporting.TEMPLATE_SHEETS))
            self.assertTrue(all(sheet.sheet_view.rightToLeft for sheet in workbook))
            self.assertTrue(all(cell.data_type != "f" for sheet in workbook for row in sheet for cell in row))
            headers = [cell.value for cell in workbook["01 חסרים ופרופיל"][4]]
            self.assertEqual(headers[:len(reporting._detail_headers(report))],
                             list(reporting._detail_headers(report)))
            self.assertIn("סיבת הממצא", headers)
            self.assertIn("מה לבדוק?", headers)
            profile_sheet = workbook["01 חסרים ופרופיל"]
            detail_row = next(
                row for row in profile_sheet.iter_rows(min_row=5)
                if row[headers.index("שם המדד המקורי")].value == "missing_route_id"
            )
            self.assertLess(
                len(str(detail_row[headers.index("מה נמצא?")].value)), 30
            )
            self.assertTrue(detail_row[headers.index("סיבת הממצא")].value)
            self.assertTrue(detail_row[headers.index("מה לבדוק?")].value)
            comparison_label = report["comparison_periods"][0]["label"]
            comparison_value = detail_row[headers.index(
                f"{comparison_label} – ערך"
            )].value
            comparison_difference = detail_row[headers.index(
                f"פער מול {comparison_label}"
            )].value
            self.assertEqual(comparison_value, 1)
            self.assertEqual(comparison_difference, 7)
            metrics = {
                row[headers.index("שם המדד המקורי")].value
                for row in workbook["01 חסרים ופרופיל"].iter_rows(min_row=5)
            }
            self.assertIn("missing_route_id", metrics)
            cross_sheet = workbook[reporting.TEMPLATE_SHEETS[7]]
            cross_headers = [
                cross_sheet.cell(4, column).value
                for column in range(1, 3)
            ]
            cross_metrics = {
                row[cross_headers.index("מדד")].value
                for row in cross_sheet.iter_rows(min_row=6)
            }
            self.assertIn("נסיעות ייחודיות", cross_metrics)
            workbook.close()

    def test_source_field_labels_explain_derived_metrics_and_assignments(self):
        self.assertEqual(
            reporting._source_column_label({
                "metric": "missing_trip_id", "key": "all",
                "table": "mislaka_q01_profile",
            }),
            "trip_id",
        )
        self.assertEqual(
            reporting._finding_label({
                "metric": "missing_trip_id", "key": "all",
                "table": "mislaka_q01_profile",
            }),
            "trip_id / missing_trip_id",
        )
        self.assertEqual(
            reporting._source_column_label({
                "metric": "records", "key": "assignment_type=אשכול | entity_id=5",
                "table": "vm_stations_q06_assignments",
            }),
            "office_line_id & cluster_id",
        )
        self.assertEqual(
            reporting._source_column_label({
                "metric": "records",
                "key": "relationship=route -> cluster | assignment_type=אשכול | entity_id=5",
                "table": "vm_stations_q06_assignments",
            }),
            "route & cluster",
        )
        self.assertEqual(
            reporting._source_column_label({
                "metric": "records",
                "key": "relationship=שם תחנה -> קוד תחנה | source_key=תחנה",
                "table": "pc_trip_station_q06_assignments",
            }),
            "stop_name & stop_code",
        )

    def test_derived_duplicate_metrics_name_the_actual_source_columns(self):
        metrics = (
            "duplicate_business_keys",
            "duplicate_eligible_records",
            "duplicate_keys",
            "duplicate_excess_records",
            "duplicate_max_copies_per_key",
            "pct_duplicate_excess_records",
        )
        expected_by_source = {
            1: (
                "card_id_bi & transaction_date & transaction_time & trip_id & "
                "office_line_id & stop_code & device_number"
            ),
            2: (
                "trip_start_date & agency_id & trip_id & office_line_id & direction & "
                "alternative & trip_start_time"
            ),
            3: "trip_date & trip_key & stop_sequence & stop_code & arrival_time",
            4: "trip_start_date & trip_key & stop_sequence & open_door_datetime",
        }
        self.assertEqual(reporting.DUPLICATE_SOURCE_COLUMNS, expected_by_source)
        for source, expected_columns in expected_by_source.items():
            table = catalog.table_name(source, 4)
            for metric in metrics:
                self.assertEqual(
                    reporting._source_column_label({
                        "metric": metric, "key": "all", "table": table,
                    }),
                    expected_columns,
                )

    def test_bus_operator_id_format_metric_is_a_comparable_quality_check(self):
        frame = pd.DataFrame([{"invalid_bus_operator_agency_id_count": 3}])
        observations = reporting.metric_observations(frame, 4, 30)
        observation = observations[
            ("field_name=agency_type | field_value=מפעילי אוטובוסים",
             "invalid_bus_operator_agency_id_count")
        ]
        self.assertEqual(observation["value"], 3)
        self.assertEqual(observation["kind"], "quality")
        for source, expected in reporting.BUS_OPERATOR_ID_SOURCE_COLUMNS.items():
            self.assertEqual(
                reporting._source_column_label({
                    "metric": reporting.BUS_OPERATOR_ID_METRIC,
                    "key": "all",
                    "table": catalog.table_name(source, 4),
                }),
                expected,
            )

    def test_duplicate_source_columns_are_written_to_the_excel_report(self):
        def duplicate_reader(engine, source, topic, period):
            if topic == 7:
                return pd.DataFrame([{
                    "business_keys": 80, "eligible_records": 100,
                    "duplicated_keys": 4, "excess_records": 5,
                    "max_copies_per_key": 3, "pct_excess_records": 5,
                }])
            return synthetic_reader(engine, source, topic, period)

        report = reporting.build_report(
            None, SELECTED, REFERENCE, [(1, 7)],
            reader=duplicate_reader, cross_world_sources=[],
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "duplicate-source-columns.xlsx"
            reporting.export_report(report, path)
            workbook = openpyxl.load_workbook(path, data_only=True)
            sheet = workbook["01 חסרים ופרופיל"]
            headers = [cell.value for cell in sheet[4]]
            source_column = headers.index("עמודות מקור ב־DB")
            metric_column = headers.index("שם המדד המקורי")
            expected_columns = reporting.DUPLICATE_SOURCE_COLUMNS[1]
            for metric in ("duplicated_keys", "excess_records",
                           "max_copies_per_key"):
                row = next(
                    row for row in sheet.iter_rows(min_row=5, values_only=True)
                    if row[metric_column] == metric
                )
                self.assertEqual(row[source_column], expected_columns)
            workbook.close()

    def test_structural_count_change_is_flagged_but_small_trip_growth_is_not(self):
        selected_month = (date(2026, 11, 1), date(2026, 11, 30))
        month_before = (date(2026, 10, 1), date(2026, 10, 31))
        year_before = (date(2025, 11, 1), date(2025, 11, 30))

        def report(reference_period, values):
            return {
                "selected_period": selected_month,
                "reference_period": reference_period,
                "audit": [],
                "rows": [
                    {
                        "table": "rishui_bitzua_q01_profile",
                        "metric": metric,
                        "key": "all",
                        "חודש נבחר": "2026-11",
                        "month_index": 1,
                        "חומרה": "תקין",
                        "למה": "לא נחצה סף",
                        "פעולה": "להמשיך מעקב",
                        "selected_value": current,
                        "reference_value": reference,
                        "difference": current - reference,
                        "change_pct": (current - reference) / reference * 100,
                    }
                    for metric, current, reference in values
                ],
            }

        values = [("distinct_cluster_id", 25, 24), ("distinct_trip_id", 15001000, 15000000)]
        merged = reporting.merge_baseline_reports(
            report(month_before, values),
            report(month_before, values),
            report(year_before, values),
        )
        structural = next(row for row in merged["rows"] if row["metric"] == "distinct_cluster_id")
        volume = next(row for row in merged["rows"] if row["metric"] == "distinct_trip_id")
        self.assertEqual(structural["חומרה"], "חמור")
        self.assertIn("שינוי בספירת קטגוריות מבנית", structural["למה"])
        self.assertEqual(volume["חומרה"], "תקין")

    def test_finding_explanations_name_the_source_metric_and_change(self):
        severity, _, _, why, action = reporting.classify(
            quality(4), quality(1), reporting.validate_thresholds()
        )
        why, action = reporting.explain_finding(
            "missing_trip_id", "all", quality(4), quality(1),
            severity, why, action,
        )
        self.assertIn("missing_trip_id", why)
        self.assertIn("3.00", why)
        self.assertIn("missing_trip_id", action)

    def test_excel_value_neutralizes_formulas(self):
        for unsafe in ("=SUM(A1:A2)", "+cmd", "-cmd", "@cmd"):
            self.assertTrue(reporting.excel_value(unsafe).startswith("'"))
        with self.assertRaises(ValueError):
            reporting.excel_value("x" * 32768)


if __name__ == "__main__":
    unittest.main()