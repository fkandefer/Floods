# ---------------- hydro_stations.py (strona Streamlit) ----------------
import streamlit as st
from flood_monitoring.ui.components.map import create_stations_map, display_map
from flood_monitoring.ui.components.charts import display_station_charts
from flood_monitoring.ui.services.api_service import get_station_data, get_stations

st.sidebar.markdown("# Stacje Pomiarowe")
st.title("Stacje pomiarowe")

try:
    stations = get_stations()
    if not stations:
        st.warning("Brak danych o stacjach.")
        st.stop()

    # mapa
    m = create_stations_map(stations)
    display_map(m)

    station_names = [s["stacja"] for s in stations]
    selected_station = st.selectbox("Wybierz stację:", station_names)

    if selected_station:
        station = next(s for s in stations if s["stacja"] == selected_station)
        kod_stacji = str(station["kod_stacji"])        # ← KLUCZOWE: używamy kod_stacji
        measurements = get_station_data(kod_stacji)

        st.subheader(f"Pomiary stacji: {station['stacja']}")
        display_station_charts(measurements)

except Exception as e:
    st.error(f"Wystąpił błąd: {e}")
    st.info("Upewnij się, że backend jest uruchomiony i dostępny.")
