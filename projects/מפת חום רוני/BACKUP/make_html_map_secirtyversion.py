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
    security_sheet = None
    
    # Find the תוכנית sheet (usually index 2, which is "מפת חום רוני")
    for i, name in enumerate(sheet_names):
        if i == 6:  # Sheet index 6 appears to be the security/תוכנית sheet
            security_sheet = name
            break
    
    if not security_sheet:
        security_sheet = sheet_names[2] if len(sheet_names) > 2 else None
    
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
hour_options_html = "".join(f'<option value="{h}">{h}:00</option>' for h in hour_options)
city_options_html = "".join(f'<option value="{v}">{v}</option>' for v in city_options)
operator_options_html = "".join(f'<option value="{v}">{v}</option>' for v in operator_options)
sub_category_options_html = "".join(f'<option value="{v}">{v}</option>' for v in sub_category_options)
category_options_html = "".join(f'<option value="{v}">{v}</option>' for v in category_options)
sla_status_options_html = "".join(f'<option value="{v}">{v}</option>' for v in sla_status_options)
sla_options_html = "".join(f'<option value="{v}">{v}</option>' for v in sla_options)
polygon_options_html = "".join(f'<option value="{p}">{p}</option>' for p in polygon_names)
sub_polygon_options_html = "".join(f'<option value="{p}">{p}</option>' for p in sub_polygon_names)

security_city_options_html = "".join(f'<option value="{v}">{v}</option>' for v in security_city_options)
security_area_options_html = "".join(f'<option value="{v}">{v}</option>' for v in security_area_options)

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
      background: rgba(255,255,255,0.96);
      padding: 12px;
      border-radius: 12px;
      box-shadow: 0 8px 24px rgba(0,0,0,0.18);
      direction: rtl;
      width: 320px;
      max-height: calc(100vh - 24px);
      overflow: auto;
    }}
    .panel label {{ display: block; font-size: 12px; margin-top: 8px; margin-bottom: 4px; }}
    .panel select, .panel button {{
      width: 100%;
      padding: 8px;
      border: 1px solid #bbb;
      border-radius: 8px;
      font-size: 14px;
      box-sizing: border-box;
    }}
    .panel button {{ margin-top: 10px; cursor: pointer; background: #111827; color: white; }}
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
      width: 34px;
      height: 34px;
      display: flex;
      align-items: center;
      justify-content: center;
    }}
    .security-gps-pulse {{
      position: absolute;
      width: 34px;
      height: 34px;
      border-radius: 50%;
      background: rgba(255, 107, 53, 0.30);
      animation: gpsPulse 1.8s ease-out infinite;
      pointer-events: none;
    }}
    .security-gps-car {{
      position: relative;
      z-index: 2;
      width: 28px;
      height: 28px;
      filter: drop-shadow(0 0 3px rgba(0,0,0,0.55));
    }}
    .security-gps-dot {{
      position: relative;
      z-index: 2;
      width: 20px;
      height: 20px;
      border-radius: 50%;
      background: #ff6b35;
      border: 2px solid white;
      box-shadow: 0 0 0 2px #ff6b35;
    }}
    @keyframes gpsPulse {{
      0% {{
        transform: scale(0.72);
        opacity: 0.75;
      }}
      70% {{
        transform: scale(1.35);
        opacity: 0.12;
      }}
      100% {{
        transform: scale(1.45);
        opacity: 0;
      }}
    }}
  </style>
</head>
<body>
  <div id="map"></div>
  <div class="panel">
    <div style="font-weight:700;font-size:16px;">מפת אירועים</div>
    <label for="dateFilter">תאריך</label>
    <select id="dateFilter">
      <option value="all">כל התאריכים</option>
      {date_options_html}
    </select>
    <label for="hourFilter">שעה</label>
    <select id="hourFilter">
      <option value="all">כל השעות</option>
      {hour_options_html}
    </select>
    <label for="cityFilter">עיר</label>
    <select id="cityFilter">
      <option value="all">כל הערים</option>
      {city_options_html}
    </select>
    <label for="operatorFilter">מפעיל</label>
    <select id="operatorFilter">
      <option value="all">כל המפעילים</option>
      {operator_options_html}
    </select>
    <label for="subCategoryFilter">תת סיווג</label>
    <select id="subCategoryFilter">
      <option value="all">כל תתי הסיווגים</option>
      {sub_category_options_html}
    </select>
    <label for="categoryFilter">סיווג</label>
    <select id="categoryFilter">
      <option value="all">כל הסיווגים</option>
      {category_options_html}
    </select>
    <label for="slaStatusFilter">עמידה ב-SLA</label>
    <select id="slaStatusFilter">
      <option value="all">כל הסטטוסים</option>
      {sla_status_options_html}
    </select>
    <label for="slaFilter">SLA</label>
    <select id="slaFilter">
      <option value="all">כל ה-SLA</option>
      {sla_options_html}
    </select>
    <label for="polygonFilter">פוליגון</label>
    <select id="polygonFilter">
      <option value="all">כל הפוליגונים</option>
      {polygon_options_html}
    </select>
    <label for="subPolygonFilter">תת פוליגון</label>
    <select id="subPolygonFilter">
      <option value="all">כל תתי הפוליגונים</option>
      {sub_polygon_options_html}
    </select>
    <label for="layerMode">תצוגה</label>
    <select id="layerMode">
      <option value="cluster">נקודות מקובצות</option>
      <option value="heat">מפת חום</option>
      <option value="both" selected>שניהם</option>
    </select>
    <label style="display:flex;align-items:center;gap:8px;margin-top:10px;">
      <input type="checkbox" id="showPolygons" checked />
      <span>הצג פוליגונים</span>
    </label>
    
    <div style="border-top:2px solid #ddd;margin-top:12px;padding-top:12px;">
      <div style="font-weight:700;font-size:14px;margin-bottom:8px;">🔒 נקודות אבטחה</div>
      <label style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">
        <input type="checkbox" id="showSecurityLayer" />
        <span>הצג שכבת אבטחה</span>
      </label>
      <label for="securityCityFilter" style="font-size:12px;">עיר</label>
      <select id="securityCityFilter">
        <option value="all">כל הערים</option>
        {security_city_options_html}
      </select>
      <label for="securityAreaFilter" style="font-size:12px;margin-top:8px;">איזור</label>
      <select id="securityAreaFilter">
        <option value="all">כל האזורים</option>
        {security_area_options_html}
      </select>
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

    function filteredData() {{
      const dateValue = document.getElementById('dateFilter').value;
      const hourValue = document.getElementById('hourFilter').value;
      const cityValue = document.getElementById('cityFilter').value;
      const operatorValue = document.getElementById('operatorFilter').value;
      const subCategoryValue = document.getElementById('subCategoryFilter').value;
      const categoryValue = document.getElementById('categoryFilter').value;
      const slaStatusValue = document.getElementById('slaStatusFilter').value;
      const slaValue = document.getElementById('slaFilter').value;
      const polygonValue = document.getElementById('polygonFilter').value;
      const subPolygonValue = document.getElementById('subPolygonFilter').value;
      return allData.filter(row => {{
        const dateOk = dateValue === 'all' || row.date_str === dateValue;
        const hourOk = hourValue === 'all' || row.hour_str === hourValue;
        const cityOk = cityValue === 'all' || row.city === cityValue;
        const operatorOk = operatorValue === 'all' || row.operator === operatorValue;
        const subCategoryOk = subCategoryValue === 'all' || row.sub_category === subCategoryValue;
        const categoryOk = categoryValue === 'all' || row.category === categoryValue;
        const slaStatusOk = slaStatusValue === 'all' || row.sla_status === slaStatusValue;
        const slaOk = slaValue === 'all' || row.sla === slaValue;
        const polygonOk = polygonValue === 'all' || row.polygon_name === polygonValue;
        const subPolygonOk = subPolygonValue === 'all' || row.sub_polygon_name === subPolygonValue;
        return dateOk && hourOk && cityOk && operatorOk && subCategoryOk && categoryOk && slaStatusOk && slaOk && polygonOk && subPolygonOk;
      }});
    }}

    function filteredSecurityData() {{
      const cityValue = document.getElementById('securityCityFilter').value;
      const areaValue = document.getElementById('securityAreaFilter').value;
      const eventHourValue = document.getElementById('hourFilter').value;
      return securityData.filter(row => {{
        const cityOk = cityValue === 'all' || row.city === cityValue;
        const areaOk = areaValue === 'all' || row.area === areaValue;
        let timeOk = true;
        if (eventHourValue !== 'all') {{
          const hour = parseInt(eventHourValue);
          const startHour = parseInt(row.start_hour);
          const endHour = parseInt(row.end_hour);
          timeOk = hour >= startHour && hour <= endHour;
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

    function renderSecurityLayer() {{
      securityLayer.clearLayers();
      const showSecurity = document.getElementById('showSecurityLayer').checked;
      if (!showSecurity) {{
        if (map.hasLayer(securityLayer)) map.removeLayer(securityLayer);
        return;
      }}

      const securityPoints = filteredSecurityData();
      securityPoints.forEach(row => {{
        let iconHtml;
        if (securityIconB64) {{
          iconHtml = '<div class="security-gps-wrap"><span class="security-gps-pulse"></span><img class="security-gps-car" src="data:image/png;base64,' + securityIconB64 + '" /></div>';
        }} else {{
          iconHtml = '<div class="security-gps-wrap"><span class="security-gps-pulse"></span><span class="security-gps-dot"></span></div>';
        }}
        const icon = L.divIcon({{
          className: 'security-gps-marker',
          html: iconHtml,
          iconSize: [34, 34],
          iconAnchor: [17, 17]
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

    document.getElementById('dateFilter').addEventListener('change', renderLayers);
    document.getElementById('hourFilter').addEventListener('change', renderLayers);
    document.getElementById('hourFilter').addEventListener('change', renderSecurityLayer);
    document.getElementById('cityFilter').addEventListener('change', renderLayers);
    document.getElementById('operatorFilter').addEventListener('change', renderLayers);
    document.getElementById('subCategoryFilter').addEventListener('change', renderLayers);
    document.getElementById('categoryFilter').addEventListener('change', renderLayers);
    document.getElementById('slaStatusFilter').addEventListener('change', renderLayers);
    document.getElementById('slaFilter').addEventListener('change', renderLayers);
    document.getElementById('polygonFilter').addEventListener('change', renderLayers);
    document.getElementById('subPolygonFilter').addEventListener('change', renderLayers);
    document.getElementById('layerMode').addEventListener('change', renderLayers);
    document.getElementById('showPolygons').addEventListener('change', renderPolygons);
    document.getElementById('showSecurityLayer').addEventListener('change', renderSecurityLayer);
    document.getElementById('securityCityFilter').addEventListener('change', renderSecurityLayer);
    document.getElementById('securityAreaFilter').addEventListener('change', renderSecurityLayer);
    document.getElementById('hourFilter').addEventListener('change', renderSecurityLayer);
    document.getElementById('resetView').addEventListener('click', () => {{
      document.getElementById('dateFilter').value = 'all';
      document.getElementById('hourFilter').value = 'all';
      document.getElementById('cityFilter').value = 'all';
      document.getElementById('operatorFilter').value = 'all';
      document.getElementById('subCategoryFilter').value = 'all';
      document.getElementById('categoryFilter').value = 'all';
      document.getElementById('slaStatusFilter').value = 'all';
      document.getElementById('slaFilter').value = 'all';
      document.getElementById('polygonFilter').value = 'all';
      document.getElementById('subPolygonFilter').value = 'all';
      document.getElementById('layerMode').value = 'both';
      document.getElementById('showPolygons').checked = true;
      document.getElementById('showSecurityLayer').checked = false;
      document.getElementById('securityCityFilter').value = 'all';
      document.getElementById('securityAreaFilter').value = 'all';
      map.setView([{center_lat}, {center_lng}], 8);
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
