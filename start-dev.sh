#!/bin/bash
echo "Starting Automation Hub..."

# Kill any existing instances
pkill -f "uvicorn app.main:app.*8001" 2>/dev/null

# Start backend
cd "$(dirname "$0")/backend"
PYTHONPATH=src nohup uvicorn app.main:app --reload --host 0.0.0.0 --port 8001 > /tmp/cron-dashboard-backend.log 2>&1 &

# Start frontend
cd "$(dirname "$0")/frontend"
nohup npm run dev -- --host 0.0.0.0 --port 5174 > /tmp/cron-dashboard-frontend.log 2>&1 &

echo "Backend:  http://localhost:8001"
echo "Frontend: http://localhost:5174"
echo "Logs:     /tmp/cron-dashboard-backend.log"
echo "          /tmp/cron-dashboard-frontend.log"
