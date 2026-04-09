#!/bin/bash
# Deploy Automation Hub to a remote host via SSH + rsync + docker compose.
#
# Usage:
#   DEPLOY_HOST=user@host DEPLOY_DIR=/path/to/automation-hub ./deploy.sh
#
# Optional:
#   HEALTH_PORT=8010   (default 8010)
#
# Requirements on remote: docker, docker compose, sshd, ${DEPLOY_DIR}/.env.production already configured.

set -euo pipefail

DEPLOY_HOST="${DEPLOY_HOST:?DEPLOY_HOST is required (e.g. user@hostname)}"
DEPLOY_DIR="${DEPLOY_DIR:?DEPLOY_DIR is required (e.g. /home/user/automation-hub)}"
HEALTH_PORT="${HEALTH_PORT:-8010}"
LOCAL_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "=== Automation Hub — Deploy ==="
echo "  Host:   ${DEPLOY_HOST}"
echo "  Dir:    ${DEPLOY_DIR}"
echo "  Source: ${LOCAL_DIR}"

# 1. Sync project files
echo "Syncing files..."
rsync -avz --delete \
    --exclude '.git' \
    --exclude 'node_modules' \
    --exclude '__pycache__' \
    --exclude '*.pyc' \
    --exclude '*.db' \
    --exclude '.env' \
    --exclude '.env.*' \
    --exclude '.venv' \
    --exclude '.pytest_cache' \
    --exclude '.mypy_cache' \
    --exclude 'frontend/.svelte-kit' \
    "${LOCAL_DIR}/" \
    "${DEPLOY_HOST}:${DEPLOY_DIR}/"

# 2. Verify .env.production exists on remote
ssh "${DEPLOY_HOST}" "test -f ${DEPLOY_DIR}/.env.production" || {
    echo "ERROR: ${DEPLOY_DIR}/.env.production missing on remote — create it from .env.example before deploying."
    exit 1
}

# 3. Build and start containers
echo "Building and starting containers..."
ssh "${DEPLOY_HOST}" "cd ${DEPLOY_DIR} && docker compose build && docker compose up -d"

# 4. Health check
echo "Waiting for services to start..."
sleep 5
ssh "${DEPLOY_HOST}" "curl -sf http://localhost:${HEALTH_PORT}/api/health > /dev/null && echo 'Health check OK' || (echo 'ERROR: Health check failed'; exit 1)"

echo "=== Deploy complete ==="
