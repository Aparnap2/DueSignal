#!/usr/bin/env bash
set -euo pipefail

CONTAINER_NAME="${DUESIGNAL_PG_CONTAINER:-duesignal-pg}"
PG_PORT="${DUESIGNAL_PG_PORT:-5433}"

if docker ps -a --format '{{.Names}}' | grep -qx "$CONTAINER_NAME"; then
  docker start "$CONTAINER_NAME" >/dev/null
else
  docker run -d \
    --name "$CONTAINER_NAME" \
    -e POSTGRES_USER="${POSTGRES_USER:-duesignal}" \
    -e POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-duesignal_dev}" \
    -e POSTGRES_DB="${POSTGRES_DB:-duesignal}" \
    -p "${PG_PORT}:5432" \
    postgres:16-alpine >/dev/null
fi

echo "Waiting for PostgreSQL ($CONTAINER_NAME) on port $PG_PORT..."
until docker exec "$CONTAINER_NAME" pg_isready -U "${POSTGRES_USER:-duesignal}" -d "${POSTGRES_DB:-duesignal}" >/dev/null 2>&1; do
  sleep 1
done
echo "PostgreSQL is ready."
