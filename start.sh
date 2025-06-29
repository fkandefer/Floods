#!/bin/bash

# Uruchamiamy aplikację z optymalizacjami dla Docker
echo "Uruchamianie aplikacji..."
echo "Backend URL: http://0.0.0.0:8000"
echo "Health check: http://0.0.0.0:8000/health"

# Uruchom z optymalizacjami dla produkcji
uvicorn flood_monitoring.api.main:app \
    --host 0.0.0.0 \
    --port 8000 \
    --reload \
    --workers 1 \
    --log-level info 