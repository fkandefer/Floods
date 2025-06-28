"""
Mapa stacji pomiarowych z poziomami wody
"""
from typing import Any, Dict
import folium
from folium import plugins
from streamlit_folium import folium_static

# Optional imports for advanced features
try:
    import numpy as np
    from scipy.interpolate import griddata
    from scipy.spatial import cKDTree
    SCIPY_AVAILABLE = True
except ImportError:
    SCIPY_AVAILABLE = False
    print("Warning: scipy not available. Heatmap interpolation features disabled.")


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


def add_heatmap_with_interpolation(m, stations, value_key="status"):
    """
    Dodaje heatmapę z interpolacją do mapy.
    Wymaga zainstalowania scipy.
    """
    if not SCIPY_AVAILABLE:
        print("Scipy nie jest dostępne. Pomijanie interpolacji heatmap.")
        return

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


def add_simple_heatmap(m, stations):
    """
    Dodaje prostą heatmapę bez interpolacji (nie wymaga scipy).
    Używa bezpośrednio pozycji stacji i ich statusów.
    """
    heat_data = []

    for station in stations:
        x, y = station.get('x'), station.get('y')
        if x is None or y is None:
            continue

        status = classify_water_level_status(station)

        # Mapowanie statusu na intensywność (0.0 - 1.0)
        intensity_map = {
            'low': 0.3,
            'medium': 0.6,
            'high': 1.0
        }

        intensity = intensity_map.get(status, 0.1)
        heat_data.append([y, x, intensity])

    if heat_data:
        plugins.HeatMap(
            heat_data,
            min_opacity=0.3,
            max_opacity=0.8,
            radius=25,
            blur=15,
            gradient={
                0.0: '#00ff00',  # zielony - niskie ryzyko
                0.5: '#ffff00',  # żółty - średnie ryzyko
                1.0: '#ff0000'   # czerwony - wysokie ryzyko
            }
        ).add_to(m)


def create_stations_map(stations, show_heatmap=False):
    """
    Tworzy mapę ze stacjami oznaczonymi kolorami zgodnie ze statusem poziomu wody.

    Args:
        stations: Lista stacji z danymi
        show_heatmap: Czy dodać heatmapę interpolacji (wymaga scipy)
    """
    m = folium.Map(location=[52.0, 19.0], zoom_start=6)
    status_counts = {'high': 0, 'medium': 0, 'low': 0}

    for station in stations:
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

        status_text = {
            'high': 'ALARM - Wysoki poziom',
            'medium': 'OSTRZEŻENIE - Średni poziom',
            'low': 'NORMALNY - Niski poziom'
        }.get(status, 'Nieznany')

        popup_html = f"""
        <div style="width: 200px;">
            <h4>{station_name}</h4>
            <p><strong>Rzeka:</strong> {river}</p>
            <p><strong>Status:</strong> 
                <span style="color: {get_marker_color(status)}; font-weight: bold;">
                    {status_text}
                </span>
            </p>
            <p><strong>Aktualny poziom:</strong> {water_level} cm</p>
            <p><strong>Próg ostrzeżenia:</strong> {warning} cm</p>
            <p><strong>Próg alarmowy:</strong> {alarm} cm</p>
        </div>
        """

        folium.CircleMarker(
            location=[y, x],
            radius=8,
            popup=folium.Popup(popup_html, max_width=250),
            tooltip=f"{station_name} - {status_text}",
            color='white',
            weight=2,
            fillColor=get_marker_color(status),
            fillOpacity=0.8
        ).add_to(m)

    # Dodaj heatmapę jeśli jest włączona
    if show_heatmap:
        try:
            if SCIPY_AVAILABLE:
                # Zaawansowana heatmapa z interpolacją
                stations_with_heatmap_status = []
                for station in stations:
                    status = classify_water_level_status(station)
                    station_copy = station.copy()
                    # Mapowanie naszego statusu na wartości heatmap
                    if status == 'high':
                        station_copy['status'] = 'high'
                    elif status == 'medium':
                        station_copy['status'] = 'medium'
                    else:
                        station_copy['status'] = 'low'
                    stations_with_heatmap_status.append(station_copy)

                add_heatmap_with_interpolation(m, stations_with_heatmap_status)
            else:
                # Prosta heatmapa bez interpolacji
                add_simple_heatmap(m, stations)
        except Exception as e:
            print(f"Błąd podczas dodawania heatmap: {e}")

    # Dodaj informację o dostępności scipy do legendy
    scipy_status = "✓ Dostępne" if SCIPY_AVAILABLE else "✗ Niedostępne"
    heatmap_status = "Włączona" if show_heatmap else "Wyłączona"

    legend_html = f"""
    <div style="position: fixed; 
                top: 10px; right: 10px; width: 220px; height: 160px; 
                background-color: white; border:2px solid grey; z-index:9999; 
                font-size:14px; padding: 10px"
    >
        <h4>Status poziomu wody</h4>
        <p>
            <i class="fa fa-circle" style="color:red"></i> Alarm ({status_counts['high']} stacji)
        </p>
        <p>
            <i class="fa fa-circle" style="color:orange"></i> 
            Ostrzeżenie ({status_counts['medium']} stacji)
        </p>
        <p>
            <i class="fa fa-circle" style="color:green"></i> 
            Normalny ({status_counts['low']} stacji)
        </p>
        <hr>
        <small>Scipy: {scipy_status}<br>Heatmap: {heatmap_status}</small>
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))

    return m


"""
Funkcja do wyświetlania mapy w Streamlit
"""
def display_map(m: folium.Map, width: int = 1200, height: int = 600):
    folium_static(m, width=width, height=height)
