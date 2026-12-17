"""Service layer: load/replace, delete and preview validation result tables.

Database access goes through ``validation_tools.connection`` (lazy imports),
so nothing here needs a database until one of the functions is called.
"""

import uuid
import getpass
import threading
import time
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed

from validation_app import catalog, preflight
from validation_app.periods import (
    as_date,
    period_label,
    validate_month_period,
    validate_period,
)
from validation_tools import connection

LOAD_MODES = {"replace", "append"}


def _load_audit_action(job, mode):
    if mode == "append":
        return "INSERT"
    if job.get("status") == "new":
        return "INSERT"
    return "UPDATE"


def load_tables(
    selections, start_date, end_date, mode, reader=None, writer=None, log=print,
    actor=None,
):
    """Load one period for every selected table (see ``run_jobs``)."""
    start_date, end_date = validate_month_period(start_date, end_date)
    if not selections:
        raise ValueError("Choose at least one table.")
    jobs = [{"selection": item, "start": start_date, "end": end_date} for item in selections]
    return run_jobs(jobs, mode, reader, writer, log, actor)


def _validate_job_period(start, end, daily_test_only):
    if daily_test_only:
        return validate_period(start, end)
    return validate_month_period(start, end)


def run_jobs(
    jobs, mode, reader=None, writer=None, log=print, actor=None, max_workers=3,
    daily_test_only=False,
):
    """Run the raw source query of each (table, period) job and save it.

    ``replace`` swaps only rows of the exact period; ``append`` adds another
    snapshot. The table is created automatically on the first non-empty
    result. An empty result never changes existing rows. One failing job
    does not stop the others.
    """
    if mode not in LOAD_MODES:
        raise ValueError("Unknown save mode.")
    if not jobs:
        raise ValueError("Choose at least one table.")
    if isinstance(max_workers, bool) or not isinstance(max_workers, int) or max_workers < 1:
        raise ValueError("max_workers must be a positive integer.")

    run_id = str(uuid.uuid4())
    selections = list(dict.fromkeys(job["selection"] for job in jobs))
    for job in jobs:
        _validate_job_period(job["start"], job["end"], daily_test_only)
    checks = preflight.check_queries(
        selections, jobs[0]["start"], jobs[0]["end"]
    )
    result = {
        "run_id": run_id, "loaded": {}, "skipped": [], "failed": {},
        "preflight": checks,
    }
    failed_checks = {
        check["selection"]: check
        for check in checks if check["status"] != "PASS"
    }
    if failed_checks:
        failed_names = ", ".join(
            check["table_name"]
            for check in checks if check["status"] != "PASS"
        )
        for check in checks:
            if check["status"] != "PASS":
                log(
                    f"PREFLIGHT {check['status']} {check['source_view']} "
                    f"| {check['query_name']}: {check['details']}"
                )
        for job in jobs:
            check = failed_checks.get(job["selection"])
            start, end = _validate_job_period(
                job["start"], job["end"], daily_test_only
            )
            key = (
                f"{catalog.table_name(*job['selection'])} "
                f"[{period_label((start, end))}]"
            )
            result["failed"][key] = (
                preflight.failure_message(check)
                if check
                else f"Not run because another selected query failed preflight: {failed_names}."
            )
        report_path = preflight.write_report(checks)
        result["preflight_report"] = str(report_path)
        audit_events = []
        for job in jobs:
            source, topic = job["selection"]
            start_date, end_date = _validate_job_period(
                job["start"], job["end"], daily_test_only
            )
            check = failed_checks.get(job["selection"])
            audit_events.append({
                "actor": actor or getpass.getuser(),
                "action": _load_audit_action(job, mode),
                "status": "FAILED" if check else "NOT_RUN",
                "source_name": catalog.SOURCES[source][0],
                "table_name": catalog.table_name(source, topic),
                "period_start": start_date,
                "period_end": end_date,
                "run_id": run_id,
                "details": (
                    f"Preflight failed: {check['details']}"
                    if check else
                    "Not run because another selected query failed preflight."
                ),
                "event_time_utc": datetime.now(timezone.utc),
            })
        audit_writer = writer
        own_audit_writer = audit_writer is None
        try:
            audit_writer = audit_writer or connection.connect_writer()
            connection.record_audit_events(audit_events, audit_writer)
        except Exception as error:
            result["audit_error"] = str(error)
            log(f"AUDIT FAILED: {error}")
        finally:
            if own_audit_writer and audit_writer is not None:
                audit_writer.dispose()
        log(
            f"Aborted before running source queries or saving data. "
            f"Preflight report: {report_path}"
        )
        return result

    save = connection.update_data if mode == "replace" else connection.add_data
    supplied_reader = reader
    own_writer = writer is None
    writer = writer or connection.connect_writer()

    audit_events = []
    started_at = time.perf_counter()
    worker_count = min(max_workers, len(jobs))
    if supplied_reader is not None:
        worker_count = 1
        if max_workers > 1:
            log("Using one worker because a reader instance was supplied; reader instances are not shared across threads.")

    reader_local = threading.local()
    table_locks = {}
    table_locks_guard = threading.Lock()
    log_guard = threading.Lock()

    def safe_log(message):
        with log_guard:
            log(message)

    def run_one(number, job):
        source, topic = job["selection"]
        start_date, end_date = _validate_job_period(
            job["start"], job["end"], daily_test_only
        )
        table = catalog.table_name(source, topic)
        key = f"{table} [{period_label((start_date, end_date))}]"
        query_name = f"q{topic:02d}_{catalog.TOPICS[topic][0]}"
        prefix = f"[{number}/{len(jobs)}]"
        safe_log(f"{prefix} START {period_label((start_date, end_date))} | {query_name} | {table}")
        job_started = time.perf_counter()
        audit = {
            "actor": actor or getpass.getuser(),
            "action": _load_audit_action(job, mode),
            "source_name": catalog.SOURCES[source][0], "table_name": table,
            "period_start": start_date, "period_end": end_date,
            "run_id": result["run_id"],
        }
        try:
            if supplied_reader is None:
                if not hasattr(reader_local, "reader"):
                    reader_local.reader = connection.connect_reader()
                job_reader = reader_local.reader
            else:
                job_reader = supplied_reader

            query = catalog.raw_query(source, topic)(start_date, end_date)
            frame = job_reader.GetDataFromBI(query)
            with table_locks_guard:
                table_lock = table_locks.setdefault(table, threading.Lock())
            if frame.empty:
                with table_lock:
                    connection.create_table(frame, table, writer)
                audit.update({
                    "status": "EMPTY",
                    "details": "Query completed successfully with zero result rows; existing rows were preserved.",
                })
                return number, key, "EMPTY", 0, None, audit

            with table_lock:
                rows = save(frame, table, result["run_id"], start_date, end_date, writer)
            audit.update({
                "status": "SUCCESS",
                "details": f"Saved {rows} rows using mode={mode}.",
            })
            return number, key, "SUCCESS", rows, None, audit
        except Exception as error:
            audit.update({"status": "FAILED", "details": str(error)})
            return number, key, "FAILED", 0, str(error), audit
        finally:
            audit["event_time_utc"] = datetime.now(timezone.utc)

    try:
        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            futures = {
                executor.submit(run_one, number, job): number
                for number, job in enumerate(jobs, 1)
            }
            completed = 0
            for future in as_completed(futures):
                number, key, status, rows, error, audit = future.result()
                completed += 1
                elapsed = time.perf_counter() - started_at
                rate = completed / elapsed if elapsed else 0
                eta = (len(jobs) - completed) / rate if rate else 0
                if status == "SUCCESS":
                    result["loaded"][key] = rows
                elif status == "EMPTY":
                    result["skipped"].append(key)
                else:
                    result["failed"][key] = error
                audit_events.append(audit)
                safe_log(
                    f"[{completed}/{len(jobs)}] {status:<7} {key}: "
                    f"{rows if status != 'FAILED' else error} "
                    f"| {elapsed:.1f}s elapsed | {rate * 60:.1f} jobs/min | ETA {eta:.1f}s"
                )
        if audit_events:
            try:
                connection.record_audit_events(audit_events, writer)
            except Exception as error:
                result["audit_error"] = str(error)
                log(f"AUDIT FAILED: {error}")
    finally:
        if own_writer:
            writer.dispose()
    return result


def existing_tables(engine=None):
    """Return the catalog tables that currently exist in validation_db."""
    own_engine = engine is None
    engine = engine or connection.connect_writer()
    try:
        saved = set(connection.list_tables(engine))
    finally:
        if own_engine:
            engine.dispose()
    return [
        selection
        for selection in catalog.TABLES
        if catalog.table_name(*selection) in saved
    ]


def delete_tables(selections, engine=None, log=print, actor=None):
    """Permanently drop the selected tables (confirmation is the caller's job)."""
    own_engine = engine is None
    engine = engine or connection.connect_writer()
    try:
        for selection in selections:
            table = catalog.table_name(*selection)
            try:
                connection.delete_table(table, engine, confirm=True)
            except Exception as error:
                try:
                    connection.record_audit_event({
                        "actor": actor or getpass.getuser(), "action": "DROP_TABLE",
                        "status": "FAILED", "source_name": catalog.SOURCES[selection[0]][0],
                        "table_name": table, "details": str(error),
                    }, engine)
                except Exception as audit_error:
                    raise RuntimeError(
                        f"Dropping {table} failed ({error}); recording the failure "
                        f"in the audit log also failed ({audit_error})."
                    ) from error
                raise
            try:
                connection.record_audit_event({
                    "actor": actor or getpass.getuser(), "action": "DROP_TABLE",
                    "status": "SUCCESS", "source_name": catalog.SOURCES[selection[0]][0],
                    "table_name": table, "details": "Entire result table dropped.",
                }, engine)
            except Exception as audit_error:
                raise RuntimeError(
                    f"Table {table} was dropped, but its audit record could not be saved: "
                    f"{audit_error}"
                ) from audit_error
            log(f"Deleted table: {table}")
    finally:
        if own_engine:
            engine.dispose()


def inventory(engine=None):
    """Return {selection: [period dicts]} for every catalog table that exists.

    Each period dict has start, end, rows, runs and loaded_at. Tables that do
    not exist are missing from the result.
    """
    own_engine = engine is None
    engine = engine or connection.connect_writer()
    try:
        saved = set(connection.list_tables(engine))
        latest_loads = connection.read_latest_load_events(engine)
        result = {}
        for selection in catalog.TABLES:
            table = catalog.table_name(*selection)
            if table not in saved:
                continue
            frame = connection.list_periods(table, engine)
            result[selection] = [
                {
                    "start": as_date(row.period_start),
                    "end": as_date(row.period_end),
                    "rows": int(row.row_count),
                    "runs": int(row.run_count),
                    "loaded_at": row.last_loaded_at,
                    "empty_snapshot": False,
                }
                for row in frame.itertuples(index=False)
            ]
        table_to_selection = {
            catalog.table_name(*selection): selection for selection in catalog.TABLES
        }
        for event in latest_loads.itertuples(index=False):
            if str(event.status).upper() != "EMPTY":
                continue
            selection = table_to_selection.get(event.table_name)
            if selection is None or event.table_name not in saved:
                continue
            period_start, period_end = as_date(event.period_start), as_date(event.period_end)
            periods = result.setdefault(selection, [])
            existing = next(
                (item for item in periods
                 if item["start"] == period_start and item["end"] == period_end),
                None,
            )
            empty_period = {
                "start": period_start, "end": period_end, "rows": 0, "runs": 1,
                "loaded_at": event.event_time_utc, "empty_snapshot": True,
            }
            if existing is None:
                periods.append(empty_period)
            else:
                periods[periods.index(existing)] = empty_period
    finally:
        if own_engine:
            engine.dispose()
    return result


def period_status(stored, start, end):
    """Classify one requested period against a table's stored periods.

    Returns (status, stored_period) where status is "exists" (exact period
    stored), "overlap" (another stored period overlaps it) or "new".
    """
    start, end = validate_period(start, end)
    for item in stored:
        if item["start"] == start and item["end"] == end:
            return "exists", item
    for item in stored:
        if item["start"] <= end and item["end"] >= start:
            return "overlap", item
    return "new", None


def plan_jobs(selections, periods, stored_inventory, daily_test_only=False):
    """Build one job per (table, period) with its current database status."""
    jobs = []
    for selection in selections:
        stored = stored_inventory.get(selection, [])
        for start, end in periods:
            start, end = _validate_job_period(start, end, daily_test_only)
            status, match = period_status(stored, start, end)
            jobs.append({
                "selection": selection,
                "table": catalog.table_name(*selection),
                "start": start,
                "end": end,
                "status": status,
                "stored": match,
                "table_exists": selection in stored_inventory,
            })
    return jobs


def delete_periods(items, engine=None, log=print, actor=None):
    """Delete exact stored periods: items are (selection, start, end)."""
    own_engine = engine is None
    engine = engine or connection.connect_writer()
    total = 0
    try:
        for selection, start, end in items:
            start, end = validate_period(start, end)
            table = catalog.table_name(*selection)
            try:
                rows = connection.delete_period(table, start, end, engine, confirm=True)
            except Exception as error:
                try:
                    connection.record_audit_event({
                        "actor": actor or getpass.getuser(), "action": "DELETE_PERIOD",
                        "status": "FAILED", "source_name": catalog.SOURCES[selection[0]][0],
                        "table_name": table, "period_start": start, "period_end": end,
                        "details": str(error),
                    }, engine)
                except Exception as audit_error:
                    raise RuntimeError(
                        f"Deleting {table} for {period_label((start, end))} failed "
                        f"({error}); recording the failure also failed ({audit_error})."
                    ) from error
                raise
            try:
                connection.record_audit_event({
                    "actor": actor or getpass.getuser(), "action": "DELETE_PERIOD",
                    "status": "SUCCESS", "source_name": catalog.SOURCES[selection[0]][0],
                    "table_name": table, "period_start": start, "period_end": end,
                    "details": f"Deleted {rows} rows for the exact period.",
                }, engine)
            except Exception as audit_error:
                raise RuntimeError(
                    f"Deleted {rows} rows from {table} for {period_label((start, end))}, "
                    f"but the audit record could not be saved: {audit_error}"
                ) from audit_error
            total += max(rows or 0, 0)
            log(f"Deleted {table} [{period_label((start, end))}]: {rows} rows")
    finally:
        if own_engine:
            engine.dispose()
    return total


def select_sql_preview(selection, start_date, end_date):
    """Return the raw source SELECT for one table; no database access."""
    return catalog.raw_query(*selection)(start_date, end_date)


def run_daily_check(
    selections, sample_dates, reader=None, writer=None, log=print, actor=None,
    jobs=None, selected_jobs=None,
):
    """Load selected daily snapshots using the monthly plan and save process."""
    selections = list(dict.fromkeys(selections))
    if not selections:
        raise ValueError("Choose at least one query.")
    invalid = [item for item in selections if item not in catalog.TABLES]
    if invalid:
        raise ValueError(f"Unknown query selections: {invalid}")
    sample_dates = tuple(as_date(value) for value in sample_dates)
    if len(sample_dates) != 2 or sample_dates[0] == sample_dates[1]:
        raise ValueError("Choose two distinct daily sample dates.")

    all_jobs = [
        {"selection": selection, "start": sample_date, "end": sample_date}
        for sample_date in sample_dates
        for selection in selections
    ]
    if jobs is None:
        stored = inventory()
        jobs = plan_jobs(
            selections,
            [(sample_date, sample_date) for sample_date in sample_dates],
            stored,
            daily_test_only=True,
        )
    jobs = list(jobs)
    planned = {
        (job["selection"], job["start"], job["end"]): job for job in jobs
    }
    valid_periods = {
        (job["selection"], job["start"], job["end"])
        for job in all_jobs
    }
    if any(key not in valid_periods for key in planned):
        raise ValueError("Daily load plan contains a query or date not selected.")
    load_jobs = jobs if selected_jobs is None else list(selected_jobs)
    if any(
        (job["selection"], job["start"], job["end"]) not in planned
        for job in load_jobs
    ):
        raise ValueError("Daily load selection is not part of the full plan.")
    load_result = (
        run_jobs(
            load_jobs,
            "replace",
            reader=reader,
            writer=writer,
            log=log,
            actor=actor,
            max_workers=3,
            daily_test_only=True,
        )
        if load_jobs else {
            "run_id": str(uuid.uuid4()), "loaded": {}, "skipped": [],
            "failed": {}, "audit_error": None,
        }
    )
    results = []
    attempted = {
        (job["selection"], job["start"], job["end"]): job for job in load_jobs
    }
    for job in all_jobs:
        source, topic = job["selection"]
        sample_date = job["start"]
        key_tuple = (job["selection"], sample_date, sample_date)
        key = (
            f"{catalog.table_name(source, topic)} "
            f"[{period_label((sample_date, sample_date))}]"
        )
        if key_tuple not in attempted:
            planned_job = planned.get(key_tuple)
            status = (
                "SKIPPED_EXISTING"
                if planned_job and planned_job["status"] == "exists"
                else "SKIPPED_NOT_REQUESTED"
            )
            error = ""
        elif key in load_result["loaded"]:
            status, error = "SUCCESS", ""
        elif key in load_result["skipped"]:
            status, error = "EMPTY", ""
        else:
            status, error = "FAILED", load_result["failed"].get(
                key, "Daily load did not return a result."
            )
        results.append({
            "source": source,
            "topic": topic,
            "date": sample_date,
            "status": status,
            "frame": None,
            "error": error,
            "run_id": load_result["run_id"],
        })
    return {
        "run_id": load_result["run_id"],
        "results": results,
        "loaded": load_result["loaded"],
        "skipped": load_result["skipped"],
        "failed": load_result["failed"],
        "audit_error": load_result.get("audit_error"),
        "preflight_report": load_result.get("preflight_report"),
    }


def static_storage_sql(selection):
    """Return period-replacement and DROP SQL that need no result columns."""
    table = f"{connection.TARGET_SCHEMA}.{catalog.table_name(*selection)}"
    delete_period = (
        f"DELETE FROM {table}\n"
        'WHERE "_validation_period_start" = :period_start\n'
        '  AND "_validation_period_end" = :period_end;'
    )
    return {"delete_period": delete_period, "drop": f"DROP TABLE IF EXISTS {table};"}


def result_storage_sql(selection, start_date, end_date, reader=None, engine=None):
    """Read the source (SELECT only) and build CREATE/INSERT/UPDATE SQL text."""
    start_date, end_date = validate_month_period(start_date, end_date)
    checks = preflight.check_queries([selection], start_date, end_date)
    failed = [check for check in checks if check["status"] != "PASS"]
    if failed:
        report_path = preflight.write_report(checks)
        raise RuntimeError(
            f"{preflight.failure_message(failed[0])}\n"
            f"Preflight report: {report_path}"
        )
    own_engine = engine is None
    reader = reader or connection.connect_reader()
    engine = engine or connection.connect_writer()
    try:
        frame = reader.GetDataFromBI(select_sql_preview(selection, start_date, end_date))
        return connection.table_sql_examples(
            frame, catalog.table_name(*selection), engine
        )
    finally:
        if own_engine:
            engine.dispose()