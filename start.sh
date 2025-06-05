#!/bin/bash

# Uruchamiamy aplikację
echo "Uruchamianie aplikacji..."
uvicorn flood_monitoring.api.main:app --host 0.0.0.0 --port 8000 --reload 