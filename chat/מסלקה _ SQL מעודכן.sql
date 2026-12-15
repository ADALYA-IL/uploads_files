-- שאילתה 1: פרופיל נתונים: ייחודיות ושלמות | מסלקה
-- =====================================================
-- מטרה: לבדוק לכל עמודה נבחרת כמה ערכים ייחודיים וכמה ערכים חסרים קיימים בכל חודש.
-- חישוב: COUNT(DISTINCT) אינו סופר NULL; ערך ריק בטקסט נספר כחסר.

WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2027-01-01' AS date_to),
     source_data AS
    (SELECT *
     FROM dwh.dbo.va_get_mislaka_tikufim_report v
     CROSS JOIN params p
     WHERE v.transaction_date >= p.date_from
         AND v.transaction_date < p.date_to
         AND v.transaction_type_code = 23),
     monthly AS
    (SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, COUNT(*) AS total_records, COUNT(DISTINCT agency_id) AS distinct_agency_id,
            SUM(CASE WHEN agency_id IS NULL THEN 1 ELSE 0
                END) AS missing_agency_id, COUNT(DISTINCT agencyname) AS distinct_agencyname,
            SUM(CASE WHEN (agencyname IS NULL
                           OR TRIM(agencyname)='') THEN 1 ELSE 0
                END) AS missing_agencyname, COUNT(DISTINCT cluster_id) AS distinct_cluster_id,
            SUM(CASE WHEN cluster_id IS NULL THEN 1 ELSE 0
                END) AS missing_cluster_id, COUNT(DISTINCT cluster_name) AS distinct_cluster_name,
            SUM(CASE WHEN (cluster_name IS NULL
                           OR TRIM(cluster_name)='') THEN 1 ELSE 0
                END) AS missing_cluster_name, COUNT(DISTINCT cluster_sub_id) AS distinct_cluster_sub_id,
            SUM(CASE WHEN cluster_sub_id IS NULL THEN 1 ELSE 0
                END) AS missing_cluster_sub_id, COUNT(DISTINCT office_line_id) AS distinct_office_line_id,
            SUM(CASE WHEN office_line_id IS NULL THEN 1 ELSE 0
                END) AS missing_office_line_id, COUNT(DISTINCT direction) AS distinct_direction,
            SUM(CASE WHEN direction IS NULL THEN 1 ELSE 0
                END) AS missing_direction, COUNT(DISTINCT alternative) AS distinct_alternative,
            SUM(CASE WHEN (alternative IS NULL
                           OR TRIM(alternative)='') THEN 1 ELSE 0
                END) AS missing_alternative, COUNT(DISTINCT trip_id) AS distinct_trip_id,
            SUM(CASE WHEN trip_id IS NULL THEN 1 ELSE 0
                END) AS missing_trip_id, COUNT(DISTINCT license_plate) AS distinct_license_plate,
            SUM(CASE WHEN license_plate IS NULL THEN 1 ELSE 0
                END) AS missing_license_plate, COUNT(DISTINCT card_id_bi) AS distinct_card_id_bi,
            SUM(CASE WHEN card_id_bi IS NULL THEN 1 ELSE 0
                END) AS missing_card_id_bi, COUNT(DISTINCT stop_code) AS distinct_stop_code,
            SUM(CASE WHEN stop_code IS NULL THEN 1 ELSE 0
                END) AS missing_stop_code, COUNT(DISTINCT stop_name) AS distinct_stop_name,
            SUM(CASE WHEN (stop_name IS NULL
                           OR TRIM(stop_name)='') THEN 1 ELSE 0
                END) AS missing_stop_name, COUNT(DISTINCT stop_order) AS distinct_stop_order,
            SUM(CASE WHEN stop_order IS NULL THEN 1 ELSE 0
                END) AS missing_stop_order, COUNT(DISTINCT city_code) AS distinct_city_code,
            SUM(CASE WHEN city_code IS NULL THEN 1 ELSE 0
                END) AS missing_city_code, COUNT(DISTINCT city_name) AS distinct_city_name,
            SUM(CASE WHEN (city_name IS NULL
                           OR TRIM(city_name)='') THEN 1 ELSE 0
                END) AS missing_city_name, COUNT(DISTINCT lat) AS distinct_lat,
            SUM(CASE WHEN lat IS NULL THEN 1 ELSE 0
                END) AS missing_lat, COUNT(DISTINCT long) AS distinct_long,
            SUM(CASE WHEN long IS NULL THEN 1 ELSE 0
                END) AS missing_long, COUNT(DISTINCT route_id) AS distinct_route_id,
            SUM(CASE WHEN route_id IS NULL THEN 1 ELSE 0
                END) AS missing_route_id, COUNT(DISTINCT shape_id) AS distinct_shape_id,
            SUM(CASE WHEN shape_id IS NULL THEN 1 ELSE 0
                END) AS missing_shape_id, COUNT(DISTINCT transaction_time) AS distinct_transaction_time,
            SUM(CASE WHEN (transaction_time IS NULL
                           OR TRIM(transaction_time)='') THEN 1 ELSE 0
                END) AS missing_transaction_time, COUNT(DISTINCT transaction_type_code) AS distinct_transaction_type_code,
            SUM(CASE WHEN transaction_type_code IS NULL THEN 1 ELSE 0
                END) AS missing_transaction_type_code, COUNT(DISTINCT device_type_code) AS distinct_device_type_code,
            SUM(CASE WHEN device_type_code IS NULL THEN 1 ELSE 0
                END) AS missing_device_type_code, COUNT(DISTINCT device_number) AS distinct_device_number,
            SUM(CASE WHEN device_number IS NULL THEN 1 ELSE 0
                END) AS missing_device_number, COUNT(DISTINCT validator_number) AS distinct_validator_number,
            SUM(CASE WHEN validator_number IS NULL THEN 1 ELSE 0
                END) AS missing_validator_number, COUNT(DISTINCT card_type_code) AS distinct_card_type_code,
            SUM(CASE WHEN card_type_code IS NULL THEN 1 ELSE 0
                END) AS missing_card_type_code, COUNT(DISTINCT passenger_profile_code) AS distinct_passenger_profile_code,
            SUM(CASE WHEN passenger_profile_code IS NULL THEN 1 ELSE 0
                END) AS missing_passenger_profile_code, COUNT(DISTINCT ticket_type_code) AS distinct_ticket_type_code,
            SUM(CASE WHEN ticket_type_code IS NULL THEN 1 ELSE 0
                END) AS missing_ticket_type_code, COUNT(DISTINCT journey_transfer_code) AS distinct_journey_transfer_code,
            SUM(CASE WHEN journey_transfer_code IS NULL THEN 1 ELSE 0
                END) AS missing_journey_transfer_code, COUNT(DISTINCT passengers_number) AS distinct_passengers_number,
            SUM(CASE WHEN passengers_number IS NULL THEN 1 ELSE 0
                END) AS missing_passengers_number, COUNT(DISTINCT price) AS distinct_price,
            SUM(CASE WHEN price IS NULL THEN 1 ELSE 0
                END) AS missing_price, COUNT(DISTINCT ticket_debit_amount) AS distinct_ticket_debit_amount,
            SUM(CASE WHEN ticket_debit_amount IS NULL THEN 1 ELSE 0
                END) AS missing_ticket_debit_amount, COUNT(DISTINCT mafil_tamar_code) AS distinct_mafil_tamar_code,
            SUM(CASE WHEN mafil_tamar_code IS NULL THEN 1 ELSE 0
                END) AS missing_mafil_tamar_code,
      SUM(CASE WHEN route_shortname IS NULL THEN 1 ELSE 0 END) AS missing_route_shortname,
      SUM(CASE WHEN station_version IS NULL THEN 1 ELSE 0 END) AS missing_station_version,
      SUM(CASE WHEN price_code IS NULL THEN 1 ELSE 0 END) AS missing_price_code,
      SUM(CASE WHEN agreement_type IS NULL THEN 1 ELSE 0 END) AS missing_agreement_type,
      SUM(CASE WHEN predefined_contract IS NULL OR TRIM(CAST(predefined_contract AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_predefined_contract,
      SUM(CASE WHEN sale_provider_id IS NULL THEN 1 ELSE 0 END) AS missing_sale_provider_id,
      SUM(CASE WHEN sale_provider_name IS NULL OR TRIM(CAST(sale_provider_name AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_sale_provider_name,
      SUM(CASE WHEN card_type IS NULL OR TRIM(CAST(card_type AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_card_type,
      SUM(CASE WHEN passenger_profile IS NULL OR TRIM(CAST(passenger_profile AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_passenger_profile,
      SUM(CASE WHEN stop_all_orders IS NULL OR TRIM(CAST(stop_all_orders AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_stop_all_orders,
      SUM(CASE WHEN metropolin IS NULL OR TRIM(CAST(metropolin AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_metropolin,
      SUM(CASE WHEN day_period IS NULL OR TRIM(CAST(day_period AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_day_period,
      SUM(CASE WHEN transaction_day_period IS NULL OR TRIM(CAST(transaction_day_period AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_transaction_day_period,
      SUM(CASE WHEN device_type IS NULL OR TRIM(CAST(device_type AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_device_type,
      SUM(CASE WHEN ticket_type IS NULL OR TRIM(CAST(ticket_type AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_ticket_type,
      SUM(CASE WHEN transaction_date IS NULL THEN 1 ELSE 0 END) AS missing_transaction_date,
      SUM(CASE WHEN tripstartdatetime IS NULL THEN 1 ELSE 0 END) AS missing_tripstartdatetime,
      SUM(CASE WHEN planned_trip_start_date IS NULL THEN 1 ELSE 0 END) AS missing_planned_trip_start_date,
      SUM(CASE WHEN planned_trip_start_time IS NULL OR TRIM(CAST(planned_trip_start_time AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_planned_trip_start_time,
      SUM(CASE WHEN transaction_type IS NULL OR TRIM(CAST(transaction_type AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_transaction_type,
      SUM(CASE WHEN journey_transfer IS NULL OR TRIM(CAST(journey_transfer AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_journey_transfer,
      SUM(CASE WHEN transition_price_code IS NULL THEN 1 ELSE 0 END) AS missing_transition_price_code,
      SUM(CASE WHEN using_provider_payment_amount IS NULL THEN 1 ELSE 0 END) AS missing_using_provider_payment_amount,
      SUM(CASE WHEN mafil_tamar_name IS NULL OR TRIM(CAST(mafil_tamar_name AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_mafil_tamar_name,
      SUM(CASE WHEN agency_type IS NULL OR TRIM(CAST(agency_type AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_agency_type,
      SUM(CASE WHEN line_type IS NULL OR TRIM(CAST(line_type AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_line_type,
      SUM(CASE WHEN cluster_sub_name IS NULL OR TRIM(CAST(cluster_sub_name AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_cluster_sub_name
     FROM source_data
     GROUP BY 1)
SELECT EXTRACT(YEAR
               FROM month_start)::INT AS YEAR, EXTRACT(MONTH
                                                       FROM month_start)::INT AS MONTH, total_records, distinct_agency_id,
       missing_agency_id, distinct_agencyname, missing_agencyname, distinct_cluster_id, missing_cluster_id,
       distinct_cluster_name, missing_cluster_name, distinct_cluster_sub_id, missing_cluster_sub_id, distinct_office_line_id,
       missing_office_line_id, distinct_direction, missing_direction, distinct_alternative, missing_alternative,
       distinct_trip_id, missing_trip_id, distinct_license_plate, missing_license_plate,
       distinct_card_id_bi, missing_card_id_bi, distinct_stop_code, missing_stop_code,
       distinct_stop_name, missing_stop_name, distinct_stop_order, missing_stop_order, distinct_city_code,
       missing_city_code, distinct_city_name, missing_city_name, distinct_lat, missing_lat, distinct_long, missing_long,
       distinct_route_id, missing_route_id, distinct_shape_id, missing_shape_id, distinct_transaction_time,
       missing_transaction_time, distinct_transaction_type_code, missing_transaction_type_code, distinct_device_type_code,
       missing_device_type_code, distinct_device_number, missing_device_number, distinct_validator_number,
       missing_validator_number, distinct_card_type_code, missing_card_type_code, distinct_passenger_profile_code,
       missing_passenger_profile_code, distinct_ticket_type_code, missing_ticket_type_code, distinct_journey_transfer_code,
       missing_journey_transfer_code, distinct_passengers_number, missing_passengers_number, distinct_price, missing_price,
       distinct_ticket_debit_amount, missing_ticket_debit_amount, distinct_mafil_tamar_code, missing_mafil_tamar_code,
       missing_route_shortname,
       missing_station_version,
       missing_price_code,
       missing_agreement_type,
       missing_predefined_contract,
       missing_sale_provider_id,
       missing_sale_provider_name,
       missing_card_type,
       missing_passenger_profile,
       missing_stop_all_orders,
       missing_metropolin,
       missing_day_period,
       missing_transaction_day_period,
       missing_device_type,
       missing_ticket_type,
       missing_transaction_date,
       missing_tripstartdatetime,
       missing_planned_trip_start_date,
       missing_planned_trip_start_time,
       missing_transaction_type,
       missing_journey_transfer,
       missing_transition_price_code,
       missing_using_provider_payment_amount,
       missing_mafil_tamar_name,
       missing_agency_type,
       missing_line_type,
       missing_cluster_sub_name
FROM monthly
ORDER BY month_start;

-- שאילתה 2: התפלגות עמודות קטגוריאליות | מסלקה
-- =====================================================
-- מטרה: להציג את הערכים עצמם בעמודות סטטוס וסוג ואת שכיחותם.
-- חישוב: אחוז הערך מתוך כלל הרשומות באותה עמודה ובאותו חודש.

WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2027-01-01' AS date_to),
     source_data AS
    (SELECT *
     FROM dwh.dbo.va_get_mislaka_tikufim_report v
     CROSS JOIN params p
     WHERE v.transaction_date >= p.date_from
         AND v.transaction_date < p.date_to
         AND v.transaction_type_code = 23),
     dist AS
    (SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, 'device_type'::VARCHAR(100) AS field_name,
            COALESCE(NULLIF(TRIM(CAST(device_type AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, 'journey_transfer'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(journey_transfer AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, 'ticket_type'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(ticket_type AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, 'cluster_sub_name'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(cluster_sub_name AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, 'card_type'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(card_type AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, 'passenger_profile'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(passenger_profile AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, 'agency_type'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(agency_type AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, 'line_type'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(line_type AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, 'agreement_type'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(agreement_type AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, 'predefined_contract'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(predefined_contract AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, 'price_code'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(price_code AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, 'transition_price_code'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(transition_price_code AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, 'sale_provider_name'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(sale_provider_name AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, 'mafil_tamar_name'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(mafil_tamar_name AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, 'day_period'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(day_period AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, 'transaction_day_period'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(transaction_day_period AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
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

-- שאילתה 3: סטטיסטיקה לעמודות מספריות | מסלקה
-- =====================================================
-- מטרה: להבין את טווחי הערכים ואת התפלגות המדדים הכמותיים.
-- חישוב: מינימום, מקסימום, חציון, ממוצע וסטיית תקן מדגמית; NULL אינו משתתף.

WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2027-01-01' AS date_to),
     source_data AS
    (SELECT v.*
     FROM dwh.dbo.va_get_mislaka_tikufim_report v
     CROSS JOIN params p
     WHERE v.transaction_date >= p.date_from
         AND v.transaction_date < p.date_to
         AND v.transaction_type_code = 23),
     monthly_stats AS
    (SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, 'passengers_number'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
            COUNT(passengers_number) AS non_null_records, COUNT(*) - COUNT(passengers_number) AS null_records,
            ROUND(MIN(CAST(passengers_number AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value, ROUND(MAX(CAST(passengers_number AS DOUBLE PRECISION))::NUMERIC,
                                                                                                  3) AS max_value,
            ROUND(MEDIAN(CAST(passengers_number AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(passengers_number AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value, ROUND(AVG(CAST(passengers_number AS DOUBLE PRECISION))::NUMERIC,
                                                                                                        3) AS avg_value,
            ROUND(STDDEV_SAMP(CAST(passengers_number AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, 'price'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(price) AS non_null_records, COUNT(*) - COUNT(price) AS null_records,
                      ROUND(MIN(CAST(price AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value, ROUND(MAX(CAST(price AS DOUBLE PRECISION))::NUMERIC,
                                                                                                3) AS max_value,
                      ROUND(MEDIAN(CAST(price AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(price AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value, ROUND(AVG(CAST(price AS DOUBLE PRECISION))::NUMERIC,
                                                                                                      3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(price AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, 'ticket_debit_amount'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(ticket_debit_amount) AS non_null_records, COUNT(*) - COUNT(ticket_debit_amount) AS null_records,
                      ROUND(MIN(CAST(ticket_debit_amount AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(ticket_debit_amount AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(ticket_debit_amount AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(ticket_debit_amount AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(ticket_debit_amount AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(ticket_debit_amount AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start, 'using_provider_payment_amount'::VARCHAR(100) AS field_name,
                      COUNT(*) AS total_records, COUNT(using_provider_payment_amount) AS non_null_records,
                      COUNT(*) - COUNT(using_provider_payment_amount) AS null_records,
                      ROUND(MIN(CAST(using_provider_payment_amount AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(using_provider_payment_amount AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(using_provider_payment_amount AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(using_provider_payment_amount AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(using_provider_payment_amount AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(using_provider_payment_amount AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start,
                      'lat'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(lat) AS non_null_records,
                      COUNT(*) - COUNT(lat) AS null_records,
                      ROUND(MIN(CAST(lat AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(lat AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(lat AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                      ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(lat AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(lat AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(lat AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start,
                      'long'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(long) AS non_null_records,
                      COUNT(*) - COUNT(long) AS null_records,
                      ROUND(MIN(CAST(long AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(long AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(long AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                      ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(long AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(long AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(long AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1)
SELECT EXTRACT(YEAR
               FROM month_start)::INT AS YEAR, EXTRACT(MONTH
                                                       FROM month_start)::INT AS MONTH, field_name, total_records, non_null_records,
       null_records, min_value, max_value, median_value, p80_value, avg_value, stddev_value
FROM monthly_stats
ORDER BY YEAR, MONTH, field_name;

-- שאילתה 4: חריגות עסקיות | mis
-- כל מדד נספר ברמת רשומה, פרט למדדי נסיעה/רכב/כרטיס המסומנים בנפרד.
-- סף חריגה נבחן בצורה מחמירה: גדול מ-, ולא גדול או שווה.
WITH params AS (SELECT DATE '2026-01-01' AS date_from, DATE '2027-01-01' AS date_to),
source_data AS (
    SELECT v.* FROM dwh.dbo.va_get_mislaka_tikufim_report v CROSS JOIN params p
    WHERE v.transaction_date >= p.date_from AND v.transaction_date < p.date_to
         AND v.transaction_type_code = 23
),
card_daily AS (
 SELECT transaction_date, card_id_bi, COUNT(*) AS daily_validations
 FROM source_data WHERE card_id_bi IS NOT NULL
 GROUP BY 1,2
), card_monthly AS (
 SELECT DATE_TRUNC('month',transaction_date)::DATE AS month_start,
 SUM(CASE WHEN daily_validations > 20 THEN 1 ELSE 0 END) AS card_days_over_20,
 COUNT(DISTINCT CASE WHEN daily_validations > 20 THEN card_id_bi END) AS cards_over_20
 FROM card_daily GROUP BY 1
),
monthly AS (
 SELECT DATE_TRUNC('month',transaction_date)::DATE AS month_start, COUNT(*) AS total_records,
 COUNT(DISTINCT CASE
     WHEN TRIM(CAST(agency_type AS VARCHAR(100))) = 'מפעילי אוטובוסים'
      AND agency_id IS NOT NULL
      AND REGEXP_INSTR(CAST(agency_id AS VARCHAR(100)), '^[0-9]{5}$') = 0
     THEN CAST(agency_id AS VARCHAR(100))
 END) AS invalid_bus_operator_agency_id_count,
 SUM(CASE WHEN (cluster_id = -1) THEN 1 ELSE 0 END) AS cluster_minus_one,
 SUM(CASE WHEN (cluster_sub_id = -1) THEN 1 ELSE 0 END) AS subcluster_minus_one,
 SUM(CASE WHEN (trip_id = 0) THEN 1 ELSE 0 END) AS trip_id_zero,
 SUM(CASE WHEN (lat IS NULL OR long IS NULL OR lat = 0 OR long = 0) THEN 1 ELSE 0 END) AS missing_geo,
 SUM(CASE WHEN (passengers_number <= 0) THEN 1 ELSE 0 END) AS nonpositive_passengers,
 SUM(CASE WHEN (passengers_number > 10) THEN 1 ELSE 0 END) AS passengers_over_10,
 SUM(CASE WHEN (price < 0) THEN 1 ELSE 0 END) AS negative_price,
 SUM(CASE WHEN (ticket_debit_amount < 0) THEN 1 ELSE 0 END) AS negative_debit,
 SUM(CASE WHEN (card_id_bi IS NULL) THEN 1 ELSE 0 END) AS missing_card,
 SUM(CASE WHEN (stop_code IS NULL) THEN 1 ELSE 0 END) AS missing_stop
 FROM source_data GROUP BY 1
)
SELECT EXTRACT(YEAR FROM m.month_start)::INT AS year, EXTRACT(MONTH FROM m.month_start)::INT AS month,
 m.total_records,
 m.invalid_bus_operator_agency_id_count,
 m.cluster_minus_one,
 m.subcluster_minus_one,
 m.trip_id_zero,
 m.missing_geo,
 m.nonpositive_passengers,
 m.passengers_over_10,
 m.negative_price,
 m.negative_debit,
 m.missing_card,
 m.missing_stop,
 ROUND(100.0 * m.cluster_minus_one / NULLIF(m.total_records,0),2) AS pct_cluster_minus_one,
 ROUND(100.0 * m.subcluster_minus_one / NULLIF(m.total_records,0),2) AS pct_subcluster_minus_one,
 ROUND(100.0 * m.trip_id_zero / NULLIF(m.total_records,0),2) AS pct_trip_id_zero,
 ROUND(100.0 * m.missing_geo / NULLIF(m.total_records,0),2) AS pct_missing_geo,
 ROUND(100.0 * m.nonpositive_passengers / NULLIF(m.total_records,0),2) AS pct_nonpositive_passengers,
 ROUND(100.0 * m.passengers_over_10 / NULLIF(m.total_records,0),2) AS pct_passengers_over_10,
 ROUND(100.0 * m.negative_price / NULLIF(m.total_records,0),2) AS pct_negative_price,
 ROUND(100.0 * m.negative_debit / NULLIF(m.total_records,0),2) AS pct_negative_debit,
 ROUND(100.0 * m.missing_card / NULLIF(m.total_records,0),2) AS pct_missing_card,
 ROUND(100.0 * m.missing_stop / NULLIF(m.total_records,0),2) AS pct_missing_stop,
 COALESCE(c.card_days_over_20,0) AS card_days_over_20,
 COALESCE(c.cards_over_20,0) AS cards_over_20
FROM monthly m
LEFT JOIN card_monthly c ON m.month_start = c.month_start
ORDER BY m.month_start;

-- שאילתה 5: כיסוי ורציפות | מסלקה
-- ללא מספר רכב ב-VIEW המאומת מהקובץ. נסיעות תגבור הן אומדן בלבד.
WITH params AS (SELECT DATE '2026-01-01' AS date_from, DATE '2027-01-01' AS date_to),
source_data AS (
 SELECT v.* FROM dwh.dbo.va_get_mislaka_tikufim_report v CROSS JOIN params p
 WHERE v.transaction_date >= p.date_from AND v.transaction_date < p.date_to
         AND v.transaction_type_code = 23
), tagged AS (
 SELECT *, CASE WHEN trip_id = 0 THEN
 'Z|' || CAST(transaction_date AS VARCHAR(30)) || '|' || COALESCE(CAST(agency_id AS VARCHAR(40)),'?') || '|' ||
 COALESCE(CAST(office_line_id AS VARCHAR(40)),'?') || '|' || COALESCE(CAST(direction AS VARCHAR(40)),'?') || '|' ||
 COALESCE(CAST(alternative AS VARCHAR(40)),'?')
 ELSE 'R|' || CAST(transaction_date AS VARCHAR(30)) || '|' || COALESCE(CAST(agency_id AS VARCHAR(40)),'?') || '|' ||
 COALESCE(CAST(office_line_id AS VARCHAR(40)),'?') || '|' || COALESCE(CAST(direction AS VARCHAR(40)),'?') || '|' ||
 COALESCE(CAST(alternative AS VARCHAR(40)),'?') || '|' || COALESCE(CAST(trip_id AS VARCHAR(40)),'?') END AS monitor_trip_key
 FROM source_data
), monthly AS (
 SELECT DATE_TRUNC('month',transaction_date)::DATE AS month_start,
 COUNT(*) AS validations, COUNT(DISTINCT transaction_date) AS active_days,
 COUNT(DISTINCT card_id_bi) AS active_cards,
 COUNT(DISTINCT monitor_trip_key) AS estimated_trips,
 COUNT(DISTINCT CASE WHEN trip_id = 0 THEN monitor_trip_key END) AS estimated_extra_trip_groups,
 COUNT(DISTINCT office_line_id) AS active_lines, COUNT(DISTINCT agency_id) AS active_agencies,
 COUNT(DISTINCT cluster_id) AS active_clusters, COUNT(DISTINCT stop_code) AS active_stops,
 ROUND(COUNT(*)::DECIMAL(20,3)/NULLIF(COUNT(DISTINCT monitor_trip_key),0),2) AS validations_per_estimated_trip
 FROM tagged GROUP BY 1
 ),
 coverage_entities AS (
    SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start,
       'active_lines'::VARCHAR(40) AS entity_type,
       CAST(office_line_id AS VARCHAR(256)) AS entity_id
FROM source_data
WHERE office_line_id IS NOT NULL
GROUP BY 1, 3
    UNION ALL
    SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start,
       'active_agencies'::VARCHAR(40) AS entity_type,
       CAST(agency_id AS VARCHAR(256)) AS entity_id
FROM source_data
WHERE agency_id IS NOT NULL
GROUP BY 1, 3
    UNION ALL
    SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start,
       'active_clusters'::VARCHAR(40) AS entity_type,
       CAST(cluster_id AS VARCHAR(256)) AS entity_id
FROM source_data
WHERE cluster_id IS NOT NULL
GROUP BY 1, 3
    UNION ALL
    SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start,
       'active_stops'::VARCHAR(40) AS entity_type,
       CAST(stop_code AS VARCHAR(256)) AS entity_id
FROM source_data
WHERE stop_code IS NOT NULL
GROUP BY 1, 3
)
 SELECT EXTRACT(YEAR FROM month_start)::INT AS year,
        EXTRACT(MONTH FROM month_start)::INT AS month,
        validations, active_days, active_cards, estimated_trips,
        estimated_extra_trip_groups, active_lines, active_agencies,
        active_clusters, active_stops, validations_per_estimated_trip,
        CAST(NULL AS VARCHAR(40)) AS entity_type,
        CAST(NULL AS VARCHAR(256)) AS entity_id
 FROM monthly
 UNION ALL
 SELECT EXTRACT(YEAR FROM month_start)::INT, EXTRACT(MONTH FROM month_start)::INT,
        NULL::BIGINT, NULL::BIGINT, NULL::BIGINT, NULL::BIGINT, NULL::BIGINT,
        NULL::BIGINT, NULL::BIGINT, NULL::BIGINT, NULL::BIGINT,
        NULL::DECIMAL(20,2), entity_type, entity_id
 FROM coverage_entities
 ORDER BY 1, 2, 13, 14;

-- שאילתה 6: transitions and assignments
-- בדיקת שינויי שיוך משמעותיים בלבד
WITH params AS (
    SELECT DATE '2026-01-01' AS date_from, DATE '2027-01-01' AS date_to
),
source_data AS (
    SELECT v.*
    FROM dwh.dbo.va_get_mislaka_tikufim_report v
    CROSS JOIN params p
    WHERE v.transaction_date >= p.date_from
      AND v.transaction_date < p.date_to

      AND v.transaction_type_code = 23
),
mappings AS (

SELECT transaction_date AS activity_date, 'כרטיס -> פרופיל נוסע'::VARCHAR(120) AS relationship,
       CAST(card_id_bi AS VARCHAR(120)) AS source_key,
       CAST(passenger_profile_code AS VARCHAR(120)) AS target_key,
       MAX(COALESCE(CAST(passenger_profile AS VARCHAR(200)), '[no name]')) AS target_description,
       COUNT(*) AS records
FROM source_data
WHERE card_id_bi IS NOT NULL AND passenger_profile_code IS NOT NULL
GROUP BY 1,2,3,4
UNION ALL
SELECT transaction_date, 'שם תחנה -> קוד תחנה'::VARCHAR(120),
       TRIM(CAST(stop_name AS VARCHAR(120))), CAST(stop_code AS VARCHAR(120)),
       MAX(CAST(stop_name AS VARCHAR(200))), COUNT(*)
FROM source_data
WHERE stop_name IS NOT NULL AND stop_code IS NOT NULL
GROUP BY 1,2,3,4
UNION ALL
SELECT transaction_date, 'קוד תחנה -> שם תחנה'::VARCHAR(120),
       CAST(stop_code AS VARCHAR(120)), TRIM(CAST(stop_name AS VARCHAR(120))),
       MAX(CAST(stop_name AS VARCHAR(200))), COUNT(*)
FROM source_data
WHERE stop_code IS NOT NULL AND stop_name IS NOT NULL
GROUP BY 1,2,3,4
UNION ALL
SELECT transaction_date, 'קוד תחנה -> יישוב'::VARCHAR(120),
       CAST(stop_code AS VARCHAR(120)), CAST(city_code AS VARCHAR(120)),
       MAX(COALESCE(CAST(city_name AS VARCHAR(200)), '[no name]')), COUNT(*)
FROM source_data
WHERE stop_code IS NOT NULL AND city_code IS NOT NULL
GROUP BY 1,2,3,4
UNION ALL
SELECT transaction_date, 'מקט קו -> מפעיל'::VARCHAR(120),
       CAST(office_line_id AS VARCHAR(120)), CAST(agency_id AS VARCHAR(120)),
       MAX(COALESCE(CAST(agencyname AS VARCHAR(200)), '[no name]')), COUNT(*)
FROM source_data
WHERE office_line_id IS NOT NULL AND agency_id IS NOT NULL
GROUP BY 1,2,3,4
UNION ALL
SELECT transaction_date, 'רכב -> מפעיל'::VARCHAR(120),
       CAST(license_plate AS VARCHAR(120)), CAST(agency_id AS VARCHAR(120)),
       MAX(COALESCE(CAST(agencyname AS VARCHAR(200)), '[no name]')), COUNT(*)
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


-- שאילתה 7: בדיקת כפילויות לפי מפתח עסקי | מסלקה
-- =====================================================
-- מטרה: לאתר קבוצות רשומות בעלות אותו מפתח עסקי.
-- חישוב: excess_records = סכום (copies - 1) בקבוצות עם יותר מרשומה אחת.
-- מפתח עסקי: card_id_bi + transaction_date + transaction_time + trip_id + office_line_id + stop_code + device_number
-- רשומות עם trip_id=0 מוחרגות מבדיקת הכפילויות.

WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2027-01-01' AS date_to),
     source_data AS
    (SELECT *
     FROM dwh.dbo.va_get_mislaka_tikufim_report v
     CROSS JOIN params p
     WHERE v.transaction_date >= p.date_from
         AND v.transaction_date < p.date_to
         AND v.transaction_type_code = 23),
     groups AS
    (SELECT DATE_TRUNC('month', transaction_date)::DATE AS month_start,card_id_bi, transaction_date, transaction_time, trip_id, office_line_id, stop_code, device_number,
            COUNT(*) AS copies
     FROM source_data
     WHERE card_id_bi IS NOT NULL
         AND transaction_date IS NOT NULL
         AND transaction_time IS NOT NULL
         AND trip_id IS NOT NULL
         AND trip_id <> 0
         AND office_line_id IS NOT NULL
         AND stop_code IS NOT NULL
         AND device_number IS NOT NULL
     GROUP BY 1,2, 3, 4, 5, 6, 7, 8),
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
       NULL::VARCHAR(256) AS card_id_bi,
       NULL::VARCHAR(256) AS transaction_date,
       NULL::VARCHAR(256) AS transaction_time,
       NULL::VARCHAR(256) AS trip_id,
       NULL::VARCHAR(256) AS office_line_id,
       NULL::VARCHAR(256) AS stop_code,
       NULL::VARCHAR(256) AS device_number,
       NULL::BIGINT AS copies
FROM monthly
UNION ALL
SELECT EXTRACT(YEAR FROM month_start)::INT, EXTRACT(MONTH FROM month_start)::INT,
       NULL::BIGINT, NULL::BIGINT, NULL::BIGINT, NULL::BIGINT,
       NULL::BIGINT, NULL::DECIMAL(20,2),
       'DUPLICATE_KEY'::VARCHAR(20),
       CAST(card_id_bi AS VARCHAR(256)),
       CAST(transaction_date AS VARCHAR(256)),
       CAST(transaction_time AS VARCHAR(256)),
       CAST(trip_id AS VARCHAR(256)),
       CAST(office_line_id AS VARCHAR(256)),
       CAST(stop_code AS VARCHAR(256)),
       CAST(device_number AS VARCHAR(256)),
       copies
FROM groups
WHERE copies > 1
ORDER BY 1, 2, 9, 10, 11, 12, 13, 14, 15, 16;
