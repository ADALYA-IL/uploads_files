---
name: transit-bi-database-skill
description: Use the approved BI views and important dimensions to select exact columns, write safe read-only SQL, and execute it through Python using DBH.GetDataFromBI(sql).
version: 1.0.0
---

# Transit BI Database Skill

## Purpose

Use this skill when the user asks to:

- Find the correct BI view or dimension for a transport-data question.
- Write SQL using the database schema described here.
- Load query results into Python with `DBH.GetDataFromBI(sql)`.
- Analyze validations, passengers, stations, routes, trips, operators, clusters, times, or passenger-counting data.

## Mandatory execution function

All database reads must go through this Python function:

```python
import DBH


def get_data_from_bi(sql: str):
    """Execute read-only SQL in BI and return the result from DBH."""
    if not isinstance(sql, str) or not sql.strip():
        raise ValueError("sql must be a non-empty string")

    normalized_sql = sql.strip().lower()
    if not normalized_sql.startswith(("select", "with")):
        raise ValueError("Only read-only SELECT/CTE queries are allowed")

    return DBH.GetDataFromBI(sql)
```

### Standard usage

```python
sql = """
SELECT
    transaction_date,
    COUNT(*) AS validation_rows
FROM dbo.va_get_mislaka_tikufim_report
WHERE transaction_date >= '2026-05-01'
  AND transaction_date <  '2026-06-01'
GROUP BY transaction_date
ORDER BY transaction_date;
"""

df = get_data_from_bi(sql)
print(df.head())
print(df.shape)
```

## Core rules

1. Use only tables, views, and columns documented in this file or verified from the schema catalog.
2. Use the exact object and column names.
3. Prefix database objects with `dbo.`.
4. Use read-only `SELECT` or `WITH` queries by default.
5. Never invent a relationship. Matching names are only candidate join keys until validated.
6. Avoid `SELECT *` in production queries.
7. Use half-open date filters:

```sql
WHERE date_column >= '2026-05-01'
  AND date_column <  '2026-06-01'
```

8. For large views, filter by date and required scope inside the first query or CTE.
9. When counting passengers, state whether the query counts rows, validations, passenger quantity, or unique cards.
10. `card_id_bi` is available in `va_get_mislaka_tikufim_report`. Use `COUNT(DISTINCT card_id_bi)` only when the requested metric is unique cards/passengers and this business definition is accepted.
11. Before returning a result, check row count, columns, nulls, and duplicate grain.

## Main reporting views

### 1. `dbo.va_get_mislaka_tikufim_report`

Use for detailed Mislaka validation and passenger activity.

Important columns:

- `card_id_bi`
- `agency_id`, `agencyname`
- `cluster_id`, `cluster_name`
- `route_shortname`, `office_line_id`
- `direction`, `alternative`
- `trip_id`, `station_version`
- `stop_code`, `stop_name`, `stop_order`, `stop_all_orders`
- `city_code`, `city_name`, `metropolin`
- `day_period`, `transaction_day_period`
- `transaction_date`, `transaction_time`
- `tripstartdatetime`
- `planned_trip_start_date`, `planned_trip_start_time`
- `passengers_number`
- `lat`, `long`
- `route_id`, `shape_id`

Best for:

- Unique passenger/card counts.
- Active travel days.
- Morning and afternoon activity.
- Passenger movements by station or city.
- Route, line, cluster, and operator analysis.

### 2. `dbo.va_get_mislaka_tikufim_station_report`

Use for compact station-level validation totals.

Columns:

- `stop_code`
- `stop_name`
- `transaction_day_period`
- `transaction_date`
- `passengers_number`

Best for fast station-by-date and period summaries when card-level detail is not required.

### 3. `dbo.va_get_mislaka_passengers_last_30_days`

Use for the predefined recent-passenger summary.

Columns:

- `trip_start_date`
- `trip_start_time`
- `agency_name`
- `route_id`
- `direction`
- `total_passengers`

Do not apply this view to arbitrary historical periods without confirming its actual data coverage.

### 4. `dbo.va_get_pc_trip_station_detail`

Use for passenger-counting data at trip-stop grain.

Important columns:

- `stopkey`, `tripkey`, `validtrip`
- `agencyid`, `agencyname`
- `clusterid`, `clustername`
- `officelineid`, `direction`, `alternative`, `routeshortname`
- `stationversion`
- `tripstartdate`, `tripstarttime`, `plannedtripstarttime`
- `stopcode`, `stopname`, `stopsequence`
- `licenseplate`, `tripid`
- `opendoordatetime`, `closedoordatetime`
- `passengersupsum`, `passengersdownsum`, `passengerscontinue`
- `passengers up nipuach sum`
- `passengers down nipuach sum`
- `passengercontinuenipuach`
- `lat`, `long`, `routeid`, `shapeid`

Columns containing spaces must be quoted using the syntax supported by the BI engine.

### 5. `dbo.va_get_vm_stations`

Use for actual trip station sequences and station timing.

Important columns:

- `tripid`, `license_plate`, `trip_status`, `trip_key`
- `trip_date`, `trip_start_date`, `trip_start_time`
- `agency_id`, `agency_name`
- `cluster_id`, `cluster_name`
- `office_line_id`, `route_short_name`
- `direction`, `alternative`
- `stop_code`, `stop_name`
- `stop_sequence`, `stop_sequence_rishui`
- `station_activity_type`, `station_status`
- `distance_from_previous_stop`, `time_from_prev_stop`
- `arrival_time`, `exit_time`, `stop_in_time`
- `city_code`, `city_name`, `street_name`, `house_number`
- `station_version`, `route_id`, `shape_id`

### 6. `dbo.va_get_rishui_bitzua_trip`

Use for licensing versus actual trip execution.

Important columns:

- `trip_start_date`, `trip_start_time`
- `trip_source_date`, `trip_source_time`
- `agency_id`, `agency_name`
- `cluster_id`, `cluster_name`
- `office_line_id`, `direction`, `alternative`
- `route_short_name`, `trip_id`, `license_plate`
- `origin_city_code`, `origin_city_name`
- `destination_city_code`, `destination_city_name`
- `origin_stop_code`, `origin_stop_name`
- `destination_stop_code`, `destination_stop_name`
- `duration`, `duration_minute`, `duration_diff`
- `trip_start_date_time_history`, `trip_end_date_time_history`
- `trip_start_date_time`, `trip_end_date_time`
- `distance_km`, `distance_metr`, `distance_percent`
- `schedule_status`, `schedule_status_group`
- `fine`, `route_id`, `shape_id`, `line_type_nm`

### 7. `dbo.mv_fact_pc_trip`

Use for trip-level passenger-counting summaries.

Important columns:

- `year_key`, `month_full_key`, `month_nm_key`
- `operator_id`, `operator_nm`
- `clusterid`, `cluster_nm`
- `operatorlineid`, `officelineid`
- `direction`, `linealternative`
- `trip_date_source`, `trip_rb_time`
- `tripid`, `stationversion`, `licenseid`
- `passengercontinue_max`
- `passengerup`, `passengerdown`
- `passengerupnipuach`, `passengerdownnipuach`
- `trip_takin_ind`, `trip_takin_desc`
- `row_count`

### 8. `dbo.mv_fact_pc_trip_station`

Use for passenger-counting station rows.

Important columns:

- `year_key`, `month_full_key`, `month_nm_key`
- `operator_id`, `operator_nm`
- `clusterid`, `cluster_nm`
- `operatorlineid`, `officelineid`
- `direction`, `linealternative`
- `trip_date_source`, `trip_rb_time`
- `licenseid`, `tripid`, `stationversion`
- `passengercontinue`, `passengerdown`, `passengerup`
- `open_door_dt_source`, `close_door_dt_source`
- `stationid`, `stationid_nm`
- `rishui_station_order`, `rb_station_order_a`

### 9. `dbo.v_fact_mis_mislaka`

Use for lower-level Mislaka facts when the reporting view does not expose a required field.

Important columns include:

- `seq_num`, `date_key`, `time_key`
- `trns_type_id`, `trns_date`, `trns_time`
- `serial_num_key`, `tripid`, `oclda_key`
- `operatorid_event`, `clusterid_event`
- `stationid`, `originstationid`, `destinationstationid`
- `stationorder`, `buslicensenum_int`
- `trns_qty`, `using_qty`, `journey_qty`
- `passengers_number`
- `lat`, `long`, `routeid`, `shapeid`

Prefer `va_get_mislaka_tikufim_report` when its business-friendly columns are sufficient.

## Important dimensions

### `dbo.dim_station`

Use for station names, geography, status, city, and neighborhood.

Important columns:

- `stationid`
- `stationname`, `stationshortname`
- `stationstreetname`, `stationshortstreetname`
- `lat`, `long`, `geolocation`
- `station_status_cd`, `station_status_nm`
- `station_type_cd`, `station_type_nm`
- `yishuv_cd`, `yishuv_nm`
- `streetname`, `housenumber`
- `zoneid`, `zonedesc`
- `neighborhood_name`, `neighborhood_code`, `neighborhood_id`
- `stat_area_2022`, `stat_area_id`

Candidate join:

```sql
fact_or_view.stationid = dim_station.stationid
```

Validate that the source field represents the same station identifier and grain before using the join.

### `dbo.dim_officelineid`

Use for office-line/operator/cluster attributes.

Important columns:

- `officelineid`
- `operatorid`, `operator_nm`
- `clusterid`, `cluster_nm`
- `clustersubid`
- `districtid_officelineid`, `district_nm_officelineid`
- `linetypeid_officelineid`, `linetype_nm_officelineid`
- `operatorlineid`, `lineid`
- `fromdate`, `todate`

### `dbo.dim_operator`

Columns:

- `operator_id`
- `operator_nm`
- `operator_type_id`
- `operator_type_nm`
- `mail_signs`

### `dbo.dim_cluster`

Columns:

- `cluster_id`
- `cluster_nm`

### `dbo.dim_city`

Columns:

- `city_cd`
- `city_nm`

### `dbo.dim_yishuv`

Use for locality and regional attributes.

Important columns:

- `yishuv_cd`, `yishuv_cd_int`, `yishuv_nm`
- `mahoz_cd`, `mahoz_cd_int`, `mahoz_nm`
- `nafa_cd`, `nafa_nm`
- `metropolin_cd`, `metropolin_nm`
- `total_population`
- `lat`, `long`

### `dbo.dim_time`

Use for calendar grouping.

Important columns:

- `date_key`, `date_key_int`, `datetime_key`
- `year_key`
- `half_year_key`, `half_year_full_key`
- `quarter_key`, `quarter_full_key`
- `month_key`, `month_full_key`, `month_nm`, `month_full_nm`
- `week_number_key`, `week_number_full_key`
- `day_of_month`, `day_of_week_key`, `day_of_week_nm`
- `end_of_week_key`, `end_of_week_nm`

### `dbo.dim_traffic_tkufat_yom`

Use for configured day-period ranges.

Columns:

- `tkufat_yom_cd`
- `tkufat_yom_nm`
- `tkufat_yom_start`
- `tkufat_yom_end`

### `dbo.dim_traffic_operator_to_linealternative`

Use for operator, cluster, line, direction, and alternative mapping.

Important columns:

- `oclda_key`
- `operatortypeid`, `operatortype_nm`
- `operatorid`, `operator_nm`
- `clusterid`, `cluster_nm`
- `officelineid`
- `direction`, `linealternative`, `linealternative_ascii`
- `operatorlineid`
- `linealternative_gis`
- `cluster_sub_id`, `cluster_sub_nm`

## Reusable Python helpers

```python
import DBH
import pandas as pd


def get_data_from_bi(sql: str) -> pd.DataFrame:
    """Run a read-only query and return a DataFrame-like result."""
    if not isinstance(sql, str) or not sql.strip():
        raise ValueError("sql must be a non-empty string")

    normalized_sql = sql.strip().lower()
    if not normalized_sql.startswith(("select", "with")):
        raise ValueError("Only read-only SELECT/CTE queries are allowed")

    return DBH.GetDataFromBI(sql)


def validate_dataframe(df: pd.DataFrame, required_columns=None) -> None:
    """Print basic output checks after a BI query."""
    required_columns = required_columns or []
    missing = [column for column in required_columns if column not in df.columns]

    print(f"Rows: {len(df):,}")
    print(f"Columns: {len(df.columns):,}")
    print("Column names:", df.columns.tolist())
    print("Total null cells:", int(df.isna().sum().sum()))

    if missing:
        raise ValueError(f"Missing required result columns: {missing}")
```

## Example 1: National unique passengers/cards for one month

```python
sql = """
SELECT
    COUNT(DISTINCT card_id_bi) AS unique_passengers
FROM dbo.va_get_mislaka_tikufim_report
WHERE transaction_date >= '2026-05-01'
  AND transaction_date <  '2026-06-01'
  AND card_id_bi IS NOT NULL;
"""

national_passengers = get_data_from_bi(sql)
validate_dataframe(national_passengers, ["unique_passengers"])
print(national_passengers)
```

Assumption: a distinct non-null `card_id_bi` represents one unique passenger/card for this metric.

## Example 2: Passengers/cards active on at least 10 different days

```python
sql = """
WITH passenger_days AS (
    SELECT
        card_id_bi,
        COUNT(DISTINCT transaction_date) AS active_days
    FROM dbo.va_get_mislaka_tikufim_report
    WHERE transaction_date >= '2026-05-01'
      AND transaction_date <  '2026-06-01'
      AND card_id_bi IS NOT NULL
    GROUP BY card_id_bi
)
SELECT
    COUNT(*) AS passengers_with_10_plus_days
FROM passenger_days
WHERE active_days >= 10;
"""

active_passengers = get_data_from_bi(sql)
print(active_passengers)
```

## Example 3: Require both morning and afternoon activity on each qualifying day

```python
sql = """
WITH passenger_day_flags AS (
    SELECT
        card_id_bi,
        transaction_date,
        MAX(CASE WHEN transaction_time < '12:00' THEN 1 ELSE 0 END) AS has_morning,
        MAX(CASE WHEN transaction_time >= '12:00' THEN 1 ELSE 0 END) AS has_afternoon
    FROM dbo.va_get_mislaka_tikufim_report
    WHERE transaction_date >= '2026-05-01'
      AND transaction_date <  '2026-06-01'
      AND card_id_bi IS NOT NULL
    GROUP BY card_id_bi, transaction_date
),
qualified_passengers AS (
    SELECT
        card_id_bi,
        COUNT(*) AS qualifying_days
    FROM passenger_day_flags
    WHERE has_morning = 1
      AND has_afternoon = 1
    GROUP BY card_id_bi
)
SELECT
    COUNT(*) AS unique_passengers
FROM qualified_passengers
WHERE qualifying_days >= 10;
"""

morning_afternoon_passengers = get_data_from_bi(sql)
print(morning_afternoon_passengers)
```

Validate the format and business meaning of `transaction_time` before production use.

## Example 4: Validation totals by station and day period

```python
sql = """
SELECT
    stop_code,
    stop_name,
    transaction_day_period,
    SUM(passengers_number) AS passengers
FROM dbo.va_get_mislaka_tikufim_station_report
WHERE transaction_date >= '2026-05-01'
  AND transaction_date <  '2026-06-01'
GROUP BY
    stop_code,
    stop_name,
    transaction_day_period
ORDER BY passengers DESC;
"""

station_summary = get_data_from_bi(sql)
validate_dataframe(
    station_summary,
    ["stop_code", "stop_name", "transaction_day_period", "passengers"]
)
```

## Example 5: Add station neighborhood and coordinates

```python
sql = """
SELECT
    m.stop_code,
    m.stop_name,
    s.yishuv_nm,
    s.neighborhood_name,
    s.lat,
    s.long,
    SUM(m.passengers_number) AS passengers
FROM dbo.va_get_mislaka_tikufim_station_report AS m
LEFT JOIN dbo.dim_station AS s
    ON m.stop_code = s.stationid
WHERE m.transaction_date >= '2026-05-01'
  AND m.transaction_date <  '2026-06-01'
GROUP BY
    m.stop_code,
    m.stop_name,
    s.yishuv_nm,
    s.neighborhood_name,
    s.lat,
    s.long
ORDER BY passengers DESC;
"""

station_geography = get_data_from_bi(sql)
print(station_geography.head())
```

The join `stop_code = stationid` is a candidate relationship and must be checked for identifier compatibility and duplicate dimension rows.

## Example 6: Passenger-counting station profile input

```python
sql = """
SELECT
    officelineid,
    direction,
    alternative,
    stopsequence,
    stopcode,
    stopname,
    COUNT(DISTINCT tripkey) AS trip_count,
    AVG(passengersupsum) AS avg_passengers_up,
    AVG(passengersdownsum) AS avg_passengers_down,
    AVG(passengerscontinue) AS avg_passengers_continue
FROM dbo.va_get_pc_trip_station_detail
WHERE tripstartdate >= '2026-05-01'
  AND tripstartdate <  '2026-06-01'
  AND validtrip = 1
GROUP BY
    officelineid,
    direction,
    alternative,
    stopsequence,
    stopcode,
    stopname
ORDER BY
    officelineid,
    direction,
    alternative,
    stopsequence;
"""

station_profile_input = get_data_from_bi(sql)
validate_dataframe(
    station_profile_input,
    [
        "officelineid",
        "direction",
        "alternative",
        "stopsequence",
        "stopcode",
        "stopname",
        "trip_count",
    ],
)
```

## Example 7: Trip execution by operator and cluster

```python
sql = """
SELECT
    agency_id,
    agency_name,
    cluster_id,
    cluster_name,
    COUNT(*) AS trip_rows,
    AVG(duration_minute) AS avg_duration_minutes,
    AVG(distance_km) AS avg_distance_km
FROM dbo.va_get_rishui_bitzua_trip
WHERE trip_start_date >= '2026-05-01'
  AND trip_start_date <  '2026-06-01'
GROUP BY
    agency_id,
    agency_name,
    cluster_id,
    cluster_name
ORDER BY trip_rows DESC;
"""

trip_execution = get_data_from_bi(sql)
print(trip_execution.head())
```

Confirm whether one row equals one trip before interpreting `COUNT(*)` as executed trips.

## Example 8: Generic function with parameters inserted safely by controlled code

`DBH.GetDataFromBI` is shown receiving a SQL string. If DBH does not expose bound parameters, validate and normalize inputs before inserting them.

```python
from datetime import date


def get_mislaka_for_period(start_date: date, end_date: date):
    if not isinstance(start_date, date) or not isinstance(end_date, date):
        raise TypeError("start_date and end_date must be datetime.date values")
    if start_date >= end_date:
        raise ValueError("start_date must be earlier than end_date")

    sql = f"""
    SELECT
        card_id_bi,
        transaction_date,
        transaction_time,
        office_line_id,
        direction,
        alternative,
        stop_code,
        stop_name,
        city_name,
        passengers_number
    FROM dbo.va_get_mislaka_tikufim_report
    WHERE transaction_date >= '{start_date.isoformat()}'
      AND transaction_date <  '{end_date.isoformat()}';
    """

    return get_data_from_bi(sql)


df = get_mislaka_for_period(
    start_date=date(2026, 5, 1),
    end_date=date(2026, 6, 1),
)

validate_dataframe(df)
```

## Post-query quality checks

```python
# 1. Shape and schema
print(df.shape)
print(df.columns.tolist())

# 2. Nulls
print(df.isna().sum().sort_values(ascending=False).head(20))

# 3. Duplicate rows at an expected grain
key_columns = [
    "office_line_id",
    "direction",
    "alternative",
    "transaction_date",
    "stop_code",
]

existing_keys = [column for column in key_columns if column in df.columns]
if existing_keys:
    duplicate_count = df.duplicated(existing_keys, keep=False).sum()
    print("Duplicate rows at checked grain:", duplicate_count)

# 4. Unique entities
if "office_line_id" in df.columns:
    print("Unique office lines:", df["office_line_id"].nunique(dropna=True))

if "card_id_bi" in df.columns:
    print("Unique cards/passengers:", df["card_id_bi"].nunique(dropna=True))
```

## Required answer pattern

For every database request, return:

1. **Selected object**: exact `dbo.table_or_view` name.
2. **Reason**: which documented columns satisfy the request.
3. **SQL**: one complete read-only query.
4. **Python call**:

```python
df = get_data_from_bi(sql)
```

5. **Validation**: relevant row-count, null, uniqueness, and duplicate checks.
6. **Assumptions**: especially passenger identity, row grain, time classification, and candidate joins.

## Known limitations

This skill documents schema metadata and suggested usage. It does not prove:

- Primary keys or foreign keys.
- Join cardinality.
- Row-level business meaning.
- Data freshness or historical coverage.
- Indexes or query performance.
- Whether `card_id_bi` always represents one person rather than one card.
- Whether every view uses the same station, route, trip, or operator identifiers.

When any of these affect the result, include a validation query or clearly state the assumption.
