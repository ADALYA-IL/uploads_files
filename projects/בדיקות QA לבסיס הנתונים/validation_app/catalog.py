"""Static catalog of the 4 sources x 7 topics = 28 validation tables."""

from validation_app.queries import (
    mislaka,
    pc_trip_station,
    rishui_bitzua,
    vm_stations,
)

SCHEMA_LABEL = "dwh_ds.validation_db"

SOURCES = {
    1: ("mislaka", "מסלקה ותיקופים"),
    2: ("rishui_bitzua", "רישוי וביצוע"),
    3: ("vm_stations", "תחנות VM"),
    4: ("pc_trip_station", "ספירות נוסעים (PC)"),
}
TOPICS = {
    1: ("profile", "פרופיל ושלמות"),
    2: ("categorical", "התפלגות קטגורית"),
    3: ("numeric", "סטטיסטיקה מספרית"),
    4: ("anomalies_duplicates", "חריגות עסקיות"),
    5: ("coverage", "כיסוי ופעילות"),
    6: ("assignments", "שינויי שיוך"),
    7: ("duplicates", "כפילויות"),
}
SOURCE_MODULES = {
    1: mislaka,
    2: rishui_bitzua,
    3: vm_stations,
    4: pc_trip_station,
}

# Ordered (source, topic) pairs; the position + 1 is the menu number.
TABLES = [(source, topic) for source in SOURCES for topic in TOPICS]


def table_name(source, topic):
    return f"{SOURCES[source][0]}_q{topic:02d}_{TOPICS[topic][0]}"


def raw_query(source, topic):
    """Return the raw source SQL function for one table."""
    return SOURCE_MODULES[source].QUERIES[topic]