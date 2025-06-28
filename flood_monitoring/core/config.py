"""
Konfiguracja aplikacji
"""
from functools import lru_cache
from dataclasses import dataclass

@dataclass
class Settings():
    """Ustawienia aplikacji"""

    # Ustawienia API
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Flood Monitoring System"

@lru_cache()
def get_settings() -> Settings:
    """Pobierz ustawienia aplikacji"""
    return Settings()
