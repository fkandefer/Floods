"""
Data visualisation components
"""
from typing import Any, Dict, List

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


# ---------- 1. Data preparation ------------------------------------------------
def prepare_chart_data(measurements: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """Split readings into 'stan' (level) and 'przeplyw' (flow) and convert time."""
    stan_data, przeplyw_data = [], []

    for m in measurements:
        ts = m.get("data_pomiaru")
        if ts is None:
            continue
        
        # Handle different date formats
        try:
            if isinstance(ts, str):
                # If it is a string, try to parse it as ISO
                dt = pd.to_datetime(ts)
            elif isinstance(ts, (int, float)):
                # If it is a number, check whether it is milliseconds or seconds
                if ts > 1e10:  # Probably milliseconds
                    dt = pd.to_datetime(ts, unit="ms")
                else:  # Probably seconds
                    dt = pd.to_datetime(ts, unit="s")
            else:
                dt = pd.to_datetime(ts)
        except Exception as e:
            # Skip invalid dates instead of stopping
            continue

        # Add water level data only if not empty
        if m.get("stan_wody") is not None and m["stan_wody"] != "":
            stan_data.append({
                "stan_data": dt,
                "stan": m["stan_wody"],
                "alarm": m.get("alarm"),
                "ostrzezenie": m.get("ostrzezenie"),
                "zerowy_wskaznik": m.get("zerowy_wskaznik")
            })

        # Add flow data only if not empty
        if m.get("przeplyw") is not None and m["przeplyw"] != "":
            przeplyw_data.append({
                "przeplyw_data": dt,
                "przeplyw": m["przeplyw"]
            })

    return {"stan": stan_data, "przeplyw": przeplyw_data}


# ---------- 2. Drawing functions ------------------------------------------------
def _line_chart(df: pd.DataFrame, x: str, y: str, title: str, y_label: str) -> go.Figure:
    """Shared function: line + max/min points + sorting by date."""
    df = df.sort_values(x)
    fig = px.line(df, x=x, y=y, title=title, labels={x: "Data", y: y_label})
    fig.update_traces(mode="lines")

    # Add the maximum and minimum only if there is more than 1 point
    if len(df) > 1:
        # --- maximum ---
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
    """Water level chart + alarm/warning lines, zero level + max/min markers."""
    try:
        if not data["stan"]:
            return None

        df = pd.DataFrame(data["stan"])
        
        # Check that there is data (even a single reading)
        if len(df) < 1:
            return None

        fig = _line_chart(df, "stan_data", "stan", "Poziom wody", "Poziom [cm]")

        # --- alarm line ---
        alarm_val = df["alarm"].dropna().unique()
        if len(alarm_val) == 1:
            fig.add_hline(y=alarm_val[0], line_dash="dash", line_color="red",
                          annotation_text="Alarm", annotation_position="top left")

        # --- warning line ---
        warn_val = df["ostrzezenie"].dropna().unique()
        if len(warn_val) == 1:
            fig.add_hline(y=warn_val[0], line_dash="dash", line_color="orange",
                          annotation_text="Ostrzeżenie", annotation_position="bottom left")

        # --- zero level line ---
        zero_vals = df["zerowy_wskaznik"].dropna().unique()
        if len(zero_vals) == 1:
            fig.add_hline(y=zero_vals[0], line_dash="dot", line_color="blue",
                          annotation_text="Poziom zerowy", annotation_position="bottom right")

        return fig
    except Exception as e:
        # Return None on error
        return None


# ---------- 3. Main Streamlit function -----------------------------------------
def display_station_charts(measurements: List[Dict[str, Any]]):
    """Prepare the data and display the water level chart."""
    try:
        if not measurements:
            st.warning("Brak danych pomiarowych")
            return
            
        data = prepare_chart_data(measurements)
        
        # Display the water level chart
        try:
            fig_stan = create_water_level_chart(data)
            if fig_stan:
                st.plotly_chart(fig_stan, use_container_width=True)
            else:
                st.warning("Brak danych o poziomie wody do wyświetlenia na wykresie")
        except Exception as e:
            st.error(f"Błąd podczas tworzenia wykresu poziomu wody: {e}")

    except Exception as e:
        st.error(f"Błąd podczas tworzenia wykresów: {e}")
        # Show raw data only on error
        with st.expander("🔍 Debug - Surowe dane"):
            st.write(measurements)
