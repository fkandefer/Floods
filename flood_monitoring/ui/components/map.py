"""
Komponent mapy z lokalizacjami stacji
"""
from typing import Any, Dict

import folium
import streamlit as st
from streamlit_folium import folium_static


def stations_to_geojson(stations):
    features = []
    for s in stations:
        x, y = s.get('x'), s.get('y')
        if x is None or y is None:
            continue
        feature = {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [x, y]
            },
            "properties": {
                "nazwa_stacji": s.get("stacja"),
                "rzeka": s.get("rzeka"),
                "stan_wody": s.get("stan_wody"),
                # dodaj inne właściwości, jeśli potrzebujesz
            }
        }
        features.append(feature)
    return {
        "type": "FeatureCollection",
        "features": features
    }


def create_stations_map(stations):
    geojson_data = stations_to_geojson(stations)
    m = folium.Map(location=[52.0, 19.0], zoom_start=6)
    folium.GeoJson(
        geojson_data,
        name="stations",
        popup=folium.GeoJsonPopup(fields=["nazwa_stacji", "rzeka"]),
        tooltip=folium.GeoJsonTooltip(fields=["nazwa_stacji"]),
        # ... marker config
    ).add_to(m)
    return m


def display_map(m: folium.Map, width: int = 1200, height: int = 600):
    folium_static(m, width=width, height=height)

