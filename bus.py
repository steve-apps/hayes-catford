import streamlit as st
import requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

APP_KEY = ""
PARAMS = {"app_key": APP_KEY} if APP_KEY else {}

LONDON_TZ = ZoneInfo("Europe/London")
BUS_RIDE_MINS = 7      # Typical 119 ride from Club Gardens (Stop M) to Hayes Station
WALK_BUFFER_MINS = 2   # Walk from Hayes bus stop onto the rail platform

st.set_page_config(page_title="My Commute", page_icon="🚆", layout="centered")

# --- PIXEL 6 PRO (412px) NATIVE MOBILE CARD CSS ---
st.markdown("""
    <style>
        /* Lock max width to Pixel 6 Pro viewport and push below Streamlit's top bar */
        .block-container {
            max-width: 412px !important;
            padding: 3.2rem 0.65rem 1.5rem 0.65rem !important;
            margin: 0 auto !important;
        }

        /* Hide Streamlit's top menu bar padding */
        header[data-testid="stHeader"] {
            height: 2.2rem !important;
        }
        h3 {
            font-size: 1rem !important;
            margin: 0.5rem 0 0.35rem 0 !important;
        }
        /* Custom compact row cards */
        .commute-card {
            display: flex;
            justify-content: space-between;
            align-items: center;
            background-color: #1e2127;
            color: #ffffff;
            padding: 8px 10px;
            border-radius: 8px;
            margin-bottom: 6px;
            border-left: 4px solid #e32017; /* London Bus Red */
            font-size: 13px;
            line-height: 1.3;
        }
        .train-card {
            border-left: 4px solid #00a4a7; /* Southeastern Teal */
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
        /* Compact radio buttons */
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

# --- DIRECTION TOGGLE ---
direction = st.radio(
    "Direction",
    ["Outbound (to Catford)", "Return (to Bromley)"],
    horizontal=True,
    label_visibility="collapsed"
)

HAYES_COORDS = "51.3758,0.0101"
CATFORD_COORDS = "51.4449,-0.0251"

def get_bus_arrivals(stop_id):
    bus_url = "/".join(["https:/", "api.tfl.gov.uk", "StopPoint", stop_id, "Arrivals"])
    try:
        response = requests.get(bus_url, params=PARAMS).json()
        bus_119 = [b for b in response if b.get("lineName") == "119"]
        bus_119.sort(key=lambda x: x["timeToStation"])
        return bus_119[:4]
    except Exception as e:
        st.error(f"Bus error: {e}")
        return []

def get_train_journeys(origin_coords, dest_coords):
    journey_url = "/".join(["https:/", "api.tfl.gov.uk", "Journey", "JourneyResults", origin_coords, "to", dest_coords])
    train_params = PARAMS.copy()
    train_params["mode"] = "national-rail"
    try:
        j_res = requests.get(journey_url, params=train_params).json()
        clean_trains = []
        for j in j_res.get("journeys", []):
            # Find the actual train leg (ignoring walking to/from platform)
            rail_leg = next((leg for leg in j.get("legs", []) if leg.get("mode", {}).get("id") == "national-rail"), None)
            if rail_leg:
                dep_dt = datetime.fromisoformat(rail_leg["departureTime"]).replace(tzinfo=LONDON_TZ)
                arr_dt = datetime.fromisoformat(rail_leg["arrivalTime"]).replace(tzinfo=LONDON_TZ)
                mins = int((arr_dt - dep_dt).total_seconds() // 60)
                clean_trains.append((dep_dt, arr_dt, mins))
        return clean_trains[:5]
    except Exception as e:
        st.error(f"Train error: {e}")
        return []


if direction.startswith("Outbound"):
    buses = get_bus_arrivals("490005448S")
    trains = get_train_journeys(HAYES_COORDS, CATFORD_COORDS)

    train_times = []
    for j in trains:
        dep_dt = datetime.fromisoformat(j["startDateTime"]).replace(tzinfo=LONDON_TZ)
        arr_dt = datetime.fromisoformat(j["arrivalDateTime"]).replace(tzinfo=LONDON_TZ)
        train_times.append((dep_dt, arr_dt, j["duration"]))

    st.subheader("1. Bus 119 ➔ Club Gardens (Stop M)")
    if not buses:
        st.info("No live 119 buses reported.")
    else:
        for bus in buses:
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
    st.subheader("1. Trains ➔ Catford Bridge to Hayes")
    trains = get_train_journeys(CATFORD_COORDS, HAYES_COORDS)
    if not trains:
        st.info("No upcoming direct trains.")
    else:
        for j in trains[:4]:
            dep = j["startDateTime"].split("T")[1][:5]
            arr = j["arrivalDateTime"].split("T")[1][:5]
            st.markdown(f"""
                <div class="commute-card train-card">
                    <div class="card-left">🚆 {dep}</div>
                    <div class="card-right">Arr Hayes <b>{arr}</b> ({j['duration']}m)</div>
                </div>
            """, unsafe_allow_html=True)

    st.subheader("2. Bus 119 ➔ Hayes Station (Stop C)")
    buses = get_bus_arrivals("490001145C")
    if not buses:
        st.info("No live 119 buses reported.")
    else:
        for bus in buses:
            mins = bus["timeToStation"] // 60
            time_str = "Due" if mins == 0 else f"{mins} min"
            st.markdown(f"""
                <div class="commute-card">
                    <div class="card-left">🚌 {time_str}</div>
                    <div class="card-right">To {bus['destinationName']}</div>
                </div>
            """, unsafe_allow_html=True)
