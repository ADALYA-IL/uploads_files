"""Read-only preflight planning for source validation queries."""

from datetime import datetime
from functools import lru_cache
from pathlib import Path
import csv
import re
import uuid

from validation_app import catalog
from validation_tools import connection

REPORTS_DIR = Path(__file__).resolve().parents[1] / "reports"
SOURCE_COLUMNS_FILE = Path(__file__).resolve().parents[1] / "db_table_view_columns.csv"


def _source_view(sql):
    match = re.search(
        r"\bFROM\s+((?:dwh\.)?dbo\.[A-Za-z_][A-Za-z0-9_]*)",
        sql,
        flags=re.IGNORECASE,
    )
    return match.group(1) if match else "unknown"


@lru_cache(maxsize=None)
def _expected_source_columns(source_view):
    table_name = source_view.rsplit(".", 1)[-1]
    with SOURCE_COLUMNS_FILE.open(encoding="utf-8-sig", newline="") as source_file:
        rows = csv.DictReader(source_file)
        columns = {
            row["column_name"].casefold()
            for row in rows
            if row["table_schema"].casefold() == "dbo"
            and row["table_name"].casefold() == table_name.casefold()
        }
    if not columns:
        raise RuntimeError(
            f"No source-column inventory found for {source_view} in "
            f"{SOURCE_COLUMNS_FILE.name}."
        )
    return columns


def _error_details(error):
    original = getattr(error, "orig", None)
    return str(original if original is not None else error)


def check_queries(selections, start_date, end_date, engine=None):
    """Check source-view columns without fetching rows or planning validation SQL."""
    selections = list(dict.fromkeys(selections))
    if not selections:
        raise ValueError("Choose at least one query to preflight.")
    invalid = [item for item in selections if item not in catalog.TABLES]
    if invalid:
        raise ValueError(f"Unknown query selections: {invalid}")

    checks = []
    for source, topic in selections:
        sql = catalog.raw_query(source, topic)(start_date, end_date)
        selection = (source, topic)
        checks.append({
            "selection": selection,
            "source": catalog.SOURCES[source][0],
            "source_view": _source_view(sql),
            "query_name": f"q{topic:02d}_{catalog.TOPICS[topic][0]}",
            "table_name": catalog.table_name(source, topic),
            "check_start": str(start_date),
            "check_end": str(end_date),
            "status": "PENDING",
            "details": "",
        })

    own_engine = engine is None
    try:
        try:
            engine = engine or connection.connect_source_engine()
        except Exception as error:
            details = f"Could not connect to source database: {_error_details(error)}"
            for check in checks:
                check.update({"status": "CONNECTION_ERROR", "details": details})
            return checks

        source_views = dict.fromkeys(check["source_view"] for check in checks)
        for source_view in source_views:
            try:
                expected_columns = _expected_source_columns(source_view)
                with engine.connect() as db_connection:
                    result = db_connection.execute(
                        connection.sql_text(
                            f"SELECT * FROM {source_view} LIMIT 0"
                        )
                    )
                    actual_columns = {
                        str(column).casefold() for column in result.keys()
                    }
                    result.close()
                missing_columns = sorted(expected_columns - actual_columns)
                if missing_columns:
                    status = "FAIL"
                    details = (
                        "Source columns missing from the view: "
                        + ", ".join(missing_columns)
                    )
                else:
                    status = "PASS"
                    details = (
                        f"Found {len(expected_columns)} inventoried source columns; "
                        "no rows were fetched."
                    )
            except Exception as error:
                status = "FAIL"
                details = _error_details(error)

            for check in checks:
                if check["source_view"] == source_view:
                    check.update({"status": status, "details": details})
        return checks
    finally:
        if own_engine and engine is not None:
            engine.dispose()


def format_report(checks):
    passed = sum(check["status"] == "PASS" for check in checks)
    failed = len(checks) - passed
    lines = [
        "Source SQL preflight report",
        f"Checked at: {datetime.now().astimezone().isoformat(timespec='seconds')}",
        "Mode: zero-row source schema check only; no source rows were fetched "
        "and no tables were written.",
        f"Summary: {passed} passed, {failed} failed, {len(checks)} checked.",
        "",
    ]
    for check in checks:
        lines.extend([
            f"[{check['status']}] {check['table_name']} | "
            f"{check['source_view']} | {check['query_name']}",
            f"  Source: {check['source']}",
            f"  SQL date range: {check['check_start']} through {check['check_end']}",
            f"  Details: {check['details']}",
            "",
        ])
    return "\n".join(lines)


def write_report(checks, output_path=None):
    """Write a copyable UTF-8 diagnostic report and return its path."""
    if output_path is None:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = REPORTS_DIR / (
            f"Source_Query_Preflight_{timestamp}_{uuid.uuid4().hex[:8]}.txt"
        )
    else:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(format_report(checks), encoding="utf-8")
    return output_path


def failure_message(check):
    return (
        f"Preflight failed for {check['source_view']} "
        f"({check['query_name']}): {check['details']}"
    )
