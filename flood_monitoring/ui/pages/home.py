import streamlit as st
from datetime import datetime

# Nagłówek z gradientem
st.markdown("""
<style>
.main-header {
    background: linear-gradient(90deg, #1e3c72 0%, #2a5298 100%);
    padding: 2rem;
    border-radius: 10px;
    color: white;
    text-align: center;
    margin-bottom: 2rem;
}
.feature-card {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    padding: 1.5rem;
    border-radius: 10px;
    border-left: 4px solid #1e3c72;
    box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    margin-bottom: 1rem;
    color: white;
}
.stats-card {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    padding: 1.5rem;
    border-radius: 10px;
    text-align: center;
}
</style>
""", unsafe_allow_html=True)

# Główny nagłówek
st.markdown("""
<div class="main-header">
    <h1>🌊 System Monitorowania Zagrożeń Powodziowych</h1>
    <p style="font-size: 1.2rem; margin-top: 0;">Real-time monitoring stanu wód w Polsce</p>
</div>
""", unsafe_allow_html=True)

# Statystyki w czasie rzeczywistym
col1, col2, col3, col4 = st.columns(4)

with col1:
    st.markdown("""
    <div class="stats-card">
        <h3>📊 Stacje</h3>
        <h2>150+</h2>
        <p>Aktywne punkty pomiarowe</p>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown("""
    <div class="stats-card">
        <h3>🌡️ Monitoring</h3>
        <h2>Dziennie</h2>
        <p>Pomiary raz dziennie</p>
    </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown("""
    <div class="stats-card">
        <h3>📈 Dane</h3>
        <h2>IMGW</h3>
        <p>Oficjalne źródło</p>
    </div>
    """, unsafe_allow_html=True)

with col4:
    st.markdown("""
    <div class="stats-card">
        <h3>⚡ Wydajność</h3>
        <h2>Cache</h2>
        <p>Optymalizacja</p>
    </div>
    """, unsafe_allow_html=True)

st.markdown("---")

# Główne funkcjonalności
st.markdown("## 🚀 Główne funkcjonalności")

col1, col2 = st.columns(2)

with col1:
    st.markdown("""
    <div class="feature-card">
        <h3>🗺️ Interaktywna mapa</h3>
        <p>• Przeglądaj stacje pomiarowe na mapie</p>
        <p>• Heatmapa poziomu wody</p>
        <p>• Filtrowanie stacji w stanie alarmowym</p>
        <p>• Kliknij stację aby zobaczyć szczegóły</p>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("""
    <div class="feature-card">
        <h3>📊 Wykresy i analizy</h3>
        <p>• Wykresy poziomu wody w czasie</p>
        <p>• Dane historyczne</p>
        <p>• Porównanie z poziomami alarmowymi</p>
        <p>• Eksport danych</p>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown("""
    <div class="feature-card">
        <h3>📋 Tabela stacji</h3>
        <p>• Pełna lista wszystkich stacji</p>
        <p>• Sortowanie i filtrowanie</p>
        <p>• Status każdej stacji</p>
        <p>• Szczegółowe informacje</p>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("""
    <div class="feature-card">
        <h3>⚡ Optymalizacje</h3>
        <p>• Cache'owanie danych (10 min)</p>
        <p>• Lazy loading wykresów</p>
        <p>• Opcja wyłączenia heatmapy</p>
        <p>• Szybkie ładowanie</p>
    </div>
    """, unsafe_allow_html=True)

st.markdown("---")

# Jak rozpocząć
st.markdown("## 🎯 Jak rozpocząć?")

col1, col2, col3 = st.columns(3)

with col1:
    st.markdown("""
    <div style="text-align: center; padding: 1rem;">
        <h3>1️⃣</h3>
        <h4>Wybierz zakładkę</h4>
        <p>Przejdź do "Stacje pomiarowe" w menu po lewej</p>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown("""
    <div style="text-align: center; padding: 1rem;">
        <h3>2️⃣</h3>
        <h4>Przeglądaj mapę</h4>
        <p>Kliknij na stację aby zobaczyć wykresy</p>
    </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown("""
    <div style="text-align: center; padding: 1rem;">
        <h3>3️⃣</h3>
        <h4>Analizuj dane</h4>
        <p>Sprawdź tabele i wykresy historyczne</p>
    </div>
    """, unsafe_allow_html=True)

st.markdown("---")

# Informacje techniczne
with st.expander("🔧 Informacje techniczne"):
    st.markdown("""
    ### Architektura systemu
    - **Backend**: FastAPI (Python)
    - **Frontend**: Streamlit (Python)
    - **Dane**: IMGW (Instytut Meteorologii i Gospodarki Wodnej)
    - **Mapy**: Folium (OpenStreetMap)
    - **Wykresy**: Plotly
    
    ### Optymalizacje wydajności
    - Cache'owanie danych stacji (10 minut)
    - Cache'owanie danych archiwalnych (1 godzina)
    - Cache'owanie map (5 minut)
    - Lazy loading wykresów
    - Opcja wyłączenia heatmapy
    - Zmniejszona rozdzielczość interpolacji
    
    ### Docker
    - Kontenery z limitami pamięci
    - Health checks
    - Persistent volumes dla cache
    - Automatyczne restartowanie
    """)

# Stopka
st.markdown("---")
st.markdown("""
<div style="text-align: center; color: #666; padding: 1rem;">
    <p>🌊 System Monitorowania Zagrożeń Powodziowych | Projekt PAG Python</p>
    <p>Ostatnia aktualizacja: """ + datetime.now().strftime("%Y-%m-%d %H:%M") + """</p>
</div>
""", unsafe_allow_html=True)
