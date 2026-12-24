from flood_monitoring.data.imgw_client import ImgwClient
from flood_monitoring.data.arcgis_client import ArcgisClient
from flood_monitoring.data.config import ARC_GIS_URL, ARC_GIS_USERNAME, ARC_GIS_PASSWORD, LAYER_ID
from arcgis.gis import GIS


def main():
    imgw = ImgwClient()
    arcgis = ArcgisClient()
    # Fetch data from IMGW
    features = imgw.fetch_data()
    print(f"Records fetched: {len(features)}")

    # Check that there is data to add
    if not features:
        print("No data to add.")
        return
    # Check that the data is valid
    try:
        arcgis.add_features(features)
    except Exception as e:
        print(f"Error while adding data: {e}")

    # try:
    #     delete_result = arcgis.clear_layer()
    #     print(f"Delete result: {delete_result}")
    # except Exception as e:
    #     print(f"Error while deleting data: {e}")
    #     return

    # gis = GIS(ARC_GIS_URL, ARC_GIS_USERNAME, ARC_GIS_PASSWORD)
    # try:
    #     item = gis.content.get(LAYER_ID)
    #     layer = item.layers[0]
    #     print(f"Layer found: {layer.properties.name}")
    # except Exception as e:
    #     print(f"Error while fetching the layer: {e}")
    #     return
    # try:
    #     features = layer.query(where="1=1", out_fields="*")
    #     print(f"Records in the layer: {len(features.features)}")
    # except Exception as e:
    #     print(f"Error while querying the layer: {e}")
    #     return
    # try:
    #     df = features.sdf
    #     print("Data as a DataFrame:")
    #     print(df.head())
    # except Exception as e:
    #     print(f"Error while converting to a DataFrame: {e}")
    #     return
    # try:
    #     print(layer.properties.advancedQueryCapabilities.supportsStatistics)
    # except Exception as e:
    #     print(f"Error while checking statistics support: {e}")
    #     return


if __name__ == "__main__":
    main()
