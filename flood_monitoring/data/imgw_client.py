import requests
from arcgis.features import Feature
from arcgis.geometry import Point
from flood_monitoring.data.config import HYDRO_API_URL



class ImgwClient:
    def fetch_data(self):
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36"
        }
        try:
            response = requests.get(HYDRO_API_URL, headers=headers)
            response.raise_for_status()
        except requests.RequestException as e:
            print(f"Błąd pobierania danych z IMGW: {e}")
            return []

        try:
            data = response.json()
        except Exception as e:
            print(f"Błąd dekodowania JSON: {e}")
            return []

        return self._parse_data(data)

    def _parse_data(self, data):
        features = []

        for entry in data:
            try:
                lon = float(entry["longitude"])
                lat = float(entry["latitude"])
            except (ValueError, TypeError, KeyError):
                continue

            current_state = entry.get("currentState")
            value = None
            value_date = None

            if isinstance(current_state, dict):
                value = current_state.get("value")
                value_date = current_state.get("date")
            attributes = {
                "kod_stacji": entry.get("code"),
                "stacja": entry.get("name"),
                "rzeka": entry.get("river"),
                "status": entry.get("statusCode"),
                "stan_wody": float(value) if value is not None else None,
                "data_pomiaru": value_date,
                "alarm": entry.get("alarmValue"),
                "ostrzezenie": entry.get("warningValue"),
                "diff_do_alarmu": entry.get("diffToAlarm"),
                "diff_do_ostrzezenia": entry.get("diffToWarn"),
                "diff_do_min": entry.get("diffToAbsoluteMin"),
                "zerowy_wskaznik": entry.get("waterGaugeZeroOrdinate"),
                "km_rzeki": entry.get("riverCourseKm"),
                "wojewodztwo": entry.get("province"),
                "zlewisko": entry.get("catchment"),
                "x": lon,
                "y": lat
            }

            geometry = Point({
                "x": lon,
                "y": lat,
                "spatialReference": {"wkid": 4326}
            })

            features.append(Feature(geometry=geometry, attributes=attributes))

        return features
