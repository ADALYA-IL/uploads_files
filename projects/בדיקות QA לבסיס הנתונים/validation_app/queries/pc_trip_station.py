"""Raw read-only source SQL: Passenger Counts.

Each function holds one complete query. start_date and end_date are inclusive
(date or YYYY-MM-DD); the SQL receives the end as an exclusive next-day bound.
"""

from validation_app.periods import query_dates
from validation_app.queries.assignment_sql import build_assignment_query
from validation_app.queries import coverage_entity_cte
from validation_app.queries import numeric_stats_union


def _source_data_cte():
    return """source_data AS (
    SELECT v.*
    FROM dbo.va_get_pc_trip_station_detail v
    CROSS JOIN params p
    WHERE v.trip_start_date >= p.date_from
      AND v.trip_start_date < p.date_to
)"""


def query_01(start_date, end_date):
    """Passenger Counts query 1 (pc_trip_station_q01_profile) for an inclusive date range."""
    date_from, date_to = query_dates(start_date, end_date)
    return f"""\
-- שאילתה 1: פרופיל נתונים: ייחודיות ושלמות | ספירות נוסעים
-- =====================================================
-- מטרה: לבדוק לכל עמודה נבחרת כמה ערכים ייחודיים וכמה ערכים חסרים קיימים בכל חודש.
-- חישוב: COUNT(DISTINCT) אינו סופר NULL; ערך ריק בטקסט נספר כחסר.

WITH params AS
    (SELECT DATE '{date_from}' AS date_from, DATE '{date_to}' AS date_to),
     {_source_data_cte()},
     monthly AS
    (SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, COUNT(*) AS total_records, COUNT(DISTINCT agency_id) AS distinct_agency_id,
            SUM(CASE WHEN agency_id IS NULL THEN 1 ELSE 0
                END) AS missing_agency_id, COUNT(DISTINCT agency_name) AS distinct_agency_name,
            SUM(CASE WHEN (agency_name IS NULL
                           OR TRIM(agency_name)='') THEN 1 ELSE 0
                END) AS missing_agency_name, COUNT(DISTINCT cluster_id) AS distinct_cluster_id,
            SUM(CASE WHEN cluster_id IS NULL THEN 1 ELSE 0
                END) AS missing_cluster_id, COUNT(DISTINCT cluster_name) AS distinct_cluster_name,
            SUM(CASE WHEN (cluster_name IS NULL
                           OR TRIM(cluster_name)='') THEN 1 ELSE 0
                END) AS missing_cluster_name, COUNT(DISTINCT office_line_id) AS distinct_office_line_id,
            SUM(CASE WHEN office_line_id IS NULL THEN 1 ELSE 0
                END) AS missing_office_line_id, COUNT(DISTINCT direction) AS distinct_direction,
            SUM(CASE WHEN direction IS NULL THEN 1 ELSE 0
                END) AS missing_direction, COUNT(DISTINCT alternative) AS distinct_alternative,
            SUM(CASE WHEN (alternative IS NULL
                           OR TRIM(alternative)='') THEN 1 ELSE 0
                END) AS missing_alternative, COUNT(DISTINCT trip_id) AS distinct_trip_id,
            SUM(CASE WHEN trip_id IS NULL THEN 1 ELSE 0
                END) AS missing_trip_id, COUNT(DISTINCT trip_key) AS distinct_trip_key,
            SUM(CASE WHEN (trip_key IS NULL
                           OR TRIM(trip_key)='') THEN 1 ELSE 0
                END) AS missing_trip_key, COUNT(DISTINCT stop_code) AS distinct_stop_code,
            SUM(CASE WHEN stop_code IS NULL THEN 1 ELSE 0
                END) AS missing_stop_code, COUNT(DISTINCT stop_name) AS distinct_stop_name,
            SUM(CASE WHEN (stop_name IS NULL
                           OR TRIM(stop_name)='') THEN 1 ELSE 0
                END) AS missing_stop_name, COUNT(DISTINCT stop_sequence) AS distinct_stop_sequence,
            SUM(CASE WHEN stop_sequence IS NULL THEN 1 ELSE 0
                END) AS missing_stop_sequence, COUNT(DISTINCT license_plate) AS distinct_license_plate,
            SUM(CASE WHEN license_plate IS NULL THEN 1 ELSE 0
                END) AS missing_license_plate, COUNT(DISTINCT valid_trip) AS distinct_valid_trip,
            SUM(CASE WHEN valid_trip IS NULL THEN 1 ELSE 0
                END) AS missing_valid_trip, COUNT(DISTINCT stop_status_rb_cd) AS distinct_stop_status_rb_cd,
            SUM(CASE WHEN (stop_status_rb_cd IS NULL
                           OR TRIM(stop_status_rb_cd)='') THEN 1 ELSE 0
                END) AS missing_stop_status_rb_cd, COUNT(DISTINCT station_version) AS distinct_station_version,
            SUM(CASE WHEN station_version IS NULL THEN 1 ELSE 0
                END) AS missing_station_version, COUNT(DISTINCT route_id) AS distinct_route_id,
            SUM(CASE WHEN route_id IS NULL THEN 1 ELSE 0
                END) AS missing_route_id, COUNT(DISTINCT shape_id) AS distinct_shape_id,
            SUM(CASE WHEN shape_id IS NULL THEN 1 ELSE 0
                END) AS missing_shape_id, COUNT(DISTINCT lat) AS distinct_lat,
            SUM(CASE WHEN lat IS NULL THEN 1 ELSE 0
                END) AS missing_lat, COUNT(DISTINCT long) AS distinct_long,
            SUM(CASE WHEN long IS NULL THEN 1 ELSE 0
                END) AS missing_long, COUNT(DISTINCT open_door_datetime) AS distinct_open_door_datetime,
            SUM(CASE WHEN open_door_datetime IS NULL THEN 1 ELSE 0
                END) AS missing_open_door_datetime, COUNT(DISTINCT close_door_datetime) AS distinct_close_door_datetime,
            SUM(CASE WHEN close_door_datetime IS NULL THEN 1 ELSE 0
                END) AS missing_close_door_datetime, COUNT(DISTINCT passengers_up_sum) AS distinct_passengers_up_sum,
            SUM(CASE WHEN passengers_up_sum IS NULL THEN 1 ELSE 0
                END) AS missing_passengers_up_sum, COUNT(DISTINCT passengers_down_sum) AS distinct_passengers_down_sum,
            SUM(CASE WHEN passengers_down_sum IS NULL THEN 1 ELSE 0
                END) AS missing_passengers_down_sum, COUNT(DISTINCT passengers_continue) AS distinct_passengers_continue,
            SUM(CASE WHEN passengers_continue IS NULL THEN 1 ELSE 0
                END) AS missing_passengers_continue, COUNT(DISTINCT passengers_up_nipuach_sum) AS distinct_passengers_up_nipuach_sum,
            SUM(CASE WHEN passengers_up_nipuach_sum IS NULL THEN 1 ELSE 0
                END) AS missing_passengers_up_nipuach_sum, COUNT(DISTINCT passengers_down_nipuach_sum) AS distinct_passengers_down_nipuach_sum,
            SUM(CASE WHEN passengers_down_nipuach_sum IS NULL THEN 1 ELSE 0
                END) AS missing_passengers_down_nipuach_sum,
      SUM(CASE WHEN stop_key IS NULL OR TRIM(CAST(stop_key AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_stop_key,
      SUM(CASE WHEN route_short_name IS NULL THEN 1 ELSE 0 END) AS missing_route_short_name,
      SUM(CASE WHEN trip_start_date IS NULL THEN 1 ELSE 0 END) AS missing_trip_start_date,
      SUM(CASE WHEN trip_start_time IS NULL OR TRIM(CAST(trip_start_time AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_trip_start_time,
      SUM(CASE WHEN planned_trip_start_time IS NULL OR TRIM(CAST(planned_trip_start_time AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_planned_trip_start_time,
      SUM(CASE WHEN day_in_week IS NULL OR TRIM(CAST(day_in_week AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_day_in_week,
      SUM(CASE WHEN passenger_continue_nipuach IS NULL THEN 1 ELSE 0 END) AS missing_passengers_continue_nipuach
     FROM source_data
     GROUP BY 1)
SELECT EXTRACT(YEAR
               FROM month_start)::INT AS YEAR, EXTRACT(MONTH
                                                       FROM month_start)::INT AS MONTH, total_records, distinct_agency_id,
       missing_agency_id, distinct_agency_name, missing_agency_name, distinct_cluster_id, missing_cluster_id,
       distinct_cluster_name, missing_cluster_name, distinct_office_line_id, missing_office_line_id, distinct_direction,
       missing_direction, distinct_alternative, missing_alternative, distinct_trip_id, missing_trip_id, distinct_trip_key,
       missing_trip_key, distinct_stop_code, missing_stop_code, distinct_stop_name, missing_stop_name,
       distinct_stop_sequence, missing_stop_sequence, distinct_license_plate, missing_license_plate, distinct_valid_trip,
       missing_valid_trip, distinct_stop_status_rb_cd, missing_stop_status_rb_cd, distinct_station_version,
       missing_station_version, distinct_route_id, missing_route_id, distinct_shape_id, missing_shape_id, distinct_lat,
       missing_lat, distinct_long, missing_long, distinct_open_door_datetime, missing_open_door_datetime,
       distinct_close_door_datetime, missing_close_door_datetime, distinct_passengers_up_sum, missing_passengers_up_sum,
       distinct_passengers_down_sum, missing_passengers_down_sum, distinct_passengers_continue, missing_passengers_continue,
       distinct_passengers_up_nipuach_sum, missing_passengers_up_nipuach_sum, distinct_passengers_down_nipuach_sum,
       missing_passengers_down_nipuach_sum,
       missing_stop_key,
       missing_route_short_name,
       missing_trip_start_date,
       missing_trip_start_time,
       missing_planned_trip_start_time,
       missing_day_in_week,
       missing_passengers_continue_nipuach
FROM monthly
ORDER BY month_start;


"""


def query_02(start_date, end_date):
    """Passenger Counts query 2 (pc_trip_station_q02_categorical) for an inclusive date range."""
    date_from, date_to = query_dates(start_date, end_date)
    return f"""\
-- שאילתה 2: התפלגות עמודות קטגוריאליות | ספירות נוסעים
-- =====================================================
-- מטרה: להציג את הערכים עצמם בעמודות סטטוס וסוג ואת שכיחותם.
-- חישוב: אחוז הערך מתוך כלל הרשומות באותה עמודה ובאותו חודש.

WITH params AS
    (SELECT DATE '{date_from}' AS date_from, DATE '{date_to}' AS date_to),
     {_source_data_cte()},
     dist AS
    (SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'valid_trip'::VARCHAR(100) AS field_name,
            CASE WHEN valid_trip = 1 THEN 'valid'
                 WHEN valid_trip = 0 THEN 'invalid'
                 ELSE COALESCE(CAST(valid_trip AS VARCHAR(256)), '[NULL/EMPTY]')
            END AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'stop_status_rb_cd'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(stop_status_rb_cd AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'station_version'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(station_version AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'direction'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(direction AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'alternative'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(alternative AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'day_in_week'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(day_in_week AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3), totals AS
    (SELECT month_start,field_name,SUM(records) AS total_records
     FROM dist
     GROUP BY 1,2)
SELECT EXTRACT(YEAR
               FROM d.month_start)::INT AS YEAR, EXTRACT(MONTH
                                                         FROM d.month_start)::INT AS MONTH, d.field_name,d.field_value,d.records,
       ROUND(100.0*d.records/NULLIF(t.total_records, 0), 2) AS pct_records
FROM dist d
JOIN totals t ON d.month_start=t.month_start
AND d.field_name=t.field_name
ORDER BY YEAR,MONTH,d.field_name,d.records DESC;


"""


def query_03(start_date, end_date):
    """Passenger Counts query 3 (pc_trip_station_q03_numeric) for an inclusive date range."""
    date_from, date_to = query_dates(start_date, end_date)
    return f"""\
-- שאילתה 3: סטטיסטיקה לעמודות מספריות | ספירות נוסעים
-- =====================================================
-- מטרה: להבין את טווחי הערכים ואת התפלגות המדדים הכמותיים.
-- חישוב: מינימום, מקסימום, חציון, ממוצע וסטיית תקן מדגמית; NULL אינו משתתף.

WITH params AS
    (SELECT DATE '{date_from}' AS date_from, DATE '{date_to}' AS date_to),
     {_source_data_cte()},
     monthly_stats AS
    (SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'passengers_up_sum'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
            COUNT(passengers_up_sum) AS non_null_records, COUNT(*) - COUNT(passengers_up_sum) AS null_records,
            ROUND(MIN(CAST(passengers_up_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value, ROUND(MAX(CAST(passengers_up_sum AS DOUBLE PRECISION))::NUMERIC,
                                                                                                  3) AS max_value,
            ROUND(MEDIAN(CAST(passengers_up_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(passengers_up_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value, ROUND(AVG(CAST(passengers_up_sum AS DOUBLE PRECISION))::NUMERIC,
                                                                                                        3) AS avg_value,
            ROUND(STDDEV_SAMP(CAST(passengers_up_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'passengers_down_sum'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(passengers_down_sum) AS non_null_records, COUNT(*) - COUNT(passengers_down_sum) AS null_records,
                      ROUND(MIN(CAST(passengers_down_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(passengers_down_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(passengers_down_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(passengers_down_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(passengers_down_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(passengers_down_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'passengers_continue'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(passengers_continue) AS non_null_records, COUNT(*) - COUNT(passengers_continue) AS null_records,
                      ROUND(MIN(CAST(passengers_continue AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(passengers_continue AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(passengers_continue AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(passengers_continue AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(passengers_continue AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(passengers_continue AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'passengers_up_nipuach_sum'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(passengers_up_nipuach_sum) AS non_null_records, COUNT(*) - COUNT(passengers_up_nipuach_sum) AS null_records,
                      ROUND(MIN(CAST(passengers_up_nipuach_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(passengers_up_nipuach_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(passengers_up_nipuach_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(passengers_up_nipuach_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(passengers_up_nipuach_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(passengers_up_nipuach_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'passengers_down_nipuach_sum'::VARCHAR(100) AS field_name,
                      COUNT(*) AS total_records, COUNT(passengers_down_nipuach_sum) AS non_null_records,
                      COUNT(*) - COUNT(passengers_down_nipuach_sum) AS null_records,
                      ROUND(MIN(CAST(passengers_down_nipuach_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(passengers_down_nipuach_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(passengers_down_nipuach_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(passengers_down_nipuach_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(passengers_down_nipuach_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(passengers_down_nipuach_sum AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'passenger_continue_nipuach'::VARCHAR(100) AS field_name,
                      COUNT(*) AS total_records, COUNT(passenger_continue_nipuach) AS non_null_records,
                      COUNT(*) - COUNT(passenger_continue_nipuach) AS null_records,
                      ROUND(MIN(CAST(passenger_continue_nipuach AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(passenger_continue_nipuach AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(passenger_continue_nipuach AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(passenger_continue_nipuach AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(passenger_continue_nipuach AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(passenger_continue_nipuach AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'door_open_seconds'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(DATEDIFF(SECOND,
                                open_door_datetime, close_door_datetime)) AS non_null_records,
                      COUNT(*) - COUNT(DATEDIFF(SECOND,
                                           open_door_datetime, close_door_datetime)) AS null_records,
                      ROUND(MIN(CAST(DATEDIFF(SECOND,
                                         open_door_datetime, close_door_datetime) AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(DATEDIFF(SECOND,
                                         open_door_datetime, close_door_datetime) AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(DATEDIFF(SECOND,
                                            open_door_datetime, close_door_datetime) AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(DATEDIFF(SECOND,
                                            open_door_datetime, close_door_datetime) AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(DATEDIFF(SECOND,
                                         open_door_datetime, close_door_datetime) AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(DATEDIFF(SECOND,
                                                 open_door_datetime, close_door_datetime) AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1{numeric_stats_union("trip_start_date", ("lat", "long"))})
SELECT EXTRACT(YEAR
               FROM month_start)::INT AS YEAR, EXTRACT(MONTH
                                                       FROM month_start)::INT AS MONTH, field_name, total_records, non_null_records,
       null_records, min_value, max_value, median_value, p80_value, avg_value, stddev_value
FROM monthly_stats
ORDER BY YEAR, MONTH, field_name;


"""


def query_04(start_date, end_date):
    """Passenger Counts query 4 (pc_trip_station_q04_anomalies_duplicates) for an inclusive date range."""
    date_from, date_to = query_dates(start_date, end_date)
    return f"""\
-- שאילתה 4: חריגות עסקיות | pc
-- כל מדד נספר ברמת רשומה, פרט למדדי נסיעה/רכב/כרטיס המסומנים בנפרד.
-- סף חריגה נבחן בצורה מחמירה: גדול מ-, ולא גדול או שווה.
WITH params AS (SELECT DATE '{date_from}' AS date_from, DATE '{date_to}' AS date_to),
{_source_data_cte()},
-- מדד התחנה הראשונה מבוסס על עליות נוסעים, לא על תיקופים (שאינם ב-VIEW הזה).
-- נסיעה ללא מזהה trip_key אינה נכנסת לבדיקה זו.
trip_stops AS (
 SELECT trip_start_date, trip_key, stop_sequence,
 SUM(COALESCE(passengers_up_sum,0)) AS boardings
 FROM source_data WHERE trip_key IS NOT NULL AND TRIM(CAST(trip_key AS VARCHAR(256))) <> ''
 AND stop_sequence IS NOT NULL GROUP BY 1,2,3
), first_stop AS (
 SELECT *, MIN(stop_sequence) OVER (PARTITION BY trip_start_date,trip_key) AS first_sequence
 FROM trip_stops
), trip_boardings AS (
 SELECT trip_start_date,trip_key,
 SUM(boardings) AS all_boardings,
 SUM(CASE WHEN stop_sequence = first_sequence THEN boardings ELSE 0 END) AS first_boardings
 FROM first_stop GROUP BY 1,2
), trip_monthly AS (
 SELECT DATE_TRUNC('month',trip_start_date)::DATE AS month_start,
 COUNT(*) AS eligible_trips_first_stop,
 SUM(CASE WHEN all_boardings > 0 AND first_boardings = all_boardings THEN 1 ELSE 0 END) AS trips_all_boardings_first_stop,
 SUM(CASE WHEN all_boardings > 0 AND first_boardings = 0 THEN 1 ELSE 0 END) AS trips_no_boardings_first_stop
 FROM trip_boardings GROUP BY 1
),
monthly AS (
 SELECT DATE_TRUNC('month',trip_start_date)::DATE AS month_start, COUNT(*) AS total_records,
 SUM(CASE WHEN (passengers_up_sum < 0) THEN 1 ELSE 0 END) AS negative_boarding,
 SUM(CASE WHEN (passengers_down_sum < 0) THEN 1 ELSE 0 END) AS negative_alighting,
 SUM(CASE WHEN (passengers_continue < 0) THEN 1 ELSE 0 END) AS negative_onboard,
 SUM(CASE WHEN (passengers_up_sum = 0 AND passengers_down_sum = 0) THEN 1 ELSE 0 END) AS zero_both,
 SUM(CASE WHEN (close_door_datetime < open_door_datetime) THEN 1 ELSE 0 END) AS door_reverse,
 SUM(CASE WHEN (DATEDIFF(second, open_door_datetime, close_door_datetime) > 1800) THEN 1 ELSE 0 END) AS door_over_30min,
 SUM(CASE WHEN (lat IS NULL OR long IS NULL OR lat = 0 OR long = 0) THEN 1 ELSE 0 END) AS missing_geo,
 SUM(CASE WHEN (cluster_id = -1) THEN 1 ELSE 0 END) AS cluster_minus_one,
 SUM(CASE WHEN (valid_trip = 0) THEN 1 ELSE 0 END) AS invalid_trip_flag_zero,
 SUM(CASE WHEN (passengers_up_sum > 100) THEN 1 ELSE 0 END) AS extreme_boarding_over_100
 FROM source_data GROUP BY 1
)
SELECT EXTRACT(YEAR FROM m.month_start)::INT AS year, EXTRACT(MONTH FROM m.month_start)::INT AS month,
 m.total_records,
 m.negative_boarding,
 m.negative_alighting,
 m.negative_onboard,
 m.zero_both,
 m.door_reverse,
 m.door_over_30min,
 m.missing_geo,
 m.cluster_minus_one,
 m.invalid_trip_flag_zero,
 m.extreme_boarding_over_100,
 ROUND(100.0 * m.negative_boarding / NULLIF(m.total_records,0),2) AS pct_negative_boarding,
 ROUND(100.0 * m.negative_alighting / NULLIF(m.total_records,0),2) AS pct_negative_alighting,
 ROUND(100.0 * m.negative_onboard / NULLIF(m.total_records,0),2) AS pct_negative_onboard,
 ROUND(100.0 * m.zero_both / NULLIF(m.total_records,0),2) AS pct_zero_both,
 ROUND(100.0 * m.door_reverse / NULLIF(m.total_records,0),2) AS pct_door_reverse,
 ROUND(100.0 * m.door_over_30min / NULLIF(m.total_records,0),2) AS pct_door_over_30min,
 ROUND(100.0 * m.missing_geo / NULLIF(m.total_records,0),2) AS pct_missing_geo,
 ROUND(100.0 * m.cluster_minus_one / NULLIF(m.total_records,0),2) AS pct_cluster_minus_one,
 ROUND(100.0 * m.invalid_trip_flag_zero / NULLIF(m.total_records,0),2) AS pct_invalid_trip_flag_zero,
 ROUND(100.0 * m.extreme_boarding_over_100 / NULLIF(m.total_records,0),2) AS pct_extreme_boarding_over_100,
 COALESCE(t.eligible_trips_first_stop,0) AS eligible_trips_first_stop,
 COALESCE(t.trips_all_boardings_first_stop,0) AS trips_all_boardings_first_stop,
 COALESCE(t.trips_no_boardings_first_stop,0) AS trips_no_boardings_first_stop,
 ROUND(100.0 * COALESCE(t.trips_all_boardings_first_stop,0) / NULLIF(t.eligible_trips_first_stop,0),2) AS pct_trips_all_boardings_first_stop,
 ROUND(100.0 * COALESCE(t.trips_no_boardings_first_stop,0) / NULLIF(t.eligible_trips_first_stop,0),2) AS pct_trips_no_boardings_first_stop
FROM monthly m
LEFT JOIN trip_monthly t ON m.month_start = t.month_start
ORDER BY m.month_start;
"""


def query_05(start_date, end_date):
    """Passenger Counts query 5 (pc_trip_station_q05_coverage) for an inclusive date range."""
    date_from, date_to = query_dates(start_date, end_date)
    return f"""\
-- שאילתה 5: כיסוי נתונים ורציפות פעילות | ספירות נוסעים
-- =====================================================
-- מטרה: לבדוק נפחי פעילות, מספר ימי דיווח וכיסוי קווים, תחנות ורכבים.
-- חישוב: מזהה נסיעה משולב; trip_id חוזר בין ימים ו-trip_id=0 הוא תגבור.

WITH params AS
    (SELECT DATE '{date_from}' AS date_from, DATE '{date_to}' AS date_to),
     {_source_data_cte()},
     tagged AS
    (SELECT *,
            CASE
                WHEN trip_id=0 THEN 'Z|' || COALESCE(CAST(trip_start_date AS VARCHAR(256)),
                                                '[NULL]') || '|' || COALESCE(CAST(agency_id AS VARCHAR(256)),
                                                                        '[NULL]') || '|' || COALESCE(CAST(office_line_id AS VARCHAR(256)),
                                                                                                '[NULL]') || '|' || COALESCE(CAST(direction AS VARCHAR(256)),

                                                                                                                        '[NULL]') || '|' || COALESCE(CAST(alternative AS VARCHAR(256)),

                                                                                                                                                '[NULL]') || '|' || COALESCE(CAST(trip_start_time AS VARCHAR(256)),

                                                                                                                                                                        '[NULL]') || '|' || COALESCE(CAST(license_plate AS VARCHAR(256)),

                                                                                                                                                                                                '[NULL]')
                ELSE 'R|' || CASE
                                 WHEN trip_key IS NOT NULL
                                      AND TRIM(trip_key)<>'' THEN COALESCE(CAST(trip_start_date AS VARCHAR(256)),
                                                                      '[NULL]') || '|' || COALESCE(CAST(trip_key AS VARCHAR(256)),
                                                                                              '[NULL]')
                                 ELSE COALESCE(CAST(trip_start_date AS VARCHAR(256)), '[NULL]') || '|' || COALESCE(CAST(agency_id AS VARCHAR(256)),

                                                                                                              '[NULL]') || '|' || COALESCE(CAST(office_line_id AS VARCHAR(256)),

                                                                                                                                      '[NULL]') || '|' || COALESCE(CAST(direction AS VARCHAR(256)),

                                                                                                                                                              '[NULL]') || '|' || COALESCE(CAST(alternative AS VARCHAR(256)),

                                                                                                                                                                                      '[NULL]') || '|' || COALESCE(CAST(trip_start_time AS VARCHAR(256)),

                                                                                                                                                                                                              '[NULL]') || '|' || COALESCE(CAST(license_plate AS VARCHAR(256)),

                                                                                                                                                                                                                                      '[NULL]') || '|' || COALESCE(CAST(trip_id AS VARCHAR(256)),

                                                                                                                                                                                                                                                              '[NULL]')
                             END
            END AS monitor_trip_key
     FROM source_data),
     monthly AS
    (SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, COUNT(*) AS records,COUNT(DISTINCT trip_start_date) AS active_days,
            COUNT(DISTINCT monitor_trip_key) AS estimated_trips, COUNT(DISTINCT CASE
                                                                                    WHEN trip_id=0 THEN monitor_trip_key
                                                                                END) AS estimated_extra_trips,
            COUNT(DISTINCT office_line_id) AS active_lines,COUNT(DISTINCT agency_id) AS active_agencies,COUNT(DISTINCT cluster_id) AS active_clusters,
            COUNT(DISTINCT stop_code) AS active_stops,COUNT(DISTINCT license_plate) AS active_vehicles,
            ROUND(COUNT(*)::DECIMAL(20, 3)/NULLIF(COUNT(DISTINCT monitor_trip_key), 0), 2) AS records_per_estimated_trip,ROUND(AVG(stop_sequence::DECIMAL(20,

                                                                                                                                                      3)),

                                                                                                                             2) AS avg_stop_sequence
     FROM tagged
     GROUP BY 1)
     ,
     {coverage_entity_cte("trip_start_date", [
         ("active_lines", "office_line_id"),
         ("active_agencies", "agency_id"),
         ("active_clusters", "cluster_id"),
         ("active_stops", "stop_code"),
         ("active_vehicles", "license_plate"),
     ])}
SELECT EXTRACT(YEAR FROM month_start)::INT AS year,
       EXTRACT(MONTH FROM month_start)::INT AS month, records, active_days,
       estimated_trips, estimated_extra_trips, active_lines, active_agencies,
       active_clusters, active_stops, active_vehicles,
       records_per_estimated_trip, avg_stop_sequence,
       CAST(NULL AS VARCHAR(40)) AS entity_type,
       CAST(NULL AS VARCHAR(256)) AS entity_id
FROM monthly
UNION ALL
SELECT EXTRACT(YEAR FROM month_start)::INT, EXTRACT(MONTH FROM month_start)::INT,
       NULL::BIGINT, NULL::BIGINT, NULL::BIGINT, NULL::BIGINT, NULL::BIGINT,
       NULL::BIGINT, NULL::BIGINT, NULL::BIGINT, NULL::BIGINT,
       NULL::DECIMAL(20,2), NULL::DECIMAL(20,2), entity_type, entity_id
FROM coverage_entities
ORDER BY 1, 2, 14, 15;


"""


def query_06(start_date, end_date):
    """Find significant changes in passenger, station, line and vehicle assignments."""
    date_from, date_to = query_dates(start_date, end_date)
    return build_assignment_query(
        date_from, date_to, "dbo.va_get_pc_trip_station_detail", "trip_start_date",
        """
SELECT trip_start_date AS activity_date, 'שם תחנה -> קוד תחנה'::VARCHAR(120) AS relationship,
       TRIM(CAST(stop_name AS VARCHAR(120))) AS source_key,
       CAST(stop_code AS VARCHAR(120)) AS target_key,
       MAX(CAST(stop_name AS VARCHAR(200))) AS target_description, COUNT(*) AS records
FROM source_data
WHERE stop_name IS NOT NULL AND stop_code IS NOT NULL
GROUP BY 1,2,3,4
UNION ALL
SELECT trip_start_date, 'קוד תחנה -> שם תחנה'::VARCHAR(120),
       CAST(stop_code AS VARCHAR(120)), TRIM(CAST(stop_name AS VARCHAR(120))),
       MAX(CAST(stop_name AS VARCHAR(200))), COUNT(*)
FROM source_data
WHERE stop_code IS NOT NULL AND stop_name IS NOT NULL
GROUP BY 1,2,3,4
UNION ALL
SELECT trip_start_date, 'מקט קו -> מפעיל'::VARCHAR(120),
       CAST(office_line_id AS VARCHAR(120)), CAST(agency_id AS VARCHAR(120)),
       MAX(COALESCE(CAST(agency_name AS VARCHAR(200)), '[no name]')), COUNT(*)
FROM source_data
WHERE office_line_id IS NOT NULL AND agency_id IS NOT NULL
GROUP BY 1,2,3,4
UNION ALL
SELECT trip_start_date, 'רכב -> מפעיל'::VARCHAR(120),
       CAST(license_plate AS VARCHAR(120)), CAST(agency_id AS VARCHAR(120)),
       MAX(COALESCE(CAST(agency_name AS VARCHAR(200)), '[no name]')), COUNT(*)
FROM source_data
WHERE license_plate IS NOT NULL AND agency_id IS NOT NULL
GROUP BY 1,2,3,4""",
    )


def query_07(start_date, end_date):
    """Passenger Counts query 7 (pc_trip_station_q07_duplicates) for an inclusive date range."""
    date_from, date_to = query_dates(start_date, end_date)
    return f"""\
-- שאילתה 7: בדיקת כפילויות לפי מפתח עסקי | ספירות נוסעים
-- =====================================================
-- מטרה: לאתר קבוצות רשומות בעלות אותו מפתח עסקי.
-- חישוב: excess_records = סכום (copies - 1) בקבוצות עם יותר מרשומה אחת.
-- מפתח עסקי: trip_key + stop_sequence + open_door_datetime
-- רשומות עם trip_id=0 מוחרגות מבדיקת הכפילויות.

WITH params AS
    (SELECT DATE '{date_from}' AS date_from, DATE '{date_to}' AS date_to),
     {_source_data_cte()},
     groups AS
    (SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start,trip_key, stop_sequence, open_door_datetime,COUNT(*) AS copies
     FROM source_data
     WHERE trip_key IS NOT NULL
         AND trip_id <> 0
         AND stop_sequence IS NOT NULL
         AND open_door_datetime IS NOT NULL
     GROUP BY 1,2, 3, 4),
     monthly AS
    (SELECT month_start,COUNT(*) AS business_keys, SUM(copies) AS eligible_records,
            SUM(CASE WHEN copies>1 THEN 1 ELSE 0
                END) AS duplicated_keys, SUM(CASE WHEN copies>1 THEN copies-1 ELSE 0
                                             END) AS excess_records,
            MAX(copies) AS max_copies_per_key,
            ROUND(100.0*SUM(CASE WHEN copies>1 THEN copies-1 ELSE 0
                            END)/NULLIF(SUM(copies), 0), 2) AS pct_excess_records
     FROM groups
     GROUP BY 1)
SELECT EXTRACT(YEAR FROM month_start)::INT AS year,
       EXTRACT(MONTH FROM month_start)::INT AS month,
       business_keys, eligible_records, duplicated_keys, excess_records,
       max_copies_per_key, pct_excess_records,
       'SUMMARY'::VARCHAR(20) AS row_type,
       NULL::VARCHAR(256) AS trip_key,
       NULL::VARCHAR(256) AS stop_sequence,
       NULL::VARCHAR(256) AS open_door_datetime,
       NULL::BIGINT AS copies
FROM monthly
UNION ALL
SELECT EXTRACT(YEAR FROM month_start)::INT, EXTRACT(MONTH FROM month_start)::INT,
       NULL::BIGINT, NULL::BIGINT, NULL::BIGINT, NULL::BIGINT,
       NULL::BIGINT, NULL::DECIMAL(20,2),
       'DUPLICATE_KEY'::VARCHAR(20),
       CAST(trip_key AS VARCHAR(256)),
       CAST(stop_sequence AS VARCHAR(256)),
       CAST(open_door_datetime AS VARCHAR(256)),
       copies
FROM groups
WHERE copies > 1
ORDER BY 1, 2, 9, 10, 11, 12;
"""


QUERIES = {
    1: query_01,
    2: query_02,
    3: query_03,
    4: query_04,
    5: query_05,
    6: query_06,
    7: query_07,
}
