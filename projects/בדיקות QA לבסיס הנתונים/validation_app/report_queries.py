"""Read-only report queries over the saved results in dwh_ds.validation_db.

The active ``READERS`` registry contains 28 functions. Each selects the latest
run (exact period snapshot) of one saved table. Dates are bound as :period_start/:period_end;
there is no dynamic table name, no fallback to another period and no writing.
"""

import math

import pandas as pd

from validation_app.catalog import table_name
from validation_app.periods import validate_period
from validation_tools.connection import sql_text


def _read_snapshot(engine, sql, start_date, end_date):
    start_date, end_date = validate_period(start_date, end_date)
    return pd.read_sql(
        sql_text(sql),
        engine,
        params={"period_start": start_date, "period_end": end_date},
    )


def summarize_q06_snapshot(engine, source, start_date, end_date):
    """Aggregate saved assignment transitions in Redshift before returning rows."""
    start_date, end_date = validate_period(start_date, end_date)
    table = table_name(source, 6)
    sql = f"""
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.{table}
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.relationship,
       r.finding_type,
       MIN(r.previous_date) AS previous_date,
       MAX(r.detected_date) AS detected_date,
       MAX(r.mappings_on_day) AS peak_daily_mappings,
       COUNT(*) AS transition_events,
       COUNT(DISTINCT r.source_key) AS entity_months
FROM dwh_ds.validation_db.{table} AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
GROUP BY r.relationship, r.finding_type
"""
    return pd.read_sql(
        sql_text(sql),
        engine,
        params={"period_start": start_date, "period_end": end_date},
    )


def summarize_q07_snapshot(engine, source, start_date, end_date):
    """Return validated duplicate totals without transferring every business key."""
    start_date, end_date = validate_period(start_date, end_date)
    table = table_name(source, 7)
    sql = f"""
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.{table}
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
),
q07_rows AS (
    SELECT r.year, r.month, r.business_keys, r.eligible_records,
           r.duplicated_keys, r.excess_records, r.max_copies_per_key,
           r.pct_excess_records, r.row_type, r.copies
    FROM dwh_ds.validation_db.{table} AS r
    JOIN latest_run AS l
      ON r."_validation_run_id" = l."_validation_run_id"
    WHERE r."_validation_period_start" = :period_start
      AND r."_validation_period_end" = :period_end
)
SELECT SUM(CASE WHEN row_type = 'SUMMARY' THEN 1 ELSE 0 END) AS summary_rows,
       MAX(CASE WHEN row_type = 'SUMMARY' THEN year END) AS year,
       MAX(CASE WHEN row_type = 'SUMMARY' THEN month END) AS month,
       MAX(CASE WHEN row_type = 'SUMMARY' THEN business_keys END) AS business_keys,
       MAX(CASE WHEN row_type = 'SUMMARY' THEN eligible_records END) AS eligible_records,
       MAX(CASE WHEN row_type = 'SUMMARY' THEN duplicated_keys END) AS duplicated_keys,
       MAX(CASE WHEN row_type = 'SUMMARY' THEN excess_records END) AS excess_records,
       MAX(CASE WHEN row_type = 'SUMMARY' THEN max_copies_per_key END) AS max_copies_per_key,
       MAX(CASE WHEN row_type = 'SUMMARY' THEN pct_excess_records END) AS pct_excess_records,
       COUNT(CASE WHEN row_type = 'DUPLICATE_KEY' THEN 1 END) AS detail_key_count,
       COALESCE(SUM(
           CASE WHEN row_type = 'DUPLICATE_KEY' AND copies >= 2
                THEN copies - 1 ELSE 0 END
       ), 0) AS detail_excess_records,
       MAX(CASE WHEN row_type = 'DUPLICATE_KEY' THEN copies END) AS detail_max_copies,
       SUM(
           CASE WHEN row_type = 'DUPLICATE_KEY'
                     AND (copies IS NULL OR copies < 2)
                THEN 1 ELSE 0 END
       ) AS invalid_detail_rows
FROM q07_rows
"""
    results = pd.read_sql(
        sql_text(sql),
        engine,
        params={"period_start": start_date, "period_end": end_date},
    )
    if results.empty:
        raise ValueError("q07 snapshot validation returned no result.")
    row = results.iloc[0]

    def integer(name):
        value = row.get(name)
        return None if pd.isna(value) else int(value)

    summary_rows = integer("summary_rows")
    business_keys = integer("business_keys")
    eligible_records = integer("eligible_records")
    duplicated_keys = integer("duplicated_keys")
    excess_records = integer("excess_records")
    max_copies = integer("max_copies_per_key")
    detail_key_count = integer("detail_key_count")
    detail_excess = integer("detail_excess_records")
    detail_max_copies = integer("detail_max_copies")
    invalid_detail_rows = integer("invalid_detail_rows")
    pct_excess = row.get("pct_excess_records")
    pct_excess = None if pd.isna(pct_excess) else float(pct_excess)

    errors = []
    if summary_rows != 1:
        errors.append(f"expected 1 summary row, found {summary_rows}")
    required_counts = (
        business_keys, eligible_records, duplicated_keys, excess_records,
        detail_key_count, detail_excess, invalid_detail_rows,
    )
    if any(value is None for value in required_counts):
        errors.append("one or more duplicate counts are missing")
    else:
        if (
            not 0 <= duplicated_keys <= business_keys <= eligible_records
            or bool(eligible_records) != bool(business_keys)
        ):
            errors.append("business/eligible/duplicate counts are inconsistent")
        if excess_records < duplicated_keys:
            errors.append("excess records are fewer than duplicate keys")
        if detail_key_count != duplicated_keys:
            errors.append("detail key count does not match the summary")
        if detail_excess != excess_records:
            errors.append("detail excess count does not match the summary")
        if invalid_detail_rows:
            errors.append("a duplicate-key detail has fewer than two copies")
    if duplicated_keys:
        if max_copies is None or max_copies < 2 or detail_max_copies != max_copies:
            errors.append("maximum copies does not match duplicate details")
    elif business_keys and max_copies != 1:
        errors.append("a duplicate-free summary must have a maximum of one copy")
    elif detail_max_copies is not None:
        errors.append("duplicate details exist although the summary says none")

    if eligible_records:
        expected_pct = round(100 * excess_records / eligible_records, 2)
        if pct_excess is None or not math.isclose(
            pct_excess, expected_pct, rel_tol=0, abs_tol=0.01
        ):
            errors.append("excess percentage does not match the summary counts")
    elif pct_excess is not None:
        errors.append("percentage must be empty when no records are eligible")

    if errors:
        raise ValueError("q07 snapshot failed consistency checks: " + "; ".join(errors))

    return pd.DataFrame([{
        "year": row.get("year"),
        "month": row.get("month"),
        "business_keys": business_keys,
        "eligible_records": eligible_records,
        "duplicated_keys": duplicated_keys,
        "excess_records": excess_records,
        "max_copies_per_key": max_copies,
        "pct_excess_records": pct_excess,
        "row_type": "SUMMARY",
        "key_detail_status": "summary_only",
    }])


# Mislaka

def read_mislaka_q01_profile(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.mislaka_q01_profile
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.mislaka_q01_profile AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_mislaka_q02_categorical(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.mislaka_q02_categorical
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.mislaka_q02_categorical AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_mislaka_q03_numeric(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.mislaka_q03_numeric
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.mislaka_q03_numeric AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_mislaka_q04_anomalies_duplicates(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.mislaka_q04_anomalies_duplicates
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.mislaka_q04_anomalies_duplicates AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_mislaka_q05_coverage(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.mislaka_q05_coverage
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.mislaka_q05_coverage AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_mislaka_q06_assignments(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.mislaka_q06_assignments
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.year, r.month, r.detected_date, r.relationship, r.source_key,
       r.finding_type, r.previous_date, r.from_value, r.from_description,
       r.to_value, r.to_description, r.records_for_target, r.mappings_on_day
FROM dwh_ds.validation_db.mislaka_q06_assignments AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_mislaka_q07_duplicates(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.mislaka_q07_duplicates
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.mislaka_q07_duplicates AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


# Rishui Bitzua

def read_rishui_bitzua_q01_profile(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.rishui_bitzua_q01_profile
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.rishui_bitzua_q01_profile AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_rishui_bitzua_q02_categorical(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.rishui_bitzua_q02_categorical
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.rishui_bitzua_q02_categorical AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_rishui_bitzua_q03_numeric(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.rishui_bitzua_q03_numeric
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.rishui_bitzua_q03_numeric AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_rishui_bitzua_q04_anomalies_duplicates(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.rishui_bitzua_q04_anomalies_duplicates
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.rishui_bitzua_q04_anomalies_duplicates AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_rishui_bitzua_q05_coverage(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.rishui_bitzua_q05_coverage
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.rishui_bitzua_q05_coverage AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_rishui_bitzua_q06_assignments(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.rishui_bitzua_q06_assignments
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.year, r.month, r.detected_date, r.relationship, r.source_key,
       r.finding_type, r.previous_date, r.from_value, r.from_description,
       r.to_value, r.to_description, r.records_for_target, r.mappings_on_day
FROM dwh_ds.validation_db.rishui_bitzua_q06_assignments AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_rishui_bitzua_q07_duplicates(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.rishui_bitzua_q07_duplicates
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.rishui_bitzua_q07_duplicates AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


# VM Stations

def read_vm_stations_q01_profile(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.vm_stations_q01_profile
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.vm_stations_q01_profile AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_vm_stations_q02_categorical(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.vm_stations_q02_categorical
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.vm_stations_q02_categorical AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_vm_stations_q03_numeric(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.vm_stations_q03_numeric
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.vm_stations_q03_numeric AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_vm_stations_q04_anomalies_duplicates(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.vm_stations_q04_anomalies_duplicates
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.vm_stations_q04_anomalies_duplicates AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_vm_stations_q05_coverage(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.vm_stations_q05_coverage
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.vm_stations_q05_coverage AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_vm_stations_q06_assignments(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.vm_stations_q06_assignments
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.year, r.month, r.detected_date, r.relationship, r.source_key,
       r.finding_type, r.previous_date, r.from_value, r.from_description,
       r.to_value, r.to_description, r.records_for_target, r.mappings_on_day
FROM dwh_ds.validation_db.vm_stations_q06_assignments AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_vm_stations_q07_duplicates(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.vm_stations_q07_duplicates
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.vm_stations_q07_duplicates AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


# Mislaka Station Report

def read_pc_trip_station_q01_profile(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.pc_trip_station_q01_profile
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.pc_trip_station_q01_profile AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_pc_trip_station_q02_categorical(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.pc_trip_station_q02_categorical
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.pc_trip_station_q02_categorical AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_pc_trip_station_q03_numeric(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.pc_trip_station_q03_numeric
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.pc_trip_station_q03_numeric AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_pc_trip_station_q04_anomalies_duplicates(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.pc_trip_station_q04_anomalies_duplicates
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.pc_trip_station_q04_anomalies_duplicates AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_pc_trip_station_q05_coverage(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.pc_trip_station_q05_coverage
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.pc_trip_station_q05_coverage AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_pc_trip_station_q06_assignments(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.pc_trip_station_q06_assignments
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.year, r.month, r.detected_date, r.relationship, r.source_key,
       r.finding_type, r.previous_date, r.from_value, r.from_description,
       r.to_value, r.to_description, r.records_for_target, r.mappings_on_day
FROM dwh_ds.validation_db.pc_trip_station_q06_assignments AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
"""
    return _read_snapshot(engine, sql, start_date, end_date)


def read_pc_trip_station_q07_duplicates(engine, start_date, end_date):
    sql = """
WITH latest_run AS (
    SELECT "_validation_run_id"
    FROM dwh_ds.validation_db.pc_trip_station_q07_duplicates
    WHERE "_validation_period_start" = :period_start
      AND "_validation_period_end" = :period_end
    GROUP BY "_validation_run_id"
    ORDER BY MAX("_validation_loaded_at_utc") DESC
    LIMIT 1
)
SELECT r.*
FROM dwh_ds.validation_db.pc_trip_station_q07_duplicates AS r
JOIN latest_run AS l
  ON r."_validation_run_id" = l."_validation_run_id"
WHERE r."_validation_period_start" = :period_start
  AND r."_validation_period_end" = :period_end
ORDER BY r."_validation_loaded_at_utc", r."_validation_run_id"
"""
    return _read_snapshot(engine, sql, start_date, end_date)


READERS = {
    (1, 1): read_mislaka_q01_profile,
    (1, 2): read_mislaka_q02_categorical,
    (1, 3): read_mislaka_q03_numeric,
    (1, 4): read_mislaka_q04_anomalies_duplicates,
    (1, 5): read_mislaka_q05_coverage,
    (1, 6): read_mislaka_q06_assignments,
    (1, 7): read_mislaka_q07_duplicates,
    (2, 1): read_rishui_bitzua_q01_profile,
    (2, 2): read_rishui_bitzua_q02_categorical,
    (2, 3): read_rishui_bitzua_q03_numeric,
    (2, 4): read_rishui_bitzua_q04_anomalies_duplicates,
    (2, 5): read_rishui_bitzua_q05_coverage,
    (2, 6): read_rishui_bitzua_q06_assignments,
    (2, 7): read_rishui_bitzua_q07_duplicates,
    (3, 1): read_vm_stations_q01_profile,
    (3, 2): read_vm_stations_q02_categorical,
    (3, 3): read_vm_stations_q03_numeric,
    (3, 4): read_vm_stations_q04_anomalies_duplicates,
    (3, 5): read_vm_stations_q05_coverage,
    (3, 6): read_vm_stations_q06_assignments,
    (3, 7): read_vm_stations_q07_duplicates,
    (4, 1): read_pc_trip_station_q01_profile,
    (4, 2): read_pc_trip_station_q02_categorical,
    (4, 3): read_pc_trip_station_q03_numeric,
    (4, 4): read_pc_trip_station_q04_anomalies_duplicates,
    (4, 5): read_pc_trip_station_q05_coverage,
    (4, 6): read_pc_trip_station_q06_assignments,
    (4, 7): read_pc_trip_station_q07_duplicates,
}


def read_table(engine, source, topic, period):
    """Read the latest exact-period snapshot of one (source, topic) table."""
    if (source, topic) not in READERS:
        raise ValueError("Unknown validation table")
    return READERS[source, topic](engine, period[0], period[1])
