#!/bin/bash
set -e

cd /app

echo "Running Alembic migrations..."
alembic upgrade head

echo "Seeding admin user if needed..."
python seed_admin.py

echo "Starting uvicorn..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8001 --workers 1
