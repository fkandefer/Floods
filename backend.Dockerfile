FROM python:3.10-slim

WORKDIR /app

# Zainstaluj systemowe zależności wymagane przez gssapi (dla arcgis)
RUN apt-get update && apt-get install -y \
    libkrb5-dev \
    gcc \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install UV
RUN pip install uv

# Copy only dependency files first
COPY pyproject.toml .

# Create and activate virtual environment
RUN uv venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"

# Install dependencies using UV
RUN uv pip install -e ".[dev]"

# Copy the rest of the code (will be overridden by volume in dev)
COPY flood_monitoring ./flood_monitoring

# Create startup script
COPY start.sh /start.sh
RUN chmod +x /start.sh

CMD ["/start.sh"] 