-- שאילתה 1: פרופיל נתונים: ייחודיות ושלמות | VM Stations
-- =====================================================
-- מטרה: לבדוק לכל עמודה נבחרת כמה ערכים ייחודיים וכמה ערכים חסרים קיימים בכל חודש.
-- חישוב: COUNT(DISTINCT) אינו סופר NULL; ערך ריק בטקסט נספר כחסר.

WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2027-01-01' AS date_to),
     source_data AS
    (SELECT *
     FROM dwh.dbo.va_get_vm_stations v
     CROSS JOIN params p
     WHERE v.trip_date >= p.date_from
         AND v.trip_date < p.date_to),
     monthly AS
    (SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start, COUNT(*) AS total_records, COUNT(DISTINCT agency_id) AS distinct_agency_id,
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
                END) AS missing_alternative, COUNT(DISTINCT tripid) AS distinct_tripid,
            SUM(CASE WHEN tripid IS NULL THEN 1 ELSE 0
                END) AS missing_tripid, COUNT(DISTINCT trip_key) AS distinct_trip_key,
            SUM(CASE WHEN (trip_key IS NULL
                           OR TRIM(trip_key)='') THEN 1 ELSE 0
                END) AS missing_trip_key, COUNT(DISTINCT trip_status) AS distinct_trip_status,
            SUM(CASE WHEN (trip_status IS NULL
                           OR TRIM(trip_status)='') THEN 1 ELSE 0
                END) AS missing_trip_status, COUNT(DISTINCT station_status) AS distinct_station_status,
            SUM(CASE WHEN (station_status IS NULL
                           OR TRIM(station_status)='') THEN 1 ELSE 0
                END) AS missing_station_status, COUNT(DISTINCT station_activity_type) AS distinct_station_activity_type,
            SUM(CASE WHEN station_activity_type IS NULL THEN 1 ELSE 0
                END) AS missing_station_activity_type, COUNT(DISTINCT stop_code) AS distinct_stop_code,
            SUM(CASE WHEN stop_code IS NULL THEN 1 ELSE 0
                END) AS missing_stop_code, COUNT(DISTINCT stop_name) AS distinct_stop_name,
            SUM(CASE WHEN (stop_name IS NULL
                           OR TRIM(stop_name)='') THEN 1 ELSE 0
                END) AS missing_stop_name, COUNT(DISTINCT stop_sequence) AS distinct_stop_sequence,
            SUM(CASE WHEN stop_sequence IS NULL THEN 1 ELSE 0
                END) AS missing_stop_sequence, COUNT(DISTINCT stop_sequence_rishui) AS distinct_stop_sequence_rishui,
            SUM(CASE WHEN stop_sequence_rishui IS NULL THEN 1 ELSE 0
                END) AS missing_stop_sequence_rishui, COUNT(DISTINCT license_plate) AS distinct_license_plate,
            SUM(CASE WHEN license_plate IS NULL THEN 1 ELSE 0
                END) AS missing_license_plate, COUNT(DISTINCT arrival_time) AS distinct_arrival_time,
            SUM(CASE WHEN arrival_time IS NULL THEN 1 ELSE 0
                END) AS missing_arrival_time, COUNT(DISTINCT exit_time) AS distinct_exit_time,
            SUM(CASE WHEN exit_time IS NULL THEN 1 ELSE 0
                END) AS missing_exit_time, COUNT(DISTINCT distance_from_previous_stop) AS distinct_distance_from_previous_stop,
            SUM(CASE WHEN distance_from_previous_stop IS NULL THEN 1 ELSE 0
                END) AS missing_distance_from_previous_stop, COUNT(DISTINCT city_code) AS distinct_city_code,
            SUM(CASE WHEN city_code IS NULL THEN 1 ELSE 0
                END) AS missing_city_code, COUNT(DISTINCT city_name) AS distinct_city_name,
            SUM(CASE WHEN (city_name IS NULL
                           OR TRIM(city_name)='') THEN 1 ELSE 0
                END) AS missing_city_name, COUNT(DISTINCT route_id) AS distinct_route_id,
            SUM(CASE WHEN route_id IS NULL THEN 1 ELSE 0
                END) AS missing_route_id, COUNT(DISTINCT shape_id) AS distinct_shape_id,
            SUM(CASE WHEN shape_id IS NULL THEN 1 ELSE 0
                END) AS missing_shape_id, COUNT(DISTINCT station_version) AS distinct_station_version,
            SUM(CASE WHEN station_version IS NULL THEN 1 ELSE 0
                END) AS missing_station_version, COUNT(DISTINCT period_code) AS distinct_period_code,
            SUM(CASE WHEN period_code IS NULL THEN 1 ELSE 0
                END) AS missing_period_code,
      SUM(CASE WHEN trip_date IS NULL THEN 1 ELSE 0 END) AS missing_trip_date,
      SUM(CASE WHEN trip_start_date IS NULL THEN 1 ELSE 0 END) AS missing_trip_start_date,
      SUM(CASE WHEN trip_start_time IS NULL OR TRIM(CAST(trip_start_time AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_trip_start_time,
      SUM(CASE WHEN day_of_week IS NULL THEN 1 ELSE 0 END) AS missing_day_of_week,
      SUM(CASE WHEN agency_type_id IS NULL THEN 1 ELSE 0 END) AS missing_agency_type_id,
      SUM(CASE WHEN agency_type_name IS NULL OR TRIM(CAST(agency_type_name AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_agency_type_name,
      SUM(CASE WHEN route_short_name IS NULL THEN 1 ELSE 0 END) AS missing_route_short_name,
      SUM(CASE WHEN rout_eexclusivity IS NULL OR TRIM(CAST(rout_eexclusivity AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_rout_eexclusivity,
      SUM(CASE WHEN line_type_code IS NULL THEN 1 ELSE 0 END) AS missing_line_type_code,
      SUM(CASE WHEN time_from_prev_stop IS NULL OR TRIM(CAST(time_from_prev_stop AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_time_from_prev_stop,
      SUM(CASE WHEN stop_in_time IS NULL OR TRIM(CAST(stop_in_time AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_stop_in_time,
      SUM(CASE WHEN from_to_stop IS NULL THEN 1 ELSE 0 END) AS missing_from_to_stop,
      SUM(CASE WHEN hour_source_time IS NULL THEN 1 ELSE 0 END) AS missing_hour_source_time,
      SUM(CASE WHEN low_or_peak_desc_group_name IS NULL OR TRIM(CAST(low_or_peak_desc_group_name AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_low_or_peak_desc_group_name,
      SUM(CASE WHEN low_or_peak_desc_full IS NULL OR TRIM(CAST(low_or_peak_desc_full AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_low_or_peak_desc_full,
      SUM(CASE WHEN period_name IS NULL OR TRIM(CAST(period_name AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_period_name,
      SUM(CASE WHEN metropolin IS NULL OR TRIM(CAST(metropolin AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_metropolin,
      SUM(CASE WHEN street_name IS NULL OR TRIM(CAST(street_name AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_street_name,
      SUM(CASE WHEN house_number IS NULL OR TRIM(CAST(house_number AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_house_number
     FROM source_data
     GROUP BY 1)
SELECT EXTRACT(YEAR
               FROM month_start)::INT AS YEAR, EXTRACT(MONTH
                                                       FROM month_start)::INT AS MONTH, total_records, distinct_agency_id,
       missing_agency_id, distinct_agency_name, missing_agency_name, distinct_cluster_id, missing_cluster_id,
       distinct_cluster_name, missing_cluster_name, distinct_office_line_id, missing_office_line_id, distinct_direction,
       missing_direction, distinct_alternative, missing_alternative, distinct_tripid, missing_tripid, distinct_trip_key,
       missing_trip_key, distinct_trip_status, missing_trip_status, distinct_station_status, missing_station_status,
       distinct_station_activity_type, missing_station_activity_type, distinct_stop_code, missing_stop_code, distinct_stop_name,
       missing_stop_name, distinct_stop_sequence, missing_stop_sequence, distinct_stop_sequence_rishui,
       missing_stop_sequence_rishui, distinct_license_plate, missing_license_plate, distinct_arrival_time, missing_arrival_time,
       distinct_exit_time, missing_exit_time, distinct_distance_from_previous_stop, missing_distance_from_previous_stop,
       distinct_city_code, missing_city_code, distinct_city_name, missing_city_name, distinct_route_id, missing_route_id,
       distinct_shape_id, missing_shape_id, distinct_station_version, missing_station_version, distinct_period_code,
       missing_period_code,
       missing_trip_date,
       missing_trip_start_date,
       missing_trip_start_time,
       missing_day_of_week,
       missing_agency_type_id,
       missing_agency_type_name,
       missing_route_short_name,
       missing_rout_eexclusivity,
       missing_line_type_code,
       missing_time_from_prev_stop,
       missing_stop_in_time,
       missing_from_to_stop,
       missing_hour_source_time,
       missing_low_or_peak_desc_group_name,
       missing_low_or_peak_desc_full,
       missing_period_name,
       missing_metropolin,
       missing_street_name,
       missing_house_number
FROM monthly
ORDER BY month_start;

-- שאילתה 2: התפלגות עמודות קטגוריאליות | VM Stations
-- =====================================================
-- מטרה: להציג את הערכים עצמם בעמודות סטטוס וסוג ואת שכיחותם.
-- חישוב: אחוז הערך מתוך כלל הרשומות באותה עמודה ובאותו חודש.

WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2027-01-01' AS date_to),
     source_data AS
    (SELECT *
     FROM dwh.dbo.va_get_vm_stations v
     CROSS JOIN params p
     WHERE v.trip_date >= p.date_from
         AND v.trip_date < p.date_to),
     dist AS
    (SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start, 'trip_status'::VARCHAR(100) AS field_name,
            COALESCE(NULLIF(TRIM(CAST(trip_status AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start, 'station_status'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(station_status AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start, 'station_activity_type'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(station_activity_type AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start, 'line_type_code'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(line_type_code AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start, 'station_version'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(station_version AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start, 'low_or_peak_desc_group_name'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(low_or_peak_desc_group_name AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start, 'agency_type_name'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(agency_type_name AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start, 'period_name'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(period_name AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start, 'low_or_peak_desc_full'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(low_or_peak_desc_full AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start, 'day_of_week'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(day_of_week AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start, 'direction'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(direction AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start, 'alternative'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(alternative AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start, 'rout_eexclusivity'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(rout_eexclusivity AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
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

-- שאילתה 3: סטטיסטיקה לעמודות מספריות | VM Stations
-- =====================================================
-- מטרה: להבין את טווחי הערכים ואת התפלגות המדדים הכמותיים.
-- חישוב: מינימום, מקסימום, חציון, ממוצע וסטיית תקן מדגמית; NULL אינו משתתף.

WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2027-01-01' AS date_to),
     source_data AS
    (SELECT v.*
     FROM dwh.dbo.va_get_vm_stations v
     CROSS JOIN params p
     WHERE v.trip_date >= p.date_from
         AND v.trip_date < p.date_to),
     monthly_stats AS
    (SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start, 'distance_from_previous_stop'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
            COUNT(distance_from_previous_stop) AS non_null_records, COUNT(*) - COUNT(distance_from_previous_stop) AS null_records,
            ROUND(MIN(CAST(distance_from_previous_stop AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value, ROUND(MAX(CAST(distance_from_previous_stop AS DOUBLE PRECISION))::NUMERIC,

                                                                                                            3) AS max_value,
            ROUND(MEDIAN(CAST(distance_from_previous_stop AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(distance_from_previous_stop AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value, ROUND(AVG(CAST(distance_from_previous_stop AS DOUBLE PRECISION))::NUMERIC,

                                                                                                                  3) AS avg_value,
            ROUND(STDDEV_SAMP(CAST(distance_from_previous_stop AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start, 'stop_sequence'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(stop_sequence) AS non_null_records, COUNT(*) - COUNT(stop_sequence) AS null_records,
                      ROUND(MIN(CAST(stop_sequence AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value, ROUND(MAX(CAST(stop_sequence AS DOUBLE PRECISION))::NUMERIC,
                                                                                                        3) AS max_value,
                      ROUND(MEDIAN(CAST(stop_sequence AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(stop_sequence AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value, ROUND(AVG(CAST(stop_sequence AS DOUBLE PRECISION))::NUMERIC,

                                                                                                              3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(stop_sequence AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start, 'stop_sequence_rishui'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(stop_sequence_rishui) AS non_null_records, COUNT(*) - COUNT(stop_sequence_rishui) AS null_records,
                      ROUND(MIN(CAST(stop_sequence_rishui AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(stop_sequence_rishui AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(stop_sequence_rishui AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(stop_sequence_rishui AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(stop_sequence_rishui AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(stop_sequence_rishui AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start, 'dwell_seconds'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(DATEDIFF(SECOND, arrival_time, exit_time)) AS non_null_records, COUNT(*) - COUNT(DATEDIFF(SECOND,

                                                                                                                 arrival_time,
                                                                                                                 exit_time)) AS null_records,
                      ROUND(MIN(CAST(DATEDIFF(SECOND,
                                         arrival_time, exit_time) AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(DATEDIFF(SECOND,
                                         arrival_time, exit_time) AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(DATEDIFF(SECOND,
                                            arrival_time, exit_time) AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(DATEDIFF(SECOND,
                                            arrival_time, exit_time) AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(DATEDIFF(SECOND,
                                         arrival_time, exit_time) AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(DATEDIFF(SECOND,
                                                 arrival_time, exit_time) AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1)
SELECT EXTRACT(YEAR
               FROM month_start)::INT AS YEAR, EXTRACT(MONTH
                                                       FROM month_start)::INT AS MONTH, field_name, total_records, non_null_records,
       null_records, min_value, max_value, median_value, p80_value, avg_value, stddev_value
FROM monthly_stats
ORDER BY YEAR, MONTH, field_name;

-- שאילתה 4: חריגות עסקיות | vm
-- כל מדד נספר ברמת רשומה, פרט למדדי נסיעה/רכב/כרטיס המסומנים בנפרד.
-- סף חריגה נבחן בצורה מחמירה: גדול מ-, ולא גדול או שווה.
WITH params AS (SELECT DATE '2026-01-01' AS date_from, DATE '2027-01-01' AS date_to),
source_data AS (
    SELECT v.* FROM dwh.dbo.va_get_vm_stations v CROSS JOIN params p
    WHERE v.trip_date >= p.date_from AND v.trip_date < p.date_to
),
monthly AS (
 SELECT DATE_TRUNC('month',trip_date)::DATE AS month_start, COUNT(*) AS total_records,
 COUNT(DISTINCT CASE
     WHEN TRIM(CAST(agency_type_name AS VARCHAR(100))) = 'מפעילי אוטובוסים'
      AND agency_id IS NOT NULL
      AND REGEXP_INSTR(CAST(agency_id AS VARCHAR(100)), '^[0-9]{5}$') = 0
     THEN CAST(agency_id AS VARCHAR(100))
 END) AS invalid_bus_operator_agency_id_count,
 SUM(CASE WHEN (cluster_id = -1) THEN 1 ELSE 0 END) AS cluster_minus_one,
 SUM(CASE WHEN (tripid = 0) THEN 1 ELSE 0 END) AS tripid_zero,
 SUM(CASE WHEN (arrival_time IS NULL) THEN 1 ELSE 0 END) AS missing_arrival,
 SUM(CASE WHEN (exit_time IS NULL) THEN 1 ELSE 0 END) AS missing_exit,
 SUM(CASE WHEN (exit_time < arrival_time) THEN 1 ELSE 0 END) AS exit_before_arrival,
 SUM(CASE WHEN (DATEDIFF(second, arrival_time, exit_time) > 1800) THEN 1 ELSE 0 END) AS dwell_over_30min,
 SUM(CASE WHEN (arrival_time = exit_time AND arrival_time IS NOT NULL) THEN 1 ELSE 0 END) AS zero_dwell,
 SUM(CASE WHEN (distance_from_previous_stop < 0) THEN 1 ELSE 0 END) AS negative_distance,
 SUM(CASE WHEN (stop_sequence IS NULL) THEN 1 ELSE 0 END) AS missing_stop_sequence,
 SUM(CASE WHEN (route_id IS NULL OR shape_id IS NULL) THEN 1 ELSE 0 END) AS missing_route
 FROM source_data GROUP BY 1
)
SELECT EXTRACT(YEAR FROM m.month_start)::INT AS year, EXTRACT(MONTH FROM m.month_start)::INT AS month,
 m.total_records,
 m.invalid_bus_operator_agency_id_count,
 m.cluster_minus_one,
 m.tripid_zero,
 m.missing_arrival,
 m.missing_exit,
 m.exit_before_arrival,
 m.dwell_over_30min,
 m.zero_dwell,
 m.negative_distance,
 m.missing_stop_sequence,
 m.missing_route,
 ROUND(100.0 * m.cluster_minus_one / NULLIF(m.total_records,0),2) AS pct_cluster_minus_one,
 ROUND(100.0 * m.tripid_zero / NULLIF(m.total_records,0),2) AS pct_tripid_zero,
 ROUND(100.0 * m.missing_arrival / NULLIF(m.total_records,0),2) AS pct_missing_arrival,
 ROUND(100.0 * m.missing_exit / NULLIF(m.total_records,0),2) AS pct_missing_exit,
 ROUND(100.0 * m.exit_before_arrival / NULLIF(m.total_records,0),2) AS pct_exit_before_arrival,
 ROUND(100.0 * m.dwell_over_30min / NULLIF(m.total_records,0),2) AS pct_dwell_over_30min,
 ROUND(100.0 * m.zero_dwell / NULLIF(m.total_records,0),2) AS pct_zero_dwell,
 ROUND(100.0 * m.negative_distance / NULLIF(m.total_records,0),2) AS pct_negative_distance,
 ROUND(100.0 * m.missing_stop_sequence / NULLIF(m.total_records,0),2) AS pct_missing_stop_sequence,
 ROUND(100.0 * m.missing_route / NULLIF(m.total_records,0),2) AS pct_missing_route
FROM monthly m
ORDER BY m.month_start;

-- שאילתה 5: כיסוי נתונים ורציפות פעילות | VM Stations
-- =====================================================
-- מטרה: לבדוק נפחי פעילות, מספר ימי דיווח וכיסוי קווים, תחנות ורכבים.
-- חישוב: מזהה נסיעה משולב; trip_id חוזר בין ימים ו-trip_id=0 הוא תגבור.

WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2027-01-01' AS date_to),
     source_data AS
    (SELECT *
     FROM dwh.dbo.va_get_vm_stations v
     CROSS JOIN params p
     WHERE v.trip_date >= p.date_from
         AND v.trip_date < p.date_to),
     tagged AS
    (SELECT *,
            CASE
                WHEN tripid=0 THEN 'Z|' || COALESCE(CAST(trip_date AS VARCHAR(256)),
                                               '[NULL]') || '|' || COALESCE(CAST(agency_id AS VARCHAR(256)),
                                                                       '[NULL]') || '|' || COALESCE(CAST(office_line_id AS VARCHAR(256)),
                                                                                               '[NULL]') || '|' || COALESCE(CAST(direction AS VARCHAR(256)),

                                                                                                                       '[NULL]') || '|' || COALESCE(CAST(alternative AS VARCHAR(256)),

                                                                                                                                               '[NULL]') || '|' || COALESCE(CAST(trip_start_time AS VARCHAR(256)),

                                                                                                                                                                       '[NULL]') || '|' || COALESCE(CAST(license_plate AS VARCHAR(256)),

                                                                                                                                                                                               '[NULL]')
                ELSE 'R|' || CASE
                                 WHEN trip_key IS NOT NULL
                                      AND TRIM(trip_key)<>'' THEN COALESCE(CAST(trip_date AS VARCHAR(256)),
                                                                      '[NULL]') || '|' || COALESCE(CAST(trip_key AS VARCHAR(256)),
                                                                                              '[NULL]')
                                 ELSE COALESCE(CAST(trip_date AS VARCHAR(256)), '[NULL]') || '|' || COALESCE(CAST(agency_id AS VARCHAR(256)),

                                                                                                        '[NULL]') || '|' || COALESCE(CAST(office_line_id AS VARCHAR(256)),

                                                                                                                                '[NULL]') || '|' || COALESCE(CAST(direction AS VARCHAR(256)),

                                                                                                                                                        '[NULL]') || '|' || COALESCE(CAST(alternative AS VARCHAR(256)),

                                                                                                                                                                                '[NULL]') || '|' || COALESCE(CAST(trip_start_time AS VARCHAR(256)),

                                                                                                                                                                                                        '[NULL]') || '|' || COALESCE(CAST(license_plate AS VARCHAR(256)),

                                                                                                                                                                                                                                '[NULL]') || '|' || COALESCE(CAST(tripid AS VARCHAR(256)),

                                                                                                                                                                                                                                                        '[NULL]')
                             END
            END AS monitor_trip_key
     FROM source_data),
     monthly AS
    (SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start, COUNT(*) AS records,COUNT(DISTINCT trip_date) AS active_days,
            COUNT(DISTINCT monitor_trip_key) AS estimated_trips, COUNT(DISTINCT CASE
                                                                                    WHEN tripid=0 THEN monitor_trip_key
                                                                                END) AS estimated_extra_trips,
            COUNT(DISTINCT office_line_id) AS active_lines,COUNT(DISTINCT agency_id) AS active_agencies,COUNT(DISTINCT cluster_id) AS active_clusters,
            COUNT(DISTINCT stop_code) AS active_stops,COUNT(DISTINCT license_plate) AS active_vehicles,
            ROUND(COUNT(*)::DECIMAL(20, 3)/NULLIF(COUNT(DISTINCT monitor_trip_key), 0), 2) AS records_per_estimated_trip,ROUND(AVG(stop_sequence::DECIMAL(20,

                                                                                                                                                      3)),

                                                                                                                             2) AS avg_stop_sequence
     FROM tagged
     GROUP BY 1)
     ,
     coverage_entities AS (
    SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start,
       'active_lines'::VARCHAR(40) AS entity_type,
       CAST(office_line_id AS VARCHAR(256)) AS entity_id
FROM source_data
WHERE office_line_id IS NOT NULL
GROUP BY 1, 3
    UNION ALL
    SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start,
       'active_agencies'::VARCHAR(40) AS entity_type,
       CAST(agency_id AS VARCHAR(256)) AS entity_id
FROM source_data
WHERE agency_id IS NOT NULL
GROUP BY 1, 3
    UNION ALL
    SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start,
       'active_clusters'::VARCHAR(40) AS entity_type,
       CAST(cluster_id AS VARCHAR(256)) AS entity_id
FROM source_data
WHERE cluster_id IS NOT NULL
GROUP BY 1, 3
    UNION ALL
    SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start,
       'active_stops'::VARCHAR(40) AS entity_type,
       CAST(stop_code AS VARCHAR(256)) AS entity_id
FROM source_data
WHERE stop_code IS NOT NULL
GROUP BY 1, 3
    UNION ALL
    SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start,
       'active_vehicles'::VARCHAR(40) AS entity_type,
       CAST(license_plate AS VARCHAR(256)) AS entity_id
FROM source_data
WHERE license_plate IS NOT NULL
GROUP BY 1, 3
)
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

-- שאילתה 6: transitions and assignments
-- בדיקת שינויי שיוך משמעותיים בלבד
WITH params AS (
    SELECT DATE '2026-01-01' AS date_from, DATE '2027-01-01' AS date_to
),
source_data AS (
    SELECT v.*
    FROM dwh.dbo.va_get_vm_stations v
    CROSS JOIN params p
    WHERE v.trip_date >= p.date_from
      AND v.trip_date < p.date_to

),
mappings AS (

SELECT trip_date AS activity_date, 'שם תחנה -> קוד תחנה'::VARCHAR(120) AS relationship,
       TRIM(CAST(stop_name AS VARCHAR(120))) AS source_key,
       CAST(stop_code AS VARCHAR(120)) AS target_key,
       MAX(CAST(stop_name AS VARCHAR(200))) AS target_description, COUNT(*) AS records
FROM source_data
WHERE stop_name IS NOT NULL AND stop_code IS NOT NULL
GROUP BY 1,2,3,4
UNION ALL
SELECT trip_date, 'קוד תחנה -> שם תחנה'::VARCHAR(120),
       CAST(stop_code AS VARCHAR(120)), TRIM(CAST(stop_name AS VARCHAR(120))),
       MAX(CAST(stop_name AS VARCHAR(200))), COUNT(*)
FROM source_data
WHERE stop_code IS NOT NULL AND stop_name IS NOT NULL
GROUP BY 1,2,3,4
UNION ALL
SELECT trip_date, 'קוד תחנה -> יישוב'::VARCHAR(120),
       CAST(stop_code AS VARCHAR(120)), CAST(city_code AS VARCHAR(120)),
       MAX(COALESCE(CAST(city_name AS VARCHAR(200)), '[no name]')), COUNT(*)
FROM source_data
WHERE stop_code IS NOT NULL AND city_code IS NOT NULL
GROUP BY 1,2,3,4
UNION ALL
SELECT trip_date, 'מקט קו -> מפעיל'::VARCHAR(120),
       CAST(office_line_id AS VARCHAR(120)), CAST(agency_id AS VARCHAR(120)),
       MAX(COALESCE(CAST(agency_name AS VARCHAR(200)), '[no name]')), COUNT(*)
FROM source_data
WHERE office_line_id IS NOT NULL AND agency_id IS NOT NULL
GROUP BY 1,2,3,4
UNION ALL
SELECT trip_date, 'רכב -> מפעיל'::VARCHAR(120),
       CAST(license_plate AS VARCHAR(120)), CAST(agency_id AS VARCHAR(120)),
       MAX(COALESCE(CAST(agency_name AS VARCHAR(200)), '[no name]')), COUNT(*)
FROM source_data
WHERE license_plate IS NOT NULL AND agency_id IS NOT NULL
GROUP BY 1,2,3,4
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


-- שאילתה 7: בדיקת כפילויות לפי מפתח עסקי | VM Stations
-- =====================================================
-- מטרה: לאתר קבוצות רשומות בעלות אותו מפתח עסקי.
-- חישוב: excess_records = סכום (copies - 1) בקבוצות עם יותר מרשומה אחת.
-- מפתח עסקי: trip_key + stop_sequence + stop_code + arrival_time
-- רשומות עם tripid=0 מוחרגות מבדיקת הכפילויות.

WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2027-01-01' AS date_to),
     source_data AS
    (SELECT *
     FROM dwh.dbo.va_get_vm_stations v
     CROSS JOIN params p
     WHERE v.trip_date >= p.date_from
         AND v.trip_date < p.date_to),
     groups AS
    (SELECT DATE_TRUNC('month', trip_date)::DATE AS month_start,trip_key, stop_sequence, stop_code, arrival_time,COUNT(*) AS copies
     FROM source_data
     WHERE trip_key IS NOT NULL
         AND tripid <> 0
         AND stop_sequence IS NOT NULL
         AND stop_code IS NOT NULL
         AND arrival_time IS NOT NULL
     GROUP BY 1,2, 3, 4, 5),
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
       NULL::VARCHAR(256) AS stop_code,
       NULL::VARCHAR(256) AS arrival_time,
       NULL::BIGINT AS copies
FROM monthly
UNION ALL
SELECT EXTRACT(YEAR FROM month_start)::INT, EXTRACT(MONTH FROM month_start)::INT,
       NULL::BIGINT, NULL::BIGINT, NULL::BIGINT, NULL::BIGINT,
       NULL::BIGINT, NULL::DECIMAL(20,2),
       'DUPLICATE_KEY'::VARCHAR(20),
       CAST(trip_key AS VARCHAR(256)),
       CAST(stop_sequence AS VARCHAR(256)),
       CAST(stop_code AS VARCHAR(256)),
       CAST(arrival_time AS VARCHAR(256)),
       copies
FROM groups
WHERE copies > 1
ORDER BY 1, 2, 9, 10, 11, 12, 13;
