import folium
import streamlit as st
from streamlit_folium import folium_static
import numpy as np
from folium import plugins
from typing import Any, Dict
from scipy.interpolate import griddata
from scipy.spatial import cKDTree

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
                "status": s.get("status"),
            }
        }
        features.append(feature)
    return {
        "type": "FeatureCollection",
        "features": features
    }

def add_heatmap_with_interpolation(m, stations, value_key="status"):
    # Mapa statusów do wartości numerycznych
    status_to_value = {
        "below": 0.0,  # poniżej stanu minimalnego
        "belowOutdated": 0.1,  # jak wyżej, ale nieaktualne
        "low": 0.2,  # niski poziom wody
        "lowOutdated": 0.3,
        "medium": 0.4,  # średni poziom
        "mediumOutdated": 0.5,
        "high": 0.6,  # wysoki poziom
        "highOutated": 0.7,  # wysoki, ale dane nieaktualne
        # "no-char-states": 0.8,  # brak charakterystycznych stanów
        # "no-water-state-data": 0.9,  # brak danych
        # "unknown": 1.0,  # nieznany status
    }

    # Dostosowany gradient kolorów — bardziej intuicyjny hydrologicznie
    status_gradient = {
        0.0: "#1f78b4",  # below – niebieski (niski)
        0.1: "#a6cee3",  # belowOutdated – jasnoniebieski (nieaktualny niski)
        0.2: "#33a02c",  # low – zielony
        0.3: "#b2df8a",  # lowOutdated – jasnozielony
        0.4: "#ffeb3b",  # medium – żółty (neutralnie)
        0.5: "#fff176",  # mediumOutdated – jasny żółty
        0.6: "#ff8c00",  # high – pomarańczowy (alarm)
        0.7: "#ffb74d",  # highOutated – jasny pomarańczowy
    }

    # Przekształć stacje do punktów i wartości
    points = np.array([
        [s["y"], s["x"]] for s in stations
        if s.get("x") and s.get("y") and s.get(value_key) in status_to_value
    ])
    values = np.array([
        status_to_value[s[value_key]] for s in stations
        if s.get("x") and s.get("y") and s.get(value_key) in status_to_value
    ])

    if len(points) < 10:
        print("Zbyt mało punktów do interpolacji.")
        return

    # Zakres interpolacji
    lat_min, lat_max = 49.0, 55.0
    lon_min, lon_max = 14.0, 24.0
    grid_lat, grid_lon = np.mgrid[lat_min:lat_max:200j, lon_min:lon_max:200j]

    # Interpolacja metodą nearest
    grid_z = griddata(points, values, (grid_lat, grid_lon), method='nearest')

    if np.all(np.isnan(grid_z)):
        print("Wynik interpolacji to same NaN.")
        return

    # Drzewo do obliczenia odległości od najbliższej stacji
    tree = cKDTree(points)

    heat_data = []
    for i in range(grid_lat.shape[0]):
        for j in range(grid_lat.shape[1]):
            val = grid_z[i, j]
            if np.isnan(val):
                continue

            lat = grid_lat[i, j]
            lon = grid_lon[i, j]

            # Odległość do najbliższej stacji (w stopniach geograficznych)
            dist, _ = tree.query([lat, lon])

            # Pomijamy punkty zbyt oddalone (np. >0.5° = ok. 55 km)
            if dist < 0.5:
                heat_data.append([lat, lon, val])

    # Rysuj heatmapę
    if heat_data:
        plugins.HeatMap(
            heat_data,
            min_opacity=0.5,
            max_opacity=0.8,
            radius=15,
            blur=30,
            gradient=status_gradient
        ).add_to(m)

def create_stations_map(stations):
    m = folium.Map(location=[52.0, 19.0], zoom_start=6)
    add_heatmap_with_interpolation(m, stations)
    for s in stations:
        x, y = s.get('x'), s.get('y')
        if x is None or y is None:
            continue
        popup_html = f"""
        <b>Stacja:</b> {s.get('stacja', 'brak')}<br>
        <b>Rzeka:</b> {s.get('rzeka', 'brak')}<br>
        <b>Poziom wody:</b> {s.get('stan_wody', 'brak')}<br>
        <b>Status:</b> {s.get('status', 'brak')}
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
