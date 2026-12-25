# Flood-Monitoring App 🌊

Live, public flood–monitoring demo built with **FastAPI + Streamlit + ArcGIS**.
It visualises Polish IMGW water-level data, lets you browse stations on an
interactive map, and shows historical water-level / flow charts for every
station.

**Live demo (static version): https://fkandefer.github.io/Floods/**

The demo in `docs/` runs entirely in the browser, without a backend or ArcGIS:

* current readings come straight from the public IMGW API,
* history is stored in this repo as JSON files (`docs/data`),
* `.github/workflows/pages.yml` runs `scripts/update_data.py` every 12 hours to append new readings, then publishes the site.

The interface is in English, with a Polish version under the EN/PL switch (or `?lang=pl`).

Run it locally with `python3 -m http.server -d docs` and open http://localhost:8000.
The rest of this document describes the original FastAPI + Streamlit version.

---

## 1 · Technology stack

| Layer           | Tech                                      | What happens                                |
| --------------- | ----------------------------------------- | ------------------------------------------- |
| **Data source** | ArcGIS Online (public Feature Layer View) | Import of IMGW measurements                 |
| **Backend API** | FastAPI + ArcGIS Python API               | REST endpoints: `/stations`, `/archival`    |
| **Frontend**    | Streamlit (Python)                        | Map (Folium) + Plotly charts                |
| **Runtime**     | Docker & Docker Compose                   | One container for backend, one for frontend |

---

## 2 · Quick start (Docker)

```bash

# build and start everything
docker-compose up --build            # backend on :8000, frontend on :8501

# shut everything down and remove dangling volumes/containers
docker-compose down --volumes --remove-orphans

# restart with fresh cache
docker-compose down && docker-compose up --build
```

After `up`…

* **API docs** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) *(Swagger UI)*
* **Streamlit UI** [http://127.0.0.1:8501](http://127.0.0.1:8501) *(interactive map & charts)*

---

## 3 · Features 🌟

### 🗺️ Interactive Map
- **Interactive stations map** with color-coded markers (red=alarm, orange=warning, green=normal)
- **Heatmap visualization** (can be disabled for better performance)
- **Satellite/Standard map** toggle
- **Auto-zoom** to selected station from sidebar
- **Station popups** with detailed information
- **Filtering** - show only warning/alarm stations

### 📊 Station Table
- **Comprehensive table** of all measurement stations
- **Advanced filtering** by status, province, and search terms
- **Column selection** - choose which data to display
- **Sorting** by any column (ascending/descending)
- **Statistics cards** showing station counts by status
- **Export functionality** - CSV and Excel download
- **Province mapping** - TERYT codes converted to readable names

### 📈 Historical Charts
- **Water level charts** with alarm/warning thresholds
- **Interactive Plotly charts** with max/min markers
- **Historical data** for each station
- **Responsive design** with proper data formatting

### 🔍 Search & Navigation
- **Sidebar search** - find stations by name or river
- **Station selection** from sidebar with auto-zoom to map
- **Date selection** for historical data
- **Status filtering** across all views

---

## 4 · Performance Optimizations 🚀

### Caching:
- **Station data**: cached for 10 minutes
- **Archived data**: cached for 1 hour
- **Map**: cached for 5 minutes
- **Charts**: cached for 30 minutes

### Map optimizations:
- **Heatmap**: off by default for better performance
- **Heatmap resolution**: configurable (100-300px)
- **Lazy loading**: charts load only when needed
- **Marker optimization**: efficient station rendering

### Docker optimizations:
- **Memory limits**: backend 1GB, frontend 2GB
- **Health checks**: automatic status checks
- **Persistent cache**: volume for the Streamlit cache
- **Longer timeouts**: adjusted for containers

### UI/UX improvements:
- **Responsive design** with gradient headers and cards
- **Color-coded status indicators** throughout the interface
- **Loading spinners** and progress indicators
- **Error handling** with helpful messages

---

## 5 · Current REST API

| Method | Path        | Query params                                                | What it returns                                                                          |
| ------ | ----------- | ----------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| `GET`  | `/stations` | `date` **required** – `YYYY-MM-DD` (local date)             | `{"count": N, "stations": [...]}` – list of **unique stations** measured that day        |
| `GET`  | `/archival` | `kod_stacji` **required** – station code (e.g. `150180300`) | `{"count": N, "measurements": [...]}` – **all historical measurements** for that station |
| `GET`  | `/health`   | -                                                           | `{"status": "healthy", "timestamp": "..."}` – health check endpoint                      |

Full, interactive docs are always at **`/docs`** (Swagger UI).

---

## 6 · Frontend (Streamlit)

### 🏠 Home Page
- **System overview** with statistics cards
- **Feature highlights** with gradient cards
- **Getting started guide** with step-by-step instructions
- **Technical information** in expandable sections

### 🗺️ Map Page (Stacje Pomiarowe)
- **Interactive map** with Folium and heatmap overlay
- **Sidebar with station list** and search functionality
- **Station selection** with auto-zoom and popup
- **Filtering options** for warning/alarm stations only
- **Map style selection** (standard/satellite)
- **Performance controls** (heatmap toggle, resolution)

### 📊 Table Page (Tabela Stacji)
- **Comprehensive data table** with all station information
- **Advanced filtering** by status, province, and search
- **Column customization** - select which data to display
- **Sorting capabilities** by any column
- **Export options** - CSV and Excel download
- **Statistics overview** with color-coded cards

### 📈 Charts Features
- **Water level visualization** with Plotly
- **Alarm/warning threshold lines** displayed on charts
- **Max/min markers** with clear indicators
- **Historical data** with proper date formatting
- **Responsive design** that adapts to screen size

---

## 7 · Data Flow

1. **ArcGIS import**
   – `python main.py` pulls fresh IMGW data and writes to a **public view layer**.
   – It is no longer scheduled; the static version is updated by `pages.yml` instead.
2. **Backend FastAPI**
   – Reads directly from the ArcGIS FeatureLayer (anonymous access).
   – No local DB needed for read-only endpoints.
   – Implements caching for better performance.
3. **Frontend Streamlit**
   – Calls backend `/stations?date=today` to build the map.
   – When you click a station, calls `/archival?kod_stacji=...` and draws charts.
   – Implements client-side caching and optimization.

---

## 8 · Project structure

```bash
flood_monitoring/
 ├─ api/                    # FastAPI entrypoints
 │  └─ main.py             # Main API endpoints
 ├─ core/                   # Configuration and settings
 │  ├─ config.py           # App configuration
 │  └─ cache_config.py     # Cache settings
 ├─ data/                   # Data access layer
 │  ├─ arcgis_client.py    # ArcGIS integration
 │  └─ imgw_client.py      # IMGW data client
 ├─ service/                # Business logic
 │  └─ arcgis_data_station.py  # Station data operations
 ├─ ui/                     # Streamlit frontend
 │  ├─ app.py              # Main Streamlit app
 │  ├─ components/         # Reusable UI components
 │  │  ├─ charts.py        # Chart components
 │  │  └─ map.py           # Map components
 │  ├─ pages/              # Page components
 │  │  ├─ home.py          # Home page
 │  │  ├─ hydro_stations.py # Map page
 │  │  └─ station_table.py # Table page
 │  ├─ services/           # Frontend services
 │  │  └─ api_service.py   # API client
 │  └─ static/             # Static assets
 └─ utils/                  # Utility functions
    └─ cache_manager.py    # Cache management
docker-compose.yml
backend.Dockerfile
frontend.Dockerfile
requirements.txt
pyproject.toml
```

---

## 9 · Key Features Summary

### ✅ Implemented
- **Interactive map** with station markers and heatmap
- **Comprehensive station table** with filtering and export
- **Historical charts** with water level visualization
- **Search functionality** across all views
- **Responsive design** with modern UI
- **Performance optimizations** and caching
- **Docker deployment** with health checks
- **Error handling** and user feedback
- **Export capabilities** (CSV/Excel)
- **Province mapping** (TERYT codes to names)

### 🚀 Performance Features
- **Multi-level caching** (API, frontend, session)
- **Lazy loading** for charts and data
- **Configurable heatmap** with performance controls
- **Optimized map rendering** with efficient markers
- **Memory management** with garbage collection

### 🎨 UI/UX Features
- **Gradient headers** and modern card design
- **Color-coded status indicators** throughout
- **Interactive elements** with hover effects
- **Loading states** and progress indicators
- **Responsive layout** for different screen sizes

---

## 10 · Usage Tips

### For Users:
- **Start with the map** to get an overview of all stations
- **Use the sidebar search** to find specific stations quickly
- **Toggle heatmap** if the map loads slowly
- **Export data** from the table page for analysis
- **Check the home page** for system information

### For Developers:
- **API documentation** available at `/docs`
- **Cache management** through the cache manager utility
- **Docker logs** for debugging deployment issues
- **Environment variables** for configuration
- **Health checks** for monitoring system status

---

## 11 · Roadmap / TODO

* 📅 Calendar data selection

---
