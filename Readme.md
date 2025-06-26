# Flood-Monitoring App 🌊

Live, public flood–monitoring demo built with **FastAPI + Streamlit + ArcGIS**.
It visualises Polish IMGW water-level data, lets you browse stations on an
interactive map, and shows historical water-level / flow charts for every
station.

---

## 1 · Technology stack

| Layer           | Tech                                      | What happens                                |
| --------------- | ----------------------------------------- | ------------------------------------------- |
| **Data source** | ArcGIS Online (public Feature Layer View) | Daily import of IMGW measurements           |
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
```

After `up`…

* **API docs** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) *(Swagger UI)*
* **Streamlit UI** [http://127.0.0.1:8501](http://127.0.0.1:8501) *(interactive map & charts)*

---

## 3 · Current REST API

| Method | Path        | Query params                                                | What it returns                                                                          |
| ------ | ----------- | ----------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| `GET`  | `/stations` | `date` **required** – `YYYY-MM-DD` (local date)             | `{"count": N, "stations": [...]}` – list of **unique stations** measured that day        |
| `GET`  | `/archival` | `kod_stacji` **required** – station code (e.g. `150180300`) | `{"count": N, "measurements": [...]}` – **all historical measurements** for that station |

Full, interactive docs are always at **`/docs`** (Swagger UI).

---

## 4 · Frontend (Streamlit)

* Opens on **[http://127.0.0.1:8501](http://127.0.0.1:8501)**.
* **Map** – every station rendered as a blue circle; click to see name & river.
* **Selectbox** – pick a station to load its archival measurements.
* **Charts** – Plotly line charts with:

  * Max (🔺 red) & min (🔻 green) markers
  * Dashed alarm / warning lines (if defined)
  * Dotted “poziom zerowy” (blue)

---

## 5 · How the data flow works

1. **ArcGIS daily import**
   – A GitHub Action (`run-import.yml`) runs every morning at 06:00 UTC.
   – It pulls fresh IMGW data and writes to a **public view layer**.
2. **Backend FastAPI**
   – Reads directly from the ArcGIS FeatureLayer (anonymous access).
   – No local DB needed for read-only endpoints.
3. **Frontend Streamlit**
   – Calls backend `/stations?date=today` to build the map.
   – When you click a station, calls `/archival?kod_stacji=...` and draws charts.

---

## 6 · Project structure (short)

```bash
flood_monitoring/
 ├─ api/              # FastAPI entrypoints
 ├─ data/             # ArcGIS client, config
 ├─ service/          # Import helpers
 └─ ui/               # Streamlit app, components, services
docker-compose.yml
backend.Dockerfile
frontend.Dockerfile
```

---

## 7 · Roadmap / TODO

* ⚡ Add caching to ArcGIS queries
* 📅 Calendar data selection
* 📈 Clickable station list list emoji

---
