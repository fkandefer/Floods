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

# Make matplotlib work without a GUI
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
    Classifies the water level status by the alarm thresholds.

    Args:
        station: Dictionary with station data containing:
                - water_level: current water level [cm]
                - alarm: alarm threshold [cm]
                - warning: warning threshold [cm]

    Returns:
        str: 'high' (red), 'medium' (orange), 'low' (green)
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
    Returns the marker colour for a water level status.

    Args:
        status: Level status ('high', 'medium', 'low')

    Returns:
        str: Colour for the Folium marker
    """
    color_map = {
        'high': 'red',
        'medium': 'orange',
        'low': 'green'
    }
    return color_map.get(status, 'blue')  # unidentified

def generate_heatmap_png(stations, value_key="status", resolution=200):
    """
    Generates a PNG heatmap with matplotlib and returns it as a base64 string.
    
    Args:
        stations: List of stations
        value_key: Key of the value to interpolate (default "status")
        resolution: Interpolation grid resolution (default 200x200 pixels)
    """
    # Map statuses to numeric values
    status_to_value = {
        "below": 0.0,  # below the minimum level - blue
        "belowOutdated": 0.0,  # as above, but outdated - blue
        "low": 0.2,  # low water level - green
        "lowOutdated": 0.2,  # low, but outdated - green
        "medium": 0.4,  # medium level - yellow
        "mediumOutdated": 0.4,  # medium, but outdated - yellow
        "high": 0.6,  # high level - orange
        "highOutated": 0.6,  # high, but outdated - orange
        "warning": 0.8,  # warning - strong orange
        "alarm": 1.0,  # alarm - red
    }

    # Turn stations into points and values
    valid_stations = []
    for s in stations:
        if s.get("x") and s.get("y") and s.get(value_key) in status_to_value:
            valid_stations.append(s)
    
    if len(valid_stations) < 2:
        return None
    
    points = np.array([[s["y"], s["x"]] for s in valid_stations])
    values = np.array([status_to_value[s[value_key]] for s in valid_stations])

    # Debug: check which values are used
    unique_values = np.unique(values)
    unique_statuses = list(set([s[value_key] for s in valid_stations]))
    print(f"Debug - Unique statuses: {unique_statuses}")
    print(f"Debug - Unique heatmap values: {unique_values}")
    print(f"Debug - Number of stations: {len(values)}")
    print(f"Debug - Value range: {values.min()} - {values.max()}")

    # Interpolation range - Poland
    lat_min, lat_max = 49.0, 55.0
    lon_min, lon_max = 14.0, 24.0
    
    # Grid resolution - increased for better accuracy
    grid_lat, grid_lon = np.mgrid[lat_min:lat_max:resolution*1j, lon_min:lon_max:resolution*1j]

    # Linear interpolation instead of nearest for better control
    grid_z = griddata(points, values, (grid_lat, grid_lon), method='linear', fill_value=np.nan)

    if np.all(np.isnan(grid_z)):
        return None

    # Tree for computing the distance to the nearest station
    tree = cKDTree(points)

    # Filter out points that are too far away - reduced distance for better accuracy
    mask = np.ones_like(grid_z, dtype=bool)
    max_distance = 0.5  # Reduced from 0.6 to 0.5 for better accuracy
    
    for i in range(grid_lat.shape[0]):
        for j in range(grid_lon.shape[1]):
            if not np.isnan(grid_z[i, j]):
                lat = grid_lat[i, j]
                lon = grid_lon[i, j]
                dist, _ = tree.query([lat, lon])
                if dist > max_distance:  # Skip points that are too far away (>0.5° = approx. 55 km)
                    mask[i, j] = False

    grid_z[~mask] = np.nan

    # Quantise values - round to the nearest value from status_to_value
    valid_values = np.array([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
    for i in range(grid_z.shape[0]):
        for j in range(grid_z.shape[1]):
            if not np.isnan(grid_z[i, j]):
                # Find the nearest value in valid_values
                closest_idx = np.argmin(np.abs(valid_values - grid_z[i, j]))
                grid_z[i, j] = valid_values[closest_idx]

    # Generate a higher-resolution PNG image
    fig, ax = plt.subplots(figsize=(12, 10))  # Larger figure size
    
    # Use a custom colormap for a better hydrological visualisation
    # Colours matching the values: 0.0, 0.2, 0.4, 0.6, 0.8, 1.0
    colors = ['#1f78b4', '#33a02c', '#ffeb3b', '#ffa500', '#ff6600', '#d62728']
    custom_cmap = matplotlib.colors.ListedColormap(colors)
    
    # Set the value range to exactly 0.0 to 1.0
    im = ax.imshow(grid_z, extent=(lon_min, lon_max, lat_min, lat_max), 
                   cmap=custom_cmap, alpha=0.7, origin='lower',
                   vmin=0.0, vmax=1.0)
    
    # Remove the axes
    ax.axis('off')
    
    # Save to a buffer with a transparent background and higher resolution
    buf = BytesIO()
    plt.savefig(buf, format='png', transparent=True, bbox_inches='tight', pad_inches=0, dpi=200)  # DPI increased from 150 to 200
    buf.seek(0)
    
    # Convert to base64
    img_base64 = base64.b64encode(buf.getvalue()).decode()
    plt.close(fig)
    
    return img_base64

@st.cache_resource(ttl=300)  # Cache for 5 minutes
def create_stations_map(stations, show_heatmap=True, heatmap_resolution=200, base_map_style="default", selected_station=None):
    """
    Creates a map with stations coloured by water level status.
    
    Args:
        stations: List of stations
        show_heatmap: Whether to show the heatmap (default True, can be turned off for better performance)
        heatmap_resolution: Heatmap resolution in pixels (default 200x200)
        base_map_style: Base map style ("default" or "satellite")
        selected_station: Optional selected station for zoom and popup
    """
    try:
        # Check that there is data
        if not stations:
            return folium.Map(location=[52.0, 19.0], zoom_start=6)
        
        # Set the default location and zoom
        default_location = [52.0, 19.0]
        default_zoom = 6
        
        # If a station is selected, use its location as the default
        if selected_station:
            x, y = selected_station.get('x'), selected_station.get('y')
            if x is not None and y is not None:
                default_location = [y, x]
                default_zoom = 12  # Closer zoom for the selected station
        
        # Choose the base map style
        if base_map_style == "satellite":
            # Satellite map - Esri World Imagery
            m = folium.Map(
                location=default_location,
                zoom_start=default_zoom,
                tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
                attr='© Esri &mdash; Source: Esri, i-cubed, USDA, USGS, AEX, GeoEye, Getmapping, Aerogrid, IGN, IGP, UPR-EGP, and the GIS User Community',
                control_scale=True
            )
        else:
            # Default map
            m = folium.Map(location=default_location, zoom_start=default_zoom)
        
        # Add the heatmap only if it is enabled and there are enough stations
        if show_heatmap and len(stations) > 2:
            try:
                heatmap_base64 = generate_heatmap_png(stations, resolution=heatmap_resolution)
                if heatmap_base64:
                    # Add an ImageOverlay with the heatmap
                    ImageOverlay(
                        name="Heatmap",
                        image=f"data:image/png;base64,{heatmap_base64}",
                        bounds=[[49.0, 14.0], [55.0, 24.0]],  # Bounds of Poland
                        opacity=0.7,
                        interactive=True
                    ).add_to(m)
            except Exception as e:
                # If the heatmap fails, continue without it
                st.warning(f"Heatmapa nie została wygenerowana: {e}")
        
        status_counts = {'high': 0, 'medium': 0, 'low': 0}

        # Group stations by status for better performance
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

                # Simplified date formatting for better performance
                formatted_date = "Nieznane"
                if measurement_date and measurement_date != "Nieznane":
                    try:
                        from datetime import datetime
                        if isinstance(measurement_date, str):
                            # Remove 'Z' and try to parse
                            clean_date = measurement_date.replace('Z', '')
                            dt = datetime.fromisoformat(clean_date)
                            formatted_date = dt.strftime("%d %m %Y %H %M")
                        elif isinstance(measurement_date, (int, float)):
                            if measurement_date > 1e10:  # milliseconds
                                dt = datetime.fromtimestamp(measurement_date / 1000)
                            else:  # seconds
                                dt = datetime.fromtimestamp(measurement_date)
                            formatted_date = dt.strftime("%d %m %Y %H %M")
                    except:
                        formatted_date = str(measurement_date)[:20]  # Limit the length

                # Compute differences to the thresholds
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

                # Improved popup with a larger water level value and thresholds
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

                # Add a marker with a popup for each station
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
                
                # If this is the selected station, enlarge the marker and open the popup
                if selected_station and selected_station.get('kod_stacji') == station.get('kod_stacji'):
                    marker.radius = 10  # Larger marker for the selected station
                    marker.weight = 2   # Thicker outline
                    marker.fillOpacity = 0.9  # Higher opacity
                    # Add JavaScript that opens the popup automatically
                    marker.add_to(m)
                    # Add JavaScript that opens the popup once the map has loaded
                    folium.Element(f"""
                    <script>
                    setTimeout(function() {{
                        var markers = document.querySelectorAll('.leaflet-marker-icon');
                        var popups = document.querySelectorAll('.leaflet-popup');
                        if (markers.length > 0 && popups.length > 0) {{
                            // Find the marker of the selected station and open the popup
                            var targetMarker = markers[markers.length - 1]; // Last added marker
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
                # Skip the station on error, but continue with the rest
                continue

        # Add the legend only if the map was created successfully
        try:
            # Add the legend as a map control instead of HTML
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
            # Add the legend as a control
            folium.Control(
                html=legend_html,
                position="topright"
            ).add_to(m)
        except Exception as e:
            # If the legend fails, continue without it
            pass

        return m
        
    except Exception as e:
        # On error, return an empty map
        st.error(f"Błąd podczas tworzenia mapy: {e}")
        return folium.Map(location=[52.0, 19.0], zoom_start=6)

def display_map(m: folium.Map, width: int = 1200, height: int = 600):
    """
    Displays the map in Streamlit
    """
    folium_static(m, width=width, height=height)
