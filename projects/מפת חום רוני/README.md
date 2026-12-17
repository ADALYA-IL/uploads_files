# מפת חום אירועים - Heat Map Events

Interactive heat map application for visualizing security events and emergency incidents with real-time filtering and layer management.

---

## 📋 Project Overview

**מפת חום רוני** (Roni Heat Map) is a Python-based application that generates an interactive web-based map displaying:
- 🚨 Security incidents and events from DATA_ALL.xlsx
- 🔒 Security hot-points (צפיפות אבטחה) from workplan.xlsx
- 📍 Clustered markers with heat layer visualization
- 🗺️ Polygon boundaries (main and sub-polygons from KMZ files)

The application automatically processes Excel data, extracts coordinates, and renders an interactive Leaflet.js map with multiple filtering options.

---

## ✨ Features

### Data Layers
| Layer | Source | Color | Description |
|-------|--------|-------|-------------|
| **Events** | DATA_ALL.xlsx (נקי sheet) | Multi-color | Security incidents with category-based coloring |
| **Security Points** | workplan.xlsx (sheet 6) | Orange + Icon | Critical security checkpoints by city/area |
| **Main Polygons** | פוליגונים 1.4.kmz | **Rainbow** (7 colors) | Primary geographic zones with bright borders |
| **Sub-Polygons** | תתי פוליגונים.kmz | **Dark Rainbow** (dashed) | Secondary geographic sub-zones (if available) |

### Visualization Modes
- **Cluster View**: Grouped markers with zoom-responsive clustering
- **Heat Map**: Density-based color gradient visualization
- **Combined View**: Both layers displayed simultaneously

### Filtering System

All filters (except date pickers) use **multi-select checkbox dropdowns** — click any filter to open a dropdown with checkboxes, select one or more values, and the map updates instantly.

#### Multi-Select Behavior
| State | Display | Effect |
|-------|---------|--------|
| "הכל" checked (default) | Shows label (e.g. "כל הערים") | No filtering — all items shown |
| 1–2 items checked | Shows item names joined by comma | Filters to selected values only |
| 3+ items checked | Shows "N נבחרו" | Filters to all selected values |
| Reset button clicked | Restores "הכל" | Clears all selections |

#### Events (אירועים)
- 📅 Date filter — specific dates, month, or range
- 📆 Weekday filter — multi-select days (שני–ראשון)
- ⏰ Hour filter — multi-select hours (00–23)
- 🏙️ City filter — multi-select cities
- 👔 Operator/Company filter — multi-select operators
- 🏷️ Category & Sub-category filters — multi-select
- 📊 SLA status filter — multi-select
- 🗺️ Polygon & Sub-polygon filters — multi-select

#### Security Points (נקודות אבטחה)
- 🏙️ City filter — multi-select cities
- 📍 Area/District filter — multi-select areas
- ⏰ Time-based filtering — synced with event hour filter (multi-select)

---

## 📁 Project Structure

```
מפת חום רוני/
├── make_html_map.py              # Main script - generates HTML map
├── DATA_ALL.xlsx                 # Event data (140+ incidents)
├── workplan.xlsx                 # Security points data (142 checkpoints)
├── securityicon.png              # Security layer icon (shield)
├── פוליגונים 1.4.kmz             # Main polygon boundaries
├── תתי פוליגונים.kmz             # Sub-polygon boundaries
├── interactive_map.html          # Generated output (2.4 MB)
├── README.md                      # This file
└── BACKUP/                        # Previous versions
```

---

## 🚀 Quick Start

### Prerequisites
```bash
# Python 3.8+
python --version

# Required packages (install via pip)
pip install pandas openpyxl
```

### Generate Map
```bash
cd "C:\Users\avishayaknin\Desktop\פרויקטים\מפת חום רוני"
python make_html_map.py
```

Output: `interactive_map.html` (open in any web browser)

---

## ⚙️ Configuration

### File Paths (make_html_map.py, lines 11-16)
```python
WORKBOOK = Path("DATA_ALL.xlsx")           # Main events file
SECURITY_WORKBOOK = Path("workplan.xlsx")  # Security points file
MAIN_KMZ_FILE = Path("פוליגונים 1.4.kmz")  # Main polygons
SUB_KMZ_FILE = Path("תתי פוליגונים.kmz")   # Sub-polygons
OUTPUT = Path("interactive_map.html")      # Generated file
SHEET = "נקי"                               # Events sheet name
SECURITY_ICON_FILE = Path("securityicon.png") # Layer icon
```

### Data Column Mapping

#### DATA_ALL.xlsx (נקי sheet)
| Column | Field | Type | Example |
|--------|-------|------|---------|
| Lat, Lng | Coordinates | float | 31.2434, 34.7788 |
| תאריך | Date | date | 2024-01-15 |
| שעת קבלת האירוע | Time | time | 14:30 |
| עיר | City | text | ירושלים |
| כתובת | Address | text | רחוב הרצל 1 |
| סיווג האירוע | Category | text | אלימות, דיווח שווא |
| תת אירוע | Sub-category | text | Varies |
| חברה/מפעיל | Operator | text | שירותי הלו"ד |
| SLA | SLA Status | text | ירוק/אדום |

#### workplan.xlsx (Sheet 6 - תוכנית)
| Column | Field | Type | Example |
|--------|-------|------|---------|
| Lat, Lng | Coordinates | float | 31.2434, 34.7788 |
| Col 2 | Start Time | time | 07:00:00 |
| Col 3 | End Time | time | 10:00:00 |
| Col 4 | City | text | גבעת זאב |
| Col 5 | Area/District | text | קו ריאל |

---

## 🎨 Design & Color Scheme

### Event Markers (Category-based)
```javascript
// Color coding by incident type
Red (#dc2626)       → אלימות (Violence)
Orange (#f59e0b)    → סד (SDA)
Blue (#2563eb)      → דיווח שווא (False Report)
Green (#16a34a)     → Other incidents
```

### Polygon Styling
```javascript
Main Polygons:
  - 7 Bright colors (Red, Blue, Green, Orange, Purple, Cyan, Pink)
  - Solid border (weight: 4)
  - Fill opacity: 10% for visibility
  - Tooltip with polygon name on hover

Sub-Polygons (Dashed lines):
  - 7 Dark colors (Dark Red, Brown, etc.)
  - Dashed border (pattern: 8px dash, 4px gap)
  - Weight: 3 pixels
  - Fill opacity: 8% for subtle visibility
  - Tooltip with "תת: [name]" on hover
```

### Security Points
```javascript
Icon: Shield PNG (securityicon.png)
Fallback: Orange circle (#ff6b35) with white border
Size: 24x24 pixels
```

### UI Panel (Right-side Control)
```css
Background: White with 96% opacity
Width: 320px (responsive)
Shadow: 0 8px 24px rgba(0,0,0,0.18)
Direction: RTL (Hebrew support)
Border-top: 2px separator (#ddd) above security section
```

---

## 📊 Data Processing Pipeline

```
1. Load DATA_ALL.xlsx (נקי sheet)
   ↓
2. Extract coordinates (Lat/Lng)
   ↓
3. Parse dates & times
   ↓
4. Map KMZ polygons to points (point-in-polygon test)
   ↓
5. Load workplan.xlsx (sheet 6)
   ↓
6. Parse security points (city, area, hours)
   ↓
7. Load security icon as base64
   ↓
8. Generate JavaScript data objects
   ↓
9. Generate HTML with embedded data & filters
   ↓
10. Output: interactive_map.html (2.4 MB)
```

---

## 🔧 Troubleshooting

### Issue: Map doesn't load
**Solution**: Check browser console (F12) for JavaScript errors

### Issue: Polygons not visible
**Solution**: 
1. Check "הצג פוליגונים" (show polygons) checkbox in UI
2. Zoom in to zoom level 6 or higher (polygons hidden at lower zoom)
3. Look for **bright colored borders** - each polygon has unique color
4. Hover over borders to see polygon name tooltips
5. Sub-polygons appear as **dashed lines** in darker shades

### Issue: Sub-polygons completely missing
**Solution**: The תתי פוליגונים.kmz file may be corrupted. Check console for warning message.
- Main polygons will still display normally
- Consider replacing the corrupted KMZ file with a valid version

### Issue: Security points not visible
**Solution**: 
1. Check security checkbox in "🔒 נקודות אבטחה" section
2. Verify city/area filters are not too restrictive
3. Ensure workplan.xlsx sheet 6 has Lat/Lng columns

### Issue: Empty filter dropdowns
**Solution**:
1. Verify data exists in Excel sheets
2. Check columns contain no empty/null values
3. Run `python make_html_map.py` again to regenerate

### Issue: Performance slow with 140+ points
**Solution**:
1. Use cluster view instead of heat map
2. Filter by date to reduce visible points
3. Zoom in to focus on area of interest

---

## 🔐 Security Layer Implementation

### Feature: Time-based Security Filtering
The security layer integrates with the event hour filter:

```javascript
// Security points filter by event hour
if (eventHourValue !== 'all') {
  const hour = parseInt(eventHourValue);
  const startHour = parseInt(row.start_hour);
  const endHour = parseInt(row.end_hour);
  timeOk = hour >= startHour && hour <= endHour;
}
```

### Feature: Custom Icon Display
```javascript
// Shows PNG icon if available, falls back to orange circle
if (securityIconB64) {
  iconHtml = '<img src="data:image/png;base64,' + securityIconB64 + '" ... />';
} else {
  iconHtml = '<div style="background:#ff6b35;..." />';
}
```

---

## 📈 Statistics & Metrics

Current dataset:
- **Events**: 142 records (DATA_ALL.xlsx)
- **Security Points**: 142 checkpoints (workplan.xlsx)
- **Polygons**: 18 main + 8 sub-zones
- **Date Range**: 2024
- **Cities Covered**: Multiple (Jerusalem area)
- **Output Size**: ~2.4 MB (HTML with embedded data)

---

## 🗺️ Map Interface Guide

### Top-Right Panel Controls
1. **מפת אירועים** (Events Map) - Main section
   - Date, Hour, City, Operator filters
   - Category, Sub-category, SLA filters
   - Polygon filters
   - View mode selector (Cluster/Heat/Both)
   - Polygon visibility toggle

2. **🔒 נקודות אבטחה** (Security Points) - Separate section
   - Enable/disable security layer
   - City filter
   - Area/District filter
   - *Automatically syncs with event hour filter*

3. **Action Buttons**
   - 🔄 Reset View: Clears all filters, resets map center
   - Status bar: Shows data loading status
   - Stats bar: Displays count of visible events

### Map Features
- **Zoom Controls**: Top-left corner
- **Layer Toggle**: Click markers for details
- **Tooltips**: Hover for event/security info
- **Popups**: Click markers for full details
- **Pan**: Click and drag to move
- **Scroll**: Zoom in/out

---

## 🔄 Update & Maintenance

### To regenerate map after data changes:
```bash
python make_html_map.py
```

The script will:
- ✅ Re-read all Excel files
- ✅ Recalculate all filters
- ✅ Re-encode security icon
- ✅ Regenerate HTML with fresh data
- ✅ Preserve all functionality

### Version Control
- Keep backups in `BACKUP/` folder
- Document changes in commit messages
- Archive previous HTML versions

---

## 📝 Code Structure

### Main Sections (make_html_map.py)

| Line Range | Section | Purpose |
|------------|---------|---------|
| 1-20 | Imports & Config | Setup paths and constants |
| 21-50 | Text Processing | clean_text(), load_icon_base64() |
| 51-150 | KMZ Parsing | extract_kml_text(), parse_kmz_polygons() |
| 151-200 | Geometry Utils | point_in_ring(), point_in_polygon() |
| 201-250 | HTML Building | tooltip_html(), popup_html() |
| 251-300 | Data Loading | Load DATA_ALL.xlsx + workplan.xlsx |
| 301-350 | Filter Options | Generate dropdown options for UI |
| 351-700 | HTML Template | Complete HTML/CSS/JS output |

### Key JavaScript Functions
- `filteredData()` - Filter events by all criteria (multi-value arrays)
- `filteredSecurityData()` - Filter security points with hour sync
- `renderLayers()` - Render event clusters/heat
- `renderSecurityLayer()` - Render security points with icon
- `renderPolygons()` - Draw polygon boundaries
- `msToggle(id)` - Open/close a multi-select dropdown
- `msGetValues(id)` - Get array of checked values (empty = all)
- `msUpdateDisplay(id, allLabel)` - Refresh the dropdown toggle label
- `msHandleAllClick(id, allLabel)` - Handle "הכל" checkbox click
- `msHandleItemClick(id, allLabel)` - Handle individual item checkbox click
- `msReset(id, allLabel)` - Reset a dropdown to "הכל"

---

## ☑️ Multi-Select Checkbox Dropdowns

All filter dropdowns (except date pickers) use a custom checkbox dropdown component.

### How It Works

```
Click dropdown toggle
       ↓
Dropdown opens, shows list of checkboxes
       ↓
"הכל" (all) checkbox is checked by default
       ↓
User checks specific items → "הכל" unchecks automatically
       ↓
Map re-renders instantly with selected values
       ↓
Display label updates to reflect selection
```

### Python Generation (`make_html_map.py`)

Helper functions generate the HTML at build time:

```python
def _ms_item(value, label, filter_id, all_label, onchange_js):
    # generates one <label class="ms-item"><input type="checkbox" .../></label>

def _ms_wrap(filter_id, all_label, items_html, onchange_js):
    # generates the full dropdown:
    # <div class="ms-wrap" id="cityFilter-wrap">
    #   <div class="ms-toggle">...display label + arrow...</div>
    #   <div class="ms-dropdown">
    #     <label><input type="checkbox" class="ms-cb-all" /></label>  ← "הכל"
    #     <label><input type="checkbox" class="ms-cb" value="..." /></label>
    #     ...
    #   </div>
    # </div>
```

### JavaScript API

| Function | Arguments | Description |
|----------|-----------|-------------|
| `msToggle(id)` | `id` — filter name (e.g. `"cityFilter"`) | Toggles the dropdown open/closed |
| `msGetValues(id)` | `id` | Returns `[]` if "הכל" is selected, else array of checked values |
| `msUpdateDisplay(id, allLabel)` | `id`, `allLabel` — default label text | Updates the toggle button text |
| `msHandleAllClick(id, allLabel)` | `id`, `allLabel` | Called when "הכל" is clicked — unchecks all items |
| `msHandleItemClick(id, allLabel)` | `id`, `allLabel` | Called when any item is clicked — manages "הכל" state |
| `msReset(id, allLabel)` | `id`, `allLabel` | Resets to "הכל" (used by reset button) |

### Display Label Logic

| Checked items | Label shown |
|---------------|-------------|
| "הכל" or nothing | Default label (e.g. `כל הערים`) |
| 1 item | Item name (e.g. `ירושלים`) |
| 2 items | Both names (e.g. `ירושלים, תל אביב`) |
| 3+ items | Count (e.g. `4 נבחרו`) |

### CSS Classes

| Class | Element | Purpose |
|-------|---------|---------|
| `.ms-wrap` | Outer container `<div>` | Positioning context for dropdown |
| `.ms-wrap.open` | When dropdown is visible | Rotates arrow, shows `.ms-dropdown` |
| `.ms-toggle` | Clickable button row | Displays current selection + arrow |
| `.ms-display` | Text span inside toggle | Shows selection label (truncated) |
| `.ms-arrow` | Arrow span `▼` | Rotates 180° when open |
| `.ms-dropdown` | Dropdown list `<div>` | Scrollable list of checkboxes (max 220px) |
| `.ms-item` | Each `<label>` row | Flex row: checkbox + option text |
| `.ms-cb` | Checkbox `<input>` | Individual option checkbox |
| `.ms-cb-all` | "הכל" checkbox | Master select-all checkbox |

---

## 🎯 Future Enhancements

- [ ] Real-time data updates (WebSocket)
- [ ] Export filtered data to CSV
- [ ] Custom date range picker
- [ ] Heatmap intensity slider
- [ ] GeoJSON support
- [ ] Dark mode theme
- [ ] Mobile responsive improvements
- [ ] Search by incident ID
- [ ] Custom polygon upload

---

## 📞 Support

**For issues or questions:**
1. Check Troubleshooting section above
2. Verify file paths in make_html_map.py
3. Ensure all dependencies installed: `pip install pandas openpyxl`
4. Check browser console for JavaScript errors (F12)
5. Review Excel data for missing/invalid values

---

## 📄 License & Attribution

- **Leaflet.js**: Open Street Map tiles
- **Python Libraries**: pandas, openpyxl
- **Icon**: Shield icon (securityicon.png)

---

**Last Updated**: 2026-08-17  
**Version**: 1.0  
**Status**: ✅ Production Ready
