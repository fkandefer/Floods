from arcgis.gis import GIS
from arcgis.features import FeatureLayer
from flood_monitoring.data.config import ARC_GIS_URL, READ_ONLY_LAYER_ID
from flood_monitoring.core.cache_config import CACHE_SETTINGS
from datetime import datetime, time, timezone
from functools import lru_cache
import hashlib
import pickle
import os
from typing import Dict, List, Any
import logging

logger = logging.getLogger(__name__)


class Stations:
    """
    Class to handle ArcGIS data station operations with caching.
    """

    def __init__(self):
        self.gis = GIS(ARC_GIS_URL, anonymous=True)
        self.layer = self._get_layer()
        self.cache_dir = os.path.join(os.path.dirname(__file__), ".cache")
        self._ensure_cache_dir()

    def _ensure_cache_dir(self):
        """Ensure cache directory exists."""
        if not os.path.exists(self.cache_dir):
            os.makedirs(self.cache_dir)

    def _get_cache_key(self, query_params: str) -> str:
        """Generate a cache key from query parameters."""
        return hashlib.md5(query_params.encode()).hexdigest()

    def _save_to_cache(self, cache_key: str, data: Any, ttl_hours: int = 1):
        """Save data to cache with TTL."""
        cache_file = os.path.join(self.cache_dir, f"{cache_key}.pkl")
        cache_data = {
            'data': data,
            'timestamp': datetime.now(),
            'ttl_hours': ttl_hours
        }
        try:
            with open(cache_file, 'wb') as f:
                pickle.dump(cache_data, f)
            logger.info(f"Data cached to {cache_key}")
        except Exception as e:
            logger.warning(f"Failed to save cache: {e}")

    def _load_from_cache(self, cache_key: str) -> Any:
        """Load data from cache if still valid."""
        cache_file = os.path.join(self.cache_dir, f"{cache_key}.pkl")
        
        if not os.path.exists(cache_file):
            return None
            
        try:
            with open(cache_file, 'rb') as f:
                cache_data = pickle.load(f)
            
            # Check if cache is still valid
            age = datetime.now() - cache_data['timestamp']
            if age.total_seconds() < (cache_data['ttl_hours'] * 3600):
                logger.info(f"Cache hit for {cache_key}")
                return cache_data['data']
            else:
                logger.info(f"Cache expired for {cache_key}")
                os.remove(cache_file)  # Clean up expired cache
                return None
                
        except Exception as e:
            logger.warning(f"Failed to load cache: {e}")
            return None

    @lru_cache(maxsize=1)
    def _get_layer(self) -> FeatureLayer:
        """
        Get the feature layer by ID.
        """
        try:
            item = self.gis.content.get(READ_ONLY_LAYER_ID)
            if not item:
                raise Exception(f"No layer found for ID: {READ_ONLY_LAYER_ID}")
            layer = item.layers[0]
            return layer
        except Exception as e:
            print(f"Error accessing layer: {e}")
            raise

    def get_unique_stations_for_local_date(self, local_date: datetime) -> List[Dict[str, Any]]:
        """
        Zwraca unikalne stacje (kod_stacji) dla konkretnej lokalnej daty,
        uwzględniając konwersję do UTC z cache'owaniem.
        """
        # Początek i koniec dnia w lokalnym czasie (bez strefy)
        start_local = datetime.combine(local_date.date(), time(0, 0))
        end_local = datetime.combine(local_date.date(), time(23, 59, 59))

        # Konwersja do UTC
        start_utc = start_local.astimezone(timezone.utc)
        end_utc = end_local.astimezone(timezone.utc)

        # Format daty dla zapytania SQL
        start_str = start_utc.strftime("%Y-%m-%d %H:%M:%S")
        end_str = end_utc.strftime("%Y-%m-%d %H:%M:%S")
        where_clause = f"data_pomiaru >= DATE '{start_str}' AND data_pomiaru <= DATE '{end_str}'"

        # Check cache first
        cache_key = self._get_cache_key(f"stations_{local_date.date()}")
        cached_data = self._load_from_cache(cache_key)
        if cached_data is not None:
            return cached_data
        logger.critical(f"Cache miss for {cache_key} [get_unique_stations_for_local_date]")
        try:
            logger.info(f"Fetching stations from ArcGIS for date: {local_date.date()}")
            result = self.layer.query(
                where=where_clause,
                out_fields="*",
                return_geometry=False
            )

            unique = {}
            for feature in result.features:
                attrs = feature.attributes
                kod = attrs.get("kod_stacji")
                if kod is not None and kod not in unique:
                    unique[kod] = attrs

            stations_data = list(unique.values())
            logger.info(f"Znaleziono {len(stations_data)} unikalnych stacji.")
            
            # Cache the result (TTL from config)
            ttl_hours = CACHE_SETTINGS.get('backend_stations_ttl_hours', 2)
            self._save_to_cache(cache_key, stations_data, ttl_hours=ttl_hours)
            
            return stations_data

        except Exception as e:
            logger.error(f"Query failed: {e}")
            return []



    def get_measurements_by_station_code(self, kod_stacji: str) -> List[Dict[str, Any]]:
        """
        Pobierz pomiary dla stacji z cache'owaniem.
        """
        if isinstance(kod_stacji, int):
            where_clause = f"kod_stacji = {kod_stacji}"
        else:
            where_clause = f"kod_stacji = '{kod_stacji}'"

        # Check cache first
        cache_key = self._get_cache_key(f"measurements_{kod_stacji}")
        cached_data = self._load_from_cache(cache_key)
        if cached_data is not None:
            return cached_data
        logger.critical(f"Cache miss for {cache_key} [get_measurements_by_station_code]")

        logger.info(f"Fetching measurements from ArcGIS for station: {kod_stacji}")
        logger.debug(f"Query where clause for measurements: {where_clause}")

        try:
            result = self.layer.query(
                where=where_clause,
                out_fields="*",
                return_geometry=False,
                return_all_records=True
            )

            measurements = [feature.attributes for feature in result.features]
            logger.info(f"Znaleziono {len(measurements)} pomiarów dla stacji: {kod_stacji}")
            
            # Cache the result (TTL from config)
            ttl_hours = CACHE_SETTINGS.get('backend_measurements_ttl_hours', 6)
            self._save_to_cache(cache_key, measurements, ttl_hours=ttl_hours)
            
            return measurements

        except Exception as e:
            logger.error(f"Query failed for kod_stacji={kod_stacji}: {e}")
            return []

    def clear_cache(self):
        """Clear all cached data."""
        try:
            for filename in os.listdir(self.cache_dir):
                if filename.endswith('.pkl'):
                    os.remove(os.path.join(self.cache_dir, filename))
            logger.info("Cache cleared successfully")
        except Exception as e:
            logger.error(f"Failed to clear cache: {e}")

    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        stats = {
            'cache_files': 0,
            'total_size_mb': 0.0,
            'files': []
        }
        
        try:
            for filename in os.listdir(self.cache_dir):
                if filename.endswith('.pkl'):
                    filepath = os.path.join(self.cache_dir, filename)
                    file_size = os.path.getsize(filepath)
                    file_mtime = datetime.fromtimestamp(os.path.getmtime(filepath))
                    
                    stats['cache_files'] += 1
                    stats['total_size_mb'] += file_size / (1024 * 1024)
                    stats['files'].append({
                        'filename': filename,
                        'size_kb': file_size / 1024,
                        'modified': file_mtime
                    })
        except Exception as e:
            logger.error(f"Failed to get cache stats: {e}")
            
        return stats



    # Przykład użycia:
if __name__ == "__main__":
    stations = Stations()
    data = stations.get_unique_stations_for_local_date(datetime(2025, 6, 11))
    for st in data:
        print(st)