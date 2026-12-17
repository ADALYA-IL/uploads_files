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


def clean_text(value):
    return "" if pd.isna(value) else str(value)


def escape_html(value):
    return html.escape(clean_text(value), quote=True)


def to_date_str(value):
    parsed = pd.to_datetime(value, errors="coerce")
    return None if pd.isna(parsed) else parsed.strftime("%Y-%m-%d")


def to_hour_str(value):
    if pd.isna(value):
        return None
    if hasattr(value, "hour"):
        return f"{int(value.hour):02d}"
    match = re.match(r"^(\d{1,2})", str(value).strip())
    if match:
        hour = int(match.group(1))
        return f"{hour:02d}" if 0 <= hour <= 23 else None
    parsed = pd.to_datetime(value, errors="coerce")
    return None if pd.isna(parsed) else parsed.strftime("%H")


def extract_kml_text(path):
    if not path.exists():
        return None
    if path.suffix.lower() == ".kml":
        return path.read_text(encoding="utf-8", errors="replace")
    try:
        with zipfile.ZipFile(path) as archive:
            names = [name for name in archive.namelist() if name.lower().endswith(".kml")]
            if not names:
                return None
            selected = next((name for name in names if name.lower().endswith("doc.kml")), names[0])
            return archive.read(selected).decode("utf-8", errors="replace")
    except (zipfile.BadZipFile, OSError):
        return None


def parse_kmz_polygons(path):
    kml = extract_kml_text(path)
    if not kml:
        return []
    polygons = []
    for block in re.findall(r"<Placemark\b.*?</Placemark>", kml, re.I | re.S):
        name_match = re.search(r"<name>(.*?)</name>", block, re.I | re.S)
        name = html.unescape(re.sub(r"\s+", " ", name_match.group(1)).strip()) if name_match else "Unnamed"
        rings = []
        for coordinate_text in re.findall(r"<coordinates>(.*?)</coordinates>", block, re.I | re.S):
            ring = []
            for token in coordinate_text.split():
                parts = token.split(",")
                if len(parts) < 2:
                    continue
                try:
                    ring.append([float(parts[1]), float(parts[0])])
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
        current_latitude, current_longitude = ring[current]
        previous_latitude, previous_longitude = ring[previous]
        if (
            (current_longitude > longitude) != (previous_longitude > longitude)
            and latitude < (previous_latitude - current_latitude)
            * (longitude - current_longitude)
            / ((previous_longitude - current_longitude) or 1e-12)
            + current_latitude
        ):
            inside = not inside
        previous = current
    return inside


def point_in_polygon(latitude, longitude, rings):
    return bool(rings) and point_in_ring(latitude, longitude, rings[0]) and not any(
        point_in_ring(latitude, longitude, hole) for hole in rings[1:]
    )


def polygon_name(latitude, longitude, polygons):
    return next(
        (p["name"] for p in polygons if point_in_polygon(latitude, longitude, p["rings"])),
        "",
    )


def tooltip_html(row):
    return (
        f"אירוע {escape_html(row.get('מס אירוע'))}<br>"
        f"תאריך: {escape_html(row.get('date_str'))}<br>"
        f"שעה: {escape_html(row.get('hour_str'))}:00<br>"
        f"עיר: {escape_html(row.get('עיר'))}<br>"
        f"כתובת: {escape_html(row.get('כתובת'))}<br>"
        f"סיווג: {escape_html(row.get('סיווג האירוע'))}<br>"
        f"תת אירוע: {escape_html(row.get('תת אירוע'))}"
    )


def popup_html(row):
    fields = [
        ("אירוע", row.get("מס אירוע")), ("תאריך", row.get("תאריך")),
        ("שעת קבלת האירוע", row.get("שעת קבלת האירוע")), ("עיר", row.get("עיר")),
        ("כתובת", row.get("כתובת")), ("קו", row.get("קו אוטובוס")),
        ("חברה/מפעיל", row.get("חברה/ מפעיל")), ("סיווג", row.get("סיווג האירוע")),
        ("תת אירוע", row.get("תת אירוע")), ("תיאור", row.get("תיאור מלא של האירוע")),
    ]
    content = "<br>".join(f"<b>{label}:</b> {escape_html(value)}" for label, value in fields)
    return f"<div style='direction:rtl;text-align:right;font-family:Arial;max-width:340px'>{content}</div>"


def load_security_records():
    if not SECURITY_WORKBOOK.exists():
        return []
    try:
        frame = pd.read_excel(SECURITY_WORKBOOK, sheet_name=SECURITY_SHEET)
        frame = frame.rename(columns={"Lat": "lat", "Lng": "lng"})
        for column in ["lat", "lng"]:
            frame[column] = pd.to_numeric(
                frame[column].astype("string").str.strip().str.replace(",", ".", regex=False),
                errors="coerce",
            )
        frame = frame.dropna(subset=["lat", "lng"]).copy()
        frame["start_hour"] = frame.iloc[:, 2].map(to_hour_str)
        frame["end_hour"] = frame.iloc[:, 3].map(to_hour_str)
        frame["city"] = frame.iloc[:, 4].map(lambda value: clean_text(value) or "לא ידוע")
        frame["area"] = frame.iloc[:, 5].map(lambda value: clean_text(value) or "לא ידוע")
        records = []
        for _, row in frame.iterrows():
            if row["start_hour"] is None or row["end_hour"] is None:
                continue
            records.append({
                "lat": float(row["lat"]), "lng": float(row["lng"]),
                "start_hour": row["start_hour"], "end_hour": row["end_hour"],
                "city": row["city"], "area": row["area"],
                "tooltip": f"🔒 אבטחה<br>עיר: {escape_html(row['city'])}<br>אזור: {escape_html(row['area'])}<br>שעות: {row['start_hour']}:00-{row['end_hour']}:00",
            })
        return records
    except Exception as error:
        print(f"Warning: Could not load security layer: {error}")
        return []


def make_options(values):
    return "".join(f'<option value="{escape_html(v)}">{escape_html(v)}</option>' for v in values)


def make_multi_select(filter_id, all_label, values, callback):
    items = "".join(
        f'<label><input class="item" type="checkbox" value="{escape_html(v)}" '
        f'onchange="item(\'{filter_id}\',\'{all_label}\');{callback}">{escape_html(v)}</label>'
        for v in values
    )
    return f'''<div class="ms" id="{filter_id}W"><div class="toggle" onclick="toggle('{filter_id}')"><span id="{filter_id}D">{all_label}</span><b>▼</b></div><div class="drop"><label><input class="all" type="checkbox" checked onchange="allx('{filter_id}','{all_label}');{callback}">{all_label}</label>{items}</div></div>'''


def main():
    frame = pd.read_excel(WORKBOOK, sheet_name=SHEET)
    frame = frame.rename(columns={"Lat": "lat", "Lng": "lng"})

    required = {"lat", "lng", "תאריך", "שעת קבלת האירוע"}
    missing = required.difference(frame.columns)
    if missing:
        raise KeyError(f"Missing required columns: {sorted(missing)}")

    for column in ["lat", "lng"]:
        frame[column] = pd.to_numeric(
            frame[column].astype("string").str.strip().str.replace(",", ".", regex=False),
            errors="coerce",
        )

    frame = frame.dropna(subset=["lat", "lng"]).copy()
    frame = frame[frame["lat"].between(29.0, 34.0) & frame["lng"].between(34.0, 36.0)].copy()
    if frame.empty:
        raise ValueError("No valid Israel-range coordinates remained after cleaning lat and lng.")

    frame["date_str"] = frame["תאריך"].map(to_date_str)
    frame["hour_str"] = frame["שעת קבלת האירוע"].map(to_hour_str)
    frame = frame[frame["date_str"].notna() & frame["hour_str"].notna()].copy()
    if frame.empty:
        raise ValueError("No records remained after filtering invalid dates and hours.")

    frame["date_ts"] = pd.to_datetime(frame["date_str"])
    frame["month_str"] = frame["date_ts"].dt.strftime("%Y-%m")
    frame["weekday_num"] = frame["date_ts"].dt.dayofweek.astype(int)

    main_polygons = parse_kmz_polygons(MAIN_KMZ_FILE)
    sub_polygons = parse_kmz_polygons(SUB_KMZ_FILE)
    security = load_security_records()
    records = []

    for _, row in frame.iterrows():
        latitude, longitude = float(row["lat"]), float(row["lng"])
        records.append({
            "lat": latitude, "lng": longitude, "date_str": row["date_str"],
            "month_str": row["month_str"], "weekday_num": int(row["weekday_num"]),
            "hour_str": row["hour_str"], "tooltip": tooltip_html(row), "popup": popup_html(row),
            "category": clean_text(row.get("סיווג האירוע")), "city": clean_text(row.get("עיר")),
            "sub_category": clean_text(row.get("תת אירוע")), "operator": clean_text(row.get("חברה/ מפעיל")),
            "sla": clean_text(row.get("SLA")), "sla_status": clean_text(row.get("עמידה בsla")),
            "polygon_name": polygon_name(latitude, longitude, main_polygons),
            "sub_polygon_name": polygon_name(latitude, longitude, sub_polygons),
        })

    unique = lambda key: sorted({r[key] for r in records if r.get(key)})
    icon = base64.b64encode(SECURITY_ICON_FILE.read_bytes()).decode("ascii") if SECURITY_ICON_FILE.exists() else None
    values = {
        "RECORDS": json.dumps(records, ensure_ascii=False), "SECURITY": json.dumps(security, ensure_ascii=False),
        "ICON": json.dumps(icon), "MAIN": json.dumps(main_polygons, ensure_ascii=False),
        "SUB": json.dumps(sub_polygons, ensure_ascii=False),
        "CENTER": json.dumps([float(frame["lat"].mean()), float(frame["lng"].mean())]),
        "DATES": make_options(sorted({r["date_str"] for r in records})),
        "MONTHS": make_options(sorted({r["month_str"] for r in records})),
        "FILTERS": "".join([
            make_multi_select("weekdayFilter", "כל הימים", [str(i) for i in range(7)], "render();"),
            make_multi_select("hourFilter", "כל השעות", [f"{i:02d}" for i in range(24)], "render();renderSecurity();"),
            make_multi_select("cityFilter", "כל הערים", unique("city"), "render();"),
            make_multi_select("operatorFilter", "כל המפעילים", unique("operator"), "render();"),
            make_multi_select("categoryFilter", "כל הסיווגים", unique("category"), "render();"),
            make_multi_select("subCategoryFilter", "כל תתי הסיווגים", unique("sub_category"), "render();"),
            make_multi_select("slaStatusFilter", "כל הסטטוסים", unique("sla_status"), "render();"),
            make_multi_select("slaFilter", "כל ה-SLA", unique("sla"), "render();"),
            make_multi_select("polygonFilter", "כל הפוליגונים", [p["name"] for p in main_polygons], "render();"),
            make_multi_select("subPolygonFilter", "כל תתי הפוליגונים", [p["name"] for p in sub_polygons], "render();"),
        ]),
        "SEC_FILTERS": make_multi_select("securityCityFilter", "כל ערי האבטחה", sorted({r["city"] for r in security}), "renderSecurity();") + make_multi_select("securityAreaFilter", "כל אזורי האבטחה", sorted({r["area"] for r in security}), "renderSecurity();"),
    }
    page = PAGE
    for key, value in values.items():
        page = page.replace(f"__{key}__", value)
    OUTPUT.write_text(page, encoding="utf-8")
    print(f"Wrote {OUTPUT.resolve()} | valid records: {len(frame):,}")


PAGE = r'''<!doctype html>
<html lang="he" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>מפת אירועים</title>

<link rel="stylesheet"
      href="https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.css">

<link rel="stylesheet"
      href="https://cdn.jsdelivr.net/npm/leaflet.markercluster@1.5.3/dist/MarkerCluster.css">

<link rel="stylesheet"
      href="https://cdn.jsdelivr.net/npm/leaflet.markercluster@1.5.3/dist/MarkerCluster.Default.css">

<style>
html,
body,
#map{
  height:100%;
  margin:0;
}

body{
  font-family:Arial,sans-serif;
}

/* =========================
   PANEL
   ========================= */

.panel{
  position:absolute;
  z-index:1000;
  top:12px;
  right:12px;

  width:500px;
  max-width:calc(100vw - 24px);

  max-height:calc(100vh - 24px);

  overflow-y:auto;
  overflow-x:hidden;

  background:#fffffff5;

  padding:14px;

  border-radius:14px;

  box-shadow:0 8px 25px #0004;

  box-sizing:border-box;
}

/* =========================
   SECTIONS
   ========================= */

.section{
  padding:9px;
  margin-top:9px;

  border:1px solid #ddd;
  border-radius:9px;

  background:#f8fafc;

  box-sizing:border-box;
}

label{
  display:block;
  font-size:12px;
  margin:5px 0;
}

select,
input,
button{
  width:100%;
  box-sizing:border-box;
  padding:7px;
}

.inline{
  display:flex;
  gap:6px;
}

.inline input,
label input{
  width:auto;
}

/* =========================
   DATE MODES
   ========================= */

.mode{
  display:none;
}

.mode.on{
  display:block;
}

/* =========================
   MULTI SELECT
   ========================= */

.ms{
  position:relative;
  margin-bottom:10px;
}

.toggle{
  display:flex;
  justify-content:space-between;
  align-items:center;

  padding:8px;

  border:1px solid #bbb;
  background:white;
  border-radius:7px;

  cursor:pointer;

  box-sizing:border-box;
}

.drop{
  display:none;

  position:relative;
  z-index:1;

  width:100%;

  max-height:220px;

  overflow-y:auto;
  overflow-x:hidden;

  background:white;

  border:1px solid #ccc;
  border-radius:8px;

  margin-top:4px;

  box-sizing:border-box;
}

.ms.open .drop{
  display:block;
}

.drop label{
  padding:6px 8px;
  margin:0;

  cursor:pointer;

  border-bottom:1px solid #eee;
}

.drop label:last-child{
  border-bottom:0;
}

.drop label:hover{
  background:#f1f5f9;
}

.drop input{
  width:auto;
  margin-left:6px;
}

/* =========================
   SECURITY
   ========================= */

.security{
  background:transparent;
  border:0;
}

/* =========================
   PULSE
   ========================= */

.pulse{
  position:absolute;

  width:50px;
  height:50px;

  border-radius:50%;

  background:#ff6b3555;

  animation:p 1.8s infinite;
}

@keyframes p{
  to{
    transform:scale(1.4);
    opacity:0;
  }
}

/* =========================
   BUTTON
   ========================= */

button{
  border:1px solid #ccc;
  border-radius:7px;

  background:#fff;

  cursor:pointer;
}

button:hover{
  background:#f1f5f9;
}

/* =========================
   MOBILE
   ========================= */

@media(max-width:600px){

  .panel{
    width:calc(100vw - 24px);
    max-width:none;
  }

}
</style>
</head>

<body>

<div id="map"></div>

<div class="panel">

  <b>מפת אירועים</b>

  <!-- =========================
       DATES
       ========================= -->

  <div class="section">

    <b>תאריכים</b>

    <label class="inline">
      <input
        name="dm"
        type="radio"
        value="specific"
        checked>
      ספציפיים
    </label>

    <label class="inline">
      <input
        name="dm"
        type="radio"
        value="monthly">
      חודשים
    </label>

    <label class="inline">
      <input
        name="dm"
        type="radio"
        value="range">
      טווח
    </label>

    <div id="specific" class="mode on">

      <select id="dates" multiple size="5">
        __DATES__
      </select>

    </div>

    <div id="monthly" class="mode">

      <select id="months" multiple size="5">
        __MONTHS__
      </select>

    </div>

    <div id="range" class="mode">

      <input
        id="from"
        type="date">

      <input
        id="to"
        type="date">

    </div>

  </div>

  <!-- =========================
       FILTERS
       ========================= -->

  <div class="section">

    __FILTERS__

    <select id="view">

      <option value="both">
        נקודות וחום
      </option>

      <option value="cluster">
        נקודות
      </option>

      <option value="heat">
        חום
      </option>

    </select>

    <label>
      <input
        id="showPoly"
        type="checkbox"
        checked>
      פוליגונים
    </label>

  </div>

  <!-- =========================
       SECURITY
       ========================= -->

  <div class="section">

    <label>
      <input
        id="showSec"
        type="checkbox">
      אבטחה
    </label>

    __SEC_FILTERS__

  </div>

  <!-- =========================
       RESET
       ========================= -->

  <button onclick="location.reload()">
    איפוס
  </button>

  <div id="stats"></div>

</div>

<script src="https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.js"></script>

<script src="https://cdn.jsdelivr.net/npm/leaflet.markercluster@1.5.3/dist/leaflet.markercluster.js"></script>

<script src="https://cdn.jsdelivr.net/npm/leaflet.heat@0.2.0/dist/leaflet-heat.js"></script>

<script>

/* =========================
   DATA
   ========================= */

const rows = __RECORDS__;

const security = __SECURITY__;

const icon = __ICON__;

const mainp = __MAIN__;

const subp = __SUB__;


/* =========================
   MAP
   ========================= */

const map = L.map('map')
  .setView(__CENTER__, 8);

L.tileLayer(
  'https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',
  {
    maxZoom:19,
    attribution:'Tiles &copy; Esri'
  }
).addTo(map);


/* =========================
   LAYERS
   ========================= */

const cl = L.markerClusterGroup();

const heat = L.heatLayer(
  [],
  {
    radius:22,
    blur:18
  }
);

const pl = L.layerGroup().addTo(map);

const sl = L.layerGroup().addTo(map);

const secl = L.layerGroup();


/* =========================
   MULTI SELECT HELPERS
   ========================= */

function vals(i){

  const w = document.getElementById(i + 'W');

  if(!w){
    return [];
  }

  const all = w.querySelector('.all');

  if(all && all.checked){
    return [];
  }

  return [
    ...w.querySelectorAll('.item:checked')
  ].map(x => x.value);
}


function toggle(i){

  const w = document.getElementById(i + 'W');

  if(!w){
    return;
  }

  w.classList.toggle('open');
}


function allx(i,l){

  const w = document.getElementById(i + 'W');

  if(!w){
    return;
  }

  w.querySelectorAll('.item')
    .forEach(x => x.checked = false);

  const d = document.getElementById(i + 'D');

  if(d){
    d.textContent = l;
  }
}


function item(i,l){

  const w = document.getElementById(i + 'W');

  if(!w){
    return;
  }

  const x = [
    ...w.querySelectorAll('.item:checked')
  ];

  const all = w.querySelector('.all');

  if(all){
    all.checked = !x.length;
  }

  const d = document.getElementById(i + 'D');

  if(d){
    d.textContent =
      x.length
        ? x.length + ' נבחרו'
        : l;
  }
}


/* =========================
   SELECT HELPERS
   ========================= */

function selected(i){

  const el = document.getElementById(i);

  if(!el){
    return [];
  }

  return [
    ...el.selectedOptions
  ].map(x => x.value);
}


/* =========================
   FILTERING
   ========================= */

function filtered(){

  const dm =
    document.querySelector(
      '[name=dm]:checked'
    ).value;

  const ds =
    selected('dates');

  const ms =
    selected('months');

  const keys = [
    'weekday_num',
    'hour_str',
    'city',
    'operator',
    'category',
    'sub_category',
    'sla_status',
    'sla',
    'polygon_name',
    'sub_polygon_name'
  ];

  const ids = [
    'weekdayFilter',
    'hourFilter',
    'cityFilter',
    'operatorFilter',
    'categoryFilter',
    'subCategoryFilter',
    'slaStatusFilter',
    'slaFilter',
    'polygonFilter',
    'subPolygonFilter'
  ];

  return rows.filter(r =>

    (
      dm !== 'specific' ||
      !ds.length ||
      ds.includes(r.date_str)
    )

    &&

    (
      dm !== 'monthly' ||
      !ms.length ||
      ms.includes(r.month_str)
    )

    &&

    (
      dm !== 'range' ||
      (
        (!from.value || r.date_str >= from.value)
        &&
        (!to.value || r.date_str <= to.value)
      )
    )

    &&

    keys.every((k,i) => {

      const values = vals(ids[i]);

      return (
        !values.length ||
        values.includes(String(r[k]))
      );

    })

  );

}


/* =========================
   MARKER
   ========================= */

function marker(r){

  let c;

  if(r.category.includes('אלימות')){
    c = '#dc2626';
  }
  else if(r.category.includes('סד')){
    c = '#f59e0b';
  }
  else if(r.category.includes('דיווח שווא')){
    c = '#2563eb';
  }
  else{
    c = '#16a34a';
  }

  return L.marker(
    [r.lat,r.lng],
    {
      icon:L.divIcon({
        className:'',
        html:
          `<div
             style="
               width:12px;
               height:12px;
               border-radius:50%;
               background:${c};
               border:2px solid white;
             ">
           </div>`
      })
    }
  )
  .bindTooltip(r.tooltip)
  .bindPopup(r.popup);

}


/* =========================
   RENDER EVENTS
   ========================= */

function render(){

  const a = filtered();

  cl.clearLayers();

  a.forEach(r => {

    cl.addLayer(
      marker(r)
    );

  });

  heat.setLatLngs(
    a.map(r => [
      r.lat,
      r.lng,
      1
    ])
  );

  if(view.value !== 'heat'){
    cl.addTo(map);
  }
  else{
    map.removeLayer(cl);
  }

  if(view.value !== 'cluster'){
    heat.addTo(map);
  }
  else{
    map.removeLayer(heat);
  }

  stats.innerHTML =
    `אירועים: <b>${a.length}</b> מתוך <b>${rows.length}</b>`;

}


/* =========================
   POLYGONS
   ========================= */

function polys(){

  pl.clearLayers();

  sl.clearLayers();

  if(!showPoly.checked){
    return;
  }

  mainp.forEach((p,i) => {

    p.rings.forEach(r => {

      L.polygon(
        r,
        {
          color:[
            'red',
            'blue',
            'green',
            'orange'
          ][i % 4],

          weight:4,

          fillOpacity:.08
        }
      )
      .bindTooltip(p.name)
      .addTo(pl);

    });

  });

  subp.forEach(p => {

    p.rings.forEach(r => {

      L.polygon(
        r,
        {
          color:'#7c2d12',

          dashArray:'8 4',

          fillOpacity:.02
        }
      )
      .bindTooltip(
        'תת: ' + p.name
      )
      .addTo(sl);

    });

  });

}


/* =========================
   SECURITY
   ========================= */

function renderSecurity(){

  secl.clearLayers();

  if(!showSec.checked){

    map.removeLayer(secl);

    return;
  }

  const cs =
    vals('securityCityFilter');

  const as =
    vals('securityAreaFilter');

  const hs =
    vals('hourFilter');


  security

    .filter(r =>

      (
        !cs.length ||
        cs.includes(r.city)
      )

      &&

      (
        !as.length ||
        as.includes(r.area)
      )

      &&

      (
        !hs.length ||
        hs.some(
          h =>
            +h >= +r.start_hour &&
            +h <= +r.end_hour
        )
      )

    )

    .forEach(r => {

      const im = icon

        ? `<img
             src="data:image/png;base64,${icon}"
             style="width:36px;z-index:2">`

        : '🚓';


      secl.addLayer(

        L.marker(
          [r.lat,r.lng],
          {
            icon:L.divIcon({

              className:'security',

              html:
                `<div
                   style="
                     display:flex;
                     position:relative;
                     width:50px;
                     height:50px;
                     align-items:center;
                     justify-content:center;
                   ">

                   <span class="pulse"></span>

                   ${im}

                 </div>`,

              iconSize:[
                50,
                50
              ],

              iconAnchor:[
                25,
                25
              ]

            })
          }
        )
        .bindTooltip(r.tooltip)

      );

    });


  secl.addTo(map);

}


/* =========================
   EVENTS
   ========================= */

document
  .querySelectorAll('input,select')
  .forEach(e => {

    e.addEventListener(
      'change',
      () => {

        document
          .querySelectorAll('.mode')
          .forEach(x => {

            x.classList.toggle(
              'on',
              x.id ===
                document
                  .querySelector(
                    '[name=dm]:checked'
                  )
                  .value
            );

          });


        render();

        polys();

        renderSecurity();

      }
    );

  });


/* =========================
   INITIAL RENDER
   ========================= */

render();

polys();

renderSecurity();

</script>

</body>
</html>'''


if __name__ == "__main__":
    main()
