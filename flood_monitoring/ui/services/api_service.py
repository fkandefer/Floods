from datetime import date
import os
from typing import Any, Dict, List
import requests
import streamlit

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

@streamlit.cache_data
def get_stations(day: str | None = None) -> List[Dict[str, Any]]:
    """
    Pobierz listę stacji pomiarowych.
    Parametr `day` w formacie YYYY-MM-DD; domyślnie dzisiejsza data.
    """
    if day is None:
        day = date.today().strftime("%Y-%m-%d")

    resp = requests.get(f"{BACKEND_URL}/stations", params={"date": day})
    resp.raise_for_status()

    # backend zwraca {"count": N, "stations": [...]}
    return resp.json()["stations"]

@streamlit.cache_data
def get_station_data(kod_stacji: str) -> List[Dict[str, Any]]:
    resp = requests.get(f"{BACKEND_URL}/archival", params={"kod_stacji": kod_stacji})
    resp.raise_for_status()
    return resp.json().get("measurements", [])  # lista pomiarów
