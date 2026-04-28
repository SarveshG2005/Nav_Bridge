import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import time
import pandas as pd
from datetime import datetime, timedelta

from ship_simulator import ShipSimulator
from data_fetch import get_weather
from data_processing import process_data, calculate_weather_score, haversine_distance
from ai_logic import recommend_action, generate_ai_insight
from fuel_model import FuelModel, VesselType
from voyage_history import VoyageHistory, VoyageRecord
from cargo_model import CargoModel, CargoType
from maintenance import MaintenanceTracker, CrewMember, WatchSystem
from piracy_zones import get_risk_zones, check_route_through_zones, build_zone_map_traces
from alert_system import AlertSystem, AlertLevel, AlertRule, build_email_config_from_env
from pdf_report import generate_voyage_report
import searoute as sr

# ── Page config ───────────────────────────────────────────────────────
st.set_page_config(
    page_title="NavBridge — Maritime AI",
    page_icon="🚢",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Syne:wght@500;600;700;800&family=DM+Sans:wght@300;400;500&display=swap');

/* ── Root variables ── */
:root {
  --navy:     #0A0E1A;
  --navy2:    #0F1525;
  --navy3:    #141D2E;
  --navy4:    #1A2540;
  --blue:     #3B82F6;
  --blue-dim: rgba(59,130,246,0.12);
  --blue-glow:rgba(59,130,246,0.25);
  --green:    #22C55E;
  --amber:    #F59E0B;
  --red:      #EF4444;
  --purple:   #A78BFA;
  --border:   rgba(255,255,255,0.07);
  --border2:  rgba(255,255,255,0.12);
  --text1:    #E8EDF5;
  --text2:    #8B95A8;
  --text3:    #4A5568;
  --mono:     'DM Mono', monospace;
  --sans:     'DM Sans', sans-serif;
  --display:  'Syne', sans-serif;
}

/* ── Global app shell ── */
html, body, .stApp {
  background: var(--navy) !important;
  font-family: var(--sans) !important;
  color: var(--text1) !important;
}

/* ── Hide default Streamlit chrome ── */
#MainMenu, footer, .stDeployButton { display: none !important; }
header[data-testid="stHeader"] { background: transparent !important; }

/* ── Sidebar ── */
[data-testid="stSidebar"] {
  background: var(--navy2) !important;
  border-right: 1px solid var(--border) !important;
}
[data-testid="stSidebar"] > div { padding-top: 0 !important; }

/* ── Main content padding ── */
.main .block-container {
  padding: 1rem 1.5rem !important;
  max-width: 100% !important;
}

/* ── Typography ── */
h1, h2, h3 { font-family: var(--display) !important; }
code, .stCodeBlock { font-family: var(--mono) !important; }

/* ── Sidebar header ── */
.sidebar-brand {
  display: flex; align-items: center; gap: 10px;
  padding: 18px 16px 14px;
  border-bottom: 1px solid var(--border);
  margin-bottom: 8px;
}
.sidebar-brand-icon { font-size: 22px; }
.sidebar-brand-name {
  font-family: var(--display); font-size: 17px; font-weight: 700;
  color: var(--text1); letter-spacing: -0.02em;
}
.sidebar-brand-sub {
  font-family: var(--mono); font-size: 9px; color: var(--text3);
  text-transform: uppercase; letter-spacing: 0.12em;
}

/* ── Sidebar section labels ── */
.sidebar-section {
  font-family: var(--mono); font-size: 9px; font-weight: 500;
  text-transform: uppercase; letter-spacing: 0.14em;
  color: var(--text3); padding: 14px 16px 6px;
}

/* ── Page header ── */
.page-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 14px 0 16px; border-bottom: 1px solid var(--border);
  margin-bottom: 18px;
}
.page-header-left { display: flex; align-items: center; gap: 14px; }
.page-header-title {
  font-family: var(--display); font-size: 20px; font-weight: 700;
  color: var(--text1); letter-spacing: -0.02em;
}
.page-header-route {
  font-family: var(--mono); font-size: 11px; color: var(--text2);
  background: var(--navy3); border: 1px solid var(--border);
  padding: 4px 10px; border-radius: 20px;
}
.page-header-badge {
  font-family: var(--mono); font-size: 9px; font-weight: 500;
  text-transform: uppercase; letter-spacing: 0.1em;
  color: var(--green); background: rgba(34,197,94,0.1);
  border: 1px solid rgba(34,197,94,0.2);
  padding: 3px 8px; border-radius: 4px;
  display: flex; align-items: center; gap: 5px;
}
.status-dot-live {
  width: 6px; height: 6px; border-radius: 50%;
  background: var(--green);
  box-shadow: 0 0 6px var(--green);
  display: inline-block;
  animation: pulse 2s ease-in-out infinite;
}
@keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.4} }

/* ── Metric cards ── */
.metric-row { display: flex; gap: 10px; margin-bottom: 10px; }
.metric-card {
  flex: 1; background: var(--navy3); border: 1px solid var(--border);
  border-radius: 10px; padding: 14px 16px; min-width: 0;
  transition: border-color 0.2s ease;
}
.metric-card:hover { border-color: var(--border2); }
.metric-card-value {
  font-family: var(--mono); font-size: 22px; font-weight: 500;
  color: var(--text1); letter-spacing: -0.03em; margin-bottom: 4px;
}
.metric-card-value.blue  { color: var(--blue); }
.metric-card-value.green { color: var(--green); }
.metric-card-value.amber { color: var(--amber); }
.metric-card-value.red   { color: var(--red); }
.metric-card-label {
  font-family: var(--mono); font-size: 9px; text-transform: uppercase;
  letter-spacing: 0.12em; color: var(--text3);
}
.metric-card-delta {
  font-family: var(--mono); font-size: 10px; margin-top: 2px;
}
.metric-card-delta.neg { color: var(--red); }
.metric-card-delta.pos { color: var(--green); }

/* ── Section card ── */
.section-card {
  background: var(--navy3); border: 1px solid var(--border);
  border-radius: 12px; padding: 18px 20px; margin-bottom: 14px;
}
.section-card-header {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 14px;
}
.section-card-title {
  font-family: var(--display); font-size: 12px; font-weight: 600;
  text-transform: uppercase; letter-spacing: 0.08em; color: var(--text2);
}
.section-card-badge {
  font-family: var(--mono); font-size: 9px; font-weight: 500;
  text-transform: uppercase; letter-spacing: 0.1em;
  color: var(--blue); background: var(--blue-dim);
  border: 1px solid rgba(59,130,246,0.2);
  padding: 2px 7px; border-radius: 4px;
}

/* ── Recommendation pill ── */
.rec-pill {
  display: inline-flex; align-items: center; gap: 8px;
  padding: 10px 16px; border-radius: 8px;
  font-family: var(--display); font-size: 13px; font-weight: 600;
  margin-bottom: 10px; width: 100%;
}
.rec-pill.green  { background: rgba(34,197,94,0.1);  border: 1px solid rgba(34,197,94,0.25);  color: var(--green); }
.rec-pill.amber  { background: rgba(245,158,11,0.1); border: 1px solid rgba(245,158,11,0.25); color: var(--amber); }
.rec-pill.red    { background: rgba(239,68,68,0.1);  border: 1px solid rgba(239,68,68,0.25);  color: var(--red); }

/* ── ETA block ── */
.eta-block {
  background: linear-gradient(135deg, var(--navy4), var(--navy3));
  border: 1px solid var(--border2); border-radius: 10px;
  padding: 16px 18px; margin: 10px 0;
}
.eta-block-label {
  font-family: var(--mono); font-size: 9px; text-transform: uppercase;
  letter-spacing: 0.14em; color: var(--text3); margin-bottom: 6px;
}
.eta-block-value {
  font-family: var(--mono); font-size: 28px; font-weight: 500;
  color: var(--text1); letter-spacing: -0.04em;
}
.eta-block-date {
  font-family: var(--mono); font-size: 11px; color: var(--text2); margin-top: 4px;
}

/* ── Port stop chip ── */
.stop-chip {
  display: flex; align-items: center; gap: 8px;
  background: var(--navy4); border: 1px solid var(--border);
  border-radius: 7px; padding: 8px 12px; margin-bottom: 6px;
}
.stop-chip-num {
  font-family: var(--mono); font-size: 10px; color: var(--blue);
  background: var(--blue-dim); width: 20px; height: 20px;
  border-radius: 50%; display: flex; align-items: center; justify-content: center;
  flex-shrink: 0;
}
.stop-chip-name {
  font-family: var(--sans); font-size: 12px; font-weight: 500; color: var(--text1); flex: 1;
}
.stop-chip-meta {
  font-family: var(--mono); font-size: 10px; color: var(--text3);
}

/* ── Alert chip ── */
.alert-chip {
  display: flex; align-items: flex-start; gap: 10px;
  border-radius: 8px; padding: 10px 13px; margin-bottom: 7px;
  border: 1px solid;
}
.alert-chip.critical { background: rgba(239,68,68,0.08);  border-color: rgba(239,68,68,0.25); }
.alert-chip.warning  { background: rgba(245,158,11,0.08); border-color: rgba(245,158,11,0.25); }
.alert-chip.info     { background: rgba(59,130,246,0.08); border-color: rgba(59,130,246,0.25); }
.alert-dot { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; margin-top: 4px; }
.alert-dot.critical { background: var(--red); box-shadow: 0 0 6px var(--red); }
.alert-dot.warning  { background: var(--amber); box-shadow: 0 0 6px var(--amber); }
.alert-dot.info     { background: var(--blue); }
.alert-chip-text { font-size: 12px; color: var(--text1); line-height: 1.5; }
.alert-chip-rule { font-family: var(--mono); font-size: 10px; color: var(--text3); margin-bottom: 2px; }

/* ── Risk zone chip ── */
.zone-chip {
  padding: 8px 12px; border-radius: 7px; margin-bottom: 6px;
  font-size: 12px; border: 1px solid;
}
.zone-chip.critical { background:rgba(239,68,68,0.08);  border-color:rgba(239,68,68,0.2);  color:var(--red); }
.zone-chip.high     { background:rgba(245,158,11,0.08); border-color:rgba(245,158,11,0.2); color:var(--amber); }
.zone-chip.moderate { background:rgba(59,130,246,0.08); border-color:rgba(59,130,246,0.2); color:var(--blue); }
.zone-chip-title { font-family: var(--display); font-size: 12px; font-weight: 600; margin-bottom: 2px; }
.zone-chip-desc  { font-size: 11px; opacity: 0.7; }

/* ── Tab styling ── */
[data-baseweb="tab-list"] {
  background: var(--navy2) !important;
  border-bottom: 1px solid var(--border) !important;
  gap: 0 !important; padding: 0 !important;
}
[data-baseweb="tab"] {
  font-family: var(--mono) !important; font-size: 11px !important;
  text-transform: uppercase !important; letter-spacing: 0.08em !important;
  color: var(--text2) !important;
  background: transparent !important; border: none !important;
  padding: 14px 18px !important;
}
[aria-selected="true"][data-baseweb="tab"] {
  color: var(--blue) !important;
  border-bottom: 2px solid var(--blue) !important;
}
[data-baseweb="tab-panel"] {
  background: var(--navy) !important; padding: 20px 0 !important;
}

/* ── Streamlit widgets overrides ── */
[data-testid="stSelectbox"] > div > div,
[data-testid="stNumberInput"] input,
[data-testid="stTextInput"] input,
[data-testid="stSlider"] {
  background: var(--navy4) !important;
  border-color: var(--border) !important;
  color: var(--text1) !important;
  font-family: var(--sans) !important;
  border-radius: 7px !important;
}
[data-testid="stSelectbox"] label,
[data-testid="stNumberInput"] label,
[data-testid="stTextInput"] label,
[data-testid="stSlider"] label {
  font-family: var(--mono) !important; font-size: 10px !important;
  text-transform: uppercase !important; letter-spacing: 0.1em !important;
  color: var(--text3) !important;
}

/* Streamlit metric override */
[data-testid="stMetric"] {
  background: var(--navy3) !important;
  border: 1px solid var(--border) !important;
  border-radius: 10px !important; padding: 14px 16px !important;
}
[data-testid="stMetricLabel"] {
  font-family: var(--mono) !important; font-size: 9px !important;
  text-transform: uppercase !important; letter-spacing: 0.12em !important;
  color: var(--text3) !important;
}
[data-testid="stMetricValue"] {
  font-family: var(--mono) !important; font-size: 20px !important;
  color: var(--text1) !important;
}
[data-testid="stMetricDelta"] {
  font-family: var(--mono) !important; font-size: 10px !important;
}

/* Buttons */
[data-testid="stButton"] button {
  font-family: var(--display) !important; font-size: 12px !important;
  font-weight: 600 !important; border-radius: 8px !important;
  border: 1px solid var(--border2) !important;
  background: var(--navy4) !important; color: var(--text1) !important;
  transition: all 0.18s ease !important;
}
[data-testid="stButton"] button:hover {
  background: var(--navy3) !important; border-color: var(--blue) !important;
  color: var(--blue) !important;
}
[data-testid="stButton"][data-type="primary"] button,
button[kind="primary"] {
  background: var(--blue) !important; color: #fff !important;
  border-color: var(--blue) !important;
}
[data-testid="stButton"][data-type="primary"] button:hover,
button[kind="primary"]:hover {
  background: #2563EB !important; color: #fff !important;
}

/* Expander */
[data-testid="stExpander"] {
  background: var(--navy3) !important;
  border: 1px solid var(--border) !important; border-radius: 9px !important;
}
[data-testid="stExpander"] summary {
  font-family: var(--mono) !important; font-size: 11px !important;
  text-transform: uppercase !important; letter-spacing: 0.1em !important;
  color: var(--text2) !important;
}

/* Dataframe */
[data-testid="stDataFrame"] {
  border: 1px solid var(--border) !important; border-radius: 8px !important;
}

/* Sidebar widgets */
[data-testid="stSidebar"] [data-testid="stSelectbox"] > div > div,
[data-testid="stSidebar"] [data-testid="stNumberInput"] input,
[data-testid="stSidebar"] [data-testid="stTextInput"] input {
  background: var(--navy3) !important;
}
[data-testid="stSidebar"] [data-testid="stButton"] button {
  background: var(--navy3) !important;
}

/* Checkbox */
[data-testid="stCheckbox"] label {
  font-family: var(--sans) !important; font-size: 12px !important;
  color: var(--text2) !important;
}

/* Toggle */
[data-testid="stToggle"] label {
  font-family: var(--sans) !important; font-size: 12px !important;
  color: var(--text2) !important;
}

/* Info/warning/error boxes */
[data-testid="stAlert"] {
  border-radius: 8px !important;
  font-family: var(--sans) !important; font-size: 12px !important;
}

/* Caption */
[data-testid="stCaptionContainer"] {
  font-family: var(--mono) !important; font-size: 10px !important;
  color: var(--text3) !important;
}

/* Spinner */
[data-testid="stSpinner"] { color: var(--blue) !important; }

/* Download button */
[data-testid="stDownloadButton"] button {
  background: var(--blue) !important; color: #fff !important;
  border-color: var(--blue) !important; font-family: var(--display) !important;
}

/* Map legend override */
.js-plotly-plot .legend { font-family: var(--mono) !important; }

/* Scrollbar */
::-webkit-scrollbar { width: 4px; height: 4px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: var(--border2); border-radius: 4px; }
</style>
""", unsafe_allow_html=True)

# ── Port data ─────────────────────────────────────────────────────────
PORTS = {
    "Mumbai":(18.94,72.835),"Chennai":(13.0827,80.2707),"Kolkata":(22.5354,88.3233),
    "Visakhapatnam":(17.6868,83.2185),"Kochi":(9.9312,76.2673),"Mundra":(22.7694,69.7),
    "Kandla":(23.033,70.2167),"Tuticorin":(8.7642,78.1348),"Paradip":(20.2643,86.6642),
    "New Mangalore":(12.9141,74.856),"Ennore":(13.2487,80.3164),"Pipavav":(20.9024,71.4642),
    "Haldia":(22.025,88.0583),"Singapore":(1.3521,103.8198),"Hong Kong":(22.3193,114.1694),
    "Shanghai":(31.2304,121.4737),"Shenzhen":(22.5431,114.0579),"Ningbo":(29.8683,121.544),
    "Qingdao":(36.0671,120.3826),"Tokyo":(35.6762,139.6503),"Yokohama":(35.4437,139.638),
    "Busan":(35.1028,129.0403),"Colombo":(6.9271,79.8612),"Port Klang":(3.0042,101.3916),
    "Jakarta":(-6.2088,106.8456),"Manila":(14.5995,120.9842),"Bangkok":(13.7563,100.5018),
    "Ho Chi Minh City":(10.8231,106.6297),"Kaohsiung":(22.6273,120.3014),
    "Dubai":(25.2048,55.2708),"Jebel Ali":(24.9922,55.0617),"Dammam":(26.4207,50.0888),
    "Doha":(25.2854,51.531),"Haifa":(32.794,34.9896),"Rotterdam":(51.9225,4.4792),
    "Antwerp":(51.2213,4.4051),"Hamburg":(53.5511,9.9937),"Bremerhaven":(53.5396,8.5809),
    "London":(51.5074,-0.1278),"Felixstowe":(51.9617,1.3512),"Le Havre":(49.4944,0.1079),
    "Marseille":(43.2965,5.3698),"Barcelona":(41.3851,2.1734),"Valencia":(39.4699,-0.3763),
    "Genoa":(44.4056,8.9463),"Piraeus":(37.9438,23.6469),"Tangier":(35.7595,-5.834),
    "Ponta Delgada":(37.7393,-25.6689),"New York":(40.7128,-74.006),
    "Los Angeles":(33.7701,-118.1937),"Long Beach":(33.7545,-118.1891),
    "Houston":(29.7604,-95.3698),"Savannah":(32.0809,-81.0912),
    "New Orleans":(29.9511,-90.0715),"Seattle":(47.6062,-122.3321),
    "Vancouver":(49.2827,-123.1207),"Montreal":(45.5017,-73.5673),
    "Panama City":(9.082,-79.4971),"Santos":(-23.9608,-46.3332),
    "Buenos Aires":(-34.6037,-58.3816),"Cartagena":(10.391,-75.4794),
    "Cape Town":(-33.9249,18.4241),"Durban":(-29.8587,31.0218),
    "Lagos":(6.5244,3.3792),"Sydney":(-33.8688,151.2093),
    "Melbourne":(-37.8136,144.9631),"Auckland":(-36.8509,174.7645),"Custom":None,
}

# ── Helpers ───────────────────────────────────────────────────────────
def gsd(la1,lo1,la2,lo2):
    try:
        r=sr.searoute([lo1,la1],[lo2,la2]); return r['properties']['length']*0.539957
    except: return haversine_distance(la1,lo1,la2,lo2)

def ports_on_route(slat,slon,dlat,dlon,mx=1.35):
    direct=gsd(slat,slon,dlat,dlon)
    if direct<1: return []
    hits=[]
    for n,c in PORTS.items():
        if n=="Custom" or c is None: continue
        ds=gsd(slat,slon,c[0],c[1]); dd=gsd(c[0],c[1],dlat,dlon)
        if ds+dd<=direct*mx and ds>10 and dd>10: hits.append((n,ds))
    hits.sort(key=lambda x:x[1]); return [n for n,_ in hits]

def full_sea_route(points):
    if len(points)<2: return []
    full=[]
    for i in range(len(points)-1):
        s,e=points[i],points[i+1]
        try:
            r=sr.searoute([s[1],s[0]],[e[1],e[0]]); coords=r['geometry']['coordinates']
            if i>0 and coords: coords=coords[1:]
            for lo,la in coords: full.append((max(-90.,min(90.,la)),(lo+180)%360-180))
        except: full.append((e[0],e[1]))
    return full

def get_sc():
    if st.session_state.start_port=="Custom": return st.session_state.start_lat,st.session_state.start_lon
    return PORTS[st.session_state.start_port]

def get_dc():
    if st.session_state.dest_port=="Custom": return st.session_state.destination['lat'],st.session_state.destination['lon']
    return PORTS[st.session_state.dest_port]

def make_ship():
    sl,so=get_sc(); dl,do=get_dc()
    ship=ShipSimulator(latitude=sl,longitude=so,speed=15.,dest_latitude=dl,dest_longitude=do)
    for la,lo in full_sea_route([(sl,so),(dl,do)])[1:]: ship.add_waypoint(la,lo)
    return ship

def resolve_port_coords(port_name):
    coords=PORTS.get(port_name)
    if coords: return coords
    pn_lower=port_name.lower()
    for k,v in PORTS.items():
        if v and pn_lower in k.lower(): return v
    return None

def rebuild_route_with_stops():
    ship=st.session_state.ship
    slat,slon=ship.latitude,ship.longitude
    dlat,dlon=get_dc()
    route_points=[(slat,slon)]
    for stop in st.session_state.port_stops:
        coords=resolve_port_coords(stop["port"])
        if coords:
            route_points.append(coords)
            stop["_lat"]=coords[0]; stop["_lon"]=coords[1]
    route_points.append((dlat,dlon))
    sea_route=full_sea_route(route_points)
    ship.clear_waypoints()
    for la,lo in sea_route[1:]: ship.add_waypoint(la,lo)

def route_distance_with_stops():
    ship=st.session_state.ship
    slat,slon=ship.latitude,ship.longitude
    dlat,dlon=get_dc()
    points=[(slat,slon)]
    for stop in st.session_state.port_stops:
        coords=resolve_port_coords(stop["port"])
        if coords: points.append(coords)
    points.append((dlat,dlon))
    total=0.0
    for i in range(len(points)-1): total+=gsd(points[i][0],points[i][1],points[i+1][0],points[i+1][1])
    return round(total,2)

def pred_delay(dist,speed,ws):
    if st.session_state.delay_model is not None:
        import pandas as _p
        return float(st.session_state.delay_model.predict(_p.DataFrame({'distance_remaining':[dist],'ship_speed':[speed],'weather_score':[ws]}))[0])
    base=dist/speed if speed>0 else 0; return max(0,base*(1+(ws/100)*0.3)-base)

def route_risk(ws,dist): return min(100,ws*0.6+min(dist/100,40))

# ── Session state ─────────────────────────────────────────────────────
_def={
    'start_port':"New York",'dest_port':"London",
    'start_lat':PORTS["New York"][0],'start_lon':PORTS["New York"][1],
    'destination':{'lat':PORTS["London"][0],'lon':PORTS["London"][1]},
    'last_update':time.time(),'delay_model':None,'port_stops':[],'ai_insight':None,
    'vessel_type':VesselType.CONTAINER,'cargo_type':CargoType.GENERAL,
    'cargo_tonnes':20000,'vessel_capacity':50000,'watch_system':WatchSystem.THREE_WATCH,
    'bunker_price':600,'show_risk_zones':True,
}
for k,v in _def.items():
    if k not in st.session_state: st.session_state[k]=v

for k,cls,a in [
    ('fuel_model',FuelModel,[VesselType.CONTAINER]),
    ('voyage_history',VoyageHistory,[]),
    ('cargo_model',CargoModel,[]),
    ('maintenance_tracker',MaintenanceTracker,[]),
    ('alert_system',AlertSystem,[]),
]:
    if k not in st.session_state: st.session_state[k]=cls(*a)

if 'crew_members' not in st.session_state:
    st.session_state.crew_members=[
        CrewMember("Capt. Sharma","Master"),CrewMember("Officer Patel","Chief Officer"),
        CrewMember("Officer Kumar","Second Officer"),CrewMember("Officer Nair","Third Officer"),
        CrewMember("Engineer Singh","Chief Engineer"),
    ]
if not st.session_state.alert_system.rules: st.session_state.alert_system.add_default_rules()
if 'ship' not in st.session_state or not hasattr(st.session_state.ship,'set_destination'):
    st.session_state.ship=make_ship()
if 'route_start_lat' not in st.session_state:
    st.session_state.route_start_lat,st.session_state.route_start_lon=get_sc()
if 'route_dest_lat' not in st.session_state:
    st.session_state.route_dest_lat,st.session_state.route_dest_lon=get_dc()

# ── Map builder ───────────────────────────────────────────────────────
def build_map(slat,slon,dlat,dlon,wps=None,show_rz=True):
    if wps is None: wps=[]
    fig=go.Figure()
    if show_rz:
        for td in build_zone_map_traces(): fig.add_trace(go.Scattermapbox(**td))
    pts=[(slat,slon)]+wps+[(dlat,dlon)]; rp=full_sea_route(pts)
    if rp: rlats=[la for la,lo in rp]; rlons=[lo for la,lo in rp]
    else:  rlats=[slat]+[la for la,lo in wps]+[dlat]; rlons=[slon]+[lo for la,lo in wps]+[dlon]

    fig.add_trace(go.Scattermapbox(lat=rlats,lon=rlons,mode='lines',
        line=dict(width=3.5,color='rgba(59,130,246,0.85)'),name='Route',hoverinfo='skip'))
    fig.add_trace(go.Scattermapbox(lat=[slat],lon=[slon],mode='markers+text',
        text=['🚢'],textposition='top center',
        textfont=dict(size=18),
        marker=go.scattermapbox.Marker(size=14,color='#EF4444'),name='Vessel',
        hovertemplate='<b>Vessel Position</b><br>%{lat:.4f}°N, %{lon:.4f}°E<extra></extra>'))
    fig.add_trace(go.Scattermapbox(lat=[dlat],lon=[dlon],mode='markers+text',
        text=['⚓'],textposition='top center',
        textfont=dict(size=16),
        marker=go.scattermapbox.Marker(size=14,color='#22C55E'),name='Destination',
        hovertemplate='<b>Destination</b><br>%{lat:.4f}°N, %{lon:.4f}°E<extra></extra>'))

    fig.update_layout(
        mapbox=dict(
            style='carto-darkmatter',
            center=dict(lat=(slat+dlat)/2,lon=(slon+dlon)/2),
            zoom=3,
        ),
        height=520,
        margin=dict(l=0,r=0,t=0,b=0),
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        showlegend=True,
        legend=dict(
            x=0.01,y=0.99,
            bgcolor='rgba(15,21,37,0.85)',
            bordercolor='rgba(255,255,255,0.1)',
            borderwidth=1,
            font=dict(color='#8B95A8',size=10,family='DM Mono'),
        ),
    )
    return fig

# ── Main ──────────────────────────────────────────────────────────────
def main():

    # ════════════════════════════════════════ SIDEBAR ══
    with st.sidebar:
        st.markdown("""
        <div class="sidebar-brand">
          <div class="sidebar-brand-icon">⚓</div>
          <div>
            <div class="sidebar-brand-name">NavBridge</div>
            <div class="sidebar-brand-sub">Maritime AI Dashboard</div>
          </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown('<div class="sidebar-section">Route</div>', unsafe_allow_html=True)
        pnames=list(PORTS.keys())
        sp=st.selectbox("Starting port",pnames,
            index=pnames.index(st.session_state.start_port) if st.session_state.start_port in pnames else 0,
            key="sps")
        st.session_state.start_port=sp
        if sp=="Custom":
            st.session_state.start_lat=st.number_input("Start lat",-90.,90.,float(st.session_state.start_lat),0.1)
            st.session_state.start_lon=st.number_input("Start lon",-180.,180.,float(st.session_state.start_lon),0.1)
        dp=st.selectbox("Destination port",pnames,
            index=pnames.index(st.session_state.dest_port) if st.session_state.dest_port in pnames else 0,
            key="dps")
        st.session_state.dest_port=dp
        if dp=="Custom":
            st.session_state.destination={
                'lat':st.number_input("Dest lat",-90.,90.,float(st.session_state.destination['lat']),0.1),
                'lon':st.number_input("Dest lon",-180.,180.,float(st.session_state.destination['lon']),0.1)}
        else:
            st.session_state.destination={'lat':PORTS[dp][0],'lon':PORTS[dp][1]}

        slat,slon=get_sc(); dlat,dlon=get_dc()
        rc=(st.session_state.route_start_lat!=slat or st.session_state.route_start_lon!=slon
            or st.session_state.route_dest_lat!=dlat or st.session_state.route_dest_lon!=dlon)
        if rc:
            st.session_state.ship=make_ship()
            st.session_state.route_start_lat,st.session_state.route_start_lon=slat,slon
            st.session_state.route_dest_lat,st.session_state.route_dest_lon=dlat,dlon
        else:
            st.session_state.ship.set_destination(dlat,dlon)

        st.markdown('<div class="sidebar-section">Vessel</div>', unsafe_allow_html=True)
        ship_speed=st.slider("Speed (knots)",5.,30.,float(st.session_state.ship.speed),0.5)
        st.session_state.ship.set_speed(ship_speed)
        vt=st.selectbox("Vessel type",[v.value for v in VesselType],
            index=list(v.value for v in VesselType).index(st.session_state.vessel_type.value)
            if st.session_state.vessel_type.value in [v.value for v in VesselType] else 0)
        st.session_state.vessel_type=VesselType(vt)
        bp=st.number_input("Bunker (USD/t)",200,1500,int(st.session_state.bunker_price),10)
        st.session_state.bunker_price=bp
        st.session_state.fuel_model=FuelModel(vessel_type=st.session_state.vessel_type,bunker_price_usd=float(bp))

        st.markdown('<div class="sidebar-section">Cargo</div>', unsafe_allow_html=True)
        ct=st.selectbox("Cargo type",[c.value for c in CargoType],
            index=list(c.value for c in CargoType).index(st.session_state.cargo_type.value)
            if st.session_state.cargo_type.value in [c.value for c in CargoType] else 0)
        st.session_state.cargo_type=CargoType(ct)
        st.session_state.cargo_tonnes=st.number_input("Cargo (t)",0,200000,int(st.session_state.cargo_tonnes),500)
        st.session_state.vessel_capacity=st.number_input("DWT capacity (t)",1000,500000,int(st.session_state.vessel_capacity),1000)

        st.markdown('<div class="sidebar-section">Crew</div>', unsafe_allow_html=True)
        st.session_state.watch_system=st.selectbox("Watch system",
            [WatchSystem.THREE_WATCH,WatchSystem.TWO_WATCH,WatchSystem.FOUR_WATCH])

        st.markdown('<div class="sidebar-section">Port Stops</div>', unsafe_allow_html=True)
        por=ports_on_route(slat,slon,dlat,dlon)
        with st.expander("Add / manage stops"):
            if por:
                sel=st.selectbox("Port (on route)",["— Select —"]+por+["Other"],key="pss")
                pname="" if sel in ["— Select —","Other"] else sel
                if sel=="Other": pname=st.text_input("Port name",key="pon")
            else:
                pname=st.text_input("Port name",key="pon2")
            sr_=st.selectbox("Reason",["Fuelling","Maintenance","Crew change","Cargo","Provisions","Other"])
            dh=st.number_input("Duration (hours)",1,168,12,1)
            if st.button("➕ Add stop"):
                if str(pname).strip():
                    st.session_state.port_stops.append({"port":str(pname).strip(),"duration_hours":dh,"reason":sr_})
                    rebuild_route_with_stops()
                    st.rerun()
            for i,stop in enumerate(list(st.session_state.port_stops)):
                ca,cb=st.columns([3,1])
                ca.caption(f"{stop['port']} — {stop['reason']} ({stop['duration_hours']} h)")
                if cb.button("✕",key=f"rm_{i}"):
                    st.session_state.port_stops.pop(i)
                    rebuild_route_with_stops()
                    st.rerun()

        st.markdown('<div class="sidebar-section">Map</div>', unsafe_allow_html=True)
        st.session_state.show_risk_zones=st.toggle("Piracy risk zones",value=st.session_state.show_risk_zones)

        st.markdown('<div class="sidebar-section">Alerts</div>', unsafe_allow_html=True)
        ecfg=build_email_config_from_env()
        if ecfg:
            st.success(f"Email → {ecfg.recipient_email}")
            if st.button("Test email"):
                ok,msg=st.session_state.alert_system.test_email_connection()
                (st.success if ok else st.error)(msg)
        else:
            st.caption("Set ALERT_EMAIL_FROM, GMAIL_APP_PASSWORD, ALERT_EMAIL_TO in .env")

        st.markdown('<div class="sidebar-section">Simulation</div>', unsafe_allow_html=True)
        update_interval=st.slider("Auto-update (sec)",2,30,5,1)
        if st.button("🔄 Step forward 1 hour"):
            st.session_state.ship.update_position(time_interval=1.)
            st.session_state.last_update=time.time()
            st.rerun()

    # ════════════════════════════════════════ PAGE HEADER ══
    st.markdown(f"""
    <div class="page-header">
      <div class="page-header-left">
        <div class="page-header-title">Maritime AI Dashboard</div>
        <div class="page-header-route">
          {st.session_state.start_port} → {st.session_state.dest_port}
        </div>
      </div>
      <div class="page-header-badge">
        <span class="status-dot-live"></span> Live
      </div>
    </div>
    """, unsafe_allow_html=True)

    # ════════════════════════════════════════ MAP + RIGHT PANEL ══
    col_map, col_right = st.columns([3, 2])

    with col_map:
        ship_lat,ship_lon=st.session_state.ship.get_position()
        fig=build_map(ship_lat,ship_lon,dlat,dlon,
                      wps=st.session_state.ship.waypoints,
                      show_rz=st.session_state.show_risk_zones)
        st.plotly_chart(fig,use_container_width=True,config={'displayModeBar':False})

        # Risk zone warnings
        hit_zones=[]
        if st.session_state.show_risk_zones:
            rp=full_sea_route([(ship_lat,ship_lon)]+st.session_state.ship.waypoints+[(dlat,dlon)])
            if rp:
                hit_zones=check_route_through_zones([la for la,lo in rp],[lo for la,lo in rp])
                if hit_zones:
                    for z in hit_zones:
                        st.markdown(f"""
                        <div class="zone-chip {z.severity}">
                          <div class="zone-chip-title">⚠ {z.name} [{z.severity.upper()}]</div>
                          <div class="zone-chip-desc">{z.description}</div>
                        </div>
                        """, unsafe_allow_html=True)

    with col_right:
        # ── Weather + data ──
        try:
            wd=get_weather(ship_lat,ship_lon)
            ws=calculate_weather_score(wd['wind_speed']); wc=wd['condition']
        except Exception as e:
            st.warning(f"Weather API unavailable: {e}")
            ws=0; wc="Unknown"; wd={'wind_speed':0}

        try:
            proc=process_data(
                {'current_lat':ship_lat,'current_lon':ship_lon,'dest_lat':dlat,'dest_lon':dlon},
                {'wind_speed':wd['wind_speed']})
            dist=route_distance_with_stops() if st.session_state.port_stops else proc['distance_remaining']
        except Exception as e:
            st.error(f"Processing error: {e}"); dist=0

        rr=route_risk(ws,dist)
        pd_=pred_delay(dist,ship_speed,ws)
        rec=recommend_action(pd_,ws,rr)
        ci=st.session_state.cargo_model.calculate_impact(
            cargo_type=st.session_state.cargo_type,
            cargo_tonnes=float(st.session_state.cargo_tonnes),
            vessel_capacity_tonnes=float(st.session_state.vessel_capacity),
            base_speed_knots=ship_speed)
        eff_spd=ci.effective_speed_knots

        # Alert evaluation
        metrics_now={"predicted_delay":pd_,"weather_score":ws,"route_risk":rr,
                     "ship_speed":ship_speed,"distance_remaining":dist,
                     "piracy_zone_count":float(len(hit_zones))}
        triggered=st.session_state.alert_system.evaluate(metrics_now)
        if triggered:
            for al in triggered:
                st.markdown(f"""
                <div class="alert-chip {al.level.value}">
                  <div class="alert-dot {al.level.value}"></div>
                  <div>
                    <div class="alert-chip-rule">{al.rule_name}</div>
                    <div class="alert-chip-text">{al.message}</div>
                  </div>
                </div>
                """, unsafe_allow_html=True)
            if ecfg:
                st.session_state.alert_system.email_cfg=ecfg
                st.session_state.alert_system.send_email_alerts(triggered,
                    route_info=f"{st.session_state.start_port} → {st.session_state.dest_port}")

        # ── Metric cards ──
        ws_color="red" if ws>=75 else "amber" if ws>=50 else "green"
        rr_color="red" if rr>=70 else "amber" if rr>=40 else "green"
        spd_delta=f"-{ci.speed_reduction_knots:.1f} kn" if ci.speed_reduction_knots>0 else ""

        st.markdown(f"""
        <div class="metric-row">
          <div class="metric-card">
            <div class="metric-card-value blue">{dist:,.0f}</div>
            <div class="metric-card-label">Distance (NM)</div>
          </div>
          <div class="metric-card">
            <div class="metric-card-value">{eff_spd:.1f}</div>
            <div class="metric-card-label">Speed (kn)</div>
            {"<div class='metric-card-delta neg'>" + spd_delta + "</div>" if spd_delta else ""}
          </div>
        </div>
        <div class="metric-row">
          <div class="metric-card">
            <div class="metric-card-value {ws_color}">{ws:.0f}</div>
            <div class="metric-card-label">Weather Score /100</div>
          </div>
          <div class="metric-card">
            <div class="metric-card-value {rr_color}">{rr:.0f}</div>
            <div class="metric-card-label">Route Risk /100</div>
          </div>
        </div>
        <div class="metric-row">
          <div class="metric-card">
            <div class="metric-card-value amber">{pd_:.1f}</div>
            <div class="metric-card-label">Predicted Delay (hrs)</div>
          </div>
          <div class="metric-card">
            <div class="metric-card-value">{wd['wind_speed']:.1f}</div>
            <div class="metric-card-label">Wind Speed (m/s)</div>
          </div>
        </div>
        """, unsafe_allow_html=True)

        # ── ETA ──
        sail_h=(dist/eff_spd) if eff_spd>0 else 0
        stop_h=sum(s["duration_hours"] for s in st.session_state.port_stops)
        tot_h=sail_h+stop_h
        exp_arr=datetime.now()+timedelta(hours=tot_h)
        days=int(tot_h//24); hrs_r=int(round(tot_h%24))
        eta_str=f"{days}d {hrs_r}h" if days else f"{hrs_r}h"

        st.markdown(f"""
        <div class="eta-block">
          <div class="eta-block-label">Estimated Time of Arrival</div>
          <div class="eta-block-value">{eta_str}</div>
          <div class="eta-block-date">{exp_arr.strftime('%d %b %Y · %H:%M UTC')}
            {"  ·  Includes " + str(int(stop_h)) + "h port stops" if stop_h>0 else ""}
          </div>
        </div>
        """, unsafe_allow_html=True)

        # ── Port stops ──
        if st.session_state.port_stops:
            st.markdown("""
            <div class="section-card">
              <div class="section-card-header">
                <div class="section-card-title">Port Stops</div>
              </div>
            """, unsafe_allow_html=True)
            for i,s in enumerate(st.session_state.port_stops,1):
                st.markdown(f"""
                <div class="stop-chip">
                  <div class="stop-chip-num">{i}</div>
                  <div class="stop-chip-name">{s['port']}</div>
                  <div class="stop-chip-meta">{s['reason']} · {s['duration_hours']}h</div>
                </div>
                """, unsafe_allow_html=True)
            st.markdown("</div>", unsafe_allow_html=True)

        # ── AI Recommendation ──
        rec_cls={"continue_route":"green","alternate_route":"amber","hold_position":"red"}.get(rec,"green")
        rec_icon={"continue_route":"●","alternate_route":"◆","hold_position":"■"}.get(rec,"●")
        rec_lbl={"continue_route":"Continue current route",
                 "alternate_route":"Consider alternate route",
                 "hold_position":"Hold position — severe weather"}.get(rec,rec)

        st.markdown(f"""
        <div class="section-card">
          <div class="section-card-header">
            <div class="section-card-title">AI Recommendation</div>
            <div class="section-card-badge">GEMINI</div>
          </div>
          <div class="rec-pill {rec_cls}">{rec_icon} &nbsp; {rec_lbl}</div>
        </div>
        """, unsafe_allow_html=True)

        # Route action buttons
        if rec=='hold_position':
            st.warning("Severe weather — hold position until conditions improve.")
            if st.session_state.ship.speed>0:
                if st.button("🛑 Stop engines"): st.session_state.ship.set_speed(0.); st.rerun()
        elif rec=='alternate_route':
            r1,r2=st.columns(2)
            with r1:
                if st.button("🔀 Deep sea detour",key="ar1"):
                    st.session_state.ship.clear_waypoints(); cl,co=ship_lat,ship_lon
                    det=max(-90.,min(90.,(cl+dlat)/2+4.))
                    for la,lo in full_sea_route([(cl,co),(det,(co+dlon)/2),(dlat,dlon)])[1:]:
                        st.session_state.ship.add_waypoint(la,lo)
                    st.toast("Deep sea detour accepted",icon="⛵"); st.rerun()
            with r2:
                if st.button("🛑 Coastal + port stop",key="ar2"):
                    st.session_state.ship.clear_waypoints(); cl,co=ship_lat,ship_lon
                    avail=ports_on_route(cl,co,dlat,dlon,mx=1.5); best,mind=None,float('inf')
                    for pn in avail:
                        pc=PORTS.get(pn)
                        if not pc: continue
                        dt=gsd(cl,co,pc[0],pc[1]); df=gsd(pc[0],pc[1],dlat,dlon)
                        if dt>20 and dt+df<mind: mind,best=dt+df,pn
                    if best:
                        pl,po=PORTS[best]
                        for la,lo in full_sea_route([(cl,co),(pl,po),(dlat,dlon)])[1:]:
                            st.session_state.ship.add_waypoint(la,lo)
                        st.session_state.port_stops.append({"port":best,"duration_hours":18,"reason":"Weather diversion"})
                        st.toast(f"Coastal route via {best}",icon="🛑")
                    else:
                        det=max(-90.,min(90.,(cl+dlat)/2-4.))
                        for la,lo in full_sea_route([(cl,co),(det,(co+dlon)/2),(dlat,dlon)])[1:]:
                            st.session_state.ship.add_waypoint(la,lo)
                        st.toast("Coastal detour applied",icon="🛑")
                    st.rerun()
        else:
            if st.session_state.ship.waypoints:
                if st.button("❌ Clear detours — resume direct"): st.session_state.ship.clear_waypoints(); st.rerun()

        # ── Gemini AI insight ──
        st.markdown('<div style="height:10px"></div>', unsafe_allow_html=True)
        if st.button("✨ Generate detailed AI report", use_container_width=True):
            with st.spinner("Analysing voyage with Gemini…"):
                st.session_state.ai_insight=generate_ai_insight(
                    predicted_delay=pd_,weather_score=ws,weather_condition=wc,
                    route_risk=rr,base_action=rec,ship_speed=ship_speed,
                    distance_remaining=dist)
        if st.session_state.ai_insight:
            st.info(st.session_state.ai_insight)

    # ════════════════════════════════════════ FEATURE TABS ══
    st.markdown('<div style="height:6px"></div>', unsafe_allow_html=True)
    t_fuel,t_cargo,t_maint,t_hist,t_alerts,t_pdf = st.tabs([
        "⛽ Fuel & Emissions","📦 Cargo & Schedule",
        "🔧 Maintenance & Crew","📋 Voyage History",
        "🔔 Alerts","📄 PDF Export",
    ])

    # ── FUEL ──────────────────────────────────────────────────────────
    with t_fuel:
        if ci.is_overloaded:
            st.error(f"Vessel overloaded — {st.session_state.cargo_tonnes:,} t exceeds {st.session_state.vessel_capacity:,} t DWT")
        try:
            fr=st.session_state.fuel_model.calculate(speed_knots=eff_spd,weather_score=ws,distance_nm=dist)
            f1,f2,f3,f4=st.columns(4)
            f1.metric("Burn rate",f"{fr.fuel_rate_tpd:.1f} t/day")
            f2.metric("Total fuel",f"{fr.total_fuel_tonnes:.1f} t")
            f3.metric("CO₂ emissions",f"{fr.co2_tonnes:.1f} t")
            f4.metric("Fuel cost",f"${fr.fuel_cost_usd:,.0f}")
            st.caption(f"Weather penalty: **{fr.weather_penalty_pct:.1f}%** · Cargo load factor: **{ci.load_factor_pct:.1f}%**")
            st.markdown("#### Slow steaming opportunity")
            ss_data=None
            if eff_spd>8.:
                slw=max(8.,eff_spd-3.)
                ss_data=st.session_state.fuel_model.slow_steam_saving(eff_spd,slw,ws,dist)
                s1,s2,s3,s4=st.columns(4)
                s1.metric("Fuel saved",f"{ss_data['fuel_saved_tonnes']:.1f} t")
                s2.metric("CO₂ saved",f"{ss_data['co2_saved_tonnes']:.1f} t")
                s3.metric("Cost saved",f"${ss_data['cost_saved_usd']:,.0f}")
                s4.metric("Extra time",f"+{ss_data['extra_hours']:.1f} h")
                st.info(f"Reducing speed **{eff_spd:.1f} → {slw:.1f} kn** saves **{ss_data['fuel_saved_tonnes']:.1f} t** (${ss_data['cost_saved_usd']:,.0f}) at the cost of **{ss_data['extra_hours']:.1f} extra hours**.")
            else:
                st.caption("Already at minimum efficient speed — slow steaming not applicable.")
        except Exception as e:
            st.error(f"Fuel calculation error: {e}"); fr=None; ss_data=None

    # ── CARGO ─────────────────────────────────────────────────────────
    with t_cargo:
        cc1,cc2,cc3,cc4=st.columns(4)
        cc1.metric("Load factor",f"{ci.load_factor_pct:.1f}%")
        cc2.metric("Effective speed",f"{ci.effective_speed_knots:.1f} kn",
                   delta=f"-{ci.speed_reduction_knots:.1f} kn")
        cc3.metric("Fuel penalty",f"+{ci.fuel_penalty_pct:.1f}%")
        cc4.metric("Port handling",f"{ci.port_handling_hours:.0f} h")
        st.markdown("#### Voyage schedule")
        sched_objs=st.session_state.cargo_model.build_schedule(
            departure_time=datetime.utcnow(),
            start_port=st.session_state.start_port,
            dest_port=st.session_state.dest_port,
            distance_nm=dist,effective_speed_knots=eff_spd,
            port_stops=[{"port":s["port"],"distance_from_prev_nm":dist*0.4,
                         "duration_hours":s["duration_hours"],"reason":s["reason"]}
                        for s in st.session_state.port_stops])
        srows=[{"Port":e.port,
                "Arrival (UTC)":datetime.fromisoformat(e.arrival_eta).strftime("%d %b %Y %H:%M"),
                "Departure (UTC)":datetime.fromisoformat(e.departure_eta).strftime("%d %b %Y %H:%M") if e.duration_hours>0 else "—",
                "Stop duration":f"{e.duration_hours:.0f} h" if e.duration_hours>0 else "—",
                "Reason":e.reason} for e in sched_objs]
        st.dataframe(pd.DataFrame(srows),use_container_width=True,hide_index=True)

    # ── MAINTENANCE & CREW ────────────────────────────────────────────
    with t_maint:
        cm_,cr_=st.columns(2)
        with cm_:
            st.markdown("#### Engine & systems")
            am=st.session_state.maintenance_tracker.get_due_alerts(warn_within_hours=150)
            if am:
                for a in am:
                    {"critical":st.error,"warning":st.warning,"info":st.info}[a.severity](
                        f"**{a.severity.upper()}** — {a.message}")
            else:
                st.success("All systems within service intervals")
            def _cs(v):
                if v=="OVERDUE": return "background-color:#3d1515"
                if v=="Due soon": return "background-color:#2d2510"
                return ""
            st.dataframe(
                pd.DataFrame(st.session_state.maintenance_tracker.get_status_table()).style.map(_cs,subset=["Status"]),
                use_container_width=True,hide_index=True)
            st.caption(f"Engine hours this session: {st.session_state.maintenance_tracker.total_running_hours:.1f} h")
            sc1,sc2=st.columns(2)
            comp=sc1.selectbox("Component:",list(st.session_state.maintenance_tracker.items.keys()),key="svc_comp")
            styp=sc2.selectbox("Type:",["service","overhaul"],key="svc_type")
            if st.button("✅ Record service"):
                st.session_state.maintenance_tracker.record_service(comp,styp)
                st.success(f"Recorded {styp} for {comp}"); st.rerun()
        with cr_:
            st.markdown("#### Crew fatigue — MLC 2006")
            vh_=dist/eff_spd if eff_spd>0 else 0
            uc=st.session_state.maintenance_tracker.generate_watch_schedule(
                st.session_state.crew_members,datetime.utcnow(),vh_,st.session_state.watch_system)
            reps=st.session_state.maintenance_tracker.check_fatigue_compliance(
                uc,watch_system=st.session_state.watch_system)
            if all(r.compliant for r in reps):
                st.success("All crew MLC 2006 compliant")
            else:
                st.error("MLC 2006 violations detected")
            def _cc(v): return "color:#EF4444;font-weight:600" if v=="NO" else "color:#22C55E"
            st.dataframe(
                pd.DataFrame([{"Name":r.crew_member,"Rank":r.rank,
                               "Work/7d":r.hours_on_watch_7d,"Rest/7d":r.hours_rest_7d,
                               "Compliant":"Yes" if r.compliant else "NO",
                               "Issues":"; ".join(r.violations) or "—"} for r in reps
                              ]).style.map(_cc,subset=["Compliant"]),
                use_container_width=True,hide_index=True)
            st.markdown("#### Add crew member")
            nn=st.text_input("Name",key="ncn")
            nr=st.selectbox("Rank",["Master","Chief Officer","Second Officer","Third Officer",
                                    "Chief Engineer","Second Engineer","Bosun","Able Seaman"],key="ncr")
            if st.button("Add crew member") and nn.strip():
                st.session_state.crew_members.append(CrewMember(nn.strip(),nr))
                st.success(f"Added {nn}"); st.rerun()

    # ── VOYAGE HISTORY ────────────────────────────────────────────────
    with t_hist:
        vh=st.session_state.voyage_history
        with st.expander("💾 Save current voyage snapshot"):
            notes=st.text_input("Notes",key="vnotes")
            if st.button("Save voyage record"):
                try:
                    fs=st.session_state.fuel_model.calculate(eff_spd,ws,dist)
                    new_id=vh.save_voyage(VoyageRecord(
                        start_port=st.session_state.start_port,
                        dest_port=st.session_state.dest_port,
                        start_lat=slat,start_lon=slon,dest_lat=dlat,dest_lon=dlon,
                        distance_nm=dist,vessel_type=st.session_state.vessel_type.value,
                        cargo_tonnes=float(st.session_state.cargo_tonnes),
                        avg_speed_knots=eff_spd,voyage_hours=fs.voyage_days*24,
                        predicted_delay_hrs=pd_,avg_weather_score=ws,
                        fuel_consumed_t=fs.total_fuel_tonnes,co2_tonnes=fs.co2_tonnes,
                        fuel_cost_usd=fs.fuel_cost_usd,recommendation=rec,
                        port_stops=", ".join(s["port"] for s in st.session_state.port_stops),
                        notes=notes))
                    st.success(f"Voyage saved (ID #{new_id}) · Total records: {vh.count()}")
                except Exception as e: st.error(f"Save failed: {e}")
        stats=vh.get_summary_stats()
        if stats and stats.get("total_voyages",0)>0:
            hc1,hc2,hc3,hc4=st.columns(4)
            hc1.metric("Total voyages",int(stats["total_voyages"]))
            hc2.metric("Avg delay",f"{stats.get('avg_delay_hrs') or 0:.1f} h")
            hc3.metric("Total fuel",f"{stats.get('total_fuel_t') or 0:.1f} t")
            hc4.metric("On-time rate",f"{stats.get('on_time_pct') or 0:.1f}%")
            dfh=vh.get_recent_voyages(20)
            if not dfh.empty:
                st.markdown("#### Recent voyages")
                dc=["recorded_at","start_port","dest_port","distance_nm",
                    "avg_speed_knots","fuel_consumed_t","co2_tonnes","fuel_cost_usd","recommendation"]
                st.dataframe(dfh[[c for c in dc if c in dfh.columns]],
                             use_container_width=True,hide_index=True)
            mon=vh.get_monthly_fuel()
            if not mon.empty and len(mon)>1:
                st.markdown("#### Monthly fuel trend")
                fm=px.bar(mon,x="month",y="fuel_t",
                          color_discrete_sequence=["#3B82F6"],
                          labels={"month":"Month","fuel_t":"Fuel (t)"})
                fm.update_layout(
                    paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',
                    font=dict(color='#8B95A8'),
                    margin=dict(l=0,r=0,t=20,b=0),height=260)
                st.plotly_chart(fm,use_container_width=True)
            rd=vh.get_delay_by_route()
            if not rd.empty:
                st.markdown("#### Delay by route")
                st.dataframe(rd,use_container_width=True,hide_index=True)
        else:
            st.info("No voyage history yet. Use the panel above to save your first snapshot.")

    # ── ALERTS ───────────────────────────────────────────────────────
    with t_alerts:
        ac1,ac2=st.columns(2)
        with ac1:
            st.markdown("#### Alert history")
            ha=st.session_state.alert_system.get_history(30)
            if ha:
                def _al(v):
                    if v=="CRITICAL": return "color:#EF4444;font-weight:600"
                    if v=="WARNING":  return "color:#F59E0B"
                    return "color:#3B82F6"
                st.dataframe(
                    pd.DataFrame([{"Time":a.triggered_at[:19].replace("T"," "),
                                   "Level":a.level.value.upper(),
                                   "Rule":a.rule_name,"Message":a.message}
                                  for a in ha]).style.map(_al,subset=["Level"]),
                    use_container_width=True,hide_index=True)
                if st.button("Clear history"):
                    st.session_state.alert_system.clear_history(); st.rerun()
            else:
                st.info("No alerts triggered yet in this session.")
        with ac2:
            st.markdown("#### Active rules")
            st.dataframe(
                pd.DataFrame([{"Rule":r.name,"Metric":r.metric_key,
                               "Condition":f"{r.operator} {r.threshold}",
                               "Level":r.level.value,
                               "Cooldown":f"{r.cooldown_minutes} min"}
                              for r in st.session_state.alert_system.rules]),
                use_container_width=True,hide_index=True)
            st.markdown("#### Add custom rule")
            rn=st.text_input("Rule name",key="rname")
            rm=st.selectbox("Metric",["predicted_delay","weather_score","route_risk",
                                       "ship_speed","distance_remaining","piracy_zone_count"],key="rmetric")
            ro=st.selectbox("Operator",[">=",">","<=","<"],key="rop")
            rt=st.number_input("Threshold",value=5.,key="rthresh")
            rl=st.selectbox("Level",["warning","critical","info"],key="rlevel")
            rc_=st.number_input("Cooldown (min)",5,480,30,5,key="rcool")
            if st.button("Add rule") and rn.strip():
                st.session_state.alert_system.add_rule(AlertRule(
                    name=rn.strip(),metric_key=rm,threshold=float(rt),operator=ro,
                    level=AlertLevel(rl),
                    message_tpl=f"{rm} {{value:.2f}} {ro} {{threshold:.2f}}",
                    cooldown_minutes=int(rc_)))
                st.success(f"Rule '{rn}' added"); st.rerun()

    # ── PDF EXPORT ────────────────────────────────────────────────────
    with t_pdf:
        st.markdown("Generate and download a complete voyage report as PDF.")
        p1,p2=st.columns(2)
        with p1:
            inc_ai=st.checkbox("AI insight",True,key="pai")
            inc_crew=st.checkbox("Crew compliance",True,key="pcrew")
            inc_maint=st.checkbox("Maintenance alerts",True,key="pmaint")
            inc_risk=st.checkbox("Risk zones",True,key="prisk")
        with p2:
            inc_hist=st.checkbox("Fleet history",True,key="phist")
            inc_sched=st.checkbox("Voyage schedule",True,key="psched")
        if st.button("📄 Generate PDF report",type="primary",use_container_width=True):
            with st.spinner("Building PDF…"):
                try:
                    pfr=st.session_state.fuel_model.calculate(eff_spd,ws,dist)
                    pss=None
                    if eff_spd>8.:
                        pss=st.session_state.fuel_model.slow_steam_saving(eff_spd,max(8.,eff_spd-3.),ws,dist)
                    pam=st.session_state.maintenance_tracker.get_due_alerts(warn_within_hours=150)
                    puc=st.session_state.maintenance_tracker.generate_watch_schedule(
                        st.session_state.crew_members,datetime.utcnow(),
                        dist/eff_spd if eff_spd>0 else 0,st.session_state.watch_system)
                    preps=st.session_state.maintenance_tracker.check_fatigue_compliance(
                        puc,watch_system=st.session_state.watch_system)
                    rd={
                        "route_from":st.session_state.start_port,
                        "route_to":st.session_state.dest_port,
                        "vessel_type":st.session_state.vessel_type.value,
                        "generated_at":datetime.utcnow().isoformat(),
                        "distance_nm":dist,"effective_speed":eff_spd,
                        "voyage_hours":pfr.voyage_days*24,
                        "eta":exp_arr.strftime("%d %b %Y %H:%M"),
                        "predicted_delay":pd_,"weather_score":ws,"weather_condition":wc,
                        "route_risk":rr,"recommendation":rec,
                        "cargo_type":st.session_state.cargo_type.value,
                        "cargo_tonnes":float(st.session_state.cargo_tonnes),
                        "load_factor_pct":ci.load_factor_pct,
                        "fuel_rate_tpd":pfr.fuel_rate_tpd,
                        "total_fuel_t":pfr.total_fuel_tonnes,
                        "co2_tonnes":pfr.co2_tonnes,"fuel_cost_usd":pfr.fuel_cost_usd,
                        "weather_penalty_pct":pfr.weather_penalty_pct,
                        "slow_steam_saving":pss,"port_stops":st.session_state.port_stops,
                        "schedule":srows if inc_sched else [],
                        "maintenance_alerts":[{"severity":a.severity,"message":a.message}
                                              for a in pam] if inc_maint else [],
                        "crew_reports":[{"Name":r.crew_member,"Rank":r.rank,
                                         "Work hrs/7d":r.hours_on_watch_7d,
                                         "Rest hrs/7d":r.hours_rest_7d,
                                         "Compliant":"Yes" if r.compliant else "NO"}
                                        for r in preps] if inc_crew else [],
                        "risk_zones":[{"name":z.name,"severity":z.severity,
                                       "description":z.description}
                                      for z in hit_zones] if inc_risk else [],
                        "ai_insight":st.session_state.ai_insight if inc_ai else "",
                        "voyage_history_stats":vh.get_summary_stats() if inc_hist else {},
                    }
                    pdf_bytes=generate_voyage_report(rd)
                    fname=(f"voyage_{st.session_state.start_port.replace(' ','_')}_to_"
                           f"{st.session_state.dest_port.replace(' ','_')}_"
                           f"{datetime.utcnow().strftime('%Y%m%d_%H%M')}.pdf")
                    st.success("PDF generated successfully")
                    st.download_button("⬇️ Download voyage report",pdf_bytes,fname,
                                       "application/pdf",type="primary",use_container_width=True)
                except Exception as e:
                    st.error(f"PDF generation failed: {e}"); st.exception(e)

    # ════════════════════════════════════════ AUTO-UPDATE ══
    now=time.time()
    if now-st.session_state.last_update>=update_interval:
        st.session_state.ship.update_position(time_interval=1.)
        st.session_state.maintenance_tracker.log_running_hours(1.)
        st.session_state.last_update=now; st.rerun()

    st.markdown(f"""
    <div style="font-family:'DM Mono',monospace;font-size:10px;color:#4A5568;
                text-align:center;padding:16px 0 8px;border-top:1px solid rgba(255,255,255,0.05);
                margin-top:12px">
      NavBridge · Last updated {time.strftime('%H:%M:%S')} ·
      Use sidebar to configure · Auto-refreshes every {update_interval}s
    </div>
    """, unsafe_allow_html=True)

if __name__=="__main__":
    main()
