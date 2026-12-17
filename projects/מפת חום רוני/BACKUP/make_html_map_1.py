import json
import re
import zipfile
from pathlib import Path

import pandas as pd


WORKBOOK = Path("DATA_ALL.xlsx")
KMZ_FILE = next(Path(".").glob("*.kmz"), None)
OUTPUT = Path("interactive_map.html")
SHEET = "נקי"


def clean_text(value):
    if pd.isna(value):
        return ""
    return str(value)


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


def parse_kmz_polygons(kmz_path):
    if not kmz_path or not kmz_path.exists():
        return []
    with zipfile.ZipFile(kmz_path) as zf:
        kml = zf.read("doc.kml").decode("utf-8", "replace")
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


df = pd.read_excel(WORKBOOK, sheet_name=SHEET)
df = df.rename(columns={"Lat": "lat", "Lng": "lng"})
df = df.dropna(subset=["lat", "lng"]).copy()
df["date_str"] = df["תאריך"].map(to_date_str)
df["hour_str"] = df["שעות עגולות"].map(to_hour_str)
df = df[df["date_str"].notna() & df["hour_str"].notna()].copy()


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


polygons = parse_kmz_polygons(KMZ_FILE) if KMZ_FILE else []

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


records = []
for _, r in df.iterrows():
    poly_name = ""
    for poly in polygons:
        if point_in_polygon(float(r["lat"]), float(r["lng"]), poly["rings"]):
            poly_name = poly["name"]
            break
    records.append(
        {
            "event_id": clean_text(r.get("מס אירוע")),
            "lat": float(r["lat"]),
            "lng": float(r["lng"]),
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
            "polygon_name": poly_name,
        }
    )

polygon_names = [p["name"] for p in polygons]
date_options = sorted({r["date_str"] for r in records if r["date_str"]})
hour_options = [f"{h:02d}" for h in range(24)]
city_options = sorted({r["city"] for r in records if r["city"]})
sub_category_options = sorted({r["sub_category"] for r in records if r["sub_category"]})
operator_options = sorted({r["operator"] for r in records if r["operator"]})
category_options = sorted({r["category"] for r in records if r["category"]})
sla_options = sorted({r["sla"] for r in records if r["sla"]})
sla_status_options = sorted({r["sla_status"] for r in records if r["sla_status"]})
center_lat = float(df["lat"].astype(float).mean())
center_lng = float(df["lng"].astype(float).mean())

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
  </style>
</head>
<body>
  <div id="map"></div>
  <div class="panel">
    <div style="font-weight:700;font-size:16px;">מפת אירועים</div>
    <label for="dateFilter">תאריך</label>
    <select id="dateFilter">
      <option value="all">כל התאריכים</option>
      {''.join(f'<option value="{d}">{d}</option>' for d in date_options)}
    </select>
    <label for="hourFilter">שעה</label>
    <select id="hourFilter">
      <option value="all">כל השעות</option>
      {''.join(f'<option value="{h}">{h}:00</option>' for h in hour_options)}
    </select>
    <label for="cityFilter">עיר</label>
    <select id="cityFilter">
      <option value="all">כל הערים</option>
      {''.join(f'<option value="{v}">{v}</option>' for v in city_options)}
    </select>
    <label for="operatorFilter">מפעיל</label>
    <select id="operatorFilter">
      <option value="all">כל המפעילים</option>
      {''.join(f'<option value="{v}">{v}</option>' for v in operator_options)}
    </select>
    <label for="subCategoryFilter">תת סיווג</label>
    <select id="subCategoryFilter">
      <option value="all">כל תתי הסיווג</option>
      {''.join(f'<option value="{v}">{v}</option>' for v in sub_category_options)}
    </select>
    <label for="categoryFilter">סיווג</label>
    <select id="categoryFilter">
      <option value="all">כל הסיווגים</option>
      {''.join(f'<option value="{v}">{v}</option>' for v in category_options)}
    </select>
    <label for="slaStatusFilter">עמידה ב-SLA</label>
    <select id="slaStatusFilter">
      <option value="all">כל הסטטוסים</option>
      {''.join(f'<option value="{v}">{v}</option>' for v in sla_status_options)}
    </select>
    <label for="slaFilter">SLA</label>
    <select id="slaFilter">
      <option value="all">כל ה-SLA</option>
      {''.join(f'<option value="{v}">{v}</option>' for v in sla_options)}
    </select>
    <label for="polygonFilter">פוליגון</label>
    <select id="polygonFilter">
      <option value="all">כל הפוליגונים</option>
      {''.join(f'<option value="{p}">{p}</option>' for p in polygon_names)}
    </select>
    <label for="layerMode">תצוגה</label>
    <select id="layerMode">
      <option value="cluster">נקודות מקובצות</option>
      <option value="heat">מפת חום</option>
      <option value="both">שניהם</option>
    </select>
    <label style="display:flex;align-items:center;gap:8px;margin-top:10px;">
      <input type="checkbox" id="showPolygons" checked />
      <span>הצג פוליגונים</span>
    </label>
    <button id="resetView">איפוס תצוגה</button>
    <div class="status" id="status">טוען נתונים...</div>
    <div class="stats" id="stats"></div>
  </div>

  <script src="https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/leaflet.markercluster@1.5.3/dist/leaflet.markercluster.js"></script>
  <script>
    const allData = {json.dumps(records, ensure_ascii=False)};
    const polygons = {json.dumps(polygons, ensure_ascii=False)};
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
        return dateOk && hourOk && cityOk && operatorOk && subCategoryOk && categoryOk && slaStatusOk && slaOk && polygonOk;
      }});
    }}

    function polygonVisible() {{
      return document.getElementById('showPolygons').checked;
    }}

    function renderPolygons() {{
      polygonLayer.clearLayers();
      if (!polygonVisible()) return;
      polygons.forEach(poly => {{
        poly.rings.forEach((ring, idx) => {{
          const color = idx === 0 ? '#2563eb' : '#93c5fd';
          L.polygon(ring, {{
            color,
            weight: 2,
            fillColor: '#60a5fa',
            fillOpacity: 0.14
          }}).bindTooltip(poly.name, {{ sticky: true }}).addTo(polygonLayer);
        }});
      }});
      document.getElementById('status').textContent = polygons.length ? 'הפוליגונים נטענו.' : 'לא נמצאו פוליגונים בקובץ ה-KMZ.';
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
    document.getElementById('cityFilter').addEventListener('change', renderLayers);
    document.getElementById('operatorFilter').addEventListener('change', renderLayers);
    document.getElementById('subCategoryFilter').addEventListener('change', renderLayers);
    document.getElementById('categoryFilter').addEventListener('change', renderLayers);
    document.getElementById('slaStatusFilter').addEventListener('change', renderLayers);
    document.getElementById('slaFilter').addEventListener('change', renderLayers);
    document.getElementById('polygonFilter').addEventListener('change', renderLayers);
    document.getElementById('layerMode').addEventListener('change', renderLayers);
    document.getElementById('showPolygons').addEventListener('change', renderPolygons);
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
      document.getElementById('layerMode').value = 'both';
      document.getElementById('showPolygons').checked = true;
      map.setView([{center_lat}, {center_lng}], 8);
      renderPolygons();
      renderLayers();
    }});

    renderPolygons();
    renderLayers();
  </script>
</body>
</html>
"""

OUTPUT.write_text(html, encoding="utf-8")
print(f"Wrote {OUTPUT.resolve()}")
