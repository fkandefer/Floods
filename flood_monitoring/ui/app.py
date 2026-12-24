"""
Main Streamlit application file
"""
# -*- coding: utf-8 -*-
# @title Home Page

import streamlit as st

# Page configuration for better performance
st.set_page_config(
    page_title="Flood Monitoring", 
    page_icon="💧", 
    layout="wide",
    initial_sidebar_state="expanded"
)

# Performance optimisations
if 'app_initialized' not in st.session_state:
    st.session_state.app_initialized = True
    # Clear the cache on first run
    st.cache_data.clear()

home_page = st.Page("pages/home.py", title="Strona Główna", icon="🏠", default=True)
map_page = st.Page("pages/hydro_stations.py", title="Mapa Stacji Pomiarowych", icon="🌊")
table_page = st.Page("pages/station_table.py", title="Tabela Stacji Pomiarowych", icon="📊")

# Build the sidebar navigation:
pages = [home_page, map_page, table_page]
selected = st.navigation(pages)

# Run the selected page:
selected.run()
