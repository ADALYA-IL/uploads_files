import json
import re
import subprocess
import zipfile
import base64
from pathlib import Path

import pandas as pd


WORKBOOK = Path("DATA_ALL.xlsx")
SECURITY_WORKBOOK = Path("workplan.xlsx")
MAIN_KMZ_FILE = Path("פוליגונים 1.4.kmz")
SUB_KMZ_FILE = Path("תתי פוליגונים.kmz")
OUTPUT = Path("interactive_map.html")
SHEET = "נקי"
SECURITY_ICON_FILE = Path("securityicon.png")


def clean_text(value):
    if pd.isna(value):
        return ""
    return str(value)


def load_icon_base64():
    if SECURITY_ICON_FILE.exists():
        with open(SECURITY_ICON_FILE, "rb") as f:
            return base64.b64encode(f.read()).decode()
    return None


def to_date_str(value):
    if pd.isna(value):
        return None
    return pd.to_datetime(value).strftime("%Y-%m-%d")


def to_hour_str(value):
    if pd.isna(value):
        return None
    if isinstance(value, str):
        value = value.strip()
        return value[:2] if len(value) >= 2 and value[:2].isdigit() else None
    try:
        return f"{int(pd.to_datetime(value).hour):02d}"
    except Exception:
        return None


def extract_kml_text(source_path):
    if not source_path or not source_path.exists():
        return None

    if source_path.suffix.lower() == ".kml":
        return source_path.read_text(encoding="utf-8", errors="replace")

    try:
        with zipfile.ZipFile(source_path) as zf:
            candidates = [name for name in zf.namelist() if name.lower().endswith(".kml")]
            if not candidates:
                return None
            name = "doc.kml" if "doc.kml" in candidates else candidates[0]
            return zf.read(name).decode("utf-8", "replace")
    except Exception:
        pass

    try:
        text = source_path.read_text(encoding="utf-8", errors="replace")
        if "<?xml" in text or "<kml" in text:
            return text
    except Exception:
        pass

    # Lightweight fallback probe for nonstandard archives.
    try:
        probe = subprocess.run(
            ["tar", "-tf", str(source_path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if probe.returncode == 0 and probe.stdout.strip():
            return None
    except Exception:
        pass

    return None


def parse_kmz_polygons(source_path):
    kml = extract_kml_text(source_path)
    if not kml:
        return []

    placemarks = re.findall(r"<Placemark\b.*?</Placemark>", kml, flags=re.S)
    polygons = []
    for block in placemarks:
        name_m = re.search(r"<name>(.*?)</name>", block, flags=re.S)
        name = re.sub(r"\s+", " ", name_m.group(1)).strip() if name_m else "Unnamed"
        coords_blocks = re.findall(r"<coordinates>(.*?)</coordinates>", block, flags=re.S)
        if not coords_blocks:
            continue
        rings = []
        for coords_text in coords_blocks:
            pts = []
            for token in re.split(r"\s+", coords_text.strip()):
                if not token:
                    continue
                parts = token.split(",")
                if len(parts) < 2:
                    continue
                lon, lat = parts[0], parts[1]
                try:
                    pts.append([float(lat), float(lon)])
                except ValueError:
                    continue
            if len(pts) >= 3:
                rings.append(pts)
        if rings:
            polygons.append({"name": name, "rings": rings})
    return polygons


def point_in_ring(lat, lon, ring):
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        yi, xi = ring[i]
        yj, xj = ring[j]
        intersect = ((xi > lon) != (xj > lon)) and (
            lat < (yj - yi) * (lon - xi) / ((xj - xi) or 1e-12) + yi
        )
        if intersect:
            inside = not inside
        j = i
    return inside


def point_in_polygon(lat, lon, polygon_rings):
    if not polygon_rings:
        return False
    if not point_in_ring(lat, lon, polygon_rings[0]):
        return False
    for hole in polygon_rings[1:]:
        if point_in_ring(lat, lon, hole):
            return False
    return True


def tooltip_html(row):
    return (
        f"אירוע {clean_text(row.get('מס אירוע'))}<br>"
        f"תאריך: {clean_text(row.get('date_str'))}<br>"
        f"שעה: {clean_text(row.get('hour_str'))}:00<br>"
        f"עיר: {clean_text(row.get('עיר'))}<br>"
        f"כתובת: {clean_text(row.get('כתובת'))}<br>"
        f"סיווג: {clean_text(row.get('סיווג האירוע'))}<br>"
        f"תת אירוע: {clean_text(row.get('תת אירוע'))}"
    )


def popup_html(row):
    return (
        "<div style='direction:rtl;text-align:right;font-family:Arial,sans-serif;max-width:340px;'>"
        f"<b>אירוע {clean_text(row.get('מס אירוע'))}</b><br>"
        f"<b>תאריך:</b> {clean_text(row.get('תאריך'))}<br>"
        f"<b>שעת קבלת האירוע:</b> {clean_text(row.get('שעת קבלת האירוע'))}<br>"
        f"<b>עיר:</b> {clean_text(row.get('עיר'))}<br>"
        f"<b>כתובת:</b> {clean_text(row.get('כתובת'))}<br>"
        f"<b>קו:</b> {clean_text(row.get('קו אוטובוס'))}<br>"
        f"<b>חברה/מפעיל:</b> {clean_text(row.get('חברה/ מפעיל'))}<br>"
        f"<b>סיווג:</b> {clean_text(row.get('סיווג האירוע'))}<br>"
        f"<b>תת אירוע:</b> {clean_text(row.get('תת אירוע'))}<br>"
        f"<b>תיאור:</b> {clean_text(row.get('תיאור מלא של האירוע'))}"
        "</div>"
    )


df = pd.read_excel(WORKBOOK, sheet_name=SHEET)
df = df.rename(columns={"Lat": "lat", "Lng": "lng"})
df = df.dropna(subset=["lat", "lng"]).copy()
df["date_str"] = df["תאריך"].map(to_date_str)
df["hour_str"] = df["שעת קבלת האירוע"].map(to_hour_str)
df = df[df["date_str"].notna() & df["hour_str"].notna()].copy()
df["date_ts"] = pd.to_datetime(df["date_str"], errors="coerce")
df["month_str"] = df["date_ts"].dt.strftime("%Y-%m")
df["weekday_num"] = df["date_ts"].dt.dayofweek.astype("Int64")

# Load security hot-points from תוכנית sheet
def to_time_str(value):
    if pd.isna(value):
        return None
    try:
        if hasattr(value, 'hour'):
            return f"{int(value.hour):02d}:00"
        time_str = str(value).strip()
        if ':' in time_str:
            return time_str
        return None
    except Exception:
        return None

# Load security hot-points from תוכנית sheet in workplan.xlsx
try:
    wb = pd.ExcelFile(SECURITY_WORKBOOK)
    sheet_names = wb.sheet_names
    security_sheet = 'תוכנית'
    
    if security_sheet:
        security_df = pd.read_excel(SECURITY_WORKBOOK, sheet_name=security_sheet)
        security_df = security_df.rename(columns={"Lat": "lat", "Lng": "lng"})
        security_df = security_df.dropna(subset=["lat", "lng"]).copy()
        security_df["start_time_str"] = security_df.iloc[:, 2].map(to_time_str)
        security_df["end_time_str"] = security_df.iloc[:, 3].map(to_time_str)
        security_df["city"] = security_df.iloc[:, 4].apply(lambda x: clean_text(x) if clean_text(x) else "לא ידוע")
        security_df["area"] = security_df.iloc[:, 5].apply(lambda x: clean_text(x) if clean_text(x) else "לא ידוע")
        security_records = []
        for _, r in security_df.iterrows():
            if r["start_time_str"] and r["end_time_str"]:
                start_hour = r["start_time_str"].split(":")[0]
                end_hour = r["end_time_str"].split(":")[0]
                security_records.append({
                    "lat": float(r["lat"]),
                    "lng": float(r["lng"]),
                    "start_time": r["start_time_str"],
                    "end_time": r["end_time_str"],
                    "start_hour": start_hour,
                    "end_hour": end_hour,
                    "city": r["city"],
                    "area": r["area"],
                    "tooltip": f"🔒 אבטחה<br>עיר: {r['city']}<br>איזור: {r['area']}<br>שעות: {r['start_time_str']}-{r['end_time_str']}"
                })
    else:
        security_records = []
except Exception as e:
    print(f"Warning: Could not load security layer from {SECURITY_WORKBOOK}: {e}")
    security_records = []

security_icon_b64 = load_icon_base64()

main_polygons = parse_kmz_polygons(MAIN_KMZ_FILE)

# Try to load sub-polygons, handle corrupted file gracefully
try:
    sub_polygons = parse_kmz_polygons(SUB_KMZ_FILE)
except Exception as e:
    print(f"Warning: Could not load sub-polygons from {SUB_KMZ_FILE}: {e}")
    print("Sub-polygons will not be displayed. Check if file is corrupted.")
    sub_polygons = []

records = []
for _, r in df.iterrows():
    main_polygon_name = ""
    sub_polygon_name = ""

    lat = float(r["lat"])
    lng = float(r["lng"])

    for poly in main_polygons:
        if point_in_polygon(lat, lng, poly["rings"]):
            main_polygon_name = poly["name"]
            break
    for poly in sub_polygons:
        if point_in_polygon(lat, lng, poly["rings"]):
            sub_polygon_name = poly["name"]
            break

    records.append(
        {
            "event_id": clean_text(r.get("מס אירוע")),
            "lat": lat,
            "lng": lng,
            "date_str": r["date_str"],
            "month_str": clean_text(r.get("month_str")),
            "weekday_num": int(r["weekday_num"]) if pd.notna(r.get("weekday_num")) else None,
            "hour_str": r["hour_str"],
            "tooltip": tooltip_html(r),
            "popup": popup_html(r),
            "category": clean_text(r.get("סיווג האירוע")),
            "city": clean_text(r.get("עיר")),
            "sub_category": clean_text(r.get("תת אירוע")),
            "operator": clean_text(r.get("חברה/ מפעיל")),
            "sla": clean_text(r.get("SLA")),
            "sla_status": clean_text(r.get("עמידה בsla")),
            "polygon_name": main_polygon_name,
            "sub_polygon_name": sub_polygon_name,
        }
    )

polygon_names = [p["name"] for p in main_polygons]
sub_polygon_names = [p["name"] for p in sub_polygons]
date_options = sorted({r["date_str"] for r in records if r["date_str"]})
month_options = sorted({r["month_str"] for r in records if r.get("month_str")})
hour_options = [f"{h:02d}" for h in range(24)]
city_options = sorted({r["city"] for r in records if r["city"]})
sub_category_options = sorted({r["sub_category"] for r in records if r["sub_category"]})
operator_options = sorted({r["operator"] for r in records if r["operator"]})
category_options = sorted({r["category"] for r in records if r["category"]})
sla_options = sorted({r["sla"] for r in records if r["sla"]})
sla_status_options = sorted({r["sla_status"] for r in records if r["sla_status"]})

# Security hot-points filters (city and area only, no separate time filter)
security_city_options = sorted({r["city"] for r in security_records if r["city"] and r["city"] != "לא ידוע"})
security_area_options = sorted({r["area"] for r in security_records if r["area"] and r["area"] != "לא ידוע"})

center_lat = float(df["lat"].astype(float).mean())
center_lng = float(df["lng"].astype(float).mean())

date_options_html = "".join(f'<option value="{d}">{d}</option>' for d in date_options)
month_options_html = "".join(f'<option value="{m}">{m}</option>' for m in month_options)


def _ms_item(value, label, filter_id, all_label, onchange_js):
    ve = value.replace('"', '&quot;')
    le = label.replace('"', '&quot;')
    al = all_label.replace("'", "\\'")
    return (
        f'<label class="ms-item">'
        f'<input type="checkbox" class="ms-cb" value="{ve}" data-label="{le}" '
        f"onchange=\"msHandleItemClick('{filter_id}','{al}');{onchange_js}\"/>"
        f'<span>{le}</span></label>'
    )


def _ms_wrap(filter_id, all_label, items_html, onchange_js):
    al = all_label.replace("'", "\\'")
    return (
        f'<div class="ms-wrap" id="{filter_id}-wrap">'
        f'<div class="ms-toggle" onclick="msToggle(\'{filter_id}\');event.stopPropagation();">'
        f'<span class="ms-display" id="{filter_id}-display">{all_label}</span>'
        f'<span class="ms-arrow">&#9660;</span>'
        f'</div>'
        f'<div class="ms-dropdown" id="{filter_id}-dropdown">'
        f'<label class="ms-item">'
        f'<input type="checkbox" class="ms-cb ms-cb-all" checked '
        f"onchange=\"msHandleAllClick('{filter_id}','{al}');{onchange_js}\"/>"
        f'<span>{all_label}</span></label>'
        f'{items_html}'
        f'</div></div>'
    )


_RL = "renderLayers();"
_RSL = "renderSecurityLayer();"
_RLRSL = "renderLayers();renderSecurityLayer();"

hour_filter_html = _ms_wrap("hourFilter", "כל השעות",
    "".join(_ms_item(h, f"{h}:00", "hourFilter", "כל השעות", _RLRSL) for h in hour_options),
    _RLRSL)

_weekdays = [("0", "שני"), ("1", "שלישי"), ("2", "רביעי"), ("3", "חמישי"),
             ("4", "שישי"), ("5", "שבת"), ("6", "ראשון")]
weekday_filter_html = _ms_wrap("weekdayFilter", "כל הימים",
    "".join(_ms_item(v, l, "weekdayFilter", "כל הימים", _RL) for v, l in _weekdays),
    _RL)

city_filter_html = _ms_wrap("cityFilter", "כל הערים",
    "".join(_ms_item(v, v, "cityFilter", "כל הערים", _RL) for v in city_options),
    _RL)

operator_filter_html = _ms_wrap("operatorFilter", "כל המפעילים",
    "".join(_ms_item(v, v, "operatorFilter", "כל המפעילים", _RL) for v in operator_options),
    _RL)

category_filter_html = _ms_wrap("categoryFilter", "כל הסיווגים",
    "".join(_ms_item(v, v, "categoryFilter", "כל הסיווגים", _RL) for v in category_options),
    _RL)

sub_category_filter_html = _ms_wrap("subCategoryFilter", "כל תתי הסיווגים",
    "".join(_ms_item(v, v, "subCategoryFilter", "כל תתי הסיווגים", _RL) for v in sub_category_options),
    _RL)

sla_status_filter_html = _ms_wrap("slaStatusFilter", "כל הסטטוסים",
    "".join(_ms_item(v, v, "slaStatusFilter", "כל הסטטוסים", _RL) for v in sla_status_options),
    _RL)

sla_filter_html = _ms_wrap("slaFilter", "כל ה-SLA",
    "".join(_ms_item(v, v, "slaFilter", "כל ה-SLA", _RL) for v in sla_options),
    _RL)

polygon_filter_html = _ms_wrap("polygonFilter", "כל הפוליגונים",
    "".join(_ms_item(p, p, "polygonFilter", "כל הפוליגונים", _RL) for p in polygon_names),
    _RL)

sub_polygon_filter_html = _ms_wrap("subPolygonFilter", "כל תתי הפוליגונים",
    "".join(_ms_item(p, p, "subPolygonFilter", "כל תתי הפוליגונים", _RL) for p in sub_polygon_names),
    _RL)

security_city_filter_html = _ms_wrap("securityCityFilter", "כל הערים",
    "".join(_ms_item(v, v, "securityCityFilter", "כל הערים", _RSL) for v in security_city_options),
    _RSL)

security_area_filter_html = _ms_wrap("securityAreaFilter", "כל האזורים",
    "".join(_ms_item(v, v, "securityAreaFilter", "כל האזורים", _RSL) for v in security_area_options),
    _RSL)

# Convert data to JSON BEFORE using in f-string
records_json = json.dumps(records, ensure_ascii=False)
security_records_json = json.dumps(security_records, ensure_ascii=False)
main_polygons_json = json.dumps(main_polygons, ensure_ascii=False)
sub_polygons_json = json.dumps(sub_polygons, ensure_ascii=False)
security_icon_b64_json = json.dumps(security_icon_b64) if security_icon_b64 else "null"

html = f"""<!DOCTYPE html>
<html lang="he">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>DATA_ALL Map</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.css" />
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/leaflet.markercluster@1.5.3/dist/MarkerCluster.css" />
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/leaflet.markercluster@1.5.3/dist/MarkerCluster.Default.css" />
  <style>
    html, body {{ height: 100%; margin: 0; }}
    body {{ font-family: Arial, sans-serif; }}
    #map {{ height: 100vh; width: 100vw; }}
    .panel {{
      position: absolute;
      top: 12px;
      right: 12px;
      z-index: 1000;
      background: rgba(255,255,255,0.98);
      padding: 14px;
      border-radius: 14px;
      border: 1px solid #e5e7eb;
      box-shadow: 0 12px 28px rgba(15, 23, 42, 0.18);
      direction: rtl;
      width: 340px;
      max-height: calc(100vh - 24px);
      overflow: auto;
    }}
    .panel-title {{ font-weight: 800; font-size: 17px; margin-bottom: 10px; color: #111827; }}
    .section {{
      margin-top: 10px;
      padding: 10px;
      border: 1px solid #e5e7eb;
      border-radius: 10px;
      background: #f9fafb;
    }}
    .section-title {{ font-weight: 700; font-size: 13px; color: #1f2937; margin-bottom: 8px; }}
    .panel label {{ display: block; font-size: 12px; margin-top: 8px; margin-bottom: 4px; color: #374151; }}
    .panel select, .panel button, .panel input[type="date"] {{
      width: 100%;
      padding: 8px;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      font-size: 13px;
      box-sizing: border-box;
      background: #fff;
    }}
    .panel button {{ margin-top: 10px; cursor: pointer; background: #111827; color: white; border-color: #111827; }}
    .inline-check {{
      display: flex !important;
      align-items: center;
      gap: 8px;
      margin-top: 8px;
      margin-bottom: 2px;
      font-size: 13px;
      color: #1f2937;
    }}
    .inline-check input[type="checkbox"], .inline-check input[type="radio"] {{
      width: auto;
      margin: 0;
    }}
    .date-mode-group {{ display: grid; grid-template-columns: 1fr; gap: 4px; margin-bottom: 8px; }}
    .date-mode-panel {{ display: none; }}
    .date-mode-panel.active {{ display: block; }}
    .stats, .status {{ margin-top: 10px; font-size: 13px; color: #374151; line-height: 1.5; }}
    .status {{ padding: 8px; border: 1px solid #e2e8f0; border-radius: 8px; background: #f8fafc; }}
    .leaflet-tooltip {{
      direction: rtl;
      text-align: right;
      font-size: 12px;
      background: rgba(17,24,39,0.92);
      color: white;
      border: 0;
      border-radius: 8px;
      box-shadow: 0 6px 18px rgba(0,0,0,0.25);
    }}
    .security-gps-marker {{
      background: transparent;
      border: 0;
    }}
    .security-gps-wrap {{
      position: relative;
      width: 54px;
      height: 54px;
      display: flex;
      align-items: center;
      justify-content: center;
    }}
    .security-gps-pulse {{
      position: absolute;
      width: 54px;
      height: 54px;
      border-radius: 50%;
      background: rgba(255, 107, 53, 0.30);
      animation: gpsPulse 1.8s ease-out infinite;
      pointer-events: none;
    }}
    .security-gps-car {{
      position: relative;
      z-index: 2;
      width: 40px;
      height: 40px;
      filter: drop-shadow(0 0 3px rgba(0,0,0,0.55));
    }}
    .security-gps-dot {{
      position: relative;
      z-index: 2;
      width: 30px;
      height: 30px;
      border-radius: 50%;
      background: #ff6b35;
      border: 2px solid white;
      box-shadow: 0 0 0 2px #ff6b35;
    }}
    @keyframes gpsPulse {{
      0% {{
        transform: scale(var(--pulse-min, 0.72));
        opacity: 0.75;
      }}
      70% {{
        transform: scale(var(--pulse-mid, 1.24));
        opacity: 0.12;
      }}
      100% {{
        transform: scale(var(--pulse-max, 1.38));
        opacity: 0;
      }}
    }}
    .ms-wrap {{ position: relative; width: 100%; }}
    .ms-toggle {{
      display: flex; justify-content: space-between; align-items: center;
      padding: 8px; border: 1px solid #cbd5e1; border-radius: 8px;
      font-size: 13px; cursor: pointer; background: #fff;
      box-sizing: border-box; user-select: none; min-height: 36px;
      color: #374151;
    }}
    .ms-toggle:hover {{ border-color: #94a3b8; background: #f8fafc; }}
    .ms-arrow {{ font-size: 10px; color: #6b7280; transition: transform 0.2s; flex-shrink: 0; margin-right: 4px; }}
    .ms-wrap.open .ms-arrow {{ transform: rotate(180deg); }}
    .ms-dropdown {{
      display: none; position: absolute; top: calc(100% + 3px); left: 0; right: 0;
      background: #fff; border: 1px solid #cbd5e1; border-radius: 8px;
      box-shadow: 0 8px 24px rgba(0,0,0,0.16); z-index: 9999;
      max-height: 220px; overflow-y: auto;
    }}
    .ms-wrap.open .ms-dropdown {{ display: block; }}
    .ms-item {{
      display: flex !important; align-items: center; gap: 8px;
      padding: 7px 10px; font-size: 13px; cursor: pointer;
      margin: 0 !important; border-radius: 0;
    }}
    .ms-item:first-child {{ border-radius: 8px 8px 0 0; }}
    .ms-item:last-child {{ border-radius: 0 0 8px 8px; }}
    .ms-item:hover {{ background: #f1f5f9; }}
    .ms-item input[type="checkbox"] {{ width: auto !important; margin: 0 !important; cursor: pointer; flex-shrink: 0; }}
    .ms-display {{ flex: 1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; text-align: right; }}
  </style>
</head>
<body>
  <div id="map"></div>
  <div class="panel">
    <div class="panel-title">מפת אירועים</div>

    <div class="section">
      <div class="section-title">📅 סינון תאריכים</div>
      <div class="date-mode-group">
        <label class="inline-check"><input type="radio" name="dateMode" value="specific" checked /> תאריכים ספציפיים</label>
        <label class="inline-check"><input type="radio" name="dateMode" value="monthly" /> חודשים</label>
        <label class="inline-check"><input type="radio" name="dateMode" value="range" /> טווח תאריכים</label>
      </div>

      <div id="dateModeSpecific" class="date-mode-panel active">
        <label for="dateFilter">בחר תאריכים</label>
        <select id="dateFilter" multiple size="6">
          {date_options_html}
        </select>
      </div>

      <div id="dateModeMonthly" class="date-mode-panel">
        <label for="monthFilter">בחר חודשים</label>
        <select id="monthFilter" multiple size="5">
          {month_options_html}
        </select>
      </div>

      <div id="dateModeRange" class="date-mode-panel">
        <label for="dateFrom">מתאריך</label>
        <input id="dateFrom" type="date" />
        <label for="dateTo">עד תאריך</label>
        <input id="dateTo" type="date" />
      </div>

      <label>יום בשבוע</label>
      {weekday_filter_html}
    </div>

    <div class="section">
      <div class="section-title">🎛️ מסנני אירועים</div>
      <label>שעה</label>
      {hour_filter_html}
      <label>עיר</label>
      {city_filter_html}
      <label>מפעיל</label>
      {operator_filter_html}
      <label>סיווג</label>
      {category_filter_html}
      <label>תת סיווג</label>
      {sub_category_filter_html}
      <label>עמידה ב-SLA</label>
      {sla_status_filter_html}
      <label>SLA</label>
      {sla_filter_html}
      <label>פוליגון</label>
      {polygon_filter_html}
      <label>תת פוליגון</label>
      {sub_polygon_filter_html}
      <label for="layerMode">תצוגה</label>
      <select id="layerMode">
        <option value="cluster">נקודות מקובצות</option>
        <option value="heat">מפת חום</option>
        <option value="both" selected>שניהם</option>
      </select>
      <label class="inline-check">
        <input type="checkbox" id="showPolygons" checked />
        <span>הצג פוליגונים</span>
      </label>
    </div>

    <div class="section">
      <div class="section-title">🔒 נקודות אבטחה</div>
      <label class="inline-check">
        <input type="checkbox" id="showSecurityLayer" />
        <span>הצג שכבת אבטחה</span>
      </label>
      <label style="font-size:12px;">עיר</label>
      {security_city_filter_html}
      <label style="font-size:12px;margin-top:8px;">איזור</label>
      {security_area_filter_html}
    </div>
    
    <button id="resetView">איפוס תצוגה</button>
    <div class="status" id="status">טוען נתונים...</div>
    <div class="stats" id="stats"></div>
  </div>

  <script src="https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/leaflet.markercluster@1.5.3/dist/leaflet.markercluster.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/leaflet.heat@0.2.0/dist/leaflet-heat.js"></script>
  <script>
    const allData = {records_json};
    const securityData = {security_records_json};
    const securityIconB64 = {security_icon_b64_json};
    const mainPolygons = {main_polygons_json};
    const subPolygons = {sub_polygons_json};
    const map = L.map('map').setView([{center_lat}, {center_lng}], 8);
    const statusEl = document.getElementById('status');
    const baseLayer = L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
      maxZoom: 19,
      attribution: '&copy; OpenStreetMap contributors'
    }});
    baseLayer.on('tileerror', () => statusEl.textContent = 'לא ניתן לטעון אריחי מפה. בדוק חיבור לאינטרנט.');
    baseLayer.on('load', () => statusEl.textContent = 'המפה נטענה.');
    baseLayer.addTo(map);

    const clusterLayer = L.markerClusterGroup({{
      disableClusteringAtZoom: 18,
      showCoverageOnHover: false,
      spiderfyOnMaxZoom: true,
      zoomToBoundsOnClick: true
    }});
    const heatLayer = L.heatLayer ? L.heatLayer([], {{
      radius: 22,
      blur: 18,
      maxZoom: 15,
      minOpacity: 0.35,
      gradient: {{
        0.15: '#2c7bb6',
        0.35: '#00a6ca',
        0.5: '#00ccbc',
        0.65: '#f9d057',
        0.8: '#f29e2e',
        1.0: '#d7191c'
      }}
    }}) : null;
    const polygonLayer = L.layerGroup().addTo(map);
    const subPolygonLayer = L.layerGroup().addTo(map);
    const securityLayer = L.layerGroup();

    function markerColor(row) {{
      const v = String(row.category || '');
      if (v.includes('אלימות')) return '#dc2626';
      if (v.includes('סד')) return '#f59e0b';
      if (v.includes('דיווח שווא')) return '#2563eb';
      return '#16a34a';
    }}

    function makeMarker(row) {{
      const icon = L.divIcon({{
        className: '',
        html: `<div style="width:12px;height:12px;border-radius:999px;background:${{markerColor(row)}};border:2px solid white;box-shadow:0 0 0 1px rgba(0,0,0,0.2);"></div>`,
        iconSize: [16, 16],
        iconAnchor: [8, 8]
      }});
      const marker = L.marker([row.lat, row.lng], {{ icon }});
      marker.bindTooltip(row.tooltip, {{ sticky: true, opacity: 0.95 }});
      marker.bindPopup(row.popup, {{ maxWidth: 360 }});
      return marker;
    }}

    function getMultiSelectedValues(elementId) {{
      const el = document.getElementById(elementId);
      return Array.from(el.selectedOptions).map(opt => opt.value);
    }}

    // ── Multi-select dropdown helpers ─────────────────────────────────────
    function msToggle(id) {{
      const wrap = document.getElementById(id + '-wrap');
      const isOpen = wrap.classList.contains('open');
      document.querySelectorAll('.ms-wrap.open').forEach(w => w.classList.remove('open'));
      if (!isOpen) wrap.classList.add('open');
    }}
    document.addEventListener('click', e => {{
      if (!e.target.closest('.ms-wrap')) {{
        document.querySelectorAll('.ms-wrap.open').forEach(w => w.classList.remove('open'));
      }}
    }});
    function msGetValues(id) {{
      const wrap = document.getElementById(id + '-wrap');
      if (!wrap) return [];
      const allCb = wrap.querySelector('.ms-cb-all');
      if (allCb && allCb.checked) return [];
      return Array.from(wrap.querySelectorAll('.ms-cb:not(.ms-cb-all):checked')).map(cb => cb.value);
    }}
    function msUpdateDisplay(id, allLabel) {{
      const wrap = document.getElementById(id + '-wrap');
      const allCb = wrap.querySelector('.ms-cb-all');
      const display = document.getElementById(id + '-display');
      const checked = Array.from(wrap.querySelectorAll('.ms-cb:not(.ms-cb-all):checked'));
      if (!allCb || allCb.checked || checked.length === 0) {{
        display.textContent = allLabel;
      }} else if (checked.length <= 2) {{
        display.textContent = checked.map(cb => cb.dataset.label).join(', ');
      }} else {{
        display.textContent = checked.length + ' נבחרו';
      }}
    }}
    function msHandleAllClick(id, allLabel) {{
      const wrap = document.getElementById(id + '-wrap');
      const allCb = wrap.querySelector('.ms-cb-all');
      if (allCb.checked) wrap.querySelectorAll('.ms-cb:not(.ms-cb-all)').forEach(cb => cb.checked = false);
      msUpdateDisplay(id, allLabel);
    }}
    function msHandleItemClick(id, allLabel) {{
      const wrap = document.getElementById(id + '-wrap');
      const allCb = wrap.querySelector('.ms-cb-all');
      const anyChecked = wrap.querySelector('.ms-cb:not(.ms-cb-all):checked');
      if (allCb) allCb.checked = !anyChecked;
      msUpdateDisplay(id, allLabel);
    }}
    function msReset(id, allLabel) {{
      const wrap = document.getElementById(id + '-wrap');
      if (!wrap) return;
      const allCb = wrap.querySelector('.ms-cb-all');
      if (allCb) allCb.checked = true;
      wrap.querySelectorAll('.ms-cb:not(.ms-cb-all)').forEach(cb => cb.checked = false);
      msUpdateDisplay(id, allLabel);
    }}
    // ─────────────────────────────────────────────────────────────────────

    function getDateMode() {{
      const selected = document.querySelector('input[name="dateMode"]:checked');
      return selected ? selected.value : 'specific';
    }}

    function updateDateModeUI() {{
      const mode = getDateMode();
      document.getElementById('dateModeSpecific').classList.toggle('active', mode === 'specific');
      document.getElementById('dateModeMonthly').classList.toggle('active', mode === 'monthly');
      document.getElementById('dateModeRange').classList.toggle('active', mode === 'range');
    }}

    function filteredData() {{
      const dateMode = getDateMode();
      const dateValues = getMultiSelectedValues('dateFilter');
      const monthValues = getMultiSelectedValues('monthFilter');
      const weekdayValues = msGetValues('weekdayFilter');
      const dateFrom = document.getElementById('dateFrom').value;
      const dateTo = document.getElementById('dateTo').value;
      const hourValues = msGetValues('hourFilter');
      const cityValues = msGetValues('cityFilter');
      const operatorValues = msGetValues('operatorFilter');
      const subCategoryValues = msGetValues('subCategoryFilter');
      const categoryValues = msGetValues('categoryFilter');
      const slaStatusValues = msGetValues('slaStatusFilter');
      const slaValues = msGetValues('slaFilter');
      const polygonValues = msGetValues('polygonFilter');
      const subPolygonValues = msGetValues('subPolygonFilter');
      return allData.filter(row => {{
        const dateOk = dateMode !== 'specific' || dateValues.length === 0 || dateValues.includes(row.date_str);
        const monthOk = dateMode !== 'monthly' || monthValues.length === 0 || monthValues.includes(row.month_str);
        const weekdayOk = weekdayValues.length === 0 || weekdayValues.includes(String(row.weekday_num));
        const fromOk = dateMode !== 'range' || !dateFrom || row.date_str >= dateFrom;
        const toOk = dateMode !== 'range' || !dateTo || row.date_str <= dateTo;
        const hourOk = hourValues.length === 0 || hourValues.includes(row.hour_str);
        const cityOk = cityValues.length === 0 || cityValues.includes(row.city);
        const operatorOk = operatorValues.length === 0 || operatorValues.includes(row.operator);
        const subCategoryOk = subCategoryValues.length === 0 || subCategoryValues.includes(row.sub_category);
        const categoryOk = categoryValues.length === 0 || categoryValues.includes(row.category);
        const slaStatusOk = slaStatusValues.length === 0 || slaStatusValues.includes(row.sla_status);
        const slaOk = slaValues.length === 0 || slaValues.includes(row.sla);
        const polygonOk = polygonValues.length === 0 || polygonValues.includes(row.polygon_name);
        const subPolygonOk = subPolygonValues.length === 0 || subPolygonValues.includes(row.sub_polygon_name);
        return dateOk && monthOk && weekdayOk && fromOk && toOk && hourOk && cityOk && operatorOk && subCategoryOk && categoryOk && slaStatusOk && slaOk && polygonOk && subPolygonOk;
      }});
    }}

    function filteredSecurityData() {{
      const cityValues = msGetValues('securityCityFilter');
      const areaValues = msGetValues('securityAreaFilter');
      const hourValues = msGetValues('hourFilter');
      return securityData.filter(row => {{
        const cityOk = cityValues.length === 0 || cityValues.includes(row.city);
        const areaOk = areaValues.length === 0 || areaValues.includes(row.area);
        let timeOk = true;
        if (hourValues.length > 0) {{
          timeOk = hourValues.some(hv => {{
            const hour = parseInt(hv);
            const startHour = parseInt(row.start_hour);
            const endHour = parseInt(row.end_hour);
            return hour >= startHour && hour <= endHour;
          }});
        }}
        return cityOk && areaOk && timeOk;
      }});
    }}

    function polygonVisible() {{
      return document.getElementById('showPolygons').checked;
    }}

    function renderPolygons() {{
      polygonLayer.clearLayers();
      subPolygonLayer.clearLayers();
      if (!polygonVisible()) return;

      // Render Main Polygons with enhanced visibility
      mainPolygons.forEach((poly, idx) => {{
        const colors = ['#dc2626', '#2563eb', '#059669', '#f59e0b', '#7c3aed', '#0891b2', '#db2777'];
        const baseColor = colors[idx % colors.length];
        
        poly.rings.forEach((ring, ringIdx) => {{
          const isOuter = ringIdx === 0;
          L.polygon(ring, {{
            color: baseColor,
            weight: isOuter ? 4 : 2,
            opacity: 1.0,
            fillColor: baseColor,
            fillOpacity: isOuter ? 0.1 : 0.02,
            dashArray: null
          }})
          .bindTooltip('<div style="font-weight:bold;color:white;text-shadow:1px 1px 2px #000;">' + poly.name + '</div>', {{ 
            sticky: true,
            className: 'poly-tooltip'
          }})
          .addTo(polygonLayer);
        }});
      }});

      // Render Sub-Polygons with enhanced visibility
      subPolygons.forEach((poly, idx) => {{
        const colors = ['#b91c1c', '#c2410c', '#92400e', '#7c2d12', '#6b21a8', '#7e22ce', '#be185d'];
        const baseColor = colors[idx % colors.length];
        
        poly.rings.forEach((ring, ringIdx) => {{
          const isOuter = ringIdx === 0;
          L.polygon(ring, {{
            color: baseColor,
            weight: isOuter ? 3 : 2,
            opacity: 1.0,
            fillColor: baseColor,
            fillOpacity: isOuter ? 0.08 : 0.01,
            dashArray: '8 4'
          }})
          .bindTooltip('<div style="font-weight:bold;color:white;text-shadow:1px 1px 2px #000;">תת: ' + poly.name + '</div>', {{ 
            sticky: true,
            className: 'sub-poly-tooltip'
          }})
          .addTo(subPolygonLayer);
        }});
      }});

      // Add custom CSS for tooltips
      if (!document.getElementById('poly-tooltip-style')) {{
        const style = document.createElement('style');
        style.id = 'poly-tooltip-style';
        style.innerHTML = `
          .poly-tooltip {{ background: rgba(37, 99, 235, 0.9) !important; border-radius: 4px; }}
          .sub-poly-tooltip {{ background: rgba(185, 28, 28, 0.9) !important; border-radius: 4px; }}
        `;
        document.head.appendChild(style);
      }}

      const parts = [];
      parts.push(mainPolygons.length ? `נטענו ${{mainPolygons.length}} פוליגונים ראשיים (צבועים).` : 'לא נמצאו פוליגונים ראשיים בקובץ ה-KMZ.');
      parts.push(subPolygons.length ? `נטענו ${{subPolygons.length}} תתי פוליגונים (קו מקווקו).` : 'לא נמצאו תתי פוליגונים בקובץ ה-KMZ.');
      statusEl.textContent = parts.join(' ');
    }}

    function getGpsIconMetrics() {{
      const z = map.getZoom();
      if (z >= 15) return {{ wrap: 40, car: 32, pulseMin: 0.70, pulseMid: 1.10, pulseMax: 1.22 }};
      if (z >= 12) return {{ wrap: 46, car: 36, pulseMin: 0.72, pulseMid: 1.16, pulseMax: 1.30 }};
      return {{ wrap: 54, car: 40, pulseMin: 0.74, pulseMid: 1.24, pulseMax: 1.40 }};
    }}

    function renderSecurityLayer() {{
      securityLayer.clearLayers();
      const showSecurity = document.getElementById('showSecurityLayer').checked;
      if (!showSecurity) {{
        if (map.hasLayer(securityLayer)) map.removeLayer(securityLayer);
        return;
      }}

      const securityPoints = filteredSecurityData();
      const gps = getGpsIconMetrics();
      const markerBox = gps.wrap + 10;
      const anchor = Math.floor(markerBox / 2);
      securityPoints.forEach(row => {{
        const pulseStyle = 'style="width:' + gps.wrap + 'px;height:' + gps.wrap + 'px;--pulse-min:' + gps.pulseMin + ';--pulse-mid:' + gps.pulseMid + ';--pulse-max:' + gps.pulseMax + ';"';
        let iconHtml;
        if (securityIconB64) {{
          iconHtml = '<div class="security-gps-wrap" style="width:' + gps.wrap + 'px;height:' + gps.wrap + 'px;"><span class="security-gps-pulse" ' + pulseStyle + '></span><img class="security-gps-car" style="width:' + gps.car + 'px;height:' + gps.car + 'px;" src="data:image/png;base64,' + securityIconB64 + '" /></div>';
        }} else {{
          const dot = Math.max(24, gps.car - 8);
          iconHtml = '<div class="security-gps-wrap" style="width:' + gps.wrap + 'px;height:' + gps.wrap + 'px;"><span class="security-gps-pulse" ' + pulseStyle + '></span><span class="security-gps-dot" style="width:' + dot + 'px;height:' + dot + 'px;"></span></div>';
        }}
        const icon = L.divIcon({{
          className: 'security-gps-marker',
          html: iconHtml,
          iconSize: [markerBox, markerBox],
          iconAnchor: [anchor, anchor]
        }});
        const marker = L.marker([row.lat, row.lng], {{ icon }});
        marker.bindTooltip(row.tooltip, {{ sticky: true, opacity: 0.95 }});
        securityLayer.addLayer(marker);
      }});

      if (!map.hasLayer(securityLayer)) map.addLayer(securityLayer);
    }}

    function renderLayers() {{
      const mode = document.getElementById('layerMode').value;
      const data = filteredData();
      clusterLayer.clearLayers();
      if (heatLayer) heatLayer.setLatLngs([]);

      if (mode === 'cluster' || mode === 'both') data.forEach(row => clusterLayer.addLayer(makeMarker(row)));
      if (heatLayer && (mode === 'heat' || mode === 'both')) heatLayer.setLatLngs(data.map(row => [row.lat, row.lng, 1]));

      if ((mode === 'cluster' || mode === 'both') && !map.hasLayer(clusterLayer)) map.addLayer(clusterLayer);
      if (!(mode === 'cluster' || mode === 'both') && map.hasLayer(clusterLayer)) map.removeLayer(clusterLayer);
      if (heatLayer) {{
        if ((mode === 'heat' || mode === 'both') && !map.hasLayer(heatLayer)) map.addLayer(heatLayer);
        if (!(mode === 'heat' || mode === 'both') && map.hasLayer(heatLayer)) map.removeLayer(heatLayer);
      }}

      document.getElementById('stats').innerHTML =
        `אירועים מוצגים: <b>${{data.length}}</b> מתוך <b>${{allData.length}}</b><br>` +
        `מצב תצוגה: <b>${{mode === 'cluster' ? 'נקודות מקובצות' : mode === 'heat' ? 'מפת חום' : 'שניהם'}}</b>`;
    }}

    document.querySelectorAll('input[name="dateMode"]').forEach(el => el.addEventListener('change', () => {{
      updateDateModeUI();
      renderLayers();
    }}));
    document.getElementById('dateFilter').addEventListener('change', renderLayers);
    document.getElementById('monthFilter').addEventListener('change', renderLayers);
    document.getElementById('dateFrom').addEventListener('change', renderLayers);
    document.getElementById('dateTo').addEventListener('change', renderLayers);
    document.getElementById('layerMode').addEventListener('change', renderLayers);
    document.getElementById('showPolygons').addEventListener('change', renderPolygons);
    document.getElementById('showSecurityLayer').addEventListener('change', renderSecurityLayer);
    map.on('zoomend', renderSecurityLayer);
    document.getElementById('resetView').addEventListener('click', () => {{
      document.querySelector('input[name="dateMode"][value="specific"]').checked = true;
      updateDateModeUI();
      Array.from(document.getElementById('dateFilter').options).forEach(o => o.selected = false);
      Array.from(document.getElementById('monthFilter').options).forEach(o => o.selected = false);
      msReset('weekdayFilter', 'כל הימים');
      document.getElementById('dateFrom').value = '';
      document.getElementById('dateTo').value = '';
      msReset('hourFilter', 'כל השעות');
      msReset('cityFilter', 'כל הערים');
      msReset('operatorFilter', 'כל המפעילים');
      msReset('subCategoryFilter', 'כל תתי הסיווגים');
      msReset('categoryFilter', 'כל הסיווגים');
      msReset('slaStatusFilter', 'כל הסטטוסים');
      msReset('slaFilter', 'כל ה-SLA');
      msReset('polygonFilter', 'כל הפוליגונים');
      msReset('subPolygonFilter', 'כל תתי הפוליגונים');
      document.getElementById('layerMode').value = 'both';
      document.getElementById('showPolygons').checked = true;
      document.getElementById('showSecurityLayer').checked = false;
      msReset('securityCityFilter', 'כל הערים');
      msReset('securityAreaFilter', 'כל האזורים');
      map.setView([{center_lat}, {center_lng}], 8);
      updateDateModeUI();
      renderPolygons();
      renderLayers();
      renderSecurityLayer();
    }});

    renderPolygons();
    renderLayers();
    renderSecurityLayer();
  </script>
</body>
</html>
"""

OUTPUT.write_text(html, encoding="utf-8")
print(f"Wrote {OUTPUT.resolve()}")
