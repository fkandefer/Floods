import streamlit as st
from datetime import date
from flood_monitoring.ui.services.api_service import get_stations, check_backend_health
from flood_monitoring.ui.components.map import classify_water_level_status
import pandas as pd
import numpy as np

# Dodaj custom CSS dla lepszego wyglądu
st.markdown("""
<style>
.station-table-header {
    background: linear-gradient(90deg, #1e3c72 0%, #2a5298 100%);
    padding: 1.5rem;
    border-radius: 10px;
    color: white;
    text-align: center;
    margin-bottom: 2rem;
}
.metric-card {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    padding: 1rem;
    border-radius: 8px;
    text-align: center;
    margin-bottom: 1rem;
}
.filter-section {
    background-color: #f8f9fa;
    padding: 1rem;
    border-radius: 8px;
    border-left: 4px solid #1e3c72;
    margin-bottom: 1rem;
}
</style>
""", unsafe_allow_html=True)

# Nagłówek strony
st.markdown("""
<div class="station-table-header">
    <h1>📊 Tabela Stacji Pomiarowych</h1>
    <p style="font-size: 1.1rem; margin-top: 0;">Przegląd wszystkich stacji hydrologicznych w Polsce</p>
</div>
""", unsafe_allow_html=True)

# Sprawdź dostępność backendu
if not check_backend_health():
    st.error("❌ Backend nie jest dostępny. Upewnij się, że serwer jest uruchomiony.")
    st.info("Backend powinien być dostępny pod adresem: http://localhost:8000")
    st.stop()

# Kontrolki filtrowania
col1, col2, col3, col4 = st.columns(4)

with col1:
    selected_date = st.date_input("📅 Data pomiaru:", value=date.today())
    selected_date_str = selected_date.strftime("%Y-%m-%d")

with col2:
    status_filter = st.selectbox(
        "🚨 Status wody:",
        options=["Wszystkie", "Alarm", "Ostrzeżenie", "Normalny"],
        index=0
    )

with col3:
    # Początkowo pusty filtr województwa - zostanie zaktualizowany po załadowaniu danych
    wojewodztwa_options = st.session_state.get('wojewodztwa_options', ["Wszystkie"])
    wojewodztwo_filter = st.selectbox(
        "🏛️ Województwo:",
        options=wojewodztwa_options,
        index=0,
        key="wojewodztwo_filter"
    )

with col4:
    search_term = st.text_input("🔍 Szukaj stacji:", placeholder="Nazwa stacji lub rzeki")

try:
    with st.spinner("🔄 Ładowanie danych stacji..."):
        stations = get_stations(day=selected_date_str)
    
    if not stations:
        st.warning("⚠️ Brak danych o stacjach dla wybranej daty.")
        st.stop()

    # Przygotuj dane
    df = pd.DataFrame(stations)
    
    # Dodaj status wody - naprawiona funkcja
    def get_station_status(row):
        station_dict = row.to_dict()
        return classify_water_level_status(station_dict)
    
    df['status_water'] = df.apply(get_station_status, axis=1)
    
    # Mapuj status na polskie nazwy - naprawione mapowanie
    status_texts = []
    status_displays = []
    
    for status in df['status_water']:
        if status == 'high':
            status_texts.append('Alarm')
            status_displays.append('🔴 Alarm')
        elif status == 'medium':
            status_texts.append('Ostrzeżenie')
            status_displays.append('🟠 Ostrzeżenie')
        else:  # low
            status_texts.append('Normalny')
            status_displays.append('🟢 Normalny')
    
    df['status_text'] = status_texts
    df['status_display'] = status_displays
    
    # Mapowanie kodów TERYT województw na nazwy
    wojewodztwa_mapping = {
        "02": "Dolnośląskie",
        "04": "Kujawsko-pomorskie", 
        "06": "Lubelskie",
        "08": "Lubuskie",
        "10": "Łódzkie",
        "12": "Małopolskie",
        "14": "Mazowieckie",
        "16": "Opolskie",
        "18": "Podkarpackie",
        "20": "Podlaskie",
        "22": "Pomorskie",
        "24": "Śląskie",
        "26": "Świętokrzyskie",
        "28": "Warmińsko-mazurskie",
        "30": "Wielkopolskie",
        "32": "Zachodniopomorskie"
    }
    
    # Konwertuj numery województw na nazwy
    if 'wojewodztwo' in df.columns:
        wojewodztwa_nazwy = []
        for woj in df['wojewodztwo']:
            if pd.isna(woj):
                wojewodztwa_nazwy.append('Nieznane')
            else:
                wojewodztwa_nazwy.append(wojewodztwa_mapping.get(woj, 'Nieznane'))
        df['wojewodztwo'] = wojewodztwa_nazwy
    
    # Aktualizuj opcje województw w filtrze jeśli to pierwsze ładowanie
    if 'wojewodztwa_loaded' not in st.session_state and 'wojewodztwo' in df.columns:
        st.session_state.wojewodztwa_loaded = True
        st.session_state.wojewodztwa_options = ["Wszystkie"] + sorted(df['wojewodztwo'].dropna().unique().tolist())
        st.rerun()

    # Filtruj dane
    filtered_df = df.copy()
    
    # Filtrowanie po statusie
    if status_filter != "Wszystkie":
        status_map_reverse = {'Alarm': 'high', 'Ostrzeżenie': 'medium', 'Normalny': 'low'}
        filtered_df = filtered_df[filtered_df['status_water'] == status_map_reverse[status_filter]]
    
    # Filtrowanie po województwie
    if wojewodztwo_filter != "Wszystkie" and 'wojewodztwo' in filtered_df.columns:
        filtered_df = filtered_df[filtered_df['wojewodztwo'] == wojewodztwo_filter]
    
    # Filtrowanie po wyszukiwaniu - naprawione dla pandas
    if search_term:
        # Konwertuj kolumny na string przed wyszukiwaniem
        stacja_str = filtered_df['stacja'].astype(str)
        rzeka_str = filtered_df['rzeka'].astype(str)
        
        search_mask = (
            stacja_str.str.contains(search_term, case=False, na=False) |
            rzeka_str.str.contains(search_term, case=False, na=False)
        )
        filtered_df = filtered_df[search_mask]

    # Statystyki
    total_stations = len(filtered_df)
    high_risk = len(filtered_df[filtered_df['status_water'] == 'high'])
    medium_risk = len(filtered_df[filtered_df['status_water'] == 'medium'])
    low_risk = len(filtered_df[filtered_df['status_water'] == 'low'])

    # Wyświetl statystyki
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.markdown(f"""
        <div class="metric-card">
            <h3>📊 Łącznie</h3>
            <h2>{total_stations}</h2>
            <p>stacji</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown(f"""
        <div class="metric-card">
            <h3>🔴 Alarm</h3>
            <h2>{high_risk}</h2>
            <p>stacji</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        st.markdown(f"""
        <div class="metric-card">
            <h3>🟠 Ostrzeżenie</h3>
            <h2>{medium_risk}</h2>
            <p>stacji</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col4:
        st.markdown(f"""
        <div class="metric-card">
            <h3>🟢 Normalny</h3>
            <h2>{low_risk}</h2>
            <p>stacji</p>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")

    # Przygotuj kolumny do wyświetlenia
    display_columns = {
        "stacja": "🏛️ Nazwa stacji",
        "rzeka": "🌊 Rzeka", 
        "kod_stacji": "🔢 Kod stacji",
        "stan_wody": "📏 Poziom wody [cm]",
        "status_display": "🚨 Status",
        "wojewodztwo": "🏛️ Województwo",
        "km_rzeki": "📍 km rzeki",
        "alarm": "🔴 Poziom alarmowy [cm]",
        "ostrzezenie": "🟠 Poziom ostrzeżenia [cm]",
        "diff_do_alarmu": "📊 Do alarmu [cm]",
        "diff_do_ostrzezenia": "📊 Do ostrzeżenia [cm]",
        "zerowy_wskaznik": "📐 Wsk. zerowy [m n.p.m.]"
    }
    
    # Filtruj kolumny tylko do tych, które istnieją w danych
    available_columns = [col for col in display_columns.keys() if col in filtered_df.columns]
    available_columns_dict = {k: v for k, v in display_columns.items() if k in available_columns}
    
    # Wybierz kolumny do wyświetlenia
    st.markdown("### 📋 Wybierz kolumny do wyświetlenia:")
    selected_columns = st.multiselect(
        "Kolumny:",
        options=list(available_columns_dict.keys()),
        default=["stacja", "rzeka", "stan_wody", "status_display", "wojewodztwo"],
        format_func=lambda x: available_columns_dict[x]
    )
    
    if not selected_columns:
        st.warning("Wybierz przynajmniej jedną kolumnę do wyświetlenia.")
        st.stop()
    
    # Przygotuj finalny DataFrame
    df_display = filtered_df[selected_columns].copy()
    
    # Zmień nazwy kolumn
    column_mapping = {col: available_columns_dict[col] for col in selected_columns}
    df_display = df_display.rename(columns=column_mapping)
    
    # Sortowanie
    st.markdown("### 🔄 Sortowanie:")
    sort_column = st.selectbox(
        "Sortuj według:",
        options=selected_columns,
        format_func=lambda x: available_columns_dict[x],
        index=0
    )
    
    sort_ascending = st.checkbox("Sortuj rosnąco", value=True)
    
    if sort_column:
        sort_column_name = available_columns_dict[sort_column]
        df_display = df_display.sort_values(
            by=sort_column_name, 
            ascending=sort_ascending
        )
    
    # Wyświetl tabelę
    st.markdown(f"### 📊 Tabela stacji ({len(df_display)} wyników)")
    
    # Wyświetl tabelę z lepszym formatowaniem
    st.dataframe(
        df_display,
        use_container_width=True,
        height=600,
        column_config={
            "📏 Poziom wody [cm]": st.column_config.NumberColumn(
                "📏 Poziom wody [cm]",
                help="Aktualny poziom wody w centymetrach",
                format="%.1f cm"
            ),
            "🔴 Poziom alarmowy [cm]": st.column_config.NumberColumn(
                "🔴 Poziom alarmowy [cm]",
                help="Próg alarmowy w centymetrach",
                format="%.1f cm"
            ),
            "🟠 Poziom ostrzeżenia [cm]": st.column_config.NumberColumn(
                "🟠 Poziom ostrzeżenia [cm]",
                help="Próg ostrzeżenia w centymetrach", 
                format="%.1f cm"
            ),
            "📍 km rzeki": st.column_config.NumberColumn(
                "📍 km rzeki",
                help="Kilometr rzeki",
                format="%.1f km"
            ),
            "📐 Wsk. zerowy [m n.p.m.]": st.column_config.NumberColumn(
                "📐 Wsk. zerowy [m n.p.m.]",
                help="Wskaznik zerowy w metrach nad poziomem morza",
                format="%.2f m n.p.m."
            )
        }
    )
    
    # Eksport danych
    st.markdown("### 💾 Eksport danych:")
    col1, col2 = st.columns(2)
    
    with col1:
        csv_data = df_display.to_csv(index=False, encoding='utf-8-sig')
        st.download_button(
            label="📥 Pobierz CSV",
            data=csv_data,
            file_name=f"stacje_pomiarowe_{selected_date_str}.csv",
            mime="text/csv"
        )
    
    with col2:
        # Sprawdź czy openpyxl jest dostępny
        try:
            import openpyxl
            from io import BytesIO
            
            # Utwórz buffer dla pliku Excel
            buffer = BytesIO()
            df_display.to_excel(buffer, index=False, engine='openpyxl')
            buffer.seek(0)
            
            excel_data = buffer.getvalue()
            st.download_button(
                label="📥 Pobierz Excel",
                data=excel_data,
                file_name=f"stacje_pomiarowe_{selected_date_str}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
        except ImportError:
            pass

except Exception as e:
    st.error(f"❌ Wystąpił błąd: {e}")
    st.info("Upewnij się, że backend jest uruchomiony i dostępny.")
    
    # Pokaż szczegóły błędu w trybie debug
    with st.expander("🔍 Szczegóły błędu"):
        st.exception(e)