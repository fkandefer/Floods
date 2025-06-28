"""
Cache configuration for the flood monitoring application.
"""

CACHE_SETTINGS = {
    "stations_ttl": 300,
    "measurements_ttl": 1800,

    "backend_stations_ttl_hours": 2,
    "backend_measurements_ttl_hours": 6,

    "fast_load_threshold": 1.0,
    "slow_load_threshold": 3.0,

    "max_cache_files": 100,
    "max_cache_size_mb": 50,
}

CACHE_STRATEGIES = {
    "stations": {
        "strategy": "time_based",
        "ttl_hours": CACHE_SETTINGS["backend_stations_ttl_hours"],
        "description": "Station data cached with time-based expiration"
    },
    "measurements": {
        "strategy": "time_based",
        "ttl_hours": CACHE_SETTINGS["backend_measurements_ttl_hours"],
        "description": "Measurement data cached with longer TTL"
    },
    "real_time": {
        "strategy": "no_cache",
        "ttl_hours": 0,
        "description": "Real-time data not cached"
    }
}


def get_cache_config():
    """Get current cache configuration."""
    return {
        "settings": CACHE_SETTINGS,
        "strategies": CACHE_STRATEGIES
    }
