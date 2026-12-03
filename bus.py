import streamlit as st
import requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

APP_KEY = "YOUR_API_KEY_HERE"
PARAMS = {"app_key": APP_KEY} if APP_KEY and APP_KEY != "YOUR_API_KEY_HERE" else {}

# Set London timezone so clock math works accurately even when hosted online
LONDON_TZ = ZoneInfo("Europe/London")
BUS_RIDE_MINS = 7      # Typical 119 ride from Club Gardens (Stop M) to Hayes Station
WALK_BUFFER_MINS = 2   # Walk from Hayes bus stop onto the rail platform

st.set_page_config(page_title="My Commute: Hayes & Catford", page_icon="🚆")

direction = st.radio(
    "Select Direction:",
    ["Outbound: Club Gardens ➔ Catford Bridge", "Return: Catford Bridge ➔ Club Gardens"],
    horizontal=True
)

if st.button("🔄 Refresh Live Times"):
    st.rerun()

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
        st.error(f"Error fetching bus data: {e}")
        return []

def get_train_journeys(origin_coords, dest_coords):
    journey_url = "/".join(["https:/", "api.tfl.gov.uk", "Journey", "JourneyResults", origin_coords, "to", dest_coords])
    train_params = PARAMS.copy()
    train_params["mode"] = "national-rail"
    try:
        j_res = requests.get(journey_url, params=train_params).json()
        return j_res.get("journeys", [])[:5]
    except Exception as e:
        st.error(f"Error fetching train data: {e}")
        return []

now = datetime.now(LONDON_TZ)

if direction.startswith("Outbound"):
    buses = get_bus_arrivals("490005448S")
    trains = get_train_journeys(HAYES_COORDS, CATFORD_COORDS)

    # Parse upcoming train departure times into datetime objects
    train_times = []
    for j in trains:
        dep_dt = datetime.fromisoformat(j["startDateTime"]).replace(tzinfo=LONDON_TZ)
        arr_dt = datetime.fromisoformat(j["arrivalDateTime"]).replace(tzinfo=LONDON_TZ)
        train_times.append((dep_dt, arr_dt, j["duration"]))

    # --- LEG 1: BUS + ESTIMATED HAYES ARRIVAL ---
    st.subheader("1. Bus 119: Club Gardens (Stop M)")
    if not buses:
        st.info("No live 119 buses reported right now.")
    else:
        for bus in buses:
            wait_mins = bus["timeToStation"] // 60
            wait_str = "Due" if wait_mins == 0 else f"{wait_mins} min"
            
            # Calculate estimated arrival at Hayes Station
            hayes_arr = now + timedelta(seconds=bus["timeToStation"], minutes=BUS_RIDE_MINS)
            ready_for_train = hayes_arr + timedelta(minutes=WALK_BUFFER_MINS)
            
            # Find the first train you can catch after walking to the platform
            catchable = next((t for t in train_times if t[0] >= ready_for_train), None)
            
            col1, col2 = st.columns([1, 2])
            col1.metric(label="Bus in", value=wait_str)
            with col2:
                st.write(f"📍 Est. at Hayes Station: **{hayes_arr.strftime('%H:%M')}**")
                if catchable:
                    margin = int((catchable[0] - hayes_arr).total_seconds() // 60)
                    st.success(f"✅ Catches **{catchable[0].strftime('%H:%M')}** train ({margin} min transfer)")
                else:
                    st.caption("Checking later trains...")

    st.divider()

    # --- LEG 2: ALL UPCOMING TRAINS ---
    st.subheader("2. Trains: Hayes ➔ Catford Bridge")
    if not train_times:
        st.info("No upcoming direct trains found right now.")
    else:
        for dep_dt, arr_dt, duration in train_times[:4]:
            st.write(f"🚆 **Departs {dep_dt.strftime('%H:%M')}** ➔ Arrives {arr_dt.strftime('%H:%M')} ({duration} mins)")

else:
    # --- RETURN JOURNEY ---
    st.subheader("1. Trains: Catford Bridge ➔ Hayes")
    trains = get_train_journeys(CATFORD_COORDS, HAYES_COORDS)
    if not trains:
        st.info("No upcoming direct trains found right now.")
    else:
        for j in trains[:4]:
            dep = j["startDateTime"].split("T")[1][:5]
            arr = j["arrivalDateTime"].split("T")[1][:5]
            st.write(f"🚆 **Departs {dep}** ➔ Arrives Hayes **{arr}** ({j['duration']} mins)")

    st.divider()

    st.subheader("2. Bus 119: Hayes Station (Stop C)")
    buses = get_bus_arrivals("490001145C")
    if not buses:
        st.info("No live 119 buses reported right now.")
    else:
        for bus in buses:
            mins = bus["timeToStation"] // 60
            time_str = "Due" if mins == 0 else f"{mins} min"
            st.metric(label=f"119 to {bus['destinationName']}", value=time_str)
