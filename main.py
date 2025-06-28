from flood_monitoring.data.imgw_client import ImgwClient
from flood_monitoring.data.arcgis_client import ArcgisClient
from flood_monitoring.data.config import ARC_GIS_URL, ARC_GIS_USERNAME, ARC_GIS_PASSWORD, LAYER_ID
from arcgis.gis import GIS


def main():
    imgw = ImgwClient()
    arcgis = ArcgisClient()
    # Pobranie danych z IMGW
    features = imgw.fetch_data()
    print(f"Liczba pobranych rekordów: {len(features)}")

    # Sprawdzenie, czy dane są dostępne do dodania
    if not features:
        print("Brak danych do dodania.")
        return
    # Sprawdzenie, czy dane są poprawne
    try:
        arcgis.add_features(features)
    except Exception as e:
        print(f"Wyjątek przy dodawaniu danych: {e}")

if __name__ == "__main__":
    main()
