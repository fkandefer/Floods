from datetime import date
import os
from typing import Any, Dict, List
import requests
import streamlit as st
import time

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")


def check_backend_health() -> bool:
    """Check that the backend is available."""
    try:
        resp = requests.get(f"{BACKEND_URL}/health", timeout=10)  # Longer timeout for Docker
        return resp.status_code == 200
    except:
        return False


@st.cache_data(ttl=600)  # Increased to 10 minutes
def get_stations(day: str | None = None) -> List[Dict[str, Any]]:
    """
    Get the list of stations, with caching.
    The `day` parameter is in YYYY-MM-DD format; defaults to today.
    Cache TTL: 10 minutes (station data changes fairly rarely)
    """
    if day is None:
        day = date.today().strftime("%Y-%m-%d")

    try:
        resp = requests.get(f"{BACKEND_URL}/stations",
                            params={"date": day}, timeout=60)  # Longer timeout for Docker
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


@st.cache_data(ttl=3600)  # Increased to 1 hour
def get_station_data(kod_stacji: str) -> List[Dict[str, Any]]:
    """
    Get archived station data, with caching.
    Cache TTL: 1 hour (archived data changes less often)
    """
    try:
        resp = requests.get(
            f"{BACKEND_URL}/archival",
            params={"kod_stacji": kod_stacji},
            timeout=120  # Longer timeout for Docker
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
    """Clear the Streamlit cache for this module."""
    get_stations.clear()
    get_station_data.clear()
    
    # Clear the map cache (cache_resource)
    try:
        from flood_monitoring.ui.components.map import create_stations_map
        create_stations_map.clear()
    except:
        pass
    
    st.success("Cache został wyczyszczony!")


def get_cache_info() -> Dict[str, Any]:
    """Return information about the cache state."""
    return st.session_state.get("cache_debug", {})
