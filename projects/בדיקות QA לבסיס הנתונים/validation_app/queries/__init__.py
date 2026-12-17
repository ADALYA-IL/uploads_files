"""Raw source SQL, one module per validation source."""


def coverage_entity_cte(date_column, entities):
    """Build distinct monthly membership rows for reportable coverage entities."""
    blocks = []
    for metric, column in entities:
        blocks.append(
            f"""SELECT DATE_TRUNC('month', {date_column})::DATE AS month_start,
       '{metric}'::VARCHAR(40) AS entity_type,
       CAST({column} AS VARCHAR(256)) AS entity_id
FROM source_data
WHERE {column} IS NOT NULL
GROUP BY 1, 3"""
        )
    return "coverage_entities AS (\n    " + "\n    UNION ALL\n    ".join(blocks) + "\n)"


def numeric_stats_union(date_column, fields):
    """Build monthly statistics SELECTs for additional numeric measures."""
    blocks = []
    for field in fields:
        blocks.append(
            f"""     UNION ALL SELECT DATE_TRUNC('month', {date_column})::DATE AS month_start,
                      '{field}'::VARCHAR(100) AS field_name, COUNT(*) AS total_records,
                      COUNT({field}) AS non_null_records,
                      COUNT(*) - COUNT({field}) AS null_records,
                      ROUND(MIN(CAST({field} AS DOUBLE PRECISION))::NUMERIC, 3) AS min_value,
                      ROUND(MAX(CAST({field} AS DOUBLE PRECISION))::NUMERIC, 3) AS max_value,
                      ROUND(MEDIAN(CAST({field} AS DOUBLE PRECISION))::NUMERIC, 3) AS median_value,
                      ROUND(PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY CAST({field} AS DOUBLE PRECISION))::NUMERIC, 3) AS p80_value,
                      ROUND(AVG(CAST({field} AS DOUBLE PRECISION))::NUMERIC, 3) AS avg_value,
                      ROUND(STDDEV_SAMP(CAST({field} AS DOUBLE PRECISION))::NUMERIC, 3) AS stddev_value
     FROM source_data
     GROUP BY 1"""
        )
    return "\n" + "\n".join(blocks)
