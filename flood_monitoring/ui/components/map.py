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
            }
        }
        features.append(feature)
    return {
        "type": "FeatureCollection",
        "features": features
    }


def create_stations_map(stations):
    m = folium.Map(location=[52.0, 19.0], zoom_start=6)
    for s in stations:
        x, y = s.get('x'), s.get('y')
        if x is None or y is None:
            continue
        popup_html = f"""
        <b>Stacja:</b> {s.get('stacja', 'brak')}<br>
        <b>Rzeka:</b> {s.get('rzeka', 'brak')}<br>
        <b>Poziom wody:</b> {s.get('stan_wody', 'brak')}
        """
        folium.CircleMarker(
            location=[y, x],
            radius=4,
            color="lightblue",
            fill=True,
            fill_color="black",
            fill_opacity=0.8,
            popup=folium.Popup(popup_html, max_width=250),
            tooltip=s.get("stacja", "Stacja"),
        ).add_to(m)
    return m


def display_map(m: folium.Map, width: int = 1200, height: int = 600):
    folium_static(m, width=width, height=height)

