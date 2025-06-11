from arcgis.gis import GIS
from arcgis.features import FeatureLayer
from flood_monitoring.data.config import ARC_GIS_URL, READ_ONLY_LAYER_ID
from datetime import datetime, time, timezone


class Stations:
    """
    Class to handle ArcGIS data station operations.
    """

    def __init__(self):
        self.gis = GIS(ARC_GIS_URL, anonymous=True)
        self.layer = self._get_layer()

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

    def get_unique_stations_for_local_date(self, local_date: datetime):
        """
        Zwraca unikalne stacje (kod_stacji) dla konkretnej lokalnej daty,
        uwzględniając konwersję do UTC.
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

        try:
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

            print(f"Znaleziono {len(unique)} unikalnych stacji.")
            return list(unique.values())

        except Exception as e:
            print(f"Query failed: {e}")
            return []



    def get_measurements_by_station_code(self, kod_stacji: str):
        if isinstance(kod_stacji, int):
            where_clause = f"kod_stacji = {kod_stacji}"
        else:
            where_clause = f"kod_stacji = '{kod_stacji}'"

        print(f"Query where clause for measurements: {where_clause}")

        try:
            result = self.layer.query(
                where=where_clause,
                out_fields="*",
                return_geometry=False,
                return_all_records=True
            )

            measurements = [feature.attributes for feature in result.features]
            print(f"Znaleziono {len(measurements)} pomiarów dla stacji: {kod_stacji}")
            return measurements

        except Exception as e:
            print(f"Query failed for kod_stacji={kod_stacji}: {e}")
            return []



    # Przykład użycia:
if __name__ == "__main__":
    stations = Stations()
    data = stations.get_unique_stations_for_local_date(datetime(2025, 6, 11))
    for st in data:
        print(st)