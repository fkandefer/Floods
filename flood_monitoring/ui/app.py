"""
Główny plik aplikacji Streamlit
"""
# -*- coding: utf-8 -*-
# @title Strona Główna

import streamlit as st

# Konfiguracja strony dla lepszej wydajności
st.set_page_config(
    page_title="Flood Monitoring", 
    page_icon="💧", 
    layout="wide",
    initial_sidebar_state="expanded"
)

# Optymalizacje wydajności
if 'app_initialized' not in st.session_state:
    st.session_state.app_initialized = True
    # Wyczyść cache przy pierwszym uruchomieniu
    st.cache_data.clear()

home_page = st.Page("pages/home.py", title="Strona Główna", icon="🏠", default=True)
map_page = st.Page("pages/hydro_stations.py", title="Mapa Stacji Pomiarowych", icon="🌊")
table_page = st.Page("pages/station_table.py", title="Tabela Stacji Pomiarowych", icon="📊")

# Budujemy nawigację w sidebarze:
pages = [home_page, map_page, table_page]
selected = st.navigation(pages)

# Wykonujemy wybraną stronę:
selected.run()
