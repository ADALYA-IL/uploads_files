import base64, html, json, re, zipfile
from pathlib import Path
import pandas as pd

WORKBOOK=Path('DATA_ALL.xlsx'); SECURITY_WORKBOOK=Path('workplan.xlsx')
MAIN_KMZ_FILE=Path('פוליגונים 1.4.kmz'); SUB_KMZ_FILE=Path('תתי פוליגונים.kmz')
SECURITY_ICON_FILE=Path('securityicon.png'); OUTPUT=Path('interactive_map.html')
SHEET='נקי'; SECURITY_SHEET='תוכנית'

def clean(v): return '' if pd.isna(v) else str(v).strip()
def esc(v): return html.escape(clean(v)).replace('\n','<br>')
def date(v):
    try: return pd.to_datetime(v,dayfirst=True).strftime('%Y-%m-%d') if not pd.isna(v) else None
    except: return None
def hour(v):
    if pd.isna(v): return None
    if hasattr(v,'hour'): return f'{v.hour:02d}'
    m=re.search(r'(^|\D)([01]?\d|2[0-3])\s*:',str(v))
    if m:return f'{int(m.group(2)):02d}'
    try:
        n=float(v)
        return f'{int(n*24)%24:02d}' if 0<=n<1 else f'{pd.to_datetime(v).hour:02d}'
    except:return None
def kml_text(p):
    if not p.exists(): return None
    if p.suffix.lower()=='.kml': return p.read_text(encoding='utf-8',errors='replace')
    try:
        with zipfile.ZipFile(p) as z:
            names=[n for n in z.namelist() if n.lower().endswith('.kml')]
            if not names:return None
            n=next((n for n in names if Path(n).name.lower()=='doc.kml'),names[0])
            return z.read(n).decode('utf-8',errors='replace')
    except Exception as e: print(f'Warning reading {p}: {e}'); return None
def polygons(p):
    text=kml_text(p)
    if not text:return []
    out=[]
    for b in re.findall(r'<Placemark\b.*?</Placemark>',text,re.S|re.I):
        m=re.search(r'<name>(.*?)</name>',b,re.S|re.I); name=html.unescape(re.sub(r'\s+',' ',m.group(1)).strip()) if m else 'Unnamed'
        rings=[]
        for c in re.findall(r'<coordinates>(.*?)</coordinates>',b,re.S|re.I):
            ring=[]
            for t in re.split(r'\s+',c.strip()):
                q=t.split(',')
                try:
                    if len(q)>=2:ring.append([float(q[1]),float(q[0])])
                except:pass
            if len(ring)>=3:rings.append(ring)
        if rings:out.append({'name':name,'rings':rings})
    return out
def inring(lat,lon,r):
    inside=False;j=len(r)-1
    for i in range(len(r)):
        yi,xi=r[i];yj,xj=r[j]
        if ((xi>lon)!=(xj>lon)) and lat<(yj-yi)*(lon-xi)/((xj-xi) or 1e-12)+yi:inside=not inside
        j=i
    return inside
def inpoly(lat,lon,r): return bool(r) and inring(lat,lon,r[0]) and not any(inring(lat,lon,h) for h in r[1:])
def tip(row):
    f=[('אירוע',row.get('מס אירוע')),('תאריך',row.get('date_str')),('שעה',f"{row.get('hour_str')}:00"),('עיר',row.get('עיר')),('כתובת',row.get('כתובת')),('סיווג',row.get('סיווג האירוע')),('תת אירוע',row.get('תת אירוע'))]
    return '<br>'.join(f'{k}: {esc(v)}' for k,v in f)
def pop(row):
    f=[('תאריך',row.get('תאריך')),('שעה',row.get('שעת קבלת האירוע')),('עיר',row.get('עיר')),('כתובת',row.get('כתובת')),('קו',row.get('קו אוטובוס')),('מפעיל',row.get('חברה/ מפעיל')),('סיווג',row.get('סיווג האירוע')),('תת אירוע',row.get('תת אירוע')),('תיאור',row.get('תיאור מלא של האירוע'))]
    return f"<div dir='rtl'><b>אירוע {esc(row.get('מס אירוע'))}</b><br>"+'<br>'.join(f'<b>{k}:</b> {esc(v)}' for k,v in f)+'</div>'
def load_events(mp,sp):
    d=pd.read_excel(WORKBOOK,sheet_name=SHEET,engine='openpyxl').rename(columns={'Lat':'lat','Lng':'lng'})
    for c in ['lat','lng','תאריך','שעת קבלת האירוע']:
        if c not in d: raise KeyError(f'Missing required column: {c}')
    d['lat']=pd.to_numeric(d.lat,errors='coerce');d['lng']=pd.to_numeric(d.lng,errors='coerce')
    d=d.dropna(subset=['lat','lng']);d=d[d.lat.between(-90,90)&d.lng.between(-180,180)].copy()
    d['date_str']=d['תאריך'].map(date);d['hour_str']=d['שעת קבלת האירוע'].map(hour);d=d.dropna(subset=['date_str','hour_str']).copy()
    d['weekday_num']=pd.to_datetime(d.date_str).dt.dayofweek
    out=[]
    for _,r in d.iterrows():
        la,lo=float(r.lat),float(r.lng)
        out.append({'event_id':clean(r.get('מס אירוע')),'lat':la,'lng':lo,'date_str':r.date_str,'weekday_num':int(r.weekday_num),'hour_str':r.hour_str,'tooltip':tip(r),'popup':pop(r),'category':clean(r.get('סיווג האירוע')),'city':clean(r.get('עיר')),'sub_category':clean(r.get('תת אירוע')),'operator':clean(r.get('חברה/ מפעיל')),'sla':clean(r.get('SLA')),'sla_status':clean(r.get('עמידה בsla')),'polygon_name':next((p['name'] for p in mp if inpoly(la,lo,p['rings'])),''),'sub_polygon_name':next((p['name'] for p in sp if inpoly(la,lo,p['rings'])), '')})
    return d,out
def load_security():
    if not SECURITY_WORKBOOK.exists():return []
    try:
        d=pd.read_excel(SECURITY_WORKBOOK,sheet_name=SECURITY_SHEET,engine='openpyxl').rename(columns={'Lat':'lat','Lng':'lng'})
        norm={str(c).strip().lower():c for c in d.columns}
        col=lambda names,idx:next((norm[n.lower()] for n in names if n.lower() in norm),d.columns[idx] if idx<len(d.columns) else None)
        sc=col(['שעת התחלה','התחלה','start_time','start'],2);ec=col(['שעת סיום','סיום','end_time','end'],3);cc=col(['עיר','city'],4);ac=col(['אזור','איזור','area','רוכבים'],5)
        d['lat']=pd.to_numeric(d.lat,errors='coerce');d['lng']=pd.to_numeric(d.lng,errors='coerce');d=d.dropna(subset=['lat','lng'])
        out=[]
        for _,r in d.iterrows():
            sh,eh=hour(r.get(sc)),hour(r.get(ec))
            if sh is None or eh is None:continue
            city=clean(r.get(cc)) or 'לא ידוע';area=clean(r.get(ac)) or 'לא ידוע'
            out.append({'lat':float(r.lat),'lng':float(r.lng),'start_hour':sh,'end_hour':eh,'city':city,'area':area,'tooltip':f'🚔 אבטחה<br>עיר: {esc(city)}<br>אזור: {esc(area)}<br>שעות: {sh}:00-{eh}:00'})
        return out
    except Exception as e: print(f'Warning security: {e}');return []
def opts(vals): return ''.join(f'<option value="{html.escape(v,quote=True)}">{html.escape(v)}</option>' for v in sorted({str(x) for x in vals if str(x).strip()}))
def build(d,rows,sec,mp,sp):
    lat,lon=float(d.lat.mean()),float(d.lng.mean())
    defs=[('hour','שעה',[f'{i:02d}' for i in range(24)],'hour_str'),('weekday','יום',['0','1','2','3','4','5','6'],'weekday_num'),('city','עיר',[r['city'] for r in rows],'city'),('operator','מפעיל',[r['operator'] for r in rows],'operator'),('category','סיווג',[r['category'] for r in rows],'category'),('sub_category','תת סיווג',[r['sub_category'] for r in rows],'sub_category'),('sla_status','עמידה ב-SLA',[r['sla_status'] for r in rows],'sla_status'),('sla','SLA',[r['sla'] for r in rows],'sla'),('polygon_name','פוליגון',[r['polygon_name'] for r in rows],'polygon_name'),('sub_polygon_name','תת פוליגון',[r['sub_polygon_name'] for r in rows],'sub_polygon_name')]
    labels={'0':'שני','1':'שלישי','2':'רביעי','3':'חמישי','4':'שישי','5':'שבת','6':'ראשון'};filters=''
    for i,l,v,_ in defs:
        o=''.join(f'<option value="{html.escape(x,quote=True)}">{html.escape(labels.get(x,x+":00" if i=="hour" else x))}</option>' for x in sorted({str(y) for y in v if str(y).strip()}));filters+=f'<label>{l}</label><select id="{i}Filter" multiple>{o}</select>'
    icon=base64.b64encode(SECURITY_ICON_FILE.read_bytes()).decode() if SECURITY_ICON_FILE.exists() else None
    return f'''<!doctype html><html lang="he" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>מפת אירועים</title><link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.css"><link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/leaflet.markercluster@1.5.3/dist/MarkerCluster.css"><link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/leaflet.markercluster@1.5.3/dist/MarkerCluster.Default.css"><style>html,body,#map{{height:100%;margin:0}}body{{font-family:Arial}}.panel{{position:absolute;right:12px;top:12px;z-index:1000;width:340px;max-height:94vh;overflow:auto;background:#fffffff2;padding:14px;border-radius:14px;box-shadow:0 8px 25px #0003}}.section{{padding:10px;margin-top:10px;border:1px solid #ddd;border-radius:10px}}label{{display:block;font-size:12px;margin-top:7px}}select,input,button{{width:100%;box-sizing:border-box;padding:7px}}select[multiple]{{height:72px}}button{{margin-top:10px;background:#111827;color:white}}.security-marker{{background:none;border:0}}</style></head><body><div id="map"></div><div class="panel"><h3>מפת אירועים</h3><div class="section"><label>מתאריך</label><input id="dateFrom" type="date"><label>עד תאריך</label><input id="dateTo" type="date"></div><div class="section">{filters}<label>תצוגה</label><select id="layerMode"><option value="cluster">נקודות</option><option value="heat">חום</option><option value="both" selected>שניהם</option></select><label><input id="showPolygons" type="checkbox" checked style="width:auto"> פוליגונים</label></div><div class="section"><label><input id="showSecurity" type="checkbox" style="width:auto"> אבטחה</label><label>עיר אבטחה</label><select id="securityCityFilter" multiple>{opts(x['city'] for x in sec)}</select><label>אזור</label><select id="securityAreaFilter" multiple>{opts(x['area'] for x in sec)}</select></div><button id="reset">איפוס</button><div id="status"></div><div id="stats"></div></div><script src="https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.js"></script><script src="https://cdn.jsdelivr.net/npm/leaflet.markercluster@1.5.3/dist/leaflet.markercluster.js"></script><script src="https://cdn.jsdelivr.net/npm/leaflet.heat@0.2.0/dist/leaflet-heat.js"></script><script>
const data={json.dumps(rows,ensure_ascii=False)},security={json.dumps(sec,ensure_ascii=False)},mainPolygons={json.dumps(mp,ensure_ascii=False)},subPolygons={json.dumps(sp,ensure_ascii=False)},fields={json.dumps({x[0]:x[3] for x in defs},ensure_ascii=False)},securityIcon={json.dumps(icon)};const map=L.map('map').setView([{lat},{lon}],8),status=document.getElementById('status');const base=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{{z}}/{{y}}/{{x}}',{{maxZoom:19,attribution:'Tiles &copy; Esri'}}).addTo(map);base.on('load',()=>status.textContent='המפה נטענה');base.on('tileerror',()=>status.textContent='שגיאה במפת רקע: בדוק אינטרנט או חסימת רשת');const clusters=L.markerClusterGroup(),heat=L.heatLayer([],{{radius:22,blur:18}}),poly=L.layerGroup().addTo(map),securityLayer=L.layerGroup();const selected=id=>Array.from(document.getElementById(id).selectedOptions).map(x=>x.value);function color(r){{let v=r.category||'';return v.includes('אלימות')?'#dc2626':v.includes('סד')?'#f59e0b':v.includes('דיווח שווא')?'#2563eb':'#16a34a'}}function marker(r){{let icon=L.divIcon({{className:'',html:`<div style="width:12px;height:12px;border-radius:50%;background:${{color(r)}};border:2px solid white"></div>`,iconSize:[16,16]}});return L.marker([r.lat,r.lng],{{icon}}).bindTooltip(r.tooltip).bindPopup(r.popup)}}function filtered(){{let a=document.getElementById('dateFrom').value,b=document.getElementById('dateTo').value;return data.filter(r=>(!a||r.date_str>=a)&&(!b||r.date_str<=b)&&Object.entries(fields).every(([i,f])=>{{let v=selected(i+'Filter');return !v.length||v.includes(String(r[f]))}}))}}function events(){{let mode=document.getElementById('layerMode').value,x=filtered();clusters.clearLayers();heat.setLatLngs([]);if(mode!='heat')x.forEach(r=>clusters.addLayer(marker(r)));if(mode!='cluster')heat.setLatLngs(x.map(r=>[r.lat,r.lng,1]));mode!='heat'?map.addLayer(clusters):map.removeLayer(clusters);mode!='cluster'?map.addLayer(heat):map.removeLayer(heat);document.getElementById('stats').innerHTML=`אירועים: <b>${{x.length}}</b> מתוך <b>${{data.length}}</b>`}}function polygons(){{poly.clearLayers();if(!document.getElementById('showPolygons').checked)return;mainPolygons.forEach((p,i)=>p.rings.forEach(r=>L.polygon(r,{{color:['#dc2626','#2563eb','#059669','#f59e0b','#7c3aed'][i%5],weight:4,fillOpacity:.08}}).bindTooltip(p.name).addTo(poly)));subPolygons.forEach(p=>p.rings.forEach(r=>L.polygon(r,{{color:'#7e22ce',dashArray:'8 4',fillOpacity:.03}}).bindTooltip('תת: '+p.name).addTo(poly)))}}function hr(h,s,e){{h=+h;s=+s;e=+e;return s<=e?h>=s&&h<=e:h>=s||h<=e}}function securityRender(){{securityLayer.clearLayers();if(!document.getElementById('showSecurity').checked){{map.removeLayer(securityLayer);return}}let c=selected('securityCityFilter'),a=selected('securityAreaFilter'),h=selected('hourFilter');security.filter(r=>(!c.length||c.includes(r.city))&&(!a.length||a.includes(r.area))&&(!h.length||h.some(x=>hr(x,r.start_hour,r.end_hour)))).forEach(r=>{{let body=securityIcon?`<img src="data:image/png;base64,${{securityIcon}}" style="width:36px">`:'🚔',icon=L.divIcon({{className:'security-marker',html:body,iconSize:[40,40]}});securityLayer.addLayer(L.marker([r.lat,r.lng],{{icon}}).bindTooltip(r.tooltip))}});map.addLayer(securityLayer)}}function render(){{events();polygons();securityRender()}}document.querySelectorAll('select,input').forEach(e=>e.addEventListener('change',render));document.getElementById('reset').onclick=()=>{{document.querySelectorAll('select[multiple] option').forEach(o=>o.selected=false);dateFrom.value='';dateTo.value='';layerMode.value='both';showPolygons.checked=true;showSecurity.checked=false;map.setView([{lat},{lon}],8);render()}};render();</script></body></html>'''
def main():
    if not WORKBOOK.exists():raise FileNotFoundError(WORKBOOK.resolve())
    mp,sp=polygons(MAIN_KMZ_FILE),polygons(SUB_KMZ_FILE);d,rows=load_events(mp,sp)
    if not rows:raise ValueError('No valid events')
    sec=load_security();OUTPUT.write_text(build(d,rows,sec,mp,sp),encoding='utf-8')
    print(f'Wrote: {OUTPUT.resolve()}\nEvents: {len(rows):,}\nSecurity: {len(sec):,}\nDirect HTML: yes; local port: none')
if __name__=='__main__':main()
