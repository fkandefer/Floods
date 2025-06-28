"""
Główny plik aplikacji FastAPI
"""
import logging
import os
import sys
from fastapi import Query
from datetime import datetime

from flood_monitoring.service.arcgis_data_station import Stations

import aiohttp
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from flood_monitoring.core.config import get_settings

# Konfiguracja loggingu
log_level = os.getenv("LOG_LEVEL", "INFO")
logging.basicConfig(
    level=getattr(logging, log_level),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)

# Ustawienie poziomu logowania dla wszystkich loggerów
logging.getLogger("flood_monitoring").setLevel(logging.DEBUG)
logger = logging.getLogger(__name__)

settings = get_settings()
app = FastAPI(
    title=settings.PROJECT_NAME, openapi_url=f"{settings.API_V1_STR}/openapi.json"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """Endpoint główny"""
    logger.info("Received request to root endpoint")
    return {"message": "Flood Monitoring System API"}


@app.get("/stations", summary="Pobierz unikalne stacje pomiarowe dla konkretnej daty")
def get_stations_for_date(date: str = Query(..., description="Data w formacie YYYY-MM-DD")):
    """
    Zwraca listę unikalnych stacji pomiarowych na podany dzień lokalny (np. 2025-06-05).
    """
    try:
        dt = datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        return {"error": "Niepoprawny format daty. Użyj YYYY-MM-DD."}

    stations = Stations()
    data = stations.get_unique_stations_for_local_date(dt)
    return {"count": len(data), "stations": data}


@app.get("/archival", summary="Pobierz pomiary archiwalne dla konkretnej stacji")
def get_measurements_by_station(
    kod_stacji: str = Query(..., description="Kod stacji pomiarowej"),
):
    """
    Zwraca wszystkie pomiary archiwalne dla konkretnej stacji pomiarowej.
    """
    stations = Stations()
    data = stations.get_measurements_by_station_code(kod_stacji)
    return {"count": len(data), "measurements": data}
