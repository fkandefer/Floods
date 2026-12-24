#!/bin/bash

# Start the application with Docker optimisations
echo "Starting the application..."
echo "Backend URL: http://0.0.0.0:8000"
echo "Health check: http://0.0.0.0:8000/health"

# Run with production optimisations
uvicorn flood_monitoring.api.main:app \
    --host 0.0.0.0 \
    --port 8000 \
    --reload \
    --workers 1 \
    --log-level info 