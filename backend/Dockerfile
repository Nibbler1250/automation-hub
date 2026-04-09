FROM python:3.11-slim

# System deps for cryptography, bcrypt, asyncssh
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libffi-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies
COPY pyproject.toml .
RUN pip install --no-cache-dir .

# Copy application code
COPY src/ src/
COPY alembic/ alembic/
COPY alembic.ini .
COPY seed_admin.py .
COPY docker-entrypoint.sh .
RUN chmod +x docker-entrypoint.sh

# Data directory for SQLite volume
RUN mkdir -p /app/data

ENV PYTHONPATH=/app/src
ENV PYTHONUNBUFFERED=1

EXPOSE 8001

ENTRYPOINT ["./docker-entrypoint.sh"]
