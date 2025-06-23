# ---------------- hydro_stations.py (strona Streamlit) ----------------
import streamlit as st
from datetime import date
import streamlit.components.v1 as components
from flood_monitoring.ui.components.map import create_stations_map, display_map
from flood_monitoring.ui.components.charts import display_station_charts
from flood_monitoring.ui.services.api_service import get_station_data, get_stations

col1, col2 = st.columns([8, 1.5])
with col2:
    selected_date = st.date_input("Wybierz datę pomiaru:", value=date.today())
    selected_date_str = selected_date.strftime("%Y-%m-%d")




try:
    stations = get_stations(day=selected_date_str)
    if not stations:
        st.warning("Brak danych o stacjach.")
        st.stop()
    with col1:
        st.title("Stacje pomiarowe")
        if stations:
            m = create_stations_map(stations)
            display_map(m)

    station_names = [s["stacja"] for s in stations]
    selected_station = st.selectbox("Wybierz stację:", station_names)

    if selected_station:
        station = next(s for s in stations if s["stacja"] == selected_station)
        kod_stacji = str(station["kod_stacji"])
        measurements = get_station_data(kod_stacji)

        st.subheader(f"Pomiary stacji: {station['stacja']}")
        display_station_charts(measurements)

except Exception as e:
    st.error(f"Wystąpił błąd: {e}")
    st.info("Upewnij się, że backend jest uruchomiony i dostępny.")