from arcgis.gis import GIS
from flood_monitoring.data.config import ARC_GIS_URL, ARC_GIS_USERNAME, ARC_GIS_PASSWORD, LAYER_ID

class ArcgisClient:
    def __init__(self):
        print("Signing in to ArcGIS...")
        self.gis = GIS(ARC_GIS_URL, ARC_GIS_USERNAME, ARC_GIS_PASSWORD)
        self.layer = self._get_layer()

    def _get_layer(self):
        item = self.gis.content.get(LAYER_ID)
        if not item:
            raise Exception(f"No layer found with ID: {LAYER_ID}")
        print(f"Layer found: {item.title}")
        return item.layers[0]

    def clear_layer(self):
        print("Deleting existing data...")
        return self.layer.delete_features(where="1=1")

    def add_features(self, features):
        print(f"Adding {len(features)} records to the layer...")
        result = self.layer.edit_features(adds=features)
        successes = sum(1 for r in result.get("addResults", []) if r.get("success"))
        print(f"Added {successes} of {len(features)} records.")
        return result
