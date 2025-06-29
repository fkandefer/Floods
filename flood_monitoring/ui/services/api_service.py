from datetime import date
import os
from typing import Any, Dict, List
import requests
import streamlit as st
import time

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")


def check_backend_health() -> bool:
    """Sprawdź czy backend jest dostępny."""
    try:
        resp = requests.get(f"{BACKEND_URL}/health", timeout=10)  # Zwiększony timeout dla Docker
        return resp.status_code == 200
    except:
        return False


@st.cache_data(ttl=600)  # Zwiększone do 10 minut
def get_stations(day: str | None = None) -> List[Dict[str, Any]]:
    """
    Pobierz listę stacji pomiarowych z cache'owaniem.
    Parametr `day` w formacie YYYY-MM-DD; domyślnie dzisiejsza data.
    Cache TTL: 10 minut (dane stacji zmieniają się stosunkowo rzadko)
    """
    if day is None:
        day = date.today().strftime("%Y-%m-%d")

    try:
        resp = requests.get(f"{BACKEND_URL}/stations",
                            params={"date": day}, timeout=60)  # Zwiększony timeout dla Docker
        resp.raise_for_status()

        stations = resp.json()["stations"]

        if stations:
            cache_info = {
                "cached_at": time.time(),
                "cache_key": f"stations_{day}",
                "data_count": len(stations)
            }
            st.session_state.setdefault("cache_debug", {})[
                "stations"] = cache_info

        return stations

    except requests.RequestException as e:
        st.error(f"Błąd połączenia z backendem: {e}")
        return []


@st.cache_data(ttl=3600)  # Zwiększone do 1 godziny
def get_station_data(kod_stacji: str) -> List[Dict[str, Any]]:
    """
    Pobierz dane archiwalne stacji z cache'owaniem.
    Cache TTL: 1 godzina (dane archiwalne zmieniają się rzadziej)
    """
    try:
        resp = requests.get(
            f"{BACKEND_URL}/archival",
            params={"kod_stacji": kod_stacji},
            timeout=120  # Zwiększony timeout dla Docker
        )
        resp.raise_for_status()

        measurements = resp.json().get("measurements", [])

        if measurements:
            cache_info = {
                "cached_at": time.time(),
                "cache_key": f"measurements_{kod_stacji}",
                "data_count": len(measurements)
            }
            st.session_state.setdefault("cache_debug", {})[
                "measurements"] = cache_info

        return measurements

    except requests.RequestException as e:
        st.error(f"Błąd pobierania danych dla stacji {kod_stacji}: {e}")
        return []


def clear_cache():
    """Wyczyść cache Streamlit dla tego modułu."""
    get_stations.clear()
    get_station_data.clear()
    
    # Wyczyść cache mapy (cache_resource)
    try:
        from flood_monitoring.ui.components.map import create_stations_map
        create_stations_map.clear()
    except:
        pass
    
    st.success("Cache został wyczyszczony!")


def get_cache_info() -> Dict[str, Any]:
    """Zwróć informacje o stanie cache."""
    return st.session_state.get("cache_debug", {})
