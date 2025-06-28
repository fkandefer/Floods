import streamlit as st
import time
from flood_monitoring.ui.components.map import create_stations_map, display_map, classify_water_level_status
from datetime import date
import streamlit.components.v1 as components
from flood_monitoring.ui.components.map import create_stations_map, display_map
from flood_monitoring.ui.components.charts import display_station_charts
from flood_monitoring.ui.services.api_service import get_station_data, get_stations, clear_cache, get_cache_info

st.sidebar.markdown("# Stacje Pomiarowe")

with st.sidebar:
    with st.expander("⚙️ Zarządzanie Cache", expanded=False):
        st.markdown("**Kontrola wydajności:**")

        cache_info = get_cache_info()
        if cache_info:
            for cache_type, info in cache_info.items():
                cache_age_minutes = (
                    time.time() - info.get('cached_at', 0)) / 60
                st.metric(
                    f"Cache {cache_type}",
                    f"{info.get('data_count', 0)} rekordów",
                    f"{cache_age_minutes:.1f} min temu"
                )

        col1, col2 = st.columns(2)
        with col1:
            if st.button("🗑️ Wyczyść cache", help="Wymuś ponowne pobranie danych"):
                clear_cache()
                st.rerun()

        with col2:
            if st.button("🔄 Odśwież dane", help="Odśwież stronę z czystym cache"):
                clear_cache()
                st.cache_data.clear()
                st.rerun()

st.title("🌊 Stacje pomiarowe")

try:
    start_time = time.time()

    with st.spinner("Ładowanie danych stacji..."):
        stations = get_stations()

    load_time = time.time() - start_time

    if not stations:
        st.warning("Brak danych o stacjach.")
        st.stop()

    st.success(f"✅ Załadowano {len(stations)} stacji w {load_time:.2f}s")

    with st.sidebar:
        st.markdown("---")
        st.markdown("### 📈 Wydajność")
        st.metric("Czas ładowania", f"{load_time:.2f}s")
        if load_time < 1.0:
            st.success("🚀 Szybkie ładowanie (prawdopodobnie z cache)")
        elif load_time < 3.0:
            st.info("⏱️ Średnie ładowanie")
        else:
            st.warning("🐌 Wolne ładowanie (może wymagać optymalizacji)")

    stations_with_status = []
    for station in stations:
        status = classify_water_level_status(station)
        station_copy = station.copy()
        station_copy['status'] = status
        station_copy['status_priority'] = {
            'high': 3, 'medium': 2, 'low': 1}[status]
        stations_with_status.append(station_copy)

    with st.sidebar:
        total_stations = len(stations_with_status)
        high_risk = len(
            [s for s in stations_with_status if s['status'] == 'high'])
        medium_risk = len(
            [s for s in stations_with_status if s['status'] == 'medium'])
        low_risk = len(
            [s for s in stations_with_status if s['status'] == 'low'])

        st.markdown("### 📊 Podsumowanie")

        metric_col1, metric_col2 = st.columns(2)
        with metric_col1:
            st.metric("Łącznie", total_stations)
            st.metric("🔴 Alarm", high_risk)
        with metric_col2:
            st.metric("🟠 Ostrzeż.", medium_risk)
            st.metric("🟢 Normal.", low_risk)

        filtered_stations = stations_with_status

        st.markdown(f"### 📋 Lista stacji ({len(filtered_stations)})")

        if len(filtered_stations) == 0:
            st.info("Brak stacji spełniających kryteria wyszukiwania.")
            st.markdown("**Spróbuj:**")
            st.markdown("- Zmienić filtr statusu")
            st.markdown("- Wyczyścić pole wyszukiwania")
            st.markdown("- Sprawdzić pisownię")
        else:
            container = st.container(height=400)

            with container:
                for i, station in enumerate(filtered_stations):
                    status = station['status']
                    status_emoji = {'high': '🔴',
                                    'medium': '🟠', 'low': '🟢'}[status]
                    status_text = {
                        'high': 'ALARM',
                        'medium': 'OSTRZEŻENIE',
                        'low': 'NORMALNY'
                    }[status]

                    station_name = station.get('stacja', 'Nieznana')
                    river = station.get('rzeka', 'Nieznana rzeka')
                    water_level = station.get('stan_wody', 'Brak danych')

                    button_text = f"{status_emoji} {station_name}"
                    button_help = f"Rzeka: {river}\nPoziom: {water_level} cm\nStatus: {status_text}"

                    button_key = f"sidebar_station_{i}_{station.get('station_code', i)}"

                    if st.button(
                        button_text,
                        key=button_key,
                        use_container_width=True,
                        help=button_help,
                        type="secondary" if status != 'high' else "primary"
                    ):
                        st.session_state.selected_station = station
                        st.session_state.show_charts = True
                        st.success(f"Wybrano: {station_name}")
                        st.rerun()

                    if i < len(filtered_stations) - 1:
                        st.write("")

    m = create_stations_map(stations)
    display_map(m)

    if hasattr(st.session_state, 'selected_station') and st.session_state.get('show_charts', False):
        selected_station = st.session_state.selected_station
        station_name = selected_station.get('stacja', 'Nieznana stacja')
        station_code = str(selected_station.get('station_code', ''))
        status = selected_station.get('status', 'low')
        status_emoji = {'high': '🔴', 'medium': '🟠', 'low': '🟢'}[status]
        status_text = {
            'high': 'ALARM',
            'medium': 'OSTRZEŻENIE',
            'low': 'NORMALNY'
        }[status]

        col1, col2 = st.columns([4, 1])
        with col1:
            st.subheader(f"📊 {status_emoji} Pomiary stacji: {station_name}")
            st.caption(
                f"Status: {status_text} | Rzeka: {selected_station.get('rzeka', 'Nieznana')}")
        with col2:
            if st.button("🗙 Ukryj wykresy", key="hide_charts_button"):
                st.session_state.show_charts = False
                st.rerun()

        try:
            measurements = get_station_data(station_code)
            if measurements:
                display_station_charts(measurements)
            else:
                st.warning("Brak danych pomiarowych dla tej stacji.")
        except Exception as chart_error:
            st.error(f"Błąd podczas ładowania danych: {chart_error}")
    else:
        station_names = [s["stacja"] for s in stations]
        selected_station_name = st.selectbox(
            "Lub wybierz stację z listy:", [""] + station_names)

        if selected_station_name:
            station = next(
                s for s in stations if s["stacja"] == selected_station_name)
            station_code = str(station["kod_stacji"])
            measurements = get_station_data(station_code)

            st.subheader(f"Pomiary stacji: {station['stacja']}")
            display_station_charts(measurements)


except Exception as e:
    st.error(f"Wystąpił błąd: {e}")
    st.info("Upewnij się, że backend jest uruchomiony i dostępny.")