"""Export an auditable Excel catalog of every defined validation query."""

from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
import csv
import re
import uuid

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from validation_app import catalog

REPORTS_DIR = Path(__file__).resolve().parents[1] / "reports"
_HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
_TITLE_FILL = PatternFill("solid", fgColor="D9EAF7")
_ACTIVE_FILL = PatternFill("solid", fgColor="E2F0D9")
_INACTIVE_FILL = PatternFill("solid", fgColor="FFF2CC")
_SOURCE_DATE_RANGE = (date(2026, 1, 1), date(2026, 1, 31))
SOURCE_COLUMNS_FILE = Path(__file__).resolve().parents[1] / "db_table_view_columns.csv"
DUPLICATE_KEY_COLUMNS = {
    1: (
        "card_id_bi", "transaction_date", "transaction_time", "trip_id",
        "office_line_id", "stop_code", "device_number",
    ),
    2: (
        "trip_start_date", "agency_id", "trip_id", "office_line_id",
        "direction", "alternative", "trip_start_time",
    ),
    3: ("trip_date", "trip_key", "stop_sequence", "stop_code", "arrival_time"),
    4: (
        "trip_start_date", "trip_key", "stop_sequence", "open_door_datetime",
    ),
}
TRANSITION_CHECKS = {
    1: (
        ("כרטיס → פרופיל נוסע", ("card_id_bi", "passenger_profile_code", "passenger_profile")),
        ("שם תחנה → קוד תחנה", ("stop_name", "stop_code")),
        ("קוד תחנה → שם תחנה", ("stop_code", "stop_name")),
        ("קוד תחנה → יישוב", ("stop_code", "city_code", "city_name")),
        ("מקט קו → מפעיל", ("office_line_id", "agency_id", "agencyname")),
        ("רכב → מפעיל", ("license_plate", "agency_id", "agencyname")),
    ),
    2: (
        ("שם תחנת מוצא → קוד תחנה", ("origin_stop_name", "origin_stop_code")),
        ("שם תחנת יעד → קוד תחנה", ("destination_stop_name", "destination_stop_code")),
        ("קוד תחנה → שם תחנה", ("origin_stop_code", "origin_stop_name", "destination_stop_code", "destination_stop_name")),
        ("קוד תחנה → יישוב", ("origin_stop_code", "origin_city_code", "origin_city_name", "destination_stop_code", "destination_city_code", "destination_city_name")),
        ("מקט קו → מפעיל", ("office_line_id", "agency_id", "agency_name")),
        ("רכב → מפעיל", ("license_plate", "agency_id", "agency_name")),
    ),
    3: (
        ("שם תחנה → קוד תחנה", ("stop_name", "stop_code")),
        ("קוד תחנה → שם תחנה", ("stop_code", "stop_name")),
        ("קוד תחנה → יישוב", ("stop_code", "city_code", "city_name")),
        ("מקט קו → מפעיל", ("office_line_id", "agency_id", "agency_name")),
        ("רכב → מפעיל", ("license_plate", "agency_id", "agency_name")),
    ),
    4: (
        ("שם תחנה → קוד תחנה", ("stop_name", "stop_code")),
        ("קוד תחנה → שם תחנה", ("stop_code", "stop_name")),
        ("מקט קו → מפעיל", ("office_line_id", "agency_id", "agency_name")),
        ("רכב → מפעיל", ("license_plate", "agency_id", "agency_name")),
    ),
}
CATEGORICAL_CODE_LABELS = {
    1: {
        "card_type_code": "card_type",
        "passenger_profile_code": "passenger_profile",
        "device_type_code": "device_type",
        "journey_transfer_code": "journey_transfer",
        "ticket_type_code": "ticket_type",
        "cluster_sub_id": "cluster_sub_name",
    },
    3: {"period_code": "period_name"},
}
NUMERIC_CATEGORICAL_FIELDS = {
    "direction", "alternative", "day_of_week", "day_in_week",
    "station_version", "station_activity_type", "period_code",
    "line_type_code", "from_to_stop", "valid_trip",
    "event_with_out_exception", "stop_sequence", "stop_sequence_rishui",
}


def _strip_comments(sql):
    return re.sub(r"--[^\r\n]*|/\*.*?\*/", "", sql, flags=re.DOTALL)


def _split_projection(projection):
    items = []
    start = depth = 0
    quote = None
    index = 0
    while index < len(projection):
        char = projection[index]
        if quote:
            if char == quote:
                if index + 1 < len(projection) and projection[index + 1] == quote:
                    index += 1
                else:
                    quote = None
        elif char in {"'", '"'}:
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        elif char == "," and depth == 0:
            items.append(projection[start:index].strip())
            start = index + 1
        index += 1
    final = projection[start:].strip()
    if final:
        items.append(final)
    return items


def _top_level_from(sql, start):
    depth = 0
    quote = None
    index = start
    while index < len(sql):
        char = sql[index]
        if quote:
            if char == quote:
                if index + 1 < len(sql) and sql[index + 1] == quote:
                    index += 1
                else:
                    quote = None
        elif char in {"'", '"'}:
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        elif depth == 0 and sql[index:index + 4].upper() == "FROM":
            before_ok = index == 0 or not (sql[index - 1].isalnum() or sql[index - 1] == "_")
            after_ok = index + 4 == len(sql) or not (
                sql[index + 4].isalnum() or sql[index + 4] == "_"
            )
            if before_ok and after_ok:
                return index
        index += 1
    return None


def _output_columns(sql):
    clean_sql = _strip_comments(sql)
    selects = list(re.finditer(r"\bSELECT\b", clean_sql, flags=re.IGNORECASE))
    for selected in reversed(selects):
        from_index = _top_level_from(clean_sql, selected.end())
        if from_index is None:
            continue
        expressions = _split_projection(clean_sql[selected.end():from_index])
        names = []
        for expression in expressions:
            alias = re.search(
                r'\bAS\s+("?[A-Za-z_][A-Za-z0-9_$]*"?)\s*$',
                expression,
                flags=re.IGNORECASE,
            )
            if alias:
                names.append(alias.group(1).strip('"'))
                continue
            bare = re.search(r'([A-Za-z_][A-Za-z0-9_$]*)\s*$', expression)
            names.append(bare.group(1) if bare else expression)
        if names:
            return names
    return []


def _source_object(sql):
    matches = re.findall(
        r"\b(?:FROM|JOIN)\s+((?:dwh\.)?dbo\.[A-Za-z_][A-Za-z0-9_]*)",
        _strip_comments(sql),
        flags=re.IGNORECASE,
    )
    return ", ".join(dict.fromkeys(matches))


@lru_cache(maxsize=1)
def _source_columns_by_table():
    columns = {}
    with SOURCE_COLUMNS_FILE.open(encoding="utf-8-sig", newline="") as source_file:
        for row in csv.DictReader(source_file):
            if row["table_schema"].casefold() == "dbo":
                columns.setdefault(row["table_name"].casefold(), []).append(row)
    return columns


def _source_columns(source):
    source_sql = catalog.raw_query(source, 1)(*_SOURCE_DATE_RANGE)
    source_object = _source_object(source_sql).split(",", 1)[0].strip()
    table_name = source_object.rsplit(".", 1)[-1].casefold()
    rows = _source_columns_by_table().get(table_name)
    if not rows:
        raise RuntimeError(
            f"No source column inventory found for {source_object} in "
            f"{SOURCE_COLUMNS_FILE.name}."
        )
    return rows


def _column_category(column_name, data_type):
    name = column_name.casefold()
    type_name = data_type.casefold()
    if any(token in type_name for token in ("date", "time")):
        return "תאריך / זמן"
    numeric = any(
        token in type_name
        for token in ("integer", "numeric", "decimal", "double", "real", "smallint", "bigint")
    )
    identifier = (
        name.endswith(("_id", "_code", "_key"))
        or name in {
            "tripid", "license_plate", "route_short_name",
            "station_version", "direction", "alternative",
        }
    )
    if numeric and (identifier or name in NUMERIC_CATEGORICAL_FIELDS):
        return "מספרי — קוד / קטגוריה / מזהה / רצף"
    if numeric:
        return "מספרי — מדד / כמות / סכום / מרחק / זמן"
    if identifier:
        return "טקסט — מזהה / קוד"
    return "טקסט — קטגוריה / תיאור"


def _column_coverage_rows():
    rows = []
    for source in catalog.SOURCES:
        source_columns = _source_columns(source)
        known_fields = {row["column_name"] for row in source_columns}
        query_fields = {}
        for topic in catalog.TOPICS:
            sql = catalog.raw_query(source, topic)(*_SOURCE_DATE_RANGE)
            query_fields[topic] = set(_query_fields(sql, known_fields))

        source_object = _source_object(
            catalog.raw_query(source, 1)(*_SOURCE_DATE_RANGE)
        ).split(",", 1)[0].strip()
        duplicate_fields = set(DUPLICATE_KEY_COLUMNS[source])
        transition_fields = {}
        for relationship, fields in TRANSITION_CHECKS[source]:
            for field in fields:
                transition_fields.setdefault(field, []).append(relationship)

        for column in source_columns:
            name = column["column_name"]
            checked_topics = [
                topic for topic, fields in query_fields.items()
                if name in fields
            ]
            if name in duplicate_fields and 7 not in checked_topics:
                checked_topics.append(7)
            checked_topics.sort()
            check_names = []
            for topic in checked_topics:
                check_name = f"q{topic:02d}_{catalog.TOPICS[topic][0]}"
                if topic == 7 and name in duplicate_fields:
                    check_name += " (מפתח כפילות)"
                check_names.append(check_name)
            mapped_label = CATEGORICAL_CODE_LABELS.get(source, {}).get(name)
            notes = []
            if mapped_label:
                notes.append(f"קוד קטגוריאלי; q02 מעדיפה את שם הקטגוריה {mapped_label}.")
            if source == 1 and name == "transaction_type_code":
                notes.append("מסנן מקור בכל שאילתות המסלקה: transaction_type_code = 23.")
            if transition_fields.get(name):
                notes.append("מעברים: " + ", ".join(transition_fields[name]))
            rows.append({
                "source": catalog.SOURCES[source][0],
                "source_label": catalog.SOURCES[source][1],
                "source_object": source_object,
                "column": name,
                "data_type": column["data_type"],
                "category": _column_category(name, column["data_type"]),
                "checks": ", ".join(check_names) if check_names else "לא נבדק ישירות",
                "result_tables": ", ".join(
                    catalog.table_name(source, topic)
                    for topic in checked_topics
                ),
                "duplicate_key": "כן" if name in duplicate_fields else "לא",
                "transitions": ", ".join(transition_fields.get(name, [])),
                "notes": " ".join(notes),
            })
    return rows


def _assignment_and_duplicate_rows():
    rows = []
    for source in catalog.SOURCES:
        source_object = _source_object(
            catalog.raw_query(source, 6)(*_SOURCE_DATE_RANGE)
        ).split(",", 1)[0].strip()
        for relationship, fields in TRANSITION_CHECKS[source]:
            rows.append([
                catalog.SOURCES[source][1], source_object,
                catalog.table_name(source, 6), "q06 — מעברים ושיוכים",
                relationship, ", ".join(fields),
                "איתור שינוי במיפוי הראשי לאורך החודש וריבוי שיוכים ביום.",
            ])
        rows.append([
            catalog.SOURCES[source][1], source_object,
            catalog.table_name(source, 7), "q07 — כפילויות",
            "מפתח עסקי מורכב", " & ".join(DUPLICATE_KEY_COLUMNS[source]),
            "ספירת מפתחות כפולים ורשומות עודפות לפי המפתח המורכב.",
        ])
    return rows


def _profile_fields(profile_sql):
    fields = set()
    for output in _output_columns(profile_sql):
        for prefix in ("distinct_", "missing_"):
            if output.startswith(prefix):
                fields.add(output[len(prefix):])
    return fields


def _all_source_fields(source_sqls):
    fields = set()
    for sql in source_sqls:
        fields.update(
            re.findall(
                r"'([a-z][a-z0-9_]*)'::VARCHAR\(\d+\)\s+AS\s+field_name",
                sql,
                flags=re.IGNORECASE,
            )
        )
    return fields


def _query_fields(sql, known_fields):
    clean_sql = _strip_comments(sql)
    return sorted(
        field for field in known_fields
        if re.search(rf"(?<![A-Za-z0-9_$]){re.escape(field)}(?![A-Za-z0-9_$])",
                     clean_sql, flags=re.IGNORECASE)
    )


def _query_info(source, topic):
    module = catalog.SOURCE_MODULES[source]
    query = getattr(module, f"query_{topic:02d}")
    sql = query(*_SOURCE_DATE_RANGE)
    active = topic in module.QUERIES
    table_name = (
        catalog.table_name(source, topic)
        if topic in catalog.TOPICS
        else f"{catalog.SOURCES[source][0]}_q{topic:02d}_duplicates"
    )
    source_name = catalog.SOURCES[source][0]
    topic_label = catalog.TOPICS.get(topic, ("duplicates", "כפילויות"))[1]
    known_fields = {
        row["column_name"] for row in _source_columns(source)
    }
    known_fields.update(_profile_fields(module.query_01(*_SOURCE_DATE_RANGE)))
    known_fields.update(
        _all_source_fields(
            getattr(module, f"query_{number:02d}")(*_SOURCE_DATE_RANGE)
            for number in range(1, 8)
        )
    )
    fields = _query_fields(sql, known_fields)
    notes = []
    if not active:
        notes.append("השאילתה קיימת בקוד אך אינה פעילה בקטלוג ובהרצת הטבלאות.")
    if not fields:
        notes.append("לא זוהו אוטומטית עמודות מקור; יש לעיין ב-SQL המלא בגיליון.")
    return {
        "source": source,
        "source_name": source_name,
        "source_label": catalog.SOURCES[source][1],
        "topic": topic,
        "topic_label": topic_label,
        "table_name": table_name,
        "source_object": _source_object(sql),
        "active": active,
        "fields": fields,
        "outputs": _output_columns(sql),
        "sql": sql,
        "notes": " ".join(notes) if notes else "",
    }


def _style_sheet(sheet, header_row, max_column):
    sheet.sheet_view.rightToLeft = True
    for column in range(1, max_column + 1):
        cell = sheet.cell(header_row, column)
        cell.fill = _HEADER_FILL
        cell.font = Font(color="FFFFFF", bold=True)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for row in sheet.iter_rows(min_row=header_row + 1):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    sheet.row_dimensions[header_row].height = 30


def _add_query_sheet(workbook, info):
    sheet = workbook.create_sheet(f"s{info['source']}q{info['topic']:02d}")
    sheet.merge_cells("A1:D1")
    title = sheet["A1"]
    title.value = (
        f"{info['source_name']} / q{info['topic']:02d} — {info['topic_label']}"
    )
    title.fill = _TITLE_FILL
    title.font = Font(bold=True, size=14)
    title.alignment = Alignment(horizontal="right", vertical="center")
    sheet.append(["מאפיין", "ערך", "מאפיין", "ערך"])
    sheet.append(["מקור", info["source_label"], "אובייקט DB", info["source_object"]])
    sheet.append(["טבלת תוצאה", info["table_name"], "פעילה בהרצה", "כן" if info["active"] else "לא"])
    sheet.append(["סוג בדיקה", info["topic_label"], "מספר עמודות מקור", len(info["fields"])])
    if info["notes"]:
        sheet.append(["הערות", info["notes"], "", ""])
        sheet.merge_cells(start_row=sheet.max_row, start_column=2, end_row=sheet.max_row, end_column=4)

    field_header = sheet.max_row + 2
    sheet.cell(field_header, 1, "עמודות מקור ב־DB שנמצאו בשאילתה")
    sheet.cell(field_header, 2, "מטרת הבדיקה")
    sheet.cell(field_header, 3, "מדדי פלט קשורים")
    sheet.cell(field_header, 4, "סטטוס")
    for field in info["fields"] or ["לא זוהו אוטומטית — יש לעיין ב-SQL המלא"]:
        output_matches = [
            output for output in info["outputs"]
            if output.lower().endswith("_" + field.lower())
        ]
        sheet.append([
            field,
            info["topic_label"],
            ", ".join(output_matches) if output_matches else "ראו עמודות פלט ו-SQL",
            "בתחום הבדיקה" if info["active"] else "קיימת בקוד, לא פעילה",
        ])
    output_header = sheet.max_row + 2
    sheet.cell(output_header, 1, "עמודות הפלט של השאילתה")
    sheet.cell(output_header, 2, "משמעות")
    for output in info["outputs"]:
        sheet.append([
            output,
            "מדד/עמודת פלט כפי שמוגדרים ב-SELECT הסופי של השאילתה",
        ])
    sql_header = sheet.max_row + 2
    sheet.cell(sql_header, 1, "SQL מלא (מקור לביקורת)")
    sheet.cell(sql_header, 2, "שורה")
    sheet.cell(sql_header, 3, "SQL")
    for line_number, line in enumerate(info["sql"].splitlines(), 1):
        sheet.append(["", line_number, line])

    for header_row, width in ((2, 4), (field_header, 4),
                              (output_header, 2), (sql_header, 3)):
        _style_sheet(sheet, header_row, width)
    for row in range(field_header + 1, output_header):
        if not info["active"]:
            for cell in sheet[row]:
                cell.fill = _INACTIVE_FILL
        else:
            sheet.cell(row, 4).fill = _ACTIVE_FILL
    sheet.column_dimensions["A"].width = 38
    sheet.column_dimensions["B"].width = 46
    sheet.column_dimensions["C"].width = 58
    sheet.column_dimensions["D"].width = 28
    sheet.row_dimensions[1].height = 26


def export_query_inventory(output_path=None):
    """Write all 28 active validation queries to an Excel inventory."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if output_path is None:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        token = uuid.uuid4().hex[:6]
        output_path = REPORTS_DIR / f"Validation_Query_Inventory_{stamp}_{token}.xlsx"
    output_path = Path(output_path)
    if output_path.exists():
        raise FileExistsError(output_path)

    infos = [
        _query_info(source, topic)
        for source in catalog.SOURCES
        for topic in range(1, 8)
    ]
    workbook = Workbook()
    index = workbook.active
    index.title = "אינדקס"
    index.append([
        "מקור", "מספר", "שם בדיקה", "טבלת תוצאה", "פעילה", "אובייקט מקור ב־DB",
        "עמודות מקור שזוהו", "עמודות פלט", "הערות",
    ])
    for info in infos:
        index.append([
            info["source_label"],
            f"q{info['topic']:02d}",
            info["topic_label"],
            info["table_name"],
            "כן" if info["active"] else "לא — קיימת בקוד בלבד",
            info["source_object"],
            ", ".join(info["fields"]),
            ", ".join(info["outputs"]),
            info["notes"],
        ])
    _style_sheet(index, 1, 9)
    index.freeze_panes = "A2"
    index.auto_filter.ref = f"A1:{get_column_letter(9)}{index.max_row}"
    for column, width in {
        "A": 24, "B": 10, "C": 24, "D": 38, "E": 24,
        "F": 42, "G": 70, "H": 70, "I": 70,
    }.items():
        index.column_dimensions[column].width = width
    index.freeze_panes = "A2"

    guide = workbook.create_sheet("הנחיות")
    guide.append(["נושא", "הסבר"])
    guide.append([
        "היקף הקטלוג",
        "החוברת כוללת 7 שאילתות פעילות לכל אחד מארבעת המקורות: 28 גיליונות בדיקה.",
    ])
    guide.append([
        "פעילות בפועל",
        "כל q01–q07 פעילות בקטלוג ונשמרות ב־28 טבלאות תוצאה נפרדות.",
    ])
    guide.append([
        "עמודות מקור",
        "הגיליון 'עמודות מקור' כולל את כל עמודות ארבעת מקורות הנתונים, טיפוס DB, סיווג, בדיקות וטבלאות תוצאה. בכל גיליון q01–q07 מפורטות העמודות שזוהו בשאילתה וה-SQL המלא.",
    ])
    guide.append([
        "מעברים וכפילויות",
        "הגיליון 'מעברים וכפילויות' מפרט את שדות המקור בכל קשר q06 ואת מפתח הכפילויות המורכב של q07 לכל עולם.",
    ])
    guide.append([
        "סיווג שדות",
        "קודים ומזהים מספריים מופרדים ממדדים מספריים; שמות/תיאורים מוצגים כקטגוריות. הסיווג לפי טיפוס DB ושם העמודה, ויש לאמת ערכים לא מוכרים מול מקור הנתונים.",
    ])
    guide.append([
        "ספירות נוסעים (PC)",
        "בדיקות q01–q07 מבוססות על נתוני נסיעה, מפעיל, קו, תחנה וספירות נוסעים בתצוגת dbo.va_get_pc_trip_station_detail.",
    ])
    _style_sheet(guide, 1, 2)
    guide.freeze_panes = "A2"
    guide.column_dimensions["A"].width = 25
    guide.column_dimensions["B"].width = 120

    column_sheet = workbook.create_sheet("עמודות מקור")
    column_sheet.append([
        "עולם", "טבלת מקור", "עמודה", "טיפוס DB", "סיווג",
        "בדיקות לפי נושא", "טבלאות תוצאה", "מפתח כפילות q07",
        "מעברים q06", "הערות",
    ])
    for row in _column_coverage_rows():
        column_sheet.append([
            row["source_label"], row["source_object"], row["column"],
            row["data_type"], row["category"], row["checks"],
            row["result_tables"], row["duplicate_key"], row["transitions"],
            row["notes"],
        ])
    _style_sheet(column_sheet, 1, 10)
    column_sheet.freeze_panes = "A2"
    column_sheet.auto_filter.ref = f"A1:{get_column_letter(10)}{column_sheet.max_row}"
    for column, width in {
        "A": 24, "B": 44, "C": 34, "D": 24, "E": 38,
        "F": 60, "G": 70, "H": 24, "I": 60, "J": 70,
    }.items():
        column_sheet.column_dimensions[column].width = width

    assignment_sheet = workbook.create_sheet("מעברים וכפילויות")
    assignment_sheet.append([
        "עולם", "טבלת מקור", "טבלת תוצאה", "נושא",
        "קשר / מפתח", "עמודות מקור שנבדקות", "לוגיקת הבדיקה",
    ])
    for row in _assignment_and_duplicate_rows():
        assignment_sheet.append(row)
    _style_sheet(assignment_sheet, 1, 7)
    assignment_sheet.freeze_panes = "A2"
    assignment_sheet.auto_filter.ref = f"A1:{get_column_letter(7)}{assignment_sheet.max_row}"
    for column, width in {
        "A": 24, "B": 44, "C": 42, "D": 30,
        "E": 42, "F": 90, "G": 80,
    }.items():
        assignment_sheet.column_dimensions[column].width = width

    for info in infos:
        _add_query_sheet(workbook, info)

    workbook.save(output_path)
    workbook.close()
    return output_path
