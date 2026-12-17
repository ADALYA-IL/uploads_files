"""Comparison of saved validation snapshots and the Excel report export.

Metric and field names stay in English as stored in the database; severity,
reasons and actions in the report are Hebrew. Only snapshots of the exact
requested period are used; a missing or failed read is reported as unknown.
"""

import heapq
import math
import os
import time
import uuid
from copy import copy
from datetime import date, datetime
from pathlib import Path

import openpyxl
from openpyxl import Workbook
import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from validation_app.catalog import SOURCES, TOPICS, table_name
from validation_app.periods import (
    month_count,
    month_periods,
    previous_month,
    previous_year,
    validate_period,
)
from validation_app.report_queries import read_table

DEFAULT_THRESHOLDS = {
    "rate_warning": 1.0,
    "rate_severe": 5.0,
    "relative_warning": 20.0,
    "relative_severe": 100.0,
    "activity_warning": 5.0,
}
REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"
TEMPLATES_DIR = REPORTS_DIR
TEMPLATE_FILES = {
    1: "דוח_איכות_מסלקה_8_גליונות_מתוקן.xlsx",
    2: "דוח_איכות_רישוי_וביצוע_8_גליונות_מתוקן.xlsx",
    3: "דוח_איכות_VM_Stations_8_גליונות_מתוקן.xlsx",
    4: "דוח_איכות_ספירות_נוסעים_8_גליונות_מתוקן.xlsx",
    "combined": "דוח_איכות_משולב_8_גליונות_מתוקן.xlsx",
}
TEMPLATE_SHEETS = (
    "00 סיכום מנהלים",
    "01 חסרים ופרופיל",
    "02 התפלגות קטגוריות",
    "03 מדדים מספריים",
    "04 חריגות עסקיות",
    "05 כיסוי ורציפות",
    "06 מעברים ושיוכים",
    "07 השוואה בין מקורות",
)
SUMMARY_HEADERS = (
    "מצב שינוי", "מקור מידע", "תחום בדיקה", "מה קרה?", "איפה?", "מתי?",
    "מה הנתונים אומרים?", "מה לבדוק עכשיו?",
)
LEGACY_SUMMARY_HEADERS = (
    "עדיפות", *SUMMARY_HEADERS[1:],
)
TEMPLATE_DETAIL_HEADERS = (
    "מקור מידע", "סטטוס", "מה נמצא?", "איפה / מזהה?", "מתי?",
    "שם המדד המקורי", "עמודה בדאטה בייס", "קבוצת נתונים", "ערך נוכחי",
)
DETAIL_HEADERS = (
    "מקור מידע",
    "סטטוס",
    "סוג בדיקה",
    "מה נמצא?",
    "איפה / מזהה?",
    "מתי?",
    "שם המדד המקורי",
    "עמודות מקור ב־DB",
    "קבוצת נתונים",
    "ערך נוכחי",
)
CROSS_WORLD_SOURCE_HEADERS = {
    source: label for source, (_, label) in SOURCES.items()
}
CROSS_WORLD_HEADERS = ("השוואה", "מדד")
DUPLICATE_KEY_STATUS_HEADER = "מפתח עסקי כפול / מצב"
FINDING_EXPLANATION_HEADERS = ("סיבת הממצא", "מה לבדוק?")
ASSIGNMENT_DETAIL_HEADERS = (
    "מזהה ישות / מקט",
    "שיוך קודם / A",
    "שיוך חדש / B",
    "סוג מעבר",
    "מועד / טווח",
    "אימות זמניות",
)
DUPLICATE_SOURCE_COLUMNS = {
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
DUPLICATE_DERIVED_METRICS = {
    "duplicate_business_keys",
    "duplicate_eligible_records",
    "duplicate_keys",
    "duplicate_excess_records",
    "duplicate_max_copies_per_key",
    "pct_duplicate_excess_records",
    "business_keys",
    "eligible_records",
    "duplicated_keys",
    "excess_records",
    "max_copies_per_key",
    "pct_excess_records",
    "duplicate_key_copies",
}
COVERAGE_ENTITY_SOURCE_COLUMNS = {
    1: {
        "active_lines": "office_line_id",
        "active_agencies": "agency_id",
        "active_clusters": "cluster_id",
        "active_stops": "stop_code",
    },
    2: {
        "active_lines": "office_line_id",
        "active_agencies": "agency_id",
        "active_clusters": "cluster_id",
        "active_stops": "origin_stop_code",
        "active_vehicles": "license_plate",
    },
    3: {
        "active_lines": "office_line_id",
        "active_agencies": "agency_id",
        "active_clusters": "cluster_id",
        "active_stops": "stop_code",
        "active_vehicles": "license_plate",
    },
    4: {
        "active_lines": "office_line_id",
        "active_agencies": "agency_id",
        "active_clusters": "cluster_id",
        "active_stops": "stop_code",
        "active_vehicles": "license_plate",
    },
}
BUS_OPERATOR_ID_METRIC = "invalid_bus_operator_agency_id_count"
BUS_OPERATOR_ID_SOURCE_COLUMNS = {
    1: "agency_type & agency_id",
    2: "agency_type & agency_id",
    3: "agency_type_name & agency_id",
}
CROSS_WORLD_METRIC_LABELS = {
    "distinct_trip_id": "נסיעות ייחודיות",
    "distinct_route_id": "מסלולים",
    "distinct_agency_id": "מפעילים",
    "distinct_stop_code": "תחנות",
    "distinct_office_line_id": "מקטים / קווים",
    "distinct_cluster_id": "אשכולות",
    "distinct_city_code": "ערים",
    "distinct_license_plate": "כלי רכב",
    "distinct_shape_id": "צורות מסלול",
}
CROSS_WORLD_SOURCE_COLUMNS = {
    "distinct_trip_id": {
        1: "trip_id", 2: "trip_id", 3: "tripid", 4: "trip_id",
    },
    "distinct_route_id": {source: "route_id" for source in SOURCES},
    "distinct_agency_id": {source: "agency_id" for source in SOURCES},
    "distinct_stop_code": {
        1: "stop_code",
        2: "origin_stop_code & destination_stop_code",
        3: "stop_code",
        4: "stop_code",
    },
    "distinct_office_line_id": {source: "office_line_id" for source in SOURCES},
    "distinct_cluster_id": {source: "cluster_id" for source in SOURCES},
    "distinct_city_code": {
        1: "city_code",
        2: "origin_city_code & destination_city_code",
        3: "city_code",
    },
    "distinct_license_plate": {source: "license_plate" for source in SOURCES},
    "distinct_shape_id": {source: "shape_id" for source in SOURCES},
}
TEMPLATE_SEVERITY_COLORS = {
    "שינוי": "E6F3FA",
    "ללא שינוי": "EAF5F2",
    "חמור": "FDE8E8",
    "חשד": "FFF0D5",
    "לא ידוע": "F0EBFA",
    "לא נבדק": "F0EBFA",
    "שיפור": "EAF5F2",
    "תקין": "EAF5F2",
    "הקשר תפעולי": "E6F3FA",
}
METADATA_COLUMNS = {
    "_validation_run_id",
    "_validation_loaded_at_utc",
    "_validation_period_start",
    "_validation_period_end",
}


SUMMARY_ROW_CAP = 500
ASSIGNMENT_DETAIL_ROW_CAP = 10_000
COVERAGE_DETAIL_ROW_CAP = 10_000


def _number(value):
    if value is None or pd.isna(value):
        return None
    if isinstance(value, bool):
        return None
    try:
        value = float(value)
        return value if math.isfinite(value) else None
    except (TypeError, ValueError):
        return None


def _key(row, columns):
    values = [f"{column}={row[column]}" for column in columns if column in row and not pd.isna(row[column])]
    return " | ".join(values) or "all"


def _is_adverse_category(field_name, field_value):
    field = str(field_name).strip().casefold()
    value = " ".join(str(field_value).strip().casefold().split())
    if value in {
        "[null/empty]", "null", "none", "לא מוגדר", "לא ידוע",
        "unknown", "undefined",
    }:
        return True
    if field == "valid_trip":
        return value in {"0", "false", "no", "invalid", "לא תקין"}
    if "status" not in field:
        return False
    adverse_terms = (
        "אי ביצוע", "אי־ביצוע", "לא בוצע", "לא תקין", "לא מאושר",
        "נכשל", "כשל", "שגיאה", "שגוי", "פסול", "נדחה",
        "not executed", "not performed", "not valid", "failed",
        "failure", "invalid", "error", "rejected", "unauthorized",
    )
    return any(term in value for term in adverse_terms)


def _month_label(period):
    return period[0].strftime("%m-%Y")


def _merge_evidence(*evidence_items):
    merged = {}
    for evidence in evidence_items:
        for key, values in (evidence or {}).items():
            if not isinstance(values, (list, tuple, set)):
                values = [values]
            merged.setdefault(key, set()).update(
                str(value) for value in values if value is not None
            )
    return {key: sorted(values) for key, values in merged.items()}


def metric_observations(
    frame, topic, days, period_start=None, *, progress=None, progress_label=""
):
    if frame.empty:
        return {}
    data = frame.drop(columns=[c for c in METADATA_COLUMNS if c in frame], errors="ignore")
    observations = {}

    def add(key, metric, value, kind, unit="value", weight=None, evidence=None):
        value = _number(value)
        if value is not None:
            observation_key = (key, metric)
            if (
                topic == 6
                or topic == 5 and metric == "coverage_entity_present"
                or topic == 7 and metric == "duplicate_key_copies"
            ) and observation_key in observations:
                if metric in {"coverage_entity_present", "duplicate_key_copies"}:
                    value = max(observations[observation_key]["value"], value)
                else:
                    observations[observation_key]["value"] += value
                observations[observation_key]["evidence"] = _merge_evidence(
                    observations[observation_key].get("evidence"), evidence
                )
            else:
                observations[observation_key] = {
                    "value": value, "kind": kind, "unit": unit,
                    "weight": _number(weight),
                    "evidence": _merge_evidence(evidence),
                }

    if topic == 1:
        for _, row in data.iterrows():
            month_key = "all"
            if {"year", "month"}.issubset({str(column).lower() for column in row.index}):
                values = {str(column).lower(): value for column, value in row.items()}
                actual_month = int(values["year"]) * 12 + int(values["month"]) - 1
                start = period_start or date(int(values["year"]), int(values["month"]), 1)
                month_index = actual_month - (start.year * 12 + start.month - 1)
                month_key = f"month_index={month_index}"
            total = _number(row.get("total_records"))
            for metric, value in row.items():
                canonical_metric = {
                    "distinct_tripid": "distinct_trip_id",
                    "missing_tripid": "missing_trip_id",
                }.get(str(metric).lower(), metric)
                if metric == "total_records":
                    add(month_key, metric, value, "activity")
                elif str(metric).startswith("missing_") and total:
                    add(
                        month_key, canonical_metric,
                        100 * _number(value) / total, "quality", "%",
                        weight=total,
                    )
                elif str(metric).startswith("distinct_"):
                    add(month_key, canonical_metric, value, "activity")
    elif topic == 2:
        required = {"field_name", "field_value", "pct_records"}
        if not required.issubset(data.columns):
            raise ValueError("categorical result must contain field_name, field_value and pct_records")
        field_totals = {}
        if "records" in data.columns:
            for _, row in data.iterrows():
                field_name = str(row["field_name"])
                field_totals[field_name] = (
                    field_totals.get(field_name, 0)
                    + (_number(row.get("records")) or 0)
                )
        for _, row in data.iterrows():
            field_name = str(row["field_name"])
            category_value = str(row["field_value"])
            observation_key = (
                _key(row, ["field_name", "field_value"]), "pct_records"
            )
            add(
                observation_key[0], observation_key[1],
                row["pct_records"],
                "quality" if _is_adverse_category(field_name, category_value)
                else "distribution",
                "%",
                weight=row.get("records"),
            )
            observation = observations.get(observation_key)
            if observation is not None:
                observation["category_records"] = _number(row.get("records"))
                observation["field_total_records"] = field_totals.get(field_name)
    elif topic == 3:
        if "field_name" not in data:
            raise ValueError("numeric result must contain field_name")
        for _, row in data.iterrows():
            key = _key(row, ["field_name"])
            for metric, value in row.items():
                if metric != "field_name":
                    add(
                        key, metric, value, "activity",
                        weight=row.get("record_count") if metric != "record_count" else None,
                    )
    elif topic == 4:
        row = data.iloc[0]
        for metric, value in row.items():
            if metric.startswith("pct_"):
                add(
                    "all", metric, value, "quality", "%",
                    weight=row.get("total_records"),
                )
            elif metric.startswith("duplicate_"):
                kind = (
                    "activity"
                    if metric in {"duplicate_business_keys", "duplicate_eligible_records"}
                    else "quality"
                )
                add("all", metric, value, kind)
            elif metric == BUS_OPERATOR_ID_METRIC:
                add(
                    "field_name=agency_type | field_value=מפעילי אוטובוסים",
                    metric, value, "quality",
                )
            elif metric == "total_records":
                add("all", metric, value, "activity")
    elif topic == 5:
        summary_rows = (
            data[data["entity_type"].isna()]
            if "entity_type" in data else data
        )
        entity_rows = (
            data[data["entity_type"].notna()]
            if "entity_type" in data else data.iloc[0:0]
        )
        for _, row in summary_rows.iterrows():
            entity_list_status = (
                "available" if "entity_type" in data.columns else "not stored"
            )
            for metric, value in row.items():
                if metric in {"year", "month", "entity_type", "entity_id"} or pd.isna(value):
                    continue
                if metric == "active_days":
                    add(
                        "all", metric, 100 * _number(value) / days,
                        "coverage", "%", weight=days,
                        evidence={"entity_list_status": entity_list_status},
                    )
                else:
                    add(
                        "all", metric, value, "activity",
                        evidence={"entity_list_status": entity_list_status},
                    )
        if not entity_rows.empty:
            entity_columns = list(entity_rows.columns)
            entity_type_index = entity_columns.index("entity_type")
            entity_id_index = entity_columns.index("entity_id")
            for values in entity_rows.itertuples(index=False, name=None):
                entity_type = values[entity_type_index]
                entity_id = values[entity_id_index]
                if pd.isna(entity_type) or pd.isna(entity_id):
                    continue
                row = dict(zip(entity_columns, values))
                add(
                    _key(row, ["entity_type", "entity_id"]),
                    "coverage_entity_present", 1, "activity",
                    evidence={
                        "entity_type": str(entity_type),
                        "entity_id": str(entity_id),
                    },
                )
    elif topic == 6:
        numeric = [
            c for c in data
            if str(c).lower() not in {"year", "month"}
            and pd.api.types.is_numeric_dtype(data[c])
        ]
        date_columns = {
            "year", "month", "month_start", "detected_date", "previous_date",
            "first_seen", "last_seen", "assignment_a_first_seen",
            "assignment_a_last_seen", "assignment_b_first_seen",
            "assignment_b_last_seen", "mappings_on_day",
        }
        keys = [
            c for c in data
            if c not in numeric and str(c).lower() not in date_columns
        ]
        columns = list(data.columns)
        total_rows = len(data)
        for row_number, values in enumerate(
            data.itertuples(index=False, name=None), 1
        ):
            row = dict(zip(columns, values))
            key = _key(row, keys)
            text = " ".join(str(row[c]).upper() for c in keys if not pd.isna(row[c]))
            evidence = {
                column: str(row[column])
                for column in date_columns
                if column in row and not pd.isna(row[column])
            }
            for metric in numeric:
                kind = "quality" if (
                    metric in {"overlapping_days", "duplicate_records", "excess_records"}
                    or any(word in text for word in ("MULTIPLE", "PARALLEL", "UNDEFINED"))
                ) else "assignment"
                add(key, metric, row[metric], kind, evidence=evidence)
            if progress is not None and row_number % 50000 == 0:
                progress(
                    f"{progress_label}: processed {row_number:,}/{total_rows:,} rows"
                )
    elif topic == 7:
        summary_metrics = {
            "business_keys", "eligible_records", "duplicated_keys",
            "excess_records", "max_copies_per_key", "pct_excess_records",
        }
        for _, row in data.iterrows():
            row_type = str(row.get("row_type", "")).upper()
            if row_type == "DUPLICATE_KEY":
                key_columns = [
                    column for column in data
                    if column not in {
                        "year", "YEAR", "month", "MONTH", "row_type", "copies",
                        *summary_metrics,
                    }
                    and not pd.isna(row[column])
                ]
                key = _key(row, key_columns)
                add(
                    key, "duplicate_key_copies", row.get("copies"), "activity",
                    evidence={"business_key": key},
                )
                continue
            is_summary = row_type == "SUMMARY" or any(
                metric in data and not pd.isna(row.get(metric))
                for metric in summary_metrics
            )
            if is_summary:
                metrics = [
                    metric for metric in summary_metrics
                    if metric in data and not pd.isna(row.get(metric))
                ]
                key = "all"
                summary_evidence = {
                    "key_detail_status": (
                        row.get("key_detail_status")
                        or ("available" if row_type == "SUMMARY" else "not stored")
                    )
                }
            else:
                metrics = [
                    c for c in data
                    if str(c).lower() not in {"year", "month"}
                    and pd.api.types.is_numeric_dtype(data[c])
                ]
                keys = [c for c in data if c not in metrics]
                key = _key(row, keys)
                summary_evidence = {}
            for metric in metrics:
                kind = (
                    "quality"
                    if any(word in metric.lower() for word in ("duplicate", "excess"))
                    or metric in {"duplicated_keys", "max_copies_per_key"}
                    else "activity"
                )
                add(
                    key, metric, row[metric], kind,
                    "%" if metric.startswith("pct_") else "value",
                    evidence=summary_evidence,
                )
    return observations


def classify(selected, reference, thresholds):
    if selected is None or reference is None:
        return "לא ידוע", None, None, "חסר צילום מדויק באחת התקופות", "להשלים הרצה שמורה לתקופה החסרה"
    current, previous = selected["value"], reference["value"]
    kind, unit = selected["kind"], selected["unit"]
    difference = current - previous
    change = None if previous == 0 else 100 * difference / abs(previous)
    if kind == "distribution":
        severity = "תקין" if difference == 0 else "הקשר תפעולי"
        return (
            severity, difference, change,
            "שינוי בתמהיל הקטגוריה אינו הוכחה לשגיאת איכות",
            "לבדוק את ערך הקטגוריה מול שינוי תפעולי או עסקי; "
            "קודים ללא מיפוי אינם מסווגים אוטומטית ככשל",
        )
    if kind in {"activity", "assignment"}:
        relative_change = None if change is None else abs(change)
        if relative_change is None:
            severity = "הקשר תפעולי" if difference else "תקין"
        elif relative_change >= thresholds["relative_severe"]:
            severity = "חמור"
        elif relative_change >= thresholds["relative_warning"]:
            severity = "חשד"
        elif relative_change >= thresholds["activity_warning"]:
            severity = "הקשר תפעולי"
        else:
            severity = "תקין"
        return severity, difference, change, "שינוי פעילות/תמהיל אינו הוכחה לשגיאת איכות", "לבדוק מול אירוע תפעולי או שינוי עסקי"
    if kind == "quality" and unit != "%":
        relative_bad = None if previous == 0 else 100 * difference / abs(previous)
        if previous == 0 and current > 0 or relative_bad is not None and relative_bad >= thresholds["relative_severe"]:
            severity = "חמור"
        elif relative_bad is not None and relative_bad >= thresholds["relative_warning"]:
            severity = "חשד"
        elif difference < 0:
            severity = "שיפור"
        else:
            severity = "תקין"
        why = "מספר הממצאים השתנה באופן משמעותי" if severity in {"חמור", "חשד"} else "מספר הממצאים ירד" if severity == "שיפור" else "לא נחצה סף"
        action = "לבדוק את הרשומות ואת המפתח העסקי שמרכיב את הממצא" if severity in {"חמור", "חשד"} else "להמשיך מעקב"
        return severity, difference, change, why, action
    bad_current = 100 - current if kind == "coverage" else current
    bad_previous = 100 - previous if kind == "coverage" else previous
    deterioration = bad_current - bad_previous
    relative_bad = None if bad_previous == 0 else 100 * deterioration / abs(bad_previous)
    if bad_current >= thresholds["rate_severe"] or relative_bad is not None and relative_bad >= thresholds["relative_severe"]:
        severity = "חמור"
    elif bad_current >= thresholds["rate_warning"] or relative_bad is not None and relative_bad >= thresholds["relative_warning"]:
        severity = "חשד"
    elif deterioration < 0:
        severity = "שיפור"
    else:
        severity = "תקין"
    why = "הרמה הנבחרת או ההחמרה חצתה סף" if severity in {"חמור", "חשד"} else "המדד השתפר" if severity == "שיפור" else "לא נחצה סף"
    action = "לבדוק את הרשומות והמקור לפני הטעינה הבאה" if severity in {"חמור", "חשד"} else "להמשיך מעקב"
    return severity, difference, change, why, action


def explain_finding(metric, key, selected, reference, severity, why, action):
    """Make each finding name the affected metric and a useful first check."""
    if selected is None or reference is None:
        return why, action
    current, previous = selected["value"], reference["value"]
    difference = current - previous
    change = None if previous == 0 else 100 * difference / abs(previous)
    change_text = "שינוי יחסי לא מוגדר (ערך קודם אפס)" if change is None else f"{change:+.1f}%"
    if metric == "pct_records":
        fields = _key_values(key)
        field_name = fields.get("field_name", "עמודה קטגוריאלית")
        category_value = fields.get("field_value", "ערך לא מזוהה")
        point_change = f"{difference:+.2f} נק׳ אחוז"

        def category_count_text(observation):
            count = observation.get("category_records")
            total = observation.get("field_total_records")
            if count is None or total is None:
                return ""
            return f"{count:,.0f}/{total:,.0f} רשומות"

        current_count = category_count_text(selected)
        previous_count = category_count_text(reference)
        count_change = (
            f" ({previous_count} → {current_count})"
            if previous_count and current_count else ""
        )
        if _is_adverse_category(field_name, category_value):
            trend = "עלה" if difference > 0 else "ירד" if difference < 0 else "נשאר"
            why = (
                f"הקטגוריה החשודה {field_name} = {category_value} {trend}: "
                f"{previous:.2f}% → {current:.2f}% "
                f"({point_change}; {change_text}){count_change}. "
                f"סיווג: {severity}."
            )
            action = (
                f"לסנן את {field_name} = {category_value} ולבדוק את הרשומות "
                "והסיבה העסקית; לוודא שהערך אכן מציין אי־ביצוע/כשל."
            )
        else:
            why = (
                f"תמהיל {field_name} = {category_value} השתנה: "
                f"{previous:.2f}% → {current:.2f}% "
                f"({point_change}; {change_text}){count_change}. "
                f"הערך לא זוהה אוטומטית כקטגוריית כשל; סיווג: {severity}."
            )
            action = (
                f"לבדוק את {field_name} = {category_value} מול שינוי שירות, "
                "מקור או מיפוי קודים; אין להסיק שהערך עצמו שגוי."
            )
    elif str(metric).startswith("missing_"):
        column = str(metric)[len("missing_"):]
        why = (
            f"במדד {metric} ({column}) שיעור החוסרים השתנה מ־{previous:.2f}% ל־{current:.2f}% "
            f"(פער {difference:+.2f} נק׳ אחוז; {change_text})."
        )
        action = (
            f"לבדוק רשומות שבהן המדד {metric} ({column}) חסר או ריק, "
            "ולפלח לפי מקור/מפעיל "
            "לפני שינוי נתונים."
        )
    elif metric == BUS_OPERATOR_ID_METRIC:
        why = (
            f"נמצאו {current:,.0f} מזהי מפעילי אוטובוסים שאינם בני 5 ספרות "
            f"לעומת {previous:,.0f} בתקופת ההשוואה."
        )
        action = (
            "לבדוק את ערכי agency_id עבור agency_type='מפעילי אוטובוסים' "
            "ולוודא שאורך המזהה הוא בדיוק 5 ספרות."
        )
    elif metric in {"duplicate_records", "excess_records"}:
        why = (
            f"{metric} השתנה מ־{previous:,.0f} ל־{current:,.0f} "
            f"(פער {difference:+,.0f}; {change_text})."
        )
        action = "לבדוק את המפתח העסקי ואת הרשומות הכפולות לפני מחיקה או תיקון."
    elif metric == "overlapping_days":
        why = (
            f"נמדדו {current:,.0f} ימי חפיפה לעומת {previous:,.0f} "
            f"(פער {difference:+,.0f})."
        )
        action = "לבדוק את תקופות השיוך החופפות ואת מזהי הישות שמופיעים בגיליון."
    elif selected.get("kind") in {"activity", "distribution", "assignment"}:
        why = (
            f"{metric} השתנה מ־{previous:,.2f} ל־{current:,.2f} "
            f"({change_text}); חומרה {severity}. שינוי כמותי אינו לבדו הוכחת תקלה."
        )
        action = "להשוות ללוח השירות, שינויי פעילות או שינוי במקור הנתונים."
    elif selected.get("kind") in {"quality", "coverage"}:
        unit = selected.get("unit", "")
        unit_label = " נק׳ אחוז" if unit == "%" else ""
        why = (
            f"במדד {metric} הערך השתנה מ־{previous:,.2f} ל־{current:,.2f} "
            f"(פער {difference:+,.2f}{unit_label}; {change_text}); "
            f"חומרה {severity} לפי ספי הבקרה."
        )
        action = "לבדוק את ערכי המקור ואת הרשומות שמרכיבות את המדד."
    return why, action


STRUCTURAL_COUNT_METRICS = {
    "distinct_cluster_id",
    "distinct_cluster_name",
    "distinct_station_version",
    "distinct_office_line_id",
}


def _structural_count_finding(row):
    metric = row["metric"]
    current = row.get("selected_value")
    if metric not in STRUCTURAL_COUNT_METRICS or current is None:
        return
    comparisons = [
        item for item in row.get("comparison_values", [])
        if item.get("value") is not None and item["value"] != current
    ]
    if not comparisons:
        return
    comparison = comparisons[0]
    previous = comparison["value"]
    change = current - previous
    label = metric.removeprefix("distinct_")
    direction = "נוסף/ה" if change > 0 else "נעלם/ה"
    row["חומרה"] = "חמור"
    row["למה"] = (
        f"מספר הערכים הייחודיים של {label} השתנה מ־{previous:,.0f} "
        f"ל־{current:,.0f} מול {comparison['label']} "
        f"(שינוי {change:+,.0f}); שינוי בספירת קטגוריות מבנית נחשב חמור."
    )
    row["פעולה"] = (
        f"לבדוק אם {direction} ערך {label} חדש/חסר, ולאמת את הרשומות "
        "שמייצרות את השינוי. ספירת הפרופיל אינה מזהה לבדה את הערך."
    )


def validate_thresholds(values=None):
    result = DEFAULT_THRESHOLDS.copy()
    if values:
        unknown = set(values) - set(result)
        if unknown:
            raise ValueError(f"Unknown thresholds: {sorted(unknown)}")
        result.update(values)
    for key, value in result.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError(f"Invalid threshold: {key}")
    if result["rate_warning"] > result["rate_severe"] or result["relative_warning"] > result["relative_severe"]:
        raise ValueError("warning threshold must not exceed severe threshold")
    return result


def build_report(
    engine, selected_period, reference_period, selections, thresholds=None,
    reader=read_table, *, cross_world_sources=None, empty_snapshots=None,
    available_snapshots=None, excluded_snapshots=None, daily_test_only=False,
    progress=None, skipped_topics=None, q06_summary=False, q07_summary=False,
):
    thresholds = validate_thresholds(thresholds)
    empty_snapshots = set(empty_snapshots or ())
    skipped_topics = set(skipped_topics or ())
    available_snapshots = (
        None if available_snapshots is None else set(available_snapshots)
    )
    read_cache = {}

    def cached_reader(reader_engine, source, topic, period):
        key = (source, topic, period[0], period[1])
        if key not in read_cache:
            read_cache[key] = reader(reader_engine, source, topic, period)
        return read_cache[key]

    if daily_test_only:
        selected_period = validate_period(*selected_period)
        reference_period = validate_period(*reference_period)
        if selected_period[0] != selected_period[1] or reference_period[0] != reference_period[1]:
            raise ValueError("Daily test reports require exactly one day in each period.")
        selected_months = [selected_period]
        reference_months = [reference_period]
    else:
        selected_months = month_periods(*selected_period)
        reference_months = month_periods(*reference_period)
    if len(selected_months) != len(reference_months):
        raise ValueError("Selected and comparison ranges must contain the same number of months.")
    rows, audit = [], []
    total_checks = len(selected_months) * len(selections)
    check_number = 0
    for month_index, (selected_month, reference_month) in enumerate(
        zip(selected_months, reference_months), 1
    ):
        for source, topic in selections:
            check_number += 1
            table = table_name(source, topic)
            if progress is not None:
                action = (
                    "skipping q06 snapshot processing"
                    if topic in skipped_topics
                    else "reading saved snapshots"
                )
                progress(
                    f"[{check_number}/{total_checks}] {table}: {action} "
                    f"snapshots for {selected_month[0]:%Y-%m} and "
                    f"{reference_month[0]:%Y-%m}"
                )
            if topic in skipped_topics:
                for label, period in (
                    ("selected", selected_month),
                    ("reference", reference_month),
                ):
                    audit.append({
                        "מקור": SOURCES[source][1],
                        "table": table,
                        "תקופה": label,
                        "חודש": period[0].strftime("%Y-%m"),
                        "מתאריך": str(period[0]),
                        "עד תאריך": str(period[1]),
                        "סטטוס": "דולג בדוח לחיסכון בזמן",
                    })
                continue
            frames, empty_periods, not_checked = {}, {}, {}
            for label, period in (("selected", selected_month), ("reference", reference_month)):
                snapshot_key = (source, topic, period[0], period[1])
                if available_snapshots is not None and snapshot_key not in available_snapshots:
                    frames[label], empty_periods[label], not_checked[label] = {}, False, True
                    status = "לא נבדק - חסר צילום"
                elif snapshot_key in empty_snapshots:
                    frames[label], empty_periods[label], not_checked[label] = {}, True, False
                    status = "תוצאה ריקה - ההרצה הושלמה"
                else:
                    empty_periods[label], not_checked[label] = False, False
                    try:
                        frame = cached_reader(engine, source, topic, period)
                        if progress is not None:
                            row_label = (
                                "summary rows"
                                if topic == 6 and q06_summary else "rows"
                            )
                            progress(
                                f"{table} ({label}): snapshot contains "
                                f"{len(frame):,} {row_label}; calculating metrics"
                            )
                        frames[label] = metric_observations(
                            frame, topic, (period[1] - period[0]).days + 1,
                            period[0], progress=progress,
                            progress_label=f"{table} ({label})",
                        )
                        if frame.empty:
                            status = "לא נבדק - אין צילום שמור"
                            not_checked[label] = True
                        else:
                            status = "זמין"
                    except Exception as error:
                        frames[label], status = {}, "לא נבדק - קריאה נכשלה"
                        not_checked[label] = True
                        _notify_progress(
                            progress,
                            f"{table} ({label}): failed to read/calculate: "
                            f"{type(error).__name__}: {error}",
                        )
                audit.append({
                    "מקור": SOURCES[source][1], "table": table_name(source, topic),
                    "תקופה": label, "חודש": period[0].strftime("%Y-%m"),
                    "מתאריך": str(period[0]), "עד תאריך": str(period[1]),
                    "סטטוס": status,
                })
            prune_unchanged_assignments = (
                topic == 6
                and len(selected_months) == 1
                and not not_checked["selected"]
                and not not_checked["reference"]
            )
            if prune_unchanged_assignments:
                selected_keys = frames["selected"].keys()
                reference_keys = frames["reference"].keys()
                shared_keys = selected_keys & reference_keys
                keys = [
                    key for key in shared_keys
                    if frames["selected"][key]["value"]
                    != frames["reference"][key]["value"]
                ]
                keys.extend(selected_keys - reference_keys)
                keys.extend(reference_keys - selected_keys)
                if progress is not None:
                    progress(
                        f"{table}: comparing {len(keys):,} changed metric keys "
                        f"(unchanged keys skipped)"
                    )
            else:
                if progress is not None and topic == 6:
                    progress(
                        f"{table}: matching {len(frames['selected']):,} selected "
                        f"and {len(frames['reference']):,} reference metric keys"
                    )
                keys = sorted(
                    set(frames["selected"]) | set(frames["reference"]), key=str
                )
            if not_checked["selected"] or not_checked["reference"]:
                if not keys:
                    keys = [("all", "not_checked")]
            elif any(empty_periods.values()):
                if topic in {4, 5, 6, 7}:
                    if empty_periods["selected"] and frames["reference"]:
                        frames["selected"] = {
                            key: {
                                **value,
                                "value": 0,
                                **({"evidence": {}} if topic == 5 else {}),
                            }
                            for key, value in frames["reference"].items()
                        }
                    if empty_periods["reference"] and frames["selected"]:
                        frames["reference"] = {
                            key: {
                                **value,
                                "value": 0,
                                **({"evidence": {}} if topic == 5 else {}),
                            }
                            for key, value in frames["selected"].items()
                        }
                    keys = sorted(set(frames["selected"]) | set(frames["reference"]), key=str)
                    if not keys:
                        empty_observation = {"value": 0, "kind": "activity", "unit": "rows"}
                        frames["selected"][("all", "result_rows")] = empty_observation
                        frames["reference"][("all", "result_rows")] = empty_observation
                        keys = [("all", "result_rows")]
            if not not_checked["selected"] and not not_checked["reference"]:
                for key, metric in keys:
                    if topic == 5 and metric == "coverage_entity_present":
                        zero = {"value": 0, "kind": "activity", "unit": "value", "evidence": {}}
                        frames["selected"].setdefault((key, metric), zero.copy())
                        frames["reference"].setdefault((key, metric), zero.copy())
                    elif topic == 7 and metric == "duplicate_key_copies":
                        zero = {"value": 0, "kind": "activity", "unit": "value", "evidence": {}}
                        frames["selected"].setdefault((key, metric), zero.copy())
                        frames["reference"].setdefault((key, metric), zero.copy())
            if not keys and not prune_unchanged_assignments:
                metric_name = (
                    "empty_source_period"
                    if any(empty_periods.values())
                    else "missing_snapshot"
                )
                keys = [("all", metric_name)]
            for key_number, (key, metric) in enumerate(keys, 1):
                if (
                    progress is not None and topic == 6
                    and key_number % 50000 == 0
                ):
                    progress(
                        f"{table}: compared {key_number:,}/{len(keys):,} metric keys"
                    )
                selected = frames["selected"].get((key, metric))
                reference = frames["reference"].get((key, metric))
                severity, difference, change, why, action = classify(
                    selected, reference, thresholds
                )
                if not_checked["selected"] or not_checked["reference"]:
                    severity, difference, change = "לא נבדק", None, None
                    why = "חסר צילום מדויק לאחד החודשים או שהקריאה נכשלה"
                    action = "להריץ את בדיקת הטבלה לחודש החסר ואז להפיק את הדוח מחדש"
                elif any(empty_periods.values()) and topic not in {4, 5, 6, 7}:
                    severity, difference, change = "לא ידוע", None, None
                    why = "ההרצה הושלמה אך אין נתוני מקור בחודש"
                    action = "לוודא שהיעדר נתונים במקור צפוי"
                else:
                    why, action = explain_finding(
                        metric, key, selected, reference, severity, why, action
                    )
                rows.append({
                    "מקור": SOURCES[source][1], "table": table_name(source, topic),
                    "metric": metric, "key": key,
                    "חודש נבחר": (
                        selected_month[0].isoformat()
                        if daily_test_only else selected_month[0].strftime("%m-%Y")
                    ),
                    "חודש השוואה": (
                        reference_month[0].isoformat()
                        if daily_test_only
                        else reference_month[0].strftime("%Y-%m")
                    ),
                    "month_index": month_index,
                    "סוג": (selected or reference or {}).get("kind", "missing"),
                    "unit": (selected or reference or {}).get("unit", ""),
                    "selected_period": f"{selected_month[0]} — {selected_month[1]}",
                    "reference_period": f"{reference_month[0]} — {reference_month[1]}",
                    "selected_value": None if selected is None else selected["value"],
                    "reference_value": None if reference is None else reference["value"],
                    "selected_weight": None if selected is None else selected.get("weight"),
                    "reference_weight": None if reference is None else reference.get("weight"),
                    "selected_category_records": (
                        None if selected is None
                        else selected.get("category_records")
                    ),
                    "reference_category_records": (
                        None if reference is None
                        else reference.get("category_records")
                    ),
                    "selected_field_total_records": (
                        None if selected is None
                        else selected.get("field_total_records")
                    ),
                    "reference_field_total_records": (
                        None if reference is None
                        else reference.get("field_total_records")
                    ),
                    "selected_evidence": (
                        None if selected is None else selected.get("evidence")
                    ),
                    "reference_evidence": (
                        None if reference is None else reference.get("evidence")
                    ),
                    "difference": difference, "change_pct": change, "חומרה": severity,
                    "comparison_values": [{
                        "label": (
                            reference_month[0].isoformat()
                            if daily_test_only else _month_label(reference_month)
                        ),
                        "period": reference_month,
                        "value": None if reference is None else reference["value"],
                        "difference": difference,
                        "change_pct": change,
                        "severity": severity,
                        "why": why,
                        "action": action,
                    }],
                    "למה": why, "פעולה": action,
                })
            if progress is not None:
                progress(f"[{check_number}/{total_checks}] {table}: comparison complete")
    cross_sources = (
        list(dict.fromkeys(source for source, topic in selections if topic == 1))
        if cross_world_sources is None
        else list(cross_world_sources)
    )
    if len(cross_sources) >= 2:
        cross_world_rows, cross_world_audit = cross_world_comparisons(
            engine, selected_period, reference_period, cached_reader,
            sources=cross_sources, empty_snapshots=empty_snapshots,
            available_snapshots=available_snapshots,
            daily_test_only=daily_test_only,
        )
    else:
        cross_world_rows, cross_world_audit = [], []
    audit.extend(cross_world_audit)
    for job in excluded_snapshots or []:
        source, topic = job["selection"]
        audit.append({
            "מקור": SOURCES[source][1], "table": table_name(source, topic),
            "תקופה": "לא נכלל", "מתאריך": str(job["start"]),
            "עד תאריך": str(job["end"]), "סטטוס": "לא נכלל בדוח החלקי",
        })
    return {
        "rows": rows, "audit": audit, "selected_period": selected_period,
        "reference_period": reference_period, "thresholds": thresholds,
        "selections": selections, "cross_world_rows": cross_world_rows,
        "cross_world_sources": cross_sources,
        "comparison_periods": [{
            "period": period,
            "label": period[0].isoformat() if daily_test_only else _month_label(period),
        } for period in reference_months],
        "comparison_mode": "manual",
        "daily_test_only": daily_test_only,
        "skipped_topics": sorted(skipped_topics),
        "summary_topics": (
            [6] if q06_summary and any(topic == 6 for _, topic in selections)
            else []
        ),
        "q07_summary": (
            q07_summary and any(topic == 7 for _, topic in selections)
        ),
    }


def build_daily_report(
    results, sample_dates, selections, thresholds=None, *, engine=None, reader=None,
    progress=None,
):
    """Build the standard comparison report from saved daily snapshots."""
    sample_dates = tuple(validate_period(day, day)[0] for day in sample_dates)
    if len(sample_dates) != 2 or sample_dates[0] == sample_dates[1]:
        raise ValueError("A daily comparison requires two distinct sample dates.")
    if isinstance(results, dict):
        results = results.get("results", [])
    by_selection_and_date = {
        (item["source"], item["topic"], item["date"]): item
        for item in results
    }

    available_snapshots = set()
    empty_snapshots = set()
    for (source, topic, sample_date), result in by_selection_and_date.items():
        snapshot_key = (source, topic, sample_date, sample_date)
        if result["status"] in {"SUCCESS", "EMPTY", "SKIPPED_EXISTING"}:
            available_snapshots.add(snapshot_key)
        if result["status"] == "EMPTY":
            empty_snapshots.add(snapshot_key)

    daily_reader = reader
    if daily_reader is None:
        def daily_reader(reader_engine, source, topic, period):
            sample_date = period[0]
            result = by_selection_and_date.get((source, topic, sample_date))
            if result is None:
                raise RuntimeError(
                    f"No daily query result for {source}/{topic} on {sample_date}."
                )
            if result["status"] == "FAILED":
                raise RuntimeError(result.get("error") or "Daily load failed.")
            if result.get("frame") is None:
                raise RuntimeError("Daily result is not available in memory.")
            return result["frame"]
        available_snapshots = None
        empty_snapshots = set()

    return build_report(
        engine,
        (sample_dates[0], sample_dates[0]),
        (sample_dates[1], sample_dates[1]),
        selections,
        thresholds,
        daily_reader,
        cross_world_sources=(
            list(dict.fromkeys(source for source, _ in selections))
            if len({source for source, _ in selections}) > 1
            and all((source, 1) in selections
                    for source in {source for source, _ in selections})
            else []
        ),
        available_snapshots=available_snapshots,
        empty_snapshots=empty_snapshots,
        daily_test_only=True,
        progress=progress,
    )


def aggregate_period_report(report):
    """Collapse aligned monthly observations into period totals or weighted rates."""
    selected_months = month_periods(*report["selected_period"])
    reference_months = month_periods(*report["reference_period"])
    if len(selected_months) != len(reference_months):
        raise ValueError("Selected and comparison ranges must contain the same number of months.")
    if len(selected_months) == 1:
        return report

    def month_range_label(period):
        start, end = period
        first, last = start.strftime("%m-%Y"), end.strftime("%m-%Y")
        return first if first == last else f"{first}–{last}"

    availability = {
        (row["תקופה"], row["חודש"], row["table"]): row["סטטוס"]
        for row in report["audit"]
        if row.get("תקופה") in {"selected", "reference"} and row.get("חודש")
    }
    grouped = {}
    for row in report["rows"]:
        key = (row["table"], row["metric"], row["key"])
        grouped.setdefault(key, {})[row["month_index"]] = row

    categorical_weights = {}
    for (table, metric, key), month_rows in grouped.items():
        if metric != "pct_records":
            continue
        field_name = next(
            (part.split("=", 1)[1] for part in key.split(" | ")
             if part.startswith("field_name=")),
            None,
        )
        if field_name is None:
            continue
        for month_index, row in month_rows.items():
            for side in ("selected", "reference"):
                weight = row.get(f"{side}_weight")
                if weight is not None:
                    weight_key = (table, month_index, side, field_name)
                    categorical_weights[weight_key] = (
                        categorical_weights.get(weight_key, 0) + weight
                    )

    def period_observation(table, metric, key, month_rows, side, month_index):
        month = (
            selected_months if side == "selected" else reference_months
        )[month_index - 1][0].strftime("%Y-%m")
        status = availability.get((side, month, table), "")
        is_available = status == "זמין"
        is_empty_result = status == "תוצאה ריקה - ההרצה הושלמה"
        zero_if_absent = table.endswith((
            "_q02_categorical", "_q04_anomalies_duplicates",
            "_q06_assignments", "_q07_duplicates",
        )) or (
            table.endswith("_q05_coverage")
            and metric == "coverage_entity_present"
        )
        row = month_rows.get(month_index)
        value = None if row is None else row.get(f"{side}_value")
        if value is None:
            if is_available and zero_if_absent or (
                is_empty_result and table.endswith((
                    "_q04_anomalies_duplicates", "_q05_coverage",
                    "_q06_assignments", "_q07_duplicates",
                ))
            ):
                value = 0
            else:
                return None, None

        weight = None if row is None else row.get(f"{side}_weight")
        if metric == "pct_records":
            field_name = next(
                (part.split("=", 1)[1] for part in key.split(" | ")
                 if part.startswith("field_name=")),
                None,
            )
            if field_name is not None:
                weight = categorical_weights.get(
                    (table, month_index, side, field_name), weight
                )
        return value, weight

    def combine(values, weights, table, kind, unit, metric):
        if any(value is None for value in values):
            return None
        if table.endswith("_q03_numeric"):
            if metric == "min_value":
                return min(values)
            if metric == "max_value":
                return max(values)
            if metric != "record_count":
                weighted = [
                    (value, weight if weight and weight > 0 else 1)
                    for value, weight in zip(values, weights)
                ]
                return sum(value * weight for value, weight in weighted) / sum(
                    weight for _, weight in weighted
                )
        if metric in {
            "coverage_entity_present", "duplicate_key_copies",
            "peak_daily_mappings",
        }:
            return max(values)
        if unit == "%" or kind in {"coverage", "distribution"} or metric.startswith("avg_"):
            usable = [
                (value, weight if weight and weight > 0 else 1)
                for value, weight in zip(values, weights)
            ]
            return sum(value * weight for value, weight in usable) / sum(
                weight for _, weight in usable
            )
        if metric.startswith("distinct_") or metric == "active_lines":
            return sum(values) / len(values)
        return sum(values)

    output_rows = []
    thresholds = report["thresholds"]
    for (table, metric, key), month_rows in grouped.items():
        template = dict(next(iter(month_rows.values())))
        selected_values, selected_weights = [], []
        reference_values, reference_weights = [], []
        for month_index in range(1, len(selected_months) + 1):
            value, weight = period_observation(
                table, metric, key, month_rows, "selected", month_index
            )
            selected_values.append(value)
            selected_weights.append(weight)
            value, weight = period_observation(
                table, metric, key, month_rows, "reference", month_index
            )
            reference_values.append(value)
            reference_weights.append(weight)
        kind, unit = template["סוג"], template["unit"]
        selected_value = combine(
            selected_values, selected_weights, table, kind, unit, metric
        )
        reference_value = combine(
            reference_values, reference_weights, table, kind, unit, metric
        )
        incomplete = selected_value is None or reference_value is None
        selected_observation = {
            "value": selected_value, "kind": kind, "unit": unit,
            "category_records": None,
            "field_total_records": None,
        }
        reference_observation = {
            "value": reference_value, "kind": kind, "unit": unit,
            "category_records": None,
            "field_total_records": None,
        }
        if not incomplete and metric == "pct_records":
            selected_observation["category_records"] = sum(
                _number(row.get("selected_category_records")) or 0
                for row in month_rows.values()
            )
            selected_observation["field_total_records"] = sum(
                _number(row.get("selected_field_total_records")) or 0
                for row in month_rows.values()
            )
            reference_observation["category_records"] = sum(
                _number(row.get("reference_category_records")) or 0
                for row in month_rows.values()
            )
            reference_observation["field_total_records"] = sum(
                _number(row.get("reference_field_total_records")) or 0
                for row in month_rows.values()
            )
        if incomplete:
            severity, difference, change = "לא נבדק", None, None
            why = "לא ניתן לחשב סיכום לתקופה כי חסר צילום או מדד באחד החודשים"
            action = "להשלים את החודשים החסרים וליצור את הדוח מחדש"
        else:
            severity, difference, change, why, action = classify(
                selected_observation, reference_observation, thresholds
            )
            why, action = explain_finding(
                metric, key, selected_observation, reference_observation,
                severity, why, action,
            )

        reference_label = month_range_label(report["reference_period"])
        template.update({
            "חודש נבחר": month_range_label(report["selected_period"]),
            "חודש השוואה": report["reference_period"][0].strftime("%Y-%m"),
            "month_index": 1,
            "selected_period": f"{report['selected_period'][0]} — {report['selected_period'][1]}",
            "reference_period": f"{report['reference_period'][0]} — {report['reference_period'][1]}",
            "selected_value": selected_value,
            "reference_value": reference_value,
            "selected_weight": None,
            "reference_weight": None,
            "selected_category_records": selected_observation.get("category_records"),
            "reference_category_records": reference_observation.get("category_records"),
            "selected_field_total_records": selected_observation.get("field_total_records"),
            "reference_field_total_records": reference_observation.get("field_total_records"),
            "selected_evidence": _merge_evidence(
                *(row.get("selected_evidence") for row in month_rows.values())
            ),
            "reference_evidence": _merge_evidence(
                *(row.get("reference_evidence") for row in month_rows.values())
            ),
            "difference": difference,
            "change_pct": change,
            "חומרה": severity,
            "למה": why,
            "פעולה": action,
            "comparison_values": [{
                "label": reference_label,
                "period": report["reference_period"],
                "value": reference_value,
                "difference": difference,
                "change_pct": change,
                "severity": severity,
                "why": why,
                "action": action,
            }],
        })
        output_rows.append(template)

    cross_groups = {}
    for row in report.get("cross_world_rows", []):
        group_key = (
            row["period"], row["metric"], row["source_a"], row["source_b"]
        )
        cross_groups.setdefault(group_key, []).append(row)
    cross_world_rows = []
    for group_key, rows in cross_groups.items():
        template = dict(rows[0])
        for field in ("source_a_value", "source_b_value"):
            values = [row[field] for row in rows]
            template[field] = (
                None if any(value is None for value in values)
                else sum(values) / len(values)
            )
        if any(row.get("status") == "לא זמין במקור" for row in rows):
            template["difference_b_minus_a"] = None
            template["change_pct_vs_a"] = None
            template["status"] = "לא זמין במקור"
        elif template["source_a_value"] is None or template["source_b_value"] is None:
            template["difference_b_minus_a"] = None
            template["change_pct_vs_a"] = None
            template["status"] = "לא נבדק"
        else:
            template["difference_b_minus_a"] = (
                template["source_b_value"] - template["source_a_value"]
            )
            template["change_pct_vs_a"] = (
                None if template["source_a_value"] == 0 else 100 * (
                    template["difference_b_minus_a"] / abs(template["source_a_value"])
                )
            )
            template["status"] = "זמין"
        template["month"] = month_range_label(
            report["selected_period"] if group_key[0] == "selected"
            else report["reference_period"]
        )
        template["month_index"] = 1
        cross_world_rows.append(template)

    aggregated = dict(report)
    aggregated["rows"] = output_rows
    aggregated["cross_world_rows"] = cross_world_rows
    aggregated["comparison_periods"] = [{
        "period": report["reference_period"],
        "label": month_range_label(report["reference_period"]),
    }]
    return aggregated


def merge_comparison_reports(comparison_reports, comparison_periods=None, *, mode="manual"):
    """Merge reports comparing one target period with any chosen reference months."""
    if not comparison_reports:
        raise ValueError("Choose at least one comparison month.")
    if comparison_periods is None:
        comparison_periods = [
            {"period": report["reference_period"], "label": label}
            for label, report in comparison_reports
        ]
    if len(comparison_periods) != len(comparison_reports):
        raise ValueError("Each comparison report must have one matching period.")

    report_rows = [
        {
            (row["table"], row["metric"], row["key"], row["חודש נבחר"]): row
            for row in report["rows"]
        }
        for _, report in comparison_reports
    ]
    all_keys = sorted(
        set().union(*(set(rows) for rows in report_rows)),
        key=str,
    )
    rank = {
        "חמור": 0, "חשד": 1, "הקשר תפעולי": 2, "שיפור": 3,
        "תקין": 4, "לא ידוע": 5, "לא נבדק": 6,
    }
    merged_rows = []
    for key in all_keys:
        source_rows = [rows.get(key) for rows in report_rows]
        target = dict(next(row for row in source_rows if row is not None))
        selected_values = [
            row["selected_value"] for row in source_rows
            if row is not None and row.get("selected_value") is not None
        ]
        target["selected_value"] = selected_values[0] if selected_values else None
        target["comparison_values"] = []
        for index, ((_, report), metadata, baseline) in enumerate(
            zip(comparison_reports, comparison_periods, source_rows), 1
        ):
            reference_value = None if baseline is None else baseline.get("reference_value")
            difference = (
                None
                if target["selected_value"] is None or reference_value is None
                else target["selected_value"] - reference_value
            )
            change = (
                None
                if difference is None or reference_value == 0
                else 100 * difference / abs(reference_value)
            )
            severity = "לא נבדק" if baseline is None else baseline["חומרה"]
            target["comparison_values"].append({
                "index": index,
                "label": metadata["label"],
                "period": metadata["period"],
                "value": reference_value,
                "difference": difference,
                "change_pct": change,
                "severity": severity,
                "why": (
                    "אין צילום או מדד להשוואה"
                    if baseline is None else baseline["למה"]
                ),
                "action": (
                    "להשלים צילום לחודש הזה אם נדרש"
                    if baseline is None else baseline["פעולה"]
                ),
            })
        target["comparison_periods"] = comparison_periods
        target["reference_period"] = comparison_periods[0]["period"]
        first_comparison = target["comparison_values"][0]
        target["reference_value"] = first_comparison["value"]
        target["difference"] = first_comparison["difference"]
        target["change_pct"] = first_comparison["change_pct"]
        target["selected_comparison_severity"] = target["חומרה"]
        severities = [item["severity"] for item in target["comparison_values"]]
        evaluated = [
            severity for severity in severities
            if severity not in {"לא נבדק", "לא ידוע"}
        ]
        target["חומרה"] = min(evaluated, key=rank.get) if evaluated else (
            "לא נבדק" if "לא נבדק" in severities else "לא ידוע"
        )
        strongest = next(
            (
                item for item in target["comparison_values"]
                if item["severity"] == target["חומרה"]
            ),
            None,
        )
        if strongest is not None:
            target["למה"], target["פעולה"] = strongest["why"], strongest["action"]
        _structural_count_finding(target)
        merged_rows.append(target)

    primary = comparison_reports[0][1]
    merged = dict(primary)
    merged["rows"] = merged_rows
    cross_world_rows = []
    for index, ((label, report), _) in enumerate(
        zip(comparison_reports, comparison_periods)
    ):
        for row in report.get("cross_world_rows", []):
            if row["period"] == "selected":
                if index:
                    continue
                comparison_label = "התקופה הנבחרת"
            else:
                comparison_label = label
            cross_world_rows.append({
                **row,
                "comparison_label": comparison_label,
            })
    merged["cross_world_rows"] = cross_world_rows
    merged["audit"] = []
    for index, ((label, report), _) in enumerate(
        zip(comparison_reports, comparison_periods)
    ):
        for audit_row in report["audit"]:
            if index == 0 or audit_row.get("תקופה") == "reference":
                entry = dict(audit_row)
                if entry.get("תקופה") == "reference":
                    entry["תקופה"] = label
                merged["audit"].append(entry)
    merged["comparison_periods"] = list(comparison_periods)
    merged["comparison_mode"] = mode
    merged["reference_period"] = comparison_periods[0]["period"]
    return merged


def merge_baseline_reports(
    primary, previous_month, previous_year, *, previous_two_month=None
):
    """Compatibility helper for the earlier automatic three-month baseline."""
    baseline_reports = [("previous_month", previous_month)]
    if previous_two_month is not None:
        baseline_reports.append(("previous_two_month", previous_two_month))
    baseline_reports.append(("previous_year", previous_year))
    comparison_periods = [
        {"period": report["reference_period"], "label": _month_label(report["reference_period"])}
        for _, report in baseline_reports
    ]
    merged = merge_comparison_reports(
        baseline_reports, comparison_periods, mode="automatic"
    )
    for row in merged["rows"]:
        values = row["comparison_values"]
        aliases = {
            "previous_month": values[0],
            "previous_year": values[-1],
        }
        if previous_two_month is not None:
            aliases["previous_two_month"] = values[1]
        for name, value in aliases.items():
            row[f"{name}_period"] = (
                f"{value['period'][0]} — {value['period'][1]}"
            )
            row[f"{name}_value"] = value["value"]
            row[f"{name}_difference"] = value["difference"]
            row[f"{name}_change_pct"] = value["change_pct"]
            row[f"{name}_severity"] = value["severity"]
            row[f"{name}_why"] = value["why"]
            row[f"{name}_action"] = value["action"]
    return merged


def _case_value(row, name):
    return next(
        (value for column, value in row.items() if str(column).lower() == name.lower()),
        None,
    )


def _cross_world_monthly_metrics(frame, period):
    """Normalize monthly q01 aggregates without claiming row-level ID matches."""
    result = {}
    if frame.empty:
        return result
    aliases = {
        "distinct_trip_id": ("distinct_trip_id", "distinct_tripid"),
        "distinct_route_id": ("distinct_route_id",),
        "distinct_agency_id": ("distinct_agency_id",),
        "distinct_stop_code": ("distinct_stop_code",),
        "distinct_office_line_id": ("distinct_office_line_id",),
        "distinct_cluster_id": ("distinct_cluster_id",),
        "distinct_city_code": ("distinct_city_code",),
        "distinct_license_plate": ("distinct_license_plate",),
        "distinct_shape_id": ("distinct_shape_id",),
    }
    for _, row in frame.iterrows():
        year, month = _case_value(row, "year"), _case_value(row, "month")
        if year is None or month is None:
            month_key = period[0].strftime("%Y-%m")
        else:
            month_key = f"{int(year):04d}-{int(month):02d}"
        metrics = result.setdefault(month_key, {})
        for metric, candidates in aliases.items():
            value = next((_case_value(row, column) for column in candidates
                          if _case_value(row, column) is not None), None)
            metrics[metric] = _number(value)
    return result


def cross_world_comparisons(
    engine, selected_period, reference_period, reader=read_table,
    sources=None, empty_snapshots=None, available_snapshots=None,
    daily_test_only=False,
):
    """Compare common q01 aggregates from saved monthly or daily snapshots.

    These are aggregate count comparisons, not joins that identify unmatched
    trips. Mislaka and station transactions are filtered by transaction_date;
    rishui and VM use service dates, so the date basis is stated on every finding.
    """
    sources = list(SOURCES) if sources is None else list(sources)
    empty_snapshots = set(empty_snapshots or ())
    available_snapshots = (
        None if available_snapshots is None else set(available_snapshots)
    )
    if daily_test_only:
        if (
            selected_period[0] != selected_period[1]
            or reference_period[0] != reference_period[1]
        ):
            raise ValueError("Daily cross-source comparisons require one day per period.")
        selected_months = [selected_period]
        reference_months = [reference_period]
    else:
        selected_months = month_periods(*selected_period)
        reference_months = month_periods(*reference_period)
    if len(selected_months) != len(reference_months):
        raise ValueError("Selected and comparison ranges must contain the same number of months.")
    snapshots, audit, available, empty_sources = {}, [], set(), set()
    month_pairs = list(zip(selected_months, reference_months))
    for month_index, (selected_month, reference_month) in enumerate(month_pairs, 1):
        for label, period in (("selected", selected_month), ("reference", reference_month)):
            for source in sources:
                table = table_name(source, 1)
                snapshot_key = (source, 1, period[0], period[1])
                state_key = (label, month_index, source)
                if available_snapshots is not None and snapshot_key not in available_snapshots:
                    snapshots[state_key] = {}
                    status = "לא נבדק - חסר צילום"
                elif snapshot_key in empty_snapshots:
                    snapshots[state_key] = {}
                    available.add(state_key)
                    empty_sources.add(state_key)
                    status = "תוצאה ריקה - ההרצה הושלמה"
                else:
                    try:
                        frame = reader(engine, source, 1, period)
                        snapshots[state_key] = _cross_world_monthly_metrics(frame, period)
                        if frame.empty:
                            status = "לא נבדק - אין צילום שמור"
                        else:
                            available.add(state_key)
                            status = "זמין"
                    except Exception:
                        status = "לא נבדק - קריאה נכשלה"
                        snapshots[state_key] = {}
                audit.append({
                    "מקור": SOURCES[source][1], "table": table, "תקופה": label,
                    "חודש": (
                        period[0].isoformat()
                        if daily_test_only else period[0].strftime("%Y-%m")
                    ),
                    "מתאריך": str(period[0]), "עד תאריך": str(period[1]),
                    "סטטוס": status,
                })

    date_basis = {
        1: "transaction_date",
        2: "trip_start_date",
        3: "trip_date",
        4: "transaction_date",
    }
    measure_basis = {
        1: "trip IDs seen in validation transactions",
        2: "trip-level records",
        3: "station-level records",
        4: "Mislaka station transaction records",
    }
    rows = []
    metrics = (
        "distinct_trip_id",
        "distinct_route_id",
        "distinct_agency_id",
        "distinct_stop_code",
        "distinct_office_line_id",
        "distinct_cluster_id",
        "distinct_city_code",
        "distinct_license_plate",
        "distinct_shape_id",
    )
    for month_index, (selected_month, reference_month) in enumerate(month_pairs, 1):
        for label, period in (("selected", selected_month), ("reference", reference_month)):
            month = (
                period[0].isoformat()
                if daily_test_only else period[0].strftime("%Y-%m")
            )
            for index, source_a in enumerate(sources):
                for source_b in sources[index + 1:]:
                    for metric in metrics:
                        def value_for(source):
                            if source not in CROSS_WORLD_SOURCE_COLUMNS.get(
                                metric, {}
                            ):
                                return None
                            source_key = (label, month_index, source)
                            if source_key not in available:
                                return None
                            if source_key in empty_sources:
                                return 0
                            snapshot_month = period[0].strftime("%Y-%m")
                            month_values = snapshots[source_key].get(snapshot_month)
                            if month_values is None:
                                return 0
                            return month_values.get(metric)

                        value_a = value_for(source_a)
                        value_b = value_for(source_b)
                        difference = None if value_a is None or value_b is None else value_b - value_a
                        change = (
                            None if difference is None or value_a == 0
                            else 100 * difference / abs(value_a)
                        )
                        unsupported_sources = [
                            source for source in (source_a, source_b)
                            if source not in CROSS_WORLD_SOURCE_COLUMNS.get(
                                metric, {}
                            )
                        ]
                        rows.append({
                            "period": label,
                            "month": month,
                            "month_index": month_index,
                            "metric": metric,
                            "metric_label": CROSS_WORLD_METRIC_LABELS[metric],
                            "source_a": SOURCES[source_a][0],
                            "source_a_label": SOURCES[source_a][1],
                            "source_a_source_columns": (
                                CROSS_WORLD_SOURCE_COLUMNS[metric].get(source_a)
                                or "לא קיים במקור"
                            ),
                            "source_a_date_basis": date_basis[source_a],
                            "source_a_measure_basis": measure_basis[source_a],
                            "source_a_value": value_a,
                            "source_b": SOURCES[source_b][0],
                            "source_b_label": SOURCES[source_b][1],
                            "source_b_source_columns": (
                                CROSS_WORLD_SOURCE_COLUMNS[metric].get(source_b)
                                or "לא קיים במקור"
                            ),
                            "source_b_date_basis": date_basis[source_b],
                            "source_b_measure_basis": measure_basis[source_b],
                            "source_b_value": value_b,
                            "difference_b_minus_a": difference,
                            "change_pct_vs_a": change,
                            "status": (
                                "לא זמין במקור" if unsupported_sources
                                else "זמין" if difference is not None
                                else "לא נבדק"
                            ),
                            "interpretation": (
                                "השוואת ספירות ייחודיות מתוך q01; גרעיניות ובסיסי תאריך "
                                "עשויים להיות שונים, ואין זו התאמת מזהים פרטנית."
                                + (
                                    " מקור תיקופי התחנות אינו כולל city_code."
                                    if unsupported_sources else ""
                                )
                            ),
                            "next_action": (
                                "אין עמודת עיר (city_code) במקור זה; "
                                "נדרש מקור מיפוי כדי להשוות ערים."
                                if unsupported_sources
                                else "להריץ את בדיקת הפרופיל למקור ולחודש החסרים"
                                if difference is None
                                else "לבדוק בסיס תאריך, גרעיניות ומפתחות לפני הסקת בעיית איכות"
                            ),
                        })
    return rows, audit


SEVERITY_COLORS = {
    "חמור": "FCE8E6", "חשד": "FEF7E0", "שיפור": "E6F4EA",
    "תקין": "E8F0FE", "לא ידוע": "F1F3F4", "לא נבדק": "E8EAED",
    "הקשר תפעולי": "E8F0FE",
}


def excel_value(value):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    if isinstance(value, str):
        if len(value) > 32767:
            raise ValueError("Excel cell text exceeds 32,767 characters")
        if value.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + value
    return value


def _template_path(source=None):
    path = TEMPLATES_DIR / TEMPLATE_FILES["combined"]
    if not path.is_file():
        raise FileNotFoundError(f"Excel report template not found: {path}")
    return path


def _format_value(value):
    if value is None or pd.isna(value):
        return "לא נבדק"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{value:,.2f}".rstrip("0").rstrip(".")
    return str(value)


def _comparison_summary(row):
    details = []
    for comparison in row.get("comparison_values", []):
        if comparison["value"] is None:
            details.append(f"מול {comparison['label']}: לא נבדק")
            continue
        details.append(
            f"מול {comparison['label']}: {_format_value(comparison['value'])}"
            + (
                f", פער {_format_value(comparison['difference'])}"
                if comparison["difference"] is not None else ""
            )
            + (
                f", שינוי {_format_value(comparison['change_pct'])}%"
                if comparison["change_pct"] is not None else ""
            )
        )
    if not details:
        details.append("לא נבחרו חודשי השוואה")
    return " | ".join(details)


def _topic_for_row(row):
    for source in SOURCES:
        for topic, topic_info in TOPICS.items():
            if row["table"] == table_name(source, topic):
                return topic_info[1]
    return "השוואה בין עולמות"


def _is_summary_issue(row):
    return (
        row["חומרה"] in {"לא נבדק", "לא ידוע"}
        or row.get("difference") not in (None, 0)
        or (
            row.get("selected_value") is not None
            and row.get("reference_value") is not None
            and row["selected_value"] != row["reference_value"]
        )
    )


def _finding_priority(row):
    severity_order = {
        "חמור": 0,
        "חשד": 1,
        "לא נבדק": 2,
        "לא ידוע": 3,
        "שיפור": 4,
        "הקשר תפעולי": 5,
        "תקין": 6,
    }
    difference = row.get("difference") or 0
    return (
        severity_order.get(row.get("חומרה"), 7),
        0 if row.get("סוג") == "quality" else 1,
        -abs(difference),
        row["table"], row["metric"], row["key"],
    )


def _summary_rows(report, rows, source_ids):
    summary = []
    for source in source_ids:
        source_prefix = SOURCES[source][0] + "_"
        source_rows = [
            row for row in rows
            if row["table"].startswith(source_prefix)
            and not (
                row["table"].endswith("_q04_anomalies_duplicates")
                and row["metric"] in DUPLICATE_DERIVED_METRICS
            )
        ]
        issue_count = sum(_is_summary_issue(row) for row in source_rows)
        issues = heapq.nsmallest(
            SUMMARY_ROW_CAP,
            (row for row in source_rows if _is_summary_issue(row)),
            key=_finding_priority,
        )
        if not issues:
            issues = sorted(
                source_rows,
                key=lambda row: (row["table"], row["metric"], row["key"]),
            )[:1]
        if not issues:
            summary.append({
                "עדיפות": "לא נבדק",
                "מקור מידע": SOURCES[source][1],
                "תחום בדיקה": "כלל הבדיקות",
                "מה קרה?": "אין תוצאות שמורות לתקופה",
                "איפה?": "כלל הנתונים",
                "מתי?": _period_label(report["selected_period"]),
                "מה הנתונים אומרים?": "לא קיימים ממצאים זמינים להצגה.",
                "מה לבדוק עכשיו?": "להשלים את טעינת הבדיקות לתקופה.",
            })
            continue
        for row in issues:
            changed = (
            row.get("difference") not in (None, 0)
            or (
                row.get("selected_value") is not None
                and row.get("reference_value") is not None
                and row["selected_value"] != row["reference_value"]
            )
            )
            change_status = (
            "שינוי" if changed
            else "לא נבדק" if row["חומרה"] in {"לא נבדק", "לא ידוע"}
            else "ללא שינוי"
            )
            summary.append({
            "מצב שינוי": change_status,
                "מקור מידע": SOURCES[source][1],
                "תחום בדיקה": _topic_for_row(row),
            "מה קרה?": _finding_label(row),
                "איפה?": _display_key(row),
                "מתי?": row["חודש נבחר"],
                "מה הנתונים אומרים?": (
                f"ערך נוכחי: {_format_value(row.get('selected_value'))}. "
                    f"{_comparison_summary(row)}"
                ),
            "מה לבדוק עכשיו?": (
                "לאמת את השינוי מול נתוני המקור והגורם העסקי; "
                "הדוח מציג שינוי ואינו קובע שהוא חריג."
                if changed else "להשלים את הצילום החסר וליצור את הדוח מחדש."
                if change_status == "לא נבדק"
                else "לא נצפה שינוי במדד בתקופות ההשוואה."
            ),
            })
        if issue_count > SUMMARY_ROW_CAP:
            summary.append({
                "עדיפות": "מידע",
                "מצב שינוי": "סיכום מקוצר",
                "מקור מידע": SOURCES[source][1],
                "תחום בדיקה": "כלל הבדיקות",
                "מה קרה?": (
                    f"הוצגו {SUMMARY_ROW_CAP:,} מתוך {issue_count:,} ממצאים "
                    "בעמוד הסיכום."
                ),
                "איפה?": "לפרטים נוספים, עיינו בגיליונות הבדיקות.",
                "מתי?": _period_label(report["selected_period"]),
                "מה הנתונים אומרים?": (
                    "הממצאים המוצגים נבחרו לפי חומרה; ייתכנו ממצאים נוספים."
                ),
                "מה לבדוק עכשיו?": (
                    "פתחו את גיליון הבדיקה המתאים. כל תוצאות המקור נשארו "
                    "שמורות בטבלאות התוצאות."
                ),
            })
    return summary


def _period_label(period):
    first = period[0].strftime("%m-%Y")
    last = period[1].strftime("%m-%Y")
    if period[0] == period[1]:
        return period[0].isoformat()
    return first if first == last else f"{first}–{last}"


def _report_subtitle(report):
    selected, reference = report["selected_period"], report["reference_period"]
    prefixes = []
    if report.get("synthetic_demo"):
        prefixes.append("דוגמה סינתטית בלבד — לא נתוני אמת")
    if report.get("daily_test_only"):
        prefixes.append("יומי לשימוש לבדיקות בלבד — אין להשתמש תפעולית!")
    prefix = " | ".join(prefixes)
    prefix = f"{prefix} | " if prefix else ""
    comparisons = report.get("comparison_periods", [])
    comparison_labels = ", ".join(item["label"] for item in comparisons)
    return (
        f"{prefix}תקופה נבדקת: {_period_label(selected)} | "
        f"השוואות: {comparison_labels or _period_label(reference)} | "
        "יש לאמת ממצאים מול נתוני המקור"
    )


def _set_generation_time(workbook, report):
    generated_at = report.get("generated_at")
    if generated_at is None:
        generated_at = datetime.now().astimezone()
        report["generated_at"] = generated_at
    elif generated_at.tzinfo is None:
        generated_at = generated_at.astimezone()
        report["generated_at"] = generated_at
    timestamp = generated_at.isoformat(timespec="seconds")
    for sheet in workbook.worksheets:
        current_subtitle = sheet["A2"].value or ""
        sheet["A2"] = excel_value(
            f"{current_subtitle} | תאריך הכנת הדוח: {timestamp}"
        )


def _notify_progress(progress, message):
    if progress is not None:
        progress(message)


def _detail_headers(report, topic=None):
    if topic == 7:
        return CROSS_WORLD_HEADERS
    headers = list(DETAIL_HEADERS)
    if topic == 6:
        insertion_point = headers.index("מתי?")
        headers[insertion_point:insertion_point] = ASSIGNMENT_DETAIL_HEADERS
    elif topic == 5:
        headers.append("מצב ישות מול השוואה")
    comparisons = report.get("comparison_periods") or [{
        "label": _month_label(report["reference_period"]),
    }]
    for comparison in comparisons:
        label = comparison["label"]
        headers.append(f"{label} – ערך")
    for comparison in comparisons:
        headers.append(f"פער מול {comparison['label']}")
    for comparison in comparisons:
        headers.append(f"שינוי מול {comparison['label']} (%)")
    headers.extend(FINDING_EXPLANATION_HEADERS)
    if len(headers) > 16384:
        raise ValueError("Too many comparison months for an Excel worksheet.")
    return tuple(headers)


def _report_column_width(header, is_summary):
    widths = {
        "עדיפות": 14,
        "מצב שינוי": 16,
        "מקור מידע": 22,
        "סטטוס": 15,
        "תחום בדיקה": 26,
        "מה קרה?": 48,
        "מה נמצא?": 34,
        "איפה?": 34,
        "איפה / מזהה?": 36,
        "מתי?": 18,
        "שם המדד המקורי": 34,
        "עמודות מקור ב־DB": 48,
        "סוג בדיקה": 26,
        "קבוצת נתונים": 38,
        "ערך נוכחי": 18,
        "מזהה ישות / מקט": 20,
        "שיוך קודם / A": 28,
        "שיוך חדש / B": 28,
        "סוג מעבר": 26,
        "מועד / טווח": 25,
        "אימות זמניות": 46,
        "מצב ישות מול השוואה": 30,
        "מפתח עסקי כפול / מצב": 44,
        "סיבת הממצא": 62,
        "מה לבדוק?": 58,
        "מה הנתונים אומרים?": 64,
        "מה לבדוק עכשיו?": 58,
        "תקופה": 24,
        "מדד": 24,
    }
    if header in widths:
        return widths[header]
    if header in CROSS_WORLD_SOURCE_HEADERS.values():
        return 30
    if "שינוי מול " in header or "פער מול " in header or " – ערך" in header:
        return 18
    return 24 if is_summary else 20


def _row_height(sheet, row_number, headers):
    line_count = 1
    for column, _header in enumerate(headers, 1):
        value = sheet.cell(row_number, column).value
        if value is None:
            continue
        width = sheet.column_dimensions[get_column_letter(column)].width or 20
        chars_per_line = max(12, int(width * 1.25))
        for line in str(value).splitlines() or [""]:
            line_count = max(
                line_count, max(1, math.ceil(len(line) / chars_per_line))
            )
    return min(96, max(34, 8 + line_count * 15))


def _populate_template_sheet(sheet, rows, headers, title=None, subtitle=None):
    is_summary = headers == SUMMARY_HEADERS
    expected_base = SUMMARY_HEADERS if is_summary else TEMPLATE_DETAIL_HEADERS
    actual_base = tuple(
        sheet.cell(4, column).value
        for column in range(1, len(expected_base) + 1)
    )
    output_base = tuple(headers[:len(expected_base)]) + (None,) * max(
        0, len(expected_base) - len(headers)
    )
    if any(value is not None for value in actual_base) and actual_base not in (
        expected_base, output_base, LEGACY_SUMMARY_HEADERS,
    ):
        raise ValueError(f"Unexpected headers in report template sheet {sheet.title!r}")
    if title is not None:
        sheet["A1"] = excel_value(title)
    if subtitle is not None:
        sheet["A2"] = excel_value(subtitle)

    template_max_row = sheet.max_row
    template_max_column = sheet.max_column
    output_max_column = max(template_max_column, len(headers))
    sheet.sheet_view.rightToLeft = True
    sheet.sheet_view.showGridLines = False
    for column in range(1, output_max_column + 1):
        header_cell = sheet.cell(4, column)
        if column <= len(headers):
            header_cell.value = headers[column - 1]
            sheet.column_dimensions[get_column_letter(column)].width = (
                _report_column_width(headers[column - 1], is_summary)
            )
        else:
            header_cell.value = None
        if column > template_max_column:
            source_header = sheet.cell(4, template_max_column)
            if source_header.has_style:
                header_cell._style = copy(source_header._style)
            source_width = sheet.column_dimensions[
                get_column_letter(template_max_column)
            ].width
            if column > len(headers) and source_width is not None:
                sheet.column_dimensions[get_column_letter(column)].width = source_width

    last_row = max(template_max_row, len(rows) + 4)
    for row_number in range(5, last_row + 1):
        for column in range(1, output_max_column + 1):
            sheet.cell(row_number, column).value = None

    if len(rows) + 4 > 1048576:
        raise ValueError("Excel row limit exceeded")
    for offset, row in enumerate(rows):
        row_number = offset + 5
        style_row = min(5 + offset % 2, template_max_row)
        for column, header in enumerate(headers, 1):
            cell = sheet.cell(row_number, column)
            source_column = min(column, template_max_column)
            source_cell = sheet.cell(style_row, source_column)
            if (
                (row_number > template_max_row or column > template_max_column)
                and source_cell.has_style
            ):
                cell._style = copy(source_cell._style)
            if (
                row_number > template_max_row
                and sheet.row_dimensions[row_number].height is None
            ):
                template_height = sheet.row_dimensions[style_row].height
                if template_height is not None:
                    sheet.row_dimensions[row_number].height = template_height
            cell.value = excel_value(row.get(header))

    header_fill = PatternFill("solid", fgColor="142C46")
    header_font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    body_font = Font(name="Arial", size=10, color="243447")
    bottom_border = Border(bottom=Side(style="thin", color="DCE4EC"))
    for column in range(1, len(headers) + 1):
        cell = sheet.cell(4, column)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(
            horizontal="center", vertical="center", wrap_text=True
        )
    sheet.row_dimensions[4].height = 38

    severity_column = 1 if is_summary else 2
    row_fills = (
        PatternFill("solid", fgColor="FFFFFF"),
        PatternFill("solid", fgColor="F3F7FA"),
    )
    for row_number in range(5, len(rows) + 5):
        for column in range(1, len(headers) + 1):
            cell = sheet.cell(row_number, column)
            cell.fill = row_fills[row_number % 2]
            cell.font = body_font
            cell.alignment = Alignment(
                horizontal="right", vertical="top", wrap_text=True
            )
            cell.border = bottom_border
        sheet.row_dimensions[row_number].height = _row_height(
            sheet, row_number, headers
        )

    for offset, row in enumerate(rows):
        row_number = offset + 5
        severity = row.get("עדיפות") if severity_column == 1 else row.get("סטטוס")
        fill_color = TEMPLATE_SEVERITY_COLORS.get(severity)
        if fill_color:
            sheet.cell(row_number, severity_column).fill = PatternFill(
                "solid", fgColor=fill_color
            )
    sheet.auto_filter.ref = (
        f"A4:{get_column_letter(len(headers))}{max(5, len(rows) + 4)}"
    )
    sheet.sheet_view.pane = None
    sheet.sheet_view.selection = []


def _load_report_template(source, report):
    try:
        workbook = openpyxl.load_workbook(_template_path(source), keep_links=False)
    except FileNotFoundError:
        workbook = Workbook()
        workbook.active.title = TEMPLATE_SHEETS[0]
        for sheet_name in TEMPLATE_SHEETS[1:]:
            workbook.create_sheet(sheet_name)
        for sheet in workbook.worksheets:
            sheet["A1"] = sheet.title
    if tuple(workbook.sheetnames) != TEMPLATE_SHEETS:
        workbook.close()
        raise ValueError("Report template must contain the eight expected sheets in order")
    subtitle = _report_subtitle(report)
    comparison_description = (
        "השוואת יום ליום"
        if report.get("daily_test_only")
        else "השוואה חודשית ושנתית"
    )
    for sheet_index, sheet in enumerate(workbook.worksheets):
        topic = 7 if sheet_index == 7 else sheet_index
        detail_headers = (
            SUMMARY_HEADERS
            if sheet_index == 0 else _detail_headers(report, topic)
        )
        if topic == 6:
            detail_description = (
                f"שיוכים שהשתנו או חריגים בלבד; עד "
                f"{ASSIGNMENT_DETAIL_ROW_CAP:,} פרטים חשובים בכל קובץ"
            )
        else:
            detail_description = (
                "כל השורות מהשאילתה המתאימה, כולל תקינים"
            )
        detail_subtitle = (
            f"{detail_description} | {comparison_description} | {subtitle}"
        )
        _populate_template_sheet(
            sheet,
            [],
            detail_headers,
            title=(
                "07 השוואת מקורות | ספירות ייחודיות לפי מקור"
                if sheet_index == 7 else None
            ),
            subtitle=subtitle if sheet_index == 0 else detail_subtitle,
        )
    return workbook


def _save_verified_workbook(workbook, output_path):
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists():
        workbook.close()
        raise FileExistsError(output_path)
    temporary_path = output_path.with_name(
        f".{output_path.stem}.{uuid.uuid4().hex}.tmp.xlsx"
    )
    try:
        try:
            workbook.save(temporary_path)
        finally:
            workbook.close()
        if not temporary_path.is_file() or temporary_path.stat().st_size == 0:
            raise OSError("Excel writer produced an empty workbook.")
        verification = openpyxl.load_workbook(
            temporary_path, read_only=True, data_only=False
        )
        try:
            if tuple(verification.sheetnames) != TEMPLATE_SHEETS:
                raise OSError("Saved workbook is missing expected report sheets.")
        finally:
            verification.close()
        if output_path.exists():
            raise FileExistsError(output_path)
        os.replace(temporary_path, output_path)
        if not output_path.is_file() or output_path.stat().st_size == 0:
            raise OSError(f"Excel report was not persisted: {output_path}")
    finally:
        if temporary_path.exists():
            temporary_path.unlink()
    return output_path


def _profile_sheet_rows(report, rows, selected_topics, source=None):
    profile_rows = [
        row for row in rows
        if row["table"].endswith("_q01_profile")
    ]
    duplicate_rows = [
        row for row in rows
        if row["table"].endswith("_q07_duplicates")
    ]
    if not profile_rows:
        message = (
            "q01 was not selected; unique field counts are not included."
            if 1 not in selected_topics
            else "No saved q01 results are available."
        )
        placeholder = _empty_detail_row(
            report["selected_period"],
            message,
            "לא נכלל" if 1 not in selected_topics else "לא נבדק",
            report.get("comparison_periods", []),
            topic=1,
        )
        detail_rows = [placeholder]
        detail_rows.extend(_finding_rows(duplicate_rows))
    else:
        detail_rows = _finding_rows(profile_rows + duplicate_rows)
    if 7 not in selected_topics:
        duplicate_placeholder = _empty_detail_row(
            report["selected_period"],
            "q07 was not selected; business-key duplicate findings are not included.",
            "לא נכלל",
            report.get("comparison_periods", []),
            topic=7,
        )
        duplicate_placeholder[DUPLICATE_KEY_STATUS_HEADER] = (
            "q07 not selected"
        )
        detail_rows.append(duplicate_placeholder)
    elif report.get("q07_summary"):
        detail_rows.append(_q07_summary_notice(source))
    headers = list(_detail_headers(report, 1))
    headers.append(DUPLICATE_KEY_STATUS_HEADER)
    return detail_rows, headers


def _q07_summary_notice(source):
    source_label = "כל המקורות" if source is None else SOURCES[source][1]
    return {
        "מקור מידע": source_label,
        "סטטוס": "פירוט מצומצם",
        "סוג בדיקה": TOPICS[7][1],
        "מה נמצא?": (
            "הדוח משווה את סיכומי q07 ומאמת אותם מול פרטי המפתחות "
            "במסד הנתונים; פרטי כל מפתח לא הועתקו ל־Excel."
        ),
        "איפה / מזהה?": "צילום q07 המלא בטבלת התוצאות",
        "מתי?": "",
        "שם המדד המקורי": "q07_detail_limit",
        "עמודות מקור ב־DB": "row_type & copies",
        "קבוצת נתונים": "סיכום כפילויות",
        "ערך נוכחי": "פרטי המפתחות נשארו שמורים במסד הנתונים",
        DUPLICATE_KEY_STATUS_HEADER: "פירוט מלא בטבלת התוצאות",
        "סיבת הממצא": (
            "מגבלת הפירוט מונעת יצירת גיליון עם מאות אלפי שורות. "
            "ספירת המפתחות, העודפים והמקסימום נבדקת מול שורות הפרטים."
        ),
        "מה לבדוק?": (
            "אם q07 מסומן כלא נבדק, לבדוק את אי־ההתאמה בגיליון הביקורת "
            "ולטעון מחדש את q07."
        ),
    }


def _cross_world_slot(row):
    comparison_label = (
        row.get("comparison_label")
        or ("התקופה הנבחרת" if row["period"] == "selected" else "תקופת השוואה")
    )
    return (
        row["period"], comparison_label, row["month_index"], row["month"]
    )


def _cross_world_matrix(report):
    source_ids = set(report.get("cross_world_sources", []))
    cross_rows = report.get("cross_world_rows", [])
    slots = list(dict.fromkeys(_cross_world_slot(row) for row in cross_rows))
    if not slots:
        selected = report["selected_period"][0]
        slots = [(
            "selected", "התקופה הנבחרת", 1,
            selected.isoformat() if report.get("daily_test_only")
            else selected.strftime("%Y-%m"),
        )]
    if 2 + len(SOURCES) * len(slots) > 16384:
        raise ValueError("Too many comparison months for an Excel worksheet.")

    output = {}
    source_names = {
        metadata[0]: source for source, metadata in SOURCES.items()
    }
    for row in cross_rows:
        slot = _cross_world_slot(row)
        comparison_label = slot[1]
        row_key = (comparison_label, row["metric"])
        if row_key not in output:
            output[row_key] = {
                "השוואה": comparison_label,
                "מדד": row["metric_label"],
            }
            for source in SOURCES:
                for column_slot in slots:
                    output[row_key][(source, column_slot)] = (
                        "לא נבדק" if source in source_ids else "לא נבחר"
                    )

        for side in ("a", "b"):
            source = source_names[row[f"source_{side}"]]
            source_columns = row[f"source_{side}_source_columns"]
            value = row[f"source_{side}_value"]
            output[row_key][(source, slot)] = (
                "לא זמין" if source_columns == "לא קיים במקור"
                else "לא נבדק" if value is None
                else value
            )

    rows = list(output.values())
    if not rows:
        placeholder = {"השוואה": "", "מדד": "אין נתוני השוואה זמינים"}
        for source in SOURCES:
            for slot in slots:
                placeholder[(source, slot)] = (
                    "לא נבדק" if source in source_ids else "לא נבחר"
                )
        rows = [placeholder]
    return slots, rows


def _populate_cross_world_sheet(sheet, report):
    slots, rows = _cross_world_matrix(report)
    sheet.sheet_view.rightToLeft = True
    sheet.sheet_view.showGridLines = False
    for merged_range in list(sheet.merged_cells.ranges):
        sheet.unmerge_cells(str(merged_range))
    for row in sheet.iter_rows(min_row=4, max_row=sheet.max_row):
        for cell in row:
            cell.value = None

    sheet.merge_cells("A4:A5")
    sheet.merge_cells("B4:B5")
    sheet["A4"] = "השוואה"
    sheet["B4"] = "מדד"
    source_column = 3
    for source, label in CROSS_WORLD_SOURCE_HEADERS.items():
        first_column = source_column
        for slot in slots:
            sheet.cell(5, source_column).value = f"{slot[1]}\n{slot[3]}"
            sheet.cell(5, source_column).alignment = Alignment(
                horizontal="center", vertical="center", wrap_text=True
            )
            sheet.column_dimensions[get_column_letter(source_column)].width = 18
            source_column += 1
        sheet.merge_cells(
            start_row=4, start_column=first_column,
            end_row=4, end_column=source_column - 1,
        )
        sheet.cell(4, first_column).value = label
        sheet.cell(4, first_column).alignment = Alignment(
            horizontal="center", vertical="center", wrap_text=True
        )
    header_fill = PatternFill("solid", fgColor="142C46")
    header_font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    body_font = Font(name="Arial", size=10, color="243447")
    bottom_border = Border(bottom=Side(style="thin", color="DCE4EC"))
    last_column = source_column - 1
    for header_row in (4, 5):
        for column in range(1, last_column + 1):
            cell = sheet.cell(header_row, column)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(
                horizontal="center", vertical="center", wrap_text=True
            )
    sheet.row_dimensions[4].height = 30
    sheet.row_dimensions[5].height = 42
    sheet.column_dimensions["A"].width = 26
    sheet.column_dimensions["B"].width = 24

    for offset, row in enumerate(rows, 6):
        for column, key in enumerate(("השוואה", "מדד"), 1):
            sheet.cell(offset, column).value = excel_value(row.get(key))
        column = 3
        for source in SOURCES:
            for slot in slots:
                sheet.cell(offset, column).value = excel_value(
                    row.get((source, slot))
                )
                sheet.column_dimensions[get_column_letter(column)].width = 18
                column += 1
        for cell in sheet[offset][:last_column]:
            cell.font = body_font
            cell.fill = PatternFill(
                "solid", fgColor="FFFFFF" if offset % 2 == 0 else "F3F7FA"
            )
            cell.alignment = Alignment(
                horizontal="right", vertical="top", wrap_text=True
            )
            cell.border = bottom_border
        sheet.row_dimensions[offset].height = 34
    sheet.auto_filter.ref = f"A5:{get_column_letter(last_column)}{max(6, len(rows) + 5)}"


def export_report(report, output_path=None, *, progress=None):
    source_ids = list(dict.fromkeys(source for source, _ in report["selections"]))
    selected_topics = {topic for _, topic in report["selections"]}
    workbook = _load_report_template(None, report)
    _populate_template_sheet(
        workbook[TEMPLATE_SHEETS[0]],
        _summary_rows(report, report["rows"], source_ids),
        SUMMARY_HEADERS,
    )
    _notify_progress(progress, "Built worksheet 1/8: executive summary")
    for topic, (code, label) in TOPICS.items():
        rows = [row for row in report["rows"] if row["table"].endswith(f"_q{topic:02d}_{code}")]
        if topic == 1:
            detail_rows, detail_headers = _profile_sheet_rows(
                report, report["rows"], selected_topics
            )
        elif topic == 7:
            _populate_cross_world_sheet(
                workbook[TEMPLATE_SHEETS[topic]], report
            )
            _notify_progress(progress, "Built worksheet 8/8: Compare Sources")
            continue
        else:
            total_topic_rows = _topic_report_row_count(rows, topic)
            total_coverage_rows = (
                _coverage_detail_row_count(rows) if topic == 5 else 0
            )
            rows = _topic_report_rows(rows, topic)
            shown_coverage_rows = (
                _coverage_detail_row_count(rows) if topic == 5 else 0
            )
            detail_rows = _finding_rows(
                rows, progress=progress,
                progress_label=f"Worksheet {topic + 1}/8",
            )
            detail_headers = _detail_headers(report, topic)
            if topic == 6 and total_topic_rows > len(rows):
                detail_rows.append(
                    _assignment_detail_notice(None, len(rows), total_topic_rows)
                )
            if topic == 5 and total_coverage_rows > shown_coverage_rows:
                detail_rows.append(
                    _coverage_detail_notice(
                        None, shown_coverage_rows, total_coverage_rows
                    )
                )
        if not detail_rows:
            message, status = _empty_topic_message(
                report, topic,
                [table_name(source, topic) for source in source_ids],
                selected_topics,
            )
            detail_rows = [_empty_detail_row(
                report["selected_period"],
                message,
                status,
                report.get("comparison_periods", []),
                topic=topic,
            )]
        if topic == 6 and topic in report.get("summary_topics", ()):
            detail_rows.append(_assignment_summary_notice(None))
        _populate_template_sheet(
            workbook[TEMPLATE_SHEETS[topic]],
            detail_rows,
            detail_headers,
        )
        _notify_progress(
            progress, f"Built worksheet {topic + 1}/8: {label}"
        )
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if output_path is None:
        scope = "ALL" if len(source_ids) == len(SOURCES) else "PARTIAL"
        selected = report["selected_period"]
        output_path = REPORTS_DIR / (
            f"Quality_Report_{scope}_{selected[0]}_{uuid.uuid4().hex[:8]}.xlsx"
        )
    _set_generation_time(workbook, report)
    _notify_progress(progress, "Saving and verifying the Excel workbook")
    saved_path = _save_verified_workbook(workbook, output_path)
    _notify_progress(progress, f"Verified Excel file: {saved_path}")
    return saved_path


def _key_values(key):
    return {
        part.split("=", 1)[0]: part.split("=", 1)[1]
        for part in str(key).split(" | ")
        if "=" in part
    }


def _display_key(row):
    fields = _key_values(row.get("key", ""))
    if "field_name" in fields and "field_value" in fields:
        return f"{fields['field_name']} = {fields['field_value']}"
    if "entity_type" in fields and "entity_id" in fields:
        return f"{fields['entity_type']} = {fields['entity_id']}"
    if "_q06_" in row.get("table", ""):
        relation = fields.get("relationship")
        if relation:
            return relation.replace(" -> ", " → ")
        entity_type = fields.get("entity_type", "")
        entity_id = fields.get("entity_id", fields.get("source_key", ""))
        assignment_type = fields.get("assignment_type", "")
        return " | ".join(
            value for value in (
                f"{entity_type} {entity_id}".strip(), assignment_type
            ) if value
        )
    if "field_name" in fields:
        return fields["field_name"]
    return "כלל הנתונים" if row.get("key") == "all" else str(row.get("key", ""))


def _source_id_for_row(row):
    return next(
        (source for source, (name, _) in SOURCES.items()
         if row["table"].startswith(name + "_")),
        None,
    )


def _source_column_label(row):
    """Name source columns or field pairs behind a derived metric."""
    metric = str(row["metric"])
    summary_metric_labels = {
        "transition_events": "מספר אירועי מעבר",
        "entity_months": "מספר ישויות שהושפעו (נספר לכל חודש)",
        "peak_daily_mappings": "שיא השיוכים ביום",
    }
    if metric in summary_metric_labels:
        return summary_metric_labels[metric]
    key = str(row.get("key", ""))
    fields = _key_values(key)
    source = _source_id_for_row(row)
    if metric in DUPLICATE_DERIVED_METRICS and source in DUPLICATE_SOURCE_COLUMNS:
        return DUPLICATE_SOURCE_COLUMNS[source]
    if metric == "coverage_entity_present" and source in COVERAGE_ENTITY_SOURCE_COLUMNS:
        entity_type = fields.get("entity_type")
        return COVERAGE_ENTITY_SOURCE_COLUMNS[source].get(entity_type, metric)
    if metric == BUS_OPERATOR_ID_METRIC and source in BUS_OPERATOR_ID_SOURCE_COLUMNS:
        return BUS_OPERATOR_ID_SOURCE_COLUMNS[source]

    if "_q06_" in row.get("table", ""):
        relation = fields.get("relationship")
        if relation and " -> " in relation:
            relation_columns = {
                "כרטיס -> פרופיל נוסע": "card_id_bi & passenger_profile_code",
                "שם תחנה -> קוד תחנה": "stop_name & stop_code",
                "קוד תחנה -> שם תחנה": "stop_code & stop_name",
                "קוד תחנה -> יישוב": "stop_code & city_code",
                "מקט קו -> מפעיל": "office_line_id & agency_id",
                "רכב -> מפעיל": "license_plate & agency_id",
            }
            if relation in relation_columns:
                return relation_columns[relation]
            return " & ".join(part.strip() for part in relation.split(" -> "))

    if "_q06_" in row.get("table", ""):
        assignment_type = fields.get("assignment_type", "")
        assignment_columns = {
            1: {
                "אשכול": "office_line_id & cluster_id",
                "שם תחנה": "stop_code & stop_name",
                "מספר קו": "office_line_id & route_short_name",
                "יישוב": "stop_code & city_code",
            },
            2: {
                "שם מפעיל": "agency_id & agency_name",
                "כיוון": "office_line_id & direction",
                "אשכול": "office_line_id & cluster_id",
                "שם תחנת מוצא": "origin_stop_code & origin_stop_name",
                "שם תחנת יעד": "destination_stop_code & destination_stop_name",
                "יישוב מוצא": "origin_stop_code & origin_city_code",
                "יישוב יעד": "destination_stop_code & destination_city_code",
                "מספר קו": "office_line_id & route_short_name",
                "רכב": "trip_id & license_plate",
            },
            3: {
                "שם מפעיל": "agency_id & agency_name",
                "כיוון": "office_line_id & direction",
                "אשכול": "office_line_id & cluster_id",
                "שם תחנה": "stop_code & stop_name",
                "מספר קו": "office_line_id & route_short_name",
                "יישוב": "stop_code & city_code",
                "גרסת תחנה": "stop_code & station_version",
                "רכב": "tripid & license_plate",
                "צורה": "route_id & shape_id",
            },
            4: {},
        }
        if source is not None and assignment_type in assignment_columns[source]:
            return assignment_columns[source][assignment_type]

    for prefix in ("pct_missing_", "missing_", "distinct_"):
        if metric.startswith(prefix):
            return metric[len(prefix):]

    for part in key.split(" | "):
        if part.startswith("field_name="):
            return part.split("=", 1)[1]
    return metric


def _assignment_display_value(fields, value_key, description_key):
    value = fields.get(value_key)
    description = fields.get(description_key)
    if value and description:
        prefix = value + " - "
        if description.startswith(prefix):
            description = description[len(prefix):]
        if description != value:
            return f"{value} — {description}"
    return value or description or "לא צוין"


def _assignment_event_date(evidence):
    evidence = evidence or {}
    previous_dates = evidence.get("previous_date", [])
    detected_dates = evidence.get("detected_date", [])
    if previous_dates or detected_dates:
        previous = previous_dates[0] if previous_dates else None
        detected = detected_dates[-1] if detected_dates else None
        if previous and detected:
            return f"{previous} → {detected}"
        values = previous_dates or detected_dates
        return values[0] if len(values) == 1 else f"{values[0]}–{values[-1]}"

    date_ranges = []
    for label, first_key, last_key in (
        ("A", "assignment_a_first_seen", "assignment_a_last_seen"),
        ("B", "assignment_b_first_seen", "assignment_b_last_seen"),
    ):
        first = evidence.get(first_key, [])
        last = evidence.get(last_key, [])
        if first or last:
            start = first[0] if first else last[0]
            end = last[-1] if last else first[-1]
            date_ranges.append(f"{label}: {start}" if start == end else f"{label}: {start}–{end}")
    return "; ".join(date_ranges) or "לא צוין"


def _assignment_details(row):
    fields = _key_values(row.get("key", ""))
    finding_type = fields.get("finding_type") or fields.get("pattern_hint", "")
    labels = {
        "CHANGED_PRIMARY_MAPPING": "שינוי בשיוך הראשי",
        "MULTIPLE_SAME_DAY": "ריבוי שיוכים באותו יום",
        "UNDEFINED_ASSIGNMENT": "שיוך לא מוגדר",
        "PARALLEL_ASSIGNMENTS": "שיוכים במקביל",
        "A_BEFORE_B": "שיוך A קדם לשיוך B",
        "B_BEFORE_A": "שיוך B קדם לשיוך A",
        "MIXED_OVER_TIME": "שיוכים שונים לאורך התקופה",
    }
    summary_metric_labels = {
        "transition_events": "מספר אירועי המעבר",
        "entity_months": "מספר ישויות שהושפעו (נספר לכל חודש)",
        "peak_daily_mappings": "מספר השיוכים המרבי ביום",
    }
    metric = row.get("metric")
    if (
        not fields.get("source_key")
        and metric in summary_metric_labels
    ):
        transition_label = labels.get(finding_type, "בדיקת שיוכים")
        relationship = fields.get("relationship", "קבוצת שיוכים")
        selected_value = row.get("selected_value")
        reference_value = row.get("reference_value")
        if selected_value is None or reference_value is None:
            change_summary = "לא ניתן להשוות; חסר צילום באחת התקופות."
        else:
            change_summary = (
                f"{summary_metric_labels[metric]} השתנה מ־"
                f"{reference_value:,.0f} ל־{selected_value:,.0f}."
            )
        if metric == "peak_daily_mappings":
            what = "שיא ריבוי שיוכים"
            temporal_check = (
                "נמדד שיא מספר השיוכים באותו יום; יש לאמת מול נתוני המקור."
            )
        elif finding_type == "MULTIPLE_SAME_DAY":
            what = "סיכום ריבוי שיוכים באותו יום"
            temporal_check = (
                "הספירה מקובצת; יש לעיין ברשומות המקור כדי לאמת חפיפה."
            )
        else:
            what = "סיכום מעברים"
            temporal_check = (
                "הספירה מקובצת לפי סוג מעבר וקשר; אינה מציגה כל ישות בנפרד."
            )
        return {
            "מה נמצא?": what,
            "איפה / מזהה?": relationship,
            "קבוצת נתונים": transition_label,
            "מזהה ישות / מקט": "קבוצה מסוכמת",
            "שיוך קודם / A": "פירוט מלא בטבלת התוצאות",
            "שיוך חדש / B": "פירוט מלא בטבלת התוצאות",
            "סוג מעבר": transition_label,
            "מועד / טווח": _assignment_event_date(
                row.get("selected_evidence")
            ),
            "אימות זמניות": temporal_check,
            "סיבת הממצא": change_summary,
            "מה לבדוק?": (
                "לפתוח את צילום q06 השמור ולבדוק את הישויות והרשומות "
                "המרכיבות את הסיכום."
            ),
        }
    entity_id = fields.get("source_key") or fields.get("entity_id") or "לא צוין"
    previous = _assignment_display_value(fields, "from_value", "from_description")
    current = _assignment_display_value(fields, "to_value", "to_description")
    if previous == "לא צוין":
        previous = _assignment_display_value(
            fields, "assignment_a_id", "assignment_a_name"
        )
    if current == "לא צוין":
        current = _assignment_display_value(
            fields, "assignment_b_id", "assignment_b_name"
        )
    transition_label = labels.get(finding_type, "בדיקת שיוכים")
    evidence = row.get("selected_evidence") or {}
    mapping_counts = [
        _number(value) for value in evidence.get("mappings_on_day", [])
    ]
    max_mappings = max(
        (value for value in mapping_counts if value is not None),
        default=None,
    )
    if finding_type == "MULTIPLE_SAME_DAY":
        temporal_check = (
            f"ריבוי במקביל באותו יום ({max_mappings:.0f} שיוכים)"
            if max_mappings is not None
            else "ריבוי במקביל באותו יום"
        )
    elif finding_type == "CHANGED_PRIMARY_MAPPING":
        temporal_check = (
            "שינוי בין תצפיות; כמה שיוכים נצפו באותו יום. "
            "יש לבדוק חפיפה מול המקור."
            if max_mappings is not None and max_mappings > 1
            else "שינוי בין תצפיות; אין בשאילתה תאריכי תוקף, "
            "ולכן אין בכך הוכחה שאין חפיפה."
        )
    else:
        temporal_check = (
            f"{transition_label}; חפיפה/רצף דורשים אימות מול המקור."
        )
    if finding_type == "CHANGED_PRIMARY_MAPPING":
        what = "שינוי שיוך"
        reason = (
            f"מזהה {entity_id} עבר מ־{previous} ל־{current}. "
            f"עמודות המקור: {_source_column_label(row)}."
        )
        action = "לאמת את השיוך הקודם והחדש מול מקור הנתונים ולבדוק אילו רשומות הושפעו."
    elif finding_type == "MULTIPLE_SAME_DAY":
        what = "ריבוי שיוכים באותו יום"
        reason = (
            f"למזהה {entity_id} נמצאו כמה ערכי שיוך באותו יום; "
            f"הערך בשורה זו הוא {current}."
        )
        action = "לבדוק אם השיוכים התקיימו במקביל או שמדובר בשינוי מקור/גרסה."
    else:
        entity_type = fields.get("entity_type", "ישות")
        assignment_type = fields.get("assignment_type", "שיוך")
        count = fields.get("distinct_assignments", "יותר מאחד")
        what = "יותר משיוך אחד"
        reason = (
            f"ל{entity_type} {entity_id} נמצאו {count} ערכי {assignment_type}: "
            f"A={previous}; B={current}. דפוס: {transition_label}."
        )
        action = "לבדוק את ערכי השיוך, תאריכי התוקף והאם נוצרה חפיפה לא צפויה."
    return {
        "מה נמצא?": what,
        "איפה / מזהה?": fields.get("relationship")
        or fields.get("assignment_type")
        or fields.get("entity_type", "בדיקת שיוכים"),
        "קבוצת נתונים": " | ".join(
            value for value in (
                fields.get("entity_type"), fields.get("assignment_type"),
                transition_label,
            ) if value
        ),
        "מזהה ישות / מקט": entity_id,
        "שיוך קודם / A": previous,
        "שיוך חדש / B": current,
        "סוג מעבר": transition_label,
        "מועד / טווח": _assignment_event_date(row.get("selected_evidence")),
        "אימות זמניות": temporal_check,
        "סיבת הממצא": reason,
        "מה לבדוק?": action,
    }


def _finding_reason(row):
    if "_q06_" in row.get("table", ""):
        return _assignment_details(row)["סיבת הממצא"]
    return row["למה"]


def _finding_action(row):
    if "_q06_" in row.get("table", ""):
        return _assignment_details(row)["מה לבדוק?"]
    return row["פעולה"]


def _finding_label(row):
    source_column = _source_column_label(row)
    metric = str(row["metric"])
    return source_column if source_column == metric else f"{source_column} / {metric}"


def _finding_rows(rows, *, progress=None, progress_label=""):
    output = []
    duplicate_details_present = any(
        row["metric"] == "duplicate_key_copies" for row in rows
    )
    total_rows = len(rows)
    for row_number, row in enumerate(rows, 1):
        current_value = row.get("selected_value")
        assignment = (
            _assignment_details(row)
            if "_q06_" in row.get("table", "") else None
        )
        coverage_state = None
        if row["metric"] == "coverage_entity_present":
            selected, reference = current_value, row.get("reference_value")
            if selected is None or reference is None:
                coverage_state = "לא נבדק"
            elif selected > reference:
                coverage_state = "נוסף בתקופה הנבחרת"
            elif selected < reference:
                coverage_state = "נעלם בתקופה הנבחרת"
            else:
                coverage_state = "נמצא בשתי התקופות"
        coverage_summary = "לא חל — מדד מסכם"
        if "_q05_" in row["table"] and row["metric"] != "coverage_entity_present":
            source = _source_id_for_row(row)
            if (
                source in COVERAGE_ENTITY_SOURCE_COLUMNS
                and row["metric"] in COVERAGE_ENTITY_SOURCE_COLUMNS[source]
            ):
                statuses = set()
                for side in ("selected", "reference"):
                    statuses.update(
                        (row.get(f"{side}_evidence") or {}).get(
                            "entity_list_status", []
                        )
                    )
                coverage_summary = (
                    "מזהי הישות מופיעים בשורות המפורטות בגיליון"
                    if statuses == {"available"}
                    else "צילום ישן: מזהים לא נשמרו; יש להריץ q05 מחדש"
                )
            elif row["metric"] in {"active_cards", "estimated_trips"}:
                coverage_summary = (
                    "מוצגת ספירה בלבד; מזהי נוסעים/נסיעות לא נכללים בפירוט"
                )
        duplicate_state = None
        if row["metric"] == "duplicate_key_copies":
            selected, reference = current_value, row.get("reference_value")
            if selected is None or reference is None:
                duplicate_state = "לא נבדק"
            elif selected > 0 and reference == 0:
                duplicate_state = "מפתח כפול חדש בתקופה הנבחרת"
            elif selected == 0 and reference > 0:
                duplicate_state = "המפתח אינו כפול בתקופה הנבחרת"
            elif selected > 0 and reference > 0:
                duplicate_state = (
                    "מפתח כפול בשתי התקופות"
                    if selected == reference
                    else "מפתח כפול בשתיהן; מספר העותקים השתנה"
                )
            else:
                duplicate_state = "לא נמצא כמפתח כפול"
        duplicate_summary = ""
        if "_q07_" in row["table"]:
            key_statuses = set()
            for side in ("selected", "reference"):
                key_statuses.update(
                    (row.get(f"{side}_evidence") or {}).get(
                        "key_detail_status", []
                    )
                )
            if duplicate_details_present:
                duplicate_summary = "מפתחות כפולים מפורטים בשורות נפרדות"
            elif "summary_only" in key_statuses:
                duplicate_summary = (
                    "פרטי המפתחות לא הועתקו לדוח; הם נשארו בטבלת התוצאות"
                )
            elif row["metric"] == "duplicated_keys" and (current_value or 0) > 0:
                duplicate_summary = (
                    "מפתחות לא נשמרו בכל הצילום; יש להריץ q07 מחדש"
                )
            elif row["metric"] == "duplicated_keys":
                duplicate_summary = (
                    "לא נמצאו מפתחות כפולים"
                    if "available" in key_statuses
                    else "הצילום מכיל ספירה בלבד; יש להריץ q07 מחדש"
                )
            else:
                duplicate_summary = "מדד סיכום; המפתח מופיע בשורות הכפולות"
        comparisons = row.get("comparison_values", [])
        differences = [item.get("difference") for item in comparisons]
        if assignment is not None:
            finding = assignment["מה נמצא?"]
        elif coverage_state and coverage_state != "נמצא בשתי התקופות":
            finding = coverage_state
        elif duplicate_state:
            finding = duplicate_state
        elif current_value is None:
            finding = "אין ערך לחודש הנבחר"
        elif not differences:
            finding = "אין נתוני השוואה"
        elif any(value is None for value in differences):
            finding = "השוואה חלקית"
        elif all(value == 0 for value in differences):
            finding = "ללא שינוי"
        elif all(value > 0 for value in differences):
            finding = "עלייה"
        elif all(value < 0 for value in differences):
            finding = "ירידה"
        else:
            finding = "שינוי מעורב"
        key_fields = _key_values(row.get("key", ""))
        group = (
            assignment["קבוצת נתונים"]
            if assignment is not None else key_fields.get("field_name", row["key"])
        )
        output_row = {
            "מקור מידע": row["מקור"],
            "סטטוס": row["חומרה"],
            "סוג בדיקה": _topic_for_row(row),
            "מה נמצא?": finding,
            "איפה / מזהה?": (
                assignment["איפה / מזהה?"]
                if assignment is not None else _display_key(row)
            ),
            "מתי?": row["חודש נבחר"],
            "שם המדד המקורי": row["metric"],
            "עמודות מקור ב־DB": _source_column_label(row),
            "קבוצת נתונים": group,
            "ערך נוכחי": (
                current_value if current_value is not None else "לא נבדק"
            ),
            "מצב ישות מול השוואה": (
                coverage_state if coverage_state is not None
                else coverage_summary
            ),
            "מפתח עסקי כפול / מצב": (
                duplicate_state or duplicate_summary
                if "_q07_" in row["table"] else "לא חל"
            ),
            "סיבת הממצא": (
                assignment["סיבת הממצא"]
                if assignment is not None else row["למה"]
            ),
            "מה לבדוק?": (
                assignment["מה לבדוק?"]
                if assignment is not None else row["פעולה"]
            ),
        }
        if assignment is not None:
            output_row.update({
                header: assignment[header]
                for header in ASSIGNMENT_DETAIL_HEADERS
            })
        for item in row.get("comparison_values", []):
            label = item["label"]
            output_row[f"{label} – ערך"] = (
                item["value"] if item["value"] is not None else "לא נבדק"
            )
            output_row[f"פער מול {label}"] = (
                item["difference"]
                if item["difference"] is not None else "לא נבדק"
            )
            output_row[f"שינוי מול {label} (%)"] = (
                item["change_pct"]
                if item["change_pct"] is not None else "לא נבדק"
            )
        output.append(output_row)
        if progress is not None and row_number % 50000 == 0:
            progress(
                f"{progress_label}: formatted {row_number:,}/{total_rows:,} detail rows"
            )
    return output


def _topic_report_rows(rows, topic):
    if topic == 4:
        return [
            row for row in rows
            if row["metric"] not in DUPLICATE_DERIVED_METRICS
        ]
    if topic == 5:
        summary = [
            row for row in rows
            if row["metric"] != "coverage_entity_present"
            or row.get("difference") not in (0, None)
            or row["חומרה"] in {"לא נבדק", "לא ידוע"}
        ]
        entity_rows = [
            row for row in summary
            if row["metric"] == "coverage_entity_present"
        ]
        if len(entity_rows) <= COVERAGE_DETAIL_ROW_CAP:
            return summary
        retained = heapq.nsmallest(
            COVERAGE_DETAIL_ROW_CAP, entity_rows, key=_finding_priority
        )
        return [
            row for row in summary
            if row["metric"] != "coverage_entity_present"
        ] + retained
    if topic == 6:
        changed = (
            row for row in rows
            if row["חומרה"] != "תקין" or row.get("difference") not in (0, None)
        )
        return heapq.nsmallest(
            ASSIGNMENT_DETAIL_ROW_CAP, changed, key=_finding_priority
        )
    return rows


def _topic_report_row_count(rows, topic):
    if topic == 4:
        return sum(row["metric"] not in DUPLICATE_DERIVED_METRICS for row in rows)
    if topic == 5:
        return sum(
            row["metric"] != "coverage_entity_present"
            or row.get("difference") not in (0, None)
            or row["חומרה"] in {"לא נבדק", "לא ידוע"}
            for row in rows
        )
    if topic == 6:
        return sum(
            row["חומרה"] != "תקין"
            or row.get("difference") not in (0, None)
            for row in rows
        )
    return len(rows)


def _coverage_detail_row_count(rows):
    return sum(
        row["metric"] == "coverage_entity_present"
        and (
            row.get("difference") not in (0, None)
            or row["חומרה"] in {"לא נבדק", "לא ידוע"}
        )
        for row in rows
    )


def _assignment_detail_notice(source, shown, total):
    source_label = "כל המקורות" if source is None else SOURCES[source][1]
    return {
        "מקור מידע": source_label,
        "סטטוס": "פירוט מוגבל",
        "סוג בדיקה": TOPICS[6][1],
        "מה נמצא?": f"מוצגים {shown:,} מתוך {total:,} פרטי שיוך.",
        "איפה / מזהה?": "גיליון פרטי השיוכים",
        "שם המדד המקורי": "q06_assignments",
        "סיבת הממצא": (
            "הגיליון מציג את הממצאים החשובים ביותר כדי לשמור על קובץ "
            "קל ומהיר. התוצאות המלאות נשארו שמורות בטבלת התוצאות."
        ),
        "מה לבדוק?": (
            "לעיון בכל הנתונים, יש לקרוא את צילום q06 המלא מטבלת התוצאות."
        ),
    }


def _coverage_detail_notice(source, shown, total):
    source_label = "כל המקורות" if source is None else SOURCES[source][1]
    return {
        "מקור מידע": source_label,
        "סטטוס": "פירוט מוגבל",
        "סוג בדיקה": TOPICS[5][1],
        "מה נמצא?": f"מוצגים {shown:,} מתוך {total:,} פרטי כיסוי שהשתנו.",
        "איפה / מזהה?": "גיליון כיסוי ורציפות",
        "שם המדד המקורי": "coverage_entity_present",
        "עמודות מקור ב־DB": "entity_type & entity_id",
        "קבוצת נתונים": "ישויות פעילות",
        "ערך נוכחי": "נבחרו הפרטים החשובים ביותר",
        "סיבת הממצא": (
            "הגבלת פירוט מונעת גיליון ענק; כל התוצאות נשארו שמורות "
            "בטבלת q05."
        ),
        "מה לבדוק?": (
            "לכל הפרטים, יש לקרוא את צילום q05 המלא מטבלת התוצאות."
        ),
    }


def _assignment_summary_notice(source):
    source_label = "כל המקורות" if source is None else SOURCES[source][1]
    return {
        "מקור מידע": source_label,
        "סטטוס": "סיכום מקובץ",
        "סוג בדיקה": TOPICS[6][1],
        "מה נמצא?": (
            "נתוני q06 קובצו ב־Redshift לפי סוג מעבר וקשר; הדוח מציג מדדים "
            "מצרפיים בלבד. בסיכום של כמה חודשים, ישויות נספרות לכל חודש "
            "ושיא השיוכים הוא המקסימום."
        ),
        "איפה / מזהה?": "צילום q06 המלא בטבלת התוצאות",
        "מתי?": "",
        "שם המדד המקורי": "q06_summary",
        "עמודות מקור ב־DB": "relationship & finding_type",
        "קבוצת נתונים": "סיכום מעברים ושיוכים",
        "ערך נוכחי": "פירוט מלא נשאר שמור בטבלת התוצאות",
        "מזהה ישות / מקט": "קבוצה מסוכמת",
        "שיוך קודם / A": "פירוט מלא בטבלת התוצאות",
        "שיוך חדש / B": "פירוט מלא בטבלת התוצאות",
        "סוג מעבר": "סיכום",
        "מועד / טווח": "",
        "אימות זמניות": "יש לאמת פרטים מול צילום q06 המלא.",
        "סיבת הממצא": (
            "הקיבוץ מצמצם מיליוני שורות למספר קטן של קבוצות; הוא אינו "
            "מחליף עיון בפרטי ישות בודדת."
        ),
        "מה לבדוק?": (
            "לעיון בפרטי מעבר ספציפי, יש לקרוא את צילום q06 המלא מטבלת התוצאות."
        ),
    }


def _empty_detail_row(
    selected_period, message=None, status="לא נבדק", comparison_periods=None,
    *, topic=None,
):
    row = {
        "מקור מידע": "בדיקת נתונים",
        "סטטוס": status,
        "סוג בדיקה": TOPICS[topic][1] if topic in TOPICS else "בדיקת נתונים",
        "מה נמצא?": message or "אין תוצאות שמורות לבדיקה בתקופה שנבחרה.",
        "איפה / מזהה?": "כלל הנתונים",
        "מתי?": _period_label(selected_period),
        "שם המדד המקורי": "",
        "עמודות מקור ב־DB": "",
        "קבוצת נתונים": "",
        "ערך נוכחי": "לא נבדק",
        "סיבת הממצא": message or "אין תוצאות שמורות לבדיקה בתקופה שנבחרה.",
        "מה לבדוק?": "",
    }
    if topic == 6:
        assignment_status = "לא נכלל" if status == "לא נכלל" else "לא נבדק"
        row.update({
            "מזהה ישות / מקט": assignment_status,
            "שיוך קודם / A": assignment_status,
            "שיוך חדש / B": assignment_status,
            "סוג מעבר": assignment_status,
            "מועד / טווח": assignment_status,
            "אימות זמניות": assignment_status,
        })
        if status == "תקין":
            row["ערך נוכחי"] = "ללא שינוי"
    if topic == 5:
        row["מצב ישות מול השוואה"] = "לא נבדק"
    if topic == 7:
        row["מפתח עסקי כפול / מצב"] = "לא נבדק — יש להשלים טעינת q07"
    for comparison in comparison_periods or []:
        label = comparison["label"]
        row[f"{label} – ערך"] = "לא נבדק"
        row[f"פער מול {label}"] = "לא נבדק"
        row[f"שינוי מול {label} (%)"] = "לא נבדק"
    return row


def _q06_snapshots_were_checked(report, table):
    tables = set(table) if isinstance(table, (list, tuple, set)) else {table}
    statuses = [
        row.get("סטטוס")
        for row in report.get("audit", [])
        if row.get("table") in tables
        and row.get("תקופה") != "לא נכלל"
    ]
    return bool(statuses) and all(
        status == "זמין" or str(status).startswith("תוצאה ריקה")
        for status in statuses
    )


def _empty_topic_message(report, topic, tables, selected_topics):
    if topic in report.get("skipped_topics", ()):
        return (
            "ההשוואה המפורטת של q06 דולגה כדי לקצר את זמן יצירת הדוח. "
            "נתוני q06 נשארו שמורים בטבלת התוצאות ולא נכללו בדוח הזה.",
            "דולג לחיסכון בזמן",
        )
    if (
        topic == 6
        and topic in report.get("summary_topics", ())
        and _q06_snapshots_were_checked(report, tables)
    ):
        return (
            "לא נמצאו שינויים במדדי הסיכום של המעברים והשיוכים. "
            "צילום q06 המלא נשאר שמור בטבלת התוצאות.",
            "תקין",
        )
    message = (
        "הבדיקה לא נבחרה בדוח זה."
        if topic not in selected_topics else None
    )
    status = "לא נכלל" if topic not in selected_topics else "לא נבדק"
    if topic == 6 and topic in selected_topics and _q06_snapshots_were_checked(
        report, tables
    ):
        message = "לא נמצאו שינויים במדדי השיוך בין תקופות ההשוואה."
        status = "תקין"
    return message, status


def _audit_rows(rows):
    labels = {
        "מקור": "עולם תוכן",
        "table": "טבלת תוצאה",
        "תקופה": "סוג תקופה",
        "חודש": "חודש",
        "מתאריך": "מתאריך",
        "עד תאריך": "עד תאריך",
        "סטטוס": "סטטוס",
    }
    periods = {"selected": "נבחרת", "reference": "השוואה",
               "previous_month": "חודש קודם", "previous_year": "שנה קודמת"}
    return [
        {
            labels.get(key, key): periods.get(value, value)
            if key == "תקופה" else value
            for key, value in row.items()
        }
        for row in rows
    ]


def _cross_world_rows(rows):
    labels = {
        "period": "סוג תקופה", "month": "חודש", "metric": "מדד באנגלית",
        "metric_label": "מדד",
        "source_a_label": "עולם א׳", "source_a_date_basis": "בסיס תאריך א׳",
        "source_a_source_columns": "עמודות מקור א׳",
        "source_a_measure_basis": "בסיס מדידה א׳", "source_a_value": "ערך א׳",
        "source_b_label": "עולם ב׳", "source_b_date_basis": "בסיס תאריך ב׳",
        "source_b_source_columns": "עמודות מקור ב׳",
        "source_b_measure_basis": "בסיס מדידה ב׳", "source_b_value": "ערך ב׳",
        "difference_b_minus_a": "הפרש (ב׳ פחות א׳)",
        "change_pct_vs_a": "שינוי מול א׳ (%)", "status": "סטטוס",
        "interpretation": "הערת פירוש", "next_action": "מה לבדוק",
    }
    periods = {"selected": "נבחרת", "reference": "השוואה"}
    return [
        {
            labels.get(key, key): periods.get(value, value)
            if key == "period" else value
            for key, value in row.items()
            if key not in {"source_a", "source_b"}
        }
        for row in rows
    ]


def _export_source_report(report, source, output_path, *, progress=None):
    prefix = SOURCES[source][0] + "_"
    source_rows = [row for row in report["rows"] if row["table"].startswith(prefix)]
    selected_topics = {
        topic for selected_source, topic in report["selections"]
        if selected_source == source
    }
    workbook = _load_report_template(source, report)
    _populate_template_sheet(
        workbook[TEMPLATE_SHEETS[0]],
        _summary_rows(report, source_rows, [source]),
        SUMMARY_HEADERS,
    )
    _notify_progress(progress, "Built worksheet 1/8: executive summary")
    for topic, (code, label) in TOPICS.items():
        table = table_name(source, topic)
        rows = [row for row in source_rows if row["table"] == table]
        if topic == 1:
            detail_rows, detail_headers = _profile_sheet_rows(
                report, source_rows, selected_topics, source=source
            )
        elif topic == 7:
            _populate_cross_world_sheet(
                workbook[TEMPLATE_SHEETS[topic]], report
            )
            _notify_progress(progress, "Built worksheet 8/8: Compare Sources")
            continue
        else:
            total_topic_rows = _topic_report_row_count(rows, topic)
            total_coverage_rows = (
                _coverage_detail_row_count(rows) if topic == 5 else 0
            )
            rows = _topic_report_rows(rows, topic)
            shown_coverage_rows = (
                _coverage_detail_row_count(rows) if topic == 5 else 0
            )
            detail_rows = _finding_rows(
                rows, progress=progress,
                progress_label=f"Worksheet {topic + 1}/8",
            )
            detail_headers = _detail_headers(report, topic)
            if topic == 6 and total_topic_rows > len(rows):
                detail_rows.append(
                    _assignment_detail_notice(source, len(rows), total_topic_rows)
                )
            if topic == 5 and total_coverage_rows > shown_coverage_rows:
                detail_rows.append(
                    _coverage_detail_notice(
                        source, shown_coverage_rows, total_coverage_rows
                    )
                )
        if not detail_rows:
            message, status = _empty_topic_message(
                report, topic, table, selected_topics
            )
            detail_rows = [_empty_detail_row(
                report["selected_period"],
                message,
                status,
                report.get("comparison_periods", []),
                topic=topic,
            )]
        if topic == 6 and topic in report.get("summary_topics", ()):
            detail_rows.append(_assignment_summary_notice(source))
        _populate_template_sheet(
            workbook[TEMPLATE_SHEETS[topic]],
            detail_rows,
            detail_headers,
        )
        _notify_progress(
            progress, f"Built worksheet {topic + 1}/8: {label}"
        )
    _set_generation_time(workbook, report)
    _notify_progress(progress, "Saving and verifying the Excel workbook")
    saved_path = _save_verified_workbook(workbook, output_path)
    _notify_progress(progress, f"Verified Excel file: {saved_path}")
    return saved_path


def export_reports(report, output_mode="both", *, progress=None):
    """Export reports as a combined workbook, per-source workbooks, or both."""
    if output_mode not in {"both", "combined", "per_source"}:
        raise ValueError(
            "output_mode must be 'both', 'combined' or 'per_source'."
        )
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    selected = report["selected_period"]
    token = uuid.uuid4().hex[:8]
    paths = []
    source_ids = list(dict.fromkeys(source for source, _ in report["selections"]))
    prefix = "DEMO_SYNTHETIC_" if report.get("synthetic_demo") else ""
    if output_mode in {"both", "per_source"}:
        for source in source_ids:
            source_key = SOURCES[source][0]
            path = REPORTS_DIR / (
                f"{prefix}Quality_Report_{source_key}_{selected[0]}_{token}.xlsx"
            )
            paths.append(
                _export_source_report(report, source, path, progress=progress)
            )
    if output_mode == "combined" or (
        output_mode == "both" and len(source_ids) > 1
    ):
        summary_path = REPORTS_DIR / f"{prefix}Quality_Report_Combined_{selected[0]}_{token}.xlsx"
        paths.append(export_report(report, summary_path, progress=progress))
    return paths
