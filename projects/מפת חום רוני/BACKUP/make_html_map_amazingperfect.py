import base64
import html
import json
import re
import zipfile
from pathlib import Path

import pandas as pd


WORKBOOK = Path("DATA_ALL.xlsx")
SECURITY_WORKBOOK = Path("workplan.xlsx")
MAIN_KMZ_FILE = Path("פוליגונים 1.4.kmz")
SUB_KMZ_FILE = Path("תתי פוליגונים.kmz")
SECURITY_ICON_FILE = Path("securityicon.png")
OUTPUT = Path("interactive_map.html")

SHEET = "נקי"
SECURITY_SHEET = "תוכנית"


# -----------------------------------------------------------------------------
# General helpers
# -----------------------------------------------------------------------------
def clean_text(value):
    return "" if pd.isna(value) else str(value).strip()


def safe_html(value):
    return html.escape(clean_text(value)).replace("\n", "<br>")


def to_date_str(value):
    if pd.isna(value):
        return None
    try:
        return pd.to_datetime(value, dayfirst=True).strftime("%Y-%m-%d")
    except Exception:
        return None


def to_hour_str(value):
    if pd.isna(value):
        return None

    if hasattr(value, "hour"):
        return f"{int(value.hour):02d}"

    text = str(value).strip()
    match = re.search(r"(^|\D)([01]?\d|2[0-3])\s*:", text)
    if match:
        return f"{int(match.group(2)):02d}"

    try:
        number = float(value)
        if 0 <= number < 1:
            return f"{int(number * 24) % 24:02d}"
        return f"{pd.to_datetime(value).hour:02d}"
    except Exception:
        return None


def load_icon_base64():
    if not SECURITY_ICON_FILE.exists():
        return None
    return base64.b64encode(SECURITY_ICON_FILE.read_bytes()).decode("ascii")


# -----------------------------------------------------------------------------
# KML / KMZ handling
# -----------------------------------------------------------------------------
def extract_kml_text(source_path):
    if not source_path.exists():
        print(f"Warning: polygon file not found: {source_path}")
        return None

    if source_path.suffix.lower() == ".kml":
        return source_path.read_text(encoding="utf-8", errors="replace")

    try:
        with zipfile.ZipFile(source_path) as archive:
            names = [name for name in archive.namelist() if name.lower().endswith(".kml")]
            if not names:
                return None

            selected = next(
                (name for name in names if Path(name).name.lower() == "doc.kml"),
                names[0],
            )
            return archive.read(selected).decode("utf-8", errors="replace")
    except Exception as exc:
        print(f"Warning: could not read {source_path}: {exc}")
        return None


def parse_polygons(source_path):
    kml = extract_kml_text(source_path)
    if not kml:
        return []

    polygons = []

    for block in re.findall(r"<Placemark\b.*?</Placemark>", kml, flags=re.S | re.I):
        name_match = re.search(r"<name>(.*?)</name>", block, flags=re.S | re.I)
        name = (
            html.unescape(re.sub(r"\s+", " ", name_match.group(1)).strip())
            if name_match
            else "Unnamed"
        )

        rings = []
        for coordinate_block in re.findall(
            r"<coordinates>(.*?)</coordinates>",
            block,
            flags=re.S | re.I,
        ):
            ring = []
            for token in re.split(r"\s+", coordinate_block.strip()):
                parts = token.split(",")
                if len(parts) < 2:
                    continue
                try:
                    longitude = float(parts[0])
                    latitude = float(parts[1])
                    ring.append([latitude, longitude])
                except ValueError:
                    continue

            if len(ring) >= 3:
                rings.append(ring)

        if rings:
            polygons.append({"name": name, "rings": rings})

    return polygons


def point_in_ring(latitude, longitude, ring):
    inside = False
    previous = len(ring) - 1

    for current in range(len(ring)):
        current_lat, current_lon = ring[current]
        previous_lat, previous_lon = ring[previous]

        intersection = (
            (current_lon > longitude) != (previous_lon > longitude)
            and latitude
            < (previous_lat - current_lat)
            * (longitude - current_lon)
            / ((previous_lon - current_lon) or 1e-12)
            + current_lat
        )

        if intersection:
            inside = not inside

        previous = current

    return inside


def point_in_polygon(latitude, longitude, rings):
    if not rings:
        return False

    return point_in_ring(latitude, longitude, rings[0]) and not any(
        point_in_ring(latitude, longitude, hole) for hole in rings[1:]
    )


# -----------------------------------------------------------------------------
# Popup content
# -----------------------------------------------------------------------------
def tooltip_html(row):
    fields = [
        ("אירוע", row.get("מס אירוע")),
        ("תאריך", row.get("date_str")),
        ("שעה", f"{row.get('hour_str')}:00"),
        ("עיר", row.get("עיר")),
        ("כתובת", row.get("כתובת")),
        ("סיווג", row.get("סיווג האירוע")),
        ("תת אירוע", row.get("תת אירוע")),
    ]
    return "<br>".join(f"{key}: {safe_html(value)}" for key, value in fields)


def popup_html(row):
    fields = [
        ("תאריך", row.get("תאריך")),
        ("שעה", row.get("שעת קבלת האירוע")),
        ("עיר", row.get("עיר")),
        ("כתובת", row.get("כתובת")),
        ("קו", row.get("קו אוטובוס")),
        ("מפעיל", row.get("חברה/ מפעיל")),
        ("סיווג", row.get("סיווג האירוע")),
        ("תת אירוע", row.get("תת אירוע")),
        ("תיאור", row.get("תיאור מלא של האירוע")),
    ]

    body = "<br>".join(
        f"<b>{key}:</b> {safe_html(value)}" for key, value in fields
    )

    return (
        "<div dir='rtl' style='text-align:right;max-width:360px'>"
        f"<b>אירוע {safe_html(row.get('מס אירוע'))}</b><br>{body}</div>"
    )


def find_column(frame, candidates, fallback_index=None):
    normalized = {str(column).strip().lower(): column for column in frame.columns}

    for candidate in candidates:
        key = candidate.strip().lower()
        if key in normalized:
            return normalized[key]

    if fallback_index is not None and fallback_index < len(frame.columns):
        return frame.columns[fallback_index]

    return None


# -----------------------------------------------------------------------------
# Load events
# -----------------------------------------------------------------------------
def load_events(main_polygons, sub_polygons):
    frame = pd.read_excel(WORKBOOK, sheet_name=SHEET, engine="openpyxl")
    frame = frame.rename(columns={"Lat": "lat", "Lng": "lng"})

    for column in ("lat", "lng", "תאריך", "שעת קבלת האירוע"):
        if column not in frame.columns:
            raise KeyError(f"Missing required column: {column}")

    frame["lat"] = pd.to_numeric(frame["lat"], errors="coerce")
    frame["lng"] = pd.to_numeric(frame["lng"], errors="coerce")
    frame = frame.dropna(subset=["lat", "lng"]).copy()
    frame = frame[
        frame["lat"].between(-90, 90)
        & frame["lng"].between(-180, 180)
    ].copy()

    frame["date_str"] = frame["תאריך"].map(to_date_str)
    frame["hour_str"] = frame["שעת קבלת האירוע"].map(to_hour_str)
    frame = frame.dropna(subset=["date_str", "hour_str"]).copy()
    frame["weekday_num"] = pd.to_datetime(frame["date_str"]).dt.dayofweek

    records = []

    for _, row in frame.iterrows():
        latitude = float(row["lat"])
        longitude = float(row["lng"])

        main_name = next(
            (
                polygon["name"]
                for polygon in main_polygons
                if point_in_polygon(latitude, longitude, polygon["rings"])
            ),
            "",
        )

        sub_name = next(
            (
                polygon["name"]
                for polygon in sub_polygons
                if point_in_polygon(latitude, longitude, polygon["rings"])
            ),
            "",
        )

        records.append(
            {
                "event_id": clean_text(row.get("מס אירוע")),
                "lat": latitude,
                "lng": longitude,
                "date_str": row["date_str"],
                "weekday_num": int(row["weekday_num"]),
                "hour_str": row["hour_str"],
                "tooltip": tooltip_html(row),
                "popup": popup_html(row),
                "category": clean_text(row.get("סיווג האירוע")),
                "city": clean_text(row.get("עיר")),
                "sub_category": clean_text(row.get("תת אירוע")),
                "operator": clean_text(row.get("חברה/ מפעיל")),
                "sla": clean_text(row.get("SLA")),
                "sla_status": clean_text(row.get("עמידה בsla")),
                "polygon_name": main_name,
                "sub_polygon_name": sub_name,
            }
        )

    return frame, records


# -----------------------------------------------------------------------------
# Load security points
# -----------------------------------------------------------------------------
def load_security_records():
    if not SECURITY_WORKBOOK.exists():
        print(f"Warning: security workbook not found: {SECURITY_WORKBOOK}")
        return []

    try:
        frame = pd.read_excel(
            SECURITY_WORKBOOK,
            sheet_name=SECURITY_SHEET,
            engine="openpyxl",
        )
        frame = frame.rename(columns={"Lat": "lat", "Lng": "lng"})

        if "lat" not in frame.columns or "lng" not in frame.columns:
            raise KeyError("Security workbook must include Lat and Lng columns")

        start_column = find_column(
            frame, ["שעת התחלה", "התחלה", "start_time", "start"], 2
        )
        end_column = find_column(
            frame, ["שעת סיום", "סיום", "end_time", "end"], 3
        )
        city_column = find_column(frame, ["עיר", "city"], 4)
        area_column = find_column(
            frame, ["אזור", "איזור", "area", "רוכבים"], 5
        )

        frame["lat"] = pd.to_numeric(frame["lat"], errors="coerce")
        frame["lng"] = pd.to_numeric(frame["lng"], errors="coerce")
        frame = frame.dropna(subset=["lat", "lng"]).copy()
        frame = frame[
            frame["lat"].between(-90, 90)
            & frame["lng"].between(-180, 180)
        ].copy()

        records = []

        for _, row in frame.iterrows():
            start_hour = to_hour_str(row.get(start_column))
            end_hour = to_hour_str(row.get(end_column))

            if start_hour is None or end_hour is None:
                continue

            city = clean_text(row.get(city_column)) or "לא ידוע"
            area = clean_text(row.get(area_column)) or "לא ידוע"

            records.append(
                {
                    "lat": float(row["lat"]),
                    "lng": float(row["lng"]),
                    "start_hour": start_hour,
                    "end_hour": end_hour,
                    "city": city,
                    "area": area,
                    "tooltip": (
                        "🚔 אבטחה<br>"
                        f"עיר: {safe_html(city)}<br>"
                        f"אזור: {safe_html(area)}<br>"
                        f"שעות: {start_hour}:00-{end_hour}:00"
                    ),
                }
            )

        return records

    except Exception as exc:
        print(f"Warning: could not load security layer: {exc}")
        return []


def option_tags(values):
    unique_values = sorted({str(value) for value in values if str(value).strip()})
    return "".join(
        f'<option value="{html.escape(value, quote=True)}">'
        f"{html.escape(value)}</option>"
        for value in unique_values
    )


# -----------------------------------------------------------------------------
# Build standalone HTML
# -----------------------------------------------------------------------------
def build_html(frame, records, security_records, main_polygons, sub_polygons):
    center_lat = float(frame["lat"].mean())
    center_lng = float(frame["lng"].mean())

    filter_definitions = [
        ("hour", "שעה", [f"{hour:02d}" for hour in range(24)], "hour_str"),
        ("weekday", "יום", ["0", "1", "2", "3", "4", "5", "6"], "weekday_num"),
        ("city", "עיר", [record["city"] for record in records], "city"),
        ("operator", "מפעיל", [record["operator"] for record in records], "operator"),
        ("category", "סיווג", [record["category"] for record in records], "category"),
        ("sub_category", "תת סיווג", [record["sub_category"] for record in records], "sub_category"),
        ("sla_status", "עמידה ב-SLA", [record["sla_status"] for record in records], "sla_status"),
        ("sla", "SLA", [record["sla"] for record in records], "sla"),
        ("polygon_name", "פוליגון", [record["polygon_name"] for record in records], "polygon_name"),
        ("sub_polygon_name", "תת פוליגון", [record["sub_polygon_name"] for record in records], "sub_polygon_name"),
    ]

    weekday_labels = {
        "0": "שני",
        "1": "שלישי",
        "2": "רביעי",
        "3": "חמישי",
        "4": "שישי",
        "5": "שבת",
        "6": "ראשון",
    }

    filters_html = []

    for element_id, label, values, _field in filter_definitions:
        unique_values = sorted({str(value) for value in values if str(value).strip()})
        options_html = "".join(
            f'<option value="{html.escape(value, quote=True)}">'
            f'{html.escape(weekday_labels.get(value, value + ":00" if element_id == "hour" else value))}'
            "</option>"
            for value in unique_values
        )
        filters_html.append(
            '<details class="filter-item">'
            f'<summary>{label}<span id="{element_id}Count" class="selection-count"></span></summary>'
            f'<select id="{element_id}Filter" multiple>{options_html}</select>'
            '</details>'
        )

    event_fields = {item[0]: item[3] for item in filter_definitions}
    security_icon = load_icon_base64()

    return f'''<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>מפת אירועים</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.css">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/leaflet.markercluster@1.5.3/dist/MarkerCluster.css">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/leaflet.markercluster@1.5.3/dist/MarkerCluster.Default.css">
<style>
html, body, #map {{ height: 100%; margin: 0; }}
body {{ font-family: Arial, sans-serif; background: #eef2f5; }}
#map {{ background: #eef2f5; }}
.panel {{
    position: absolute;
    right: 12px;
    top: 12px;
    z-index: 1000;
    width: 340px;
    max-height: calc(100vh - 24px);
    overflow: auto;
    background: rgba(255,255,255,.96);
    padding: 14px;
    border-radius: 14px;
    box-shadow: 0 8px 25px rgba(15,23,42,.18);
}}
.section {{
    padding: 10px;
    margin-top: 10px;
    border: 1px solid #dbe2ea;
    border-radius: 10px;
    background: #f8fafc;
}}
label {{ display: block; font-size: 12px; margin-top: 7px; }}
select, input, button {{
    width: 100%;
    box-sizing: border-box;
    padding: 7px;
    border: 1px solid #cbd5e1;
    border-radius: 7px;
    background: white;
}}
select[multiple] {{ height: 92px; font-size: 12px; padding: 4px; }}
button {{ margin-top: 10px; background: #111827; color: white; cursor: pointer; }}
.filter-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 6px;
    margin-top: 8px;
}}
.filter-item {{
    min-width: 0;
    border: 1px solid #dbe2ea;
    border-radius: 7px;
    background: white;
}}
.filter-item summary {{
    cursor: pointer;
    list-style: none;
    padding: 7px 8px;
    font-size: 12px;
    font-weight: 600;
    color: #334155;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}}
.filter-item summary::-webkit-details-marker {{ display: none; }}
.filter-item summary::after {{ content: '▼'; float: left; font-size: 9px; color: #64748b; }}
.filter-item[open] summary::after {{ content: '▲'; }}
.filter-item select {{
    border: 0;
    border-top: 1px solid #e2e8f0;
    border-radius: 0 0 7px 7px;
}}
.selection-count {{
    display: inline-block;
    margin-right: 5px;
    color: #2563eb;
    font-size: 11px;
}}
.compact-input {{ height: 34px; font-size: 12px; }}
.inline-check {{ display: flex; gap: 7px; align-items: center; }}
.inline-check input {{ width: auto; }}
.status {{ margin-top: 8px; font-size: 12px; color: #475569; }}
.security-marker {{ background: transparent; border: 0; }}
@media(max-width:700px) {{
    .panel {{ width: calc(100vw - 48px); max-height: 48vh; }}
}}
</style>
</head>
<body>
<div id="map"></div>
<div class="panel">
    <h3 style="margin:0 0 8px">מפת אירועים</h3>

    <div class="section">
        <b>תאריכים</b>
        <label>מתאריך</label>
        <input id="dateFrom" type="date">
        <label>עד תאריך</label>
        <input id="dateTo" type="date">
    </div>

    <div class="section">
        <b>מסנני אירועים</b>
        <label for="eventIdFilter">מס אירוע</label>
        <input id="eventIdFilter" class="compact-input" type="search"
               placeholder="הקלד מס אירוע אחד או כמה מופרדים בפסיק">
        <div class="filter-grid">
            {''.join(filters_html)}
        </div>

        <label>תצוגת אירועים</label>
        <select id="layerMode">
            <option value="cluster">נקודות</option>
            <option value="heat">מפת חום</option>
            <option value="both" selected>שניהם</option>
        </select>

        <label>בהירות מפת הרקע</label>
        <input id="baseOpacity" type="range" min="0" max="1" step="0.05" value="0.80">

        <label class="inline-check">
            <input id="showLabels" type="checkbox" checked>
            הצג שמות מקומות וכבישים
        </label>

        <label class="inline-check">
            <input id="showPolygons" type="checkbox" checked>
            הצג פוליגונים
        </label>
    </div>

    <div class="section">
        <b>נקודות אבטחה</b>
        <label class="inline-check">
            <input id="showSecurity" type="checkbox">
            הצג שכבת אבטחה
        </label>
        <label>עיר אבטחה</label>
        <select id="securityCityFilter" multiple>
            {option_tags(record['city'] for record in security_records)}
        </select>
        <label>אזור</label>
        <select id="securityAreaFilter" multiple>
            {option_tags(record['area'] for record in security_records)}
        </select>
    </div>

    <button id="reset">איפוס</button>
    <div id="status" class="status">טוען מפה...</div>
    <div id="stats" class="status"></div>
</div>

<script src="https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.js"></script>
<script src="https://cdn.jsdelivr.net/npm/leaflet.markercluster@1.5.3/dist/leaflet.markercluster.js"></script>
<script src="https://cdn.jsdelivr.net/npm/leaflet.heat@0.2.0/dist/leaflet-heat.js"></script>
<script>
const eventData = {json.dumps(records, ensure_ascii=False)};
const securityData = {json.dumps(security_records, ensure_ascii=False)};
const mainPolygons = {json.dumps(main_polygons, ensure_ascii=False)};
const subPolygons = {json.dumps(sub_polygons, ensure_ascii=False)};
const eventFields = {json.dumps(event_fields, ensure_ascii=False)};
const securityIconBase64 = {json.dumps(security_icon)};

const map = L.map('map').setView([{center_lat}, {center_lng}], 8);
const statusElement = document.getElementById('status');

// Clean, non-topographic general basemap.
const cleanBaseLayer = L.tileLayer(
    'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{{z}}/{{y}}/{{x}}',
    {{
        maxZoom: 16,
        opacity: 0.80,
        attribution: 'Tiles &copy; Esri'
    }}
).addTo(map);

// Separate labels layer lets the user hide place names and roads.
const labelsLayer = L.tileLayer(
    'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Reference/MapServer/tile/{{z}}/{{y}}/{{x}}',
    {{
        maxZoom: 16,
        opacity: 0.90,
        pane: 'overlayPane'
    }}
).addTo(map);

cleanBaseLayer.on('load', () => {{
    statusElement.textContent = 'המפה הכללית והנקייה נטענה.';
}});

cleanBaseLayer.on('tileerror', error => {{
    console.error(error);
    statusElement.textContent = 'שגיאה במפת הרקע. בדוק חיבור לאינטרנט או חסימת רשת.';
}});

const clusters = L.markerClusterGroup({{
    disableClusteringAtZoom: 18,
    showCoverageOnHover: false
}});

const heatLayer = L.heatLayer([], {{
    radius: 22,
    blur: 18,
    maxZoom: 15,
    minOpacity: 0.35
}});

const polygonLayer = L.layerGroup().addTo(map);
const securityLayer = L.layerGroup();

function selectedValues(id) {{
    return Array.from(document.getElementById(id).selectedOptions)
        .map(option => option.value);
}}

function markerColor(record) {{
    const value = String(record.category || '');
    if (value.includes('אלימות')) return '#dc2626';
    if (value.includes('סד')) return '#f59e0b';
    if (value.includes('דיווח שווא')) return '#2563eb';
    return '#16a34a';
}}

function createEventMarker(record) {{
    const icon = L.divIcon({{
        className: '',
        html: `<div style="width:12px;height:12px;border-radius:50%;background:${{markerColor(record)}};border:2px solid white;box-shadow:0 1px 4px #0007"></div>`,
        iconSize: [16, 16],
        iconAnchor: [8, 8]
    }});

    return L.marker([record.lat, record.lng], {{icon}})
        .bindTooltip(record.tooltip, {{sticky: true}})
        .bindPopup(record.popup, {{maxWidth: 380}});
}}

function filteredEvents() {{
    const dateFrom = document.getElementById('dateFrom').value;
    const dateTo = document.getElementById('dateTo').value;
    const eventIdTerms = document.getElementById('eventIdFilter').value
        .split(',')
        .map(value => value.trim().toLowerCase())
        .filter(Boolean);

    return eventData.filter(record => {{
        if (dateFrom && record.date_str < dateFrom) return false;
        if (dateTo && record.date_str > dateTo) return false;

        if (eventIdTerms.length) {{
            const eventId = String(record.event_id || '').toLowerCase();
            if (!eventIdTerms.some(term => eventId.includes(term))) return false;
        }}

        return Object.entries(eventFields).every(([id, field]) => {{
            const values = selectedValues(id + 'Filter');
            return values.length === 0 || values.includes(String(record[field]));
        }});
    }});
}}

function renderEvents() {{
    const mode = document.getElementById('layerMode').value;
    const filtered = filteredEvents();

    clusters.clearLayers();
    heatLayer.setLatLngs([]);

    if (mode !== 'heat') {{
        filtered.forEach(record => clusters.addLayer(createEventMarker(record)));
    }}

    if (mode !== 'cluster') {{
        heatLayer.setLatLngs(filtered.map(record => [record.lat, record.lng, 1]));
    }}

    mode !== 'heat' ? map.addLayer(clusters) : map.removeLayer(clusters);
    mode !== 'cluster' ? map.addLayer(heatLayer) : map.removeLayer(heatLayer);

    document.getElementById('stats').innerHTML =
        `אירועים מוצגים: <b>${{filtered.length}}</b> מתוך <b>${{eventData.length}}</b>`;
}}

function renderPolygons() {{
    polygonLayer.clearLayers();

    if (!document.getElementById('showPolygons').checked) return;

    const colors = ['#dc2626', '#2563eb', '#059669', '#f59e0b', '#7c3aed'];

    mainPolygons.forEach((polygon, index) => {{
        polygon.rings.forEach(ring => {{
            L.polygon(ring, {{
                color: colors[index % colors.length],
                weight: 4,
                fillOpacity: 0.07
            }})
            .bindTooltip(polygon.name)
            .addTo(polygonLayer);
        }});
    }});

    subPolygons.forEach(polygon => {{
        polygon.rings.forEach(ring => {{
            L.polygon(ring, {{
                color: '#7e22ce',
                weight: 2,
                dashArray: '8 4',
                fillOpacity: 0.02
            }})
            .bindTooltip('תת: ' + polygon.name)
            .addTo(polygonLayer);
        }});
    }});
}}

function hourInRange(hour, start, end) {{
    hour = Number(hour);
    start = Number(start);
    end = Number(end);
    return start <= end
        ? hour >= start && hour <= end
        : hour >= start || hour <= end;
}}

function renderSecurity() {{
    securityLayer.clearLayers();

    if (!document.getElementById('showSecurity').checked) {{
        map.removeLayer(securityLayer);
        return;
    }}

    const cities = selectedValues('securityCityFilter');
    const areas = selectedValues('securityAreaFilter');
    const hours = selectedValues('hourFilter');

    securityData
        .filter(record =>
            (!cities.length || cities.includes(record.city))
            && (!areas.length || areas.includes(record.area))
            && (!hours.length || hours.some(value =>
                hourInRange(value, record.start_hour, record.end_hour)
            ))
        )
        .forEach(record => {{
            const body = securityIconBase64
                ? `<img src="data:image/png;base64,${{securityIconBase64}}" style="width:36px;height:36px">`
                : '🚔';

            const icon = L.divIcon({{
                className: 'security-marker',
                html: body,
                iconSize: [40, 40],
                iconAnchor: [20, 20]
            }});

            securityLayer.addLayer(
                L.marker([record.lat, record.lng], {{icon}})
                    .bindTooltip(record.tooltip, {{sticky: true}})
            );
        }});

    map.addLayer(securityLayer);
}}

function renderBaseMapStyle() {{
    const opacity = Number(document.getElementById('baseOpacity').value);
    cleanBaseLayer.setOpacity(opacity);

    if (document.getElementById('showLabels').checked) {{
        labelsLayer.setOpacity(Math.min(1, opacity + 0.10));
        map.addLayer(labelsLayer);
    }} else {{
        map.removeLayer(labelsLayer);
    }}
}}

function updateSelectionCounts() {{
    Object.keys(eventFields).forEach(id => {{
        const count = selectedValues(id + 'Filter').length;
        const element = document.getElementById(id + 'Count');
        if (element) element.textContent = count ? `(${{count}})` : '';
    }});
}}

function renderAll() {{
    updateSelectionCounts();
    renderEvents();
    renderPolygons();
    renderSecurity();
    renderBaseMapStyle();
}}

document.querySelectorAll('select, input').forEach(element => {{
    element.addEventListener('change', renderAll);
}});

document.getElementById('eventIdFilter').addEventListener('input', renderAll);

document.getElementById('baseOpacity').addEventListener('input', renderBaseMapStyle);

document.getElementById('reset').addEventListener('click', () => {{
    document.querySelectorAll('select[multiple] option').forEach(option => {{
        option.selected = false;
    }});

    document.getElementById('dateFrom').value = '';
    document.getElementById('dateTo').value = '';
    document.getElementById('eventIdFilter').value = '';
    document.getElementById('layerMode').value = 'both';
    document.getElementById('baseOpacity').value = '0.80';
    document.getElementById('showLabels').checked = true;
    document.getElementById('showPolygons').checked = true;
    document.getElementById('showSecurity').checked = false;

    map.setView([{center_lat}, {center_lng}], 8);
    renderAll();
}});

renderAll();
</script>
</body>
</html>'''


def main():
    if not WORKBOOK.exists():
        raise FileNotFoundError(f"Missing file: {WORKBOOK.resolve()}")

    main_polygons = parse_polygons(MAIN_KMZ_FILE)
    sub_polygons = parse_polygons(SUB_KMZ_FILE)
    frame, records = load_events(main_polygons, sub_polygons)

    if not records:
        raise ValueError("No valid event records were found")

    security_records = load_security_records()
    output_html = build_html(
        frame,
        records,
        security_records,
        main_polygons,
        sub_polygons,
    )

    OUTPUT.write_text(output_html, encoding="utf-8")

    print(f"Wrote: {OUTPUT.resolve()}")
    print(f"Events: {len(records):,}")
    print(f"Security points: {len(security_records):,}")
    print(f"Main polygons: {len(main_polygons):,}")
    print(f"Sub-polygons: {len(sub_polygons):,}")
    print("Basemap: Esri Light Gray Canvas")
    print("Event ID filter: enabled")
    print("Compact collapsible filters: enabled")
    print("Direct HTML opening: supported; local port: not required")


if __name__ == "__main__":
    main()
