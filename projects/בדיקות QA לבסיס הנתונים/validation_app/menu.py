"""Simple numeric text menus for the validation application.

Every list accepts one number, several numbers by comma (1,3), ranges (2-5)
or "all". Enter takes the default shown in [brackets]; 0 cancels.
"""

import sys
import getpass
import time
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from validation_app import catalog, loading, preflight, query_inventory, reporting
from validation_app.periods import (
    last_full_month,
    last_n_months,
    add_months,
    month_count,
    month_end,
    month_periods,
    parse_period,
    period_label,
    previous_month,
    previous_year,
    daily_test_days,
    until_last_month,
    validate_month_period,
)
from validation_app.report_queries import (
    read_table,
    summarize_q06_snapshot,
    summarize_q07_snapshot,
)
from validation_tools import connection

ALL_WORLDS = len(catalog.SOURCES) + 1
EXACT_TABLES = ALL_WORLDS + 1
ALL_TOPICS = len(catalog.TOPICS) + 1
STATUS_TEXT = {"new": "NEW", "exists": "EXISTS", "overlap": "OVERLAP"}
SOURCE_LABELS = {
    1: "Mislaka & Validation Records",
    2: "Licensing & Execution",
    3: "VM Stations",
    4: "Passenger Counts (PC)",
}
TOPIC_LABELS = {
    1: "Missing Values & Profile",
    2: "Categorical Distribution",
    3: "Numeric Metrics",
    4: "Business Anomalies",
    5: "Coverage & Continuity",
    6: "Transitions & Assignments",
    7: "Compare Sources",
}
REPORT_SUMMARY_WORKERS = 3


# --------------------------------------------------------------------------
# Input helpers
# --------------------------------------------------------------------------

def ask_int(prompt, default=None):
    value = input(prompt).strip()
    if not value and default is not None:
        return default
    if not value.isdigit():
        raise ValueError("Enter a number.")
    return int(value)


def ask_float(prompt, default):
    value = input(f"{prompt} [{default}]: ").strip()
    if not value:
        return default
    try:
        return float(value)
    except ValueError as error:
        raise ValueError("Enter a number.") from error


def parse_choices(text, maximum):
    """Parse '1', '1,3', '2-5', '1,4-6' or 'all' into sorted unique numbers."""
    text = text.strip().lower()
    if text in {"all", "a", "*"}:
        return list(range(1, maximum + 1))
    numbers = set()
    for part in text.split(","):
        part = part.strip()
        if "-" in part:
            low, _, high = part.partition("-")
            if not (low.strip().isdigit() and high.strip().isdigit()):
                raise ValueError(f"Bad range: '{part}'. Example: 2-5")
            low, high = int(low), int(high)
            if low > high:
                raise ValueError(f"Bad range: '{part}'. Start must be <= end.")
            numbers.update(range(low, high + 1))
        elif part.isdigit():
            numbers.add(int(part))
        else:
            raise ValueError(f"Bad value: '{part}'. Use numbers, commas and ranges.")
    if not numbers or min(numbers) < 1 or max(numbers) > maximum:
        raise ValueError(f"Choose numbers between 1 and {maximum}.")
    return sorted(numbers)


def ask_choices(prompt, maximum, default=None):
    """Return chosen numbers; [] means cancel (0)."""
    value = input(prompt).strip()
    if not value and default is not None:
        value = str(default)
    if value == "0":
        return []
    return parse_choices(value, maximum)


def confirm(prompt):
    return input(f"{prompt} 1. Yes / 0. No [0]: ").strip() == "1"


def confirm_twice(word):
    """Two-step safety check: Yes, then type a word exactly."""
    if not confirm("Are you sure?"):
        print("Cancelled.")
        return False
    if input(f"Type {word} to confirm: ").strip() != word:
        print(f"'{word}' was not typed. Cancelled.")
        return False
    return True


def ask_actor():
    """Capture the operator for database and report audit events."""
    default = getpass.getuser()
    value = input(f"Operator name [{default}]: ").strip()
    return value or default


# --------------------------------------------------------------------------
# Table selection: world (source) -> topics, or exact table numbers
# --------------------------------------------------------------------------

def table_status(selection, stored):
    if stored is None:
        return ""
    if selection not in stored:
        return "  [not created yet]"
    periods = stored[selection]
    if not periods:
        return "  [exists, empty]"
    last = max(periods, key=lambda item: item["end"])
    return f"  [exists: {len(periods)} periods, last {period_label((last['start'], last['end']))}]"


def world_status(source, stored, allowed):
    if stored is None:
        return ""
    tables = [item for item in allowed if item[0] == source]
    present = sum(item in stored for item in tables)
    return f"  [{present}/{len(catalog.TOPICS)} tables exist]"


def ask_exact_tables(allowed, stored):
    print("\nTables:")
    for number, selection in enumerate(catalog.TABLES, 1):
        note = table_status(selection, stored) if selection in allowed else "  [not available]"
        print(f"  {number:>2}. {catalog.table_name(*selection):<34}{note}")
    numbers = ask_choices("Tables - e.g. 1 | 1,9,15 | 1-7 | all (0 = cancel): ", len(catalog.TABLES))
    selections = [catalog.TABLES[number - 1] for number in numbers]
    blocked = [catalog.table_name(*item) for item in selections if item not in allowed]
    if blocked:
        raise ValueError("Not available: " + ", ".join(blocked))
    return selections


def ask_table_selection(available=None, stored=None):
    """Choose tables by world and topic; returns (source, topic) pairs or [].

    ``available`` limits the choice (for example to tables that exist);
    ``stored`` (inventory) shows what exists next to every option.
    """
    allowed = list(catalog.TABLES if available is None else available)
    print("\nChoose one or more worlds, then checks, or choose exact result tables.")
    print("Insert/Update also support selecting nonconsecutive months on the next screen.")
    print("\nWorld (source):")
    for number, (code, _) in catalog.SOURCES.items():
        print(
            f"  {number}. {code:<18} {SOURCE_LABELS[number]}"
            f"{world_status(number, stored, allowed)}"
        )
    print(f"  {ALL_WORLDS}. All worlds")
    print(f"  {EXACT_TABLES}. Pick exact tables (1-{len(catalog.TABLES)})")
    print("  0. Cancel")
    world_value = input(
        f"Choose - e.g. 1 | 1,3 [{ALL_WORLDS}]: "
    ).strip() or str(ALL_WORLDS)
    worlds = (
        [ALL_WORLDS]
        if world_value.lower() in {"all", "a", "*"}
        else [] if world_value == "0"
        else parse_choices(world_value, EXACT_TABLES)
    )
    if not worlds:
        return []
    if EXACT_TABLES in worlds:
        if len(worlds) > 1:
            raise ValueError(f"Option {EXACT_TABLES} cannot be combined with others.")
        return ask_exact_tables(allowed, stored)
    sources = list(catalog.SOURCES) if ALL_WORLDS in worlds else worlds

    print("\nTopics:")
    for number, (code, _) in catalog.TOPICS.items():
        note = ""
        if stored is not None:
            present = sum((source, number) in stored for source in sources)
            note = f"  [exists in {present}/{len(sources)} selected worlds]"
        print(f"  {number}. q{number:02d}_{code:<13} {TOPIC_LABELS[number]}{note}")
    print(f"  {ALL_TOPICS}. All topics")
    print("  0. Cancel")
    topics = ask_choices(
        f"Choose - e.g. 1 | 1,4 | 2-5 [{ALL_TOPICS}]: ", ALL_TOPICS, default=ALL_TOPICS
    )
    if not topics:
        return []
    if ALL_TOPICS in topics:
        topics = list(catalog.TOPICS)

    selections = [(s, t) for s in sources for t in topics if (s, t) in allowed]
    if not selections:
        raise ValueError("None of the chosen tables is available.")
    print(
        f"Selected {len(selections)} result tables across "
        f"{len(set(source for source, _ in selections))} world(s)."
    )
    return selections


def ask_report_worlds():
    """Choose one or more worlds for a report."""
    print("\nReport worlds (Enter selects all four; each world has seven check types):")
    for number, (code, _) in catalog.SOURCES.items():
        print(f"  {number}. {code:<18} {SOURCE_LABELS[number]}")
    print(f"  {ALL_WORLDS}. All worlds")
    print("  0. Cancel")
    value = input(
        f"Choose worlds - e.g. 1 | 1,3 (Enter = all {len(catalog.SOURCES)}): "
    ).strip() or str(ALL_WORLDS)
    if value.lower() in {"all", "a", "*"}:
        choices = [ALL_WORLDS]
    elif value == "0":
        return []
    else:
        choices = parse_choices(value, ALL_WORLDS)
    if ALL_WORLDS in choices:
        if len(choices) > 1:
            raise ValueError(f"{ALL_WORLDS} (all worlds) cannot be combined with individual choices.")
        return list(catalog.SOURCES)
    return choices


def ask_report_topics():
    """Choose which query topics to include in a report."""
    print("\nReport checks (names match sheets 01-07; each check runs for every selected world):")
    for number, (code, _) in catalog.TOPICS.items():
        print(f"  {number}. q{number:02d}_{code:<22} {TOPIC_LABELS[number]}")
    print(f"  {ALL_TOPICS}. All queries")
    print("  0. Cancel")
    choices = ask_choices(
        f"Choose checks - e.g. 1 | 1,3 | 1-3 (Enter = all {len(catalog.TOPICS)}): ",
        ALL_TOPICS,
        default=ALL_TOPICS,
    )
    if not choices:
        return []
    return list(catalog.TOPICS) if ALL_TOPICS in choices else choices


def ask_report_q06_mode(topics):
    if 6 not in topics:
        return "full"
    print(
        "\nq06 assignment snapshots can contain millions of rows and make "
        "monthly reports take a long time."
    )
    print("  1. Summarize in the database; compare key transition groups (recommended)")
    print("  2. Skip q06 entirely in this report")
    print("  3. Include every q06 detail row (may take a long time)")
    print("  0. Cancel report creation")
    choice = ask_int("Choose [1]: ", default=1)
    if choice == 0:
        return None
    if choice == 1:
        return "summary"
    if choice == 2:
        return "skip"
    if choice == 3:
        return "full"
    raise ValueError("Choose 0, 1, 2 or 3.")


def ask_report_output_mode(source_count):
    """Choose whether workbooks are combined, separated, or both."""
    if source_count <= 1:
        print("Output: one workbook for the selected world.")
        return "both"
    print("\nExcel output format:")
    print("  1. Separate workbook per world + one combined workbook (default)")
    print("  2. One combined workbook only")
    print("  3. Separate workbook per world only")
    print("  0. Cancel")
    choice = ask_int("Choose [1]: ", default=1)
    modes = {1: "both", 2: "combined", 3: "per_source"}
    if choice == 0:
        return None
    if choice not in modes:
        raise ValueError("Choose 0, 1, 2 or 3.")
    return modes[choice]


# --------------------------------------------------------------------------
# Dates
# --------------------------------------------------------------------------

def ask_periods(single=False):
    """Return full-month periods; [] cancels.

    With ``single=True``, a multi-month range is returned as one full-month
    span; snapshots are still queried month by month.
    """
    last = last_full_month()
    print("\nDates:")
    print(f"  1. Last full month                 ({period_label(last)})")
    print("  2. One full month                  (YYYY-MM)")
    print("  3. Consecutive month range         (from YYYY-MM to YYYY-MM)")
    print(f"  4. Last N full months              (until {period_label(last)})")
    print(f"  5. From a month until last month   (YYYY-MM -> {period_label(last)})")
    if not single:
        print("  6. Specific months                 (comma-separated YYYY-MM; gaps allowed)")
    print("  0. Cancel")
    choice = ask_int("Choose [1]: ", default=1)

    if choice == 0:
        return []
    if choice == 1:
        start, end = last
    elif choice == 2:
        start, end = parse_period(input("Month (YYYY-MM): "))
    elif choice == 3:
        start, _ = parse_period(input("From month (YYYY-MM): "))
        _, end = parse_period(input("To month (YYYY-MM): "))
    elif choice == 4:
        start, end = last_n_months(ask_int("How many months? "))
    elif choice == 5:
        start, end = until_last_month(input("From month (YYYY-MM): "))
    elif choice == 6 and not single:
        value = input("Months (comma-separated YYYY-MM, e.g. 2026-03,2026-07): ")
        month_values = [part.strip() for part in value.split(",") if part.strip()]
        if not month_values:
            raise ValueError("Choose at least one month.")
        periods = [
            validate_month_period(*parse_period(month))
            for month in month_values
        ]
        if len(periods) != len(set(periods)):
            raise ValueError("Months must be unique.")
        periods.sort()
        print("Months: " + ", ".join(period_label(period) for period in periods))
        return periods
    else:
        maximum = 5 if single else 6
        raise ValueError(f"Choose a number from 0 to {maximum}.")

    start, end = validate_month_period(start, end)
    periods = [(start, end)] if single else month_periods(start, end)
    print("Months: " + ", ".join(period_label(period) for period in periods))
    return periods


def ask_single_period():
    periods = ask_periods(single=True)
    return periods[0] if periods else None


def ask_report_target_month():
    default_period = last_full_month()
    print("\nTarget period to analyze:")
    print(f"  1. Last full month ({period_label(default_period)}) [default]")
    print("  2. Choose one month (YYYY-MM)")
    print("  3. Choose a consecutive range of 2–6 months")
    print("     Example: 3 months ending 2026-11 means 2026-09 through 2026-11")
    print("  4. Choose a calendar quarter (year + Q1/Q2/Q3/Q4)")
    print("  0. Cancel")
    choice = ask_int("Choose [1]: ", default=1)
    if choice == 0:
        return None
    if choice == 1:
        period = last_full_month()
    elif choice == 2:
        period = parse_period(input("Target month (YYYY-MM): "))
    elif choice == 3:
        months = ask_int("Months in each period (2–6): ")
        if months not in range(2, 7):
            raise ValueError("Choose a period length from 2 to 6 months.")
        end_month = parse_period(
            input("Target period end month (YYYY-MM): ")
        )[0]
        start_month = add_months(end_month, 1 - months)
        period = (start_month, month_end(end_month))
    elif choice == 4:
        year = ask_int("Quarter year (YYYY): ")
        quarter = ask_int("Quarter (1=Q1, 2=Q2, 3=Q3, 4=Q4): ")
        if quarter not in range(1, 5):
            raise ValueError("Choose a quarter from 1 to 4.")
        start_month_number = (quarter - 1) * 3 + 1
        start_month = parse_period(
            f"{year:04d}-{start_month_number:02d}"
        )[0]
        period = (start_month, month_end(add_months(start_month, 2)))
    else:
        raise ValueError("Choose 0, 1, 2, 3 or 4.")
    period = validate_month_period(*period)
    print(f"Target period selected: {_report_period_label(period)}")
    return period


def _report_period_label(period):
    start, end = period
    first = start.strftime("%m-%Y")
    last = end.strftime("%m-%Y")
    return first if first == last else f"{first}–{last}"


def ask_report_comparisons(target_period):
    length = month_count(*target_period)
    target_label = _report_period_label(target_period)
    next_start = add_months(target_period[0], length)
    next_period = (
        next_start,
        month_end(add_months(target_period[1].replace(day=1), length)),
    )
    next_period_is_complete = next_period[1] <= last_full_month()[1]
    print(f"\nChoose comparison periods for target {target_label}:")
    if length == 1:
        previous = previous_month(target_period)
        two_months_earlier = previous_month(previous)
        year_earlier = previous_year(target_period)
        print(
            "  1. Automatic [default]: previous month "
            f"({_report_period_label(previous)}), two months earlier "
            f"({_report_period_label(two_months_earlier)}), same month last year "
            f"({_report_period_label(year_earlier)})"
        )
        print("  2. Manual: choose any number of months (YYYY-MM, comma-separated)")
        print("  3. Previous month only")
        if next_period_is_complete:
            print("  4. Next month only")
            print("  5. Both adjacent months (previous and next)")
        else:
            print(
                f"  Next month ({_report_period_label(next_period)}) is not complete yet; "
                "forward comparison is unavailable."
            )
    else:
        previous_start = add_months(target_period[0], -length)
        previous_end = month_end(
            add_months(target_period[1].replace(day=1), -length)
        )
        year_start = add_months(target_period[0], -12)
        year_end = month_end(add_months(target_period[1].replace(day=1), -12))
        print(
            "  1. Automatic [default]: previous same-length period "
            f"({_report_period_label((previous_start, previous_end))}) and "
            f"same period last year ({_report_period_label((year_start, year_end))})"
        )
        print("  2. Manual: choose a different period of the same length")
        print("  3. Previous same-length period only")
        if next_period_is_complete:
            print("  4. Next same-length period only")
            print("  5. Both adjacent same-length periods")
        else:
            print(
                f"  Next period ({_report_period_label(next_period)}) is not complete yet; "
                "forward comparison is unavailable."
            )
    print("  0. Cancel")
    choice = ask_int("Choose [1] (automatic): ", default=1)
    if choice == 0:
        return None
    if choice == 1 and length == 1:
        previous = previous_month(target_period)
        periods = [previous, previous_month(previous), previous_year(target_period)]
        labels = [
            f"Previous month ({_report_period_label(periods[0])})",
            f"Two months prior ({_report_period_label(periods[1])})",
            f"Same month last year ({_report_period_label(periods[2])})",
        ]
        mode = "automatic"
    elif choice == 1:
        previous_start = add_months(target_period[0], -length)
        previous_end = month_end(
            add_months(target_period[1].replace(day=1), -length)
        )
        year_start = add_months(target_period[0], -12)
        year_end = month_end(add_months(target_period[1].replace(day=1), -12))
        periods = [(previous_start, previous_end), (year_start, year_end)]
        labels = [
            f"Previous period ({_report_period_label(periods[0])})",
            f"Same period last year ({_report_period_label(periods[1])})",
        ]
        mode = "automatic"
    elif choice == 2 and length == 1:
        value = input(
            "Comparison months (comma-separated YYYY-MM, e.g. 2026-10,2025-03): "
        ).strip()
        if not value:
            raise ValueError("Choose at least one comparison month.")
        periods = [
            validate_month_period(*parse_period(part.strip()))
            for part in value.split(",")
        ]
        if len(periods) != len(set(periods)):
            raise ValueError("Comparison months must be unique.")
        labels = [period[0].strftime("%m-%Y") for period in periods]
        mode = "manual"
    elif choice == 2:
        start = parse_period(
            input("Comparison period start month (YYYY-MM): ")
        )[0]
        end = month_end(add_months(start, length - 1))
        period = (start, end)
        if max(target_period[0], period[0]) <= min(target_period[1], period[1]):
            raise ValueError("Comparison periods cannot overlap.")
        periods = [period]
        labels = [
            f"{start.strftime('%m-%Y')}–{end.strftime('%m-%Y')}"
        ]
        mode = "manual"
    elif choice in {3, 4, 5}:
        if choice in {4, 5} and not next_period_is_complete:
            raise ValueError(
                f"The next comparison period "
                f"{_report_period_label(next_period)} is not complete yet."
            )
        previous_start = add_months(target_period[0], -length)
        previous_period = (
            previous_start,
            month_end(add_months(target_period[1].replace(day=1), -length)),
        )
        previous_label = "Previous month" if length == 1 else "Previous period"
        next_label = "Next month" if length == 1 else "Next period"
        if choice == 3:
            periods = [previous_period]
            labels = [f"{previous_label} ({_report_period_label(previous_period)})"]
        elif choice == 4:
            periods = [next_period]
            labels = [f"{next_label} ({_report_period_label(next_period)})"]
        else:
            periods = [previous_period, next_period]
            labels = [
                f"{previous_label} ({_report_period_label(previous_period)})",
                f"{next_label} ({_report_period_label(next_period)})",
            ]
        mode = "adjacent"
    else:
        raise ValueError("Choose 0, 1, 2, 3, 4 or 5.")

    if any(
        max(target_period[0], period[0]) <= min(target_period[1], period[1])
        for period in periods
    ):
        raise ValueError("Comparison periods cannot overlap the target period.")
    comparisons = [
        {
            "period": period,
            "label": label,
        }
        for period, label in zip(periods, labels)
    ]
    return mode, comparisons


# --------------------------------------------------------------------------
# Status and plans
# --------------------------------------------------------------------------

def print_plan(jobs):
    print(f"\n{'#':>3}  {'Table':<34} {'Period':<26} {'Status':<8} Stored")
    for number, job in enumerate(jobs, 1):
        stored = job["stored"]
        note = ""
        if stored:
            note = f"{stored['rows']} rows, loaded {stored['loaded_at']}"
            if job["status"] == "overlap":
                note = f"overlaps {period_label((stored['start'], stored['end']))}"
        elif not job["table_exists"]:
            note = "table will be created"
        label = period_label((job["start"], job["end"]))
        print(f"{number:>3}. {job['table']:<34} {label:<26} {STATUS_TEXT[job['status']]:<8} {note}")
    counts = {key: sum(job["status"] == key for job in jobs) for key in STATUS_TEXT}
    print(f"\nNEW: {counts['new']}   EXISTS: {counts['exists']}   OVERLAP: {counts['overlap']}")
    return counts


def print_result(result):
    print(
        f"\nRun {result['run_id']}: {len(result['loaded'])} loaded, "
        f"{len(result['skipped'])} skipped (empty), {len(result['failed'])} failed."
    )
    if result.get("preflight"):
        passed = sum(
            check["status"] == "PASS" for check in result["preflight"]
        )
        print(
            f"Source preflight: {passed}/{len(result['preflight'])} "
            "queries passed."
        )
    for key, error in result["failed"].items():
        print(f"  FAILED {key}: {error}")
    if result.get("preflight_report"):
        print(f"  Preflight report: {result['preflight_report']}")
    if result.get("audit_error"):
        print(f"  AUDIT ERROR: {result['audit_error']}")


def coverage_mark(stored, start, end):
    status, _ = loading.period_status(stored, start, end)
    return {"exists": "X", "overlap": "~", "new": "."}[status]


def print_coverage(selections, stored, months):
    """Print a table x month grid: X stored, ~ partly stored, . missing."""
    years = "".join(f"{m[0].year if m[0].month == 1 or i == 0 else '':<5}" for i, m in enumerate(months))
    print(f"\n{'':<34} {years}")
    print(f"{'Table':<34} " + "".join(f"{m[0].month:02d}   " for m in months))
    missing = []
    for selection in selections:
        marks = []
        for start, end in months:
            mark = coverage_mark(stored.get(selection, []), start, end)
            marks.append(f"{mark:<5}")
            if mark == ".":
                missing.append((selection, start, end))
        print(f"{catalog.table_name(*selection):<34} " + "".join(marks))
    print("\nX = stored   ~ = partly / other period   . = missing")
    print(f"Missing table-months: {len(missing)}")
    return missing


def status_action():
    stored = loading.inventory()
    print(f"\n{len(stored)}/{len(catalog.TABLES)} result tables exist in {catalog.SCHEMA_LABEL}.")
    selections = ask_table_selection(stored=stored)
    if not selections:
        return

    print(f"\n{'Table':<34} {'Exists':<7} {'Periods':>7}  {'First':<10} {'Last':<10} {'Rows':>9}  Last loaded")
    for selection in selections:
        periods = stored.get(selection)
        name = catalog.table_name(*selection)
        if not periods:
            print(f"{name:<34} {'yes' if periods is not None else 'no':<7} {0:>7}")
            continue
        first = min(item["start"] for item in periods)
        last = max(item["end"] for item in periods)
        rows = sum(item["rows"] for item in periods)
        loaded = max(str(item["loaded_at"]) for item in periods)
        print(f"{name:<34} {'yes':<7} {len(periods):>7}  {first!s:<10} {last!s:<10} {rows:>9}  {loaded}")

    print("\nMonth coverage:")
    print("  1. Last 12 full months (default)")
    print("  2. Choose dates")
    print("  0. Skip")
    choice = ask_int("Choose [1]: ", default=1)
    if choice == 0:
        return
    if choice == 1:
        start, end = last_n_months(12)
    elif choice == 2:
        period = ask_single_period()
        if period is None:
            return
        start, end = period
    else:
        raise ValueError("Choose 0, 1 or 2.")
    missing = print_coverage(selections, stored, month_periods(start, end))
    if missing and confirm(f"Insert all {len(missing)} missing table-months now?"):
        jobs = [
            {"selection": s, "start": a, "end": b, "status": "new"}
            for s, a, b in missing
        ]
        print_result(loading.run_jobs(jobs, "replace", actor=ask_actor()))


# --------------------------------------------------------------------------
# Actions
# --------------------------------------------------------------------------

def choose_jobs():
    """Shared first steps of insert/update: tables, dates and a status plan."""
    stored = loading.inventory()
    selections = ask_table_selection(stored=stored)
    if not selections:
        return None
    periods = ask_periods()
    if not periods:
        return None
    print(
        f"\nExecution plan: {len(selections)} table(s) × {len(periods)} "
        f"selected month(s) = {len(selections) * len(periods)} table-month snapshot(s)."
    )
    jobs = loading.plan_jobs(selections, periods, stored)
    print_plan(jobs)
    return jobs


def insert_action():
    jobs = choose_jobs()
    if not jobs:
        return
    new = [job for job in jobs if job["status"] == "new"]
    existing = sum(job["status"] == "exists" for job in jobs)
    overlaps = sum(job["status"] == "overlap" for job in jobs)
    if existing:
        print(
            f"{existing} table-month snapshot(s) already exist and will be skipped "
            "(use 3. Update to replace them)."
        )
    if overlaps:
        print(
            f"{overlaps} overlap stored periods and will be skipped to avoid "
            "ambiguous duplicate coverage."
        )
    if not new:
        print("Nothing new to insert.")
        return
    if confirm(f"Insert {len(new)} new table-month snapshot(s)?"):
        print_result(loading.run_jobs(new, "replace", actor=ask_actor()))


def update_action():
    jobs = choose_jobs()
    if not jobs:
        return
    existing = [job for job in jobs if job["status"] == "exists"]
    missing = [job for job in jobs if job["status"] == "new"]
    overlaps = [job for job in jobs if job["status"] == "overlap"]
    selected = existing
    if missing:
        print(f"\n{len(missing)} requested table-month snapshot(s) are not stored yet:")
        print("  1. Replace existing snapshots AND insert all missing snapshots (default)")
        print("  2. Replace existing snapshots only; skip missing snapshots")
        print("  0. Cancel")
        choice = ask_int("Choose [1]: ", default=1)
        if choice == 0:
            return
        if choice not in {1, 2}:
            raise ValueError("Choose 0, 1 or 2.")
        selected = existing + missing if choice == 1 else existing
    if overlaps:
        print(
            f"\n{len(overlaps)} requested table-month snapshot(s) overlap stored "
            "periods but are not exact matches."
        )
        print("They are skipped by default because writing them could duplicate coverage.")
        if confirm("Write these overlap periods as separate snapshots anyway?"):
            selected.extend(overlaps)
    if not selected:
        print("Nothing to update.")
        return
    replace_count = sum(job["status"] == "exists" for job in selected)
    insert_count = sum(job["status"] in {"new", "overlap"} for job in selected)
    action = (
        f"replace {replace_count} existing and insert {insert_count} new"
        if insert_count else f"replace {replace_count} existing"
    )
    if confirm(f"Confirm: {action} table-month snapshot(s)?"):
        print_result(loading.run_jobs(selected, "replace", actor=ask_actor()))


def delete_periods_flow(selections, stored, actor):
    found = {}
    for selection in selections:
        for item in stored.get(selection, []):
            found.setdefault((item["start"], item["end"]), []).append((selection, item["rows"]))
    if not found:
        print("The chosen tables have no stored periods.")
        return
    periods = sorted(found)
    print("\nStored periods:")
    for number, period in enumerate(periods, 1):
        tables = found[period]
        rows = sum(count for _, count in tables)
        print(f"  {number:>3}. {period_label(period):<26} in {len(tables):>2} tables, {rows} rows")
    numbers = ask_choices("Periods to delete - e.g. 1 | 1,3 | 2-4 | all (0 = cancel): ", len(periods))
    if not numbers:
        return
    items = []
    print("\nRows that will be deleted:")
    for number in numbers:
        start, end = periods[number - 1]
        for selection, rows in found[(start, end)]:
            items.append((selection, start, end))
            print(f"  {catalog.table_name(*selection):<34} {period_label((start, end)):<26} {rows} rows")
    if confirm_twice("DELETE"):
        loading.delete_periods(items, actor=actor)


def drop_tables_flow(selections, actor):
    print("\nTables that will be permanently dropped (all periods):")
    for selection in selections:
        print(f"  {catalog.table_name(*selection)}")
    if confirm_twice("DROP"):
        loading.delete_tables(selections, actor=actor)


def delete_action():
    stored = loading.inventory()
    if not stored:
        print("There are no result tables in the database.")
        return
    print("\nDelete:")
    print("  1. Delete stored periods (rows) - tables stay")
    print("  2. Drop whole tables")
    print("  0. Cancel")
    choice = ask_int("Choose: ")
    if choice == 0:
        return
    if choice not in {1, 2}:
        raise ValueError("Choose 0, 1 or 2.")
    selections = ask_table_selection(available=list(stored), stored=stored)
    if not selections:
        return
    actor = ask_actor()
    if choice == 1:
        delete_periods_flow(selections, stored, actor)
    else:
        drop_tables_flow(selections, actor)


def preview_action():
    selections = ask_table_selection()
    if not selections:
        return
    periods = ask_periods()
    if not periods:
        return
    live = confirm("Also build CREATE/INSERT SQL from the real result (runs the SELECT, read-only)?")
    for selection in selections:
        for period in periods:
            print(f"\n===== {catalog.table_name(*selection)} [{period_label(period)}] =====")
            print(loading.select_sql_preview(selection, *period))
            if live:
                statements = loading.result_storage_sql(selection, *period)
            else:
                statements = loading.static_storage_sql(selection)
            for name, sql in statements.items():
                print(f"\n-- {name.upper()}\n{sql}")


def ask_thresholds():
    defaults = reporting.DEFAULT_THRESHOLDS
    prompts = {
        "rate_warning": "Issue rate warning threshold (%)",
        "rate_severe": "Issue rate severe threshold (%)",
        "relative_warning": "Relative deterioration warning threshold (%)",
        "relative_severe": "Relative deterioration severe threshold (%)",
        "activity_warning": "Operational change threshold (%)",
    }
    print("\nThresholds (Enter keeps the default):")
    return reporting.validate_thresholds(
        {key: ask_float(text, defaults[key]) for key, text in prompts.items()}
    )


def report_action():
    sources = ask_report_worlds()
    if not sources:
        return
    topics = ask_report_topics()
    if not topics:
        return
    q06_mode = ask_report_q06_mode(topics)
    if q06_mode is None:
        return
    skipped_topics = {6} if q06_mode == "skip" else set()
    requested = [(source, topic) for source in sources for topic in topics]
    load_requested = [
        selection for selection in requested if selection[1] not in skipped_topics
    ]
    selected_worlds = ", ".join(catalog.SOURCES[source][0] for source in sources)
    selected_checks = ", ".join(
        f"q{topic:02d}_{catalog.TOPICS[topic][0]}" for topic in topics
    )
    print(f"Selected worlds: {selected_worlds}")
    print(f"Selected checks: {selected_checks}")
    print(
        f"Scope: {len(sources)} worlds × {len(topics)} checks = "
        f"{len(requested)} result tables per month."
    )
    if skipped_topics:
        print(
            "q06 comparison is skipped; its saved snapshots will not be read."
        )
    elif q06_mode == "summary" and 6 in topics:
        print(
            "q06 will be summarized in the database by transition type and "
            "relationship; individual rows remain in the saved snapshots."
        )
    q07_summary = 7 in topics
    if q07_summary:
        print(
            "q07 will use validated duplicate totals; individual duplicate keys "
            "will stay in the saved snapshots and won't be copied into Excel."
        )
    output_mode = ask_report_output_mode(len(sources))
    if output_mode is None:
        return
    expected_reports = (
        len(sources) + 1
        if output_mode == "both" and len(sources) > 1
        else 1 if output_mode == "combined" or len(sources) == 1
        else len(sources)
    )
    if output_mode == "both" and len(sources) > 1:
        output_description = f"{len(sources)} separate + 1 combined"
    elif output_mode == "combined":
        output_description = "one combined"
    elif output_mode == "per_source":
        output_description = "one per selected world"
    else:
        output_description = "one for the selected world"
    print(f"Expected output: {expected_reports} workbook(s) — {output_description}.")
    selected = ask_report_target_month()
    if selected is None:
        return
    comparison_selection = ask_report_comparisons(selected)
    if comparison_selection is None:
        return
    comparison_mode, comparisons = comparison_selection
    print(
        "Comparison months: "
        + ", ".join(item["label"] for item in comparisons)
    )
    print(
        "Severity is automatic: percentage changes are checked against thresholds; "
        "any change in key structural counts is severe."
    )
    thresholds = reporting.DEFAULT_THRESHOLDS
    compare_worlds = len(sources) > 1 and 1 in topics and confirm(
        "Compare q01 totals across the selected sources? Counts include trips, routes, "
        "agencies, stations, lines, clusters, cities, vehicles and shapes. "
        "Uses saved data only (does not rerun source queries); some counts may be "
        "unavailable for some sources."
    )
    requested_ranges = [selected] + [item["period"] for item in comparisons]
    periods = list(dict.fromkeys(
        month for period in requested_ranges for month in month_periods(*period)
    ))
    print("\nReport plan:")
    print(f"  Target: {_report_period_label(selected)}")
    print(
        "  Comparisons: "
        + ", ".join(item["label"] for item in comparisons)
    )
    print(
        f"  Data needed: {len(load_requested)} tables × {len(periods)} months "
        f"= {len(load_requested) * len(periods)} saved snapshots."
    )
    stored = loading.inventory()
    jobs = loading.plan_jobs(load_requested, periods, stored)
    existing = [job for job in jobs if job["status"] == "exists"]
    existing_periods = list(dict.fromkeys(
        (job["start"], job["end"]) for job in existing
    ))
    actor = None
    if existing_periods:
        print("\nSaved snapshots already exist for the requested report months:")
        for number, period in enumerate(existing_periods, 1):
            table_count = sum(
                (job["start"], job["end"]) == period for job in existing
            )
            print(
                f"  {number}. {period[0].strftime('%m-%Y')} "
                f"({table_count} table snapshots)"
            )
        print("  1. Use saved snapshots and create the report (default; no source queries)")
        print("  2. Reload selected months, then create the report")
        print("  0. Cancel report creation")
        choice = ask_int("Choose [1]: ", default=1)
        if choice == 0:
            return
        if choice not in {1, 2}:
            raise ValueError("Choose 0, 1 or 2.")
        if choice == 2:
            month_choices = ask_choices(
                "Months to reload (e.g. 1,3 or all; Enter = all, 0 = skip): ",
                len(existing_periods),
                default="all",
            )
            refresh_periods = {
                existing_periods[number - 1] for number in month_choices
            }
            refresh_jobs = [
                job for job in existing
                if (job["start"], job["end"]) in refresh_periods
            ]
            if refresh_jobs:
                actor = ask_actor()
                refresh_result = loading.run_jobs(
                    refresh_jobs, "replace", actor=actor
                )
                print_result(refresh_result)
                if refresh_result["failed"]:
                    print(
                        "Failed refreshes keep their previous saved snapshots; "
                        "the report will use those saved versions."
                    )
                stored = loading.inventory()
                jobs = loading.plan_jobs(requested, periods, stored)
            else:
                print("No saved months were selected for refresh; using existing data.")

    missing = [job for job in jobs if job["status"] != "exists"]
    if missing:
        print(f"\n{len(missing)} table-month snapshots are missing.")
        print_plan(missing)
        print("\n  1. Run missing checks, then create the report (recommended)")
        print("  2. Create the report without them; mark missing data as not checked")
        print("  0. Cancel report creation")
        choice = ask_int("Choose [1]: ", default=1)
        if choice == 0:
            return
        if choice not in {1, 2}:
            raise ValueError("Choose 0, 1 or 2.")
        if choice == 1:
            if actor is None:
                actor = ask_actor()
            print_result(loading.run_jobs(missing, "replace", actor=actor))
            stored = loading.inventory()
            jobs = loading.plan_jobs(requested, periods, stored)
            missing = [job for job in jobs if job["status"] != "exists"]
            if missing:
                print(f"\n{len(missing)} table-month snapshots remain missing or did not return data.")
                print_plan(missing)
                if not confirm("Create the report and mark those table-months as not checked?"):
                    print("Report cancelled.")
                    return
        else:
            print("Unavailable table-months will be marked as not checked in the report.")
    if actor is None:
        actor = ask_actor()

    requested_snapshots = {
        (source, topic, start, end)
        for source, topic in load_requested
        for start, end in periods
    }
    available_snapshots = {
        (source, topic, period["start"], period["end"])
        for (source, topic), stored_periods in stored.items()
        for period in stored_periods
        if (source, topic, period["start"], period["end"]) in requested_snapshots
    }
    empty_snapshots = {
        (source, topic, period["start"], period["end"])
        for source, topic in load_requested
        for period in stored.get((source, topic), [])
        if period.get("empty_snapshot")
        and (source, topic, period["start"], period["end"]) in requested_snapshots
    }

    report_started = time.perf_counter()
    def report_progress(message):
        print(f"  {message}")

    print(
        "\nStarting report: reading saved snapshots, comparing periods, "
        "and creating the Excel workbook..."
    )
    engine = None
    status, details, output_paths = "FAILED", "", []
    report_generated_at = None

    read_cache = {}
    read_cache_errors = {}

    def cached_reader(reader_engine, source, topic, period):
        key = (source, topic, period[0], period[1])
        if key in read_cache_errors:
            raise read_cache_errors[key]
        if key not in read_cache:
            table = catalog.table_name(source, topic)
            if topic == 6 and q06_mode == "summary":
                report_progress(
                    f"Summarizing {table} [{period[0]:%Y-%m}] in the database"
                )
                read_cache[key] = summarize_q06_snapshot(
                    reader_engine, source, period[0], period[1]
                )
            elif topic == 7 and q07_summary:
                report_progress(
                    f"Summarizing and validating {table} "
                    f"[{period[0]:%Y-%m}] in the database"
                )
                read_cache[key] = summarize_q07_snapshot(
                    reader_engine, source, period[0], period[1]
                )
            else:
                report_progress(
                    f"Fetching {table} [{period[0]:%Y-%m}] from the result table"
                )
                read_cache[key] = read_table(reader_engine, source, topic, period)
        else:
            report_progress(
                f"Reusing cached {catalog.table_name(source, topic)} "
                f"[{period[0]:%Y-%m}] snapshot"
            )
        return read_cache[key]

    try:
        engine = connection.connect_writer()
        summary_jobs = []
        for source in sources:
            for start, end in periods:
                if (
                    q06_mode == "summary"
                    and (source, 6, start, end) in available_snapshots
                    and (source, 6, start, end) not in empty_snapshots
                ):
                    summary_jobs.append((source, 6, start, end))
                if (
                    q07_summary
                    and (source, 7, start, end) in available_snapshots
                    and (source, 7, start, end) not in empty_snapshots
                ):
                    summary_jobs.append((source, 7, start, end))
        if summary_jobs:
            worker_count = min(REPORT_SUMMARY_WORKERS, len(summary_jobs))
            print(
                f"Preparing {len(summary_jobs)} compact q06/q07 summaries "
                f"with up to {worker_count} workers..."
            )
            with ThreadPoolExecutor(max_workers=worker_count) as executor:
                future_jobs = {
                    executor.submit(
                        (
                            summarize_q06_snapshot
                            if topic == 6 else summarize_q07_snapshot
                        ),
                        engine,
                        source,
                        start,
                        end,
                    ): (source, topic, start, end)
                    for source, topic, start, end in summary_jobs
                }
                for completed, future in enumerate(
                    as_completed(future_jobs), 1
                ):
                    key = future_jobs[future]
                    try:
                        read_cache[key] = future.result()
                        outcome = "ready"
                    except Exception as error:
                        read_cache_errors[key] = error
                        outcome = f"failed: {type(error).__name__}: {error}"
                    report_progress(
                        f"q{key[1]:02d} summary {completed}/{len(summary_jobs)} "
                        f"{catalog.table_name(key[0], key[1])} "
                        f"[{key[2]:%Y-%m}] {outcome}"
                    )
        report_arguments = {
            "reader": cached_reader,
            "empty_snapshots": empty_snapshots,
            "available_snapshots": available_snapshots,
            "skipped_topics": skipped_topics,
            "q06_summary": q06_mode == "summary",
            "q07_summary": q07_summary,
        }
        comparison_reports = []
        for number, item in enumerate(comparisons, 1):
            comparison_started = time.perf_counter()
            print(
                f"Comparing {_report_period_label(selected)} with "
                f"{item['label']} ({number}/{len(comparisons)})..."
            )
            built_report = reporting.build_report(
                engine, selected, item["period"], requested, thresholds,
                cross_world_sources=sources if compare_worlds else [],
                **report_arguments,
                progress=report_progress,
            )
            if month_count(*selected) > 1:
                built_report = reporting.aggregate_period_report(built_report)
            comparison_reports.append((item["label"], built_report))
            print(
                f"Comparison finished in "
                f"{time.perf_counter() - comparison_started:.1f} seconds."
            )
        print("Combining comparison results...")
        report = reporting.merge_comparison_reports(
            comparison_reports, comparisons, mode=comparison_mode
        )
        report_generated_at = datetime.now().astimezone()
        report["generated_at"] = report_generated_at
        report_progress("Comparison results combined.")
        report_progress("Writing the Excel workbook:")
        if output_mode == "both":
            output_paths = reporting.export_reports(
                report, progress=report_progress
            )
        else:
            output_paths = reporting.export_reports(
                report, output_mode=output_mode, progress=report_progress
            )
        tables = ",".join(catalog.table_name(*selection) for selection in requested)
        details = (
            f"Selected={selected[0]}..{selected[1]}; "
            f"comparison_mode={comparison_mode}; "
            f"comparisons={','.join(item['label'] for item in comparisons)}; tables={tables}"
            f"; missing_table_months={len(missing)}; cross_world={compare_worlds}; "
            f"skipped_topics={','.join(map(str, sorted(skipped_topics)))}; "
            f"output_mode={output_mode}; "
            f"artifacts={','.join(str(path) for path in output_paths)}"
        )
        missing_outputs = [path for path in output_paths if not Path(path).is_file()]
        if not output_paths or missing_outputs:
            status = "FAILED"
            details += "; export verification failed"
            print(
                "REPORT NOT SAVED: Excel output file(s) missing after export: "
                + (", ".join(str(path) for path in missing_outputs)
                   if missing_outputs else "export returned no files")
            )
            print(
                f"Report creation stopped after "
                f"{time.perf_counter() - report_started:.1f} seconds."
            )
        else:
            status = "SUCCESS"
            for path in output_paths:
                print(f"Report saved: {path}")
            print(
                f"Report creation complete ({time.perf_counter() - report_started:.1f} seconds)."
            )
    except Exception as error:
        details = str(error) or type(error).__name__
        print(f"REPORT NOT SAVED: {type(error).__name__}: {details}")
        print(
            f"Report creation stopped after "
            f"{time.perf_counter() - report_started:.1f} seconds."
        )
        raise
    finally:
        if engine is not None:
            try:
                audit_events = [{
                    "actor": actor, "action": "REPORT", "status": status,
                    "period_start": selected[0], "period_end": selected[1],
                    "event_time_utc": (
                        report_generated_at.astimezone(timezone.utc)
                        if report_generated_at is not None else datetime.now(timezone.utc)
                    ),
                    "details": (
                        f"{details}; report_generated_at="
                        f"{report_generated_at.isoformat(timespec='seconds')}; "
                        f"excel_file={Path(path).name}"
                        if report_generated_at is not None else details
                    ),
                    "artifact_path": str(path),
                } for path in output_paths]
                if not audit_events:
                    audit_events = [{
                        "actor": actor, "action": "REPORT", "status": status,
                        "period_start": selected[0], "period_end": selected[1],
                        "event_time_utc": (
                            report_generated_at.astimezone(timezone.utc)
                            if report_generated_at is not None else datetime.now(timezone.utc)
                        ),
                        "details": details, "artifact_path": None,
                    }]
                connection.record_audit_events(audit_events, engine)
            except Exception as audit_error:
                print(f"AUDIT ERROR: {audit_error}")
            finally:
                engine.dispose()


def daily_test_report_action():
    print(
        "\n!!! WARNING: Daily extraction is for testing only — "
        "DO NOT USE FOR OPERATIONS !!!"
    )
    sources = ask_report_worlds()
    if not sources:
        return
    topics = ask_report_topics()
    if not topics:
        return
    sample_dates = daily_test_days()
    selections = [(source, topic) for source in sources for topic in topics]
    print(
        f"Only two days will be checked: {sample_dates[0]} (previous month) and "
        f"{sample_dates[1]} (two months prior)."
    )
    print(
        f"{len(selections) * len(sample_dates)} queries are planned, with daily "
        "snapshots saved/replaced in the database and up to 3 parallel workers."
    )
    print(
        "Snapshots are saved to the same result tables as monthly runs. A daily "
        "snapshot replaces only that day; it does not replace a full monthly snapshot."
    )
    stored = loading.inventory()
    jobs = loading.plan_jobs(
        selections,
        [(sample_date, sample_date) for sample_date in sample_dates],
        stored,
        daily_test_only=True,
    )
    print_plan(jobs)
    existing = [job for job in jobs if job["status"] == "exists"]
    new = [job for job in jobs if job["status"] == "new"]
    overlaps = [job for job in jobs if job["status"] == "overlap"]
    print("\n  1. Insert new days only; skip existing days")
    print("  2. Replace existing days AND insert new days")
    print("  3. Replace existing days only")
    print("  0. Cancel")
    choice = ask_int("Choose [2]: ", default=2)
    if choice == 0:
        return
    if choice not in {1, 2, 3}:
        raise ValueError("Choose 0, 1, 2 or 3.")
    if choice == 1:
        selected_jobs = list(new)
    elif choice == 2:
        selected_jobs = existing + new
    else:
        selected_jobs = list(existing)
    if overlaps:
        print(
            f"{len(overlaps)} days overlap snapshots stored for a different period; "
            "they are not exact daily snapshots."
        )
        if choice in {2, 3} and confirm(
            "Save the overlapping days as separate daily snapshots too?"
        ):
            selected_jobs.extend(overlaps)
    if not confirm("Run the selected loads and create the daily Excel report?"):
        print("Daily test cancelled.")
        return

    daily_started = time.perf_counter()
    print("\nStarting daily test: loading the two days, comparing results, and creating Excel...")
    load_result = loading.run_daily_check(
        selections, sample_dates, jobs=jobs, selected_jobs=selected_jobs
    )
    results = load_result["results"]
    engine = connection.connect_writer()
    try:
        daily_progress = lambda message: print(f"  {message}")
        report = reporting.build_daily_report(
            load_result, sample_dates, selections, engine=engine, reader=read_table,
            progress=daily_progress,
        )
        report_generated_at = datetime.now().astimezone()
        report["generated_at"] = report_generated_at
        output_paths = reporting.export_reports(
            report, output_mode="combined",
            progress=daily_progress,
        )
        failed = sum(result["status"] == "FAILED" for result in results)
        try:
            connection.record_audit_events([{
                "actor": getpass.getuser(),
                "action": "REPORT",
                "status": "SUCCESS",
                "period_start": sample_dates[0],
                "period_end": sample_dates[0],
                "event_time_utc": report_generated_at.astimezone(timezone.utc),
                "run_id": load_result["run_id"],
                "details": (
                    f"Daily comparison {sample_dates[0]} vs {sample_dates[1]}; "
                    f"failed_loads={failed}; report_generated_at="
                    f"{report_generated_at.isoformat(timespec='seconds')}; "
                    f"excel_file={Path(output_path).name}"
                ),
                "artifact_path": str(output_path),
            } for output_path in output_paths], engine)
        except Exception as audit_error:
            print(f"REPORT AUDIT FAILED: {audit_error}")
        for output_path in output_paths:
            print(f"Daily test report saved: {output_path}")
        print(
            f"Completed {len(results)} daily loads; {failed} failed. "
            "Saved snapshots were read back from the validation tables. "
            "The workbook uses the standard eight-sheet comparison-report format. "
            f"Total time: {time.perf_counter() - daily_started:.1f} seconds."
        )
        if load_result.get("audit_error"):
            print(f"LOAD AUDIT FAILED: {load_result['audit_error']}")
        if load_result.get("preflight_report"):
            print(f"Preflight report: {load_result['preflight_report']}")
    finally:
        engine.dispose()


def audit_action():
    engine = connection.connect_writer()
    try:
        events = connection.read_audit_events(engine, 50)
    finally:
        engine.dispose()
    if events.empty:
        print("No audit events have been recorded yet.")
        return
    print("\nLatest audit events (UTC):")
    display = events.rename(columns={
        "event_time_utc": "time_utc",
        "actor": "username",
        "action": "task",
    })
    preferred = [
        "time_utc", "username", "task", "status", "source_name",
        "table_name", "period_start", "period_end", "run_id", "details",
        "artifact_path",
    ]
    columns = [column for column in preferred if column in display.columns]
    columns.extend(column for column in display.columns if column not in columns)
    print(display[columns].to_string(index=False, max_rows=50))


def query_inventory_action():
    path = query_inventory.export_query_inventory()
    print(f"Query inventory saved: {path}")


def source_preflight_action():
    selections = ask_table_selection()
    if not selections:
        return
    start, end = last_full_month()
    print(
        "\nChecking source-view columns only. "
        "No source rows are fetched and no result tables are written."
    )
    checks = preflight.check_queries(selections, start, end)
    report_path = preflight.write_report(checks)
    passed = sum(check["status"] == "PASS" for check in checks)
    print(
        f"Source preflight: {passed}/{len(checks)} queries passed; "
        f"{len(checks) - passed} failed."
    )
    for check in checks:
        if check["status"] != "PASS":
            print(
                f"  {check['status']} {check['source_view']} | "
                f"{check['query_name']} | {check['table_name']}: "
                f"{check['details']}"
            )
    print(f"Copyable diagnostics saved: {report_path}")


# --------------------------------------------------------------------------
# Main menu
# --------------------------------------------------------------------------

ACTIONS = {
    1: ("View saved data and missing periods", status_action),
    2: ("Insert missing periods only (skip periods already saved)", insert_action),
    3: ("Replace saved periods; optionally insert missing periods", update_action),
    4: ("Delete saved periods or permanently drop tables", delete_action),
    5: ("Create a monthly comparison report (use saved data or load missing)", report_action),
    6: ("Preview SQL (read-only; no data changes)", preview_action),
    7: ("View recent activity log", audit_action),
    8: ("Export the list of validation checks to Excel", query_inventory_action),
    9: ("Check source columns (read-only; no data load)", source_preflight_action),
    10: ("Create a daily test report (two days; not for operations)", daily_test_report_action),
}


def main_menu():
    print(f"\nData validation - {catalog.SCHEMA_LABEL}")
    print("Tip: lists accept 1 | 1,3 | 2-5 | all. Months can be YYYY-MM lists.")
    print("     Enter = default.  0 = back/cancel.")
    while True:
        print("\nMain menu:")
        for number, (title, _) in ACTIONS.items():
            print(f"  {number}. {title}")
        print("  0. Exit")
        try:
            choice = ask_int("Choose an option: ")
        except EOFError:
            return
        except ValueError as error:
            print(f"Input error: {error}")
            continue
        if choice == 0:
            print("Goodbye.")
            return
        if choice not in ACTIONS:
            print(f"Input error: choose 0-{max(ACTIONS)}.")
            continue
        try:
            ACTIONS[choice][1]()
        except (EOFError, KeyboardInterrupt):
            print("\nCancelled.")
        except Exception as error:
            print(f"Error: {error or type(error).__name__}")


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    main_menu()
    return 0
