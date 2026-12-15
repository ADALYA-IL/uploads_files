-- שאילתה 1: פרופיל ושלמות | תיקופי תחנות מסלקה
WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2026-02-01' AS date_to),
     source_data AS (
    SELECT v.*
    FROM dwh.dbo.va_get_mislaka_tikufim_station_report v
    CROSS JOIN params p
    WHERE v.transaction_date >= p.date_from
      AND v.transaction_date < p.date_to
)
SELECT EXTRACT(YEAR FROM DATE_TRUNC('month', transaction_date))::INT AS year,
       EXTRACT(MONTH FROM DATE_TRUNC('month', transaction_date))::INT AS month,
       COUNT(*) AS total_records,
       COUNT(DISTINCT stop_code) AS distinct_stop_code,
       SUM(CASE WHEN stop_code IS NULL THEN 1 ELSE 0 END) AS missing_stop_code,
       COUNT(DISTINCT stop_name) AS distinct_stop_name,
       SUM(CASE WHEN stop_name IS NULL OR TRIM(stop_name) = '' THEN 1 ELSE 0 END) AS missing_stop_name,
       COUNT(DISTINCT transaction_day_period) AS distinct_transaction_day_period,
       SUM(CASE WHEN transaction_day_period IS NULL OR TRIM(transaction_day_period) = '' THEN 1 ELSE 0 END) AS missing_transaction_day_period,
       COUNT(DISTINCT passengers_number) AS distinct_passengers_number,
       SUM(CASE WHEN passengers_number IS NULL THEN 1 ELSE 0 END) AS missing_passengers_number
FROM source_data
GROUP BY 1, 2
ORDER BY 1, 2

-- שאילתה 2: התפלגות קטגורית | תיקופי תחנות מסלקה
WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2026-02-01' AS date_to),
     source_data AS (
    SELECT v.*
    FROM dwh.dbo.va_get_mislaka_tikufim_station_report v
    CROSS JOIN params p
    WHERE v.transaction_date >= p.date_from
      AND v.transaction_date < p.date_to
),
     distribution AS (
        SELECT 'transaction_day_period'::VARCHAR(100) AS field_name,
               COALESCE(NULLIF(TRIM(transaction_day_period), ''), '[NULL/EMPTY]') AS field_value,
               COUNT(*) AS records
        FROM source_data
        GROUP BY 1, 2
        UNION ALL
        SELECT 'stop_name'::VARCHAR(100) AS field_name,
               COALESCE(NULLIF(TRIM(stop_name), ''), '[NULL/EMPTY]') AS field_value,
               COUNT(*) AS records
        FROM source_data
        GROUP BY 1, 2
     ),
     totals AS (
        SELECT field_name, SUM(records) AS total_records
        FROM distribution
        GROUP BY 1
     )
SELECT d.field_name,
       d.field_value,
       d.records,
       ROUND(100.0 * d.records / NULLIF(t.total_records, 0), 2) AS pct_records
FROM distribution d
JOIN totals t ON d.field_name = t.field_name
ORDER BY d.field_name, d.records DESC

-- שאילתה 3: סטטיסטיקה מספרית | תיקופי תחנות מסלקה
WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2026-02-01' AS date_to),
     source_data AS (
    SELECT v.*
    FROM dwh.dbo.va_get_mislaka_tikufim_station_report v
    CROSS JOIN params p
    WHERE v.transaction_date >= p.date_from
      AND v.transaction_date < p.date_to
)
SELECT 'passengers_number'::VARCHAR(100) AS field_name,
       COUNT(*) AS record_count,
       COUNT(passengers_number) AS non_null_records,
       COUNT(*) - COUNT(passengers_number) AS null_records,
       MIN(passengers_number) AS min_value,
       MAX(passengers_number) AS max_value,
       ROUND(AVG(passengers_number)::NUMERIC, 3) AS avg_value,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY passengers_number)::NUMERIC, 3) AS median_value,
       ROUND(STDDEV_SAMP(passengers_number)::NUMERIC, 3) AS stddev_value
FROM source_data

-- שאילתה 4: חריגות עסקיות | תיקופי תחנות מסלקה
WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2026-02-01' AS date_to),
     source_data AS (
    SELECT v.*
    FROM dwh.dbo.va_get_mislaka_tikufim_station_report v
    CROSS JOIN params p
    WHERE v.transaction_date >= p.date_from
      AND v.transaction_date < p.date_to
),
     anomaly_counts AS (
        SELECT COUNT(*) AS total_records,
               COALESCE(SUM(CASE WHEN stop_code IS NULL THEN 1 ELSE 0 END), 0) AS missing_stop_code_count,
               COALESCE(SUM(CASE WHEN stop_name IS NULL OR TRIM(stop_name) = '' THEN 1 ELSE 0 END), 0) AS missing_stop_name_count,
               COALESCE(SUM(CASE WHEN transaction_day_period IS NULL OR TRIM(transaction_day_period) = '' THEN 1 ELSE 0 END), 0) AS missing_period_count,
               COALESCE(SUM(CASE WHEN passengers_number IS NULL THEN 1 ELSE 0 END), 0) AS missing_passengers_count,
               COALESCE(SUM(CASE WHEN passengers_number < 0 THEN 1 ELSE 0 END), 0) AS negative_passengers_count,
               COALESCE(SUM(CASE WHEN passengers_number = 0 THEN 1 ELSE 0 END), 0) AS zero_passengers_count
        FROM source_data
     )
SELECT total_records,
       missing_stop_code_count,
       ROUND(100.0 * missing_stop_code_count / NULLIF(total_records, 0), 2) AS pct_missing_stop_code,
       missing_stop_name_count,
       ROUND(100.0 * missing_stop_name_count / NULLIF(total_records, 0), 2) AS pct_missing_stop_name,
       missing_period_count,
       ROUND(100.0 * missing_period_count / NULLIF(total_records, 0), 2) AS pct_missing_transaction_day_period,
       missing_passengers_count,
       ROUND(100.0 * missing_passengers_count / NULLIF(total_records, 0), 2) AS pct_missing_passengers_number,
       negative_passengers_count,
       ROUND(100.0 * negative_passengers_count / NULLIF(total_records, 0), 2) AS pct_negative_passengers_number,
       zero_passengers_count,
       ROUND(100.0 * zero_passengers_count / NULLIF(total_records, 0), 2) AS pct_zero_passengers_number
FROM anomaly_counts

-- שאילתה 5: כיסוי ופעילות | תיקופי תחנות מסלקה
WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2026-02-01' AS date_to),
     source_data AS (
    SELECT v.*
    FROM dwh.dbo.va_get_mislaka_tikufim_station_report v
    CROSS JOIN params p
    WHERE v.transaction_date >= p.date_from
      AND v.transaction_date < p.date_to
)
SELECT COUNT(*) AS records,
       COUNT(DISTINCT transaction_date) AS active_days,
       COUNT(DISTINCT stop_code) AS active_stations,
       COUNT(DISTINCT transaction_day_period) AS active_day_periods,
       MIN(transaction_date) AS first_seen,
       MAX(transaction_date) AS last_seen
FROM source_data

-- שאילתה 6: שינויי שיוך stop_code לשם תחנה | תיקופי תחנות מסלקה
WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2026-02-01' AS date_to),
     source_data AS (
    SELECT v.*
    FROM dwh.dbo.va_get_mislaka_tikufim_station_report v
    CROSS JOIN params p
    WHERE v.transaction_date >= p.date_from
      AND v.transaction_date < p.date_to
),
     daily_mappings AS (
        SELECT DISTINCT transaction_date, stop_code, TRIM(stop_name) AS stop_name
        FROM source_data
        WHERE stop_code IS NOT NULL AND stop_name IS NOT NULL AND TRIM(stop_name) <> ''
     ),
     transitions AS (
        SELECT transaction_date AS detected_date,
               stop_code,
               stop_name,
               LAG(transaction_date) OVER (
                   PARTITION BY DATE_TRUNC('month', transaction_date), stop_code
                   ORDER BY transaction_date
               ) AS previous_date,
               LAG(stop_name) OVER (
                   PARTITION BY DATE_TRUNC('month', transaction_date), stop_code
                   ORDER BY transaction_date
               ) AS previous_name
        FROM daily_mappings
     )
SELECT detected_date,
       previous_date,
       'stop_code -> stop_name'::VARCHAR(100) AS relationship,
       CAST(stop_code AS VARCHAR(100)) AS source_key,
       stop_name AS to_value,
       previous_name AS from_value,
       'CHANGED_PRIMARY_MAPPING'::VARCHAR(100) AS finding_type,
       1 AS records_for_target
FROM transitions
WHERE previous_name IS NOT NULL AND previous_name <> stop_name
ORDER BY source_key, detected_date


-- שאילתה 7: כפילויות לפי מפתח תחנה-תאריך-תקופה | תיקופי תחנות מסלקה
WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2026-02-01' AS date_to),
     source_data AS (
    SELECT v.*
    FROM dwh.dbo.va_get_mislaka_tikufim_station_report v
    CROSS JOIN params p
    WHERE v.transaction_date >= p.date_from
      AND v.transaction_date < p.date_to
),
     duplicate_groups AS (
        SELECT stop_code,
               transaction_date,
               transaction_day_period,
               COUNT(*) AS copies
        FROM source_data
        GROUP BY 1, 2, 3
        HAVING COUNT(*) > 1
     ),
     duplicate_summary AS (
        SELECT COUNT(*) AS duplicate_keys,
               COALESCE(SUM(copies), 0) AS duplicate_records,
               COALESCE(SUM(copies - 1), 0) AS excess_records,
               COALESCE(MAX(copies), 1) AS max_copies_per_key
        FROM duplicate_groups
     ),
     source_summary AS (
        SELECT COUNT(*) AS total_records
        FROM source_data
     )
SELECT s.total_records,
       d.duplicate_keys,
       d.duplicate_records,
       d.excess_records,
       d.max_copies_per_key,
       ROUND(100.0 * d.excess_records / NULLIF(s.total_records, 0), 2) AS pct_excess_records
FROM source_summary s
CROSS JOIN duplicate_summary d
