import folium
import streamlit as st
from streamlit_folium import folium_static
import numpy as np
from folium import plugins
from typing import Any, Dict
from scipy.interpolate import griddata
from scipy.spatial import cKDTree
from streamlit_folium import folium_static  # type: ignore
import matplotlib.pyplot as plt
import matplotlib.colors
import os
import tempfile
from io import BytesIO
import base64
from folium.raster_layers import ImageOverlay

# Ustaw matplotlib do pracy bez GUI
matplotlib.use('Agg')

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

def classify_water_level_status(station: Dict[str, Any]) -> str:
    """
    Klasyfikuje status poziomu wody na podstawie progów alarmowych.

    Args:
        station: Słownik z danymi stacji zawierający pola:
                - water_level: aktualny poziom wody [cm]
                - alarm: próg alarmowy [cm]
                - warning: próg ostrzegawczy [cm]

    Returns:
        str: 'high' (czerwony), 'medium' (pomarańczowy), 'low' (zielony)
    """
    water_level = station.get('stan_wody')
    alarm = station.get('alarm')
    warning = station.get('ostrzezenie')

    if water_level is None:
        return 'low'
    if alarm is not None and water_level >= alarm:
        return 'high'
    if warning is not None and water_level >= warning:
        return 'medium'

    return 'low'


def get_marker_color(status: str) -> str:
    """
    Zwraca kolor markera na podstawie statusu poziomu wody.

    Args:
        status: Status poziomu ('high', 'medium', 'low')

    Returns:
        str: Kolor dla Folium markera
    """
    color_map = {
        'high': 'red',
        'medium': 'orange',
        'low': 'green'
    }
    return color_map.get(status, 'blue')  # unidentified

def generate_heatmap_png(stations, value_key="status", resolution=200):
    """
    Generuje PNG heatmapę używając matplotlib i zwraca jako base64 string.
    
    Args:
        stations: Lista stacji pomiarowych
        value_key: Klucz wartości do interpolacji (domyślnie "status")
        resolution: Rozdzielczość siatki interpolacji (domyślnie 200x200 pikseli)
    """
    # Mapa statusów do wartości numerycznych
    status_to_value = {
        "below": 0.0,  # poniżej stanu minimalnego - niebieski
        "belowOutdated": 0.0,  # jak wyżej, ale nieaktualne - niebieski
        "low": 0.2,  # niski poziom wody - zielony
        "lowOutdated": 0.2,  # niski, ale nieaktualne - zielony
        "medium": 0.4,  # średni poziom - żółty
        "mediumOutdated": 0.4,  # średni, ale nieaktualne - żółty
        "high": 0.6,  # wysoki poziom - pomarańczowy
        "highOutated": 0.6,  # wysoki, ale dane nieaktualne - pomarańczowy
        "warning": 0.8,  # ostrzeżenie - mocny pomarańczowy
        "alarm": 1.0,  # alarm - czerwony
    }

    # Przekształć stacje do punktów i wartości
    valid_stations = []
    for s in stations:
        if s.get("x") and s.get("y") and s.get(value_key) in status_to_value:
            valid_stations.append(s)
    
    if len(valid_stations) < 2:
        return None
    
    points = np.array([[s["y"], s["x"]] for s in valid_stations])
    values = np.array([status_to_value[s[value_key]] for s in valid_stations])

    # Debug: sprawdź jakie wartości są używane
    unique_values = np.unique(values)
    unique_statuses = list(set([s[value_key] for s in valid_stations]))
    print(f"Debug - Unikalne statusy: {unique_statuses}")
    print(f"Debug - Unikalne wartości w heatmapie: {unique_values}")
    print(f"Debug - Liczba stacji: {len(values)}")
    print(f"Debug - Zakres wartości: {values.min()} - {values.max()}")

    # Zakres interpolacji - Polska
    lat_min, lat_max = 49.0, 55.0
    lon_min, lon_max = 14.0, 24.0
    
    # Rozdzielczość siatki - zwiększona dla lepszej dokładności
    grid_lat, grid_lon = np.mgrid[lat_min:lat_max:resolution*1j, lon_min:lon_max:resolution*1j]

    # Interpolacja metodą linear zamiast nearest dla lepszej kontroli
    grid_z = griddata(points, values, (grid_lat, grid_lon), method='linear', fill_value=np.nan)

    if np.all(np.isnan(grid_z)):
        return None

    # Drzewo do obliczenia odległości od najbliższej stacji
    tree = cKDTree(points)

    # Filtruj punkty zbyt oddalone - zmniejszona odległość dla lepszej dokładności
    mask = np.ones_like(grid_z, dtype=bool)
    max_distance = 0.5  # Zmniejszone z 0.6 do 0.5 dla lepszej dokładności
    
    for i in range(grid_lat.shape[0]):
        for j in range(grid_lon.shape[1]):
            if not np.isnan(grid_z[i, j]):
                lat = grid_lat[i, j]
                lon = grid_lon[i, j]
                dist, _ = tree.query([lat, lon])
                if dist > max_distance:  # Pomijamy punkty zbyt oddalone (>0.5° = ok. 55 km)
                    mask[i, j] = False

    grid_z[~mask] = np.nan

    # Kwantyzacja wartości - zaokrąglij do najbliższej wartości z status_to_value
    valid_values = np.array([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
    for i in range(grid_z.shape[0]):
        for j in range(grid_z.shape[1]):
            if not np.isnan(grid_z[i, j]):
                # Znajdź najbliższą wartość z valid_values
                closest_idx = np.argmin(np.abs(valid_values - grid_z[i, j]))
                grid_z[i, j] = valid_values[closest_idx]

    # Generuj obraz PNG z wyższą rozdzielczością
    fig, ax = plt.subplots(figsize=(12, 10))  # Zwiększony rozmiar figury
    
    # Użyj custom colormap dla lepszej wizualizacji hydrologicznej
    # Kolory odpowiadające wartościom: 0.0, 0.2, 0.4, 0.6, 0.8, 1.0
    colors = ['#1f78b4', '#33a02c', '#ffeb3b', '#ffa500', '#ff6600', '#d62728']
    custom_cmap = matplotlib.colors.ListedColormap(colors)
    
    # Ustaw zakres wartości na dokładnie 0.0 do 1.0
    im = ax.imshow(grid_z, extent=(lon_min, lon_max, lat_min, lat_max), 
                   cmap=custom_cmap, alpha=0.7, origin='lower',
                   vmin=0.0, vmax=1.0)
    
    # Usuń osie
    ax.axis('off')
    
    # Zapisz do buffer z przezroczystym tłem i wyższą rozdzielczością
    buf = BytesIO()
    plt.savefig(buf, format='png', transparent=True, bbox_inches='tight', pad_inches=0, dpi=200)  # Zwiększony DPI z 150 do 200
    buf.seek(0)
    
    # Konwertuj do base64
    img_base64 = base64.b64encode(buf.getvalue()).decode()
    plt.close(fig)
    
    return img_base64

@st.cache_resource(ttl=300)  # Cache na 5 minut
def create_stations_map(stations, show_heatmap=True, heatmap_resolution=200, base_map_style="default", selected_station=None):
    """
    Tworzy mapę ze stacjami oznaczonymi kolorami zgodnie ze statusem poziomu wody.
    
    Args:
        stations: Lista stacji pomiarowych
        show_heatmap: Czy wyświetlać heatmapę (domyślnie True, ale można wyłączyć dla lepszej wydajności)
        heatmap_resolution: Rozdzielczość heatmapy w pikselach (domyślnie 200x200)
        base_map_style: Styl mapy bazowej ("default" lub "satellite")
        selected_station: Opcjonalnie wybrana stacja do zoomu i popupu
    """
    try:
        # Sprawdź czy mamy dane
        if not stations:
            return folium.Map(location=[52.0, 19.0], zoom_start=6)
        
        # Określ domyślną lokalizację i zoom
        default_location = [52.0, 19.0]
        default_zoom = 6
        
        # Jeśli mamy wybraną stację, ustaw jej lokalizację jako domyślną
        if selected_station:
            x, y = selected_station.get('x'), selected_station.get('y')
            if x is not None and y is not None:
                default_location = [y, x]
                default_zoom = 12  # Zwiększony zoom dla wybranej stacji
        
        # Wybierz styl mapy bazowej
        if base_map_style == "satellite":
            # Mapa satelitarna - Esri World Imagery
            m = folium.Map(
                location=default_location,
                zoom_start=default_zoom,
                tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
                attr='© Esri &mdash; Source: Esri, i-cubed, USDA, USGS, AEX, GeoEye, Getmapping, Aerogrid, IGN, IGP, UPR-EGP, and the GIS User Community',
                control_scale=True
            )
        else:
            # Domyślna mapa
            m = folium.Map(location=default_location, zoom_start=default_zoom)
        
        # Dodaj heatmapę tylko jeśli jest włączona i mamy wystarczająco stacji
        if show_heatmap and len(stations) > 2:
            try:
                heatmap_base64 = generate_heatmap_png(stations, resolution=heatmap_resolution)
                if heatmap_base64:
                    # Dodaj ImageOverlay z heatmapą
                    ImageOverlay(
                        name="Heatmap",
                        image=f"data:image/png;base64,{heatmap_base64}",
                        bounds=[[49.0, 14.0], [55.0, 24.0]],  # Polska bounds
                        opacity=0.7,
                        interactive=True
                    ).add_to(m)
            except Exception as e:
                # Jeśli heatmapa się nie uda, kontynuuj bez niej
                st.warning(f"Heatmapa nie została wygenerowana: {e}")
        
        status_counts = {'high': 0, 'medium': 0, 'low': 0}

        # Grupuj stacje według statusu dla lepszej wydajności
        for station in stations:
            try:
                x, y = station.get('x'), station.get('y')
                if x is None or y is None:
                    continue

                status = classify_water_level_status(station)
                status_counts[status] += 1

                station_name = station.get("stacja", "Nieznana stacja")
                river = station.get("rzeka", "Nieznana rzeka")
                water_level = station.get("stan_wody", "Brak danych")
                alarm = station.get("alarm", "Brak")
                warning = station.get("ostrzezenie", "Brak")
                river_km = station.get("km_rzeki", "Nieznane")
                measurement_date = station.get("data_pomiaru", "Nieznane")

                # Uproszczone formatowanie daty dla lepszej wydajności
                formatted_date = "Nieznane"
                if measurement_date and measurement_date != "Nieznane":
                    try:
                        from datetime import datetime
                        if isinstance(measurement_date, str):
                            # Usuń 'Z' i spróbuj parsować
                            clean_date = measurement_date.replace('Z', '')
                            dt = datetime.fromisoformat(clean_date)
                            formatted_date = dt.strftime("%d %m %Y %H %M")
                        elif isinstance(measurement_date, (int, float)):
                            if measurement_date > 1e10:  # milisekundy
                                dt = datetime.fromtimestamp(measurement_date / 1000)
                            else:  # sekundy
                                dt = datetime.fromtimestamp(measurement_date)
                            formatted_date = dt.strftime("%d %m %Y %H %M")
                    except:
                        formatted_date = str(measurement_date)[:20]  # Ogranicz długość

                # Oblicz różnice do progów
                diff_to_warning = ""
                diff_to_alarm = ""
                
                if water_level != "Brak danych" and isinstance(water_level, (int, float)):
                    if warning != "Brak" and isinstance(warning, (int, float)):
                        diff = warning - water_level
                        diff_to_warning = f" ({diff:+d} cm)"
                    
                    if alarm != "Brak" and isinstance(alarm, (int, float)):
                        diff = alarm - water_level
                        diff_to_alarm = f" ({diff:+d} cm)"

                status_text = {
                    'high': 'ALARM',
                    'medium': 'OSTRZEZENIE',
                    'low': 'NORMALNY'
                }.get(status, 'Nieznany')

                # Ulepszony popup z większą wartością poziomu wody i progami
                popup_html = f"""
                <div style="width: 200px; font-family: Arial, sans-serif;">
                    <h4 style="margin: 0 0 8px 0; color: {get_marker_color(status)};">{station_name}</h4>
                    <p style="margin: 4px 0;"><strong>Rzeka:</strong> {river}</p>
                    
                    <div style="background: #f8f9fa; padding: 8px; border-radius: 4px; margin: 8px 0; text-align: center;">
                        <div style="font-size: 24px; font-weight: bold; color: {get_marker_color(status)};">
                            {water_level} cm
                        </div>
                        <div style="font-size: 12px; color: #666;">Aktualny poziom wody</div>
                    </div>
                    
                    <p style="margin: 4px 0;"><strong>Status:</strong> {status_text}</p>
                    
                    <div style="font-size: 11px; color: #666; margin-top: 8px;">
                        <p style="margin: 2px 0;"><strong>Ostrzezenie:</strong> {warning} cm{diff_to_warning}</p>
                        <p style="margin: 2px 0;"><strong>Alarm:</strong> {alarm} cm{diff_to_alarm}</p>
                        <p style="margin: 2px 0;"><strong>Data:</strong> {formatted_date}</p>
                    </div>
                </div>
                """

                # Dodaj marker dla każdej stacji z popupem
                marker = folium.CircleMarker(
                    location=[y, x],
                    radius=6,
                    tooltip=f"{station_name} - {status_text}",
                    popup=folium.Popup(popup_html, max_width=200),
                    color='white',
                    weight=1,
                    fillColor=get_marker_color(status),
                    fillOpacity=0.7
                )
                
                # Jeśli to wybrana stacja, zwiększ rozmiar markera i otwórz popup
                if selected_station and selected_station.get('kod_stacji') == station.get('kod_stacji'):
                    marker.radius = 10  # Większy marker dla wybranej stacji
                    marker.weight = 2   # Grubsza obwódka
                    marker.fillOpacity = 0.9  # Większa nieprzezroczystość
                    # Dodaj JavaScript do automatycznego otwarcia popupu
                    marker.add_to(m)
                    # Dodaj JavaScript do otwarcia popupu po załadowaniu mapy
                    folium.Element(f"""
                    <script>
                    setTimeout(function() {{
                        var markers = document.querySelectorAll('.leaflet-marker-icon');
                        var popups = document.querySelectorAll('.leaflet-popup');
                        if (markers.length > 0 && popups.length > 0) {{
                            // Znajdź marker dla wybranej stacji i otwórz popup
                            var targetMarker = markers[markers.length - 1]; // Ostatni dodany marker
                            if (targetMarker) {{
                                targetMarker.click();
                            }}
                        }}
                    }}, 1000);
                    </script>
                    """).add_to(m)
                else:
                    marker.add_to(m)
                
            except Exception as e:
                # Pomiń stację w przypadku błędu, ale kontynuuj z resztą
                continue

        # Dodaj legendę tylko jeśli mapa została pomyślnie utworzona
        try:
            # Dodaj legendę jako kontrolkę na mapie zamiast HTML
            legend_html = f"""
            <div style="background-color: white; border:2px solid grey; 
                        font-size:12px; padding: 8px; border-radius: 5px;">
                <h4 style="margin:0 0 8px 0">Status poziomu wody</h4>
                <p style="margin:2px 0">
                    <span style="color:red;">●</span> Alarm ({status_counts['high']})
                </p>
                <p style="margin:2px 0">
                    <span style="color:orange;">●</span> Ostrzezenie ({status_counts['medium']})
                </p>
                <p style="margin:2px 0">
                    <span style="color:green;">●</span> Normalny ({status_counts['low']})
                </p>
            </div>
            """
            # Dodaj legendę jako kontrolkę
            folium.Control(
                html=legend_html,
                position="topright"
            ).add_to(m)
        except Exception as e:
            # Jeśli legenda się nie uda, kontynuuj bez niej
            pass

        return m
        
    except Exception as e:
        # W przypadku błędu, zwróć pustą mapę
        st.error(f"Błąd podczas tworzenia mapy: {e}")
        return folium.Map(location=[52.0, 19.0], zoom_start=6)

def display_map(m: folium.Map, width: int = 1200, height: int = 600):
    """
    Funkcja do wyświetlania mapy w Streamlit
    """
    folium_static(m, width=width, height=height)
