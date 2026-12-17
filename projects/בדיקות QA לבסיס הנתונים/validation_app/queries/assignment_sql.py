"""Shared SQL for focused, month-scoped assignment transition checks."""


def build_assignment_query(
    date_from, date_to, source_view, date_column, mappings, extra_filter=None
):
    filter_clause = f"\n      AND {extra_filter}" if extra_filter else ""
    return f"""\
-- בדיקת שינויי שיוך משמעותיים בלבד
WITH params AS (
    SELECT DATE '{date_from}' AS date_from, DATE '{date_to}' AS date_to
),
source_data AS (
    SELECT v.*
    FROM {source_view} v
    CROSS JOIN params p
    WHERE v.{date_column} >= p.date_from
      AND v.{date_column} < p.date_to
      {filter_clause}
),
mappings AS (
    {mappings}
),
daily_ranked AS (
    SELECT m.*,
           ROW_NUMBER() OVER (
               PARTITION BY activity_date, relationship, source_key
               ORDER BY records DESC, target_key
           ) AS rank_in_day,
           COUNT(*) OVER (
               PARTITION BY activity_date, relationship, source_key
           ) AS mappings_on_day
    FROM mappings m
),
daily_primary AS (
    SELECT activity_date, relationship, source_key, target_key,
           target_description, records, mappings_on_day
    FROM daily_ranked
    WHERE rank_in_day = 1
),
with_previous AS (
    SELECT d.*,
           LAG(activity_date) OVER (
               PARTITION BY DATE_TRUNC('month', activity_date), relationship, source_key
               ORDER BY activity_date
           ) AS previous_date,
           LAG(target_key) OVER (
               PARTITION BY DATE_TRUNC('month', activity_date), relationship, source_key
               ORDER BY activity_date
           ) AS previous_target_key,
           LAG(target_description) OVER (
               PARTITION BY DATE_TRUNC('month', activity_date), relationship, source_key
               ORDER BY activity_date
           ) AS previous_target_description
    FROM daily_primary d
),
changes AS (
    SELECT activity_date, relationship, source_key,
           'CHANGED_PRIMARY_MAPPING'::VARCHAR(40) AS finding_type,
           previous_date, previous_target_key AS from_value,
           previous_target_description AS from_description,
           target_key AS to_value, target_description AS to_description,
           records AS records_for_target, mappings_on_day
    FROM with_previous
    WHERE previous_date IS NOT NULL
      AND previous_target_key <> target_key
    UNION ALL
    SELECT m.activity_date, m.relationship, m.source_key,
           'MULTIPLE_SAME_DAY'::VARCHAR(40) AS finding_type,
           CAST(NULL AS DATE) AS previous_date,
           CAST(NULL AS VARCHAR(120)) AS from_value,
           CAST(NULL AS VARCHAR(300)) AS from_description,
           m.target_key AS to_value, m.target_description AS to_description,
           m.records AS records_for_target, d.mappings_on_day
    FROM mappings m
    JOIN daily_primary d
      ON m.activity_date = d.activity_date
     AND m.relationship = d.relationship
     AND m.source_key = d.source_key
    WHERE d.mappings_on_day > 1
)
SELECT EXTRACT(YEAR FROM activity_date)::INT AS year,
       EXTRACT(MONTH FROM activity_date)::INT AS month,
       activity_date AS detected_date, relationship, source_key, finding_type,
       previous_date, from_value, from_description, to_value, to_description,
       records_for_target, mappings_on_day
FROM changes
ORDER BY detected_date, relationship, source_key, finding_type, records_for_target DESC
"""
