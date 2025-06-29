import streamlit as st
from datetime import date
import streamlit.components.v1 as components
from flood_monitoring.ui.components.map import create_stations_map, display_map
import time
from flood_monitoring.ui.components.map import create_stations_map, display_map, classify_water_level_status
from flood_monitoring.ui.components.charts import display_station_charts
from flood_monitoring.ui.services.api_service import get_station_data, get_stations, check_backend_health

# Sprawdź dostępność backendu
if not check_backend_health():
    st.error("❌ Backend nie jest dostępny. Upewnij się, że serwer jest uruchomiony.")
    st.info("Backend powinien być dostępny pod adresem: http://localhost:8000")
    st.stop()

col1, col2 = st.columns([8, 1.5])
with col2:
    selected_date = st.date_input("Wybierz datę pomiaru:", value=date.today())
    selected_date_str = selected_date.strftime("%Y-%m-%d")
    
    # Dodaj opcję wyłączenia heatmapy dla lepszej wydajności
    show_heatmap = st.checkbox("Pokaż heatmapę", value=False, help="Wyłącz dla lepszej wydajności")
    
    # Dodaj opcję wyboru rozdzielczości heatmapy
    if show_heatmap:
        heatmap_resolution = st.selectbox(
            "Rozdzielczość heatmapy:",
            options=[100, 150, 200, 250, 300],
            index=2,  # Domyślnie 200
            help="Wyższa rozdzielczość = lepsza dokładność, ale wolniejsze ładowanie"
        )
        st.caption(f"📊 Heatmapa: {heatmap_resolution}x{heatmap_resolution} pikseli")
    else:
        heatmap_resolution = 200  # Domyślna wartość
    
    # Dodaj opcję wyboru mapy bazowej
    base_map_style = st.selectbox(
        "Mapa bazowa:",
        options=["default", "satellite"],
        index=0,  # Domyślnie default
        format_func=lambda x: {
            "default": "Standardowa",
            "satellite": "Satelitarna"
        }[x],
        help="Wybierz styl mapy bazowej - 'Satelitarna' pokazuje rzeczywisty obraz terenu"
    )
    
    # Pokaż informację o wybranej mapie
    map_info_map = {
        "default": "🗺️ Standardowa mapa",
        "satellite": "🛰️ Mapa satelitarna"
    }
    st.caption(map_info_map[base_map_style])
    
    # Dodaj opcję filtrowania stacji
    show_only_warning = st.checkbox("Tylko ostrzeżenia/alarmy", value=False, help="Pokaż tylko stacje w stanie ostrzegawczym lub alarmowym")

status_legend = [
    ("below", "#1f78b4", "Ponizej (bardzo niski stan)"),
    ("low", "#33a02c", "Niski"),
    ("medium", "#ffeb3b", "Sredni"),
    ("high", "#ffa500", "Wysoki"),
    ("warning", "#ff6600", "Ostrzezenie"),
    ("alarm", "#d62728", "Alarm"),
]

legend_html = """
<div style='padding:8px 0 8px 0;'>
<b>Status poziomu wody:</b><br>
""" + "".join(
    f"<div style='display:flex;align-items:center;margin-bottom:2px;'>"
    f"<div style='width:18px;height:18px;background:{color};border-radius:3px;margin-right:8px;border:1px solid #888;'></div>"
    f"<span style='font-size:13px'>{label}</span></div>"
    for _, color, label in status_legend
) + "</div>"

with col2:
    st.markdown(legend_html, unsafe_allow_html=True)

# st.sidebar.markdown("# Stacje Pomiarowe")

# with st.sidebar:
#     with st.expander("⚙️ Zarządzanie Cache", expanded=False):
#         st.markdown("**Kontrola wydajności:**")

#         cache_info = get_cache_info()
#         if cache_info:
#             for cache_type, info in cache_info.items():
#                 cache_age_minutes = (
#                     time.time() - info.get('cached_at', 0)) / 60
#                 st.metric(
#                     f"Cache {cache_type}",
#                     f"{info.get('data_count', 0)} rekordów",
#                     f"{cache_age_minutes:.1f} min temu"
#                 )

#         col1, col2 = st.columns(2)
#         with col1:
#             if st.button("🗑️ Wyczyść cache", help="Wymuś ponowne pobranie danych"):
#                 clear_cache()
#                 st.rerun()

#         with col2:
#             if st.button("🔄 Odśwież dane", help="Odśwież stronę z czystym cache"):
#                 clear_cache()
#                 st.cache_data.clear()
#                 st.rerun()



try:
    start_time = time.time()

    with st.spinner("Ładowanie danych stacji..."):
        stations = get_stations(day=selected_date_str)

    load_time = time.time() - start_time

    st.success(f"✅ Załadowano {len(stations)} stacji w {load_time:.2f}s")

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
        high_risk = len([s for s in stations_with_status if s['status'] == 'high'])
        medium_risk = len([s for s in stations_with_status if s['status'] == 'medium'])
        low_risk = len([s for s in stations_with_status if s['status'] == 'low'])

        st.markdown("### 📊 Podsumowanie")

        metric_col1, metric_col2 = st.columns(2)
        with metric_col1:
            st.metric("Łącznie", total_stations)
            st.metric("🔴 Alarm", high_risk)
        with metric_col2:
            st.metric("🟠 Ostrzeż.", medium_risk)
            st.metric("🟢 Normal.", low_risk)
            
        # Pokaż wszystkie stacje bez filtrowania
        filtered_stations = stations_with_status
        
        # Filtruj stacje jeśli checkbox jest zaznaczony
        if show_only_warning:
            filtered_stations = [s for s in stations_with_status if s['status'] in ['high', 'medium']]
            
        # Pokaż informację o filtrowaniu
        if show_only_warning:
            st.info(f"Pokazuje tylko stacje w stanie ostrzegawczym/alarmowym ({len(filtered_stations)} z {total_stations})")

        st.markdown(f"### 📋 Lista stacji ({len(filtered_stations)})")

        # Dodaj wyszukiwanie stacji w sidebarze
        station_search = st.text_input(
            "🔍 Szukaj stacji:",
            placeholder="Nazwa stacji lub rzeki",
            key="sidebar_station_search"
        )
        
        # Filtruj stacje na podstawie wyszukiwania
        if station_search:
            search_filtered = []
            for station in filtered_stations:
                station_name = station.get('stacja', '').lower()
                river_name = station.get('rzeka', '').lower()
                search_term = station_search.lower()
                
                if search_term in station_name or search_term in river_name:
                    search_filtered.append(station)
            filtered_stations = search_filtered
            st.caption(f"Znaleziono {len(filtered_stations)} stacji")

        if len(filtered_stations) == 0:
            st.info("Brak stacji spełniających kryteria.")
        else:
            container = st.container(height=400)

            with container:
                for i, station in enumerate(filtered_stations):
                    status = station['status']
                    status_emoji = {'high': '🔴',
                                    'medium': '🟠', 'low': '🟢'}[status]
                    status_text = {
                        'high': 'ALARM',
                        'medium': 'OSTRZEZENIE',
                        'low': 'NORMALNY'
                    }[status]

                    station_name = station.get('stacja', 'Nieznana')
                    river = station.get('rzeka', 'Nieznana rzeka')
                    water_level = station.get('stan_wody', 'Brak danych')

                    button_text = f"{status_emoji} {station_name}"
                    button_help = f"Rzeka: {river}\nPoziom: {water_level} cm\nStatus: {status_text}"

                    button_key = f"sidebar_station_{i}_{station.get('kod_stacji', i)}"

                    if st.button(
                        button_text,
                        key=button_key,
                        use_container_width=True,
                        help=button_help,
                        type="secondary" if status != 'high' else "primary"
                    ):
                        # Reset cache przy wyborze nowej stacji
                        if 'charts_loaded' in st.session_state:
                            del st.session_state.charts_loaded
                        if 'cached_measurements' in st.session_state:
                            del st.session_state.cached_measurements
                        
                        st.session_state.selected_station = station
                        st.session_state.show_charts = True
                        st.success(f"Wybrano: {station_name}")
                        st.rerun()

                    if i < len(filtered_stations) - 1:
                        st.write("")
    with col1:
        st.title("🌊 Stacje pomiarowe")
        
        try:
            # Filtruj stacje na mapie jeśli checkbox jest zaznaczony
            map_stations = stations
            if show_only_warning:
                map_stations = [s for s in stations if classify_water_level_status(s) in ['high', 'medium']]
            
            # Pobierz wybraną stację z session_state
            selected_station_for_map = st.session_state.get('selected_station', None)
            
            m = create_stations_map(
                map_stations, 
                show_heatmap=show_heatmap, 
                heatmap_resolution=heatmap_resolution, 
                base_map_style=base_map_style,
                selected_station=selected_station_for_map
            )
            display_map(m)
        except Exception as map_error:
            st.error(f"Błąd podczas tworzenia mapy: {map_error}")
            st.info("Spróbuj wyłączyć heatmapę lub odświeżyć stronę")

    if hasattr(st.session_state, 'selected_station') and st.session_state.get('show_charts', False):
        selected_station = st.session_state.selected_station
        station_name = selected_station.get('stacja', 'Nieznana stacja')
        station_code = str(selected_station.get('kod_stacji', ''))
        status = selected_station.get('status', 'low')
        status_emoji = {'high': '🔴', 'medium': '🟠', 'low': '🟢'}[status]
        status_text = {
            'high': 'ALARM',
            'medium': 'OSTRZEZENIE',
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
            if not station_code:
                st.error("Brak kodu stacji - nie można pobrać danych")
            else:
                with st.spinner(f"Ładowanie danych dla stacji {station_name}..."):
                    measurements = get_station_data(station_code)
                if measurements:
                    display_station_charts(measurements)
                else:
                    st.warning("Brak danych pomiarowych dla tej stacji.")
        except Exception as chart_error:
            st.error(f"Błąd podczas ładowania danych: {chart_error}")


except Exception as e:
    st.error(f"Wystąpił błąd: {e}")
    st.info("Upewnij się, że backend jest uruchomiony i dostępny.")