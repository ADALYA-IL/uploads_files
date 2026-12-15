-- שאילתה 1: פרופיל נתונים: ייחודיות ושלמות | רישוי וביצוע
-- =====================================================
-- מטרה: לבדוק לכל עמודה נבחרת כמה ערכים ייחודיים וכמה ערכים חסרים קיימים בכל חודש.
-- חישוב: COUNT(DISTINCT) אינו סופר NULL; ערך ריק בטקסט נספר כחסר.

WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2027-01-01' AS date_to),
     source_data AS
    (SELECT *
     FROM dwh.dbo.va_get_rishui_bitzua_trip v
     CROSS JOIN params p
     WHERE v.trip_start_date >= p.date_from
         AND v.trip_start_date < p.date_to),
     station_codes AS
    (SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start,
            CAST(origin_stop_code AS VARCHAR(256)) AS stop_code
     FROM source_data
     WHERE origin_stop_code IS NOT NULL
     UNION
     SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start,
            CAST(destination_stop_code AS VARCHAR(256)) AS stop_code
     FROM source_data
     WHERE destination_stop_code IS NOT NULL),
     station_counts AS
    (SELECT month_start, COUNT(*) AS distinct_stop_code
     FROM station_codes
     GROUP BY 1),
     city_codes AS
    (SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start,
            CAST(origin_city_code AS VARCHAR(256)) AS city_code
     FROM source_data
     WHERE origin_city_code IS NOT NULL
     UNION
     SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start,
            CAST(destination_city_code AS VARCHAR(256)) AS city_code
     FROM source_data
     WHERE destination_city_code IS NOT NULL),
     city_counts AS
    (SELECT month_start, COUNT(*) AS distinct_city_code
     FROM city_codes
     GROUP BY 1),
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
                END) AS missing_trip_id, COUNT(DISTINCT license_plate) AS distinct_license_plate,
            SUM(CASE WHEN (license_plate IS NULL
                           OR TRIM(license_plate)='') THEN 1 ELSE 0
                END) AS missing_license_plate, COUNT(DISTINCT trip_start_time) AS distinct_trip_start_time,
            SUM(CASE WHEN (trip_start_time IS NULL
                           OR TRIM(trip_start_time)='') THEN 1 ELSE 0
                END) AS missing_trip_start_time, COUNT(DISTINCT trip_start_date_time) AS distinct_trip_start_date_time,
            SUM(CASE WHEN trip_start_date_time IS NULL THEN 1 ELSE 0
                END) AS missing_trip_start_date_time, COUNT(DISTINCT trip_end_date_time) AS distinct_trip_end_date_time,
            SUM(CASE WHEN trip_end_date_time IS NULL THEN 1 ELSE 0
                END) AS missing_trip_end_date_time, COUNT(DISTINCT schedule_status) AS distinct_schedule_status,
            SUM(CASE WHEN (schedule_status IS NULL
                           OR TRIM(schedule_status)='') THEN 1 ELSE 0
                END) AS missing_schedule_status, COUNT(DISTINCT schedule_status_group) AS distinct_schedule_status_group,
            SUM(CASE WHEN (schedule_status_group IS NULL
                           OR TRIM(schedule_status_group)='') THEN 1 ELSE 0
                END) AS missing_schedule_status_group, COUNT(DISTINCT control_schedule_status) AS distinct_control_schedule_status,
            SUM(CASE WHEN (control_schedule_status IS NULL
                           OR TRIM(control_schedule_status)='') THEN 1 ELSE 0
                END) AS missing_control_schedule_status, COUNT(DISTINCT finance_status_for_trip) AS distinct_finance_status_for_trip,
            SUM(CASE WHEN (finance_status_for_trip IS NULL
                           OR TRIM(finance_status_for_trip)='') THEN 1 ELSE 0
                END) AS missing_finance_status_for_trip, COUNT(DISTINCT data_source_for_trip) AS distinct_data_source_for_trip,
            SUM(CASE WHEN (data_source_for_trip IS NULL
                           OR TRIM(data_source_for_trip)='') THEN 1 ELSE 0
                END) AS missing_data_source_for_trip, COUNT(DISTINCT vehicle_authorization) AS distinct_vehicle_authorization,
            SUM(CASE WHEN (vehicle_authorization IS NULL
                           OR TRIM(vehicle_authorization)='') THEN 1 ELSE 0
                END) AS missing_vehicle_authorization, COUNT(DISTINCT vehicle_ajustment) AS distinct_vehicle_ajustment,
            SUM(CASE WHEN (vehicle_ajustment IS NULL
                           OR TRIM(vehicle_ajustment)='') THEN 1 ELSE 0
                END) AS missing_vehicle_ajustment, COUNT(DISTINCT ownership_type_nm) AS distinct_ownership_type_nm,
            SUM(CASE WHEN (ownership_type_nm IS NULL
                           OR TRIM(ownership_type_nm)='') THEN 1 ELSE 0
                END) AS missing_ownership_type_nm, COUNT(DISTINCT origin_stop_code) AS distinct_origin_stop_code,
            SUM(CASE WHEN origin_stop_code IS NULL THEN 1 ELSE 0
                END) AS missing_origin_stop_code, COUNT(DISTINCT destination_stop_code) AS distinct_destination_stop_code,
            SUM(CASE WHEN destination_stop_code IS NULL THEN 1 ELSE 0
                END) AS missing_destination_stop_code, COUNT(DISTINCT distance_percent) AS distinct_distance_percent,
            SUM(CASE WHEN distance_percent IS NULL THEN 1 ELSE 0
                END) AS missing_distance_percent, COUNT(DISTINCT duration_minute) AS distinct_duration_minute,
            SUM(CASE WHEN duration_minute IS NULL THEN 1 ELSE 0
                END) AS missing_duration_minute, COUNT(DISTINCT fine) AS distinct_fine,
            SUM(CASE WHEN fine IS NULL THEN 1 ELSE 0
                END) AS missing_fine, COUNT(DISTINCT route_id) AS distinct_route_id,
            SUM(CASE WHEN route_id IS NULL THEN 1 ELSE 0
                END) AS missing_route_id, COUNT(DISTINCT shape_id) AS distinct_shape_id,
            SUM(CASE WHEN shape_id IS NULL THEN 1 ELSE 0
                END) AS missing_shape_id,
      SUM(CASE WHEN trip_start_date IS NULL THEN 1 ELSE 0 END) AS missing_trip_start_date,
      SUM(CASE WHEN trip_source_date IS NULL THEN 1 ELSE 0 END) AS missing_trip_source_date,
      SUM(CASE WHEN trip_source_time IS NULL OR TRIM(CAST(trip_source_time AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_trip_source_time,
      SUM(CASE WHEN agency_type IS NULL OR TRIM(CAST(agency_type AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_agency_type,
      SUM(CASE WHEN route_short_name IS NULL THEN 1 ELSE 0 END) AS missing_route_short_name,
      SUM(CASE WHEN finance_status_for_trip_reason IS NULL OR TRIM(CAST(finance_status_for_trip_reason AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_finance_status_for_trip_reason,
      SUM(CASE WHEN event_with_out_exception IS NULL THEN 1 ELSE 0 END) AS missing_event_with_out_exception,
      SUM(CASE WHEN origin_city_code IS NULL THEN 1 ELSE 0 END) AS missing_origin_city_code,
      SUM(CASE WHEN origin_city_name IS NULL OR TRIM(CAST(origin_city_name AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_origin_city_name,
      SUM(CASE WHEN metropolin IS NULL OR TRIM(CAST(metropolin AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_metropolin,
      SUM(CASE WHEN destination_city_code IS NULL THEN 1 ELSE 0 END) AS missing_destination_city_code,
      SUM(CASE WHEN destination_city_name IS NULL OR TRIM(CAST(destination_city_name AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_destination_city_name,
      SUM(CASE WHEN mot_origin_stop_code IS NULL THEN 1 ELSE 0 END) AS missing_mot_origin_stop_code,
      SUM(CASE WHEN mot_origin_stop_name IS NULL OR TRIM(CAST(mot_origin_stop_name AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_mot_origin_stop_name,
      SUM(CASE WHEN mot_destination_stop_code IS NULL THEN 1 ELSE 0 END) AS missing_mot_destination_stop_code,
      SUM(CASE WHEN mot_destination_stop_name IS NULL OR TRIM(CAST(mot_destination_stop_name AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_mot_destination_stop_name,
      SUM(CASE WHEN origin_stop_name IS NULL OR TRIM(CAST(origin_stop_name AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_origin_stop_name,
      SUM(CASE WHEN destination_stop_name IS NULL OR TRIM(CAST(destination_stop_name AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_destination_stop_name,
      SUM(CASE WHEN status_departure_arrival IS NULL OR TRIM(CAST(status_departure_arrival AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_status_departure_arrival,
      SUM(CASE WHEN duration IS NULL OR TRIM(CAST(duration AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_duration,
      SUM(CASE WHEN duration_diff IS NULL OR TRIM(CAST(duration_diff AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_duration_diff,
      SUM(CASE WHEN mot_next_trip IS NULL THEN 1 ELSE 0 END) AS missing_mot_next_trip,
      SUM(CASE WHEN if_trip_start_time_bigger_then_mot_next_trip IS NULL OR TRIM(CAST(if_trip_start_time_bigger_then_mot_next_trip AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_if_trip_start_time_bigger_then_mot_next_trip,
      SUM(CASE WHEN trip_start_date_time_history IS NULL THEN 1 ELSE 0 END) AS missing_trip_start_date_time_history,
      SUM(CASE WHEN trip_end_date_time_history IS NULL THEN 1 ELSE 0 END) AS missing_trip_end_date_time_history,
      SUM(CASE WHEN last_recive_date_time IS NULL THEN 1 ELSE 0 END) AS missing_last_recive_date_time,
      SUM(CASE WHEN history_update_date_time IS NULL THEN 1 ELSE 0 END) AS missing_history_update_date_time,
      SUM(CASE WHEN bitzua_rt_first_stop IS NULL THEN 1 ELSE 0 END) AS missing_bitzua_rt_first_stop,
      SUM(CASE WHEN bitzua_rt_last_stop IS NULL THEN 1 ELSE 0 END) AS missing_bitzua_rt_last_stop,
      SUM(CASE WHEN bitzua_rt_bitzua_stop_count IS NULL THEN 1 ELSE 0 END) AS missing_bitzua_rt_bitzua_stop_count,
      SUM(CASE WHEN bitzua_mot_stop_count IS NULL THEN 1 ELSE 0 END) AS missing_bitzua_mot_stop_count,
      SUM(CASE WHEN distance_km IS NULL THEN 1 ELSE 0 END) AS missing_distance_km,
      SUM(CASE WHEN distance_metr IS NULL THEN 1 ELSE 0 END) AS missing_distance_metr,
      SUM(CASE WHEN distance_deviation_percent IS NULL THEN 1 ELSE 0 END) AS missing_distance_deviation_percent,
      SUM(CASE WHEN route_exclusivity IS NULL OR TRIM(CAST(route_exclusivity AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_route_exclusivity,
      SUM(CASE WHEN feeder_lines_in_hour IS NULL THEN 1 ELSE 0 END) AS missing_feeder_lines_in_hour,
      SUM(CASE WHEN mot_vehicle_type IS NULL OR TRIM(CAST(mot_vehicle_type AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_mot_vehicle_type,
      SUM(CASE WHEN flexible_service_status IS NULL OR TRIM(CAST(flexible_service_status AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_flexible_service_status,
      SUM(CASE WHEN mot_vehicle_size IS NULL OR TRIM(CAST(mot_vehicle_size AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_mot_vehicle_size,
      SUM(CASE WHEN vehicle_type IS NULL OR TRIM(CAST(vehicle_type AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_vehicle_type,
      SUM(CASE WHEN bus_size IS NULL OR TRIM(CAST(bus_size AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_bus_size,
      SUM(CASE WHEN stone_proof_status IS NULL OR TRIM(CAST(stone_proof_status AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_stone_proof_status,
      SUM(CASE WHEN fire_proof_status IS NULL OR TRIM(CAST(fire_proof_status AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_fire_proof_status,
      SUM(CASE WHEN eh_id_request IS NULL THEN 1 ELSE 0 END) AS missing_eh_id_request,
      SUM(CASE WHEN eh_id_request_item IS NULL THEN 1 ELSE 0 END) AS missing_eh_id_request_item,
      SUM(CASE WHEN event_calendar_from_date IS NULL THEN 1 ELSE 0 END) AS missing_event_calendar_from_date,
      SUM(CASE WHEN event_calendar_to_date IS NULL THEN 1 ELSE 0 END) AS missing_event_calendar_to_date,
      SUM(CASE WHEN event_calendar IS NULL OR TRIM(CAST(event_calendar AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_event_calendar,
      SUM(CASE WHEN linked_passenger_count_ind IS NULL OR TRIM(CAST(linked_passenger_count_ind AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_linked_passenger_count_ind,
      SUM(CASE WHEN passenger_count_start_time IS NULL THEN 1 ELSE 0 END) AS missing_passenger_count_start_time,
      SUM(CASE WHEN passenger_count_stop_sequence IS NULL THEN 1 ELSE 0 END) AS missing_passenger_count_stop_sequence,
      SUM(CASE WHEN passenger_count_passengers_up IS NULL THEN 1 ELSE 0 END) AS missing_passenger_count_passengers_up,
      SUM(CASE WHEN passanger_count_passengers_down IS NULL THEN 1 ELSE 0 END) AS missing_passanger_count_passengers_down,
      SUM(CASE WHEN bus_fleet_start_date IS NULL THEN 1 ELSE 0 END) AS missing_bus_fleet_start_date,
      SUM(CASE WHEN bus_fleet_end_date IS NULL THEN 1 ELSE 0 END) AS missing_bus_fleet_end_date,
      SUM(CASE WHEN schedule_details IS NULL OR TRIM(CAST(schedule_details AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_schedule_details,
      SUM(CASE WHEN bh_id_request_id_request_item_luz IS NULL OR TRIM(CAST(bh_id_request_id_request_item_luz AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_bh_id_request_id_request_item_luz,
      SUM(CASE WHEN bh_request_violation_luz_cd IS NULL THEN 1 ELSE 0 END) AS missing_bh_request_violation_luz_cd,
      SUM(CASE WHEN bh_request_violation_luz_nm IS NULL OR TRIM(CAST(bh_request_violation_luz_nm AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_bh_request_violation_luz_nm,
      SUM(CASE WHEN bh_hatamat_rechev_kav_nm IS NULL OR TRIM(CAST(bh_hatamat_rechev_kav_nm AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_bh_hatamat_rechev_kav_nm,
      SUM(CASE WHEN bh_id_request_id_request_item_hatama IS NULL OR TRIM(CAST(bh_id_request_id_request_item_hatama AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_bh_id_request_id_request_item_hatama,
      SUM(CASE WHEN bh_request_violation_hatama_cd IS NULL THEN 1 ELSE 0 END) AS missing_bh_request_violation_hatama_cd,
      SUM(CASE WHEN bh_request_violation_hatama_nm IS NULL OR TRIM(CAST(bh_request_violation_hatama_nm AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_bh_request_violation_hatama_nm,
      SUM(CASE WHEN bh_rechev_murshe_nm IS NULL OR TRIM(CAST(bh_rechev_murshe_nm AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_bh_rechev_murshe_nm,
      SUM(CASE WHEN bh_id_request_id_request_item_murshe IS NULL OR TRIM(CAST(bh_id_request_id_request_item_murshe AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_bh_id_request_id_request_item_murshe,
      SUM(CASE WHEN bh_request_violation_murshe_cd IS NULL THEN 1 ELSE 0 END) AS missing_bh_request_violation_murshe_cd,
      SUM(CASE WHEN bh_request_violation_murshe_nm IS NULL OR TRIM(CAST(bh_request_violation_murshe_nm AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_bh_request_violation_murshe_nm,
      SUM(CASE WHEN flexible_helki_in_nm IS NULL OR TRIM(CAST(flexible_helki_in_nm AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_flexible_helki_in_nm,
      SUM(CASE WHEN rishui_bitzua_departure_second_diff IS NULL THEN 1 ELSE 0 END) AS missing_rishui_bitzua_departure_second_diff,
      SUM(CASE WHEN line_type_nm IS NULL OR TRIM(CAST(line_type_nm AS VARCHAR(65535))) = '' THEN 1 ELSE 0 END) AS missing_line_type_nm
     FROM source_data
     GROUP BY 1)
SELECT EXTRACT(YEAR
               FROM month_start)::INT AS YEAR, EXTRACT(MONTH
                                                       FROM month_start)::INT AS MONTH, total_records, distinct_agency_id,
       missing_agency_id, distinct_agency_name, missing_agency_name, distinct_cluster_id, missing_cluster_id,
       distinct_cluster_name, missing_cluster_name, distinct_office_line_id, missing_office_line_id, distinct_direction,
       missing_direction, distinct_alternative, missing_alternative, distinct_trip_id, missing_trip_id,
       distinct_license_plate, missing_license_plate, distinct_trip_start_time, missing_trip_start_time,
       distinct_trip_start_date_time, missing_trip_start_date_time, distinct_trip_end_date_time, missing_trip_end_date_time,
       distinct_schedule_status, missing_schedule_status, distinct_schedule_status_group, missing_schedule_status_group,
       distinct_control_schedule_status, missing_control_schedule_status, distinct_finance_status_for_trip,
       missing_finance_status_for_trip, distinct_data_source_for_trip, missing_data_source_for_trip, distinct_vehicle_authorization,
       missing_vehicle_authorization, distinct_vehicle_ajustment, missing_vehicle_ajustment, distinct_ownership_type_nm,
       missing_ownership_type_nm, distinct_origin_stop_code, missing_origin_stop_code, distinct_destination_stop_code,
       missing_destination_stop_code, distinct_distance_percent, missing_distance_percent, distinct_duration_minute,
       missing_duration_minute, distinct_fine, missing_fine, distinct_route_id, missing_route_id, distinct_shape_id,
       missing_shape_id,
       missing_trip_start_date,
       missing_trip_source_date,
       missing_trip_source_time,
       missing_agency_type,
       missing_route_short_name,
       missing_finance_status_for_trip_reason,
       missing_event_with_out_exception,
       missing_origin_city_code,
       missing_origin_city_name,
       missing_metropolin,
       missing_destination_city_code,
       missing_destination_city_name,
       missing_mot_origin_stop_code,
       missing_mot_origin_stop_name,
       missing_mot_destination_stop_code,
       missing_mot_destination_stop_name,
       missing_origin_stop_name,
       missing_destination_stop_name,
       missing_status_departure_arrival,
       missing_duration,
       missing_duration_diff,
       missing_mot_next_trip,
       missing_if_trip_start_time_bigger_then_mot_next_trip,
       missing_trip_start_date_time_history,
       missing_trip_end_date_time_history,
       missing_last_recive_date_time,
       missing_history_update_date_time,
       missing_bitzua_rt_first_stop,
       missing_bitzua_rt_last_stop,
       missing_bitzua_rt_bitzua_stop_count,
       missing_bitzua_mot_stop_count,
       missing_distance_km,
       missing_distance_metr,
       missing_distance_deviation_percent,
       missing_route_exclusivity,
       missing_feeder_lines_in_hour,
       missing_mot_vehicle_type,
       missing_flexible_service_status,
       missing_mot_vehicle_size,
       missing_vehicle_type,
       missing_bus_size,
       missing_stone_proof_status,
       missing_fire_proof_status,
       missing_eh_id_request,
       missing_eh_id_request_item,
       missing_event_calendar_from_date,
       missing_event_calendar_to_date,
       missing_event_calendar,
       missing_linked_passenger_count_ind,
       missing_passenger_count_start_time,
       missing_passenger_count_stop_sequence,
       missing_passenger_count_passengers_up,
       missing_passanger_count_passengers_down,
       missing_bus_fleet_start_date,
       missing_bus_fleet_end_date,
       missing_schedule_details,
       missing_bh_id_request_id_request_item_luz,
       missing_bh_request_violation_luz_cd,
       missing_bh_request_violation_luz_nm,
       missing_bh_hatamat_rechev_kav_nm,
       missing_bh_id_request_id_request_item_hatama,
       missing_bh_request_violation_hatama_cd,
       missing_bh_request_violation_hatama_nm,
       missing_bh_rechev_murshe_nm,
       missing_bh_id_request_id_request_item_murshe,
       missing_bh_request_violation_murshe_cd,
       missing_bh_request_violation_murshe_nm,
       missing_flexible_helki_in_nm,
       missing_rishui_bitzua_departure_second_diff,
       missing_line_type_nm,
       COALESCE(station_counts.distinct_stop_code, 0) AS distinct_stop_code,
       COALESCE(city_counts.distinct_city_code, 0) AS distinct_city_code
FROM monthly
LEFT JOIN station_counts USING (month_start)
LEFT JOIN city_counts USING (month_start)
ORDER BY month_start;

-- שאילתה 2: התפלגות עמודות קטגוריאליות | רישוי וביצוע
-- =====================================================
-- מטרה: להציג את הערכים עצמם בעמודות סטטוס וסוג ואת שכיחותם.
-- חישוב: אחוז הערך מתוך כלל הרשומות באותה עמודה ובאותו חודש.

WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2027-01-01' AS date_to),
     source_data AS
    (SELECT *
     FROM dwh.dbo.va_get_rishui_bitzua_trip v
     CROSS JOIN params p
     WHERE v.trip_start_date >= p.date_from
         AND v.trip_start_date < p.date_to),
     dist AS
    (SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'schedule_status'::VARCHAR(100) AS field_name,
            COALESCE(NULLIF(TRIM(CAST(schedule_status AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'schedule_status_group'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(schedule_status_group AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'control_schedule_status'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(control_schedule_status AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'finance_status_for_trip'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(finance_status_for_trip AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'data_source_for_trip'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(data_source_for_trip AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'vehicle_authorization'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(vehicle_authorization AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'vehicle_ajustment'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(vehicle_ajustment AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'ownership_type_nm'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(ownership_type_nm AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'agency_type'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(agency_type AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'finance_status_for_trip_reason'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(finance_status_for_trip_reason AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'event_with_out_exception'::VARCHAR(100) AS field_name,
                      CASE WHEN event_with_out_exception = 1 THEN 'yes'
                           WHEN event_with_out_exception = 0 THEN 'no'
                           ELSE COALESCE(CAST(event_with_out_exception AS VARCHAR(256)), '[NULL/EMPTY]')
                      END AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'event_calendar'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(event_calendar AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'linked_passenger_count_ind'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(linked_passenger_count_ind AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'status_departure_arrival'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(status_departure_arrival AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'flexible_service_status'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(flexible_service_status AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'stone_proof_status'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(stone_proof_status AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'fire_proof_status'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(fire_proof_status AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'line_type_nm'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(line_type_nm AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'mot_vehicle_type'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(mot_vehicle_type AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'vehicle_type'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(vehicle_type AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
     FROM source_data
     GROUP BY 1,2,3
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'bus_size'::VARCHAR(100) AS field_name,
                      COALESCE(NULLIF(TRIM(CAST(bus_size AS VARCHAR(256))), ''), '[NULL/EMPTY]') AS field_value, COUNT(*) AS records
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

-- שאילתה 3: סטטיסטיקה לעמודות מספריות | רישוי וביצוע
-- =====================================================
-- מטרה: להבין את טווחי הערכים ואת התפלגות המדדים הכמותיים.
-- חישוב: מינימום, מקסימום, חציון, ממוצע וסטיית תקן מדגמית; NULL אינו משתתף.

WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2027-01-01' AS date_to),
     source_data AS
    (SELECT v.*
     FROM dwh.dbo.va_get_rishui_bitzua_trip v
     CROSS JOIN params p
     WHERE v.trip_start_date >= p.date_from
         AND v.trip_start_date < p.date_to),
     monthly_stats AS
    (SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'duration_minute'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
            COUNT(duration_minute) AS non_null_records, COUNT(*) - COUNT(duration_minute) AS null_records,
            ROUND(MIN(CAST(duration_minute AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value, ROUND(MAX(CAST(duration_minute AS DOUBLE PRECISION))::NUMERIC,
                                                                                                3) AS max_value,
            ROUND(MEDIAN(CAST(duration_minute AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(duration_minute AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value, ROUND(AVG(CAST(duration_minute AS DOUBLE PRECISION))::NUMERIC,
                                                                                                      3) AS avg_value,
            ROUND(STDDEV_SAMP(CAST(duration_minute AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'distance_km'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(distance_km) AS non_null_records, COUNT(*) - COUNT(distance_km) AS null_records,
                      ROUND(MIN(CAST(distance_km AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value, ROUND(MAX(CAST(distance_km AS DOUBLE PRECISION))::NUMERIC,
                                                                                                      3) AS max_value,
                      ROUND(MEDIAN(CAST(distance_km AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(distance_km AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value, ROUND(AVG(CAST(distance_km AS DOUBLE PRECISION))::NUMERIC,

                                                                                                            3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(distance_km AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'distance_metr'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(distance_metr) AS non_null_records, COUNT(*) - COUNT(distance_metr) AS null_records,
                      ROUND(MIN(CAST(distance_metr AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value, ROUND(MAX(CAST(distance_metr AS DOUBLE PRECISION))::NUMERIC,
                                                                                                        3) AS max_value,
                      ROUND(MEDIAN(CAST(distance_metr AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(distance_metr AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value, ROUND(AVG(CAST(distance_metr AS DOUBLE PRECISION))::NUMERIC,

                                                                                                              3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(distance_metr AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'distance_percent'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(distance_percent) AS non_null_records, COUNT(*) - COUNT(distance_percent) AS null_records,
                      ROUND(MIN(CAST(distance_percent AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value, ROUND(MAX(CAST(distance_percent AS DOUBLE PRECISION))::NUMERIC,

                                                                                                           3) AS max_value,
                      ROUND(MEDIAN(CAST(distance_percent AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(distance_percent AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value, ROUND(AVG(CAST(distance_percent AS DOUBLE PRECISION))::NUMERIC,

                                                                                                                 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(distance_percent AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'distance_deviation_percent'::VARCHAR(100) AS field_name,
                      COUNT(*) AS total_records, COUNT(distance_deviation_percent) AS non_null_records,
                      COUNT(*) - COUNT(distance_deviation_percent) AS null_records,
                      ROUND(MIN(CAST(distance_deviation_percent AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(distance_deviation_percent AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(distance_deviation_percent AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(distance_deviation_percent AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(distance_deviation_percent AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(distance_deviation_percent AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'fine'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(fine) AS non_null_records, COUNT(*) - COUNT(fine) AS null_records,
                      ROUND(MIN(CAST(fine AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value, ROUND(MAX(CAST(fine AS DOUBLE PRECISION))::NUMERIC,
                                                                                               3) AS max_value,
                      ROUND(MEDIAN(CAST(fine AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(fine AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value, ROUND(AVG(CAST(fine AS DOUBLE PRECISION))::NUMERIC,
                                                                                                     3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(fine AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'rishui_bitzua_departure_second_diff'::VARCHAR(100) AS field_name,
                      COUNT(*) AS total_records, COUNT(rishui_bitzua_departure_second_diff) AS non_null_records,
                      COUNT(*) - COUNT(rishui_bitzua_departure_second_diff) AS null_records,
                      ROUND(MIN(CAST(rishui_bitzua_departure_second_diff AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(rishui_bitzua_departure_second_diff AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(rishui_bitzua_departure_second_diff AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(rishui_bitzua_departure_second_diff AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(rishui_bitzua_departure_second_diff AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(rishui_bitzua_departure_second_diff AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, 'bitzua_rt_bitzua_stop_count'::VARCHAR(100) AS field_name,
                      COUNT(*) AS total_records, COUNT(bitzua_rt_bitzua_stop_count) AS non_null_records,
                      COUNT(*) - COUNT(bitzua_rt_bitzua_stop_count) AS null_records,
                      ROUND(MIN(CAST(bitzua_rt_bitzua_stop_count AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(bitzua_rt_bitzua_stop_count AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(bitzua_rt_bitzua_stop_count AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                         ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(bitzua_rt_bitzua_stop_count AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(bitzua_rt_bitzua_stop_count AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(bitzua_rt_bitzua_stop_count AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start,
                      'bitzua_rt_first_stop'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(bitzua_rt_first_stop) AS non_null_records,
                      COUNT(*) - COUNT(bitzua_rt_first_stop) AS null_records,
                      ROUND(MIN(CAST(bitzua_rt_first_stop AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(bitzua_rt_first_stop AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(bitzua_rt_first_stop AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                      ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(bitzua_rt_first_stop AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(bitzua_rt_first_stop AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(bitzua_rt_first_stop AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start,
                      'bitzua_rt_last_stop'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(bitzua_rt_last_stop) AS non_null_records,
                      COUNT(*) - COUNT(bitzua_rt_last_stop) AS null_records,
                      ROUND(MIN(CAST(bitzua_rt_last_stop AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(bitzua_rt_last_stop AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(bitzua_rt_last_stop AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                      ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(bitzua_rt_last_stop AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(bitzua_rt_last_stop AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(bitzua_rt_last_stop AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start,
                      'bitzua_mot_stop_count'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(bitzua_mot_stop_count) AS non_null_records,
                      COUNT(*) - COUNT(bitzua_mot_stop_count) AS null_records,
                      ROUND(MIN(CAST(bitzua_mot_stop_count AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(bitzua_mot_stop_count AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(bitzua_mot_stop_count AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                      ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(bitzua_mot_stop_count AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(bitzua_mot_stop_count AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(bitzua_mot_stop_count AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start,
                      'feeder_lines_in_hour'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(feeder_lines_in_hour) AS non_null_records,
                      COUNT(*) - COUNT(feeder_lines_in_hour) AS null_records,
                      ROUND(MIN(CAST(feeder_lines_in_hour AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(feeder_lines_in_hour AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(feeder_lines_in_hour AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                      ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(feeder_lines_in_hour AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(feeder_lines_in_hour AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(feeder_lines_in_hour AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start,
                      'passenger_count_stop_sequence'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(passenger_count_stop_sequence) AS non_null_records,
                      COUNT(*) - COUNT(passenger_count_stop_sequence) AS null_records,
                      ROUND(MIN(CAST(passenger_count_stop_sequence AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(passenger_count_stop_sequence AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(passenger_count_stop_sequence AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                      ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(passenger_count_stop_sequence AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(passenger_count_stop_sequence AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(passenger_count_stop_sequence AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1
     UNION ALL SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start,
                      'passenger_count_passengers_up'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT(passenger_count_passengers_up) AS non_null_records,
                      COUNT(*) - COUNT(passenger_count_passengers_up) AS null_records,
                      ROUND(MIN(CAST(passenger_count_passengers_up AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST(passenger_count_passengers_up AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST(passenger_count_passengers_up AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                      ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST(passenger_count_passengers_up AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST(passenger_count_passengers_up AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST(passenger_count_passengers_up AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1)
SELECT EXTRACT(YEAR
               FROM month_start)::INT AS YEAR, EXTRACT(MONTH
                                                       FROM month_start)::INT AS MONTH, field_name, total_records, non_null_records,
       null_records, min_value, max_value, median_value, p80_value, avg_value, stddev_value
FROM monthly_stats
ORDER BY YEAR, MONTH, field_name;

-- שאילתה 4: חריגות עסקיות | rb
-- כל מדד נספר ברמת רשומה, פרט למדדי נסיעה/רכב/כרטיס המסומנים בנפרד.
-- סף חריגה נבחן בצורה מחמירה: גדול מ-, ולא גדול או שווה.
WITH params AS (SELECT DATE '2026-01-01' AS date_from, DATE '2027-01-01' AS date_to),
source_data AS (
    SELECT v.* FROM dwh.dbo.va_get_rishui_bitzua_trip v CROSS JOIN params p
    WHERE v.trip_start_date >= p.date_from AND v.trip_start_date < p.date_to
),
-- מפתח נסיעה כולל תאריך וקו; תגבור trip_id=0 מופרד גם לפי שעת יציאה ורכב.
vehicle_daily AS (
 SELECT trip_start_date, agency_id, license_plate,
 COUNT(DISTINCT COALESCE(CAST(trip_id AS VARCHAR(80)), '[NULL]') || '|' ||
 COALESCE(CAST(office_line_id AS VARCHAR(80)), '[NULL]') || '|' ||
 COALESCE(CAST(direction AS VARCHAR(40)), '[NULL]') || '|' ||
 COALESCE(CAST(alternative AS VARCHAR(40)), '[NULL]') || '|' ||
 COALESCE(CAST(trip_start_time AS VARCHAR(80)), '[NULL]')) AS daily_trips
 FROM source_data WHERE license_plate IS NOT NULL AND TRIM(CAST(license_plate AS VARCHAR(100))) <> ''
 GROUP BY 1,2,3
), vehicle_monthly AS (
 SELECT DATE_TRUNC('month',trip_start_date)::DATE AS month_start,
 SUM(CASE WHEN daily_trips > 50 THEN 1 ELSE 0 END) AS vehicle_days_over_50,
 COUNT(DISTINCT CASE WHEN daily_trips > 50 THEN CAST(agency_id AS VARCHAR(80)) || '|' || CAST(license_plate AS VARCHAR(80)) END) AS vehicles_over_50
 FROM vehicle_daily GROUP BY 1
),
monthly AS (
 SELECT DATE_TRUNC('month',trip_start_date)::DATE AS month_start, COUNT(*) AS total_records,
 COUNT(DISTINCT CASE
     WHEN TRIM(CAST(agency_type AS VARCHAR(100))) = 'מפעילי אוטובוסים'
      AND agency_id IS NOT NULL
      AND REGEXP_INSTR(CAST(agency_id AS VARCHAR(100)), '^[0-9]{5}$') = 0
     THEN CAST(agency_id AS VARCHAR(100))
 END) AS invalid_bus_operator_agency_id_count,
 SUM(CASE WHEN (cluster_id = -1) THEN 1 ELSE 0 END) AS cluster_minus_one,
 SUM(CASE WHEN (trip_id = 0) THEN 1 ELSE 0 END) AS trip_id_zero,
 SUM(CASE WHEN (trip_start_date_time IS NULL) THEN 1 ELSE 0 END) AS missing_actual_start,
 SUM(CASE WHEN (trip_end_date_time IS NULL) THEN 1 ELSE 0 END) AS missing_actual_end,
 SUM(CASE WHEN (trip_end_date_time < trip_start_date_time) THEN 1 ELSE 0 END) AS end_before_start,
 SUM(CASE WHEN (duration_minute < 0) THEN 1 ELSE 0 END) AS negative_duration,
 SUM(CASE WHEN (distance_percent >= 0 AND distance_percent < 50) THEN 1 ELSE 0 END) AS distance_under_50pct,
 SUM(CASE WHEN (distance_percent > 120) THEN 1 ELSE 0 END) AS distance_over_120pct,
 SUM(CASE WHEN (fine > 0) THEN 1 ELSE 0 END) AS positive_fine,
 SUM(CASE WHEN (rishui_bitzua_departure_second_diff > 300) THEN 1 ELSE 0 END) AS late_departure_over_5min,
 SUM(CASE WHEN (rishui_bitzua_departure_second_diff < -60) THEN 1 ELSE 0 END) AS early_departure_over_1min,
 SUM(CASE WHEN (DATEDIFF(second, trip_start_date_time, trip_end_date_time) > 14400) THEN 1 ELSE 0 END) AS trip_over_4h,
 SUM(CASE WHEN (license_plate IS NULL OR TRIM(CAST(license_plate AS VARCHAR(100))) = '') THEN 1 ELSE 0 END) AS missing_vehicle
 FROM source_data GROUP BY 1
)
SELECT EXTRACT(YEAR FROM m.month_start)::INT AS year, EXTRACT(MONTH FROM m.month_start)::INT AS month,
 m.total_records,
 m.invalid_bus_operator_agency_id_count,
 m.cluster_minus_one,
 m.trip_id_zero,
 m.missing_actual_start,
 m.missing_actual_end,
 m.end_before_start,
 m.negative_duration,
 m.distance_under_50pct,
 m.distance_over_120pct,
 m.positive_fine,
 m.late_departure_over_5min,
 m.early_departure_over_1min,
 m.trip_over_4h,
 m.missing_vehicle,
 ROUND(100.0 * m.cluster_minus_one / NULLIF(m.total_records,0),2) AS pct_cluster_minus_one,
 ROUND(100.0 * m.trip_id_zero / NULLIF(m.total_records,0),2) AS pct_trip_id_zero,
 ROUND(100.0 * m.missing_actual_start / NULLIF(m.total_records,0),2) AS pct_missing_actual_start,
 ROUND(100.0 * m.missing_actual_end / NULLIF(m.total_records,0),2) AS pct_missing_actual_end,
 ROUND(100.0 * m.end_before_start / NULLIF(m.total_records,0),2) AS pct_end_before_start,
 ROUND(100.0 * m.negative_duration / NULLIF(m.total_records,0),2) AS pct_negative_duration,
 ROUND(100.0 * m.distance_under_50pct / NULLIF(m.total_records,0),2) AS pct_distance_under_50pct,
 ROUND(100.0 * m.distance_over_120pct / NULLIF(m.total_records,0),2) AS pct_distance_over_120pct,
 ROUND(100.0 * m.positive_fine / NULLIF(m.total_records,0),2) AS pct_positive_fine,
 ROUND(100.0 * m.late_departure_over_5min / NULLIF(m.total_records,0),2) AS pct_late_departure_over_5min,
 ROUND(100.0 * m.early_departure_over_1min / NULLIF(m.total_records,0),2) AS pct_early_departure_over_1min,
 ROUND(100.0 * m.trip_over_4h / NULLIF(m.total_records,0),2) AS pct_trip_over_4h,
 ROUND(100.0 * m.missing_vehicle / NULLIF(m.total_records,0),2) AS pct_missing_vehicle,
 COALESCE(v.vehicle_days_over_50,0) AS vehicle_days_over_50,
 COALESCE(v.vehicles_over_50,0) AS vehicles_over_50
FROM monthly m
LEFT JOIN vehicle_monthly v ON m.month_start = v.month_start
ORDER BY m.month_start;

-- שאילתה 5: כיסוי נתונים ורציפות פעילות | רישוי וביצוע
-- =====================================================
-- מטרה: לבדוק נפחי פעילות, מספר ימי דיווח וכיסוי קווים, תחנות ורכבים.
-- חישוב: מזהה נסיעה משולב; trip_id חוזר בין ימים ו-trip_id=0 הוא תגבור.

WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2027-01-01' AS date_to),
     source_data AS
    (SELECT *
     FROM dwh.dbo.va_get_rishui_bitzua_trip v
     CROSS JOIN params p
     WHERE v.trip_start_date >= p.date_from
         AND v.trip_start_date < p.date_to),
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
                ELSE 'R|' || COALESCE(CAST(trip_start_date AS VARCHAR(256)), '[NULL]') || '|' || COALESCE(CAST(agency_id AS VARCHAR(256)),

                                                                                                     '[NULL]') || '|' || COALESCE(CAST(office_line_id AS VARCHAR(256)),

                                                                                                                             '[NULL]') || '|' || COALESCE(CAST(direction AS VARCHAR(256)),

                                                                                                                                                     '[NULL]') || '|' || COALESCE(CAST(alternative AS VARCHAR(256)),

                                                                                                                                                                             '[NULL]') || '|' || COALESCE(CAST(trip_start_time AS VARCHAR(256)),

                                                                                                                                                                                                     '[NULL]') || '|' || COALESCE(CAST(license_plate AS VARCHAR(256)),

                                                                                                                                                                                                                             '[NULL]') || '|' || COALESCE(CAST(trip_id AS VARCHAR(256)),

                                                                                                                                                                                                                                                     '[NULL]')
            END AS monitor_trip_key
     FROM source_data),
     monthly AS
    (SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, COUNT(*) AS records,COUNT(DISTINCT trip_start_date) AS active_days,
            COUNT(DISTINCT monitor_trip_key) AS estimated_trips, COUNT(DISTINCT CASE
                                                                                    WHEN trip_id=0 THEN monitor_trip_key
                                                                                END) AS estimated_extra_trips,
            COUNT(DISTINCT office_line_id) AS active_lines,COUNT(DISTINCT agency_id) AS active_agencies,COUNT(DISTINCT cluster_id) AS active_clusters,
            COUNT(DISTINCT origin_stop_code) AS active_stops,COUNT(DISTINCT license_plate) AS active_vehicles,
            ROUND(COUNT(*)::DECIMAL(20, 3)/NULLIF(COUNT(DISTINCT monitor_trip_key), 0), 2) AS records_per_estimated_trip
     FROM tagged
     GROUP BY 1)
     ,
     coverage_entities AS (
    SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start,
       'active_lines'::VARCHAR(40) AS entity_type,
       CAST(office_line_id AS VARCHAR(256)) AS entity_id
FROM source_data
WHERE office_line_id IS NOT NULL
GROUP BY 1, 3
    UNION ALL
    SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start,
       'active_agencies'::VARCHAR(40) AS entity_type,
       CAST(agency_id AS VARCHAR(256)) AS entity_id
FROM source_data
WHERE agency_id IS NOT NULL
GROUP BY 1, 3
    UNION ALL
    SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start,
       'active_clusters'::VARCHAR(40) AS entity_type,
       CAST(cluster_id AS VARCHAR(256)) AS entity_id
FROM source_data
WHERE cluster_id IS NOT NULL
GROUP BY 1, 3
    UNION ALL
    SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start,
       'active_stops'::VARCHAR(40) AS entity_type,
       CAST(origin_stop_code AS VARCHAR(256)) AS entity_id
FROM source_data
WHERE origin_stop_code IS NOT NULL
GROUP BY 1, 3
    UNION ALL
    SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start,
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
       records_per_estimated_trip,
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
    FROM dwh.dbo.va_get_rishui_bitzua_trip v
    CROSS JOIN params p
    WHERE v.trip_start_date >= p.date_from
      AND v.trip_start_date < p.date_to

),
mappings AS (

SELECT trip_start_date AS activity_date, 'שם תחנה -> קוד תחנה'::VARCHAR(120) AS relationship,
       TRIM(CAST(origin_stop_name AS VARCHAR(120))) AS source_key,
       CAST(origin_stop_code AS VARCHAR(120)) AS target_key,
       MAX(CAST(origin_stop_name AS VARCHAR(200))) AS target_description, COUNT(*) AS records
FROM source_data
WHERE origin_stop_name IS NOT NULL AND origin_stop_code IS NOT NULL
GROUP BY 1,2,3,4
UNION ALL
SELECT trip_start_date, 'שם תחנה -> קוד תחנה'::VARCHAR(120),
       TRIM(CAST(destination_stop_name AS VARCHAR(120))), CAST(destination_stop_code AS VARCHAR(120)),
       MAX(CAST(destination_stop_name AS VARCHAR(200))), COUNT(*)
FROM source_data
WHERE destination_stop_name IS NOT NULL AND destination_stop_code IS NOT NULL
GROUP BY 1,2,3,4
UNION ALL
SELECT trip_start_date, 'קוד תחנה -> שם תחנה'::VARCHAR(120),
       CAST(origin_stop_code AS VARCHAR(120)), TRIM(CAST(origin_stop_name AS VARCHAR(120))),
       MAX(CAST(origin_stop_name AS VARCHAR(200))), COUNT(*)
FROM source_data
WHERE origin_stop_code IS NOT NULL AND origin_stop_name IS NOT NULL
GROUP BY 1,2,3,4
UNION ALL
SELECT trip_start_date, 'קוד תחנה -> שם תחנה'::VARCHAR(120),
       CAST(destination_stop_code AS VARCHAR(120)),
       TRIM(CAST(destination_stop_name AS VARCHAR(120))),
       MAX(CAST(destination_stop_name AS VARCHAR(200))), COUNT(*)
FROM source_data
WHERE destination_stop_code IS NOT NULL AND destination_stop_name IS NOT NULL
GROUP BY 1,2,3,4
UNION ALL
SELECT trip_start_date, 'קוד תחנה -> יישוב'::VARCHAR(120),
       CAST(origin_stop_code AS VARCHAR(120)), CAST(origin_city_code AS VARCHAR(120)),
       MAX(COALESCE(CAST(origin_city_name AS VARCHAR(200)), '[no name]')), COUNT(*)
FROM source_data
WHERE origin_stop_code IS NOT NULL AND origin_city_code IS NOT NULL
GROUP BY 1,2,3,4
UNION ALL
SELECT trip_start_date, 'קוד תחנה -> יישוב'::VARCHAR(120),
       CAST(destination_stop_code AS VARCHAR(120)), CAST(destination_city_code AS VARCHAR(120)),
       MAX(COALESCE(CAST(destination_city_name AS VARCHAR(200)), '[no name]')), COUNT(*)
FROM source_data
WHERE destination_stop_code IS NOT NULL AND destination_city_code IS NOT NULL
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


-- שאילתה 7: בדיקת כפילויות לפי מפתח עסקי | רישוי וביצוע
-- =====================================================
-- מטרה: לאתר קבוצות רשומות בעלות אותו מפתח עסקי.
-- חישוב: excess_records = סכום (copies - 1) בקבוצות עם יותר מרשומה אחת.
-- מפתח עסקי: trip_start_date + agency_id + trip_id + office_line_id + direction + alternative + trip_start_time
-- רשומות עם trip_id=0 מוחרגות מבדיקת הכפילויות.

WITH params AS
    (SELECT DATE '2026-01-01' AS date_from, DATE '2027-01-01' AS date_to),
     source_data AS
    (SELECT v.*
     FROM dwh.dbo.va_get_rishui_bitzua_trip v
     CROSS JOIN params p
     WHERE v.trip_start_date >= p.date_from
         AND v.trip_start_date < p.date_to),
     groups AS
    (SELECT DATE_TRUNC('month', trip_start_date)::DATE AS month_start, trip_start_date, agency_id, trip_id, office_line_id, direction, alternative, trip_start_time,
            COUNT(*) AS copies
     FROM source_data
     WHERE trip_start_date IS NOT NULL
         AND agency_id IS NOT NULL
         AND trip_id IS NOT NULL
         AND trip_id <> 0
         AND office_line_id IS NOT NULL
         AND direction IS NOT NULL
         AND alternative IS NOT NULL
         AND trip_start_time IS NOT NULL
     GROUP BY 1, 2, 3, 4, 5, 6, 7, 8),
     monthly AS
    (SELECT month_start, COUNT(*) AS business_keys, SUM(copies) AS eligible_records,
            SUM(CASE WHEN copies > 1 THEN 1 ELSE 0
                END) AS duplicated_keys, SUM(CASE WHEN copies > 1 THEN copies - 1 ELSE 0
                                             END) AS excess_records,
            MAX(copies) AS max_copies_per_key,
            ROUND(100.0 * SUM(CASE WHEN copies > 1 THEN copies - 1 ELSE 0
                              END) / NULLIF(SUM(copies), 0), 2) AS pct_excess_records
     FROM groups
     GROUP BY month_start)
SELECT EXTRACT(YEAR FROM month_start)::INT AS year,
       EXTRACT(MONTH FROM month_start)::INT AS month,
       business_keys, eligible_records, duplicated_keys, excess_records,
       max_copies_per_key, pct_excess_records,
       'SUMMARY'::VARCHAR(20) AS row_type,
       NULL::VARCHAR(256) AS trip_start_date,
       NULL::VARCHAR(256) AS agency_id,
       NULL::VARCHAR(256) AS trip_id,
       NULL::VARCHAR(256) AS office_line_id,
       NULL::VARCHAR(256) AS direction,
       NULL::VARCHAR(256) AS alternative,
       NULL::VARCHAR(256) AS trip_start_time,
       NULL::BIGINT AS copies
FROM monthly
UNION ALL
SELECT EXTRACT(YEAR FROM month_start)::INT, EXTRACT(MONTH FROM month_start)::INT,
       NULL::BIGINT, NULL::BIGINT, NULL::BIGINT, NULL::BIGINT,
       NULL::BIGINT, NULL::DECIMAL(20,2),
       'DUPLICATE_KEY'::VARCHAR(20),
       CAST(trip_start_date AS VARCHAR(256)),
       CAST(agency_id AS VARCHAR(256)),
       CAST(trip_id AS VARCHAR(256)),
       CAST(office_line_id AS VARCHAR(256)),
       CAST(direction AS VARCHAR(256)),
       CAST(alternative AS VARCHAR(256)),
       CAST(trip_start_time AS VARCHAR(256)),
       copies
FROM groups
WHERE copies > 1
ORDER BY 1, 2, 9, 10, 11, 12, 13, 14, 15, 16;
