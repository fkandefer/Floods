import streamlit as st
from datetime import date
from flood_monitoring.ui.services.api_service import get_stations
import pandas as pd

st.title("Tabela stacji pomiarowych")

# Add date picker
selected_date = st.date_input("Wybierz datę pomiaru:", value=date.today())
selected_date_str = selected_date.strftime("%Y-%m-%d")

try:
    stations = get_stations(day=selected_date_str)
    if not stations:
        st.warning("Brak danych o stacjach.")
        st.stop()

    df = pd.DataFrame(stations)
    columns = {
        "stacja": "Nazwa stacji",
        "rzeka": "Rzeka",
        "kod_stacji": "Kod stacji",
        "stan_wody": "Poziom wody",
        "status": "Status",
        "wojewodztwo": "Województwo",
        "km_rzeki": "km rzeki",
        "alarm": "Poziom alarmowy",
        "ostrzezenie": "Poziom ostrzeżenia",
        "diff_do_alarmu": "Do alarmu [cm]",
        "diff_do_ostrzezenia": "Do ostrzeżenia [cm]",
        "diff_do_min": "Do minimum [cm]",
        "zerowy_wskaznik": "Wsk. zerowy [m n.p.m.]"
    }
    df = df[[col for col in columns.keys() if col in df.columns]].rename(columns={k: v for k, v in columns.items() if k in df.columns})

    st.dataframe(df, use_container_width=True, height=600)

except Exception as e:
    st.error(f"Wystąpił błąd: {e}")
    st.info("Upewnij się, że backend jest uruchomiony i dostępny.")