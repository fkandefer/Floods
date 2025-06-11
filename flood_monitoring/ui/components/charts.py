"""
Komponenty do wizualizacji danych
"""
from typing import Any, Dict, List

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


# ---------- 1. Przygotowanie danych ------------------------------------------------
def prepare_chart_data(measurements: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """Rozdziel listę pomiarów na część 'stan' i 'przeplyw' + konwersja czasu."""
    stan_data, przeplyw_data = [], []

    for m in measurements:
        ts = m.get("data_pomiaru")
        if ts is None:
            continue                              # pomiar bez daty pomijamy
        dt = pd.to_datetime(ts, unit="ms")        # ← jeśli masz sekundy, zmień na unit="s"

        if m.get("stan_wody") is not None:
            stan_data.append({
                "stan_data": dt,
                "stan": m["stan_wody"],
                "alarm": m.get("alarm"),
                "ostrzezenie": m.get("ostrzezenie"),
                "zerowy_wskaznik": m.get("zerowy_wskaznik")
            })

        if m.get("przeplyw") is not None:
            przeplyw_data.append({
                "przeplyw_data": dt,
                "przeplyw": m["przeplyw"]
            })

    return {"stan": stan_data, "przeplyw": przeplyw_data}


# ---------- 2. Funkcje do rysowania ------------------------------------------------
def _line_chart(df: pd.DataFrame, x: str, y: str, title: str, y_label: str) -> go.Figure:
    """Wspólna funkcja: linia + punkty max/min + sortowanie po dacie."""
    df = df.sort_values(x)
    fig = px.line(df, x=x, y=y, title=title, labels={x: "Data", y: y_label})
    fig.update_traces(mode="lines")

    # --- maksimum ---
    max_row = df.loc[df[y].idxmax()]
    fig.add_scatter(
        x=[max_row[x]],
        y=[max_row[y]],
        mode="markers+text",
        marker_symbol="triangle-up",
        marker_size=12,
        marker_color="red",
        text=["MAX"],
        textposition="top right",
        name="Maksimum"
    )

    # --- minimum ---
    min_row = df.loc[df[y].idxmin()]
    fig.add_scatter(
        x=[min_row[x]],
        y=[min_row[y]],
        mode="markers+text",
        marker_symbol="triangle-down",
        marker_size=12,
        marker_color="green",
        text=["MIN"],
        textposition="bottom right",
        name="Minimum"
    )

    return fig


def create_water_level_chart(data: Dict[str, List[Dict[str, Any]]]) -> go.Figure | None:
    """Wykres poziomu wody + linie alarm/ostrzeżenie, poziom zerowy + markery max/min."""
    if not data["stan"]:
        return None

    df = pd.DataFrame(data["stan"])

    fig = _line_chart(df, "stan_data", "stan", "Poziom wody", "Poziom [cm]")

    # --- linia alarmowa ---
    alarm_val = df["alarm"].dropna().unique()
    if len(alarm_val) == 1:
        fig.add_hline(y=alarm_val[0], line_dash="dash", line_color="red",
                      annotation_text="Alarm", annotation_position="top left")

    # --- linia ostrzeżeniowa ---
    warn_val = df["ostrzezenie"].dropna().unique()
    if len(warn_val) == 1:
        fig.add_hline(y=warn_val[0], line_dash="dash", line_color="orange",
                      annotation_text="Ostrzeżenie", annotation_position="bottom left")

    # --- linia poziomu zerowego ---
    zero_vals = df["zerowy_wskaznik"].dropna().unique()
    if len(zero_vals) == 1:
        fig.add_hline(y=zero_vals[0], line_dash="dot", line_color="blue",
                      annotation_text="Poziom zerowy", annotation_position="bottom right")

    return fig


def create_flow_chart(data: Dict[str, List[Dict[str, Any]]]) -> go.Figure | None:
    """Wykres przepływu + markery max/min."""
    if not data["przeplyw"]:
        return None

    df = pd.DataFrame(data["przeplyw"])
    return _line_chart(df, "przeplyw_data", "przeplyw", "Przepływ", "Przepływ [m³/s]")


# ---------- 3. Główna funkcja do Streamlit -----------------------------------------
def display_station_charts(measurements: List[Dict[str, Any]]):
    """Przygotuj dane i wyświetl oba wykresy."""
    try:
        data = prepare_chart_data(measurements)

        fig_stan = create_water_level_chart(data)
        if fig_stan:
            st.plotly_chart(fig_stan, use_container_width=True)
        else:
            st.info("Brak danych o poziomie wody")

        fig_flow = create_flow_chart(data)
        if fig_flow:
            st.plotly_chart(fig_flow, use_container_width=True)
        else:
            st.info("Brak danych o przepływie")

    except Exception as e:
        st.error(f"Błąd podczas tworzenia wykresów: {e}")
        st.write("Surowe dane:", measurements)
