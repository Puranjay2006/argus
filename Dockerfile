FROM python:3.11-slim

WORKDIR /app

# Install dependencies first (layer-cached)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source
COPY argus/ ./argus/
COPY api/ ./api/
COPY sdk/ ./sdk/

# Create data directory for the investigation store
RUN mkdir -p data

# Cloud Run listens on PORT (default 8080)
ENV PORT=8080

CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port ${PORT}"]
