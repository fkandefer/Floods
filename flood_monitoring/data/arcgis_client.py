from arcgis.gis import GIS
from flood_monitoring.data.config import ARC_GIS_URL, ARC_GIS_USERNAME, ARC_GIS_PASSWORD, LAYER_ID

class ArcgisClient:
    def __init__(self):
        print("Logowanie do ArcGIS...")
        self.gis = GIS(ARC_GIS_URL, ARC_GIS_USERNAME, ARC_GIS_PASSWORD)
        self.layer = self._get_layer()

    def _get_layer(self):
        item = self.gis.content.get(LAYER_ID)
        if not item:
            raise Exception(f"Nie znaleziono warstwy o ID: {LAYER_ID}")
        print(f"Znaleziono warstwę: {item.title}")
        return item.layers[0]

    def clear_layer(self):
        print("Usuwanie istniejących danych...")
        return self.layer.delete_features(where="1=1")

    def add_features(self, features):
        print(f"Dodawanie {len(features)} rekordów do warstwy...")
        result = self.layer.edit_features(adds=features)
        successes = sum(1 for r in result.get("addResults", []) if r.get("success"))
        print(f"Pomyślnie dodano {successes} z {len(features)} rekordów.")
        return result
