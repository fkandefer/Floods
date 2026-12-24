"""
Application configuration
"""
from functools import lru_cache
from dataclasses import dataclass

@dataclass
class Settings():
    """Application settings"""

    # API settings
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Flood Monitoring System"

@lru_cache()
def get_settings() -> Settings:
    """Get the application settings"""
    return Settings()
