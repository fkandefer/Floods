import os
from dotenv import load_dotenv
load_dotenv()

ARC_GIS_URL = os.getenv("ARC_GIS_URL")
ARC_GIS_USERNAME = os.getenv("ARC_GIS_USERNAME")
ARC_GIS_PASSWORD = os.getenv("ARC_GIS_PASSWORD")
LAYER_ID = os.getenv("LAYER_ID")
HYDRO_API_URL = os.getenv("HYDRO_API_URL")
