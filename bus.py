import streamlit as st
import requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

APP_KEY = ""
PARAMS = {"app_key": APP_KEY} if APP_KEY else {}
LONDON_TZ = ZoneInfo("Europe/London")
BUS_RIDE_MINS = 7
WALK_BUFFER_MINS = 2

HAYES_ID, CATFORD_ID = "910GHAYES", "910GCTFD"
HAYES_COORDS, CATFORD_COORDS = "51.3758,0.0101", "51.4449,-0.0251"

st.set_page_config(page_title="My Commute", page_icon="🚆", layout="centered")

st.markdown("""<style>
.block-container{max-width:412px!important;padding:3.2rem .65rem 1.5rem .65rem!important;margin:0 auto!important}
header[data-testid="stHeader"]{height:2.2rem!important}
h3{font-size:1rem!important;margin:.5rem 0 .35rem 0!important}
.commute-card{display:flex;justify-content:space-between;align-items:center;background:#1e2127;color:#fff;padding:8px 10px;border-radius:8px;margin-bottom:6px;border-left:4px solid #e32017;font-size:13px;line-height:1.3}
.train-card{border-left:4px solid #00a4a7}
.card-left{font-weight:700;font-size:15px;min-width:62px}
.card-right{text-align:right;font-size:12.5px}
.badge-green{background:#14532d;color:#86efac;padding:2px 6px;border-radius:4px;font-weight:600;display:inline-block;margin-top:2px}
div[role="radiogroup"] label{font-size:13px!important}
</style>""", unsafe_allow_html=True)

now = datetime.now(LONDON_TZ)

st.markdown(f'<div style="display:flex;justify-content:space-between;align-items:center;background:#111317;padding:6px 10px;border-radius:8px;margin-bottom:8px;border:1px solid #2d3139"><span style="font-size:13px;color:#9ca3af">London Time</span><span style="font-size:16px;font-weight:700;color:#fff">🕒 {now.strftime("%H:%M:%S")}</span></div>', unsafe_allow_html=True)

if st.button("🔄 Refresh Live Times", use_container_width=True):
    st.rerun()

default_index = 1 if (now.hour >= 22 or now.hour < 4) else 0
direction = st.radio("Direction", ["Outbound (to Catford)", "Return (to Bromley)"], index=default_index, horizontal=True, label_visibility="collapsed")

def get_bus_arrivals(stop_id):
    url = "/".join(["https:/", "api.tfl.gov.uk", "StopPoint", stop_id, "Arrivals"])
    try:
        res = requests.get(url, params=PARAMS).json()
        b119 = [b for b in res if b.get("lineName") == "119"]
        b119.sort(key=lambda x: x["timeToStation"])
        return b119[:5]
    except Exception as e:
        st.error(f"Bus error: {e}")
        return []

def fetch_journeys(origin, dest, t_now):
    url = "/".join(["https:/", "api.tfl.gov.uk", "Journey", "JourneyResults", origin, "to", dest])
    p = {**PARAMS, "mode": "national-rail,replacement-bus,coach", "date": t_now.strftime("%Y%m%d"), "time": t_now.strftime("%H%M"), "timeIs": "Departing", "walkingSpeed": "fast"}
    return requests.get(url, params=p).json().get("journeys", [])

def get_train_journeys(origin_id, dest_id, fb_orig, fb_dest):
    t_now = datetime.now(LONDON_TZ)
    try:
        # Query both station IDs and street coordinates so replacement buses outside the station aren't missed
        journeys = fetch_journeys(origin_id, dest_id, t_now) + fetch_journeys(fb_orig, fb_dest, t_now)
        clean, seen = [], set()
        for j in journeys:
            leg = next((l for l in j.get("legs", []) if l.get("mode", {}).get("id") in ("national-rail", "replacement-bus", "coach")), None)
            if leg:
                dep = datetime.fromisoformat(leg["departureTime"]).astimezone(LONDON_TZ)
                arr = datetime.fromisoformat(leg["arrivalTime"]).astimezone(LONDON_TZ)
                mode_id = leg.get("mode", {}).get("id")
                is_rep = mode_id != "national-rail"
                label = "Rail Bus" if is_rep else (leg.get("routeOptions", [{}])[0].get("name") or "Southeastern")
                if dep >= (t_now - timedelta(minutes=1)) and dep not in seen:
                    seen.add(dep)
                    clean.append((dep, arr, int((arr - dep).total_seconds() // 60), is_rep, label))
        clean.sort(key=lambda x: x[0])
        return clean[:4]
    except Exception as e:
        st.error(f"Train error: {e}")
        return []

if direction.startswith("Outbound"):
    buses = get_bus_arrivals("490005448S")
    trains = get_train_journeys(HAYES_ID, CATFORD_ID, HAYES_COORDS, CATFORD_COORDS)

    st.subheader("1. Bus 119 ➔ Club Gardens (Stop M)")
    if not buses:
        st.info("No live 119 buses reported.")
    for bus in buses[:4]:
        w = bus["timeToStation"] // 60
        w_str = "Due" if w == 0 else f"{w} min"
        h_arr = now + timedelta(seconds=bus["timeToStation"], minutes=BUS_RIDE_MINS)
        catch = next((t for t in trains if t[0] >= h_arr + timedelta(minutes=WALK_BUFFER_MINS)), None)
        m_html = f"<span class='badge-green'>✅ {catch[0].strftime('%H:%M')} ({int((catch[0] - h_arr).total_seconds() // 60)}m gap)</span>" if catch else "<span style='color:#9ca3af'>Later service</span>"
        st.markdown(f'<div class="commute-card"><div class="card-left">🚌 {w_str}</div><div class="card-right"><div>Arr Hayes <b>{h_arr.strftime("%H:%M")}</b></div>{m_html}</div></div>', unsafe_allow_html=True)

    st.subheader("2. Trains ➔ Hayes to Catford Bridge")
    if not trains:
        st.info("No upcoming direct trains.")
    for dep, arr, dur, is_rep, label in trains[:4]:
        in_m = max(0, int((dep - now).total_seconds() // 60))
        icon = "🚌" if is_rep else "🚆"
        st.markdown(f'<div class="commute-card train-card"><div class="card-left">{icon} {dep.strftime("%H:%M")}</div><div class="card-right"><div>Arr Catford <b>{arr.strftime("%H:%M")}</b> ({dur}m)</div><div style="color:#9ca3af;font-size:11.5px">{label} • {"Due" if in_m == 0 else f"in {in_m}m"}</div></div></div>', unsafe_allow_html=True)

else:
    trains = get_train_journeys(CATFORD_ID, HAYES_ID, CATFORD_COORDS, HAYES_COORDS)
    buses = get_bus_arrivals("490001145C")
    live_b = [now + timedelta(seconds=b["timeToStation"]) for b in buses]

    st.subheader("1. Trains ➔ Catford Bridge to Hayes")
    if not trains:
        st.info("No upcoming direct trains.")
    for dep, arr, dur, is_rep, label in trains[:4]:
        in_m = max(0, int((dep - now).total_seconds() // 60))
        icon = "🚌" if is_rep else "🚆"
        catch_b = next((bt for bt in live_b if bt >= arr + timedelta(minutes=WALK_BUFFER_MINS)), None)
        b_html = f"<span class='badge-green'>✅ {catch_b.strftime('%H:%M')} bus ({int((catch_b - arr).total_seconds() // 60)}m gap)</span>" if catch_b else "<span style='color:#9ca3af'>Live bus >30m out</span>"
        st.markdown(f'<div class="commute-card train-card"><div class="card-left">{icon} {dep.strftime("%H:%M")}</div><div class="card-right"><div>Arr Hayes <b>{arr.strftime("%H:%M")}</b> ({dur}m)</div><div style="color:#9ca3af;font-size:11.5px">{label} • {"Due" if in_m == 0 else f"in {in_m}m"}</div>{b_html}</div></div>', unsafe_allow_html=True)

    st.subheader("2. Bus 119 ➔ Hayes Station (Stop C)")
    if not buses:
        st.info("No live 119 buses reported.")
    for bus in buses[:4]:
        m = bus["timeToStation"] // 60
        b_clk = (now + timedelta(seconds=bus["timeToStation"])).strftime("%H:%M")
        st.markdown(f'<div class="commute-card"><div class="card-left">🚌 {"Due" if m == 0 else f"{m} min"}</div><div class="card-right"><div>Departs <b>{b_clk}</b></div><div style="color:#9ca3af;font-size:11.5px">To {bus["destinationName"]}</div></div></div>', unsafe_allow_html=True)
