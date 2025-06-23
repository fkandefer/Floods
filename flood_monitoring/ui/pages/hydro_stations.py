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


status_legend = [
    ("below", "#1f78b4", "Poniżej (bardzo niski stan)"),
    ("belowOutdated", "#a6cee3", "Poniżej (dane nieaktualne)"),
    ("low", "#33a02c", "Niski"),
    ("lowOutdated", "#b2df8a", "Niski (dane nieaktualne)"),
    ("medium", "#ffeb3b", "Średni"),
    ("mediumOutdated", "#fff176", "Średni (dane nieaktualne)"),
    ("high", "#ff8c00", "Wysoki"),
    ("highOutated", "#ffb74d", "Wysoki (dane nieaktualne)"),
]

legend_html = """
<div style='padding:8px 0 8px 0;'>
<b>Status legend:</b><br>
""" + "".join(
    f"<div style='display:flex;align-items:center;margin-bottom:2px;'>"
    f"<div style='width:18px;height:18px;background:{color};border-radius:3px;margin-right:8px;border:1px solid #888;'></div>"
    f"<span style='font-size:13px'>{label}</span></div>"
    for _, color, label in status_legend
) + "</div>"

with col2:
    st.markdown(legend_html, unsafe_allow_html=True)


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