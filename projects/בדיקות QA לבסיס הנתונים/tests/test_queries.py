"""Raw source SQL must match the original .sql files except for date literals."""

import ast
import csv
import re
import unittest
from datetime import date
from pathlib import Path

from validation_app import catalog
from validation_app.queries import pc_trip_station
from validation_app.periods import query_dates

ROOT = Path(__file__).resolve().parent.parent
SQL_FILES = {
    "mislaka": "מסלקה _ SQL מעודכן.sql",
    "rishui_bitzua": "רישוי וביצוע _ SQL מעודכן.sql",
    "vm_stations": "VM Stations _ SQL מעודכן.sql",
}


def mask_dates(sql):
    return re.sub(r"DATE '\d{4}-\d{2}-\d{2}'", "DATE '<date>'", sql)


def source_sections(path):
    text = path.read_text(encoding="utf-8")
    parts = re.split(r"(?m)^-- שאילתה (\d+):", text)
    sections = {}
    for index in range(1, len(parts), 2):
        body = f"-- שאילתה {parts[index]}:" + parts[index + 1]
        sections[int(parts[index])] = re.sub(r"(\n-- =+\s*)+$", "", body.rstrip())
    return sections


class RawQueryTests(unittest.TestCase):
    def test_18_queries_match_original_sql_files(self):
        checked = 0
        for source, (key, _) in catalog.SOURCES.items():
            if key not in SQL_FILES:
                continue
            sections = source_sections(ROOT / "sql" / SQL_FILES[key])
            self.assertEqual(sorted(sections), list(range(1, 8)))
            for topic in catalog.TOPICS:
                if topic == 6:
                    continue
                sql = catalog.raw_query(source, topic)("2026-01-01", "2026-12-31")
                self.assertEqual(
                    mask_dates(sql).strip(), mask_dates(sections[topic]).strip(), (key, topic)
                )
                checked += 1
        self.assertEqual(checked, 18)

    def test_each_function_is_explicit_with_full_sql_and_date_params(self):
        for source, (key, _) in catalog.SOURCES.items():
            path = ROOT / "validation_app" / "queries" / f"{key}.py"
            functions = [
                node
                for node in ast.parse(path.read_text(encoding="utf-8")).body
                if isinstance(node, ast.FunctionDef)
            ]
            tree = ast.parse(path.read_text(encoding="utf-8"))
            queries = next(
                node.value for node in tree.body
                if isinstance(node, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id == "QUERIES"
                        for target in node.targets)
            )
            active_functions = {
                function.name: function
                for function in functions
                if function.name in {f"query_{n:02d}" for n in range(1, 8)}
            }
            self.assertEqual([key.value for key in queries.keys], list(range(1, 8)))
            self.assertEqual(
                set(active_functions), {f"query_{n:02d}" for n in range(1, 8)}
            )
            for function in active_functions.values():
                self.assertEqual(
                    [a.arg for a in function.args.args], ["start_date", "end_date"]
                )
                sql = [n for n in ast.walk(function) if isinstance(n, ast.JoinedStr)]
                if function.name == "query_06":
                    self.assertFalse(sql)
                    self.assertIn(
                        "build_assignment_query", ast.unparse(function)
                    )
                else:
                    self.assertEqual(len(sql), 1)
                    self.assertGreater(len(ast.unparse(sql[0]).splitlines()), 0)

    def test_dates_are_inclusive_and_validated(self):
        self.assertEqual(
            query_dates("2026-02-01", date(2026, 2, 28)), ("2026-02-01", "2026-03-01")
        )
        for start, end in (("2026-02-02", "2026-02-01"), ("bad", "2026-02-01"), (1, 2)):
            with self.assertRaises(ValueError):
                query_dates(start, end)

    def test_dates_are_the_only_substitution(self):
        sql = catalog.raw_query(1, 1)("2025-03-01", "2025-03-31")
        self.assertIn("DATE '2025-03-01' AS date_from", sql)
        self.assertIn("DATE '2025-04-01' AS date_to", sql)
        self.assertNotRegex(sql, r"\{|\}")

    def test_pc_trip_station_queries_use_the_pc_source(self):
        queries = [
            catalog.raw_query(4, topic)("2026-01-01", "2026-01-31")
            for topic in catalog.TOPICS
        ]
        for sql in queries:
            self.assertIn("dbo.va_get_pc_trip_station_detail", sql)
            self.assertIn("trip_start_date", sql)
        profile_sql = queries[0]
        for column in (
            "agency_id", "office_line_id", "stop_code", "stop_name",
            "passengers_up_sum", "passengers_down_sum",
        ):
            self.assertIn(column, profile_sql)

    def test_pc_trip_station_inventory_matches_the_supplied_schema(self):
        expected_columns = {
            "stop_key", "trip_key", "valid_trip", "agency_id", "agency_name",
            "cluster_id", "cluster_name", "office_line_id", "direction",
            "alternative", "route_short_name", "station_version",
            "trip_start_date", "trip_start_time", "planned_trip_start_time",
            "stop_code", "stop_name", "stop_sequence", "day_in_week",
            "stop_status_rb_cd", "license_plate", "trip_id",
            "open_door_datetime", "close_door_datetime", "passengers_up_sum",
            "passengers_down_sum", "passengers_continue",
            "passengers_up_nipuach_sum", "passengers_down_nipuach_sum",
            "passenger_continue_nipuach", "lat", "long", "route_id", "shape_id",
        }
        with (ROOT / "db_table_view_columns.csv").open(
            encoding="utf-8-sig", newline=""
        ) as csv_file:
            inventory_columns = {
                row["column_name"]
                for row in csv.DictReader(csv_file)
                if row["table_name"] == "va_get_pc_trip_station_detail"
            }

        self.assertEqual(inventory_columns, expected_columns)
        profile_sql = catalog.raw_query(4, 1)("2026-01-01", "2026-01-31")
        for column in expected_columns:
            self.assertRegex(
                profile_sql, rf"(?<![A-Za-z0-9_]){re.escape(column)}(?![A-Za-z0-9_])"
            )

    def test_profile_queries_cover_additional_catalog_columns(self):
        examples = {
            1: "missing_tripstartdatetime",
            2: "missing_distance_km",
            3: "missing_street_name",
            4: "missing_passengers_up_sum",
        }
        for source, metric in examples.items():
            sql = catalog.raw_query(source, 1)("2026-01-01", "2026-01-31")
            self.assertIn(f"AS {metric}", sql)
            self.assertGreaterEqual(sql.count(metric), 2)

    def test_mislaka_profile_has_one_license_plate_missing_metric(self):
        sql = catalog.raw_query(1, 1)("2026-01-01", "2026-01-31")
        self.assertEqual(sql.count("AS missing_license_plate"), 1)
        self.assertEqual(sql.count("missing_license_plate"), 2)

    def test_bus_operator_ids_are_counted_only_when_their_type_matches(self):
        for source, type_column in (
            (1, "agency_type"),
            (2, "agency_type"),
            (3, "agency_type_name"),
        ):
            sql = catalog.raw_query(source, 4)("2026-01-01", "2026-01-31")
            self.assertIn(
                f"TRIM(CAST({type_column} AS VARCHAR(100))) = 'מפעילי אוטובוסים'",
                sql,
            )
            self.assertIn("REGEXP_INSTR(CAST(agency_id AS VARCHAR(100))", sql)
            self.assertIn("^[0-9]{5}$", sql)
            self.assertIn("AS invalid_bus_operator_agency_id_count", sql)

    def test_rishui_profile_counts_unique_stations_across_origins_and_destinations(self):
        sql = catalog.raw_query(2, 1)("2026-01-01", "2026-01-31")
        self.assertIn("station_codes AS", sql)
        self.assertIn("CAST(origin_stop_code AS VARCHAR(256)) AS stop_code", sql)
        self.assertIn("CAST(destination_stop_code AS VARCHAR(256)) AS stop_code", sql)
        self.assertIn("AS distinct_stop_code", sql)

    def test_comparison_dimensions_and_categorical_labels_are_included(self):
        rishui_profile = catalog.raw_query(2, 1)("2026-01-01", "2026-01-31")
        self.assertIn("CAST(origin_city_code AS VARCHAR(256)) AS city_code", rishui_profile)
        self.assertIn("CAST(destination_city_code AS VARCHAR(256)) AS city_code", rishui_profile)
        self.assertIn("AS distinct_city_code", rishui_profile)
        mislaka_profile = catalog.raw_query(1, 1)("2026-01-01", "2026-01-31")
        self.assertIn("AS distinct_license_plate", mislaka_profile)

        expected_categories = {
            1: ("card_type", "passenger_profile", "device_type", "agency_type", "day_period"),
            2: (
                "schedule_status", "finance_status_for_trip_reason",
                "status_departure_arrival", "event_calendar",
                "linked_passenger_count_ind",
            ),
            3: ("trip_status", "station_status", "agency_type_name", "period_name"),
            4: ("valid_trip", "stop_status_rb_cd", "station_version"),
        }
        for source, fields in expected_categories.items():
            sql = catalog.raw_query(source, 2)("2026-01-01", "2026-01-31")
            for field in fields:
                self.assertIn(f"'{field}'::VARCHAR(100) AS field_name", sql)

        mislaka_categories = catalog.raw_query(1, 2)("2026-01-01", "2026-01-31")
        for redundant_code in (
            "transaction_type_code", "card_type_code",
            "passenger_profile_code", "device_type_code",
            "journey_transfer_code", "ticket_type_code", "cluster_sub_id",
        ):
            self.assertNotIn(f"'{redundant_code}'::VARCHAR(100) AS field_name", mislaka_categories)
        self.assertNotIn("'period_code'::VARCHAR(100) AS field_name",
                         catalog.raw_query(3, 2)("2026-01-01", "2026-01-31"))

        numeric_fields = {
            1: ("passengers_number", "price", "ticket_debit_amount", "lat", "long"),
            2: (
                "duration_minute", "feeder_lines_in_hour", "bitzua_rt_first_stop",
                "bitzua_rt_last_stop", "bitzua_mot_stop_count",
                "passenger_count_passengers_up",
            ),
            4: ("passengers_up_sum", "door_open_seconds", "lat", "long"),
        }
        for source, fields in numeric_fields.items():
            sql = catalog.raw_query(source, 3)("2026-01-01", "2026-01-31")
            for field in fields:
                self.assertIn(f"'{field}'::VARCHAR(100) AS field_name", sql)

    def test_numeric_statistics_include_min_max_median_average_and_p80(self):
        for source in catalog.SOURCES:
            sql = catalog.raw_query(source, 3)("2026-01-01", "2026-01-31")
            for statistic in ("min_value", "max_value", "median_value", "p80_value", "avg_value"):
                self.assertIn(statistic, sql, (source, statistic))
            self.assertIn("PERCENTILE_CONT(0.8) WITHIN GROUP", sql, source)

    def test_assignment_queries_cover_source_supported_mapping_pairs(self):
        examples = {
            1: (
                "כרטיס -> פרופיל נוסע", "שם תחנה -> קוד תחנה",
                "קוד תחנה -> שם תחנה", "קוד תחנה -> יישוב",
                "מקט קו -> מפעיל", "רכב -> מפעיל",
            ),
            2: (
                "שם תחנה -> קוד תחנה", "קוד תחנה -> יישוב",
                "קוד תחנה -> שם תחנה", "מקט קו -> מפעיל", "רכב -> מפעיל",
            ),
            3: (
                "שם תחנה -> קוד תחנה", "קוד תחנה -> יישוב",
                "קוד תחנה -> שם תחנה", "מקט קו -> מפעיל", "רכב -> מפעיל",
            ),
            4: (
                "שם תחנה -> קוד תחנה", "מקט קו -> מפעיל",
                "קוד תחנה -> שם תחנה", "רכב -> מפעיל",
            ),
        }
        for source, expected_pairs in examples.items():
            sql = catalog.raw_query(source, 6)("2026-01-01", "2026-01-31")
            for pair in expected_pairs:
                self.assertIn(pair, sql, (source, pair))

    def test_assignment_transitions_are_month_scoped(self):
        for source in catalog.SOURCES:
            sql = catalog.raw_query(source, 6)("2026-01-01", "2026-12-31")
            self.assertIn(
                "PARTITION BY DATE_TRUNC('month', activity_date), relationship, source_key",
                sql,
            )

    def test_all_mislaka_queries_include_only_transaction_type_23(self):
        for topic in catalog.TOPICS:
            sql = catalog.raw_query(1, topic)("2026-01-01", "2026-01-31")
            self.assertIn("transaction_type_code = 23", sql, f"q{topic:02d}")

    def test_duplicate_query_is_independent_of_anomaly_query(self):
        expected_keys = {
            1: (
                "card_id_bi", "transaction_date", "transaction_time", "trip_id",
                "office_line_id", "stop_code", "device_number",
            ),
            2: (
                "trip_start_date", "agency_id", "trip_id", "office_line_id",
                "direction", "alternative", "trip_start_time",
            ),
            3: ("trip_date", "trip_key", "stop_sequence", "stop_code", "arrival_time"),
            4: ("trip_key", "stop_sequence", "open_door_datetime"),
        }
        for source, key_columns in expected_keys.items():
            anomaly_sql = catalog.raw_query(source, 4)("2026-01-01", "2026-01-31")
            duplicate_sql = catalog.raw_query(source, 7)("2026-01-01", "2026-01-31")
            self.assertNotIn("duplicate_groups", anomaly_sql)
            self.assertNotIn("AS duplicate_excess_records", anomaly_sql)
            for column in key_columns:
                self.assertIn(column, duplicate_sql)
            self.assertIn("AS excess_records", duplicate_sql)
            self.assertIn("AS pct_excess_records", duplicate_sql)

    def test_duplicate_queries_exclude_zero_trip_ids_for_all_sources(self):
        zero_trip_columns = {
            1: "trip_id",
            2: "trip_id",
            3: "tripid",
            4: "trip_id",
        }
        for source, column in zero_trip_columns.items():
            with self.subTest(source=source):
               duplicate_sql = catalog.raw_query(source, 7)(
                   "2026-01-01", "2026-01-31"
               )
               self.assertIn(f"AND {column} <> 0", duplicate_sql)


if __name__ == "__main__":
    unittest.main()