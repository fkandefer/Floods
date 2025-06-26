"""
Komponent mapy z lokalizacjami stacji
"""
from typing import Any, Dict

import folium
from streamlit_folium import folium_static # type: ignore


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
    return color_map.get(status, 'blue') # unidentified

def create_stations_map(stations):
    """
    Tworzy mapę ze stacjami oznaczonymi kolorami zgodnie ze statusem poziomu wody.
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
            <p><strong>river:</strong> {river}</p>
            <p><strong>Status:</strong> 
                <span style="color: {get_marker_color(status)}; font-weight: bold;">{status_text}</span>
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
    
    legend_html = f"""
    <div style="position: fixed; 
                top: 10px; right: 10px; width: 200px; height: 120px; 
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
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))

    return m

"""
Funkcja do wyświetlania mapy w Streamlit
"""
def display_map(m: folium.Map, width: int = 1200, height: int = 600):
    folium_static(m, width=width, height=height)
