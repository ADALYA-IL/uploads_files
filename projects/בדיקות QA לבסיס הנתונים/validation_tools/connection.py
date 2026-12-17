"""Redshift connections and table operations for validation results.

SQLAlchemy and MOTools2 are imported lazily so offline code paths (menus,
reports built from fake readers, tests) work without them installed.
"""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timezone
from typing import Optional

import pandas as pd
from validation_app.periods import validate_period

TARGET_DATABASE = "dwh_ds"
SOURCE_DATABASE = "dwh"
TARGET_SCHEMA = "validation_db"
AUDIT_TABLE = "validation_audit_log"
TABLE_NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,126}$")
RESERVED_COLUMNS = {
    "_validation_run_id",
    "_validation_loaded_at_utc",
    "_validation_period_start",
    "_validation_period_end",
}


def require_sqlalchemy():
    """Import SQLAlchemy on demand with an actionable message if missing."""
    try:
        import sqlalchemy
    except ImportError as error:
        raise RuntimeError(
            "SQLAlchemy is not installed. Run: pip install -r requirements.txt"
        ) from error
    return sqlalchemy


def sql_text(sql: str):
    """Wrap SQL so :name parameters are bound by SQLAlchemy."""
    return require_sqlalchemy().text(sql)


def _load_motools():
    try:
        import MOTools2
        from MOTools2 import config
    except ImportError as error:
        raise RuntimeError(
            "MOTools2 or its dependencies (SQLAlchemy, psycopg2-binary) could not "
            "be imported. Run: pip install -r requirements.txt and start from "
            "the authorized project environment."
        ) from error
    return MOTools2, config


def connect_reader() -> DB_handler:
    """Return MOTools2's existing BI read handler."""
    return _load_motools()[0].DB_handler()


def connect_writer() -> sa.Engine:
    """Create a write engine for dwh_ds using the existing MOTools2 settings."""
    sa = require_sqlalchemy()
    config = _load_motools()[1]
    url = sa.engine.URL.create(
        drivername="postgresql+psycopg2",
        username=config.User,
        password=config.Password,
        host=config.Server,
        port=5439,
        database=TARGET_DATABASE,
    )
    return sa.create_engine(
        url,
        connect_args={"sslmode": "require"},
        isolation_level="AUTOCOMMIT",
        pool_pre_ping=True,
    )


def connect_source_engine() -> sa.Engine:
    """Create an engine for read-only preflight planning against dwh."""
    sa = require_sqlalchemy()
    config = _load_motools()[1]
    url = sa.engine.URL.create(
        drivername="postgresql+psycopg2",
        username=config.User,
        password=config.Password,
        host=config.Server,
        port=5439,
        database=SOURCE_DATABASE,
    )
    return sa.create_engine(
        url,
        connect_args={"sslmode": "require"},
        isolation_level="AUTOCOMMIT",
        pool_pre_ping=True,
    )


def validate_table_name(table_name: str) -> None:
    """Reject identifiers outside the safe, unqualified Redshift table format."""
    if not isinstance(table_name, str) or not TABLE_NAME_PATTERN.fullmatch(
        table_name
    ):
        raise ValueError(
            "Table names must be lowercase ASCII identifiers using "
            "letters, numbers, and underscores."
        )


def verify_schema(engine: sa.Engine, schema: str = TARGET_SCHEMA) -> None:
    """Require the destination schema to exist and be visible to this account."""
    sa = require_sqlalchemy()
    with engine.connect() as connection:
        exists = connection.execute(
            sa.text(
                "SELECT 1 FROM information_schema.schemata "
                "WHERE schema_name = :schema_name"
            ),
            {"schema_name": schema},
        ).first()
    if exists is None:
        raise RuntimeError(
            f"Schema {TARGET_DATABASE}.{schema} does not exist "
            "or is not visible to the configured account."
        )


def table_sql_examples(
    dataframe: pd.DataFrame,
    table_name: str,
    engine: sa.Engine,
    schema: str = TARGET_SCHEMA,
) -> dict[str, str]:
    """Build Redshift DDL, insert, and period-replacement SQL for a result frame."""
    validate_table_name(table_name)
    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("dataframe must be a pandas DataFrame")
    preparer = engine.dialect.identifier_preparer
    qualified_table = (
        f"{preparer.quote_schema(schema)}.{preparer.quote(table_name)}"
    )
    sample_with_metadata = _with_metadata(
        dataframe.iloc[0:0],
        run_id="example-run-id",
        period_start=date(2000, 1, 1),
        period_end=date(2000, 1, 1),
    )
    create_sql = pd.io.sql.get_schema(
        sample_with_metadata,
        name=table_name,
        con=engine,
        schema=schema,
    )
    all_columns = list(sample_with_metadata.columns)
    quoted_columns = [preparer.quote(column) for column in all_columns]
    insert_sql = (
        f"INSERT INTO {qualified_table} ({', '.join(quoted_columns)})\n"
        f"VALUES ({', '.join(':value_' + str(index) for index in range(len(all_columns)))});"
    )
    update_sql = (
        "BEGIN;\n"
        f"DELETE FROM {qualified_table}\n"
        "WHERE \"_validation_period_start\" = :period_start\n"
        "  AND \"_validation_period_end\" = :period_end;\n"
        f"{insert_sql}\n"
        "COMMIT;"
    )
    return {
        "create": create_sql,
        "insert": insert_sql,
        "update": update_sql,
        "delete": (
            f"DELETE FROM {qualified_table}\n"
            'WHERE "_validation_period_start" = :period_start\n'
            '  AND "_validation_period_end" = :period_end;'
        ),
        "drop": f"DROP TABLE IF EXISTS {qualified_table};",
    }


def _with_metadata(
    dataframe: pd.DataFrame,
    run_id: str,
    period_start: date,
    period_end: date,
) -> pd.DataFrame:
    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError("dataframe must be a pandas DataFrame")
    collisions = RESERVED_COLUMNS.intersection(dataframe.columns)
    if collisions:
        raise ValueError(
            "Query output contains reserved metadata columns: "
            + ", ".join(sorted(collisions))
        )

    result = dataframe.copy()
    result.insert(0, "_validation_run_id", run_id)
    result.insert(
        1,
        "_validation_loaded_at_utc",
        datetime.now(timezone.utc).replace(tzinfo=None),
    )
    result.insert(2, "_validation_period_start", period_start)
    result.insert(3, "_validation_period_end", period_end)
    return result


def _column_type_sql(series: pd.Series) -> str:
    """Map new result columns to conservative Redshift-compatible types."""
    if pd.api.types.is_bool_dtype(series.dtype):
        return "BOOLEAN"
    if pd.api.types.is_integer_dtype(series.dtype):
        return "BIGINT"
    if pd.api.types.is_float_dtype(series.dtype):
        return "DOUBLE PRECISION"
    if pd.api.types.is_datetime64_any_dtype(series.dtype):
        return "TIMESTAMP"
    return "VARCHAR(65535)"


def _add_missing_columns(
    dataframe: pd.DataFrame,
    table_name: str,
    connection,
    schema: str,
) -> None:
    """Add newly returned query columns without dropping saved historical fields."""
    sa = require_sqlalchemy()
    validate_table_name(table_name)
    validate_table_name(schema)
    existing = {
        column["name"]
        for column in sa.inspect(connection).get_columns(table_name, schema=schema)
    }
    preparer = connection.dialect.identifier_preparer
    target = f"{preparer.quote_schema(schema)}.{preparer.quote(table_name)}"
    for column in dataframe.columns:
        if column in existing:
            continue
        quoted_column = preparer.quote(str(column))
        column_type = _column_type_sql(dataframe[column])
        connection.execute(
            sa.text(f"ALTER TABLE {target} ADD COLUMN {quoted_column} {column_type}")
        )


def create_table(
    dataframe: pd.DataFrame,
    table_name: str,
    engine: sa.Engine,
    schema: str = TARGET_SCHEMA,
) -> None:
    """Create an empty destination table from a DataFrame's column types."""
    sa = require_sqlalchemy()
    validate_table_name(table_name)
    validate_table_name(schema)
    verify_schema(engine, schema)
    empty_frame = _with_metadata(
        dataframe.iloc[0:0],
        run_id="schema-only",
        period_start=date(2000, 1, 1),
        period_end=date(2000, 1, 1),
    )

    with engine.begin() as connection:
        if not sa.inspect(connection).has_table(table_name, schema=schema):
            empty_frame.to_sql(
                name=table_name,
                schema=schema,
                con=connection,
                if_exists="fail",
                index=False,
            )
        else:
            _add_missing_columns(empty_frame, table_name, connection, schema)


def add_data(
    dataframe: pd.DataFrame,
    table_name: str,
    run_id: str,
    period_start: date,
    period_end: date,
    engine: sa.Engine,
    schema: str = TARGET_SCHEMA,
) -> int:
    """Append one run's result rows, creating the table if it is missing."""
    sa = require_sqlalchemy()
    validate_table_name(table_name)
    validate_table_name(schema)
    period_start, period_end = validate_period(period_start, period_end)
    if dataframe.empty:
        raise ValueError(
            "Refusing to append an empty query result; no rows were written."
        )
    output = _with_metadata(dataframe, run_id, period_start, period_end)
    verify_schema(engine, schema)

    with engine.begin() as connection:
        if not sa.inspect(connection).has_table(table_name, schema=schema):
            output.iloc[0:0].to_sql(
                name=table_name,
                schema=schema,
                con=connection,
                if_exists="fail",
                index=False,
            )
        else:
            _add_missing_columns(output, table_name, connection, schema)
        if not output.empty:
            output.to_sql(
                name=table_name,
                schema=schema,
                con=connection,
                if_exists="append",
                index=False,
                method="multi",
                chunksize=1000,
            )
    return len(dataframe)


def update_data(
    dataframe: pd.DataFrame,
    table_name: str,
    run_id: str,
    period_start: date,
    period_end: date,
    engine: sa.Engine,
    schema: str = TARGET_SCHEMA,
) -> int:
    """Replace only the selected date range without deleting other periods."""
    sa = require_sqlalchemy()
    validate_table_name(table_name)
    validate_table_name(schema)
    period_start, period_end = validate_period(period_start, period_end)
    if dataframe.empty:
        raise ValueError(
            "Refusing to replace a period with an empty query result; "
            "existing rows were preserved."
        )
    output = _with_metadata(dataframe, run_id, period_start, period_end)
    verify_schema(engine, schema)

    with engine.begin() as connection:
        if sa.inspect(connection).has_table(table_name, schema=schema):
            _add_missing_columns(output, table_name, connection, schema)
            table = sa.Table(
                table_name,
                sa.MetaData(),
                schema=schema,
                autoload_with=connection,
            )
            connection.execute(
                sa.delete(table).where(
                    table.c._validation_period_start == period_start,
                    table.c._validation_period_end == period_end,
                )
            )
        else:
            output.iloc[0:0].to_sql(
                name=table_name,
                schema=schema,
                con=connection,
                if_exists="fail",
                index=False,
            )
        if not output.empty:
            output.to_sql(
                name=table_name,
                schema=schema,
                con=connection,
                if_exists="append",
                index=False,
                method="multi",
                chunksize=1000,
            )
    return len(dataframe)


def delete_table(
    table_name: str,
    engine: sa.Engine,
    confirm: bool = False,
    schema: str = TARGET_SCHEMA,
) -> None:
    """Permanently delete one result table after explicit confirmation."""
    sa = require_sqlalchemy()
    validate_table_name(table_name)
    validate_table_name(schema)
    if confirm is not True:
        raise ValueError("Pass confirm=True to permanently delete a table.")
    verify_schema(engine, schema)

    table = sa.Table(table_name, sa.MetaData(), schema=schema)
    with engine.begin() as connection:
        table.drop(connection, checkfirst=True)


def loaded_periods_sql(table_name: str, schema: str = TARGET_SCHEMA) -> str:
    """SQL: which periods are stored in one result table, with row counts."""
    validate_table_name(table_name)
    validate_table_name(schema)
    if not TABLE_NAME_PATTERN.fullmatch(schema):
        raise ValueError("Invalid schema name")
    return f"""
SELECT "_validation_period_start"            AS period_start,
       "_validation_period_end"              AS period_end,
       COUNT(*)                              AS row_count,
       COUNT(DISTINCT "_validation_run_id")  AS run_count,
       MAX("_validation_loaded_at_utc")      AS last_loaded_at
FROM {schema}.{table_name}
GROUP BY 1, 2
ORDER BY 1, 2;
"""


def delete_period_sql(table_name: str, schema: str = TARGET_SCHEMA) -> str:
    """SQL: delete the rows of one exact stored period."""
    validate_table_name(table_name)
    if not TABLE_NAME_PATTERN.fullmatch(schema):
        raise ValueError("Invalid schema name")
    return f"""
DELETE FROM {schema}.{table_name}
WHERE "_validation_period_start" = :period_start
  AND "_validation_period_end"   = :period_end;
"""


def audit_create_sql(schema: str = TARGET_SCHEMA) -> str:
    """DDL for the unified operation and report audit table."""
    validate_table_name(schema)
    return f"""
CREATE TABLE IF NOT EXISTS {schema}.{AUDIT_TABLE} (
    event_id       VARCHAR(36)   NOT NULL,
    event_time_utc TIMESTAMP     NOT NULL,
    actor          VARCHAR(256)  NOT NULL,
    action         VARCHAR(40)   NOT NULL,
    status         VARCHAR(24)   NOT NULL,
    source_name    VARCHAR(64),
    table_name     VARCHAR(127),
    period_start   DATE,
    period_end     DATE,
    run_id         VARCHAR(36),
    details        VARCHAR(4000),
    artifact_path  VARCHAR(1000)
);
"""


def audit_insert_sql(schema: str = TARGET_SCHEMA) -> str:
    validate_table_name(schema)
    return f"""
INSERT INTO {schema}.{AUDIT_TABLE} (
    event_id, event_time_utc, actor, action, status, source_name, table_name,
    period_start, period_end, run_id, details, artifact_path
) VALUES (
    :event_id, :event_time_utc, :actor, :action, :status, :source_name,
    :table_name, :period_start, :period_end, :run_id, :details, :artifact_path
);
"""


def audit_select_sql(schema: str = TARGET_SCHEMA) -> str:
    validate_table_name(schema)
    return f"""
SELECT event_time_utc, actor, action, status, source_name, table_name,
       period_start, period_end, run_id, details, artifact_path
FROM {schema}.{AUDIT_TABLE}
ORDER BY event_time_utc DESC
LIMIT :row_limit;
"""


def latest_load_events_sql(schema: str = TARGET_SCHEMA) -> str:
    """Latest completion state for each loaded table and exact date period."""
    validate_table_name(schema)
    return f"""
WITH ranked_loads AS (
    SELECT table_name, period_start, period_end, status, event_time_utc, details,
           ROW_NUMBER() OVER (
               PARTITION BY table_name, period_start, period_end
               ORDER BY event_time_utc DESC, event_id DESC
           ) AS row_num
    FROM {schema}.{AUDIT_TABLE}
    WHERE action IN ('LOAD', 'INSERT', 'UPDATE', 'DELETE_PERIOD')
      AND table_name IS NOT NULL
      AND period_start IS NOT NULL
      AND period_end IS NOT NULL
)
SELECT table_name, period_start, period_end, status, event_time_utc, details
FROM ranked_loads
WHERE row_num = 1;
"""


def record_audit_events(events: list[dict], engine: sa.Engine, schema: str = TARGET_SCHEMA) -> None:
    """Create the audit table if needed and append events in one transaction."""
    if not events:
        return
    required = {"actor", "action", "status"}
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    values = []
    for event in events:
        if not required.issubset(event):
            raise ValueError(
                f"Audit event is missing fields: {sorted(required - set(event))}"
            )
        actor = str(event["actor"]).strip()
        action = str(event["action"]).strip()
        status = str(event["status"]).strip()
        if not actor or not action or not status:
            raise ValueError("Audit actor, action and status cannot be empty.")
        event_time = event.get("event_time_utc", now)
        if not isinstance(event_time, datetime):
            raise ValueError("Audit event_time_utc must be a datetime.")
        if event_time.tzinfo is not None:
            event_time = event_time.astimezone(timezone.utc).replace(tzinfo=None)
        item = {
            "event_id": str(uuid.uuid4()),
            "event_time_utc": event_time,
            "actor": actor[:256],
            "action": action[:40],
            "status": status[:24],
            "source_name": event.get("source_name"),
            "table_name": event.get("table_name"),
            "period_start": event.get("period_start"),
            "period_end": event.get("period_end"),
            "run_id": event.get("run_id"),
            "details": str(event.get("details", ""))[:4000],
            "artifact_path": (
                None if event.get("artifact_path") is None
                else str(event["artifact_path"])[:1000]
            ),
        }
        if item["period_start"] is not None and item["period_end"] is not None:
            validate_period(item["period_start"], item["period_end"])
        values.append(item)
    with engine.begin() as connection:
        connection.execute(sql_text(audit_create_sql(schema)))
        connection.execute(sql_text(audit_insert_sql(schema)), values)


def record_audit_event(event: dict, engine: sa.Engine, schema: str = TARGET_SCHEMA) -> None:
    """Create the audit table if needed and append one event."""
    record_audit_events([event], engine, schema)


def read_audit_events(engine: sa.Engine, row_limit: int = 50, schema: str = TARGET_SCHEMA) -> pd.DataFrame:
    """Read recent audit events without creating the table as a side effect."""
    if isinstance(row_limit, bool) or not isinstance(row_limit, int) or not 1 <= row_limit <= 1000:
        raise ValueError("row_limit must be between 1 and 1000")
    validate_table_name(schema)
    sa = require_sqlalchemy()
    if not sa.inspect(engine).has_table(AUDIT_TABLE, schema=schema):
        return pd.DataFrame()
    with engine.connect() as connection:
        return pd.read_sql(
            sql_text(audit_select_sql(schema)),
            connection,
            params={"row_limit": row_limit},
        )


def read_latest_load_events(engine: sa.Engine, schema: str = TARGET_SCHEMA) -> pd.DataFrame:
    """Read latest per-period load states; an absent audit table means no manifest."""
    validate_table_name(schema)
    sa = require_sqlalchemy()
    if not sa.inspect(engine).has_table(AUDIT_TABLE, schema=schema):
        return pd.DataFrame(
            columns=["table_name", "period_start", "period_end", "status", "event_time_utc", "details"]
        )
    with engine.connect() as connection:
        return pd.read_sql(sql_text(latest_load_events_sql(schema)), connection)


def list_periods(
    table_name: str,
    engine: sa.Engine,
    schema: str = TARGET_SCHEMA,
) -> pd.DataFrame:
    """Return the stored periods of one table (empty frame if none)."""
    with engine.connect() as connection:
        return pd.read_sql(sql_text(loaded_periods_sql(table_name, schema)), connection)


def delete_period(
    table_name: str,
    period_start: date,
    period_end: date,
    engine: sa.Engine,
    confirm: bool = False,
    schema: str = TARGET_SCHEMA,
) -> int:
    """Delete the rows of one exact period after explicit confirmation."""
    if confirm is not True:
        raise ValueError("Pass confirm=True to delete a stored period.")
    period_start, period_end = validate_period(period_start, period_end)
    with engine.begin() as connection:
        result = connection.execute(
            sql_text(delete_period_sql(table_name, schema)),
            {"period_start": period_start, "period_end": period_end},
        )
    return result.rowcount


def list_tables(
    engine: sa.Engine,
    prefix: Optional[str] = None,
    schema: str = TARGET_SCHEMA,
) -> list[str]:
    """List result tables, optionally restricted to a validated source prefix."""
    sa = require_sqlalchemy()
    verify_schema(engine, schema)
    if prefix is not None and not re.fullmatch(r"[a-z][a-z0-9_]{0,126}", prefix):
        raise ValueError("Invalid table prefix")

    names = sa.inspect(engine).get_table_names(schema=schema)
    if prefix is not None:
        names = [name for name in names if name.startswith(prefix)]
    return sorted(names)
