import streamlit as st
import requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

APP_KEY = ""
PARAMS = {"app_key": APP_KEY} if APP_KEY else {}

LONDON_TZ = ZoneInfo("Europe/London")
BUS_RIDE_MINS = 7      # Typical 119 ride from Club Gardens (Stop M) to Hayes Station
WALK_BUFFER_MINS = 2   # Walk between Hayes rail platform and bus stop

HAYES_STATION_ID = "910GHAYS"
CATFORD_BRIDGE_ID = "910GCATFBDG"

st.set_page_config(page_title="My Commute", page_icon="🚆", layout="centered")

# --- PIXEL 6 PRO (412px) NATIVE MOBILE CARD CSS ---
st.markdown("""
    <style>
        .block-container {
            max-width: 412px !important;
            padding: 3.2rem 0.65rem 1.5rem 0.65rem !important;
            margin: 0 auto !important;
        }
        header[data-testid="stHeader"] {
            height: 2.2rem !important;
        }
        h3 {
            font-size: 1rem !important;
            margin: 0.5rem 0 0.35rem 0 !important;
        }
        .commute-card {
            display: flex;
            justify-content: space-between;
            align-items: center;
            background-color: #1e2127;
            color: #ffffff;
            padding: 8px 10px;
            border-radius: 8px;
            margin-bottom: 6px;
            border-left: 4px solid #e32017;
            font-size: 13px;
            line-height: 1.3;
        }
        .train-card {
            border-left: 4px solid #00a4a7;
        }
        .card-left {
            font-weight: 700;
            font-size: 15px;
            min-width: 62px;
        }
        .card-right {
            text-align: right;
            font-size: 12.5px;
        }
        .badge-green {
            background-color: #14532d;
            color: #86efac;
            padding: 2px 6px;
            border-radius: 4px;
            font-weight: 600;
            display: inline-block;
            margin-top: 2px;
        }
        div[role="radiogroup"] label {
            font-size: 13px !important;
        }
    </style>
""", unsafe_allow_html=True)

now = datetime.now(LONDON_TZ)

# --- TOP BAR: PROMINENT LONDON CLOCK + REFRESH ---
st.markdown(f"""
    <div style="display:flex; justify-content:space-between; align-items:center; 
                background:#111317; padding:6px 10px; border-radius:8px; margin-bottom:8px;
                border:1px solid #2d3139;">
        <span style="font-size:13px; color:#9ca3af;">London Time</span>
        <span style="font-size:16px; font-weight:700; color:#ffffff;">🕒 {now.strftime('%H:%M:%S')}</span>
    </div>
""", unsafe_allow_html=True)

if st.button("🔄 Refresh Live Times", use_container_width=True):
    st.rerun()

# --- AUTO-SELECT DIRECTION: RETURN AFTER 10 PM (22:00 - 03:59) ---
is_return_time = (now.hour >= 22 or now.hour < 4)
default_index = 1 if is_return_time else 0

direction = st.radio(
    "Direction",
    ["Outbound (to Catford)", "Return (to Bromley)"],
    index=default_index,
    horizontal=True,
    label_visibility="collapsed"
)

def get_bus_arrivals(stop_id):
    bus_url = f"https://tfl.gov.uk{stop_id}/Arrivals"
    try:
        res = requests.get(bus_url, params=PARAMS, timeout=5)
        res.raise_for_status()
        data = res.json()
        bus_119 = [b for b in data if b.get("lineName") == "119"]
        bus_119.sort(key=lambda x: x["timeToStation"])
        return bus_119[:5]
    except Exception as e:
        st.error(f"Bus error: {e}")
        return []

def get_train_journeys(origin_id, dest_id):
    journey_url = f"https://tfl.gov.uk{origin_id}/to/{dest_id}"
    now_london = datetime.now(LONDON_TZ)
    train_params = {
        **PARAMS,
        "mode": "national-rail",
        "date": now_london.strftime("%Y%m%d"),
        "time": now_london.strftime("%H%M"),
        "timeIs": "Departing",
    }
    try:
        res = requests.get(journey_url, params=train_params, timeout=5)
        res.raise_for_status()
        j_res = res.json()
        clean_trains = []
        seen_deps = set()
        for j in j_res.get("journeys", []):
            rail_leg = next((leg for leg in j.get("legs", []) if leg.get("mode", {}).get("id") == "national-rail"), None)
            if rail_leg:
                dep_dt = datetime.fromisoformat(rail_leg["departureTime"])
                arr_dt = datetime.fromisoformat(rail_leg["arrivalTime"])
                dep_dt = dep_dt.astimezone(LONDON_TZ) if dep_dt.tzinfo else dep_dt.replace(tzinfo=LONDON_TZ)
                arr_dt = arr_dt.astimezone(LONDON_TZ) if arr_dt.tzinfo else arr_dt.replace(tzinfo=LONDON_TZ)
                
                if dep_dt not in seen_deps:
                    seen_deps.add(dep_dt)
                    mins = int((arr_dt - dep_dt).total_seconds() // 60)
                    clean_trains.append((dep_dt, arr_dt, mins))
        clean_trains.sort(key=lambda x: x[0])
        return clean_trains[:5]
    except Exception as e:
        st.error(f"Train error: {e}")
        return []

if direction.startswith("Outbound"):
    buses = get_bus_arrivals("490005448S")
    train_times = get_train_journeys(HAYES_STATION_ID, CATFORD_BRIDGE_ID)

    st.subheader("1. Bus 119 ➔ Club Gardens (Stop M)")
    if not buses:
        st.info("No live 119 buses reported.")
    else:
        for bus in buses[:4]:
            wait_mins = bus["timeToStation"] // 60
            wait_str = "Due" if wait_mins == 0 else f"{wait_mins} min"
            
            hayes_arr = now + timedelta(seconds=bus["timeToStation"], minutes=BUS_RIDE_MINS)
            ready_for_train = hayes_arr + timedelta(minutes=WALK_BUFFER_MINS)
            catchable = next((t for t in train_times if t[0] >= ready_for_train), None)
            
            if catchable:
                margin = int((catchable[0] - hayes_arr).total_seconds() // 60)
                match_html = f"<span class='badge-green'>✅ {catchable[0].strftime('%H:%M')} train ({margin}m gap)</span>"
            else:
                match_html = "<span style='color:#9ca3af;'>Later train</span>"

            st.markdown(f"""
                <div class="commute-card">
                    <div class="card-left">🚌 {wait_str}</div>
                    <div class="card-right">
                        <div>Arr Hayes <b>{hayes_arr.strftime('%H:%M')}</b></div>
                        {match_html}
                    </div>
                </div>
            """, unsafe_allow_html=True)

    st.subheader("2. Trains ➔ Hayes to Catford Bridge")
    if not train_times:
        st.info("No upcoming direct trains.")
    else:
        for dep_dt, arr_dt, duration in train_times[:4]:
            st.markdown(f"""
                <div class="commute-card train-card">
                    <div class="card-left">🚆 {dep_dt.strftime('%H:%M')}</div>
                    <div class="card-right">Arr Catford <b>{arr_dt.strftime('%H:%M')}</b> ({duration}m)</div>
                </div>
            """, unsafe_allow_html=True)

else:
    train_times = get_train_journeys(CATFORD_BRIDGE_ID, HAYES_STATION_ID)
    buses = get_bus_arrivals("490001145C")

    live_bus_times = [now + timedelta(seconds=b["timeToStation"]) for b in buses]

    st.subheader("1. Trains ➔ Catford Bridge to Hayes")
    if not train_times:
        st.info("No upcoming direct trains.")
    else:
        for dep_dt, arr_dt, duration in train_times[:4]:
            ready_for_bus = arr_dt + timedelta(minutes=WALK_BUFFER_MINS)
            catchable_bus = next((bt for bt in live_bus_times if bt >= ready_for_bus), None)

            if catchable_bus:
                margin = int((catchable_bus - arr_dt).total_seconds() // 60)
                bus_match_html = f"<span class='badge-green'>✅ {catchable_bus.strftime('%H:%M')} bus ({margin}m gap)</span>"
            else:
                bus_match_html = "<span style='color:#9ca3af;'>Live bus >30m out</span>"

            st.markdown(f"""
                <div class="commute-card train-card">
                    <div class="card-left">🚆 {dep_dt.strftime('%H:%M')}</div>
                    <div class="card-right">
                        <div>Arr Hayes <b>{arr_dt.strftime('%H:%M')}</b> ({duration}m)</div>
                        {bus_match_html}
                    </div>
                </div>
            """, unsafe_allow_html=True)

    st.subheader("2. Bus 119 ➔ Hayes Station (Stop C)")
    if not buses:
        st.info("No live 119 buses reported.")
    else:
        for bus in buses[:4]:
            mins = bus["timeToStation"] // 60
            time_str = "Due" if mins == 0 else f"{mins} min"
            bus_clock = (now + timedelta(seconds=bus["timeToStation"])).strftime('%H:%M')
            st.markdown(f"""
                <div class="commute-card">
                    <div class="card-left">🚌 {time_str}</div>
                    <div class="card-right">
                        <div>Departs <b>{bus_clock}</b></div>
                        <span style="color:#9ca3af;">Towards Bromley</span>
                    </div>
                </div>
            """, unsafe_allow_html=True)
