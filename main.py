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

    # try:
    #     delete_result = arcgis.clear_layer()
    #     print(f"Wynik usuwania: {delete_result}")
    # except Exception as e:
    #     print(f"Błąd podczas usuwania danych: {e}")
    #     return

    # gis = GIS(ARC_GIS_URL, ARC_GIS_USERNAME, ARC_GIS_PASSWORD)
    # try:
    #     item = gis.content.get(LAYER_ID)
    #     layer = item.layers[0]
    #     print(f"Znaleziono warstwę: {layer.properties.name}")
    # except Exception as e:
    #     print(f"Błąd podczas pobierania warstwy: {e}")
    #     return
    # try:
    #     features = layer.query(where="1=1", out_fields="*")
    #     print(f"Liczba rekordów w warstwie: {len(features.features)}")
    # except Exception as e:
    #     print(f"Błąd podczas zapytania do warstwy: {e}")
    #     return
    # try:
    #     df = features.sdf
    #     print("Dane w formacie DataFrame:")
    #     print(df.head())
    # except Exception as e:
    #     print(f"Błąd podczas konwersji do DataFrame: {e}")
    #     return
    # try:
    #     print(layer.properties.advancedQueryCapabilities.supportsStatistics)
    # except Exception as e:
    #     print(f"Błąd podczas sprawdzania możliwości statystyk: {e}")
    #     return


if __name__ == "__main__":
    main()
