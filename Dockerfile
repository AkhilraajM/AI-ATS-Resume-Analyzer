FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install minimal build deps (some wheels may need compilation)
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential gcc \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first to leverage Docker cache
COPY requirements.txt ./
RUN python -m pip install --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Use a non-root user for safety
RUN useradd -m appuser \
    && chown -R appuser:appuser /app
USER appuser

# Expose default port (adjust if your app uses a different one)
EXPOSE 5000

# Default command: run server.py (adjust if your entrypoint differs)
CMD ["python", "server.py"]
